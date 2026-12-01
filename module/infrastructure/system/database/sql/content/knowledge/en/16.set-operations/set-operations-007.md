# Column Names, Type Casting, and Result Ordering After Combining Queries

In **Database SQL**, set operations such as `UNION`, `UNION ALL`, `INTERSECT`, and `EXCEPT` allow you to combine or compare the **results of multiple `SELECT` statements**. Unlike `JOIN` — which pairs columns from related rows — set operations stack results **vertically**, or select rows common to or differing between result sets.

An SQL statement can execute without syntax errors yet still return wrong data if the author overlooks three rules:

1. **Columns are matched by position**, not by name.
2. **Column names of the combined result** are determined by DBMS rules, typically based on the first `SELECT`; data types must be compatible at each position.
3. **Row order after combining is not guaranteed** without an `ORDER BY` at the final result level.

This lesson focuses on these three areas, while explaining how to standardize names and data types, how to sort after `UNION`/`INTERSECT`/`EXCEPT`, the effects of `DISTINCT`, `NULL`, and collation, and how to write maintainable queries.

## 1. What do set operations operate on?

Suppose we have two order sources:

```text
ONLINE channel                       STORE channel
+------+----------+--------+         +------+----------+--------+
| id   | customer | amount |         | code | buyer    | amount |
+------+----------+--------+         +------+----------+--------+
| 101  | An       | 120.50 |         | S01  | An       | 120.50 |
| 102  | Bình     |  80.00 |         | S02  | Dũng     |  90.00 |
| 103  | Chi      | 120.50 |         | S03  | Chi      | 120.50 |
+------+----------+--------+         +------+----------+--------+
                     |
                     | Stack SELECTs vertically
                     v
              Combined result
              customer | amount
              ----------+--------
              An        | 120.50
              Bình      |  80.00
              Chi       | 120.50
              An        | 120.50
              Dũng      |  90.00
              Chi       | 120.50
```

Keeping all rows from both sources is the meaning of `UNION ALL`. Removing rows that duplicate **all selected columns** uses default `UNION`, corresponding to the `UNION DISTINCT` concept in supporting systems.

Common operations:

| Operation | Meaning on result rows | Automatically removes duplicates? |
| --- | --- | --- |
| `UNION ALL` | Appends all rows from all branches | No |
| `UNION` | Returns rows present in at least one branch | Yes, across all output columns |
| `INTERSECT` | Returns rows appearing in both branches | Typically yes |
| `EXCEPT` | Returns rows in the left branch not present in the right branch | Typically yes |
| `INTERSECT ALL`, `EXCEPT ALL` | Variants accounting for occurrence counts | Only on supporting DBMSs, with specific multiplicity rules |

Oracle Database uses the operator name `MINUS` in many versions to express set difference similar to `EXCEPT`. Support for `EXCEPT`, `INTERSECT`, and `ALL` variants must be verified per DBMS version.

**Not every set operation “appends rows”.** `INTERSECT` and `EXCEPT` are operations that **select rows via set relationships**; they still follow the same rules for column count compatibility, position, data types, and output ordering.

## 2. Two structural requirements before combining

To combine two results, pay attention to:

- **Column count:** every `SELECT` branch must return the **same number of columns**.
- **Positional data types:** each pair of columns at the same position must have types that **can be compared/reconciled** according to DBMS rules.

Valid column-count example:

```sql
-- PostgreSQL:
SELECT 1 AS id, 'An' AS name
UNION ALL
SELECT 2 AS code, 'Bình' AS customer_name;
```

Both branches have **two columns**. The different names `id` and `code` do not invalidate the SQL; the DBMS pairs **column 1 with column 1** and **column 2 with column 2**.

Invalid column-count example:

```sql
-- INVALID: first branch has 2 columns; second branch has 3 columns.
SELECT 1 AS id, 'An' AS name
UNION ALL
SELECT 2 AS id, 'Bình' AS name, 'VIP' AS segment;
```

Another query can have equal column counts yet fail on types:

```sql
-- PostgreSQL: numeric and date at the same position
-- are not UNION-compatible types by default.
SELECT CAST(100.50 AS NUMERIC(12,2)) AS value
UNION ALL
SELECT DATE '2026-04-01';
```

**Principle:** never judge whether two queries can be combined solely by column count. Determine **what data each position represents and what valid common type applies**.

## 3. Columns are matched by position, not by name

Consider two tables or sources with the same semantics but different column selection order.

```sql
-- PostgreSQL: executes because both columns have compatible text types,
-- yet the combined result mixes up column meanings.
SELECT
    'C01'::text AS customer_code,
    'An'::text AS customer_name

UNION ALL

SELECT
    'Bình'::text AS customer_name,
    'C02'::text AS customer_code;
```

The result has **two columns** taking names from the first branch:

| customer_code | customer_name |
| --- | --- |
| C01 | An |
| **Bình** | **C02** |

The second row has swapped values. SQL does not necessarily report an error because both positions are `text`.

The right approach is to **place columns in the same business order**:

```sql
SELECT
    'C01'::text AS customer_code,
    'An'::text AS customer_name

UNION ALL

SELECT
    'C02'::text AS customer_code,
    'Bình'::text AS customer_name;
```

Result:

| customer_code | customer_name |
| --- | --- |
| C01 | An |
| C02 | Bình |

Positional matching diagram:

```text
Branch 1                     Branch 2
[customer_code, name]   +    [code, customer_name]
       |       |                 |       |
       +-------+-----------------+       |
               |                         |
       col 1 <- position 1       col 2 <- position 2

There is no step that automatically matches columns by identical names.
```

When reading a long `UNION` query, check every branch against a **standard column checklist**. Renaming aliases in a later branch will never fix a **positional mismatch**.

## 4. Output column names usually come from the first SELECT branch

In PostgreSQL, MySQL/MariaDB, SQL Server, SQLite, and Oracle Database under common usage, **the column names of a set operation's result** are determined by the **output column list of the first `SELECT`** in the combination.

PostgreSQL example:

```sql
SELECT
    101 AS order_id,
    'ONLINE' AS sales_channel,
    120.50::numeric(12,2) AS amount

UNION ALL

SELECT
    201 AS store_order_number,
    'STORE' AS source_type,
    90.00::numeric(12,2) AS total_value;
```

The three result columns are named:

```text
order_id | sales_channel | amount
---------+---------------+--------
101      | ONLINE        | 120.50
201      | STORE         |  90.00
```

The second branch's aliases — `store_order_number`, `source_type`, `total_value` — **do not change** the shared column names to those labels.

This matters for applications, reports, APIs, and outer queries. For example:

```sql
SELECT merged.order_id, merged.sales_channel, merged.amount
FROM (
    SELECT
        101 AS order_id,
        'ONLINE' AS sales_channel,
        120.50::numeric(12,2) AS amount

    UNION ALL

    SELECT
        201 AS store_order_number,
        'STORE' AS source_type,
        90.00::numeric(12,2) AS total_value
) AS merged;
```

`merged` exposes the names `order_id`, `sales_channel`, and `amount` — **not** `merged.total_value`.

### Why define explicit aliases right in the first branch?

If the first branch contains an unaliased expression:

```sql
SELECT 120.50 * 2
UNION ALL
SELECT 90.00 * 2;
```

The DBMS has to assign a system-generated name to that expression column. The name may be unfriendly, inconsistent across DBMSs, and awkward to reference in outer queries. Write:

```sql
SELECT 120.50 * 2 AS doubled_amount
UNION ALL
SELECT 90.00 * 2 AS doubled_amount;
```

Writing matching aliases in later branches is **not required for the parser to align columns**, but it helps humans verify the query: every position shares the same meaning, making missing or swapped columns easy to spot during code review.

### Output names are the query's interface

If a report reads column `amount` from a `UNION` result, later changing the first branch's alias to `total` can break outer SQL or client code fetching fields by column name, even though row counts and values remain unchanged.

Therefore, for long-lived queries, treat the **output column name list as a stable interface**.

## 5. Using derived tables or CTEs to explicitly name results

If you do not want readers to depend on the first branch's aliases, you can **wrap the set operation in a derived table** and assign published names in the outer layer.

```sql
-- PostgreSQL:
SELECT
    combined.entity_key AS record_key,
    combined.display_name AS name_to_show
FROM (
    SELECT
        CAST(101 AS text) AS entity_key,
        'An'::text AS display_name

    UNION ALL

    SELECT
        'S01'::text AS store_code,
        'Bình'::text AS buyer_name
) AS combined;
```

The inner query still applies the naming rule from its first branch; the outer query names the final result columns `record_key` and `name_to_show`.

In PostgreSQL, you can also attach a **positional column name list** after the derived table alias:

```sql
SELECT
    u.record_key,
    u.person_name
FROM (
    SELECT CAST(101 AS text), 'An'::text
    UNION ALL
    SELECT 'S01'::text, 'Bình'::text
) AS u(record_key, person_name);
```

The list `(record_key, person_name)` binds **positionally** to the two columns of the inner result. This is dialect-supported syntax; do not copy it verbatim to every DBMS without checking. Defining aliases inside the first `SELECT` remains the most portable approach.

### CTEs improve readability for long combined queries

```sql
WITH combined AS (
    SELECT
        CAST(101 AS text) AS record_key,
        'ONLINE'::text AS source_name

    UNION ALL

    SELECT
        'S01'::text AS record_key,
        'STORE'::text AS source_name
)
SELECT record_key, source_name
FROM combined
ORDER BY source_name, record_key;
```

A CTE (`WITH`) lets you name a result block and reuse it within the query. It does not create a persistent table or guarantee physical materialization. **Never assume a CTE or derived table will automatically run faster than a direct `UNION`**: optimizers can transform both.

## 6. Preparing practice data in PostgreSQL

The examples below run on **PostgreSQL** in a learning database. The two tables intentionally have **slightly different column names and data types** to illustrate the need for normalization prior to `UNION`. Create them only in an authorized practice environment.

### 6.1. Creating the two source tables

```sql
CREATE TABLE sql208_online_orders (
    online_id     INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    gross_amount  NUMERIC(12,2) NOT NULL,
    created_on    DATE NOT NULL
);

CREATE TABLE sql208_store_orders (
    store_code VARCHAR(20) PRIMARY KEY,
    buyer_name VARCHAR(80) NOT NULL,
    total_text VARCHAR(30) NOT NULL,
    sold_on    DATE NOT NULL
);
```

The online table stores money as `NUMERIC(12,2)`, while the store table **intentionally** stores money as `VARCHAR(30)` named `total_text`. This merely simulates heterogeneous data sources; in production systems, **never store monetary values as text strings** when a proper numeric type can be used.

### 6.2. Inserting data

```sql
INSERT INTO sql208_online_orders
    (online_id, customer_name, gross_amount, created_on)
VALUES
    (101, 'An',   120.50, DATE '2026-04-01'),
    (102, 'Bình',  80.00, DATE '2026-04-02'),
    (103, 'Chi',  120.50, DATE '2026-04-03');

INSERT INTO sql208_store_orders
    (store_code, buyer_name, total_text, sold_on)
VALUES
    ('S01', 'An',   '120.50', DATE '2026-04-01'),
    ('S02', 'Dũng', '90.00',  DATE '2026-04-04'),
    ('S03', 'Chi',  '120.50', DATE '2026-04-03');
```

The online table has 3 rows, and the store table has 3 rows. Customers `An` and `Chi` share the same **(name, amount) pair** across both sources; this helps distinguish `UNION` from `UNION ALL`.

## 7. Standardizing column count, position, names, and types

The two tables in Section 6 have different schemas:

| Standard position | Intended meaning | Online column | Store column | Target type |
| ---: | --- | --- | --- | --- |
| 1 | Source | Literal `'ONLINE'` | Literal `'STORE'` | `text` |
| 2 | Source row key | `online_id` (`integer`) | `store_code` (`varchar`) | `text` |
| 3 | Customer name | `customer_name` | `buyer_name` | `text` |
| 4 | Monetary amount | `gross_amount` (`numeric`) | `total_text` (`varchar`) | `numeric(12,2)` |
| 5 | Date | `created_on` | `sold_on` | `date` |

Normalize each branch to the **same interface**:

```sql
-- PostgreSQL:
SELECT
    'ONLINE'::text AS source_name,
    CAST(o.online_id AS text) AS record_key,
    CAST(o.customer_name AS text) AS customer_name,
    CAST(o.gross_amount AS numeric(12,2)) AS amount,
    CAST(o.created_on AS date) AS occurred_on
FROM sql208_online_orders AS o

UNION ALL

SELECT
    'STORE'::text AS source_name,
    CAST(s.store_code AS text) AS record_key,
    CAST(s.buyer_name AS text) AS customer_name,
    CAST(s.total_text AS numeric(12,2)) AS amount,
    CAST(s.sold_on AS date) AS occurred_on
FROM sql208_store_orders AS s;
```

The result has 6 rows and 5 columns:

| source_name | record_key | customer_name | amount | occurred_on |
| --- | --- | --- | ---: | --- |
| ONLINE | 101 | An | 120.50 | 2026-04-01 |
| ONLINE | 102 | Bình | 80.00 | 2026-04-02 |
| ONLINE | 103 | Chi | 120.50 | 2026-04-03 |
| STORE | S01 | An | 120.50 | 2026-04-01 |
| STORE | S02 | Dũng | 90.00 | 2026-04-04 |
| STORE | S03 | Chi | 120.50 | 2026-04-03 |

**Note:** the row order in the sample table above is purely for readability. Because the SQL query **lacks an `ORDER BY`**, never assume that retrieval order is guaranteed.

### Why keep both source_name and record_key?

Online's `online_id = 101` does not belong to the same ID domain as store's `store_code = 'S01'`. Simply `CAST`ing them to `text` does not make the IDs globally unique. The pair `(source_name, record_key)` serves as a **unique source-record identifier** in the combined result whenever each source guarantees its own key uniqueness.

When paginating or tracing where a row originated, preserving source identity enables deterministic ordering and intentional duplicate handling.

## 8. How does CAST resolve type incompatibility?

Two queries with equal column counts but incompatible types may be rejected. In PostgreSQL, the following query should not be used:

```sql
-- PostgreSQL: numeric and varchar do not form a compatible
-- UNION type pair just because text values look like numbers.
SELECT gross_amount AS amount
FROM sql208_online_orders

UNION ALL

SELECT total_text AS amount
FROM sql208_store_orders;
```

The proper approach is to **convert the text-stored monetary source to numeric before combining**:

```sql
SELECT
    gross_amount AS amount
FROM sql208_online_orders

UNION ALL

SELECT
    CAST(total_text AS numeric(12,2)) AS amount
FROM sql208_store_orders;
```

With the sample data, every `total_text` string converts cleanly to a number. If a string contains `'unknown'` or locale-specific currency separators invalid for parsing, `CAST` will **raise an error**. Do not treat `CAST` as a magic data-cleansing tool for arbitrary text.

### Type conversions requiring careful thought

| Scenario | Example | Intentional handling |
| --- | --- | --- |
| `INTEGER` paired with `BIGINT` | Large IDs/quantities | Choose a wide enough type per DBMS rules |
| `INTEGER` paired with `VARCHAR` codes | `101` and `'S01'` | `CAST(integer_key AS text)` if both are really display codes |
| `NUMERIC` paired with numeric text | `120.50` and `'120.50'` | Validate/clean text, then `CAST` to appropriate numeric |
| `DATE` paired with `TIMESTAMP` | Date vs. datetime | Decide whether time-of-day is needed, then cast explicitly |
| `DATE` paired with date strings | `DATE '2026-04-01'` and `'2026-04-01'` | Convert controlled-format strings to `DATE` |
| `TEXT` vs. `VARCHAR` | Customer names across tables | Usually engine-compatible, though explicit type standardization stabilizes interfaces |
| Untyped `NULL` | `SELECT NULL` in one branch | Use `CAST(NULL AS target_type)` to state intent |
| `DECIMAL` vs. floating-point | `NUMERIC` and `FLOAT` | Choose appropriate precision; avoid floating-point money loss |

**Not every type can be safely converted.** Casting `'S01'` to integer fails; casting money to integer loses decimals or rounds according to engine rules; casting timestamp to date discards time-of-day. Before writing `CAST`, make sure the target type reflects **data meaning**, not merely satisfying the SQL parser.

### CAST vs. implicit conversion

Some DBMSs automatically infer a common type between branches, such as `integer` and `bigint` in many cases. Yet type inference rules vary across PostgreSQL, SQL Server, MySQL/MariaDB, SQLite, and Oracle. A query running on one engine **does not guarantee** it will run or return the exact same type/values on another.

For queries used in reports or APIs, **explicitly casting at the boundary of heterogeneous sources** defines a consistent contract and avoids over-reliance on implicit conversion.

## 9. Result types are inferred by position, not by alias

Consider:

```sql
-- PostgreSQL:
SELECT
    CAST(10 AS integer) AS value
UNION ALL
SELECT
    CAST(20 AS bigint) AS value;
```

The shared column name is `value`. However, **the data type of `value` is the common result type PostgreSQL resolves across both branches**, not simply the first branch's type. Here, the engine widens the result type to `bigint` to accommodate both inputs.

Likewise, one `VARCHAR(20)` branch and one `TEXT` branch can resolve to a common string type per DBMS rules. The first branch's alias names the column, while the **type-resolution mechanism** determines the return type.

### Data length and precision

For strings, combining `VARCHAR(20)` and `VARCHAR(200)` can affect return-type length limits in some DBMSs. For decimals, combining `DECIMAL(10,2)` and `DECIMAL(18,4)` triggers rules for **precision** and **scale**; never assume the output always retains the exact type definition of the first branch.

In applications, inspect output column metadata or define the interface explicitly with `CAST(... AS DECIMAL(p,s))` per business requirements. For money, large quantities, or sums/aggregations, choose precision and scale wide enough for real-world values; an overly narrow `CAST` can cause overflow or rounding.

### NULL types should be specified explicitly

Suppose you want a date column across both sources, but the store table does not yet record dates:

```sql
SELECT
    created_on AS occurred_on
FROM sql208_online_orders

UNION ALL

SELECT
    CAST(NULL AS DATE) AS occurred_on
FROM sql208_store_orders;
```

The second branch must still provide **a column** at the date position; `CAST(NULL AS DATE)` declares the target type and aligns cleanly with the first branch's date.

Many DBMSs can infer a type for an uncast `NULL` literal, yet **you should not rely on that** in multi-layered, multi-source, or cross-DBMS queries.

## 10. UNION ALL keeps all rows; UNION deduplicates across all columns

To see the difference clearly, select only **customer name and amount**:

```sql
-- PostgreSQL: six rows (retains occurrences from each source).
SELECT
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

UNION ALL

SELECT
    buyer_name AS buyer,
    CAST(total_text AS numeric(12,2)) AS value
FROM sql208_store_orders;
```

There are six rows, with `('An',120.50)` appearing twice and `('Chi',120.50)` also appearing twice.

Replacing `UNION ALL` with `UNION`:

```sql
-- PostgreSQL: only distinct (person_name, amount) pairs remain.
SELECT
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

UNION

SELECT
    buyer_name AS buyer,
    CAST(total_text AS numeric(12,2)) AS value
FROM sql208_store_orders

ORDER BY person_name, amount;
```

Result has **four rows**:

| person_name | amount |
| --- | ---: |
| An | 120.50 |
| Bình | 80.00 |
| Chi | 120.50 |
| Dũng | 90.00 |

**Which rows are considered duplicates?** **All returned columns** must match according to the operator/DBMS's comparison rules. Same name with different amount is not a duplicate; same amount with different name is not a duplicate either.

### Adding a source column changes the deduplication criteria

If you include `source_name` in the `SELECT` list:

```sql
SELECT
    'ONLINE'::text AS source_name,
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

UNION

SELECT
    'STORE'::text,
    buyer_name,
    CAST(total_text AS numeric(12,2))
FROM sql208_store_orders

ORDER BY source_name, person_name, amount;
```

then `An`'s ONLINE and STORE rows **no longer duplicate across all columns**, because `source_name` differs. The result keeps all six rows.

This is not a `UNION` bug, but a change in the **unit of comparison**: once source is included, `('ONLINE','An',120.50)` differs from `('STORE','An',120.50)`.

If you need “unique customers” by customer identity, do not treat name + amount as a user key; select the **proper business identifier** before applying `DISTINCT`.

## 11. INTERSECT and EXCEPT still compare full rows positionally

Beyond `UNION`, column names and data types matter just as much when intersecting or subtracting two results.

### INTERSECT: only rows appearing on both sides

```sql
-- PostgreSQL:
SELECT
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

INTERSECT

SELECT
    buyer_name AS buyer,
    CAST(total_text AS numeric(12,2)) AS value
FROM sql208_store_orders

ORDER BY person_name, amount;
```

The sample data has **two shared pairs**:

| person_name | amount |
| --- | ---: |
| An | 120.50 |
| Chi | 120.50 |

The later branch's aliases `buyer` and `value` do not rename the output columns; `person_name` and `amount` are the result names.

### EXCEPT: rows on the left side absent from the right side

```sql
-- PostgreSQL:
SELECT
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

EXCEPT

SELECT
    buyer_name AS buyer,
    CAST(total_text AS numeric(12,2)) AS value
FROM sql208_store_orders

ORDER BY person_name, amount;
```

The result is **one pair**:

| person_name | amount |
| --- | ---: |
| Bình | 80.00 |

If you **swap the two branches**:

```sql
SELECT
    buyer_name AS person_name,
    CAST(total_text AS numeric(12,2)) AS amount
FROM sql208_store_orders

EXCEPT

SELECT
    customer_name AS customer,
    gross_amount AS amount_value
FROM sql208_online_orders

ORDER BY person_name;
```

the result is `('Dũng',90.00)`, because `EXCEPT` is **non-commutative**: `A EXCEPT B` differs from `B EXCEPT A`.

### Intersection/difference is also not a key-join

`INTERSECT` on `(person_name, amount)` merely finds value pairs present in both sources; it does not check whether a customer shares the **same ID** across systems. If you must compare by `customer_id` or `(tenant_id, customer_id)`, project that exact key and normalize types/values before the set operation.

## 12. NULL and deduplication in set operators

`NULL` has two easily confused behaviors:

- In standard predicates, `NULL = NULL` does not return `TRUE`, returning `UNKNOWN`.
- Inside the **duplicate elimination mechanism of set operators**, `NULL` values at matching positions are treated as **not distinct** when determining whether two rows are identical.

PostgreSQL examples:

```sql
-- UNION removes duplicates: one NULL row.
SELECT CAST(NULL AS integer) AS x
UNION
SELECT CAST(NULL AS integer) AS x;
```

Result contains only **one `NULL` row**.

Whereas:

```sql
-- UNION ALL keeps both NULL rows.
SELECT CAST(NULL AS integer) AS x
UNION ALL
SELECT CAST(NULL AS integer) AS x;
```

returns **two `NULL` rows**.

`INTERSECT` can also find a shared `NULL` row:

```sql
SELECT CAST(NULL AS integer) AS x
INTERSECT
SELECT CAST(NULL AS integer) AS x;
```

Result contains one `NULL` row.

And:

```sql
SELECT CAST(NULL AS integer) AS x
EXCEPT
SELECT CAST(NULL AS integer) AS x;
```

returns zero rows, because both result sets share the same row under set-operation duplicate comparison.

### NULL in multi-column rows

`UNION` evaluates **the entire tuple of columns**. Rows `(1, NULL)` and `(1, NULL)` are treated as duplicates by `UNION`; however, `(1, NULL)` differs from `(2, NULL)` because the first position differs.

Do not use `NULL = NULL` intuition from `WHERE` to predict `UNION`/`INTERSECT`/`EXCEPT` outcomes. The two contexts use **different comparison rules**.

## 13. Collation and text affect both DISTINCT and ORDER BY

For string columns, **collation** (comparison rules) can govern:

- Whether `'An'` and `'an'` are treated as equivalent.
- Whether accented and unaccented characters are treated as equivalent in certain locales.
- Sort order of uppercase, lowercase, and Vietnamese characters.
- How trailing spaces or differing Unicode representations are handled per engine/type/collation.

Example:

```sql
SELECT 'An' AS person_name
UNION
SELECT 'an' AS person_name;
```

The row count depends on the **DBMS, collation, and comparison rules**. Never make a blanket claim that there will always be one row or always two rows.

In PostgreSQL, you can explicitly attach `"C"` collation when bytewise string comparison is desired:

```sql
-- PostgreSQL:
SELECT ('An'::text COLLATE "C") AS person_name
UNION
SELECT ('an'::text COLLATE "C") AS person_name
ORDER BY person_name;
```

With `"C"` collation, the two strings differ and are kept as two rows. Syntax for specifying collations, resolving conflicting collations across branches, and available collations vary across DBMSs.

**Data normalization** and **choosing collation** are two separate decisions. If a report needs to count unique customers, the right rule likely relies on customer IDs and entity deduplication rather than just letter casing on names.

## 14. Without ORDER BY, there is no guaranteed result order

Consider:

```sql
SELECT customer_name AS person_name
FROM sql208_online_orders

UNION ALL

SELECT buyer_name AS person_name
FROM sql208_store_orders;
```

You might observe the three online names followed by the three store names. Yet SQL **does not guarantee** `UNION ALL` will always return the first branch before the second in original row order, nor preserve insertion order.

With `UNION`, `INTERSECT`, or `EXCEPT`, the engine may also use hashing or sorting to deduplicate and compare sets. Output order can shift with execution plans, versions, row counts, or indexes.

**Never assume:**

- `UNION ALL` = “rows from the first branch always precede rows from the second branch”.
- `UNION` = “results are automatically sorted alphabetically”.
- `INTERSECT` = “results follow the left source's order”.
- `EXCEPT` = “results are sorted by ascending ID because the engine uses an index”.

An output that **happens to look ordered** does not make that order part of the SQL query's contract.

## 15. A trailing ORDER BY applies to the entire combined result

To sort results after a set operation, place `ORDER BY` at the **end of the combined expression**:

```sql
-- PostgreSQL:
SELECT
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

UNION ALL

SELECT
    buyer_name AS buyer,
    CAST(total_text AS numeric(12,2)) AS value
FROM sql208_store_orders

ORDER BY amount DESC, person_name ASC;
```

`ORDER BY amount DESC, person_name ASC` sorts **all six rows** after combining, not just the store branch.

Distinguish two operations:

1. **Set combination:** decides which rows exist and whether duplicates are removed.
2. **Sorting:** decides the presentation order of rows already in the result.

Changing `ORDER BY` **does not alter** the multiset/set of rows produced by `UNION`/`INTERSECT`/`EXCEPT` (unless combined with `LIMIT`/`FETCH` applied over the sorted output).

### ORDER BY uses result column names, not later-branch aliases

In the query above, the first branch names columns `person_name` and `amount`; the second branch uses `buyer` and `value`. In PostgreSQL, writing:

```sql
ORDER BY amount DESC, person_name ASC
```

is valid. Writing `ORDER BY value` or `ORDER BY buyer` as though they were shared column names will fail because those exist only as aliases in the second branch.

### Tie-breaking when values are equal

Even with `ORDER BY amount DESC`, rows sharing the same `amount` are **tied**. When paginating, exporting reproducibly, or comparing two runs, add a sufficiently unique tie-breaker:

```sql
SELECT
    'ONLINE'::text AS source_name,
    CAST(online_id AS text) AS record_key,
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

UNION ALL

SELECT
    'STORE'::text,
    store_code,
    buyer_name,
    CAST(total_text AS numeric(12,2))
FROM sql208_store_orders

ORDER BY amount DESC, source_name ASC, record_key ASC;
```

In this example, `(source_name, record_key)` is unique because each source's primary key does not repeat. It acts as a **tie-breaker**, yielding deterministic order when amounts match.

If a source allows repeated `record_key` values under the same `source_name`, this ordering is still not a total order; add a unique row identifier or another disambiguating rule.

## 16. Positional ORDER BY and risks when editing SELECT

Many DBMSs allow specifying result column positions by 1-based ordinal numbers:

```sql
-- PostgreSQL: column 1 = person_name; column 2 = amount.
SELECT
    customer_name AS person_name,
    gross_amount AS amount
FROM sql208_online_orders

UNION ALL

SELECT
    buyer_name,
    CAST(total_text AS numeric(12,2))
FROM sql208_store_orders

ORDER BY 2 DESC, 1 ASC;
```

Here:

- `ORDER BY 2 DESC`: sorts by the **second column**, i.e., `amount`.
- `ORDER BY 1 ASC`: breaks ties by the **first column**, i.e., `person_name`.

This is neither sorting by the **literal number 2** nor ordering by the second branch. Numbers `1` and `2` are **positions in the result column list**.

### Why is positional ORDER BY error-prone?

If someone later inserts `source_name` before `person_name`:

```sql
SELECT source_name, person_name, amount
...
ORDER BY 2 DESC, 1 ASC;
```

then `2` is no longer `amount`, it is `person_name`. The SQL still runs, yet the output sorts by the **wrong column**.

Therefore, in reporting queries and long-lived application code, **prefer `ORDER BY` with meaningful output column names**. Ordinal positions suit quick ad-hoc queries with fixed structure or dialects requiring a simple reference, but must be re-checked whenever the `SELECT` list changes.

## 17. Expression limits in ORDER BY directly after UNION in PostgreSQL

In an ordinary `SELECT`, you can sort by an expression:

```sql
SELECT customer_name
FROM sql208_online_orders
ORDER BY LOWER(customer_name);
```

However, in PostgreSQL, when `ORDER BY` applies **directly to the result of `UNION`/`INTERSECT`/`EXCEPT`**, sort items are restricted to **output column names or column positions**, not arbitrary expressions:

```sql
-- PostgreSQL: cannot use LOWER(...) directly
-- inside the ORDER BY of a UNION result.
SELECT customer_name AS person_name
FROM sql208_online_orders
UNION ALL
SELECT buyer_name
FROM sql208_store_orders
ORDER BY LOWER(person_name);
```

The fix is to **wrap the combined query in a derived table** and sort in the outer query:

```sql
SELECT
    u.person_name
FROM (
    SELECT customer_name AS person_name
    FROM sql208_online_orders

    UNION ALL

    SELECT buyer_name
    FROM sql208_store_orders
) AS u
ORDER BY LOWER(u.person_name), u.person_name;
```

Now `u.person_name` is a column of relation `u` in an ordinary `SELECT`, so `ORDER BY LOWER(u.person_name)` is valid.

### Sorting by a column you do not want to display

Another scenario: you want to sort by `occurred_on`, while the final output displays only name and amount.

Expose the **sort key inside**, then omit it in the outer `SELECT`:

```sql
SELECT
    u.person_name,
    u.amount
FROM (
    SELECT
        customer_name AS person_name,
        gross_amount AS amount,
        created_on AS sort_day,
        'ONLINE'::text AS source_name,
        CAST(online_id AS text) AS record_key
    FROM sql208_online_orders

    UNION ALL

    SELECT
        buyer_name,
        CAST(total_text AS numeric(12,2)),
        sold_on,
        'STORE'::text,
        store_code
    FROM sql208_store_orders
) AS u
ORDER BY u.sort_day DESC, u.source_name, u.record_key;
```

The result **displays only two columns** `person_name` and `amount`, yet sorts by **date + tie-breaker keys**. In a plain outer query without `DISTINCT`, you can `ORDER BY` columns from `u` even without outputting them.

**Never “add source keys inside `UNION DISTINCT` and hide them outside” thinking `DISTINCT` semantics stay unchanged.** Once `source_name`/`record_key` enter the inner `UNION`, the deduplication criteria change; identical `(name, amount)` pairs across two sources become two distinct rows. If you want one row per pair, design the deduplication layer and date/sort-key selection rules consistently with that definition.

## 18. ORDER BY inside individual branches does not replace a final ORDER BY

Some write:

```sql
-- Do not treat this as a portable SQL pattern for final
-- ordering: ORDER BY is placed separately on each branch.
SELECT customer_name AS person_name, gross_amount AS amount
FROM sql208_online_orders
ORDER BY amount DESC

UNION ALL

SELECT buyer_name, CAST(total_text AS numeric(12,2))
FROM sql208_store_orders
ORDER BY amount DESC;
```

In many DBMSs, this syntax is **invalid** without parentheses or specialized constructs. Even when an engine allows per-branch sorting, it **does not guarantee** the combined output stays globally sorted.

Clarify your goal:

- **Sort the entire combined result:** one trailing `ORDER BY`.
- **Pick TOP N from each source before combining:** use a subquery with `ORDER BY` + dialect-appropriate `LIMIT`/`FETCH` in each branch, then an outer `ORDER BY` if needed.
- **Display branch A before branch B:** emit an explicit `source_rank` column and sort by it rather than relying on branch order.

### Selecting the 2 largest transactions from each source

PostgreSQL example:

```sql
SELECT
    u_online.source_name,
    u_online.record_key,
    u_online.person_name,
    u_online.amount
FROM (
    SELECT
        'ONLINE'::text AS source_name,
        CAST(online_id AS text) AS record_key,
        customer_name AS person_name,
        gross_amount AS amount
    FROM sql208_online_orders
    ORDER BY gross_amount DESC, online_id ASC
    LIMIT 2
) AS u_online

-- The construct above is a single SELECT source. To combine two sources
-- via UNION ALL inside a derived table, see the complete query below.
;
```

The snippet above only illustrates one branch picking TOP 2; **it is not a combined query** because the second source is absent. Complete query:

```sql
-- PostgreSQL:
SELECT
    merged.source_name,
    merged.record_key,
    merged.person_name,
    merged.amount
FROM (
    SELECT source_name, record_key, person_name, amount
    FROM (
        SELECT
            'ONLINE'::text AS source_name,
            CAST(online_id AS text) AS record_key,
            customer_name AS person_name,
            gross_amount AS amount
        FROM sql208_online_orders
        ORDER BY gross_amount DESC, online_id ASC
        LIMIT 2
    ) AS online_top

    UNION ALL

    SELECT source_name, record_key, person_name, amount
    FROM (
        SELECT
            'STORE'::text AS source_name,
            store_code AS record_key,
            buyer_name AS person_name,
            CAST(total_text AS numeric(12,2)) AS amount
        FROM sql208_store_orders
        ORDER BY CAST(total_text AS numeric(12,2)) DESC, store_code ASC
        LIMIT 2
    ) AS store_top
) AS merged
ORDER BY merged.amount DESC, merged.source_name, merged.record_key;
```

Each layer's role:

1. `online_top` picks the **2 largest ONLINE orders**.
2. `store_top` picks the **2 largest STORE orders**.
3. `UNION ALL` combines both limited sets, up to 4 rows.
4. The outermost `ORDER BY` sorts the **four combined rows** with tie-breakers for stability.

Putting `UNION ALL` across all six orders first and then `LIMIT 2` changes the meaning to **the two largest orders across both sources combined**, not two per source.

### Want to display the online branch first?

Add an intentional ranking column:

```sql
SELECT
    1 AS source_rank,
    'ONLINE'::text AS source_name,
    customer_name AS person_name
FROM sql208_online_orders

UNION ALL

SELECT
    2 AS source_rank,
    'STORE'::text AS source_name,
    buyer_name AS person_name
FROM sql208_store_orders

ORDER BY source_rank, person_name;
```

If `source_rank` must be hidden from the presentation layer, wrap the result in a derived table and project only the display columns while keeping `ORDER BY source_rank` outside.

## 19. Combining multiple branches with set operators: control evaluation order

Example:

```sql
SELECT ...
UNION
SELECT ...
INTERSECT
SELECT ...;
```

can create ambiguity around **operator precedence**. Some DBMSs give `INTERSECT` higher precedence than `UNION`/`EXCEPT`; in other dialects/versions, grouping rules may differ.

Whenever an expression uses **more than one kind of set operator**, use **parentheses or CTEs/derived tables** to express the intended grouping:

```sql
-- PostgreSQL: take (A UNION B), then keep only rows present in C.
WITH combined_ab AS (
    SELECT person_name, amount FROM source_a
    UNION
    SELECT person_name, amount FROM source_b
)
SELECT person_name, amount FROM combined_ab
INTERSECT
SELECT person_name, amount FROM source_c;
```

`source_a`, `source_b`, and `source_c` here are illustrative table names, not part of the practice dataset. `INTERSECT` applies **to the result of `combined_ab`**, matching “(A union B) intersect C”.

If final sorting is needed:

```sql
WITH combined_ab AS (
    SELECT person_name, amount FROM source_a
    UNION
    SELECT person_name, amount FROM source_b
)
SELECT person_name, amount FROM combined_ab
INTERSECT
SELECT person_name, amount FROM source_c
ORDER BY person_name, amount;
```

The trailing `ORDER BY` sorts the result after the intersection completes. Do not treat unparenthesized multi-operator queries as portable when evaluation order carries business meaning.

## 20. Pitfalls with LIMIT, OFFSET, and pagination after combining

An API might merge multiple order sources and paginate:

```sql
SELECT
    'ONLINE'::text AS source_name,
    CAST(online_id AS text) AS record_key,
    customer_name AS person_name,
    gross_amount AS amount,
    created_on AS occurred_on
FROM sql208_online_orders

UNION ALL

SELECT
    'STORE'::text,
    store_code,
    buyer_name,
    CAST(total_text AS numeric(12,2)),
    sold_on
FROM sql208_store_orders

ORDER BY occurred_on DESC, source_name ASC, record_key ASC
LIMIT 3 OFFSET 0;
```

`ORDER BY` defines the order of the **combined result set**, then `LIMIT 3 OFFSET 0` fetches the first page of up to three rows.

Page two can use `LIMIT 3 OFFSET 3` with the **exact same filters and ordering**.

### Ordering must be sufficiently deterministic

If you only use `ORDER BY occurred_on DESC`, multiple orders on the same day tie; page 1 and page 2 can duplicate or skip rows if the optimizer picks different orders for tied rows. Adding `source_name` and `record_key` establishes a stable total order whenever source identifiers are unique.

### Data changing between page fetches

Even with a complete `ORDER BY`, `OFFSET` still counts **positions in the current snapshot**. If a new order is inserted before the boundary, a row from the previous page can reappear on the next page. If a row is deleted or its sort key changes, an unseen row can be skipped.

Therefore:

- For small, relatively static lists needing direct jump to page N: `LIMIT/OFFSET` can work well.
- For continuously changing feeds with “Load more” scrolling: consider **keyset/seek pagination** on the normalized result's sort key tuple.
- For exports requiring every row once at a single point in time: consider snapshots or a fixed ID set; `ORDER BY` alone cannot substitute for data consistency.

### Keyset pagination on combined results

Suppose sorting is `occurred_on DESC, source_name ASC, record_key ASC`. The cursor must carry the **full tuple of sort keys**, and the next-page predicate must respect **mixed DESC/ASC directions**. You cannot simply use one tuple `<` comparison across all columns when sort directions differ.

A clearer way to express it is applying **matching directional rules** to form a lexicographic predicate:

- Date **less than** last row's date → comes next because date is `DESC`.
- If same date, `source_name` **greater than** last row's source → comes next because source is `ASC`.
- If same date and source, `record_key` **greater than** last row's key → comes next because key is `ASC`.

Pay attention to string collations and forbid `NULL` in cursor keys so cursor comparisons remain unambiguous. Keyset pagination reduces offset-shift anomalies from inserts ahead of the cursor, though it does not create a snapshot if rows are updated or deleted.

## 21. Column names and ORDER BY when joining after a UNION

A combined query can also serve as a source for `JOIN`:

```sql
-- PostgreSQL:
SELECT
    m.source_name,
    m.record_key,
    m.person_name,
    m.amount
FROM (
    SELECT
        'ONLINE'::text AS source_name,
        CAST(online_id AS text) AS record_key,
        customer_name AS person_name,
        gross_amount AS amount
    FROM sql208_online_orders

    UNION ALL

    SELECT
        'STORE'::text,
        store_code,
        buyer_name,
        CAST(total_text AS numeric(12,2))
    FROM sql208_store_orders
) AS m
WHERE m.amount >= 100
ORDER BY m.person_name, m.source_name, m.record_key;
```

Here `m` exposes **four columns from the first `SELECT`**. `WHERE m.amount >= 100` filters the combined result; the outer `ORDER BY` controls presentation order.

If joining an additional `customers` table:

```sql
-- Structural JOIN illustration, runnable only when a matching customers table exists:
SELECT
    m.source_name,
    m.record_key,
    c.customer_id,
    m.amount
FROM (
    SELECT customer_id, CAST(online_id AS text) AS record_key,
           'ONLINE'::text AS source_name, gross_amount AS amount
    FROM online_orders_with_customer_id

    UNION ALL

    SELECT customer_id, store_code, 'STORE'::text,
           CAST(total_text AS numeric(12,2))
    FROM store_orders_with_customer_id
) AS m
JOIN customers AS c
  ON c.customer_id = m.customer_id
ORDER BY c.customer_id, m.source_name, m.record_key;
```

This is a **structural pattern**, since `online_orders_with_customer_id`, `store_orders_with_customer_id`, and `customers` were not created in the practice section. It highlights that once `UNION` exposes `customer_id`, the outer query joins using the **unified name and type**, regardless of what each source originally named its column.

If two sources have customer IDs from **two different identifier domains**, casting to the same type is not enough to guarantee an accurate entity `JOIN`. You need an ID mapping table or unified identity rules.

## 22. UNION ALL before or after GROUP BY?

An important question when aggregating multi-source data: should you aggregate each source first and then combine, or combine first and then aggregate?

### Combine data first, then aggregate system-wide

```sql
-- PostgreSQL:
SELECT
    u.person_name,
    SUM(u.amount) AS total_amount
FROM (
    SELECT
        customer_name AS person_name,
        gross_amount AS amount
    FROM sql208_online_orders

    UNION ALL

    SELECT
        buyer_name,
        CAST(total_text AS numeric(12,2))
    FROM sql208_store_orders
) AS u
GROUP BY u.person_name
ORDER BY total_amount DESC, u.person_name;
```

With the sample data:

| person_name | total_amount |
| --- | ---: |
| An | 241.00 |
| Chi | 241.00 |
| Dũng | 90.00 |
| Bình | 80.00 |

`UNION ALL` keeps **every transaction**. Then `SUM` totals the amounts by customer name.

**Business warning:** grouping by `person_name` merges two different people who share the same name. This example illustrates the technique only; production queries must use an appropriate **customer key**.

### Why using UNION instead of UNION ALL can corrupt sums

If you use `UNION` before `SUM`:

```sql
-- Wrong if every source row is an independent transaction that must be summed:
SELECT u.person_name, SUM(u.amount)
FROM (
    SELECT customer_name AS person_name, gross_amount AS amount
    FROM sql208_online_orders

    UNION

    SELECT buyer_name, CAST(total_text AS numeric(12,2))
    FROM sql208_store_orders
) AS u
GROUP BY u.person_name;
```

then `('An',120.50)` from both sources collapses into one row, reducing An's total to **120.50** instead of **241.00**. The same happens to Chi.

**`UNION DISTINCT` is not transaction-ID deduplication** when selecting only name and amount. Two real transactions with the same amount must not be treated as a single transaction. If events from multiple sources actually need deduplicating, use business keys or **domain-accurate deduplication rules**.

### Aggregate per source, then UNION ALL

You can aggregate by channel first:

```sql
SELECT 'ONLINE'::text AS source_name,
       SUM(gross_amount) AS channel_total
FROM sql208_online_orders

UNION ALL

SELECT 'STORE'::text,
       SUM(CAST(total_text AS numeric(12,2)))
FROM sql208_store_orders

ORDER BY source_name;
```

Result:

| source_name | channel_total |
| --- | ---: |
| ONLINE | 321.00 |
| STORE | 330.50 |

This query returns **one row per source**, differing from the customer-level aggregation above. Both use `UNION ALL`, yet their **grouping grain and reporting goals differ**.

## 23. Preserving exact types and names: the UNION output contract

In production, an API may consolidate logs or transactions from multiple tables via a `UNION` query. Treat the output columns as a **data contract**:

| Standard column | Expected type | Nullable? | Rule |
| --- | --- | --- | --- |
| `source_name` | `text` | No | Predefined source label |
| `record_key` | `text` | No | Record key within source, paired with `source_name` |
| `person_name` | `text` | Per business rules | Display name, not assumed to be an ID |
| `amount` | `numeric(12,2)` | Per business rules | Explicitly converted monetary amount |
| `occurred_on` | `date` | Per business rules | Date under defined storage conventions |

When adding a new source, verify before writing `UNION ALL`:

1. Are there exactly **five columns** in the order above?
2. Is `record_key` converted to valid `text`?
3. Is the monetary column normalized and checked for castability?
4. Is the date column `DATE` or `TIMESTAMP`, and does time-of-day need preserving?
5. Are output column names unique and clear in the first branch?
6. Should it be `UNION ALL` to keep all rows, or `UNION` to deduplicate across *all five columns*?
7. Does the trailing `ORDER BY` have enough tie-breakers if the application paginates?

### NULL technique for a column present in only one source

Suppose the store table lacks `person_name`, yet the API still requires that column:

```sql
SELECT
    CAST(online_id AS text) AS record_key,
    CAST(customer_name AS text) AS person_name
FROM sql208_online_orders

UNION ALL

SELECT
    store_code,
    CAST(NULL AS text)
FROM sql208_store_orders;
```

Placing `NULL` in the right **position** and with the **right type** preserves the two-column contract. `NULL` is not the string `'NULL'`; casting `NULL` to `text` remains a missing value, not literal text displayed verbatim.

If the source actually has buyer names under a different column name, use that data column rather than filling `NULL` just to make the query run. The goal is preserving **meaning**, not merely column count and types.

## 24. DBMS differences you should know

| DBMS | UNION/UNION ALL | INTERSECT/EXCEPT or equivalent | Naming, type, and ORDER BY notes |
| --- | --- | --- | --- |
| **PostgreSQL** | Yes | Has `INTERSECT`, `EXCEPT`; supports `ALL` variants | Column names from first branch; types must reconcile; `ORDER BY` directly after set operation accepts only output names/positions |
| **MySQL** | Yes | `INTERSECT` and `EXCEPT` from MySQL 8.0.31; older versions need alternatives | Derived tables require aliases; specific casting and collation rules; trailing `ORDER BY` |
| **MariaDB** | Yes | Supports `INTERSECT`/`EXCEPT` in releases with the feature | Check engine/version, parenthesization, and casting |
| **SQL Server** | Yes | Has `INTERSECT` and `EXCEPT`; lacks PostgreSQL-style `INTERSECT ALL`/`EXCEPT ALL` | Data type precedence/conversion rules; trailing `ORDER BY`, pagination via `OFFSET ... FETCH` |
| **SQLite** | Yes | Has `INTERSECT`/`EXCEPT` with distinct semantics; no corresponding `ALL` forms | Specific type affinity and collation rules; `ORDER BY` on compound `SELECT` restricted to output columns/expressions |
| **Oracle Database** | Yes | `MINUS` common for difference; `EXCEPT` available on supporting modern versions | Strict numeric/string type-group rules, aliases, and version-specific limits; trailing `ORDER BY` |

Table entries are **directional guidance**, never a replacement for consulting documentation for your exact DBMS and version. In particular, **MySQL** and **MariaDB** are separate products with distinct histories of operator support; never infer MariaDB features from MySQL version numbers or vice versa.

### SQL Server: does not use LIMIT

Example combining and fetching 5 rows in SQL Server:

```sql
-- SQL Server:
SELECT customer_name AS person_name, gross_amount AS amount
FROM dbo.online_orders

UNION ALL

SELECT buyer_name, CAST(total_text AS decimal(12,2))
FROM dbo.store_orders

ORDER BY amount DESC, person_name ASC
OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY;
```

SQL Server also has `TOP`, but with multi-branch set operations watch which level `TOP` applies to. The snippet above uses trailing `OFFSET ... FETCH` to limit the **combined output**, rather than taking 5 rows from each branch.

### SQLite: data types and comparison

SQLite uses flexible storage classes (type affinity). Pairing a numeric-looking column with a column holding numeric text does not mean set operations will always treat them as identical types/values as expected. When working with money, use `CAST`/normalization aligned with your application's data model and test with edge-case datasets.

### Oracle: MINUS and data types

In many Oracle versions, set difference is written:

```sql
-- Oracle Database:
SELECT customer_id
FROM source_a

MINUS

SELECT customer_id
FROM source_b;
```

`MINUS` here means “in A but not in B” with distinct semantics. Newer Oracle versions add `EXCEPT` and other variants, yet do not assume every PostgreSQL `EXCEPT ALL` syntax works verbatim in Oracle. Likewise, Oracle enforces strict type-group rules in set operations; use explicit `CAST` whenever types differ.

### Preserving output aliases across all systems

A clear pattern is:

```sql
SELECT
    'ONLINE' AS source_name,
    CAST(101 AS VARCHAR(20)) AS record_key

UNION ALL

SELECT
    'STORE',
    CAST('S01' AS VARCHAR(20));
```

`CAST(... AS VARCHAR(20))` syntax and literal typing may need dialect adjustments; the **principle** is declaring stable types/aliases in the first branch and preserving the **same positional meaning** in subsequent branches.

## 25. Performance of combining and sorting

Not all set operations carry the same cost.

### UNION ALL generally avoids deduplication

`UNION ALL` keeps all rows, so semantically it does not need to detect duplicates for elimination. Distinct `UNION`/`INTERSECT`/`EXCEPT` may require comparisons, hashing, or sorting to identify matching rows.

However, there is no absolute rule that `UNION ALL` is always faster than every `UNION` in every scenario. Filters, row counts, indexes, parallel plans, and data order all play a role. The key takeaway is **picking `ALL` vs. `DISTINCT` based on business semantics before tuning**.

### A trailing ORDER BY may have to sort many rows

```sql
SELECT ...
FROM source_a
UNION ALL
SELECT ...
FROM source_b
ORDER BY some_column;
```

When both sources are huge, sorting the entire combined result can demand substantial memory or temp disk spill. Indexes on individual source tables **do not automatically guarantee** the `UNION` output is globally sorted in the desired order.

Common tuning strategies:

- Select only needed columns; avoid `SELECT *` across tables with diverging schemas.
- Use `WHERE` to shrink source row counts when filter semantics allow.
- Never use `UNION` to deduplicate if business logic needs all rows; choose `UNION ALL`.
- For massive reports, consider aggregating at an appropriate grain before or after combining per exact semantics.
- For deep pagination, check `OFFSET` cost and consider seek pagination on a shared sort key.
- Use `EXPLAIN` or equivalent execution-plan tooling to observe actual behavior.

### PostgreSQL: inspecting the plan

```sql
EXPLAIN
SELECT customer_name AS person_name, gross_amount AS amount
FROM sql208_online_orders
UNION ALL
SELECT buyer_name, CAST(total_text AS numeric(12,2))
FROM sql208_store_orders
ORDER BY amount DESC, person_name;
```

With practice tables of only three rows per source, the planner may pick a plan very different from production tables. `EXPLAIN` displays the **estimated plan** without executing the query like `EXPLAIN ANALYZE`.

**Do not twist SQL merely to make a specific operator name appear** such as `Append` or `Sort` on tiny tables; focus on understanding at which level combining, deduplication, and sorting are required.

## 26. Common errors and how to fix them

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| “different number of columns” error | Two `SELECT` branches have unequal column counts | Define a standard column list; add columns/`CAST(NULL AS type)` in matching positions |
| SQL runs, yet customer names appear in the ID column | Two same-typed columns swapped between branches | Align columns by positional meaning, not by alias |
| Outer query reports second-branch alias not found | Result names come from the first branch | Reference the first branch's alias or rename in an outer wrapper |
| `UNION` fails to merge types | Incompatible `numeric` vs. `text`/`date` at the same position | Pick a business-valid common type and `CAST` explicitly |
| Casting money string throws an error | Non-numeric characters or wrong source formatting | Clean/validate data before `CAST` |
| Monetary values get rounded or overflow | Target `DECIMAL` precision/scale too narrow | Design sufficient width and inspect metadata |
| Date column loses time-of-day | Casting `TIMESTAMP` to `DATE` | Cast only when calendar date is truly the goal |
| `UNION` returns fewer rows than sum of sources | Rows matching across all columns were deduplicated | Use `UNION ALL` when every transaction must be kept |
| `UNION` still keeps two rows for the same customer | Some column differs, such as `source_name` or `amount` | Define the exact column tuple representing duplicates |
| `UNION ALL` output “changes order” | Missing trailing `ORDER BY` | Add explicit `ORDER BY` at the presentation level |
| `ORDER BY` using a later-branch alias fails | That alias is not the shared output column name | Sort by the first branch's alias or use a derived table |
| `ORDER BY LOWER(name)` after `UNION` fails in PostgreSQL | Compound queries restrict direct sort expressions | Wrap `UNION` in a derived table, then `ORDER BY` expression outside |
| `ORDER BY 2` suddenly sorts wrong | `SELECT` column positions changed | Prefer sorting by column names |
| Pagination shows duplicate rows despite `ORDER BY` | Incomplete sort tie-breakers or data mutated between requests | Add tie-breakers; consider snapshots/keyset pagination |
| `LIMIT` caps wrong row count per source | `LIMIT` placed after `UNION` instead of per branch | Use subqueries with `LIMIT` per source, then `UNION` |
| Month/day collapses wrongly under `DISTINCT` | Selected only month or day without year | Use full date/period keys |
| Output changes across DBMSs | Different collation, implicit cast, `EXCEPT` syntax, `ORDER BY` | Check dialect/version and test on representative data |
| `NULL`s treated as duplicates in `UNION` | Distinct set operations use different duplicate rules than `=` | Check distinct semantics and choose `ALL` if rows must remain |

## 27. Practice exercises

### Exercise 1 — Column names after UNION

Given the PostgreSQL query:

```sql
SELECT
    10 AS customer_id,
    'An' AS customer_name

UNION ALL

SELECT
    20 AS user_code,
    'Bình' AS full_name;
```

What are the names of the **two result columns**? Can you put `ORDER BY full_name` at the end instead of `ORDER BY customer_name`? Why?

### Exercise 2 — Detecting positional mismatch

Two sources:

```sql
SELECT 'C01'::text AS code, 'An'::text AS name
UNION ALL
SELECT 'Bình'::text AS name, 'C02'::text AS code;
```

Can this query execute? Which column does the second row's values land in? Fix the second branch's ordering.

### Exercise 3 — Normalizing data types

The online table has `online_id INTEGER` and `amount NUMERIC(12,2)`; the store table has `store_code VARCHAR(20)` and `amount_text VARCHAR(30)`. Write a `UNION ALL` returning `record_key TEXT` and `amount NUMERIC(12,2)` in PostgreSQL.

### Exercise 4 — Counting UNION and UNION ALL results

From Section 6's data, select only **customer name and amount**.

1. How many rows does `UNION ALL` return?
2. How many rows does `UNION` return?
3. Which pairs get merged?
4. What happens if you add `source_name` to both branches and run `UNION`?

### Exercise 5 — INTERSECT and EXCEPT

On the sample tables, using `(person_name, amount)`:

1. What is the result of `online INTERSECT store`?
2. What is the result of `online EXCEPT store`?
3. What is the result of `store EXCEPT online`?
4. Why can't `EXCEPT` branches be swapped arbitrarily?

### Exercise 6 — NULL and deduplication

Predict the row count of each PostgreSQL query:

```sql
-- A
SELECT CAST(NULL AS integer) AS x
UNION
SELECT CAST(NULL AS integer) AS x;

-- B
SELECT CAST(NULL AS integer) AS x
UNION ALL
SELECT CAST(NULL AS integer) AS x;

-- C
SELECT CAST(NULL AS integer) AS x
INTERSECT
SELECT CAST(NULL AS integer) AS x;

-- D
SELECT CAST(NULL AS integer) AS x
EXCEPT
SELECT CAST(NULL AS integer) AS x;
```

Explain why you cannot deduce the results solely from `NULL = NULL` in `WHERE`.

### Exercise 7 — Sorting by alias after combining

Given:

```sql
SELECT customer_name AS person_name, gross_amount AS amount
FROM sql208_online_orders
UNION ALL
SELECT buyer_name AS buyer, CAST(total_text AS numeric(12,2)) AS value
FROM sql208_store_orders;
```

Add `ORDER BY` to sort by amount descending, name ascending. Why can't you use `ORDER BY value` in PostgreSQL?

### Exercise 8 — Expression ORDER BY

Write a PostgreSQL query combining customer names from online and store, then sorting by `LOWER(person_name)`. Do not use `LOWER(...)` directly in the compound `SELECT`'s `ORDER BY`; use a derived table.

### Exercise 9 — Hiding sort keys

Display only `person_name` and `amount`, sorted by newest date, source, and record key. Write a derived table containing `sort_day`, `source_name`, and `record_key`, then select the two display columns outside.

### Exercise 10 — Top N before or after UNION?

Two sources have many orders. Requirement A: **the two largest orders from each source**. Requirement B: **the two largest orders across both sources combined**. Where must `ORDER BY` and `LIMIT` be placed in each query to achieve the distinct goals?

### Exercise 11 — Totals and deduplication

Using the sample data, `UNION ALL` the `(person_name, amount)` pairs, then run `SUM(amount) GROUP BY person_name`. What are An's and Chi's totals? What goes wrong if you switch to `UNION` before summing?

### Exercise 12 — Designing a data contract

A new source has columns `order_uuid UUID`, `client_label TEXT`, `value_cents BIGINT`, and `created_at TIMESTAMPTZ`. The unified output requires `record_key TEXT`, `person_name TEXT`, `amount NUMERIC(12,2)`, and `occurred_on DATE`. List the conversions and risks to evaluate **before** writing `UNION ALL`.

### Exercise 13 — Cross-DBMS queries

Compare support in PostgreSQL, older MySQL versions, MySQL 8.0.31+, SQL Server, SQLite, and Oracle for `INTERSECT`/`EXCEPT`. Why shouldn't you assume `EXCEPT ALL` runs on every DBMS? In Oracle versions lacking `EXCEPT`, what is the difference operator traditionally called?

## 28. Solution hints

**Exercise 1:** The two output column names are `customer_id` and `customer_name`. Second-branch aliases `user_code` and `full_name` do not determine the shared column names. Therefore sort with `ORDER BY customer_name`, not `full_name`.

**Exercise 2:** In PostgreSQL, both positions are `text`, so the query executes yet the second row's data is swapped: `code='Bình'`, `name='C02'`. Fix to:

```sql
SELECT 'C01'::text AS code, 'An'::text AS name
UNION ALL
SELECT 'C02'::text AS code, 'Bình'::text AS name;
```

**Exercise 3:**

```sql
-- Assuming table/column names as in the exercise and all money strings are valid.
SELECT
    CAST(online_id AS text) AS record_key,
    CAST(amount AS numeric(12,2)) AS amount
FROM online

UNION ALL

SELECT
    CAST(store_code AS text),
    CAST(amount_text AS numeric(12,2))
FROM store;
```

`online` and `store` are illustrative table names. To run against the practice tables, substitute `sql208_online_orders`/`sql208_store_orders` and `gross_amount`/`total_text` respectively.

**Exercise 4:** `UNION ALL` yields **6 rows**. `UNION` yields **4 rows** because `('An',120.50)` and `('Chi',120.50)` appear in both sources. Adding `source_name` with differing values makes rows from the two sources no longer duplicate across **all columns**, so `UNION` preserves all 6 rows of the sample data.

**Exercise 5:** `INTERSECT` returns `('An',120.50)`, `('Chi',120.50)`. `online EXCEPT store` returns `('Bình',80.00)`. `store EXCEPT online` returns `('Dũng',90.00)`. `EXCEPT` has clear left-to-right directionality.

**Exercise 6:** A yields **1 NULL row**; B yields **2 NULL rows**; C yields **1 NULL row**; D yields **0 rows**. Set-operation deduplication/row-matching handles `NULL` using rules distinct from `=` in `WHERE`.

**Exercise 7:**

```sql
SELECT customer_name AS person_name, gross_amount AS amount
FROM sql208_online_orders
UNION ALL
SELECT buyer_name, CAST(total_text AS numeric(12,2))
FROM sql208_store_orders
ORDER BY amount DESC, person_name ASC;
```

`value` is only an alias in the second branch. In PostgreSQL, direct `ORDER BY` on a compound `SELECT` relies on the shared result column names/positions.

**Exercise 8:**

```sql
SELECT u.person_name
FROM (
    SELECT customer_name AS person_name
    FROM sql208_online_orders
    UNION ALL
    SELECT buyer_name
    FROM sql208_store_orders
) AS u
ORDER BY LOWER(u.person_name), u.person_name;
```

**Exercise 9:**

```sql
SELECT u.person_name, u.amount
FROM (
    SELECT customer_name AS person_name,
           gross_amount AS amount,
           created_on AS sort_day,
           'ONLINE'::text AS source_name,
           CAST(online_id AS text) AS record_key
    FROM sql208_online_orders
    UNION ALL
    SELECT buyer_name,
           CAST(total_text AS numeric(12,2)),
           sold_on,
           'STORE'::text,
           store_code
    FROM sql208_store_orders
) AS u
ORDER BY u.sort_day DESC, u.source_name, u.record_key;
```

**Exercise 10:** Requirement A needs `ORDER BY amount DESC ... LIMIT 2` inside **each branch's subquery**, followed by `UNION ALL`. Requirement B needs `UNION ALL` across **all rows first**, then `ORDER BY amount DESC, ... LIMIT 2` **at the end**.

**Exercise 11:** An = **241.00**, Chi = **241.00**. Using `UNION` removes matching pairs prior to `SUM`; each person drops to **120.50**, undercounting real transactions across both sources.

**Exercise 12:** Convert `UUID` to text using DBMS syntax; keep `client_label` as text; convert `value_cents` to unit currency via `CAST(value_cents AS numeric)/100` with suitable precision/scale; establish the **business timezone** before converting `TIMESTAMPTZ` to `DATE`, as the same instant can fall on different calendar dates in UTC vs. local time. Check overflow, fractional cents, negative numbers, currency, `NULL`s, key lengths, and formatting standards.

**Exercise 13:** PostgreSQL has `INTERSECT`/`EXCEPT` plus `ALL` variants; MySQL prior to 8.0.31 lacks direct support for these two operators, while MySQL 8.0.31+ supports them; SQL Server and SQLite support common distinct forms without PostgreSQL's full `ALL` variants; Oracle traditionally uses `MINUS` for set difference, with newer additions depending on version. Never port syntax verbatim without checking the target engine/version.

## 29. Cleaning up practice data

When finished, run only if both tables were **created by you** for this lesson and the data is no longer needed:

```sql
DROP TABLE sql208_store_orders;
DROP TABLE sql208_online_orders;
```

Never run `DROP TABLE` on production business tables or shared databases. None of the `SELECT` queries in this lesson create persistent result tables; only the `CREATE TABLE` and `INSERT` statements in the practice setup created and populated data.

## 30. Conclusion

In SQL set operations, think in terms of a **shared column interface** rather than individual source table column names:

- **Position** determines which column pairs with which.
- **Output names** usually come from the first branch, so define clear, stable aliases there.
- **Output types** must reconcile at every position; explicit `CAST` reduces ambiguity across differing source schemas.
- **`UNION ALL`** retains every row; distinct **`UNION`/`INTERSECT`/`EXCEPT`** compare full result rows and have dedicated rules for `NULL`, collation, and multiplicity.
- **Trailing `ORDER BY`** determines the presentation order of the combined result. To sort by expressions or hidden keys, wrap the set operation in a derived table.
- **Trailing `LIMIT`/`OFFSET`** paginates the **combined set**; per-branch `LIMIT` selects a **subset from each source** before combining.

A syntactically valid `UNION` query can still be wrong in business terms if branches swap column positions, cast away crucial precision, accidentally drop legitimate equal-valued transactions, or rely on unguaranteed output order. Before deploying, verify **column count, order, names, types, deduplication rules, and `ORDER BY` at the proper query level**.
