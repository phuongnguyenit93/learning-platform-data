# Column Count and Data Type Compatibility Requirements in SQL Set Operations

When combining the results of multiple queries, SQL provides **set operations** such as `UNION`, `UNION ALL`, `INTERSECT`, and `EXCEPT` (in Oracle, `MINUS` is the familiar name for the difference operation). For example, a sales system might want to view a combined list of orders from online and in-store channels, or find orders that appear in both data sources.

However, not just any two `SELECT` statements can be placed side by side with `UNION`. They must satisfy requirements regarding **result shape** and **data types**:

1. Each branch must return the **same number of columns**.
2. Columns are matched **by position**, not by name.
3. At each position, the values must have **compatible data types** according to the DBMS rules.
4. For deduplicating or set-comparison operations, the DBMS must also be able to **determine whether values/rows are equal**.

This lesson focuses on how to read these requirements, detect errors, normalize types using `CAST`, handle `NULL` and advanced types, as well as notable differences across PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, and SQLite.

> The main examples use **PostgreSQL** and temporary tables for hands-on learning. Other DBMSs have their own type coercion rules, result type resolution, and set operator support; a query that runs on one system is not guaranteed to be syntactically valid or have the same semantics on another.

## 1. Set operations combine *result rows*, not tables by key

General structure:

```sql
SELECT expression_1, expression_2, ...
FROM source_a
UNION ALL
SELECT expression_1, expression_2, ...
FROM source_b;
```

The two `SELECT` branches produce row sets with the same shape. Set operators process those result rows, unlike `JOIN`, which combines **columns of rows** based on a matching relationship.

| Operator | Basic meaning | Does it remove duplicate rows? |
|---|---|---|
| `UNION` | Combines rows from both branches | Yes, defaults to `DISTINCT` |
| `UNION ALL` | Appends all rows from both branches | No |
| `INTERSECT` | Returns only rows present in both branches | Yes, in its default form |
| `EXCEPT` | Returns rows in the left branch that are not in the right branch | Yes, in its default form |
| `MINUS` | Name of the difference operation in Oracle and some dialects | Detailed behavior depends on version |

If you write `UNION`, the DBMS must inspect duplicate rows to eliminate copies. With `UNION ALL`, an identical row in both branches can still appear twice. Variants like `INTERSECT ALL` or `EXCEPT ALL` exist in some DBMSs, but **are not supported by every DBMS**; this section focuses on the general compatibility requirements for set operations.

Compatibility requirements are enforced **before the union/difference/intersection result can even be interpreted**. If one branch returns three columns and the other returns two, SQL cannot automatically guess which column should be paired with which.

## 2. Sample data: orders from two channels

Use two tables with similar structure to observe set operations:

```sql
-- PostgreSQL: temporary tables used in the current session.
CREATE TEMP TABLE demo_web_orders (
    order_id INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    placed_on DATE NOT NULL,
    status TEXT NOT NULL
);

CREATE TEMP TABLE demo_store_orders (
    order_id INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    placed_on DATE NOT NULL,
    status TEXT NOT NULL
);

INSERT INTO demo_web_orders
    (order_id, customer_name, amount, placed_on, status)
VALUES
    (101, 'An',   150, DATE '2026-11-01', 'PAID'),
    (102, 'Bình', 200, DATE '2026-11-02', 'PENDING'),
    (103, 'Chi',  300, DATE '2026-11-03', 'PAID');

INSERT INTO demo_store_orders
    (order_id, customer_name, amount, placed_on, status)
VALUES
    (102, 'Bình', 200, DATE '2026-11-02', 'PENDING'),
    (201, 'Dũng', 450, DATE '2026-11-04', 'PAID'),
    (202, 'Hà',   180, DATE '2026-11-05', 'CANCELLED');
```

Data:

| Source | order_id | customer_name | amount | placed_on | status |
|---|---:|---|---:|---|---|
| Web | 101 | An | 150 | 2026-11-01 | PAID |
| Web | 102 | Bình | 200 | 2026-11-02 | PENDING |
| Web | 103 | Chi | 300 | 2026-11-03 | PAID |
| Store | 102 | Bình | 200 | 2026-11-02 | PENDING |
| Store | 201 | Dũng | 450 | 2026-11-04 | PAID |
| Store | 202 | Hà | 180 | 2026-11-05 | CANCELLED |

The row `order_id = 102` intentionally repeats **all five values** across both sources to illustrate `UNION` deduplication. In real-world systems, having the same ID in two source systems does not necessarily mean it is the same order; you should not rely on `UNION` deduplication as a solution for data identity reconciliation.

### 2.1. UNION ALL: combining all six rows

```sql
SELECT order_id, customer_name, amount, placed_on, status
FROM demo_web_orders

UNION ALL

SELECT order_id, customer_name, amount, placed_on, status
FROM demo_store_orders

ORDER BY order_id, customer_name;
```

The result has **6 rows**, including two rows with ID 102. Both branches return **5 columns** in the same order and the corresponding columns have identical types, so the result satisfies the set operation requirements.

### 2.2. UNION: removing full-row duplicates

```sql
SELECT order_id, customer_name, amount, placed_on, status
FROM demo_web_orders

UNION

SELECT order_id, customer_name, amount, placed_on, status
FROM demo_store_orders

ORDER BY order_id, customer_name;
```

The result has **5 rows**: only one copy of the tuple `(102, 'Bình', 200, 2026-11-02, 'PENDING')`. `UNION` does not eliminate two rows merely because `order_id` is the same; duplicate detection checks **all selected columns**.

### 2.3. INTERSECT and EXCEPT use the same column shape

```sql
-- Rows that appear in both sources.
SELECT order_id, customer_name, amount, placed_on, status
FROM demo_web_orders

INTERSECT

SELECT order_id, customer_name, amount, placed_on, status
FROM demo_store_orders;
-- One row: 102, Bình, 200, 2026-11-02, PENDING.
```

```sql
-- Rows in Web that do not appear identically in Store.
SELECT order_id, customer_name, amount, placed_on, status
FROM demo_web_orders

EXCEPT

SELECT order_id, customer_name, amount, placed_on, status
FROM demo_store_orders

ORDER BY order_id;
-- Two rows: IDs 101 and 103.
```

`EXCEPT` is directional: `Web EXCEPT Store` can differ from `Store EXCEPT Web`. In both examples, the **column count and data type** requirements remain the same regardless of whether you choose `UNION`, `INTERSECT`, or `EXCEPT`.

## 3. First requirement: branches must have the same number of columns

Suppose the first branch selects three columns while the second selects only two:

```sql
-- PostgreSQL: INVALID, different number of columns.
SELECT order_id, customer_name, amount
FROM demo_web_orders

UNION ALL

SELECT order_id, amount
FROM demo_store_orders;
```

One branch has the structure:

```text
(order_id, customer_name, amount)   → 3 columns
```

while the other branch has:

```text
(order_id, amount)                 → 2 columns
```

The DBMS cannot build a unified result row from these structures. PostgreSQL reports an error along the lines of “each UNION query must have the same number of columns”.

### 3.1. How to fix: select the same columns in both branches

```sql
SELECT order_id, customer_name, amount
FROM demo_web_orders

UNION ALL

SELECT order_id, customer_name, amount
FROM demo_store_orders

ORDER BY order_id;
```

Now each branch has **3 columns**, where the first column is order ID, the second is customer name, and the third is amount.

### 3.2. When a source lacks an attribute: add an explicitly typed placeholder column

Suppose data from a legacy system does not have `customer_name`, while the new system does. To output both under a three-column schema, the legacy branch can supply `NULL` at the customer name position.

```sql
-- Illustrating two sources with uneven information.
SELECT
    order_id,
    customer_name,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    NULL::TEXT AS customer_name,
    amount
FROM demo_store_orders;
```

Both branches have three columns; the Store branch explicitly represents “customer name missing in source” using a `NULL` of type `TEXT`. In our sample data, Store actually has names, so this SQL statement is only used to simulate **a source missing an attribute**. You should not replace real values with `NULL` in production queries.

In relatively portable SQL, use `CAST`:

```sql
SELECT
    order_id,
    customer_name,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    CAST(NULL AS VARCHAR(100)) AS customer_name,
    amount
FROM demo_store_orders;
```

**`NULL` is not an anonymous filler.** Adding a `NULL` column is a decision about data semantics. Do not use `0` or an empty string just to “pad the column count” if those could be mistaken for real values and distort reports.

### 3.3. Column names and aliases do not create extra columns

```sql
SELECT
    order_id AS id,
    customer_name AS name
FROM demo_web_orders

UNION ALL

SELECT
    order_id AS order_identifier,
    customer_name AS full_name
FROM demo_store_orders;
```

Each branch still has **2 columns**. `AS id` or `AS name` only names the output, without affecting the number of columns. In most DBMSs, the **final result** column names of a set operation are typically taken from the **first SELECT branch**, and aliases in later branches do not turn into new columns.

### 3.4. SELECT * is a source of errors when schemas change

```sql
-- Risky if the two tables stop having the exact same structure.
SELECT * FROM demo_web_orders
UNION ALL
SELECT * FROM demo_store_orders;
```

Today both tables have the same five columns so it may run. But if one table gets a new `discount` column or its column order changes, `SELECT *` can:

- Cause the two branches to have different column counts → error.
- Keep the same column count but shift positions → mismatch data or cause type errors.
- Unintentionally break the return column contract relied upon by the application.

For set operations used in APIs, views, or reports, you should **explicitly list the columns in each branch** to control the output schema.

## 4. Second requirement: positional matching, not matching by name

In `UNION`, two columns are paired because they occupy the same **nth position**, not because they share the same name.

Example:

```sql
SELECT
    order_id,
    customer_name,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    amount,
    customer_name
FROM demo_store_orders;
```

The Web branch returns:

```text
(1) INTEGER order_id
(2) TEXT    customer_name
(3) NUMERIC amount
```

The Store branch returns:

```text
(1) INTEGER order_id
(2) NUMERIC amount
(3) TEXT    customer_name
```

The second column must reconcile `TEXT` and `NUMERIC`, and so must the third column. In PostgreSQL, this query is typically rejected because those type groups cannot be unified in `UNION`. However, on DBMSs with broader implicit casting, the query might be coerced or throw a runtime conversion error. **Never treat a query executing without error as proof that column positions are semantically correct.**

### 4.1. More dangerous: swapping two columns of the same type

Consider `customer_name` and `status`, both of which are `TEXT`:

```sql
-- Semantically WRONG even though the positions have compatible types.
SELECT
    customer_name,
    status
FROM demo_web_orders

UNION ALL

SELECT
    status,
    customer_name
FROM demo_store_orders;
```

The DBMS has no reason to report a type error: both columns at each position are `TEXT`. However, a Store row will appear as:

| customer_name (name from first branch) | status (name from first branch) |
|---|---|
| PAID | Dũng |

That row puts the status `PAID` under the column labeled `customer_name` and the name `Dũng` under the `status` column. This bug is **harder to catch than a syntax error** because the SQL succeeds while producing corrupted data.

The fix is to place expressions **in the same semantic order**:

```sql
SELECT customer_name, status
FROM demo_web_orders

UNION ALL

SELECT customer_name, status
FROM demo_store_orders;
```

Treat the output list as a **positional contract**, for example:

```text
Column 1 = order_id       (INTEGER)
Column 2 = customer_name  (TEXT)
Column 3 = amount         (NUMERIC)
Column 4 = placed_on      (DATE)
Column 5 = status         (TEXT)
```

Every branch must adhere to that exact contract.

## 5. Third requirement: data types at each position must be compatible

Having the same column count only resolves the shape. SQL must also determine the data type of each result column after combining two or more branches.

Valid example in PostgreSQL:

```sql
SELECT 1::INTEGER AS amount
UNION ALL
SELECT 2.50::NUMERIC(10,2) AS amount;
```

Both branches have one numeric column. PostgreSQL has rules to find a **common type** for compatible types; the result expression can be promoted to a numeric type that accommodates both inputs.

Conversely:

```sql
-- PostgreSQL: types are explicitly declared as INTEGER and TEXT,
-- there is no valid common type for UNION here.
SELECT 101::INTEGER AS value
UNION ALL
SELECT 'A101'::TEXT AS value;
```

PostgreSQL reports an error stating it cannot match the corresponding data types. SQL has no universal rule that “different types automatically convert everything to text”; each DBMS has its own type conversion system.

### 5.1. Compatibility illustration table by type family

| Column from branch A | Column from branch B | Evaluation needed |
|---|---|---|
| `SMALLINT` | `INTEGER` | Usually has an appropriate common numeric type |
| `INTEGER` | `NUMERIC(p,s)` | Usually promotable; verify precision/scale |
| `VARCHAR(30)` | `TEXT` or `VARCHAR(100)` | Usually compatible within the character family |
| `DATE` | `DATE` | Same type, usually compatible |
| `DATE` | `TIMESTAMP` | Many systems support conversion, but must understand midnight/timezone semantics |
| `TIMESTAMP WITHOUT TIME ZONE` | `TIMESTAMP WITH TIME ZONE` | Needs explicit timezone rules, avoid arbitrary implicit conversion |
| `INTEGER` | `TEXT` | Not portable; PostgreSQL typically has no common type |
| `DATE` | `TEXT` | Do not rely on automatic string parsing; explicitly `CAST` |
| `UUID` | `TEXT` | Semantically different types; explicitly convert according to target |
| `JSON` | `JSONB` | PostgreSQL has differences in comparison operators and types, choose format explicitly |
| SQL array type | String type | Not the same structure; do not pair just because they share a text representation |

“Usually compatible” does not mean identical results across all systems. **Result type resolution** depends on each DBMS's conversion rule system, including length, precision/scale, collation, and sometimes function/column context.

### 5.2. The result type does not necessarily match the first branch's type

```sql
-- PostgreSQL
SELECT amount, pg_typeof(amount) AS resulting_type
FROM (
    SELECT 10::INTEGER AS amount
    UNION ALL
    SELECT 25.75::NUMERIC(12,2) AS amount
) AS combined;
```

`pg_typeof` is a PostgreSQL function that lets you inspect the expression's type after the DBMS has resolved the common type. In general, never assume “the first branch selects INTEGER so the entire result is definitely INTEGER”.

When monetary, tax, or reporting data requires **decimal precision**, explicitly convert all branches to the same `NUMERIC/DECIMAL` type with appropriate scale rather than relying on implicit integer/float mixing.

## 6. Using CAST to normalize data types

`CAST(expression AS target_type)` explicitly converts an expression's type before it participates in the set operation.

### 6.1. Normalizing integers and decimals

```sql
SELECT
    order_id,
    CAST(amount AS NUMERIC(14,2)) AS amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    CAST(amount AS NUMERIC(14,2)) AS amount
FROM demo_store_orders;
```

Both branches have the same **two columns**; the second column shares the same target type. In our sample tables `amount` is already `NUMERIC(12,2)`, so this query serves to illustrate normalizing a common schema from sources with differing types.

If a source stores monetary amounts as strings like `'200.50'`, you can convert with `CAST(raw_amount AS NUMERIC(14,2))` **only when input data is guaranteed valid**. Strings like `'N/A'` or `'abc'` will cause the query to fail; you need a data cleansing/validation pipeline rather than simply concatenating strings and hoping the DB guesses right.

### 6.2. Normalizing character types

```sql
SELECT CAST(customer_name AS VARCHAR(200)) AS customer_name
FROM demo_web_orders

UNION ALL

SELECT CAST(customer_name AS VARCHAR(200)) AS customer_name
FROM demo_store_orders;
```

The `VARCHAR(200)` length in this example is an **output convention**, which does not mean every DBMS will preserve that exact length metadata after a set operation. Some systems determine length based on both branches; some have specific rules for fixed-length versus variable-length strings.

When working with Unicode and Vietnamese data, pay attention to appropriate character types and **collation**. SQL Server distinguishes `VARCHAR` and `NVARCHAR`; Oracle has its own string types; MySQL has charsets/collations for columns and expressions. Do not cast Unicode data to a type/charset that does not support Vietnamese diacritics.

### 6.3. Normalizing dates and timestamps

Suppose one source has `DATE` and the other has `TIMESTAMP`. Before `UNION ALL`, you must choose the intent:

- Want **calendar date**: cast the timestamp to `DATE`, accepting the loss of the time component.
- Want **date and time**: cast the date to a timestamp at a conventional time, usually midnight, with a defined timezone if timezone-aware timestamps are involved.
- Want **text display**: convert both to consistently formatted strings, at which point the result is no longer a date/time value for calculations.

PostgreSQL example casting to `DATE`:

```sql
SELECT placed_on::DATE AS event_day
FROM demo_web_orders

UNION ALL

SELECT placed_on::DATE AS event_day
FROM demo_store_orders;
```

Example simulating a second source with full time precision:

```sql
SELECT DATE '2026-11-01' AS event_day

UNION ALL

SELECT CAST(TIMESTAMP '2026-11-02 15:30:00' AS DATE) AS event_day;
```

The result retains only the dates `2026-11-01` and `2026-11-02`. This is not a neutral conversion: the `15:30` time information has been discarded. If the time of day matters, choose a timestamp type for both branches instead of casting to `DATE`.

### 6.4. Type conversions can fail or lose information

| Conversion | Risk |
|---|---|
| `TEXT` → `INTEGER` | Non-numeric strings, numeric range overflow |
| `NUMERIC` → `INTEGER` | Loss of fractional part, rounding/truncation rules vary by DBMS |
| `TIMESTAMP` → `DATE` | Loss of hours, minutes, seconds |
| `TIMESTAMPTZ` → `DATE` | Calendar date may shift depending on timezone |
| `TEXT` → `DATE` | Ambiguous format, dependent on parsing rules |
| `VARCHAR(200)` → `VARCHAR(20)` | May be rejected or truncated depending on context/DBMS |
| `UUID` → `TEXT` | Loss of specialized identifier type in the output |
| `JSON` → `TEXT` | Result becomes plain text, losing native JSON semantics |

**`CAST` solves type compatibility, not business correctness.** Choosing a common type must preserve the data that downstream consumers actually need.

## 7. NULL and untyped literals

Sometimes a branch needs to add a column that its source lacks. You can write `NULL`:

```sql
SELECT
    order_id,
    customer_name,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    NULL AS customer_name,
    amount
FROM demo_store_orders;
```

In PostgreSQL, an untyped `NULL` can usually inherit its type from the corresponding column in the other branch. However, when a query has many branches, multiple `NULL`s, or untyped literals, **you should cast explicitly** to avoid surprises.

```sql
SELECT
    order_id,
    customer_name,
    amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    CAST(NULL AS TEXT) AS customer_name,
    amount
FROM demo_store_orders;
```

If both branches only contain `NULL` literals without a typed column as an anchor, the DBMS must resolve the result type on its own. PostgreSQL usually has default type resolution rules for unknown literals (e.g., `TEXT` in appropriate contexts), while other systems may infer differently. When creating views, reusable CTEs, or API outputs, specify the output types explicitly:

```sql
SELECT CAST(NULL AS INTEGER) AS order_id,
       CAST(NULL AS NUMERIC(14,2)) AS amount
WHERE FALSE

UNION ALL

SELECT order_id,
       CAST(amount AS NUMERIC(14,2))
FROM demo_web_orders;
```

The first branch acts as a **typed schema skeleton** that returns no rows due to `WHERE FALSE`. The second branch returns the actual data. This example illustrates declaring output types; in real applications, it is often simpler to `CAST` each source's columns directly.

### 7.1. String date literals may behave differently from typed TEXT

In PostgreSQL:

```sql
-- An untyped literal '2026-11-02' can be
-- coerced to match DATE in the other branch.
SELECT DATE '2026-11-01' AS event_day
UNION ALL
SELECT '2026-11-02' AS event_day;
```

However:

```sql
-- Explicitly typed TEXT will not automatically become DATE in UNION.
SELECT DATE '2026-11-01' AS event_day
UNION ALL
SELECT '2026-11-02'::TEXT AS event_day;
```

The second statement may raise a type resolution error in PostgreSQL. The two cases differ because an **untyped literal** is not the same as a value already typed as `TEXT`. Avoid relying on subtle implicit inference rules when combining data from multiple sources: write the target type explicitly.

## 8. UNION ALL vs. UNION adds duplicate comparison requirements

Distinguish between:

- `UNION ALL`: only needs to pair columns into a compatible output type, **no deduplication required**.
- `UNION`, `INTERSECT`, and `EXCEPT` (distinct forms): must evaluate whether rows are **duplicates** according to the DBMS's rules.

This is especially important for complex data types.

### 8.1. PostgreSQL example with JSON types

PostgreSQL has two common JSON types:

- `JSON`: stores the JSON representation close to the input text and lacks a default equality operator of the kind `UNION DISTINCT` requires.
- `JSONB`: a normalized binary JSON format designed for manipulation, providing appropriate comparison operators in most contexts.

PostgreSQL example:

```sql
-- Two JSON values can be combined if deduplication is not needed.
SELECT '{"a":1}'::JSON AS payload
UNION ALL
SELECT '{"a":1}'::JSON AS payload;
```

However:

```sql
-- PostgreSQL: UNION needs to detect equal JSON values;
-- the JSON type does not provide an appropriate equality operator.
SELECT '{"a":1}'::JSON AS payload
UNION
SELECT '{"a":1}'::JSON AS payload;
```

The `UNION` query above may fail because no equality comparison can be determined for type `JSON`. One option is to convert to `JSONB` when `JSONB` semantics fit your requirements:

```sql
SELECT '{"a":1}'::JSONB AS payload
UNION
SELECT '{"a":1}'::JSONB AS payload;
```

The result leaves only one equivalent JSONB value. However, **converting JSON → JSONB is not a meaningless change**: object key order, duplicate keys, and certain formatting details may be normalized. Choose it only after understanding which data characteristics need to be preserved.

### 8.2. Complex columns and comparability

Beyond JSON, some systems have data types that do not support comparisons in the way `DISTINCT` set operations require, such as certain object types, large binary types, XML, or types lacking suitable equality/sorting operators.

Therefore, “same column count and same types” is a **necessary condition**, but sometimes **not sufficient**. When `UNION ALL` runs while `UNION` fails, think about **deduplication/row comparison** requirements, not just type names.

In many cases, if the business logic allows keeping all rows, `UNION ALL` is both simpler and avoids deduplication overhead; however, do not use `UNION ALL` just to sidestep an error when duplicate detection is actually required.

## 9. How is NULL treated for duplicates in set operations?

Standard SQL comparison:

```sql
SELECT NULL::INTEGER = NULL::INTEGER;
-- Logical result is UNKNOWN, not TRUE.
```

However, when `UNION` or `INTERSECT` identifies **duplicate rows**, `NULL` values at corresponding positions are treated as **not distinct** from each other for set operation purposes. This is not a contradiction: `=` follows three-valued logic, whereas set operations have specific rules for determining equivalent rows.

```sql
-- PostgreSQL: leaves one NULL row because UNION removes duplicates.
SELECT NULL::INTEGER AS value
UNION
SELECT NULL::INTEGER AS value;
```

```sql
-- PostgreSQL: leaves two NULL rows because UNION ALL keeps duplicates.
SELECT NULL::INTEGER AS value
UNION ALL
SELECT NULL::INTEGER AS value;
```

```sql
-- PostgreSQL: intersection of two sets both containing NULL is one NULL row.
SELECT NULL::INTEGER AS value
INTERSECT
SELECT NULL::INTEGER AS value;
```

```sql
-- PostgreSQL: empty difference because the NULL row appears on the right side.
SELECT NULL::INTEGER AS value
EXCEPT
SELECT NULL::INTEGER AS value;
```

With multiple columns, deduplication evaluates **the entire tuple of values**. For example, `(NULL, 'A')` and `(NULL, 'B')` are not the same row because the second column differs. `(NULL, 'A')` and `(NULL, 'A')` are duplicates under set operation rules.

This affects APIs and reports: if a source-distinguishing column is missing, two records lacking an ID but sharing identical other attributes may be collapsed into one by `UNION`, even if the application actually wanted to keep both.

## 10. Adding a data source column changes deduplication semantics

In the sample tables, both sources share the row with ID 102. If you need to **preserve source lineage**, add a source column to **both** branches:

```sql
SELECT
    order_id,
    customer_name,
    amount,
    placed_on,
    status,
    'WEB'::TEXT AS source_channel
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    customer_name,
    amount,
    placed_on,
    status,
    'STORE'::TEXT AS source_channel
FROM demo_store_orders

ORDER BY order_id, source_channel;
```

Now the result has **6 columns** and 6 rows. The sixth column is a text string in both branches; `ORDER BY` uses the output column name.

Notably, if you change `UNION ALL` to `UNION`, the two ID 102 rows **are still not full duplicates**, because `source_channel` is `WEB` in one row and `STORE` in the other. Thus `UNION` also returns 6 rows in this example.

**Set operations do not automatically understand primary keys or entity identity across two sources.** They compare exactly the columns you select. To merge customer or order records across multiple systems, you need dedicated identification and consolidation rules, not merely switching `UNION ALL` to `UNION`.

### 10.1. Inserting a missing column at the exact right position

One source lacks status but has amount:

```sql
SELECT
    order_id,
    customer_name,
    amount,
    status
FROM demo_web_orders

UNION ALL

SELECT
    order_id,
    customer_name,
    amount,
    CAST(NULL AS TEXT) AS status
FROM demo_store_orders;
```

The four columns in both branches match in order. If you accidentally put `NULL AS status` in the third position while the third column above is `amount`, you could encounter a type error or corrupted data. When normalizing sources, always **define column names, order, meaning, and types in one unified contract**.

## 11. Result column names and ORDER BY after set operations

The final column names of a set operation are typically taken from the **first SELECT list**. Therefore, when normalizing multiple sources, you can intentionally place aliases in the first branch to declare the output schema:

```sql
SELECT
    order_id AS order_key,
    amount AS total_amount
FROM demo_web_orders

UNION ALL

SELECT
    order_id AS id_from_store,
    amount AS money
FROM demo_store_orders

ORDER BY order_key;
```

In PostgreSQL, the result has column names `order_key` and `total_amount` (from the first branch). You should not write `ORDER BY id_from_store` as if an alias in a later branch automatically becomes the final result column.

### 11.1. ORDER BY applies to the entire set, not just one branch

```sql
SELECT order_id, amount
FROM demo_web_orders

UNION ALL

SELECT order_id, amount
FROM demo_store_orders

ORDER BY amount DESC, order_id;
```

`ORDER BY` placed after the entire set operation sorts the **combined result**. If one branch needs to take its “top 3” first and then combine with another branch, that is a different requirement and typically requires **subqueries or parentheses according to dialect syntax**.

PostgreSQL allows branch grouping syntax, for example:

```sql
(
    SELECT order_id, amount
    FROM demo_web_orders
    ORDER BY amount DESC, order_id
    LIMIT 2
)
UNION ALL
(
    SELECT order_id, amount
    FROM demo_store_orders
    ORDER BY amount DESC, order_id
    LIMIT 2
)
ORDER BY amount DESC, order_id;
```

Here each branch is limited to 2 rows **before** combining. The outermost `ORDER BY` still governs the overall result ordering. Parenthesis syntax and `LIMIT`/`FETCH` placement vary across DBMSs; do not copy PostgreSQL syntax verbatim to every system.

### 11.2. Multiple set operations in one statement

```sql
SELECT ... FROM source_a
UNION
SELECT ... FROM source_b
INTERSECT
SELECT ... FROM source_c;
```

When there are three or more branches, **every input to every set operation** must be compatible in column count and positional types. A single three-column branch in the middle of a chain of two-column operations still makes the SQL invalid.

Set operator precedence can vary by dialect or hurt readability; in PostgreSQL, `INTERSECT` has higher precedence than `UNION` and `EXCEPT`. If business logic requires a specific grouping, **use parentheses or CTEs** to make it explicit rather than expecting readers to memorize precedence.

## 12. Differences across database management systems

The requirements for **equal column count** and **positional matching** are widely standard. The major differences lie in **type coercion mechanisms**, **supported types**, and **supported operators**.

| DBMS | Common set operators | Data type characteristics to note |
|---|---|---|
| **PostgreSQL** | `UNION`, `UNION ALL`, `INTERSECT`, `EXCEPT`, and corresponding `ALL` variants | Requires resolving a common type per position; explicitly typed `TEXT` and `INTEGER` generally do not combine automatically; `JSON` has comparison restrictions for `UNION DISTINCT` |
| **MySQL** | `UNION`/`UNION ALL`; `INTERSECT` and `EXCEPT` in MySQL 8.0.31+ | Type inference and conversion rules are more permissive in some situations; result type/length may be influenced by both branches |
| **MariaDB** | `UNION`, `INTERSECT`, `EXCEPT` in supported versions | Has its own casting rules and operator precedence; not completely identical to modern MySQL |
| **SQL Server** | `UNION`/`UNION ALL`, `INTERSECT`, `EXCEPT` | Relies on data type precedence rules and implicit conversions; result types must be comparable when deduplicating; types like `xml`, `text`/`ntext`/`image` have restrictions in set operators |
| **Oracle Database** | `UNION`/`UNION ALL`, `INTERSECT`, `MINUS`; newer names/syntax depending on version | Enforces compatible type groups; does not implicitly convert between character and numeric types by default; has restrictions with `CLOB`, `BLOB`, `LONG`, and certain specialized types |
| **SQLite** | `UNION`/`UNION ALL`, `INTERSECT`, `EXCEPT` | Uses *dynamic typing* and comparison/affinity rules differing from many DBMSs; still requires equal column counts, but values at a given position can hold different storage classes |

**Note:** This table only summarizes practical characteristics; support for `ALL` with `INTERSECT`/`EXCEPT` and details for extended types depend on specific versions. Do not assume the same syntax runs on all DBMSs or that identical result types/precision will be selected.

### 12.1. PostgreSQL: positional common type resolution

PostgreSQL performs type resolution across corresponding columns in `UNION`/`CASE` and similar contexts. For example:

```sql
-- Same numeric family: can be combined.
SELECT 10::INTEGER AS value
UNION ALL
SELECT 12.50::NUMERIC AS value;

-- Different explicitly typed families: compatibility error.
SELECT 10::INTEGER AS value
UNION ALL
SELECT '10'::TEXT AS value;
```

With multiple branches, PostgreSQL may resolve types pairwise or based on expression structure order, so a chain of all-`NULL`/untyped literals may yield unexpected types if no explicit target type is given. Using explicit `CAST` is the most maintainable approach when results form a stable API/view.

### 12.2. SQL Server: type precedence does not guarantee data safety

In T-SQL, if two branches return different types, the DBMS may apply **data type precedence** and implicit conversion rules to determine the final type.

Conceptual example:

```sql
-- SQL Server: only illustrates type conversion capability.
SELECT CAST(10 AS INT) AS value
UNION ALL
SELECT CAST('20' AS VARCHAR(20)) AS value;
```

The DBMS may pick the numeric type and convert valid numeric strings. However, if the second branch contains `'ABC'`, a conversion to a numeric type will fail. Thus, **syntax acceptance does not guarantee all runtime data can be converted**.

When inputs are untrusted strings, you can use SQL Server's `TRY_CAST`/`TRY_CONVERT` following an explicit contract for handling invalid records; on other systems, choose the corresponding safe conversion mechanism. Never treat silently turning bad values into `NULL` as naturally business-correct if invalid data needs to be tracked.

### 12.3. Oracle: does not implicitly mix all type groups

Oracle is strict about **type groups** in set operators. For example, do not assume a `NUMBER` column and a `VARCHAR2` column will automatically merge into a string type like on some other DBMSs.

If text output is desired, use appropriate conversion functions like `TO_CHAR` with explicit format rules; if numeric is desired, convert valid strings to numbers using `TO_NUMBER`/version-appropriate safe conversion policies. Oracle's `DATE` also contains a time component, so treating it identically to PostgreSQL's `DATE` does not always preserve the same semantics.

Oracle uses the traditional `MINUS` keyword for set difference; some newer versions also support the SQL standard keyword. When writing SQL across multiple systems, pick syntax tailored to the target system and avoid assumptions about `ALL` variants.

### 12.4. MySQL/MariaDB: result types may be widened

MySQL can determine the result column type/length based on both branches of a `UNION`. This is helpful when one branch has short strings and another has long strings, but it can also make an expression appear valid while returning a type unexpected by the application.

For monetary amounts, datetimes, and identifiers, define explicit standard types rather than trusting implicit conversions. MySQL 8.0.31+ added support for `INTERSECT` and `EXCEPT`; on older versions, these two operations lack direct syntax equivalents and may need to be expressed using `JOIN`/`EXISTS`/`NOT EXISTS` with accurate logic and `NULL` handling.

MariaDB has its own feature history and operator precedence; do not use MySQL version behavior as the baseline for every MariaDB feature.

### 12.5. SQLite: equal column count does not mean a strict unified type

SQLite uses *dynamic typing*: a single column/result can hold values of different storage classes. A `UNION ALL` between numbers and text can execute without requiring conversion to a single rigid type the way PostgreSQL does.

```sql
-- SQLite illustration: one column can hold multiple storage classes.
SELECT 10 AS value
UNION ALL
SELECT 'ABC' AS value;
```

The result can contain an integer and a text string in the same output column. However, that **does not make them the same kind of data semantically**. When exposing an API or performing downstream calculations, establish explicit conventions and conversions.

For `UNION DISTINCT`, `INTERSECT`, and `EXCEPT`, how SQLite compares values is influenced by storage class and collation; do not assume integer `10` and string `'10'` are always treated as the same value.

## 13. Data type compatibility and collation

For character types, “both are VARCHAR/TEXT” does not tell the whole comparison story. **Collation** determines whether strings are case-sensitive, diacritic-sensitive (e.g., Vietnamese accents), and how sorting rules apply.

For example, depending on collation and DBMS:

```text
'An'
'an'
'Án'
```

may compare as equal or distinct under specific rules. This affects:

- `UNION`: which rows are considered duplicates during deduplication?
- `INTERSECT`: which left-side rows match the right side?
- `EXCEPT`: which rows are excluded because they appear on the right side?
- `ORDER BY`: final display ordering.

On SQL Server, strings/columns with conflicting collations may require specifying an explicit `COLLATE` clause in the query. PostgreSQL and other systems have their own collation attachment/resolution rules. Do not just cast character types while forgetting to align comparison rules when data must be consistent across environments.

### 13.1. Empty strings are not always identical across DBMSs

In PostgreSQL, `''` is an empty string, distinct from SQL `NULL`. Traditional Oracle typically treats zero-length character strings as `NULL` in character-type contexts. When performing `UNION` on character data from multiple environments, decide whether “name not provided” should be represented as an **empty string** or **`NULL`** according to your data standard, avoiding cases where the same meaning yields two different representations.

## 14. Safely combining sources with different schemas

A practical scenario: source A stores transaction codes as integers, source B stores prefixed string codes, while the unified report expects a text `transaction_code` column.

Define the output contract first:

| Position | Result column | Target type | Meaning |
|---:|---|---|---|
| 1 | transaction_code | Appropriate VARCHAR/TEXT | Display code, may contain letters |
| 2 | amount | DECIMAL(14,2) | Monetary amount in unified currency/unit |
| 3 | occurred_on | DATE | Calendar date under defined rules |
| 4 | source | VARCHAR/TEXT | Source system code |

PostgreSQL example with sample values:

```sql
SELECT
    CAST(101 AS TEXT) AS transaction_code,
    CAST(150.00 AS NUMERIC(14,2)) AS amount,
    DATE '2026-11-01' AS occurred_on,
    CAST('WEB' AS TEXT) AS source

UNION ALL

SELECT
    CAST('POS-201' AS TEXT) AS transaction_code,
    CAST(450.00 AS NUMERIC(14,2)) AS amount,
    DATE '2026-11-04' AS occurred_on,
    CAST('STORE' AS TEXT) AS source;
```

Every position is explicitly declared and shares the **same meaning**. The number `101` is converted to text because the unified system code may contain letters; it is no longer suitable for arithmetic addition or numeric sorting without a separate conversion step.

A more maintainable way to build multi-source queries is using **normalization CTEs**:

```sql
WITH web_normalized AS (
    SELECT
        CAST(order_id AS TEXT) AS transaction_code,
        CAST(amount AS NUMERIC(14,2)) AS amount,
        CAST(placed_on AS DATE) AS occurred_on,
        CAST('WEB' AS TEXT) AS source
    FROM demo_web_orders
),
store_normalized AS (
    SELECT
        CAST(order_id AS TEXT) AS transaction_code,
        CAST(amount AS NUMERIC(14,2)) AS amount,
        CAST(placed_on AS DATE) AS occurred_on,
        CAST('STORE' AS TEXT) AS source
    FROM demo_store_orders
)
SELECT transaction_code, amount, occurred_on, source
FROM web_normalized
UNION ALL
SELECT transaction_code, amount, occurred_on, source
FROM store_normalized
ORDER BY occurred_on, transaction_code, source;
```

Each CTE has the same **four positions** and the same types/meanings. That way, when a source changes a column, maintainers can adjust the individual normalization layer without rewriting the entire reporting logic.

### 14.1. Checklist for troubleshooting column and type errors

When encountering a `UNION`/`INTERSECT`/`EXCEPT` error, work through it in order:

1. **Count the expressions in each `SELECT`** (not just physical column names).
2. **Write down a positional table:** what is column 1 in each branch, what is column 2, etc.
3. **Determine the actual type** of each expression, including `CASE`, aggregate functions, literals, and `NULL` values.
4. **Verify business meaning:** do corresponding expressions truly represent the same kind of data?
5. **Choose the target type** and apply explicit `CAST`, checking for conversions that could lose data or fail.
6. **Check deduplication needs:** if using `UNION`/`INTERSECT`/`EXCEPT`, do the types support comparison?
7. **Control final ordering** with a trailing `ORDER BY` if needed.
8. **Verify application constraints** on data types, column counts, and column names expected by clients.

This is a design checklist, not just a way to make the SQL “stop throwing errors”. Shape errors are caught early, while swapping two columns of the same type can slip silently into report data.

## 15. When should you use UNION ALL instead of UNION?

Although this lesson emphasizes compatibility requirements, choosing `UNION` vs. `UNION ALL` also affects how the DBMS handles data types.

| Criterion | `UNION ALL` | `UNION` |
|---|---|---|
| Keeps duplicate rows | Yes | No |
| Needs duplicate detection across rows | No | Yes |
| Usable with types lacking equality comparison | Possibly, if an output type is compatible | May be restricted |
| Processing cost | Typically lower because no deduplication | May require sorting/hashing/deduplication |
| Use when | Merging records/events from multiple sources where every row must be kept | Needing a set of distinct rows across all selected columns |

Do not conclude `UNION ALL` is always faster in every environment without measuring, but in principle it **skips the duplicate elimination step**. If you are combining events, logs, or transaction lines, keeping duplicates may be the exact requirement; if you need a set of distinct customer IDs, `UNION` or `SELECT DISTINCT` over the combined result may be appropriate.

`UNION` does not resolve records with **different IDs representing the same entity** or **identical IDs with differing details**. Entity resolution requires dedicated matching keys and merge rules.

## 16. Performance and execution order

Set operations process all rows produced by their branches unless appropriate limits or filters are applied. Choosing output types also affects cost:

- Casting from `INTEGER` to `TEXT` can turn ID comparison/sorting into string comparison.
- Converting datetime types to strings can lose native temporal comparison and original column index optimizations.
- `UNION`, `INTERSECT`, and `EXCEPT` must identify duplicate rows according to DBMS semantics, potentially requiring sorting/hashing and significant memory.
- `UNION ALL` can often concatenate results without deduplication.
- `CAST` expressions on columns can affect existing index usage; depending on the DBMS and plan, schema pre-normalization or expression indexes may be needed.
- When branches have `WHERE` filters, filtering early when semantically valid can reduce input rows, though you should never alter business logic just to “go faster”.

PostgreSQL example:

```sql
EXPLAIN
SELECT order_id, customer_name, amount
FROM demo_web_orders

UNION

SELECT order_id, customer_name, amount
FROM demo_store_orders;
```

`EXPLAIN` shows the estimated plan. You can compare it against `UNION ALL` to observe the deduplication step, though sample data of only a few rows does not represent performance on large tables. Deep optimization belongs to a measurement process with representative data and indexes.

### 16.1. Using set operations to replace JOIN solves the wrong problem

For example, to **retrieve customer details corresponding to orders**, `JOIN` connects columns by key. `UNION` stacks customer rows and order rows into records sharing a single schema, which only makes sense if they genuinely belong to the same normalized result type.

Guiding questions:

- “Combining **lists of records with the same meaning** from two sources?” → consider `UNION ALL`/`UNION`.
- “Attaching **different attributes** of related records?” → consider `JOIN`.
- “Finding records present in both sets?” → `INTERSECT` or `EXISTS`/`JOIN` depending on requirements.
- “Finding records present only in source A?” → `EXCEPT` or `NOT EXISTS` with appropriate `NULL` rules.

## 17. Common mistakes

| Mistake | What happens | How to handle |
|---|---|---|
| Branch A has 3 columns, branch B has 2 columns | Column count error | Select the same number of expressions in every branch |
| Using matching aliases but different order | Positional mismatch or type error | Align column order according to the contract |
| Swapping two `TEXT` columns | Query runs but data has wrong meaning | Audit the meaning of every position, not just the type |
| Using `SELECT *` on two independently evolving tables | Schema drift breaks the query | List columns explicitly |
| Expecting SQL to safely convert `TEXT` to `INTEGER` automatically | Cast failure or corrupted data | Validate data and `CAST` to the target type |
| Mixing `DATE` with non-standard date strings | Parsing discrepancies or type errors | Standardize on `DATE` and convert explicitly |
| Thinking later branch column names become the final names | Wrong aliases in `ORDER BY`/clients | Place aliases in the first branch, declare the output schema |
| Using `UNION` when intending to keep all events | Valid duplicate rows are lost | Use `UNION ALL` when duplicates must be preserved |
| Using `UNION ALL` when deduplication is intended | Duplicate data in reports | Define keys and deduplication criteria |
| Using `UNION DISTINCT` with uncomparable types | Error even when column counts/input types match | Choose a comparable representation or redesign |
| Assuming `NULL = NULL` is `TRUE` because `UNION` deduplicates | Misunderstanding three-valued logic | Separate normal comparison rules from duplicate-row rules |
| Putting `ORDER BY` in the first branch expecting global sort | Final output is not in the desired order | Place `ORDER BY` after the entire set operation |
| Assuming `UNION` matches by column name | Failure to spot positional bugs | Document the positional schema 1, 2, 3... |
| Assuming all DBMSs pick the same result type | API/driver receives unexpected types or conversion errors | `CAST` explicitly and test on the target dialect |
| Merging two sources with overlapping IDs without tracking source | Confusing distinct entities | Add a source key when needed and define merge rules |

## 18. Practice exercises with solutions

### Exercise 1. Different column counts

Why is the following SQL invalid?

```sql
SELECT order_id, customer_name
FROM demo_web_orders

UNION ALL

SELECT order_id, customer_name, amount
FROM demo_store_orders;
```

**Answer:** the first branch has **2 columns**, and the second has **3 columns**. Fix it by selecting the same three columns in both branches, or the same two columns if the amount is not needed. Aliases cannot substitute for missing columns.

### Exercise 2. Swapped second column

```sql
SELECT customer_name, status FROM demo_web_orders
UNION ALL
SELECT status, customer_name FROM demo_store_orders;
```

**Question:** will this query necessarily throw an error?

**Answer:** no. Both positions are `TEXT` in both branches, so the combination is **type-compatible** but **semantically wrong**. The first column of the Store branch contains statuses instead of names; both branches should use `SELECT customer_name, status`.

### Exercise 3. Combining integers and string codes

**Requirement:** produce a text column `code` from the number `101` and the string `'POS-202'`, using PostgreSQL.

**Answer:**

```sql
SELECT CAST(101 AS TEXT) AS code
UNION ALL
SELECT CAST('POS-202' AS TEXT) AS code;
```

Both branches have one `TEXT` column. After conversion, `code` is a string code and should not be treated as a number for arithmetic.

### Exercise 4. Distinguishing UNION and UNION ALL

**Question:** given the five columns in the sample data, how many rows does `UNION ALL` return and how many does `UNION` return?

**Answer:** `UNION ALL` returns **6** rows; `UNION` returns **5** because one row with ID 102 shares **all five values** across both sources.

### Exercise 5. What if a source column is added?

**Requirement:** in both branches, add a `source_channel` column with values `'WEB'` or `'STORE'`. If `UNION` is used, how many rows remain?

**Answer:** **6** rows, because the two ID 102 rows now differ in `source_channel`. `UNION` only removes rows that match across **all selected columns**.

### Exercise 6. Query with NULL

Predict the row count:

```sql
SELECT NULL::INTEGER AS x
UNION
SELECT NULL::INTEGER AS x;
```

**Answer:** **1 row** with value `NULL` because deduplication treats two `NULL` rows as indistinct for set operation purposes. Replacing `UNION` with `UNION ALL` yields **2 `NULL` rows**.

### Exercise 7. Can JSON types be combined via UNION?

**Question:** PostgreSQL can `UNION ALL` two `JSON` values, so is `UNION` on two values of the same type necessarily valid?

**Answer:** no. `UNION` requires comparison for deduplication, and PostgreSQL's `JSON` lacks an appropriate equality operator in this context. You can choose `JSONB` if `JSONB` normalization/comparison rules fit the business logic, or use `UNION ALL` if deduplication is not needed.

### Exercise 8. Sorting the final result

**Requirement:** combine customer names and amounts from both tables using `UNION ALL`, ordered by amount descending; break ties by customer name ascending.

**Answer:**

```sql
SELECT customer_name, amount
FROM demo_web_orders

UNION ALL

SELECT customer_name, amount
FROM demo_store_orders

ORDER BY amount DESC, customer_name ASC;
```

`ORDER BY` sits after the set operation and applies to **all combined rows**.

### Exercise 9. Mixing date and string types

**Requirement:** one branch returns `DATE '2026-11-01'` and the other returns the string `'2026-11-02'`. You want the result to be a `DATE` column ready for further calculations. Write it in PostgreSQL.

**Answer:**

```sql
SELECT DATE '2026-11-01' AS event_day
UNION ALL
SELECT CAST('2026-11-02' AS DATE) AS event_day;
```

This explicitly specifies the date type rather than relying on implicit casting from a `TEXT`-typed string. In real applications, ensure input formats and values are valid dates.

### Exercise 10. Adding a missing column

**Requirement:** source A has `order_id`, `amount`, `note`; source B only has `order_id`, `amount`. You want a combined three-column result in that exact order, with source B's `note` column representing “no data”.

**Answer:**

```sql
-- Sample example, assuming tables a and b exist.
SELECT order_id,
       CAST(amount AS NUMERIC(14,2)) AS amount,
       CAST(note AS TEXT) AS note
FROM a

UNION ALL

SELECT order_id,
       CAST(amount AS NUMERIC(14,2)) AS amount,
       CAST(NULL AS TEXT) AS note
FROM b;
```

The three positions are ID, amount, and note respectively, with normalized types. Do not insert `NULL` into the second position because that position belongs to amount.

## Conclusion

Set operations in SQL require `SELECT` branches to have the **same number of columns**, matched **by position**, with **compatible data types** at every position. Column aliases do not make columns match by name; a query with two swapped `TEXT` columns can still execute and silently produce wrong data.

When types differ, define an **output schema** with clear meaning, order, and types, then use `CAST` or an appropriate normalization pipeline. When using `UNION`, `INTERSECT`, or `EXCEPT`, you must also consider **comparability and deduplication**, including how `NULL` and specialized types like JSON are handled. `UNION ALL` preserves all rows and is usually appropriate when merging events from multiple sources; `UNION` only removes rows that match across **all columns**.

When working across multiple DBMSs, what matters is not writing SQL that merely “runs somewhere”, but ensuring **every output position consistently carries the same agreed-upon meaning and data type**. This is the foundation for applying set operations accurately, safely, and maintainably.
