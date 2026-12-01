# NULL, NOT IN, and Three-Valued Semantics When Rewriting Queries

In SQL, `NULL` represents unknown data or the absence of a defined value. Consequently, comparisons with `NULL` do not behave like comparisons between two ordinary numbers or strings. SQL uses three-valued logic consisting of `TRUE`, `FALSE`, and `UNKNOWN`. This characteristic directly affects `WHERE`, `JOIN`, `IN`, `NOT IN`, `NOT EXISTS`, and any predicate rewrite.

A common mistake is replacing `NOT IN` with `NOT EXISTS`, writing `= NULL` to find missing values, or adding `COALESCE` without analyzing semantics. The rewritten SQL may run faster yet return a different set of rows. In the **DATABASE_PERFORMANCE** module, optimization must rely on workload measurement, execution plans, statistics, and data access mechanisms; therefore, you must get the logic right first, then evaluate plans and performance. The module covers index design, SQL improvements, identifying transaction contention, I/O and memory bottlenecks, and verifying results after changes.

This lesson belongs to the **Predicates and Expressions** chapter and focuses on how `NULL` impacts three-valued semantics, the pitfalls of `NOT IN`, and principles for rewriting queries while preserving business rules.

## 1. What Does NULL Mean?

`NULL` is not zero, an empty string, the string `'NULL'`, or a special value that can be compared using the `=` operator. It indicates that a value is unknown, not provided, or not applicable in the data context.

For example, a customers table might have `middle_name` as `NULL` when a customer did not provide a middle name. A `shipped_at` column might be `NULL` when an order has not yet shipped. The two cases carry different business meanings, yet both require queries to handle missing values explicitly.

None of the following expressions evaluate to `TRUE`:

```sql
NULL = NULL       -- UNKNOWN
NULL = 10         -- UNKNOWN
NULL <> 10        -- UNKNOWN
NULL > 10         -- UNKNOWN
NOT (NULL = 10)   -- UNKNOWN
```

To test whether a column is `NULL`, use `IS NULL` or `IS NOT NULL`:

```sql
SELECT customer_id
FROM customers
WHERE middle_name IS NULL;
```

Do not write `middle_name = NULL`, because that comparison returns `UNKNOWN` for every row, including rows where `middle_name` is `NULL`.

## 2. Three-Valued Logic in SQL

In standard two-valued logic, a condition can only be true or false. SQL adds `UNKNOWN` to represent an indeterminate outcome caused by `NULL` participating in an expression.

### 2.1. Truth Tables for NOT, AND, and OR

| P | `NOT P` |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

| P | Q | `P AND Q` | `P OR Q` |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Several key rules:

- `TRUE AND UNKNOWN` is `UNKNOWN`, because it is unknown whether the second condition holds.
- `FALSE AND UNKNOWN` is `FALSE`, because one false operand makes the entire AND false.
- `TRUE OR UNKNOWN` is `TRUE`, because one true operand makes the entire OR true.
- `FALSE OR UNKNOWN` is `UNKNOWN`, because the result still depends on the unknown operand.
- `NOT UNKNOWN` remains `UNKNOWN`; negating an unknown condition does not turn it into true.

These rules explain why adding `NOT`, flipping `AND` to `OR`, or moving predicates into/out of a subquery can change the selected row set.

### 2.2. WHERE Retains Only Rows Evaluating to TRUE

The `WHERE` clause retains only rows where the predicate expression evaluates to `TRUE`. Rows evaluating to `FALSE` or `UNKNOWN` are both filtered out.

Example:

```sql
SELECT employee_id, bonus
FROM employees
WHERE bonus > 1000;
```

If `bonus` is `NULL`, the comparison `bonus > 1000` evaluates to `UNKNOWN`, so that row does not appear in the output. This does not mean `bonus` is considered less than or equal to 1000; it simply cannot be determined whether the condition holds.

The distinction between `FALSE` and `UNKNOWN` still matters inside larger expressions, in `CASE`, under negation, and when moving logic elsewhere. Do not collapse these two states into a single notion of "false" when rewriting queries.

### 2.3. CHECK and Other Contexts

Not every SQL clause treats `UNKNOWN` the same way as `WHERE`. In many relational DBMSs, a `CHECK` constraint only rejects a row when the expression evaluates to `FALSE`; an `UNKNOWN` result is typically accepted. Thus, `CHECK (age >= 18)` does not necessarily forbid `age IS NULL`; requiring an age also needs `NOT NULL`.

Example:

```sql
CREATE TABLE members (
    member_id BIGINT PRIMARY KEY,
    age INTEGER NOT NULL CHECK (age >= 18)
);
```

Here `NOT NULL` and `CHECK` serve two distinct roles: `NOT NULL` forbids a missing age, while `CHECK` restricts permitted age values. Exact behavior should be verified per DBMS, and you should never assume `CHECK` substitutes for `NOT NULL`.

## 3. How Do IN and NOT IN Actually Work?

`IN` checks whether a value equals at least one element in a list or result set. Logically, it resembles an OR of equality comparisons.

```sql
customer_id IN (10, 20, 30)
```

is similar to:

```sql
customer_id = 10
OR customer_id = 20
OR customer_id = 30
```

`NOT IN` is the negation of `IN`, corresponding to all inequality comparisons needing to be true. It can be thought of closely as `<> ALL` over the value set. Because `UNKNOWN` propagates through `NOT`, `AND`, and `OR`, a single `NULL` in the list can turn the result of `NOT IN` into `UNKNOWN`.

### 3.1. NULL in a NOT IN List

Consider the predicate:

```sql
WHERE customer_id NOT IN (10, 20, NULL)
```

For `customer_id = 30`, the individual comparisons are:

```text
30 <> 10     TRUE
30 <> 20     TRUE
30 <> NULL   UNKNOWN
TRUE AND TRUE AND UNKNOWN = UNKNOWN
```

Because `WHERE` discards `UNKNOWN`, the row with `customer_id = 30` is discarded as well. If the list contains `NULL`, values that do not match the remaining elements typically cannot make `NOT IN` evaluate to `TRUE`.

Example that can cause a logic bug:

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

If `blocked_customers.customer_id` has even one `NULL` row, unblocked customers can vanish from the results. The query succeeds without throwing an error, making this a subtle semantic bug if you only check syntax or runtime execution.

### 3.2. NOT IN Outcomes Across Different Cases

| Left Value | Right Set | `NOT IN` Result | Kept by WHERE? |
|---|---|---|---|
| 30 | `{10, 20}` | TRUE | Yes |
| 10 | `{10, 20}` | FALSE | No |
| 30 | `{10, 20, NULL}` | UNKNOWN | No |
| NULL | `{10, 20}` | UNKNOWN | No |
| NULL | empty set | TRUE per `ALL` rule on empty set | Yes |
| 30 | empty set | TRUE | Yes |

The empty-set case is an easily overlooked detail: no element contradicts the "not equal to every element" condition, so `NOT IN` is true even when the left value is `NULL`. Consequently, adding `left_column IS NOT NULL` to every `NOT IN` query does not always preserve identical semantics.

### 3.3. IN Can Also Return UNKNOWN

`IN` is not immune to `NULL`. Example:

```sql
WHERE customer_id IN (10, 20, NULL)
```

For `customer_id = 30`, no element equals 30 and there is a comparison with `NULL`, so the result is `UNKNOWN`. For `customer_id = 10`, the result is `TRUE` because one comparison already evaluated to true; `UNKNOWN` on another element does not erase that `TRUE`.

## 4. The NOT IN Subquery Pitfall

The issue commonly surfaces when the column inside the subquery can contain `NULL`:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
);
```

Suppose `blocked_customers` holds `10`, `20`, and `NULL`. For customer `30`, checking inequality against all values cannot be determined as true because `30 <> NULL` is `UNKNOWN`. The row is discarded.

Before using `NOT IN`, answer:

- Is the column inside the subquery constrained as `NOT NULL`?
- Does current data contain `NULL`?
- Could future writes introduce `NULL`?
- If the left key is `NULL`, does business logic want to keep or exclude that row?
- Can the right-hand subset be empty?

Do not merely run a query checking current data and declare it safe. Schema constraints and write rules determine whether `NULL` can appear in the future.

## 5. Rewriting NOT IN Using NOT EXISTS

`NOT EXISTS` checks whether a subquery returns any rows. It does not evaluate a list of comparisons the way `NOT IN` does; it simply asks whether any row satisfies the correlated condition.

Anti-join example meaning "no blocking record matches the customer ID":

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

For `c.customer_id = 30`, a row with `b.customer_id = NULL` does not make the equality predicate `TRUE`, so that row produces no match in the subquery. If no ID matches, `NOT EXISTS` is `TRUE` and customer 30 is retained.

This is usually the right way to express the business rule "select rows that have no matching related row." However, never treat `NOT EXISTS` as an automatic, universally equivalent drop-in replacement for `NOT IN`.

### 5.1. Difference When the Left Key Is NULL

When `c.customer_id IS NULL`:

- `c.customer_id NOT IN (non-empty subquery)` is usually `UNKNOWN`, so `WHERE` drops the row.
- `NOT EXISTS (... WHERE b.customer_id = c.customer_id)` is `TRUE` if no comparison evaluates to `TRUE`; comparing `NULL = NULL` yields `UNKNOWN`, producing no matching row.

Therefore, `NOT EXISTS` can keep a left-side row with a `NULL` key, whereas `NOT IN` drops it when the right-hand set is non-empty. If business rules prohibit a missing left key, state that explicitly:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers AS b
      WHERE b.customer_id = c.customer_id
  );
```

The `IS NOT NULL` condition here is a business decision: only select customers with a defined ID. It is not an optimization you can add arbitrarily.

### 5.2. Difference When the Right Key Contains NULL

If `blocked_customers.customer_id` contains `NULL`, `NOT EXISTS` still looks for matching values with `=` and ignores `NULL` rows because the comparison never evaluates to `TRUE`. Meanwhile, `NOT IN` is affected by `NULL` in the right-hand set.

If the intent is "no blocked ID equals the customer ID," `NOT EXISTS` usually captures the requirement accurately. If you want to use `NOT IN`, ensure the subset contains no `NULL`s, for example:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT b.customer_id
      FROM blocked_customers AS b
      WHERE b.customer_id IS NOT NULL
  );
```

The query above explicitly excludes `NULL` customer IDs and filters `NULL` out of the right-hand set. This is an explicit null policy; confirm it matches business rules.

### 5.3. When Do Both Approaches Produce the Same Result Set?

If both the left key and the right key are guaranteed `NOT NULL`, then `NOT IN` and `NOT EXISTS` with the corresponding equality predicate typically return the same rows:

```sql
-- NOT IN
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
);

-- NOT EXISTS
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

The `NOT NULL` guarantee must be enforced by the schema or data invariants, not merely observed in a single test run. Even when two queries are semantically equivalent, performance still depends on the DBMS, statistics, indexes, row counts, and execution plan.

### 5.4. Exact Emulation of NOT IN Semantics in WHERE

If the requirement is to preserve the exact row set selected by `NOT IN`, including when the right-hand set is empty, write the rule explicitly:

- Right-hand set is empty: `NOT IN` is `TRUE`, even when the left key is `NULL`.
- Right-hand set is non-empty: select only when the left key is not `NULL`, no matching value exists, and the right-hand set contains no `NULL`.
- If a match exists or a `NULL` yields an indeterminate result, `WHERE` does not keep the row.

An equivalent expression for row retention in `WHERE` can be written as follows. The CTE `s` represents the right-hand key set of the actual query:

```sql
WITH s AS (
    SELECT right_key
    FROM right_table
    WHERE ...
)
SELECT l.*
FROM left_table AS l
WHERE NOT EXISTS (SELECT 1 FROM s)
   OR (
       l.left_key IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM s AS r WHERE r.right_key = l.left_key
       )
       AND NOT EXISTS (
           SELECT 1 FROM s AS r WHERE r.right_key IS NULL
       )
   );
```

This expression illustrates set semantics in `WHERE`; it can evaluate the subquery repeatedly and is not a default optimization pattern. In practice, prefer expressing the actual business rule with `NOT EXISTS` and explicit null predicates. If you need to preserve `UNKNOWN` as a value returned in `SELECT` or used elsewhere, check all three logic states rather than just row filtering.

## 6. LEFT JOIN ... IS NULL as an Anti-Join

Another way to find rows without a match is `LEFT JOIN` followed by filtering for rows with no right-side counterpart:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
WHERE b.customer_id IS NULL;
```

This pattern is commonly called an anti-join. When no right-side row matches, `LEFT JOIN` produces a result row with right-side columns filled with `NULL`; the condition `b.customer_id IS NULL` keeps that row.

### 6.1. Checking the Column Used to Detect Non-Matches

To make `LEFT JOIN ... IS NULL` reliable, check a right-side column guaranteed not to be `NULL` in every matched row—typically the primary key or a `NOT NULL` constrained column:

```sql
SELECT c.customer_id
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
WHERE b.blocked_id IS NULL; -- blocked_id is a NOT NULL primary key
```

If you check a nullable right-side column, a matched row can be mistaken for an unmatched row. This is a common mistake when checking a nullable business attribute instead of an identifying key.

### 6.2. Placing Right-Table Conditions in the Right Clause

Consider finding customers with no open orders. The status predicate belongs in `ON`:

```sql
SELECT c.customer_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'OPEN'
WHERE o.order_id IS NULL;
```

If you move `o.status = 'OPEN'` down into `WHERE`, the `NULL`-extended rows generated by `LEFT JOIN` are eliminated by the comparison, turning behavior into an inner-join-like filter. Condition placement in `ON` vs. `WHERE` carries different meanings for outer joins.

In many DBMSs, the optimizer can transform both `NOT EXISTS` and `LEFT JOIN ... IS NULL` into the same anti-join strategy. Do not pick one syntax merely believing it is always faster; inspect the execution plan and measure on a real workload.

## 7. Explicit NULL Comparisons

If business logic wants two `NULL` values to be treated as "equal" in a comparison, the standard `=` operator does not do that. Several DBMSs support null-safe comparison operators:

- `IS NOT DISTINCT FROM` treats two values as equal if they match normally or if both are `NULL`.
- `IS DISTINCT FROM` is the null-safe negation of that comparison.
- MySQL supports the `<=>` operator for null-safe equality.

Example in SQL syntax supporting `IS NOT DISTINCT FROM`:

```sql
SELECT *
FROM source_rows AS s
JOIN target_rows AS t
  ON s.external_code IS NOT DISTINCT FROM t.external_code;
```

In MySQL, the equivalent expression can use:

```sql
ON s.external_code <=> t.external_code
```

Support depends on the DBMS and version. Do not replace `=` with a null-safe comparison merely to "avoid UNKNOWN": the two operators have different semantics. If both columns are `NULL`, null-safe equality treats them as matching, which can produce many joined rows if the data contains many `NULL`s.

## 8. COALESCE and Sentinel Values: Not Automatically Safe

A commonly seen pattern replaces `NULL` with a sentinel value:

```sql
WHERE COALESCE(status, 'UNKNOWN') <> 'CLOSED'
```

This treats `NULL` like a concrete status. However, it is safe only if the sentinel cannot collide with real data and business rules genuinely intend to treat `NULL` that way.

Risks include:

- The sentinel value might appear in real data, conflating two distinct states.
- Wrapping a column in a function can hinder standard B-tree index usage, unless the DBMS supports a matching expression/function-based index.
- The sentinel's data type and collation can trigger conversions or alter comparison behavior.
- The expression can mask missing data instead of handling its true meaning.

If you want to keep all statuses other than `CLOSED`, including `NULL`, write it explicitly:

```sql
WHERE status <> 'CLOSED'
   OR status IS NULL
```

If you want to keep only defined statuses other than `CLOSED`:

```sql
WHERE status IS NOT NULL
  AND status <> 'CLOSED'
```

The two expressions represent different null policies. Choose based on business requirements, then check the execution plan to see how explicit conditions affect indexes and cardinality estimates.

## 9. NULL in JOIN, GROUP BY, and Aggregate Functions

### 9.1. Standard Equality JOIN Conditions

In a join:

```sql
SELECT *
FROM a
JOIN b ON a.external_id = b.external_id;
```

`NULL` on either side never produces a match because `NULL = NULL` is `UNKNOWN`, not `TRUE`. If business logic requires two missing values to match, use a DBMS-supported null-safe comparison or model keys explicitly.

### 9.2. GROUP BY and DISTINCT

In grouping or deduplication operations, SQL generally groups `NULL` values together into a single group or treats them as one value for distinctness, even though `NULL = NULL` remains `UNKNOWN`. This is a rule of those operator contexts, not something deduced from ordinary equality comparisons.

Example:

```sql
SELECT region, COUNT(*)
FROM customers
GROUP BY region;
```

Rows with `region IS NULL` are typically grouped into a single `NULL` group. Check what that group means to the business before filtering it out.

### 9.3. COUNT and Aggregate Functions

`COUNT(*)` counts rows, including rows with `NULL` columns. `COUNT(column)` counts only non-`NULL` values in that column. Functions such as `SUM`, `AVG`, `MIN`, and `MAX` generally ignore `NULL` values; if no non-null values exist, the result can be `NULL`.

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(bonus) AS rows_with_bonus,
    AVG(bonus) AS average_bonus
FROM employees;
```

Do not use `COALESCE(AVG(bonus), 0)` if `0` would mislead readers into thinking the actual average is zero when there is simply no bonus data. If displaying `0` is required, ensure reports distinguish "no data" from "average equals zero."

## 10. Rewriting Queries Without Changing Semantics

Before swapping `NOT IN`, `NOT EXISTS`, `LEFT JOIN`, or `COALESCE`, explicitly define the `NULL` policy on both sides.

A safe workflow:

1. **Determine the meaning of missing data.** Does `NULL` mean unknown, absent, not applicable, or incomplete?
2. **Inspect schema constraints.** Does the column have `NOT NULL`, primary key, foreign key, or check constraints guaranteeing no `NULL`s?
3. **List edge cases.** Left value `NULL`, right value `NULL`, matching value present, no matching value, and empty subset.
4. **State the intended rule clearly.** For example, "no blocking record with the same defined ID exists" differs from "not equal to every value in the set under `NOT IN` semantics."
5. **Create a small test dataset.** Include enough `NULL`s, duplicates, and empty-set cases.
6. **Compare before/after results.** Compare returned keys and rows—not merely total row counts if duplicates are possible.
7. **Inspect execution plans.** Evaluate anti-join, semi-join, scan/seek, estimated vs. actual rows, loops, and I/O.
8. **Measure under representative workload.** Compare latency, throughput, CPU, I/O, and impact on other queries.

### 10.1. Test Dataset for NOT IN

You can create a small dataset to observe the logic:

```sql
CREATE TABLE candidates (
    candidate_id INTEGER
);

CREATE TABLE excluded_ids (
    excluded_id INTEGER
);

INSERT INTO candidates (candidate_id)
VALUES (10), (20), (30), (NULL);

INSERT INTO excluded_ids (excluded_id)
VALUES (10), (NULL);
```

Run both queries:

```sql
SELECT candidate_id
FROM candidates
WHERE candidate_id NOT IN (
    SELECT excluded_id FROM excluded_ids
);
```

```sql
SELECT c.candidate_id
FROM candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM excluded_ids AS e
    WHERE e.excluded_id = c.candidate_id
);
```

The `NOT IN` query keeps no unmatched values because the right-hand set contains `NULL`. The `NOT EXISTS` query keeps `30` and may also keep the `candidate_id IS NULL` row, because no equality comparison yields `TRUE`. This is a semantic difference that must be decided explicitly.

If you want `NOT EXISTS` while excluding `NULL` candidate IDs, add a predicate:

```sql
WHERE c.candidate_id IS NOT NULL
  AND NOT EXISTS (...)
```

When testing, inspect individual rows to understand the output before running against large datasets.

## 11. Impact on the Optimizer and Indexes

Correct logic is the prerequisite; only then inspect how query phrasing affects the execution plan.

### 11.1. NOT EXISTS Can Become an Anti-Semi Join

Many DBMSs can transform correlated `NOT EXISTS` into an anti-semi join operator or an equivalent plan shape. If the inner key column is indexed, the optimizer can quickly check for a matching row and stop as soon as the first match is found.

This does not guarantee `NOT EXISTS` is always faster than `NOT IN`. With `NOT NULL` constraints, both queries can optimize to similar plans. Outcomes depend on the DBMS, version, statistics, row counts, and subquery shape.

### 11.2. Indexes on Correlated Keys

For the query:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

an index on `blocked_customers(customer_id)` can accelerate existence checks. If the query also filters by status or tenant, a composite index may need to be evaluated based on predicate order and actual workload.

Do not add an index merely because you see `NOT EXISTS`. Check the plan for repeated inner scans, loop counts, rows read, selectivity, and query frequency. For small datasets, a scan may be cheaper.

### 11.3. Function-Wrapped Predicates and Sargability

Predicates like `COALESCE(column, value) = ...` or functions applied to columns can reduce standard index usability, depending on the DBMS and optimizer. If the goal is checking `NULL`, `IS NULL` usually expresses it directly. If you must search by an expression, consider an expression/function-based index after verifying support and measuring maintenance cost.

Replacing `NOT IN` with `NOT EXISTS` can also change plan shape. Use `EXPLAIN` or the equivalent tool to inspect anti-joins, index seeks/scans, estimated vs. actual rows, and waits to understand the impact.

## 12. Common Rewrite Mistakes

- **Using `= NULL`:** the expression returns `UNKNOWN`; use `IS NULL`.
- **Assuming `NULL = NULL`:** standard equality does not consider two `NULL`s equal.
- **Not checking for NULLs inside a NOT IN subquery:** a single `NULL` can eliminate all unmatched rows.
- **Replacing NOT IN with NOT EXISTS without checking the left key:** rows with a `NULL` left key can be kept by `NOT EXISTS`.
- **Adding `IS NOT NULL` arbitrarily:** can break the empty-subset case where `NOT IN` returns `TRUE`.
- **Using LEFT JOIN and checking a nullable column:** matched rows where that column is `NULL` look unmatched.
- **Moving a right-table filter from ON to WHERE:** can turn an outer join into inner-join behavior.
- **Using COALESCE with arbitrary sentinels:** can conflate valid values with missing states and alter index usability.
- **Comparing only row counts:** two results with the same count yet different keys or values can still be wrong.
- **Optimizing before confirming business rules:** speedups are meaningless if filtering logic changed.

## 13. Self-Check Exercises

### Exercise 1: NOT IN Containing NULL

A subquery returns IDs `5`, `8`, and `NULL`. The outer condition is `product_id NOT IN (subquery)`. Is a row with `product_id = 12` retained by `WHERE`?

**Answer hint:** No. Comparisons `12 <> 5` and `12 <> 8` are `TRUE`, but `12 <> NULL` is `UNKNOWN`. The combined result is `UNKNOWN`, so `WHERE` discards the row.

### Exercise 2: NOT EXISTS Retaining NULL Keys

A query uses `NOT EXISTS` with `b.external_id = c.external_id`. A row has `c.external_id` as `NULL`, and no row in `b` matches.

**Question:** Is the left row retained? If business rules require retaining only defined IDs, how should it be written?

**Answer hint:** `NOT EXISTS` evaluates to `TRUE` because no row makes the comparison `TRUE`, so the row with a `NULL` key is retained. To keep only defined IDs, add `c.external_id IS NOT NULL`.

### Exercise 3: LEFT JOIN Anti-Join

You use `LEFT JOIN blocked_customers b` followed by `WHERE b.comment IS NULL` to find unblocked customers. However, `comment` can be `NULL` even when a blocking row exists.

**Question:** Why can the result be wrong, and what should the check be changed to?

**Answer hint:** A matched row can still have `comment IS NULL`, causing it to be mistaken for an unmatched row. Check a right-side column guaranteed to be `NOT NULL`, typically the primary key such as `b.blocked_id IS NULL`.

### Exercise 4: Choosing a NULL Policy

A report lists accounts not appearing in a list of locked accounts. `account_id` in both tables should never be missing by design, though legacy data might violate that rule.

**Task:** Explain how to verify and choose a rewrite.

**Answer hint:** Inspect constraints and data quality, decide how legacy `NULL` rows should be handled, then use `NOT EXISTS` with equality if the requirement is "no matching locked ID exists," or `NOT IN` when both sides are guaranteed non-`NULL`. Compare returned key sets before/after and measure execution plans on representative data.

### Checklist Before Rewriting Predicates Involving NULL

- [ ] Distinguished `TRUE`, `FALSE`, and `UNKNOWN`.
- [ ] Confirmed `WHERE` keeps only rows evaluating to `TRUE`.
- [ ] Checked for `NULL` on the left side and in the right-hand result set of `IN`/`NOT IN`.
- [ ] Considered the empty-subquery case.
- [ ] Defined the business policy for missing keys.
- [ ] Checked whether `NOT EXISTS` could keep left rows with `NULL` keys.
- [ ] If using `LEFT JOIN ... IS NULL`, chose a `NOT NULL` right-side column to detect non-matches.
- [ ] Placed right-table conditions accurately in `ON` or `WHERE`.
- [ ] Avoided unsafe `COALESCE` sentinel values.
- [ ] Compared result sets and execution plans before and after.
- [ ] Measured latency, throughput, I/O, and query cost on a representative workload.

`NULL` causes SQL to operate under three-valued logic, so `NOT IN`, `NOT EXISTS`, and `LEFT JOIN ... IS NULL` are equivalent only when nullability and semantic conditions are explicitly established. Clarify your missing-data policy, test edge cases, compare result sets, and only then optimize the execution plan. This approach preserves correctness while still letting you evaluate indexes, anti-joins, and query costs with solid metrics.
