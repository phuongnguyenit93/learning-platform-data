# The NOT IN Trap When a Subquery Returns NULL

A very natural SQL query to "get customers **not in** the blocked list" is:

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

Yet if the subquery returns `NULL`, this statement can **return zero customers**, even when unblocked customers clearly exist. SQL does not necessarily raise an error; the result is simply empty. This is an especially dangerous trap because the query looks reasonable, executes cleanly, and can cause reports or jobs to silently drop all data.

The root cause is **SQL's three-valued logic**: besides `TRUE` and `FALSE`, comparisons involving `NULL` produce `UNKNOWN`. `NOT IN` does not treat `NULL` inside a subquery as an ignorable value the way many people expect.

This lesson belongs to **Database SQL → Subqueries**. It examines the semantics of `NOT IN (subquery)`, explains why a single `NULL` affects every non-matching row, shows how to use `NOT EXISTS` to express "no related record exists," and covers handling `NULL` in both the **outer query** and the **subquery**. All examples run directly in **PostgreSQL**; cross-DBMS notes appear separately.

## 1. IN, NOT IN, and Subqueries in WHERE

`IN` checks whether a value equals at least one value in a list or subquery result:

```sql
SELECT ...
FROM source_table AS s
WHERE s.key_column IN (
    SELECT t.key_column
    FROM other_table AS t
);
```

`NOT IN` expresses the negated condition:

```sql
SELECT ...
FROM source_table AS s
WHERE s.key_column NOT IN (
    SELECT t.key_column
    FROM other_table AS t
);
```

Syntactically, the right-hand side can be a constant list:

```sql
WHERE customer_id NOT IN (2, 5, 8)
```

or a single-column subquery:

```sql
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
)
```

When the subquery returns `2`, `5`, and `8`, a customer with ID `1` is not in the list and is kept. Trouble begins when the subquery also returns **`NULL`**.

### Simple Truth Table

These expressions illustrate standard SQL semantics and run in PostgreSQL:

| Expression | Logical result |
| --- | --- |
| `1 IN (1, 2)` | TRUE |
| `1 NOT IN (1, 2)` | FALSE |
| `3 IN (1, 2)` | FALSE |
| `3 NOT IN (1, 2)` | TRUE |
| `1 IN (1, NULL)` | TRUE |
| `1 NOT IN (1, NULL)` | FALSE |
| `3 IN (1, NULL)` | UNKNOWN |
| `3 NOT IN (1, NULL)` | UNKNOWN |

The last row is the crux: **`3 NOT IN (1, NULL)` is not TRUE**, because SQL lacks enough information to confirm `3` differs from every item in the list. Since one item is `NULL`, comparing against it yields UNKNOWN.

## 2. Three-Valued Logic: Why Does NULL Change the Result?

In SQL, `NULL` represents the **absence of a known value** in an expression context. It does not automatically equal 0, an empty string, or another missing value.

Standard comparisons involving `NULL` typically evaluate to `UNKNOWN`:

```sql
-- PostgreSQL
SELECT 1 = NULL::INTEGER AS one_equals_null,
       1 <> NULL::INTEGER AS one_differs_from_null,
       NULL::INTEGER = NULL::INTEGER AS two_nulls_equal;
```

All three columns return `NULL`, representing the logical state UNKNOWN.

Negation truth table:

| Condition `p` | `NOT p` |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

The `WHERE` clause **retains a row only when the condition evaluates to TRUE**. Rows evaluating to FALSE or UNKNOWN are discarded.

```sql
SELECT 1 AS example
WHERE 1 NOT IN (2, NULL);
```

This query returns **0 rows**. Not because 1 actually appears in the list, but because `NOT IN` evaluates to UNKNOWN.

### Comparing Against NULL Does Not Become FALSE

A common misconception:

> "Customer ID is 1, and NULL is not 1, so surely 1 differs from NULL is true."

In SQL logic, `NULL` represents an unknown value. Hence `1 <> NULL` asserts neither TRUE nor FALSE; it is UNKNOWN.

To test for a missing value, use `IS NULL` or `IS NOT NULL`:

```sql
SELECT NULL::INTEGER IS NULL AS is_missing,
       1 IS NOT NULL AS known_number;
```

Both expressions evaluate to TRUE. Testing **value absence** with `IS NULL` is fundamentally different from comparing two concrete values with `=` or `<>`.

## 3. NOT IN Means "Different from Every Element," Not "Different from at Least One"

Consider:

```sql
5 NOT IN (2, 3, NULL)
```

In SQL logic, this means 5 must **differ from every element**:

```sql
5 <> 2
AND 5 <> 3
AND 5 <> NULL
```

Each piece:

- `5 <> 2` is TRUE.
- `5 <> 3` is TRUE.
- `5 <> NULL` is UNKNOWN.

Combined:

```text
TRUE AND TRUE AND UNKNOWN = UNKNOWN
```

Thus `5 NOT IN (2, 3, NULL)` is UNKNOWN and dropped by `WHERE`.

By contrast, if the tested value **actually appears** in the list:

```sql
2 NOT IN (2, 3, NULL)
```

the result is FALSE, because element `2` definitely matches the left-hand value:

```text
2 <> 2     → FALSE
2 <> 3     → TRUE
2 <> NULL  → UNKNOWN

FALSE AND TRUE AND UNKNOWN → FALSE
```

**With a list containing both normal values and `NULL`:**

- Rows **matching a known element**: `NOT IN` returns FALSE.
- Rows not matching any known element: `NOT IN` typically returns UNKNOWN due to the `NULL` element.
- Neither group is selected by `WHERE`.

That is why a single `NULL` in a subquery can wipe out the entire `NOT IN` result set.

### NOT IN and <> ALL

For a single-column subquery:

```sql
x NOT IN (SELECT y FROM t)
```

is semantically equivalent to:

```sql
x <> ALL (SELECT y FROM t)
```

`ALL` requires `x <> y` to hold for **every** `y`. If a `NULL` produces UNKNOWN on one comparison and no comparison produces FALSE, the overall result is UNKNOWN.

`IN` corresponds to `= ANY`: **at least one** true equality match suffices to return TRUE. That is why `NULL` does not stop `1 IN (1, NULL)` from returning TRUE.

## 4. PostgreSQL Hands-On: Seeing the Bug Immediately on Sample Data

Create two temporary tables in **one PostgreSQL practice session**:

- `candidate_customers_197`: candidate customers under evaluation.
- `blocked_customers_197`: blocked customer IDs, including one `NULL` row representing incomplete data entry.

Temporary tables live only for the current connection session. If you already created tables with these names, open a new session or rename them before re-running.

### Step 1: Create Tables and Load Data

```sql
CREATE TEMP TABLE candidate_customers_197 (
    candidate_row_id INTEGER PRIMARY KEY,
    customer_id      INTEGER,
    customer_name    TEXT NOT NULL
);

INSERT INTO candidate_customers_197
    (candidate_row_id, customer_id, customer_name)
VALUES
    (1, 1,    'An'),
    (2, 2,    'Bình'),
    (3, 3,    'Chi'),
    (4, 4,    'Dũng'),
    (5, NULL, 'Unassigned customer'),
    (6, 5,    'Hà'),
    (7, 6,    'Lan');

CREATE TEMP TABLE blocked_customers_197 (
    block_row_id INTEGER PRIMARY KEY,
    customer_id  INTEGER,
    reason       TEXT NOT NULL
);

INSERT INTO blocked_customers_197
    (block_row_id, customer_id, reason)
VALUES
    (1, 2,    'Block requested'),
    (2, 5,    'Account locked'),
    (3, NULL, 'Missing ID in entry');
```

Inspect the tables:

```sql
SELECT candidate_row_id, customer_id, customer_name
FROM candidate_customers_197
ORDER BY candidate_row_id;

SELECT block_row_id, customer_id, reason
FROM blocked_customers_197
ORDER BY block_row_id;
```

The blocked list contains:

```text
customer_id
-----------
2
5
NULL
```

Known customer IDs that are **not blocked** are `1`, `3`, `4`, `6`. The row with `customer_id = NULL` cannot be identified by a concrete customer ID.

### Step 2: Write NOT IN Intuitively

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name
FROM candidate_customers_197 AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers_197 AS b
)
ORDER BY c.candidate_row_id;
```

**Result: 0 rows.**

Why?

- Customers `2` and `5`: excluded because they match the block list (`NOT IN` = FALSE).
- Customers `1`, `3`, `4`, `6`: do not match 2 or 5, yet comparing against `NULL` yields UNKNOWN (`NOT IN` = UNKNOWN).
- Unassigned customer (`customer_id = NULL`): testing against a non-empty list also yields UNKNOWN.

Because `WHERE` keeps only TRUE, zero rows survive. This is **correct under SQL semantics**, yet almost certainly **not the author's business intent**.

### Step 3: Display the Three-Valued Result Instead of Only Filtering

In PostgreSQL, a boolean column with value UNKNOWN is displayed as SQL `NULL`:

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_id IN (
           SELECT b.customer_id
           FROM blocked_customers_197 AS b
       ) AS is_in_blocked_list,
       c.customer_id NOT IN (
           SELECT b.customer_id
           FROM blocked_customers_197 AS b
       ) AS is_not_in_blocked_list
FROM candidate_customers_197 AS c
ORDER BY c.candidate_row_id;
```

Logical output:

| candidate_row_id | customer_id | `is_in_blocked_list` | `is_not_in_blocked_list` |
| ---: | ---: | --- | --- |
| 1 | 1 | UNKNOWN (`NULL`) | UNKNOWN (`NULL`) |
| 2 | 2 | TRUE | FALSE |
| 3 | 3 | UNKNOWN (`NULL`) | UNKNOWN (`NULL`) |
| 4 | 4 | UNKNOWN (`NULL`) | UNKNOWN (`NULL`) |
| 5 | `NULL` | UNKNOWN (`NULL`) | UNKNOWN (`NULL`) |
| 6 | 5 | TRUE | FALSE |
| 7 | 6 | UNKNOWN (`NULL`) | UNKNOWN (`NULL`) |

You can also test directly whether an expression is UNKNOWN:

```sql
SELECT
    (1 NOT IN (2, NULL)) IS UNKNOWN AS is_unknown,
    (2 NOT IN (2, NULL)) IS FALSE   AS is_false;
```

Both columns return TRUE. Never mistake "no rows returned" for the query not running; it ran and dropped every row due to predicate logic.

## 5. First Fix: Exclude NULL Inside the Subquery

If the business rule is "compare customers against **known blocked IDs**," write:

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name
FROM candidate_customers_197 AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers_197 AS b
    WHERE b.customer_id IS NOT NULL
)
ORDER BY c.candidate_row_id;
```

Now the subquery returns `2`, `5`, **with no `NULL`**. The output includes:

| candidate_row_id | customer_id | customer_name |
| ---: | ---: | --- |
| 1 | 1 | An |
| 3 | 3 | Chi |
| 4 | 4 | Dũng |
| 7 | 6 | Lan |

The unassigned customer (`candidate_row_id = 5`) does not appear because `NULL NOT IN (2,5)` is still UNKNOWN.

### You Must Handle Outer NULLs Too

To state clearly "select only customers **who have an ID** and are not in the blocked list," write both predicates:

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT b.customer_id
      FROM blocked_customers_197 AS b
      WHERE b.customer_id IS NOT NULL
  )
ORDER BY c.candidate_row_id;
```

The inner `IS NOT NULL` prevents a `NULL` block entry from triggering UNKNOWN. The outer `IS NOT NULL` ensures an unassigned customer is never treated as confirmed unblocked.

**The two `IS NOT NULL` checks serve distinct roles**, even though on this non-empty sample subquery the inner filter already caused the outer `NULL` row to drop.

### When Is This Approach Appropriate?

Filtering `NULL` inside the subquery fits when:

- Block entries with `NULL` customer IDs are known to be **incomplete/corrupt rows** that cannot block a specific customer ID.
- Business rules permit **ignoring unknown block IDs** during comparison.
- You still want `NOT IN` because semantics and types are well controlled.
- Every outer value is also ensured non-`NULL`, or handled by an explicit policy.

Never apply `WHERE b.customer_id IS NOT NULL` mechanically if a `NULL` row in the block table means something else, such as "block all unassigned customers." In that case, write an explicit business predicate.

## 6. Usually Preferred Fix: NOT EXISTS

`NOT EXISTS` verifies that **no row exists** in a subquery **satisfying the correlation condition** with the outer row.

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name
FROM candidate_customers_197 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id = c.customer_id
)
ORDER BY c.candidate_row_id;
```

This is a *correlated subquery*: `b.customer_id = c.customer_id` references column `c` from the outer query row.

For each customer:

1. Search the block table for at least one row where `b.customer_id = c.customer_id` evaluates to TRUE.
2. `EXISTS` returns TRUE if a matching row exists, FALSE otherwise.
3. `NOT EXISTS` flips that TRUE/FALSE result.
4. `WHERE` keeps the customer when `NOT EXISTS` is TRUE.

**A block-table row with `customer_id = NULL` does not poison the entire predicate with UNKNOWN the way `NOT IN` does.** It simply fails `b.customer_id = c.customer_id` under standard `=`, because that comparison yields UNKNOWN rather than TRUE.

### There Is One Important Difference in Results

The `NOT EXISTS` query above returns rows **1, 3, 4, 5, 7**. It includes **candidate_row_id = 5**, where `c.customer_id` is `NULL`!

Why? For an unassigned customer:

```sql
b.customer_id = NULL
```

is never TRUE for any row in the block table—not even the row with `b.customer_id = NULL`. Thus the correlated subquery returns zero rows, making `NOT EXISTS` TRUE.

If the rule restricts to customers **with a valid ID**, add an outer predicate:

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers_197 AS b
      WHERE b.customer_id = c.customer_id
  )
ORDER BY c.candidate_row_id;
```

The result is **1, 3, 4, 7**—precisely customers with IDs `1`, `3`, `4`, `6`.

**Key takeaway:** `NOT EXISTS` avoids the subquery `NULL` trap, yet **does not make the business decision for outer `NULL` values on your behalf**. Always decide explicitly whether rows missing an ID should be kept, dropped, or routed to a separate review bucket.

## 7. Why Do EXISTS/NOT EXISTS Avoid "NULL Poisoning"?

`EXISTS (subquery)` checks only **whether the subquery returns at least one row**. It does not care whether the `SELECT` list emits a number, string, or `NULL`.

```sql
-- PostgreSQL: the subquery has one row, even though the selected value is NULL
SELECT EXISTS (
    SELECT NULL::INTEGER
) AS row_exists;
```

The result is TRUE.

Conversely:

```sql
-- The subquery returns zero rows
SELECT EXISTS (
    SELECT NULL::INTEGER WHERE FALSE
) AS row_exists;
```

The result is FALSE.

In the anti-join pattern:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id = c.customer_id
)
```

`SELECT 1` is merely a readable convention. Writing `SELECT *` has the exact same row-existence semantics; selected column contents do not decide `EXISTS`.

### Comparisons Still Follow Three-Valued Logic

Distinguish two levels:

- `EXISTS`/`NOT EXISTS` itself returns TRUE or FALSE based on **subquery row count**.
- `WHERE b.customer_id = c.customer_id` **inside** the subquery still obeys three-valued logic; comparing against `NULL` yields UNKNOWN and does not emit a row.

Therefore, do not claim "`NOT EXISTS` always treats two `NULL`s as unequal" as a universal business rule. It strictly asks whether any **row matches the written predicate**.

## 8. Comparing NOT IN, NOT EXISTS, and LEFT JOIN Anti-Join

For the requirement "select customers with a known ID and **no matching block record**," you have three SQL options.

### 8.1. NOT IN with Both Sides Non-NULL

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT b.customer_id
      FROM blocked_customers_197 AS b
      WHERE b.customer_id IS NOT NULL
  )
ORDER BY c.candidate_row_id;
```

### 8.2. NOT EXISTS with Non-NULL Outer Key

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers_197 AS b
      WHERE b.customer_id = c.customer_id
  )
ORDER BY c.candidate_row_id;
```

### 8.3. LEFT JOIN ... IS NULL

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
LEFT JOIN blocked_customers_197 AS b
  ON b.customer_id = c.customer_id
WHERE c.customer_id IS NOT NULL
  AND b.block_row_id IS NULL
ORDER BY c.candidate_row_id;
```

All three return `candidate_row_id` **1, 3, 4, 7** on the sample data.

In the third option, `b.block_row_id` is the **non-nullable primary key** of the block table. When no matching `b` row exists, `LEFT JOIN` fills right-hand columns with `NULL`, so `b.block_row_id IS NULL` detects unmatched rows.

Never test a right-hand column that can be `NULL` on **real** rows to detect unmatched records, especially if the join condition permits matching `NULL`s under special rules. A non-nullable key is the safe marker for missing matches after `LEFT JOIN`.

### Which One Should You Pick?

| Approach | Readability advantage | Caveats to watch |
| --- | --- | --- |
| `NOT IN (subquery)` | Compact, natural for set value exclusion | `NULL` in subquery can turn condition into UNKNOWN; outer side also needs a `NULL` policy |
| `NOT EXISTS` | Directly reads "no matching record exists" | Must write correlation condition properly; handle outer `NULL` per requirements |
| `LEFT JOIN ... IS NULL` | Fits well if query already uses `LEFT JOIN` | Put join predicates in `ON` and test a non-nullable right-hand key |

You cannot declare universally that `NOT EXISTS` is always faster than `NOT IN`. Optimizers often compile both into anti-joins or pick different plans based on statistics and nullability. Choose first for **correctness and clarity**, then test performance on real data.

## 9. Special Case: Empty Subquery

An important exception: `NOT IN` against an **empty result set** returns TRUE, even when the left-hand value is `NULL`.

Logical definition:

> "Value x differs from **every** element in the empty set" holds because zero elements contradict it.

Observe in PostgreSQL:

```sql
SELECT 1 NOT IN (
    SELECT 2 WHERE FALSE
) AS known_value_not_in_empty;

SELECT NULL::INTEGER NOT IN (
    SELECT 2 WHERE FALSE
) AS null_value_not_in_empty;
```

**Both return TRUE.**

Consequently, never overgeneralize that "`NULL NOT IN (...)` is always UNKNOWN." That holds for **non-empty sets**, whereas on an empty set the result is TRUE.

### Why Does This Matter for IS NOT NULL Filters?

Suppose you patched the trap by filtering `NULL` inside the subquery:

```sql
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers_197 AS b
    WHERE b.customer_id IS NOT NULL
      AND b.reason = 'Nonexistent'
)
```

In the sample data, no row has reason `'Nonexistent'`, so the subquery is empty. Then **even the customer with `c.customer_id IS NULL` passes `NOT IN`**.

To always exclude unassigned customers, put `c.customer_id IS NOT NULL` **separately** in the outer `WHERE`:

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT b.customer_id
      FROM blocked_customers_197 AS b
      WHERE b.customer_id IS NOT NULL
        AND b.reason = 'Nonexistent'
  )
ORDER BY c.candidate_row_id;
```

This returns every customer **who has a known ID** (1, 2, 3, 4, 5, 6), since no blocked IDs match that filter.

Takeaway: filtering `NULL` inside the subquery **does not replace** an explicit `NULL` check in the outer query.

## 10. When Both Sides Are NULL: Should They Count as a Match?

One business domain might treat two missing values as **the same state**, while another treats them as unknown identities that **must never match each other**.

If you want `NULL` on both sides to match, PostgreSQL provides `IS NOT DISTINCT FROM`:

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id IS NOT DISTINCT FROM c.customer_id
)
ORDER BY c.candidate_row_id;
```

Because the block table has a row with `customer_id = NULL`, the subquery now **matches** the outer row whose ID is `NULL`. Thus the unassigned customer is excluded, leaving **1, 3, 4, 7**.

Compare:

| Correlation predicate | Does outer `NULL` match inner `NULL`? |
| --- | --- |
| `b.customer_id = c.customer_id` | No; comparison yields UNKNOWN |
| `b.customer_id IS NOT DISTINCT FROM c.customer_id` | Yes; returns TRUE when both are `NULL` |

In most customer systems, "both lack a `customer_id`" **does not prove** two records belong to the same customer. Using null-safe equality must come from a real data contract, not just to force an expected output.

A cleaner way when you only want customers with IDs is **keeping `c.customer_id IS NOT NULL`**, rather than deciding whether two `NULL`s match.

## 11. Another Bug: Forgetting the Correlation Predicate in NOT EXISTS

`NOT EXISTS` works only when the subquery checks **a link to each outer row**.

Example with **wrong intent**:

```sql
SELECT c.candidate_row_id
FROM candidate_customers_197 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
)
ORDER BY c.candidate_row_id;
```

The subquery here **has no predicate referencing `c`**. Because the block table has at least one row, `EXISTS` is always TRUE and `NOT EXISTS` is always FALSE for every customer. Once again you get 0 rows—this time due to an uncorrelated subquery, **not** `NULL`.

A subtler mistake:

```sql
-- Wrong if trying to find customer IDs not in the blocked list
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id IS NOT NULL
)
```

The subquery still only asks "does the block table have any non-`NULL` ID at all?", not "does it have an ID **equal to the current customer's ID**?"

The correct condition must link them:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id = c.customer_id
)
```

Read `NOT EXISTS` out loud in plain English:

> "Keep customer `c` **if there does not exist** a row `b` **whose `customer_id` equals `c`'s `customer_id`**."

If you cannot state **which columns link the inner row to the outer row**, your query likely misses the intended relationship.

## 12. Be Careful with AND/OR Inside the Subquery

Suppose the block list also has an active flag. The goal is to exclude customers with an **active** block record, not those with only expired records.

Illustrative syntax assuming table `blocked_records` has `customer_id` and `is_active`:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_records AS b
    WHERE b.customer_id = c.customer_id
      AND b.is_active = TRUE
);
```

Both `b.customer_id = c.customer_id` and `b.is_active = TRUE` must hold **on the same row `b`** for the outer row to be excluded.

When conditions grow complex:

```sql
WHERE b.customer_id = c.customer_id
  AND (
       b.is_active = TRUE
       OR b.block_reason = 'PERMANENT'
  )
```

parentheses enforce "matching customer AND (active block OR permanent block)."

If you omit parentheses:

```sql
-- Wrong semantics: a PERMANENT record for any other customer matches the subquery
WHERE b.customer_id = c.customer_id
  AND b.is_active = TRUE
   OR b.block_reason = 'PERMANENT'
```

because `AND` binds tighter than `OR`, a `PERMANENT` record for **any customer anywhere** causes `NOT EXISTS` to return FALSE for every customer. That is another anti-join trap—unrelated to `NULL`, yet common when editing multi-condition SQL.

## 13. Composite Keys and Multi-Column NOT IN

In multi-tenant applications, an entity may be identified by **two columns** `(tenant_id, order_id)` instead of `order_id` alone.

Some engines, including PostgreSQL, allow row-value comparisons in `NOT IN`:

```sql
-- PostgreSQL
SELECT o.tenant_id, o.order_id
FROM orders AS o
WHERE (o.tenant_id, o.order_id) NOT IN (
    SELECT b.tenant_id, b.order_id
    FROM blocked_orders AS b
);
```

This syntax illustrates the case when those tables exist. If **any key component can be `NULL`**, row comparisons are also governed by three-valued logic. A `NULL` in the subquery **can** turn some non-matching pairs into UNKNOWN.

Subtle detail: with multiple columns, two tuples can be proven **definitely unequal** if at least one known column differs, even when another column is `NULL`. Do not claim that a row containing `NULL` in the subquery always turns **every** outer row into UNKNOWN for composite `NOT IN`; the exact result depends on each pair of values.

### Expressing Composite Keys with NOT EXISTS

It is usually easier to reason about:

```sql
SELECT o.tenant_id, o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_orders AS b
    WHERE b.tenant_id = o.tenant_id
      AND b.order_id  = o.order_id
);
```

Both key parts must match together. Never match on `order_id` alone if different tenants can share the same order number.

If `tenant_id` or `order_id` is nullable, you still need an explicit `NULL` policy as before. When both are non-`NULL` primary keys, "no matching key pair exists" is crystal clear.

### Standalone Example Without Base Tables

```sql
WITH orders(tenant_id, order_id) AS (
    VALUES ('T1'::TEXT, 101), ('T1', 102), ('T2', 101)
),
blocked(tenant_id, order_id) AS (
    VALUES ('T1'::TEXT, 101)
)
SELECT o.tenant_id, o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked AS b
    WHERE b.tenant_id = o.tenant_id
      AND b.order_id = o.order_id
)
ORDER BY o.tenant_id, o.order_id;
```

The result is **(T1,102)** and **(T2,101)**. Despite having `order_id = 101`, order T2–101 is not excluded because it does not belong to tenant T1.

## 14. EXCEPT and Set Difference: Not Identical to NOT IN

Another way to find values in set A that are absent from set B is `EXCEPT` (on engines that support it):

```sql
SELECT customer_id
FROM candidate_customers_197
EXCEPT
SELECT customer_id
FROM blocked_customers_197;
```

On our practice data, this returns IDs `1`, `3`, `4`, `6`.

Why is `NULL` absent from the result? In set operations like `EXCEPT`, the DBMS uses **distinctness semantics for set deduplication**, where two `NULL`s are treated as equal for set matching/deduplication. Because the block list also contains `NULL`, the missing value is subtracted out of the candidate set.

**Never infer from `EXCEPT` that `NULL = NULL` returns TRUE in `WHERE`.** Those are two distinct SQL contexts.

Additionally, single-column `EXCEPT`:

- Returns only `customer_id`, without `customer_name` or other columns.
- Uses set semantics by default, **deduplicating** output values.
- Is not equivalent to an anti-join that must preserve **every candidate row** when IDs repeat or detail columns are required.
- Has varying syntax and support across DBMSs and versions.

If you need "keep every customer row with its name and details, minus rows matching the block list," `NOT EXISTS` expresses it more directly.

## 15. How Can NULL Sneak Into a Subquery?

A base table might declare an ID column `NOT NULL`, yet that **does not guarantee every expression emitted by the subquery is non-`NULL`**.

Common pathways:

### 15.1. Nullable Source Column

```sql
SELECT b.customer_id
FROM blocked_customers_197 AS b;
```

In our sample table, `customer_id` lacks a `NOT NULL` constraint, so a `NULL` row is schema-valid.

### 15.2. LEFT JOIN Produces NULL Even on a NOT NULL Column

Suppose the right-hand table has a non-nullable primary key, yet no match is found:

```sql
SELECT b.customer_id
FROM source_records AS s
LEFT JOIN blocked_customers AS b
  ON b.customer_id = s.customer_id;
```

Unmatched left rows produce `b.customer_id = NULL` in the **join output**, even though `blocked_customers.customer_id` itself is `NOT NULL`. Feeding that query into `NOT IN` can still trigger the `NULL` trap.

`source_records` and `blocked_customers` here illustrate another system's tables, not tables created in this practice script.

### 15.3. CASE, NULLIF, or Conversion Functions Producing NULL

```sql
SELECT NULLIF(b.customer_id, 0) AS normalized_id
FROM blocked_customers_197 AS b;
```

If an ID `0` exists, `NULLIF(...,0)` turns it into `NULL`. Similarly, `CASE ... ELSE NULL END` or arithmetic on missing inputs can emit `NULL`.

Never check only the base column's DDL. Inspect the **actual `SELECT` expression inside the subquery**, along with all joins and filters producing the comparison set.

### 15.4. Application Parameters and Temporary Lists

An ID list passed from application code can contain `NULL` or expand into a temporary table containing `NULL`. If an application emits:

```sql
WHERE customer_id NOT IN (2, 5, NULL)
```

the exact same bug occurs. It is not exclusive to subqueries; subqueries simply make it harder to notice because table data changes over time.

## 16. When Is NOT IN Actually Fine?

`NOT IN` is **not a broken operator**. It works cleanly when the tested value is known and the reference set contains no `NULL`.

Example:

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (2, 5)
ORDER BY c.candidate_row_id;
```

Result: 1, 3, 4, 7.

`NOT IN` also works well when the subquery selects a column **proven non-nullable**—such as a non-nullable primary key—and the outer side follows an explicit policy:

```sql
SELECT c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT b.block_row_id
      FROM blocked_customers_197 AS b
  );
```

Wait: this query only demonstrates that `block_row_id` is a non-`NULL` primary key. **It does not fulfill the requirement to find unblocked customers**, because it compares a customer ID to a block-table row ID (`block_row_id`)—two different concepts. An exclusion predicate is valid only when **both columns share the same identifier domain**. Never switch columns merely to dodge `NULL` while breaking relational meaning.

A sounder schema design in production sets the blocked customer ID column to `NOT NULL` if **every block record must reference a valid customer ID**. Records lacking an ID should be routed to a separate ingestion/validation workflow rather than silently leaking `NULL` into filter lists.

### Guarantees in Schema and in Queries

Both layers complement each other:

- **Schema:** `NOT NULL` constraints, foreign keys, and ingestion validation where appropriate.
- **Query:** `IS NOT NULL` on outer or inner sides per filtering rules, or `NOT EXISTS` with explicit correlation predicates.

Strong schema constraints keep queries concise and give the optimizer useful guarantees, yet derived expressions and outer joins still require inspection.

## 17. Writing Safe Queries for Reports and Business Workflows

A customer classification workflow may require three distinct labels:

- `blocked`: customer ID has a matching block record.
- `not_blocked`: customer ID is known and has no matching block record.
- `unknown_customer_id`: customer lacks an ID, leaving insufficient info to classify either way.

Instead of filtering and dropping the third group, emit a **status column**:

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name,
       CASE
           WHEN c.customer_id IS NULL THEN 'unknown_customer_id'
           WHEN EXISTS (
               SELECT 1
               FROM blocked_customers_197 AS b
               WHERE b.customer_id = c.customer_id
           ) THEN 'blocked'
           ELSE 'not_blocked'
       END AS customer_block_status
FROM candidate_customers_197 AS c
ORDER BY c.candidate_row_id;
```

Result:

| candidate_row_id | customer_id | customer_block_status |
| ---: | ---: | --- |
| 1 | 1 | not_blocked |
| 2 | 2 | blocked |
| 3 | 3 | not_blocked |
| 4 | 4 | not_blocked |
| 5 | `NULL` | unknown_customer_id |
| 6 | 5 | blocked |
| 7 | 6 | not_blocked |

This explicitly models **three business states** without conflating missing-ID customers with confirmed unblocked customers.

To filter strictly to confirmed unblocked customers, use the `NOT EXISTS` query from Section 6. To retain missing-ID rows for manual review, build an explicit workflow rather than defaulting them to "not blocked."

## 18. Performance: Do Not Tune by Slogan

A popular slogan says "always replace `NOT IN` with `NOT EXISTS` because it's faster." That statement is too simplistic across DBMSs and datasets.

What actually drives the query plan includes:

- Row counts of the outer and inner tables.
- Presence of indexes on correlation keys.
- Whether columns have `NOT NULL` constraints.
- Selectivity of subquery filters.
- Single-column vs. multi-column keys.
- Correlated expressions, complex functions, or type casts.
- How each DBMS/version optimizes `NOT IN` and `NOT EXISTS` into anti-joins.

In PostgreSQL, inspect the plan with:

```sql
EXPLAIN
SELECT c.candidate_row_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers_197 AS b
      WHERE b.customer_id = c.customer_id
  );
```

Depending on statistics and data size, the optimizer may choose a hash anti-join, nested loop anti-join, or another plan. On tiny practice tables, sequential scans remain the most efficient choice.

**Order of priorities:** semantic correctness → readability and `NULL` safety → measure real performance → optimize if needed. Never swap a semantically right filter for a "faster" wrong one.

## 19. DBMS Differences and Notes

| DBMS | What to keep in mind |
| --- | --- |
| **PostgreSQL** | `NOT IN` and comparisons with `NULL` obey three-valued logic; `NOT EXISTS` is standard for anti-joins. Has `IS [NOT] DISTINCT FROM` for null-safe equality. |
| **MySQL** | `NOT IN` with `NULL` requires the same caution. MySQL provides the null-safe equality operator `<=>` when business rules match two `NULL`s. |
| **SQL Server** | Under standard `NULL` comparison semantics, `NOT IN` has the same trap. Legacy `ANSI_NULLS` settings can affect older environments; never rely on session settings instead of explicit query logic. |
| **Oracle Database** | `NULL` inside a subquery prevents `NOT IN` from returning non-matching rows as expected. In Oracle, zero-length strings are typically treated as `NULL`, requiring extra care on string keys. |
| **SQLite** | `NOT IN` exhibits the same `NULL` and empty-set cases; SQLite uses dynamic typing, so ensure compared identifiers have compatible types. |

Versions and optimizer strategies differ, yet reasoning through **TRUE/FALSE/UNKNOWN** applies reliably across standard cases. Never assume any DBMS strips `NULL`s automatically before evaluating `NOT IN`.

## 20. Common Mistakes and How to Spot Them

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `NOT IN (SELECT id ...)` unexpectedly returns 0 rows | Subquery contains at least one `NULL` | Check `IS NULL` in subquery output; consider `NOT EXISTS` or intentional `NULL` filtering |
| Missing-ID customers vanish from output | Left side is `NULL` and inner set is non-empty | Define left-side policy: filter, keep, or classify separately |
| After filtering `NULL` in subquery, missing-ID customers suddenly appear | Subquery became **empty** | Add `c.customer_id IS NOT NULL` if only customers with IDs belong |
| `NOT EXISTS` retains customers with `customer_id = NULL` | `=` against `NULL` yields no match in subquery | Handle outer `NULL` explicitly |
| `NOT EXISTS` returns 0 rows for everyone | Forgot correlation predicate on a non-empty inner table | Ensure `b.customer_id = c.customer_id` is present |
| Switching to `<> ALL` still hits UNKNOWN | `<> ALL` has the same semantics as `NOT IN` | Fix the `NULL` handling, not just syntax |
| Using `COALESCE(id,-1)` to match NULL causes wrong matches | `-1` might be a real ID or distorts "unknown" semantics | Use clear key policies, or `IS NOT DISTINCT FROM` if null-safe matching is truly desired |
| `LEFT JOIN` filtering `right.some_nullable_column IS NULL` returns extra rows | Column can be `NULL` on real right-side rows | Check a non-nullable key on the right side |
| Switching to `EXCEPT` drops duplicate rows | `EXCEPT` applies set semantics by default | Use `NOT EXISTS` when preserving every source row |
| Anti-join leaks across tenants | Correlation uses only `order_id`, omitting `tenant_id` | Match all composite key columns |
| Query is slow | Missing index, large data, or complex predicates | Inspect `EXPLAIN`, indexes, and stats; avoid tuning by slogan |
| Base table has no `NULL`s yet subquery still emits `NULL` | `LEFT JOIN`, `CASE`, `NULLIF`, or derived expressions | Inspect the **actual subquery output**, not just base column DDL |

## 21. Practice Exercises

Use the two temporary tables `candidate_customers_197` and `blocked_customers_197` from Section 4. **Predict every result using three-valued logic before running it.**

### Exercise 1. Distinguishing TRUE, FALSE, and UNKNOWN

Predict:

```sql
SELECT
    1 NOT IN (2, 5) AS a,
    1 NOT IN (2, 5, NULL) AS b,
    2 NOT IN (2, 5, NULL) AS c,
    NULL::INTEGER NOT IN (2, 5) AS d;
```

Explain each column using the "different from every element" definition.

### Exercise 2. Subquery Containing NULL

Write `NOT IN` to find customers not in `blocked_customers_197` without filtering `NULL`. How many rows return? Why?

### Exercise 3. Filtering NULL on the Right Sides

Rewrite Exercise 2 to:

- Ignore `customer_id IS NULL` in the block list.
- Exclude customers with `customer_id IS NULL`.
- Keep customers who have no matching block ID.

Predict the `candidate_row_id`s returned.

### Exercise 4. Switching to NOT EXISTS

Write a correlated query using `NOT EXISTS`, first **without** checking `c.customer_id IS NOT NULL`, then with that check added. On which row do the two results differ? Why?

### Exercise 5. Empty Subquery

Predict:

```sql
SELECT NULL::INTEGER NOT IN (
    SELECT 1 WHERE FALSE
) AS result_for_null;
```

Is the result TRUE, FALSE, or UNKNOWN?

### Exercise 6. Uncorrelated NOT EXISTS

Which rows does this return?

```sql
SELECT c.candidate_row_id
FROM candidate_customers_197 AS c
WHERE NOT EXISTS (
    SELECT 1 FROM blocked_customers_197
);
```

Explain the bug regarding the relationship between the two tables.

### Exercise 7. Matching NULL with NULL per Business Rules

Use `IS NOT DISTINCT FROM` inside `NOT EXISTS` to treat `NULL` on both sides as matching. For which customer does the output differ from using `=`? When is such matching wrong in business terms?

### Exercise 8. LEFT JOIN Anti-Join

Write a `LEFT JOIN` between candidates and the block list, keeping only customers with a known ID and no block record. Use `b.block_row_id IS NULL` to detect unmatched rows.

### Exercise 9. Unexpected NULLs in Ingested Data

Write a `SELECT` checking how many rows in the block table have `customer_id IS NULL` vs. known IDs. Propose a way to handle missing data without shirking source data cleanup.

### Exercise 10. Multi-Tenant Composite Keys

Given:

```text
orders:   (T1,101), (T1,102), (T2,101)
blocked:  (T1,101)
```

Write `NOT EXISTS` returning orders not on the block list by **both `tenant_id` and `order_id`**. Why can't you compare `order_id` alone?

### Exercise 11. EXCEPT and Preserving Row Details

Run `EXCEPT` on the two `customer_id` sets. Compare the IDs returned with the `NOT EXISTS` result. If you need `customer_name` and every candidate row, which approach should you choose?

### Exercise 12. Defining Business Status Labels

Create a `customer_block_status` column using `CASE` with three labels: `'blocked'`, `'not_blocked'`, and `'unknown_customer_id'`. Keep **all seven rows** so the distinction among valid unblocked, blocked, and unassigned customers is clear.

## 22. Answer Hints

### Exercise 1

- `a = TRUE`: 1 differs from both 2 and 5.
- `b = UNKNOWN`: differs from 2 and 5, yet indeterminate against `NULL`.
- `c = FALSE`: 2 is in the list, so negated `IN` is FALSE.
- `d = UNKNOWN`: left-hand `NULL` against a non-empty list cannot conclude "different from all."

### Exercise 2

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers_197 AS b
)
ORDER BY c.candidate_row_id;
```

Returns **0 rows** because the inner set is `2, 5, NULL`: IDs 2 and 5 are dropped via FALSE; the rest hit UNKNOWN.

### Exercise 3

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT b.customer_id
      FROM blocked_customers_197 AS b
      WHERE b.customer_id IS NOT NULL
  )
ORDER BY c.candidate_row_id;
```

Returned `candidate_row_id`s: **1, 3, 4, 7**.

### Exercise 4

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id = c.customer_id
)
ORDER BY c.candidate_row_id;
```

Returns **1, 3, 4, 5, 7**. Adding `c.customer_id IS NOT NULL` in the outer `WHERE` drops row 5, leaving **1, 3, 4, 7**. Because `NULL = NULL` does not return TRUE, plain `NOT EXISTS` finds no match for an outer `NULL`.

### Exercise 5

Result is **TRUE**: the subquery returns zero rows, so `NOT IN` holds vacuously over the empty set, even when the left-hand value is `NULL`.

### Exercise 6

Returns **0 rows**: the block table is non-empty, so the subquery has rows for **every candidate**. `NOT EXISTS` returns FALSE due to missing correlation with `c`.

### Exercise 7

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers_197 AS b
    WHERE b.customer_id IS NOT DISTINCT FROM c.customer_id
)
ORDER BY c.candidate_row_id;
```

Result: **1, 3, 4, 7**. The `NULL`-ID customer (row 5) is excluded because it matches the `NULL`-ID block row under this operator. Yet "both lack an ID" does not prove two records belong to the same person, so use this only when data policy permits.

### Exercise 8

```sql
SELECT c.candidate_row_id, c.customer_id
FROM candidate_customers_197 AS c
LEFT JOIN blocked_customers_197 AS b
  ON b.customer_id = c.customer_id
WHERE c.customer_id IS NOT NULL
  AND b.block_row_id IS NULL
ORDER BY c.candidate_row_id;
```

Result: **1, 3, 4, 7**.

### Exercise 9

```sql
SELECT
    COUNT(*) FILTER (WHERE customer_id IS NULL)
        AS missing_ids,
    COUNT(customer_id) AS known_ids
FROM blocked_customers_197;
```

Result: `missing_ids = 1` and `known_ids = 2`. Route missing-ID rows to a remediation/verification queue, reject empty IDs at write time, and enforce `NOT NULL` when the data contract requires it.

### Exercise 10

```sql
WITH orders(tenant_id, order_id) AS (
    VALUES ('T1'::TEXT, 101), ('T1', 102), ('T2', 101)
),
blocked(tenant_id, order_id) AS (
    VALUES ('T1'::TEXT, 101)
)
SELECT o.tenant_id, o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked AS b
    WHERE b.tenant_id = o.tenant_id
      AND b.order_id  = o.order_id
)
ORDER BY o.tenant_id, o.order_id;
```

Result: **(T1,102)** and **(T2,101)**. Comparing `order_id` alone would wrongly exclude T2–101.

### Exercise 11

```sql
SELECT customer_id FROM candidate_customers_197
EXCEPT
SELECT customer_id FROM blocked_customers_197;
```

Values returned are `1,3,4,6` (order not guaranteed without `ORDER BY`). `NOT EXISTS` preserves IDs, names, and individual candidate rows, making it better when filtering detail records.

### Exercise 12

```sql
SELECT c.candidate_row_id,
       c.customer_id,
       c.customer_name,
       CASE
           WHEN c.customer_id IS NULL
               THEN 'unknown_customer_id'
           WHEN EXISTS (
               SELECT 1
               FROM blocked_customers_197 AS b
               WHERE b.customer_id = c.customer_id
           ) THEN 'blocked'
           ELSE 'not_blocked'
       END AS customer_block_status
FROM candidate_customers_197 AS c
ORDER BY c.candidate_row_id;
```

Returns all seven rows with accurate statuses; customer 5 keeps `'unknown_customer_id'` instead of being forced into `'not_blocked'`.

## 23. Checklist Before Using NOT IN with a Subquery

Whenever facing "get rows **not present in** another dataset," walk through these questions:

1. **Do both compared columns share the same meaning?** They must share an identifier domain; never swap columns just because one is `NOT NULL`.
2. **Can the right-hand side emit `NULL`?** Check source columns, `LEFT JOIN`s, `CASE`, `NULLIF`, temp lists, and derived expressions.
3. **Can the left-hand side be `NULL`?** If so, decide whether to keep, exclude, or tag as "unknown."
4. **Can the subquery be empty?** `NOT IN` over an empty set returns TRUE, even for a `NULL` left side.
5. **Is the requirement set-value exclusion or non-existence of a matching record?** For relational anti-joins, `NOT EXISTS` usually aligns better with business language.
6. **If using `NOT EXISTS`, is the correlation predicate present?** E.g., `b.customer_id = c.customer_id`; include all components for composite keys.
7. **Should two `NULL`s count as a match?** That is a business rule, not a default property of `NOT EXISTS`.
8. **Should duplicate source rows be preserved?** `EXCEPT` and `NOT EXISTS` behave differently on duplicates and detail columns.
9. **Once semantics are right, how does it perform?** Check statistics, indexes, and `EXPLAIN` rather than picking syntax by slogan.

Most important takeaway: **`NOT IN` does not automatically ignore `NULL` inside a subquery.** A single `NULL` row can turn "not in the list" into UNKNOWN for every non-matching known value, causing `WHERE` to wipe out the output. `NOT EXISTS` is usually a safer expression for "no related record," provided you still write accurate correlation predicates and handle outer `NULL`s according to data rules.
