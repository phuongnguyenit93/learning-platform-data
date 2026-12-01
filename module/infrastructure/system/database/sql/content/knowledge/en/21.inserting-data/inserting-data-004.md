# INSERT INTO SELECT and Source-to-Target Column Mapping in SQL

In the **Inserting Data** chapter, `INSERT INTO` is not limited to entering individual rows with `VALUES`. You can also **take rows produced by a `SELECT` query and insert them into a target table**. This pattern is especially useful when moving data from a raw import (*staging*) table into a production business table, copying rows conditionally, creating archive tables, or writing aggregated summaries into reporting tables.

However, an `INSERT INTO ... SELECT ...` statement can run without error and still **write data into the wrong columns** if you misunderstand how mapping works. The single most important rule to remember is:

> **Expressions in `SELECT` are assigned to columns in the `INSERT INTO (...)` list by position, from left to right—never by source column name or alias.**

This lesson explains the syntax, source-to-target column order, transformation expressions, data types, `DEFAULT`, auto-generated keys, constraints, transactions, duplicate prevention, and pre-write verification methods. Most examples run on **PostgreSQL**; core principles apply across SQL DBMSs, and engine-specific syntax is called out explicitly.

## 1. From INSERT VALUES to INSERT SELECT

### 1.1. Adding a Row with VALUES

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (1, 'An');
```

Here, data is written directly as **explicit values**. For multiple rows:

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh');
```

`VALUES` fits when you already have the literal values to insert.

### 1.2. Adding Rows Produced by a Query

```sql
INSERT INTO destination_table (
    destination_col_1,
    destination_col_2,
    destination_col_3
)
SELECT
    source_expression_1,
    source_expression_2,
    source_expression_3
FROM source_table
WHERE some_condition;
```

The `SELECT` query serves as the **data source** for `INSERT`:

1. `SELECT` determines the set of rows to insert.
2. Each row produced by `SELECT` becomes **one candidate row proposed for insertion** into the target table.
3. The first expression of `SELECT` goes into `destination_col_1`, the second goes into `destination_col_2`, and so on.
4. The DBMS validates data types, `NOT NULL`, primary keys, foreign keys, `UNIQUE`, `CHECK`, and any other rules defined on the target table.
5. Valid rows are inserted; if an error occurs, the outcome depends on the DBMS, storage engine, and active transaction.

In particular: **do not write `VALUES` before `SELECT`** in this pattern.

```sql
-- Invalid syntax for INSERT ... SELECT:
INSERT INTO destination_table (col1, col2)
VALUES SELECT col1, col2 FROM source_table;
```

The valid form is:

```sql
INSERT INTO destination_table (col1, col2)
SELECT col1, col2
FROM source_table;
```

### 1.3. Common Use Cases

| Need | Source of `SELECT` | Target Table |
|---|---|---|
| Move validated orders | Filtered staging table | Normalized orders table |
| Archive completed orders | Active orders table | Archive table |
| Copy customers in a specific region | Customers table with `WHERE` | Task-specific table |
| Build monthly summary reports | `GROUP BY` query | Summary table |
| Migrate legacy data structures | Multi-table `JOIN`/`CASE`/`CAST` | New schema |
| Populate junction/relationship tables | Query joining keys and attributes | Association table |

**`INSERT SELECT` inserts the selected query results**—it does not automatically copy constraints, keys, indexes, or schema definitions from the source table to the target table. The target table must already exist with a compatible structure.

## 2. Positional Column Mapping Is the Top Rule

Consider a target table:

```sql
CREATE TABLE lesson264_mapping_demo (
    code VARCHAR(30) NOT NULL,
    label VARCHAR(30) NOT NULL,
    quantity INTEGER NOT NULL
);
```

Suppose the source is a dataset built with a CTE:

```sql
WITH source_data AS (
    SELECT
        'P-101'::VARCHAR AS source_code,
        'SQL Book'::VARCHAR AS source_label,
        3::INTEGER AS source_qty
)
SELECT
    source_code,
    source_label,
    source_qty
FROM source_data;
```

Now insert into the target table:

```sql
WITH source_data AS (
    SELECT
        'P-101'::VARCHAR AS source_code,
        'SQL Book'::VARCHAR AS source_label,
        3::INTEGER AS source_qty
)
INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    source_code,
    source_label,
    source_qty
FROM source_data;
```

The result contains one row: `('P-101', 'SQL Book', 3)`.

### 2.1. Source Column Names Can Differ from Target Column Names

The source does not have to use the names `code`, `label`, and `quantity`. You can write:

```sql
INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    s.product_ref,       -- Position 1 → code.
    s.product_title,     -- Position 2 → label.
    s.qty                -- Position 3 → quantity.
FROM some_source_table AS s;
```

This is a **mapping illustration**—do not run it directly because `some_source_table` has not been created.

`source.product_ref` does not need the same name as `destination.code`. What matters is that **the value has the right business meaning and a type compatible with the target column**.

### 2.2. Changing Target Column Order Requires Matching Order in SELECT

The statement below is equally valid and produces the exact same business mapping:

```sql
WITH source_data AS (
    SELECT
        'P-102'::VARCHAR AS product_code,
        'Pencil'::VARCHAR AS product_label,
        5::INTEGER AS qty
)
INSERT INTO lesson264_mapping_demo (
    quantity,
    code,
    label
)
SELECT
    qty,             -- quantity is first in the target list.
    product_code,    -- code is second.
    product_label    -- label is third.
FROM source_data;
```

**Target column order is whatever you declare**—it need not match the table's physical column order. However, the `SELECT` expressions must follow the exact order you declared.

### 2.3. AS Aliases Do Not Decide Target Columns

Consider an example that intentionally swaps two `VARCHAR` columns:

```sql
-- Semantically WRONG example; do not run:
INSERT INTO lesson264_mapping_demo (code, label, quantity)
SELECT
    'SQL Book' AS label,
    'P-103' AS code,
    3 AS quantity;
```

The DBMS assigns:

| Position | Target Column | SELECT Expression | Assigned Value |
|---:|---|---|---|
| 1 | `code` | `'SQL Book' AS label` | `SQL Book` |
| 2 | `label` | `'P-103' AS code` | `P-103` |
| 3 | `quantity` | `3 AS quantity` | `3` |

Because the first two columns both accept strings, this bug **can go completely undetected by the DBMS**. That is why **positional** mapping must be checked carefully, even when aliases look like target column names.

### 2.4. Column Count Rule

Normally, the number of output expressions in `SELECT` must equal the number of listed target columns:

```sql
-- Wrong: three target columns declared, but SELECT has only two expressions.
INSERT INTO lesson264_mapping_demo (code, label, quantity)
SELECT 'P-104', 'Eraser';
```

And:

```sql
-- Wrong: two target columns declared, but SELECT returns three expressions.
INSERT INTO lesson264_mapping_demo (code, label)
SELECT 'P-104', 'Eraser', 2;
```

Missing or extra expressions are distinct from **unlisted target columns**. Target columns omitted from the list may receive `DEFAULT` or `NULL` depending on the table definition; see the next sections.

## 3. Why Always Write an Explicit Target Column List?

For a table with multiple columns:

```sql
INSERT INTO destination_table
SELECT ...
FROM source_table;
```

omitting `(destination_col_1, ...)` makes the mapping depend on the target column list inferred from the schema by the DBMS. This breaks easily when:

- Source and target tables have different column orders.
- A new column is added to the target table.
- A target column has a default value or is auto-generated.
- You only need to copy a subset of columns.
- Several columns share compatible types yet carry completely different meanings.

Instead, write:

```sql
INSERT INTO destination_table (
    external_code,
    customer_id,
    ordered_on,
    amount
)
SELECT
    s.source_code,
    s.customer_ref,
    s.source_date,
    s.source_amount
FROM source_table AS s;
```

An explicit list also serves as **living data-mapping documentation**: readers can immediately see what each source expression populates.

**Never use `SELECT *` as the source for an insert requiring strict column mapping.** `*` returns columns based on source structure, which can shift if columns are added or views are altered.

### 3.1. Create a Mapping Table in Design Documentation

Before writing a large transformation, build a mapping table:

| Target Column | Source or Expression | Rule |
|---|---|---|
| `external_order_code` | `stage.source_code` | Preserve source code |
| `customer_id` | `stage.customer_ref` | Must exist in customers table |
| `order_date` | `stage.ordered_on` | Use `DATE` type |
| `amount` | `stage.gross_value` | Non-negative |
| `order_status` | `UPPER(BTRIM(stage.source_state))` | Normalize and validate against allowed list |
| `sales_channel` | `COALESCE(NULLIF(...), 'UNKNOWN')` | Normalize; empty values → UNKNOWN |
| `source_stage_id` | `stage.stage_id` | Lineage trace to selected staging row |

This is **logical documentation**, not an automated SQL feature, yet it catches swapped columns, missing columns, and unclear transformations early.

## 4. Practice Dataset: From Staging to a Normalized Orders Table

The following sections use PostgreSQL. Run these table creation and seed commands in a **practice database**. Do not re-run `CREATE TABLE`/`INSERT VALUES` repeatedly once objects and keys already exist.

We use three tables:

1. `lesson264_customers`: customer directory.
2. `lesson264_stage_orders`: raw imported orders.
3. `lesson264_orders`: normalized target table with constraints and an auto-generated key.

### 4.1. Customer Directory

```sql
CREATE TABLE lesson264_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

INSERT INTO lesson264_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');
```

### 4.2. Staging Table: Unclean Import Source

```sql
CREATE TABLE lesson264_stage_orders (
    stage_id INTEGER PRIMARY KEY,
    source_code VARCHAR(30) NOT NULL,
    customer_ref INTEGER,
    gross_value NUMERIC(12, 2) NOT NULL,
    ordered_on DATE NOT NULL,
    source_state VARCHAR(30) NOT NULL,
    sales_channel VARCHAR(30),
    batch_id VARCHAR(20) NOT NULL,
    is_accepted BOOLEAN NOT NULL DEFAULT FALSE
);
```

Staging data may contain:

- Columns with **different names** from the target table.
- Inconsistent uppercase/lowercase status values.
- Multiple records arriving with the same order code.
- Non-existent customer references.
- Negative amounts or unsupported statuses.
- Records belonging to other import batches.
- Rows not yet approved for insertion.

In production systems, staging columns are often `TEXT` so malformed formats can be captured too. This lesson uses `DATE` and `NUMERIC` in staging to focus on **mapping and filtering conditions**, then covers raw-string parsing separately.

### 4.3. Inserting Source Data

```sql
INSERT INTO lesson264_stage_orders (
    stage_id,
    source_code,
    customer_ref,
    gross_value,
    ordered_on,
    source_state,
    sales_channel,
    batch_id,
    is_accepted
)
VALUES
    (1001, 'ORD-A101', 1, 120000.00,
        DATE '2026-11-01', 'paid', 'online', 'NOV26', TRUE),
    (1002, 'ORD-A102', 1, 200000.00,
        DATE '2026-11-02', ' PAID ', 'store', 'NOV26', TRUE),
    (1003, 'ORD-B103', 2,  90000.00,
        DATE '2026-11-03', 'PENDING', 'online', 'NOV26', TRUE),
    (1004, 'ORD-C104', 3,  80000.00,
        DATE '2026-11-04', 'Paid', 'web', 'NOV26', TRUE),

    -- Not accepted and invalid customer_ref.
    (1005, 'ORD-X105', 999, 40000.00,
        DATE '2026-11-05', 'PAID', 'online', 'NOV26', FALSE),

    -- Different batch, not part of NOV26.
    (1006, 'ORD-D106', 4, 50000.00,
        DATE '2026-10-31', 'PAID', 'store', 'OCT26', TRUE),

    -- Same order code as stage 1001, arriving at a newer stage_id.
    (1007, 'ORD-A101', 1, 120000.00,
        DATE '2026-11-01', 'paid', 'online', 'NOV26', TRUE),

    (1008, 'ORD-C108', 3,  70000.00,
        DATE '2026-11-06', 'refunded', 'web', 'NOV26', TRUE),
    (1009, 'ORD-B109', 2, 110000.00,
        DATE '2026-11-06', 'paid', 'online', 'NOV26', TRUE),

    -- Cases rejected under business validation rules.
    (1010, 'ORD-B110', 2,  60000.00,
        DATE '2026-11-07', 'PAID', 'online', 'NOV26', FALSE),
    (1011, 'ORD-X111', 999, 25000.00,
        DATE '2026-11-08', 'PAID', 'online', 'NOV26', TRUE),
    (1012, 'ORD-B112', 2,  80000.00,
        DATE '2026-11-09', 'UNKNOWN', 'web', 'NOV26', TRUE),
    (1013, 'ORD-B113', 2, -10000.00,
        DATE '2026-11-10', 'PAID', 'web', 'NOV26', TRUE);
```

### 4.4. Target Table with Validation Constraints

```sql
CREATE TABLE lesson264_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_order_code VARCHAR(30) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL
        REFERENCES lesson264_customers(customer_id),
    order_date DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
        CHECK (amount >= 0),
    order_status VARCHAR(20) NOT NULL
        CHECK (order_status IN ('PAID', 'PENDING', 'REFUNDED')),
    sales_channel VARCHAR(30) NOT NULL
        DEFAULT 'UNKNOWN',
    source_stage_id INTEGER NOT NULL UNIQUE
        REFERENCES lesson264_stage_orders(stage_id),
    imported_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);
```

Target rules:

- `order_id`: **auto-generated** by the DBMS via `GENERATED ALWAYS AS IDENTITY`.
- `external_order_code`: source order code; must be **unique** in the target table.
- `customer_id`: customer must exist in `lesson264_customers`.
- `amount`: non-negative.
- `order_status`: only one of the three valid values.
- `sales_channel`: has a default applied when **the column is omitted from the insert list**.
- `source_stage_id`: records the **selected** staging row for lineage tracing.
- `imported_at`: import timestamp set by DBMS default.

Note that `source_stage_id` is also unique so one staging row cannot accidentally feed **two different target rows**. That policy fits this illustrative model; if a single source row could produce multiple target detail rows, do not apply this constraint blindly.

## 5. Identify Eligible Rows Before Writing

A solid `INSERT SELECT` usually begins as a **standalone `SELECT` query** so you can inspect the exact rows slated for insertion.

Lesson requirements:

1. Include only `batch_id = 'NOV26'`.
2. Include only `is_accepted = TRUE`.
3. Customer must exist.
4. `gross_value >= 0`.
5. Normalized status must be in `PAID`, `PENDING`, `REFUNDED`.
6. If a `source_code` appears multiple times, keep **the single valid record with the largest `stage_id`**.

### 5.1. Filtering Valid Rows with SELECT

```sql
SELECT
    s.stage_id,
    s.source_code,
    s.customer_ref,
    s.ordered_on,
    s.gross_value,
    UPPER(BTRIM(s.source_state)) AS normalized_status,
    COALESCE(
        NULLIF(UPPER(BTRIM(s.sales_channel)), ''),
        'UNKNOWN'
    ) AS normalized_channel
FROM lesson264_stage_orders AS s
JOIN lesson264_customers AS c
    ON c.customer_id = s.customer_ref
WHERE s.batch_id = 'NOV26'
  AND s.is_accepted = TRUE
  AND s.gross_value >= 0
  AND UPPER(BTRIM(s.source_state))
      IN ('PAID', 'PENDING', 'REFUNDED')
ORDER BY s.stage_id;
```

The result includes these `stage_id`s:

```text
1001, 1002, 1003, 1004, 1007, 1008, 1009
```

There are **7 valid rows before deduplication**. Both 1001 and 1007 share `ORD-A101`.

`JOIN lesson264_customers` keeps only source records whose customer exists. Because `customer_id` is the primary key on customers, this JOIN does not multiply rows.

### 5.2. Normalizing Status and Sales Channel

```sql
UPPER(BTRIM(s.source_state))
```

In PostgreSQL, `BTRIM` trims whitespace from both ends by default, and `UPPER` converts letters to uppercase. Therefore:

- `'paid'` → `'PAID'`.
- `' PAID '` → `'PAID'`.
- `'Paid'` → `'PAID'`.
- `'refunded'` → `'REFUNDED'`.

Sales channel:

```sql
COALESCE(
    NULLIF(UPPER(BTRIM(s.sales_channel)), ''),
    'UNKNOWN'
)
```

- A value like `'online'` becomes `'ONLINE'`.
- Whitespace-only text trims to `''`, `NULLIF(..., '')` converts it to `NULL`, and `COALESCE` returns `'UNKNOWN'`.
- If the source was already `NULL`, `COALESCE` also returns `'UNKNOWN'`.

**Key distinction:** this `COALESCE` expression **supplies a concrete value** inside `SELECT`. That is different from omitting the target column entirely to let the table's `DEFAULT` kick in.

## 6. Deduplicate Source Rows Before Inserting into a UNIQUE Key

If you insert all 7 valid rows, the two `ORD-A101` rows collide on the target `UNIQUE (external_order_code)` constraint.

Do not try to solve this with:

```sql
SELECT DISTINCT
    source_code,
    customer_ref,
    gross_value,
    ordered_on,
    ...
```

hoping it guarantees one row per `source_code`. If two imports with the same code differ in other columns, `DISTINCT` across all columns still leaves **multiple rows**.

The real requirement is: **one row per `source_code` chosen by a deterministic rule**. We use `ROW_NUMBER`:

```sql
WITH valid_rows AS (
    SELECT
        s.stage_id,
        s.source_code,
        s.customer_ref,
        s.gross_value,
        s.ordered_on,
        UPPER(BTRIM(s.source_state)) AS normalized_status,
        COALESCE(
            NULLIF(UPPER(BTRIM(s.sales_channel)), ''),
            'UNKNOWN'
        ) AS normalized_channel
    FROM lesson264_stage_orders AS s
    JOIN lesson264_customers AS c
        ON c.customer_id = s.customer_ref
    WHERE s.batch_id = 'NOV26'
      AND s.is_accepted = TRUE
      AND s.gross_value >= 0
      AND UPPER(BTRIM(s.source_state))
          IN ('PAID', 'PENDING', 'REFUNDED')
),
ranked_rows AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY v.source_code
            ORDER BY v.stage_id DESC
        ) AS rn
    FROM valid_rows AS v
)
SELECT
    stage_id,
    source_code,
    customer_ref,
    gross_value,
    ordered_on,
    normalized_status,
    normalized_channel
FROM ranked_rows
WHERE rn = 1
ORDER BY source_code;
```

Expected output:

| source_code | stage_id | customer_ref | gross_value | normalized_status |
|---|---:|---:|---:|---|
| ORD-A101 | **1007** | 1 | 120.000 | PAID |
| ORD-A102 | 1002 | 1 | 200.000 | PAID |
| ORD-B103 | 1003 | 2 | 90.000 | PENDING |
| ORD-B109 | 1009 | 2 | 110.000 | PAID |
| ORD-C104 | 1004 | 3 | 80.000 | PAID |
| ORD-C108 | 1008 | 3 | 70.000 | REFUNDED |

There are **6 distinct order codes**; only one row is chosen per code.

**Picking the largest `stage_id` is purely an illustrative policy.** In real systems, a later-imported row is not always more authoritative. You may need to prioritize `verified_at`, source version, approval status, or effective date. Without a clear rule, never blindly assume `MAX(stage_id)` is “best.”

### 6.1. Filter Then Rank, or Rank Then Filter?

In our example, we **filter valid rows first**, then pick the highest `stage_id` among the valid subset.

If the business rule were “pick the **latest** import, and if that latest import is invalid, **reject the whole order code**,” the flow would flip: rank all imports first, then validate the chosen row. The two approaches produce different results whenever the latest row is malformed.

Define the exact policy before choosing the processing order.

## 7. Complete INSERT INTO SELECT Statement

After previewing the target dataset, insert using that same intermediate source:

```sql
WITH valid_rows AS (
    SELECT
        s.stage_id,
        s.source_code,
        s.customer_ref,
        s.gross_value,
        s.ordered_on,
        UPPER(BTRIM(s.source_state)) AS normalized_status,
        COALESCE(
            NULLIF(UPPER(BTRIM(s.sales_channel)), ''),
            'UNKNOWN'
        ) AS normalized_channel
    FROM lesson264_stage_orders AS s
    JOIN lesson264_customers AS c
        ON c.customer_id = s.customer_ref
    WHERE s.batch_id = 'NOV26'
      AND s.is_accepted = TRUE
      AND s.gross_value >= 0
      AND UPPER(BTRIM(s.source_state))
          IN ('PAID', 'PENDING', 'REFUNDED')
),
ranked_rows AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY v.source_code
            ORDER BY v.stage_id DESC
        ) AS rn
    FROM valid_rows AS v
)
INSERT INTO lesson264_orders (
    external_order_code,
    customer_id,
    order_date,
    amount,
    order_status,
    sales_channel,
    source_stage_id
)
SELECT
    r.source_code,          -- 1 → external_order_code.
    r.customer_ref,         -- 2 → customer_id.
    r.ordered_on,           -- 3 → order_date.
    r.gross_value,          -- 4 → amount.
    r.normalized_status,    -- 5 → order_status.
    r.normalized_channel,   -- 6 → sales_channel.
    r.stage_id              -- 7 → source_stage_id.
FROM ranked_rows AS r
WHERE r.rn = 1
ON CONFLICT (external_order_code) DO NOTHING
RETURNING
    order_id,
    external_order_code,
    customer_id,
    source_stage_id,
    amount;
```

This is **one single `WITH ... INSERT ... SELECT ... RETURNING` statement**. Do not put a semicolon between the `WITH` clause and `INSERT`.

### 7.1. Exact Positional Mapping

| Position | Target Column in `INSERT INTO (...)` | Expression in `SELECT` | Expected Type |
|---:|---|---|---|
| 1 | `external_order_code` | `r.source_code` | String |
| 2 | `customer_id` | `r.customer_ref` | Integer, foreign key |
| 3 | `order_date` | `r.ordered_on` | `DATE` |
| 4 | `amount` | `r.gross_value` | `NUMERIC(12,2)` |
| 5 | `order_status` | `r.normalized_status` | Allowed status string |
| 6 | `sales_channel` | `r.normalized_channel` | Non-`NULL` string |
| 7 | `source_stage_id` | `r.stage_id` | Integer referencing staging |

Two target columns are **omitted from the list**:

- `order_id` receives its auto-generated value from `IDENTITY`.
- `imported_at` receives `DEFAULT CURRENT_TIMESTAMP`.

Do not include those two columns in `SELECT`.

### 7.2. Result When the Target Table Is Empty

The insert proposes **6 rows**:

- `ORD-A101` → stage 1007.
- `ORD-A102` → stage 1002.
- `ORD-B103` → stage 1003.
- `ORD-B109` → stage 1009.
- `ORD-C104` → stage 1004.
- `ORD-C108` → stage 1008.

Total amount of selected valid rows:

\[
120000+200000+90000+110000+80000+70000=670000.
\]

Verify:

```sql
SELECT
    COUNT(*) AS imported_orders,
    SUM(amount) AS imported_amount
FROM lesson264_orders;
```

If the table started empty with no other writes, the result is **6 orders** and **670,000**.

### 7.3. Do Not Guess order_id

`order_id` is `GENERATED ALWAYS AS IDENTITY`. Its exact numeric values depend on sequence state and prior insert attempts. **Never assume** `ORD-A101` necessarily gets `order_id = 1` or that IDs are contiguous.

DBMSs can consume sequence values during failed, conflicting, or rolled-back inserts. Use `RETURNING` or query by the **unique source code** to learn the actual assigned ID.

### 7.4. RETURNING Output Has No Guaranteed Ordering

In the example, `RETURNING` returns the rows actually inserted. To display them ordered by `external_order_code`, **query the table afterward**:

```sql
SELECT
    order_id,
    external_order_code,
    customer_id,
    amount,
    order_status,
    source_stage_id
FROM lesson264_orders
ORDER BY external_order_code;
```

Do not rely on `ORDER BY` in the source `SELECT` to infer identity allocation order or `RETURNING` display order.

## 8. Why Can It Be Re-Run Without Creating Duplicates?

The insert in Section 7 uses:

```sql
ON CONFLICT (external_order_code) DO NOTHING
```

This is **PostgreSQL** syntax. When the target table already has a row with a matching `external_order_code`, PostgreSQL skips inserting the conflicting row. Once the table holds all six orders, re-running the exact same statement:

- Does not create six duplicate orders.
- `RETURNING` emits no new rows for already-existing codes.
- `COUNT(*)` remains 6 if no other writes happened.

This helps make imports **idempotent**: re-running the same input does not inflate duplicate records per business key.

### 8.1. DO NOTHING Does Not Mean Automatic Data Refresh

If a later batch brings a revised `amount` for an existing `external_order_code`, `DO NOTHING` **leaves the old target record untouched**. That works for immutable records (like finalized orders) but is wrong when snapshots must be updated.

If updates are needed, see `ON CONFLICT DO UPDATE` below. Never switch to overwriting without specifying **which source data is authorized to overwrite existing records**.

### 8.2. Use the Right UNIQUE Key

`ON CONFLICT (external_order_code)` relies on a matching unique constraint on the target table. If external codes are only unique **within each store**, the table needs a composite unique key like `UNIQUE(store_id, external_order_code)`, and conflict detection must target both columns.

Making a unique key too broad can merge distinct orders; making it too narrow fails to catch duplicate imports.

### 8.3. ON CONFLICT Does Not Replace Source Validation

If the source contains two rows with the same code but different values and you skip deduplication beforehand, `DO NOTHING` may insert **one of the source rows** and skip the other—yet **you cannot rely on unspecified order to guarantee the right one wins**.

Therefore, the standard pipeline is:

1. Validate and filter eligible rows.
2. Pick exactly one representative source row per business rules.
3. Insert into a target table protected by `UNIQUE`.
4. Apply conflict handling matching your update policy.

## 9. Distinguishing DEFAULT, NULL, and Omitted Columns in INSERT

This is a frequent point of confusion in column mapping.

The target table has:

```sql
sales_channel VARCHAR(30) NOT NULL DEFAULT 'UNKNOWN',
imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

### 9.1. Omitting the Target Column from the List

If `sales_channel` is omitted from `INSERT INTO (...)`, its default value applies:

```sql
-- Illustrative pattern; use a new non-existing order code if executing.
INSERT INTO lesson264_orders (
    external_order_code,
    customer_id,
    order_date,
    amount,
    order_status,
    source_stage_id
)
SELECT
    s.source_code,
    s.customer_ref,
    s.ordered_on,
    s.gross_value,
    UPPER(BTRIM(s.source_state)),
    s.stage_id
FROM lesson264_stage_orders AS s
WHERE s.stage_id = 1002;
```

**Note:** In our lesson data, if you already ran Section 7's import, `ORD-A102` and `source_stage_id = 1002` already exist in the target; re-running the snippet above **will hit a UNIQUE conflict**. Its purpose is solely to demonstrate that **omitting `sales_channel` triggers the table's default value**—not to demonstrate re-importing an existing order.

### 9.2. Supplying NULL Does Not Trigger DEFAULT

If you write:

```sql
INSERT INTO lesson264_orders (..., sales_channel, ...)
SELECT ..., NULL, ...;
```

that proposes inserting **`NULL`** into `sales_channel`, not “skipping the column.” Since `sales_channel` is `NOT NULL`, the insert is rejected unless another mechanism transforms it.

To map blank source channels to `'UNKNOWN'`, write an explicit expression:

```sql
COALESCE(
    NULLIF(UPPER(BTRIM(s.sales_channel)), ''),
    'UNKNOWN'
)
```

### 9.3. DEFAULT Can Be Used in INSERT VALUES

```sql
-- Illustrative INSERT VALUES syntax; do not re-run with the same key.
INSERT INTO lesson264_mapping_demo (code, label, quantity)
VALUES ('P-200', 'Notebook', 1);
```

When a target column with a `DEFAULT` is omitted from the list, it takes its default automatically. In `INSERT ... SELECT`, the cleanest and most portable approach is to **omit columns that should use DEFAULT from the target column list**, rather than trying to write `DEFAULT` as an ordinary expression inside `SELECT`. Support for the `DEFAULT` keyword in insert expressions varies across DBMSs.

### 9.4. Identity and Generated Columns

The target table uses `order_id BIGINT GENERATED ALWAYS AS IDENTITY`. Normally, you **never insert source values into this column**. PostgreSQL offers `OVERRIDING SYSTEM VALUE` for special migration cases, which should not be used when importing staging orders that need fresh internal keys.

Distinguish two identifiers:

- `external_order_code`: business/source code for order recognition and re-import idempotency.
- `order_id`: internal key assigned by the target table, unrelated to source IDs or row numbers.

## 10. Data Type Conversions and Expressions in SELECT

Source and target do not need identical raw formats, but conversions must be **meaningful and valid**.

### 10.1. Renaming and Computing Values

Suppose the source has `qty` and `unit_price`, and the target expects `total_amount`:

```sql
-- Design pattern; assumes source_lines and target_lines exist.
INSERT INTO target_lines (
    source_line_id,
    total_amount
)
SELECT
    s.line_id,
    s.qty * s.unit_price
FROM source_lines AS s;
```

Here `total_amount` is **computed from source columns**, not copied verbatim from a same-named column.

### 10.2. CASTing Strings to Numbers or Dates

In many import files, money and dates arrive initially as text:

```sql
WITH raw_data (raw_code, raw_amount, raw_date) AS (
    VALUES (
        'ORD-TEST-1',
        '125000.50',
        '2026-11-07'
    )
)
SELECT
    raw_code,
    CAST(raw_amount AS NUMERIC(12, 2)) AS amount,
    CAST(raw_date AS DATE) AS order_date
FROM raw_data;
```

The result yields proper `NUMERIC(12,2)` and `DATE` values.

PostgreSQL also supports:

```sql
raw_amount::NUMERIC(12, 2)
raw_date::DATE
```

The `::` operator is PostgreSQL syntax and does not work identically in every DBMS.

**Important:** if a string holds `'not-a-number'` or an invalid date like `'2026-02-30'`, casting aborts the entire `INSERT SELECT`. Never assume `CAST` magically “fixes dirty raw data.”

### 10.3. Validate Data Before Casting

For raw text feeds, a reliable workflow typically involves:

1. Preserve raw values for lineage/debugging.
2. Normalize whitespace, delimiters, and character encoding.
3. Validate formats and value ranges using reliable checks.
4. Separate valid rows from rejected rows.
5. Cast and insert only validated rows.
6. Log rejection reasons for remediation.

An expression like `CASE WHEN raw_value ~ 'regex' THEN CAST(...)` helps with simple patterns in PostgreSQL, yet **regex cannot validate every calendar date**, and SQL expression evaluation order must not be assumed to execute strictly sequentially like procedural code. Complex ingestion often calls for validation functions, multi-stage staging tables, or application-side parsing.

### 10.4. Normalizing Statuses with CASE

If the source system uses different status codes than the target:

```sql
CASE UPPER(BTRIM(s.source_state))
    WHEN 'PAID' THEN 'PAID'
    WHEN 'PENDING' THEN 'PENDING'
    WHEN 'REFUND' THEN 'REFUNDED'
    WHEN 'REFUNDED' THEN 'REFUNDED'
    ELSE NULL
END
```

This mapping can sit inside `SELECT` prior to `INSERT`. If it returns `NULL` for a `NOT NULL` target column, the insert fails; filter unmapped rows proactively or route them to a rejection table.

Never silently coerce unknown statuses to `'PAID'` just to make the SQL succeed, as that corrupts business data.

### 10.5. Rounding Rules and Currency Units

If the source stores amounts in single currency units while the target stores thousands, document conversions like `s.amount / 1000` clearly. For monetary values, use exact numeric types like `NUMERIC/DECIMAL` with explicit rounding rules; avoid floating-point numbers whenever accounting precision matters.

**Column mapping is not just renaming—it is a contract for value transformation and units of measure.**

## 11. Foreign Keys, CHECK, UNIQUE, and NOT NULL During INSERT SELECT

`INSERT SELECT` **never bypasses target table constraints**.

### 11.1. Foreign Keys

If `customer_id = 999` does not exist in `lesson264_customers`, inserting into `lesson264_orders.customer_id` violates the foreign key (absent special DBMS configurations not present here).

In our standard import, we JOIN `lesson264_customers` to **filter out rows with unknown customers upfront**. Even so, a JOIN alone cannot replace an FK constraint when data changes concurrently; the target FK remains the final safeguard.

### 11.2. CHECK amount >= 0

Staging row `1013` has `gross_value = -10000`. Inserting it into `amount` with `CHECK (amount >= 0)` gets rejected. Our `SELECT` filters `s.gross_value >= 0` to keep bad rows out of the write step.

### 11.3. Status CHECK

Staging row `1012` has `source_state = 'UNKNOWN'`, which is outside the three allowed target values. The status filter removes it before insertion.

### 11.4. Order Code UNIQUE

Staging rows `1001` and `1007` both carry `ORD-A101`. `UNIQUE` prevents inserting both into the target. The `ROW_NUMBER` step picks **1007** per our lesson policy before feeding rows into `INSERT`.

### 11.5. NOT NULL

Target column `customer_id` requires a non-null value. If staging has `customer_ref NULL`, an inner join on customer ID finds no match. If you skip filtering and still attempt to insert `NULL`, `NOT NULL` blocks the write.

**Principle:** use validation/normalization steps to decide **which rows belong in the import**; keep database constraints on the target table to guard consistency across all write paths.

## 12. Inspecting Rejected Rows and Recording Reasons

A system should never silently drop bad rows and claim a batch succeeded completely. With staging, produce a report of **rows that were not accepted**.

Example diagnostic query for batch `NOV26`:

```sql
SELECT
    s.stage_id,
    s.source_code,
    CASE
        WHEN s.is_accepted = FALSE
            THEN 'NOT_ACCEPTED'
        WHEN s.customer_ref IS NULL
          OR c.customer_id IS NULL
            THEN 'UNKNOWN_CUSTOMER'
        WHEN s.gross_value < 0
            THEN 'NEGATIVE_AMOUNT'
        WHEN UPPER(BTRIM(s.source_state))
             NOT IN ('PAID', 'PENDING', 'REFUNDED')
            THEN 'INVALID_STATUS'
        ELSE 'ELIGIBLE_BEFORE_DEDUP'
    END AS validation_result
FROM lesson264_stage_orders AS s
LEFT JOIN lesson264_customers AS c
    ON c.customer_id = s.customer_ref
WHERE s.batch_id = 'NOV26'
ORDER BY s.stage_id;
```

Notable results:

| stage_id | validation_result |
|---:|---|
| 1005 | NOT_ACCEPTED |
| 1010 | NOT_ACCEPTED |
| 1011 | UNKNOWN_CUSTOMER |
| 1012 | INVALID_STATUS |
| 1013 | NEGATIVE_AMOUNT |

Both `1001` and `1007` show `ELIGIBLE_BEFORE_DEDUP` prior to choosing one representative per order code; the diagnostic query above **does not yet reflect duplicate suppression**.

A complete ingestion system typically distinguishes:

- **Rejected as invalid.**
- **Already present in the target table.**
- **Valid source row not chosen as the representative.**
- **Newly inserted.**
- **Updated in the target table.**

These statuses carry distinct operational meanings. `DO NOTHING` only prevents inserting conflicting rows—it **does not automatically generate batch audit reports**.

### 12.1. Watch Out for Filter Predicates and Three-Valued Logic

For instance, `s.gross_value >= 0` evaluates to `UNKNOWN` if `gross_value` is `NULL`. Our sample staging table declares `gross_value NOT NULL`, but other sources may require explicit `IS NOT NULL` checks.

For nullable `BOOLEAN` flags, `WHERE is_accepted = TRUE` excludes `NULL`. That usually matches “import only accepted rows.” Never write predicates like `is_accepted <> FALSE` without checking how `NULL` behaves.

## 13. INSERT SELECT from Multiple Tables Using JOIN

The source of `INSERT SELECT` does not have to be a single table. It can be a `JOIN` query:

```sql
INSERT INTO some_target (
    customer_id,
    customer_name,
    order_count
)
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id)
FROM lesson264_customers AS c
LEFT JOIN lesson264_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name;
```

This is a **design pattern**—do not run it directly since `some_target` does not exist.

Key concerns:

- A `JOIN` can produce multiple rows per entity.
- `GROUP BY` must match the exact **grain** of the target table.
- If you want one row **per customer**, the `SELECT` output must have one row **per `customer_id`**.
- Against a target table with `UNIQUE(customer_id)`, an accidental fan-out `JOIN` causes conflicts.

### 13.1. Avoid Double-Counting Amounts When Joining Multiple One-to-Many Relations

Suppose you have:

- `orders`: one row per order.
- `order_items`: many line items per order.
- `payments`: many payments per order.

Joining both `orders → order_items` and `orders → payments` at once and then computing `SUM(order_total)` multiplies totals by the Cartesian combinations across the two child tables.

CTEs let you **pre-aggregate each child table to one row per join key** before inserting into the summary table:

```sql
-- Design example: assumes the source/target tables listed below exist.
WITH items_by_order AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_amount
    FROM order_items
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        SUM(paid_amount) AS paid_amount
    FROM payments
    GROUP BY order_id
)
INSERT INTO order_finance_summary (
    order_id,
    item_amount,
    paid_amount
)
SELECT
    o.order_id,
    COALESCE(i.item_amount, 0),
    COALESCE(p.paid_amount, 0)
FROM orders AS o
LEFT JOIN items_by_order AS i
    ON i.order_id = o.order_id
LEFT JOIN payments_by_order AS p
    ON p.order_id = o.order_id;
```

Here each CTE produces at most **one row per `order_id`**, preventing row multiplication when joining back to `orders`.

**Before every `INSERT SELECT`, define what one source row represents**; the target table should share that same grain.

## 14. Building an Archive Table with INSERT SELECT

Another practical example is copying **imported PAID orders** into a reporting archive table.

### 14.1. Create the Archive Table

```sql
CREATE TABLE lesson264_paid_archive (
    archive_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    archived_code VARCHAR(30) NOT NULL UNIQUE,
    archived_customer_id INTEGER NOT NULL,
    archived_on DATE NOT NULL,
    archived_amount NUMERIC(12, 2) NOT NULL,
    archived_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

In this table, column names **differ from `lesson264_orders`** and `archive_id` is auto-generated.

### 14.2. Insert PAID Orders via SELECT

After populating `lesson264_orders` in Section 7:

```sql
INSERT INTO lesson264_paid_archive (
    archived_code,
    archived_customer_id,
    archived_on,
    archived_amount
)
SELECT
    o.external_order_code,
    o.customer_id,
    o.order_date,
    o.amount
FROM lesson264_orders AS o
WHERE o.order_status = 'PAID'
ON CONFLICT (archived_code) DO NOTHING
RETURNING
    archive_id,
    archived_code,
    archived_amount;
```

The initial insert produces **4 PAID orders**:

| archived_code | archived_amount |
|---|---:|
| ORD-A101 | 120.000 |
| ORD-A102 | 200.000 |
| ORD-B109 | 110.000 |
| ORD-C104 | 80.000 |

Total archived amount:

\[
120000+200000+110000+80000=510000.
\]

The two columns `archive_id` and `archived_at` are omitted from the target list, so they receive auto-generated/default values.

### 14.3. Verify After Inserting

```sql
SELECT
    COUNT(*) AS archived_paid_orders,
    SUM(archived_amount) AS archived_paid_amount
FROM lesson264_paid_archive;
```

With the sample data loaded once, the result is **4** and **510,000**.

Re-running `INSERT ... ON CONFLICT DO NOTHING` adds no duplicate codes. Remember that **this archive table is a point-in-time snapshot**, not a live view that auto-updates when `lesson264_orders` changes.

### 14.4. Does Archiving Delete Rows from the Source Table?

**No.** `INSERT INTO archive SELECT ... FROM orders` **copies** selected rows; it never deletes rows from the source table automatically.

If business rules require “moving” rows (archiving then purging the source), build explicit transaction boundaries, locks, and integrity checks. Never assume `INSERT SELECT` removed source rows, and never run `DELETE` hastily without verifying the archive first.

## 15. INSERT SELECT with GROUP BY: Storing Aggregated Metrics

The `SELECT` feeding `INSERT` can be an aggregate query.

Suppose we want to store **order counts and revenue by status** after importing.

### 15.1. Create the Summary Table

```sql
CREATE TABLE lesson264_status_summary (
    summary_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_status VARCHAR(20) NOT NULL UNIQUE,
    order_count INTEGER NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### 15.2. Insert GROUP BY Results

```sql
INSERT INTO lesson264_status_summary (
    order_status,
    order_count,
    total_amount
)
SELECT
    o.order_status,
    COUNT(*)::INTEGER AS order_count,
    SUM(o.amount) AS total_amount
FROM lesson264_orders AS o
GROUP BY o.order_status
ON CONFLICT (order_status) DO NOTHING
RETURNING
    order_status,
    order_count,
    total_amount;
```

When `lesson264_orders` holds the six orders from Section 7, the result is:

| order_status | order_count | total_amount |
|---|---:|---:|
| PAID | 4 | 510.000 |
| PENDING | 1 | 90.000 |
| REFUNDED | 1 | 70.000 |

`GROUP BY` produces **one source row per status**, matching the target's `UNIQUE(order_status)` constraint.

### 15.3. Why Understand COUNT's Return Type?

In PostgreSQL, `COUNT(*)` returns `BIGINT`. Our sample table declared `order_count INTEGER`, so the example casts:

```sql
COUNT(*)::INTEGER
```

For small datasets, that works fine. In large systems, counts can exceed `INTEGER` range. **Design `order_count` as `BIGINT`** whenever large row volumes are possible, rather than casting blindly.

### 15.4. Watch Out for Periodic Summary Tables

If you want summaries by **month and status**, the target key typically needs `(month_start, order_status)`, not `order_status` alone. A table with only `UNIQUE(order_status)` cannot store separate rows across multiple months.

Columns defining the **report grain** must appear in both the target table's key and the source query's `GROUP BY`.

## 16. INSERT SELECT from UNION ALL and Multiple Sources

You can insert rows combined from multiple sources via `UNION ALL`. Keep in mind that **the `SELECT` branches of a `UNION` also align columns positionally** and must have compatible types.

Self-contained example just to preview the combined source:

```sql
WITH web_orders (source_code, customer_id, amount) AS (
    VALUES
        ('WEB-1', 1, 50000::NUMERIC),
        ('WEB-2', 2, 70000::NUMERIC)
),
store_orders (store_code, customer_ref, total_amount) AS (
    VALUES
        ('STORE-1', 3, 100000::NUMERIC)
),
unified AS (
    SELECT
        source_code AS external_code,
        customer_id,
        amount,
        'WEB' AS channel
    FROM web_orders

    UNION ALL

    SELECT
        store_code,
        customer_ref,
        total_amount,
        'STORE'
    FROM store_orders
)
SELECT
    external_code,
    customer_id,
    amount,
    channel
FROM unified
ORDER BY external_code;
```

This outputs **3 rows** with uniform columns. When using it as an `INSERT` source, add the matching target column list.

`UNION ALL` keeps all rows from both branches without deduplicating. `UNION` removes duplicates across **every selected column**, rather than picking the best record per business key. If two sources can send the same order code, apply explicit source-priority rules before `INSERT` and keep a `UNIQUE` key on the target.

### 16.1. Example Inserting Two SELECTs into mapping_demo

```sql
INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    'W-1',
    'Web Item',
    2

UNION ALL

SELECT
    'S-1',
    'In-Store Item',
    3;
```

This is a single `INSERT SELECT` using `UNION ALL` as its source. Running it again inserts identical records because `lesson264_mapping_demo` **has no `UNIQUE` constraint on `code`**. In real tables, define proper keys to prevent duplicates.

## 17. How WHERE, JOIN, and LIMIT Affect Inserted Row Counts

### 17.1. WHERE Can Result in Zero Inserted Rows

```sql
INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    'P-NONE',
    'Never Inserted',
    1
WHERE 1 = 0;
```

This statement is valid in PostgreSQL yet **inserts zero rows**, because the source `SELECT` yields 0 rows.

This is not a syntax error. If your application expects at least one row, **check the affected row count**, `RETURNING` rows, or reconcile after writing.

### 17.2. One-to-Many JOINs Can Multiply Source Rows

```sql
-- Design pattern: source has one parent and multiple child rows.
INSERT INTO target_table (parent_id, amount)
SELECT
    p.parent_id,
    p.amount
FROM parent_table AS p
JOIN child_table AS c
    ON c.parent_id = p.parent_id;
```

If a `parent` has 3 `child` rows, the same `p.amount` is proposed **3 times**. When you want **one row per parent**, ask:

- Do you even need to join `child_table`?
- If only checking child existence, use `EXISTS`.
- If you need child counts/totals, `GROUP BY` the parent key.
- If you need one representative child, pick one via `ROW_NUMBER`/`LATERAL` before joining.

### 17.3. LIMIT Caps Source Rows, Not Target ID Order

PostgreSQL lets you limit source rows:

```sql
SELECT
    stage_id,
    source_code,
    gross_value
FROM lesson264_stage_orders
WHERE batch_id = 'NOV26'
ORDER BY gross_value DESC, stage_id DESC
LIMIT 3;
```

This preview shows the “top three highest-amount source rows” **before deduplication and full validation**.

In an actual `INSERT SELECT`, apply `ORDER BY ... LIMIT` after filtering valid rows and picking one row per source key. Without `ORDER BY`, “the first three rows” is nondeterministic. When ties are possible on `gross_value`, include a tie-breaker like `stage_id`.

**Never rely on source `ORDER BY` to infer `IDENTITY` allocation order or pipeline return order.** Always reconcile via business keys and `RETURNING`.

## 18. Transactions: Test Insert, Inspect Results, and ROLLBACK

For substantial data imports, practice testing inside a transaction before committing permanently.

Example testing a copy into `lesson264_mapping_demo`:

```sql
BEGIN;

INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    'TX-1',
    'Test Row',
    10;

SELECT
    code,
    label,
    quantity
FROM lesson264_mapping_demo
WHERE code = 'TX-1';

ROLLBACK;
```

Inside the same transaction, `SELECT` sees the newly inserted row. After `ROLLBACK`, the test row is discarded.

For production operations:

- Decide **whether all rows must succeed together**.
- Use transactions compatible with your DBMS and storage engine.
- Check row counts before and after insertion.
- Log batch IDs, timestamps, and source keys for traceability.
- Define how constraint violations are handled.
- Never assume sequences/identities rewind to old values after rollback.

### 18.1. Statement Atomicity of an INSERT

For standard PostgreSQL transactional tables, if an `INSERT SELECT` hits an unhandled constraint error, **the entire statement's effects are undone** and the transaction enters an error state until rolled back. It does not “keep 5 rows and skip the 6th.”

However, **do not assume every DBMS and storage engine offers identical guarantees**. In MySQL, transactional engines like InnoDB differ from non-transactional engines. Some dedicated bulk tools also offer row-level error skipping or logging modes. Read your engine's documentation before designing error recovery.

### 18.2. Splitting Very Large Batches

A multi-million-row batch may require chunking, batching, or dedicated bulk tools. When splitting into batches, ensure:

- Each row is identified by a **unique, stable key**.
- You do not paginate using an unstable sort order.
- Source checkpoints and safe re-run capability exist.
- Concurrent source changes cannot cause skipped or duplicated rows.
- Each batch has clear transaction boundaries and error reporting.

`INSERT SELECT` remains valuable, though massive volumes may call for a different ingestion architecture.

## 19. Is NOT EXISTS Enough to Prevent Duplicate Imports?

A common pattern:

```sql
INSERT INTO lesson264_paid_archive (
    archived_code,
    archived_customer_id,
    archived_on,
    archived_amount
)
SELECT
    o.external_order_code,
    o.customer_id,
    o.order_date,
    o.amount
FROM lesson264_orders AS o
WHERE o.order_status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM lesson264_paid_archive AS a
      WHERE a.archived_code = o.external_order_code
  );
```

Idea: propose only codes not yet in the archive.

**However, `NOT EXISTS` alone is not enough to prevent duplicates under concurrent transactions.** Two transactions can simultaneously see that a code is absent and both attempt to insert it. A `UNIQUE(archived_code)` constraint is the decisive safeguard, paired with conflict handling, isolation, or locking as needed.

Moreover, `NOT EXISTS` against the target table does not solve **two rows with the same code inside the `SELECT` source itself**. Deduplicate the source **and** enforce `UNIQUE` on the target.

### 19.1. A Stronger PostgreSQL Pattern

```sql
INSERT INTO lesson264_paid_archive (
    archived_code,
    archived_customer_id,
    archived_on,
    archived_amount
)
SELECT
    o.external_order_code,
    o.customer_id,
    o.order_date,
    o.amount
FROM lesson264_orders AS o
WHERE o.order_status = 'PAID'
ON CONFLICT (archived_code) DO NOTHING;
```

`UNIQUE` paired with `ON CONFLICT` handles key conflicts at the DBMS level. Even so, you must still define **which row is authoritative**, **whether stale data needs updating**, and **how batch outcomes are recorded**.

## 20. When You Want to Update Existing Codes: UPSERT

In PostgreSQL, `INSERT SELECT` can be combined with `ON CONFLICT ... DO UPDATE`.

**Design pattern example**, assuming a batch may resend updated values for an existing order code:

```sql
-- Use only after validating, deduplicating source rows by
-- external_order_code, and defining an overwrite policy.
INSERT INTO lesson264_orders AS target (
    external_order_code,
    customer_id,
    order_date,
    amount,
    order_status,
    sales_channel,
    source_stage_id
)
SELECT
    r.source_code,
    r.customer_ref,
    r.ordered_on,
    r.gross_value,
    r.normalized_status,
    r.normalized_channel,
    r.stage_id
FROM some_valid_deduplicated_rows AS r
ON CONFLICT (external_order_code)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    order_date = EXCLUDED.order_date,
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    sales_channel = EXCLUDED.sales_channel,
    source_stage_id = EXCLUDED.source_stage_id
WHERE
    target.source_stage_id < EXCLUDED.source_stage_id;
```

Here `some_valid_deduplicated_rows` is a **hypothetical validated, deduplicated source**, not a table created in the practice setup. This snippet shows how to structure `ON CONFLICT DO UPDATE`, not a complete standalone statement to run as-is.

- `EXCLUDED` in PostgreSQL represents the conflicting values **proposed for insertion**.
- `target` is an alias for the target table.
- `WHERE target.source_stage_id < EXCLUDED.source_stage_id` allows updates only when the staging ID is newer under our **sample policy**.

**Important limitation:** a larger `stage_id` does not always mean a more trustworthy or chronologically newer event. If your business policy depends on `effective_at`, verification status, or source version, adjust the `WHERE` condition accordingly.

### 20.1. Deduplicate the Source Before UPSERT

In PostgreSQL, a single `INSERT ... ON CONFLICT DO UPDATE` statement cannot update **the same target row multiple times** due to duplicate keys in the source without triggering an error about affecting the same row twice. Therefore, **selecting a single source row per conflict key beforehand** remains mandatory.

### 20.2. UPSERT Is Not Identical to MERGE Across DBMSs

Other DBMSs have different mechanisms:

- PostgreSQL: `ON CONFLICT`; modern versions also support `MERGE`.
- MySQL: `ON DUPLICATE KEY UPDATE` with its own rules.
- SQL Server: `MERGE` and custom `UPDATE`/`INSERT` patterns, requiring attention to concurrency.
- SQLite: `ON CONFLICT` UPSERT in supporting versions.
- Oracle: `MERGE`, with different syntax and behavior from PostgreSQL.

Do not copy PostgreSQL's `EXCLUDED` syntax verbatim to other engines.

## 21. INSERT ... RETURNING to See Exactly What Was Inserted

PostgreSQL supports:

```sql
INSERT INTO some_table (...)
SELECT ...
RETURNING ...;
```

`RETURNING` is valuable for:

- Capturing internal keys generated on insert.
- Seeing **which rows were actually inserted or updated** in a statement.
- Writing audit logs or driving follow-up application steps.
- Avoiding guesses at `IDENTITY` values or unsafe “select last ID” queries.

With the mapping demo table:

```sql
INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    'R-1',
    'RETURNING Test Row',
    1
RETURNING
    code,
    label,
    quantity;
```

This inserts one row and returns it immediately.

### 21.1. RETURNING and DO NOTHING

If `ON CONFLICT DO NOTHING` skips a row, that row **does not appear in `RETURNING`**. Consequently, `RETURNING` may return fewer rows than the source `SELECT` proposed.

If you need to know why individual rows were not inserted, build source auditing, conflict tracking, and batch reporting—do not rely on `RETURNING` alone.

### 21.2. Not Every DBMS Has Identical RETURNING Syntax

SQL Server normally uses `OUTPUT inserted...`. Oracle has `RETURNING` forms with different scopes/usage by DML type. SQLite `RETURNING` support depends on version. For cross-DBMS `INSERT SELECT` pipelines, verify each engine's post-write retrieval syntax.

## 22. Checks Before and After INSERT

A solid workflow separates **pre-write candidate validation** from **post-write target verification**.

### 22.1. Before Writing: Check Counts and Unique Keys

After building the `valid_rows` and `ranked_rows` CTEs, run a `SELECT` to inspect the chosen keys:

```sql
-- Final SELECT extending the CTEs defined in Section 6.
SELECT
    source_code,
    stage_id,
    customer_ref,
    gross_value,
    normalized_status
FROM ranked_rows
WHERE rn = 1
ORDER BY source_code;
```

**This `SELECT` is a continuation of the CTEs from Section 6**, not a standalone statement after a semicolon. To run it alone, include the CTE definitions above it.

Questions to verify:

- Is there exactly **one row per business key**?
- Does the valid row count match the expected accepted source records?
- Are any rows showing wrong status, customer, or currency unit?
- Did the `WHERE` filter accidentally drop an event the business actually needs?

### 22.2. After Writing: Reconcile by Source Key

```sql
SELECT
    o.external_order_code,
    o.customer_id,
    o.order_date,
    o.amount,
    o.order_status,
    o.sales_channel,
    o.source_stage_id
FROM lesson264_orders AS o
ORDER BY o.external_order_code;
```

After a clean run on the sample data, you will see six source codes from Section 7, with `ORD-A101` linked to `source_stage_id = 1007`.

### 22.3. Reconcile Totals by Status

```sql
SELECT
    order_status,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM lesson264_orders
GROUP BY order_status
ORDER BY order_status;
```

Result:

| order_status | order_count | total_amount |
|---|---:|---:|
| PAID | 4 | 510.000 |
| PENDING | 1 | 90.000 |
| REFUNDED | 1 | 70.000 |

If totals mismatch, inspect **column mapping, filter predicates, deduplication, and prior writes**. Never patch mismatched totals by slapping `DISTINCT` onto amounts.

### 22.4. Watch Out for Zero-Row INSERTs

An `INSERT SELECT` returning 0 source rows is **syntactically successful** yet may represent a business failure. Batch loaders should track metrics:

- Staging rows read.
- Rows passing validation.
- Rows rejected as invalid.
- Rows suppressed as source duplicates.
- Rows proposed for insertion.
- Rows newly inserted.
- Rows skipped or updated on conflict.

Define each metric precisely before building an ingestion dashboard.

## 23. Can an INSERT SELECT Read Its Own Target Table?

Syntactically, many DBMSs allow referencing the target table inside the `SELECT` source of an `INSERT` to **clone or derive additional rows from the same table**, subject to engine-specific consistency rules.

General example:

```sql
-- Design example; do not run on a real table without clear key handling.
INSERT INTO some_table (new_code, amount)
SELECT
    old_code || '-COPY',
    amount
FROM some_table
WHERE some_condition;
```

Re-running without controlling new keys and source filters can create **cascading generations of copies**. `UNIQUE` constraints may also block subsequent runs.

For real cloning jobs, generate **deterministic new keys**, use strict filters, and wrap in transactions. Never assume every DBMS shares identical support, snapshot behavior, or restrictions when reading from the table being modified.

## 24. Comparing INSERT SELECT, CREATE TABLE AS SELECT, and MERGE

These three operations are often grouped together yet solve distinct problems.

| Statement | Primary Goal | Must Target Table Exist? | Key Takeaways |
|---|---|---|---|
| `INSERT INTO target(cols) SELECT ...` | **Add rows** to an existing table | **Yes** | Maps by target column list and `SELECT` position |
| `CREATE TABLE new_table AS SELECT ...` | **Create a new table** from query results | Usually **no** | Does not automatically copy all keys, constraints, triggers, or indexes |
| `MERGE` | Conditionally handle matched/not-matched rows | **Yes** | Syntax/behavior varies by DBMS; watch source duplicates and concurrency |
| `INSERT ... ON CONFLICT ...` | Insert or resolve key conflicts in PostgreSQL | **Yes** | Requires matching unique key/constraint and clear update policy |

When your goal is to **load `SELECT` results into an already constrained table**, `INSERT INTO ... SELECT` is the direct choice.

When your goal is to **create a brand-new table** from a query for exploration, `CREATE TABLE AS SELECT` is handy, though you must add keys and integrity constraints afterward if it becomes a business table.

## 25. Notes by DBMS

### 25.1. PostgreSQL

Common form:

```sql
INSERT INTO target (col1, col2)
SELECT expression1, expression2
FROM source
ON CONFLICT (unique_col) DO NOTHING
RETURNING unique_col;
```

PostgreSQL supports `WITH` before `INSERT`, `RETURNING`, `ON CONFLICT`, `IDENTITY` columns, and `::TYPE` casts.

**Verify exact `SELECT` expressions and conflict targets before porting to another DBMS.**

### 25.2. MySQL/MariaDB

The basic `INSERT INTO ... SELECT ...` structure is widely supported. Conflict handling uses mechanisms like `ON DUPLICATE KEY UPDATE` rather than PostgreSQL's `ON CONFLICT`. Boolean types, auto-increment behavior, and error handling depend on version, SQL mode, and storage engine.

### 25.3. SQL Server

T-SQL supports `INSERT INTO target (cols) SELECT ...`; auto-increment columns use `IDENTITY`, and returning inserted rows normally uses `OUTPUT inserted.column`. Do not use PostgreSQL's `RETURNING` or `ON CONFLICT` syntax directly.

### 25.4. SQLite

SQLite supports `INSERT INTO ... SELECT ...`, with its own typing rules and `ON CONFLICT` clauses. When combining `INSERT ... SELECT` with UPSERT in SQLite, certain queries may require an explicit `WHERE` clause in `SELECT` so the parser does not confuse a `JOIN`'s `ON` with `ON CONFLICT`. Check your SQLite version and docs for advanced syntax.

### 25.5. Oracle Database

Oracle supports `INSERT INTO ... SELECT ...`, while identity/sequence management, duplicate handling, and post-DML return syntax differ from PostgreSQL. `MERGE` is often used for conditional inserts/updates. Do not assume `ON CONFLICT`, `::TYPE`, or `RETURNING` behave identically to PostgreSQL.

**Most portable pattern:** explicitly declare the target column list, produce the exact matching number of expressions in `SELECT` in positional order, and let target table constraints validate the rows.

## 26. Common Mistakes in INSERT INTO SELECT

### Mistake 1. Assuming the DBMS Maps by Column Name

```sql
-- Source aliases label then code, while target expects code then label.
INSERT INTO lesson264_mapping_demo (code, label, quantity)
SELECT
    'Sample Item' AS label,
    'X-101' AS code,
    1 AS quantity;
```

`code` receives `'Sample Item'`. You must fix the **expression order**, not just change aliases.

### Mistake 2. Omitting the Target Column List

`INSERT INTO target SELECT * FROM source` breaks easily when schemas differ or evolve. Always declare target columns in an explicit order.

### Mistake 3. Target Column Count Differs from Source Expression Count

Listing 7 target columns while `SELECT` returns 6 or 8 expressions causes the statement to fail. Align the lists and exclude auto-generated columns from the source unless intentionally overriding.

### Mistake 4. Passing NULL Expecting DEFAULT to Apply

`NULL` is a value you explicitly propose to insert—not the same as omitting a column. On a `NOT NULL` column, the insert fails; use `COALESCE` or omit the column from the target list to get the default as needed.

### Mistake 5. Inserting Non-Existent Customer Keys into a Table with an FK

Row `customer_ref = 999` does not exist in the customers table. Validate upfront in staging and keep the FK on the target table to protect integrity.

### Mistake 6. Inserting Two Source Rows with the Same UNIQUE Key

Two source rows for `ORD-A101` need a deterministic selection rule before insertion. Full-row `DISTINCT` does not guarantee one row per key.

### Mistake 7. Confusing “Castable” with “Semantically Correct”

Two string columns can be swapped without any type error. An amount written into the wrong `NUMERIC` column also passes technical type checks. Always rely on a **business mapping table**.

### Mistake 8. Using a One-to-Many JOIN and Inserting Unwanted Duplicates

If the target expects one row per order while `SELECT` joins orders with line items, each order gets proposed multiple times. Pre-aggregate or pick one row at the target grain first.

### Mistake 9. Treating ON CONFLICT DO NOTHING as “Synchronized”

`DO NOTHING` preserves old data whenever a key already exists. If newer source data must update the target, define a `DO UPDATE` policy or separate sync flow.

### Mistake 10. Using NOT EXISTS and Dropping the UNIQUE Constraint

Two concurrent transactions can both observe an absent key. Keep `UNIQUE` and DBMS conflict handling—never trust pre-checks alone.

### Mistake 11. Assuming IDENTITY Has No Gaps

Sequence values can be consumed even when inserts fail or transactions roll back. Internal IDs are not guaranteed contiguous counters of inserted rows.

### Mistake 12. Failing to Check for Zero Source Rows

`INSERT SELECT` can succeed while inserting zero rows. Monitor both source row counts and affected rows to distinguish “no valid data” from “fully imported.”

### Mistake 13. Treating Source ORDER BY as an Auto-Generated ID Guarantee

Source `ORDER BY` controls which rows `LIMIT` selects, not a contract for ID assignment or `RETURNING` order. Reconcile using source keys.

### Mistake 14. Having No Recovery Plan When Moving Data

Multi-row inserts require transaction control, permissions, and re-run safety. Never delete source rows after `INSERT SELECT` until you verify the target data and have a rollback plan.

## 27. Practice Exercises with Solutions

The exercises below use the `lesson264_*` tables created in Sections 4, 14, and 15 unless noted otherwise. Exercises using `INSERT` modify data: practice in a test database and use transactions/rollback as needed.

### Exercise 1. Reading Positional Mapping

Statement:

```sql
INSERT INTO lesson264_mapping_demo (
    quantity,
    code,
    label
)
SELECT
    7,
    'P-301',
    'Document Folder';
```

**Question:** What value goes into each column?

**Solution:** `quantity = 7`, `code = 'P-301'`, `label = 'Document Folder'`. The target list differs from the table's physical column order yet maps **positionally with the three source expressions**.

### Exercise 2. Spotting a Logic Bug When Two Columns Are VARCHAR

```sql
INSERT INTO lesson264_mapping_demo (code, label, quantity)
SELECT
    'A4 Paper' AS product_label,
    'A4-100' AS product_code,
    5 AS qty;
```

**Solution:** The two strings are swapped: `code` gets `'A4 Paper'`, and `label` gets `'A4-100'`. Fix:

```sql
INSERT INTO lesson264_mapping_demo (code, label, quantity)
SELECT
    'A4-100',
    'A4 Paper',
    5;
```

`AS` only renames the source expression's **output heading**; it does not map by name.

### Exercise 3. Counting Eligible Staging Rows Before Deduplication

```sql
SELECT COUNT(*) AS valid_before_dedup
FROM lesson264_stage_orders AS s
JOIN lesson264_customers AS c
    ON c.customer_id = s.customer_ref
WHERE s.batch_id = 'NOV26'
  AND s.is_accepted = TRUE
  AND s.gross_value >= 0
  AND UPPER(BTRIM(s.source_state))
      IN ('PAID', 'PENDING', 'REFUNDED');
```

**Solution:** **7 rows.** Includes both `1001` and `1007` with code `ORD-A101`.

### Exercise 4. Deduplicating by source_code

```sql
WITH eligible AS (
    SELECT
        s.stage_id,
        s.source_code
    FROM lesson264_stage_orders AS s
    JOIN lesson264_customers AS c
        ON c.customer_id = s.customer_ref
    WHERE s.batch_id = 'NOV26'
      AND s.is_accepted = TRUE
      AND s.gross_value >= 0
      AND UPPER(BTRIM(s.source_state))
          IN ('PAID', 'PENDING', 'REFUNDED')
),
ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_code
            ORDER BY stage_id DESC
        ) AS rn
    FROM eligible AS e
)
SELECT
    source_code,
    stage_id
FROM ranked
WHERE rn = 1
ORDER BY source_code;
```

**Solution:** **6 rows**; `ORD-A101` selects `stage_id = 1007` under the highest-ID rule.

### Exercise 5. Populating Seven Target Columns from Seven Source Expressions

**Task:** Complete the mapping to insert selected staging rows into the target orders table, reusing the `ranked_rows` CTE from Section 7.

```sql
INSERT INTO lesson264_orders (
    external_order_code,
    customer_id,
    order_date,
    amount,
    order_status,
    sales_channel,
    source_stage_id
)
SELECT
    r.source_code,
    r.customer_ref,
    r.ordered_on,
    r.gross_value,
    r.normalized_status,
    r.normalized_channel,
    r.stage_id
FROM ranked_rows AS r
WHERE r.rn = 1
ON CONFLICT (external_order_code) DO NOTHING;
```

**Explanation:** The snippet above is the **`INSERT` portion continuing the `WITH valid_rows, ranked_rows` CTEs** from Section 7. If run standalone, redeclare both CTEs. This maps seven positional columns, while `order_id` and `imported_at` are auto-generated/defaulted by the target.

### Exercise 6. After Import, What Are Total Orders and Total Amount?

```sql
SELECT
    COUNT(*) AS order_count,
    COALESCE(SUM(amount), 0) AS total_amount
FROM lesson264_orders;
```

**Solution:** When the target started empty and Section 7 ran cleanly, the result is **6 orders**, **670000**. If prior or subsequent writes occurred, numbers may differ; reconcile by batch and source key.

### Exercise 7. Omitting a Column vs. Inserting NULL

Table `lesson264_orders` has `sales_channel NOT NULL DEFAULT 'UNKNOWN'`. Two cases:

- A: `INSERT INTO lesson264_orders (... without sales_channel ...) SELECT ...`.
- B: `INSERT INTO lesson264_orders (..., sales_channel, ...) SELECT ..., NULL, ...`.

**Solution:** A receives `'UNKNOWN'` from `DEFAULT` if other constraints pass. B attempts to write `NULL` and is rejected by `NOT NULL`. To turn missing source channels into `'UNKNOWN'` while keeping the column in the list, use an explicit `COALESCE`.

### Exercise 8. Which Rows Are Rejected as Invalid?

```sql
SELECT
    s.stage_id,
    s.source_code
FROM lesson264_stage_orders AS s
LEFT JOIN lesson264_customers AS c
    ON c.customer_id = s.customer_ref
WHERE s.batch_id = 'NOV26'
  AND (
      s.is_accepted = FALSE
      OR c.customer_id IS NULL
      OR s.gross_value < 0
      OR UPPER(BTRIM(s.source_state))
         NOT IN ('PAID', 'PENDING', 'REFUNDED')
  )
ORDER BY s.stage_id;
```

**Solution:** Stage IDs **1005, 1010, 1011, 1012, 1013**. Row 1006 belongs to `OCT26` and is outside the query scope. Row 1001 is valid but **not chosen as the representative** due to 1007 sharing its code; do not conflate duplicate suppression with validation errors.

### Exercise 9. Copying PAID Orders to Archive

```sql
INSERT INTO lesson264_paid_archive (
    archived_code,
    archived_customer_id,
    archived_on,
    archived_amount
)
SELECT
    external_order_code,
    customer_id,
    order_date,
    amount
FROM lesson264_orders
WHERE order_status = 'PAID'
ON CONFLICT (archived_code) DO NOTHING;
```

**Solution:** When the archive starts empty, **4 rows** are inserted with total amount **510000**. `archive_id` and `archived_at` receive auto-generated/default values.

### Exercise 10. Summarizing by Status with INSERT SELECT

```sql
INSERT INTO lesson264_status_summary (
    order_status,
    order_count,
    total_amount
)
SELECT
    order_status,
    COUNT(*)::INTEGER,
    SUM(amount)
FROM lesson264_orders
GROUP BY order_status
ON CONFLICT (order_status) DO NOTHING;
```

**Solution:** From the six sample orders: `PAID: 4, 510000`; `PENDING: 1, 90000`; `REFUNDED: 1, 70000`. The source query uses `GROUP BY order_status` to yield one row per status.

### Exercise 11. Why Is NOT EXISTS Insufficient Against Concurrent Duplicates?

```sql
INSERT INTO lesson264_paid_archive (
    archived_code,
    archived_customer_id,
    archived_on,
    archived_amount
)
SELECT
    o.external_order_code,
    o.customer_id,
    o.order_date,
    o.amount
FROM lesson264_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson264_paid_archive AS a
    WHERE a.archived_code = o.external_order_code
);
```

**Solution:** Two concurrent transactions can both see the same code missing and both attempt to insert it. `UNIQUE(archived_code)` protects the target table; combine with conflict handling and proper transaction management per your DBMS. Also, the query above **forgot to filter for `PAID`**, so it would propose `PENDING`/`REFUNDED` rows too—always include the required business filter.

### Exercise 12. INSERT SELECT with Zero Source Rows

```sql
INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    'NONE-1',
    'No Rows',
    1
WHERE 1 = 0;
```

**Solution:** **0 rows inserted.** There is no syntax error, only an empty source result. Check affected row counts whenever a job expects at least one inserted row.

### Exercise 13. Test an Insert Without Saving Data

```sql
BEGIN;

INSERT INTO lesson264_mapping_demo (
    code,
    label,
    quantity
)
SELECT
    'TX-EXERCISE',
    'Rollback Row',
    2;

SELECT *
FROM lesson264_mapping_demo
WHERE code = 'TX-EXERCISE';

ROLLBACK;
```

**Solution:** Row `TX-EXERCISE` appears in the `SELECT` inside the transaction and disappears after `ROLLBACK`. This is a controlled testing technique in PostgreSQL, not a substitute for backups or production batch transaction design.

### Exercise 14. Choosing Ordering Rules for Snapshot Updates

Source `some_valid_deduplicated_rows` may contain existing order codes. Only allow newer data to overwrite if `source_stage_id` exceeds the stored value. In PostgreSQL, this policy can be written as:

```sql
ON CONFLICT (external_order_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    source_stage_id = EXCLUDED.source_stage_id
WHERE target.source_stage_id < EXCLUDED.source_stage_id
```

**Explanation:** This is a **conflict-handling clause** that attaches to an `INSERT INTO lesson264_orders AS target ... SELECT ...` fed by a validly deduplicated source. It is **not sufficient for every sync policy**: when late-arriving feeds or staging order do not reflect true authority, choose a more appropriate business criterion.

### Exercise 15. Pick the Right Tool

Choose among `INSERT VALUES`, `INSERT SELECT`, `CREATE TABLE AS SELECT`, and `MERGE`/UPSERT for each requirement:

1. Add one new customer from direct user input values.
2. Copy all valid orders from staging into an existing orders table with keys and CHECKs.
3. Create a brand-new sandbox table from a SELECT query's output.
4. Synchronize rows by key: insert if new, conditionally update if already present.
5. Populate a status-revenue summary table from `GROUP BY`.

**Suggested Solution:**

1. `INSERT INTO ... VALUES ...`.
2. `INSERT INTO ... SELECT ...`, with explicit mapping, validation, and conflict handling.
3. `CREATE TABLE ... AS SELECT ...` when you want to **create a new table** and remember to add constraints afterward if needed.
4. UPSERT/`MERGE` per DBMS support, backed by a unique key and explicit conflict policy.
5. `INSERT INTO summary (...) SELECT ..., COUNT(*), SUM(...) FROM ... GROUP BY ...`.

## 28. Quick Reference Table

| Question | Key Answer |
|---|---|
| What is `INSERT INTO SELECT` for? | Inserting rows returned by a `SELECT` query into an existing table |
| Does column mapping match by name or position? | **By position** between the target list and `SELECT` expressions |
| Does an `AS` alias choose the target column? | **No**; aliases only name output expressions |
| Should you write the target column list? | Yes, to avoid errors when source/target schemas differ |
| How many `SELECT` expressions are needed? | Must match the number of listed target columns |
| Can you use `WHERE`, `JOIN`, `GROUP BY`, CTEs? | **Yes**; `SELECT` can be an arbitrarily rich query |
| What do unlisted target columns receive? | `DEFAULT` or schema rules; otherwise `NULL`, which fails `NOT NULL` |
| Is inserting `NULL` the same as `DEFAULT`? | **No** |
| Do IDENTITY columns need a source value? | Normally **omit from the list** so the DBMS generates them |
| Can the source yield multiple rows per key? | Yes; deduplicate/pick a representative and enforce `UNIQUE` on the target |
| Pick one valid source row by rule | `ROW_NUMBER() OVER (PARTITION BY key ORDER BY priority)`, filter `rn = 1` |
| Does `ON CONFLICT DO NOTHING` update old data? | **No**; skips conflicting rows in PostgreSQL |
| Is `NOT EXISTS` enough under concurrency? | **No**; rely on keys/constraints and transaction control |
| When to use `RETURNING`? | To fetch rows actually inserted/updated per DBMS syntax |
| Does `INSERT SELECT` create a new table? | **No**; use `CREATE TABLE AS SELECT` to create a new table |
| Does `INSERT SELECT` delete source rows? | **No**; it only inserts into the target |
| What if source `SELECT` returns 0 rows? | Inserts **0 rows** with no error |
| Are generated IDs guaranteed contiguous? | **No**; never infer IDs from row counts or `SELECT` order |
| How to test before permanent writes? | Preview with `SELECT`, use transactions, `RETURNING`, and reconcile by key |
| When is `GROUP BY` needed before INSERT? | When target grain is one row per group (per customer, month, status) |

## 29. Conclusion

**`INSERT INTO ... SELECT ...` turns query outputs into persistent rows in a target table.** Its power comes from combining **filtering, JOINs, type conversions, expressions, CTEs, and aggregations** right inside `SELECT`. Yet that power also means mapping or filter mistakes can turn into **permanently corrupted stored data**.

Core pattern:

```sql
INSERT INTO destination_table (
    target_col_1,
    target_col_2,
    target_col_3
)
SELECT
    source_expr_1,    -- → target_col_1.
    source_expr_2,    -- → target_col_2.
    source_expr_3     -- → target_col_3.
FROM source_table
WHERE business_condition;
```

Before deploying a real job, verify each of these six points:

1. **Mapping:** is every source expression in the exact **target column position** with the right unit and meaning?
2. **Source quality:** which rows belong, which should be rejected, and are keys deduplicated?
3. **Target constraints:** are `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and auto-generated columns satisfied?
4. **Row grain:** does one source row represent an order, customer, line item, or summary group—and could a `JOIN` multiply rows?
5. **Idempotency:** if re-run, should existing keys be skipped, updated, or rejected?
6. **Verification:** do affected counts, totals, and source keys match expectations, with proper transaction/rollback control?

Only when all six questions have clear answers should you treat an `INSERT SELECT` as a **controlled data ingestion process** rather than just SQL that ran without throwing an error.

## References

- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): syntax for `INSERT INTO ... SELECT`, column lists, `ON CONFLICT`, and `RETURNING`.
- [PostgreSQL — Data Definition: Default Values](https://www.postgresql.org/docs/current/ddl-default.html): default values for omitted columns.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): `NOT NULL`, `CHECK`, `UNIQUE`, primary keys, and foreign keys.
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/functions-window.html): `ROW_NUMBER` for selecting a representative row per source group.
- [Microsoft Learn — INSERT (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/statements/insert-transact-sql): `INSERT ... SELECT` and T-SQL differences.
- [MySQL Reference Manual — INSERT ... SELECT Statement](https://dev.mysql.com/doc/refman/8.4/en/insert-select.html): inserting query results into MySQL tables.
- [SQLite — INSERT](https://www.sqlite.org/lang_insert.html): forms of `INSERT` and conflict handling.
