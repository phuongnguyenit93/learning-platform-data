# NULL and Common Misunderstandings of Three-Valued Logic

## 1. NULL Changes How SQL Conditions Are Read

In SQL, `NULL` denotes an absent value according to the column's semantics. It can represent information that is unknown, not provided, or not applicable. Therefore, `NULL` is not the number 0, an empty string, or an ordinary value that can be compared using `=`.

When an ordinary comparison receives `NULL` as an operand, the result is typically `UNKNOWN`. SQL uses three-valued logic:

- `TRUE`: the condition is true.
- `FALSE`: the condition is false.
- `UNKNOWN`: it cannot yet be determined whether it is true or false.

This directly affects `WHERE`, `JOIN`, `HAVING`, `CASE`, negation, and data constraints. A query can run to completion yet still exclude rows the author expected to keep.

For example, the `employees` table has `salary` as follows:

| employee_id | salary |
| --- | ---: |
| 1 | 60000 |
| 2 | 40000 |
| 3 | NULL |

For the third row, the condition `salary > 50000` is not false—it is unknown. In `WHERE`, both false and unknown are not selected. Understanding this difference is fundamental to avoiding hard-to-spot SQL bugs.

## 2. Do Not Use `= NULL` or `<> NULL`

The following two expressions do not check for null the way SQL beginners often expect:

```sql
WHERE manager_id = NULL
WHERE manager_id <> NULL
```

Both `NULL = NULL` and `NULL <> NULL` yield `UNKNOWN`. Therefore, the conditions above fail to select rows with a null `manager_id`.

Use the dedicated predicates instead:

```sql
-- Select rows with a null value
WHERE manager_id IS NULL

-- Select rows with a non-null value
WHERE manager_id IS NOT NULL
```

`IS NULL` and `IS NOT NULL` return true or false. They test the null state of an expression rather than comparing values with the equality operator.

Some DBMSs support `IS DISTINCT FROM` and `IS NOT DISTINCT FROM` to compare two values in a null-safe manner. Under this approach, two nulls are considered not distinct; one null and one non-null value are considered distinct. Some DBMSs have a dedicated operator such as `<=>`. Check the syntax of the dialect you are using.

```sql
-- Null-safe comparison in DBMSs supporting standard syntax
WHERE old_value IS DISTINCT FROM new_value
```

## 3. `WHERE` Keeps Only Rows Evaluating to TRUE

`WHERE` does not keep every row where the condition is "not false". It only keeps rows where the condition is `TRUE`.

```sql
SELECT employee_id
FROM employees
WHERE salary > 50000;
```

| salary | `salary > 50000` | Kept? |
| ---: | --- | --- |
| 60000 | TRUE | Yes |
| 40000 | FALSE | No |
| NULL | UNKNOWN | No |

This is why a row with unknown data disappears from the result even when the author only thought of true and false cases.

If the business requirement is "get employees with salary over 50,000 or unknown salary", write it explicitly:

```sql
SELECT employee_id
FROM employees
WHERE salary > 50000
   OR salary IS NULL;
```

If the requirement is "get employees guaranteed not to have salary over 50,000", clarify whether unknown counts as meeting the condition. Do not use `NOT` and assume null is automatically treated as the opposite case.

## 4. `NOT` Does Not Turn UNKNOWN Into TRUE

In three-valued logic:

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

With `AND`, one false side suffices to make the whole expression false; if there is no false but there is unknown, the result is unknown:

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | UNKNOWN | UNKNOWN |
| FALSE | UNKNOWN | FALSE |
| UNKNOWN | UNKNOWN | UNKNOWN |

With `OR`, one true side suffices to make the whole expression true; if there is no true but there is unknown, the result is unknown:

| A | B | A OR B |
| --- | --- | --- |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | UNKNOWN |
| TRUE | UNKNOWN | TRUE |
| UNKNOWN | UNKNOWN | UNKNOWN |

Therefore:

```sql
NOT (salary > 50000)
```

does not select rows with a null `salary`. For that row, `salary > 50000` is unknown, and its negation remains unknown.

A commonly misunderstood query:

```sql
SELECT employee_id
FROM employees
WHERE salary <= 50000;
```

The author might assume this is the complement of `salary > 50000`. Yet null rows appear in neither result. To classify completely, add a null branch:

```sql
SELECT employee_id,
       CASE
           WHEN salary > 50000 THEN 'ABOVE'
           WHEN salary <= 50000 THEN 'AT_OR_BELOW'
           ELSE 'UNKNOWN'
       END AS salary_band
FROM employees;
```

## 5. The `NOT IN` Trap When a List Contains NULL

This is one of the most common SQL bugs involving null.

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

Suppose `blocked_customers` has IDs `C01`, `C02`, and a null row. For customer `C03`, no ID matches, yet comparing against the null element yields unknown. Because there is no result affirming the entire `NOT IN` condition, the expression can become unknown and row `C03` is excluded by `WHERE`.

You can think of `x IN (a, b, c)` as a chain of comparisons combined with `OR`; `NOT IN` negates that result. If no comparison is true yet one comparison is unknown, the result remains unknown.

### Using NOT EXISTS for Exclusion

A typically better expression is:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

`NOT EXISTS` checks whether any row satisfies the correlation condition. A row in `blocked_customers` having a null `customer_id` does not turn the existence check into unknown.

However, if `c.customer_id` can also be null, the comparison `b.customer_id = c.customer_id` is not true. In that case, `NOT EXISTS` can retain customer rows missing an ID. If the customer ID is required, filter explicitly:

```sql
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers AS b
      WHERE b.customer_id = c.customer_id
  );
```

`NOT EXISTS` is usually the easier-to-reason-about choice for anti-joins, though you must still define the policy for null keys on the outer side.

## 6. `IN`, `NOT IN`, `ANY`, and `ALL` Are All Affected by UNKNOWN

`IN` does not always return true or false. If no element matches but the list contains null, the result can be unknown:

```sql
SELECT 1
WHERE 7 IN (2, NULL);      -- UNKNOWN

SELECT 1
WHERE 7 IN (7, NULL);      -- TRUE
```

The second case remains true because one comparison already matched. The remaining null does not erase the true result.

Quantified predicates can also return unknown:

```sql
value > ANY (subquery)
value > ALL (subquery)
```

`ANY` is true if at least one comparison is true; `ALL` is true if every comparison is true. If neither true nor false can be concluded due to null values without a deciding case, the result can be unknown. When using them for filtering, check for nulls in the subset and the meaning of an empty set.

With an empty subset, `ANY` returns false because no element satisfies the condition; `ALL` returns true because no element violates it. This is the logical rule of quantifiers, though it can surprise authors who think an empty set must always mean "no results".

## 7. `BETWEEN` and `NOT BETWEEN` Can Also Be UNKNOWN

`BETWEEN` checks whether a value falls within an inclusive range. Logically, it is equivalent to being greater than or equal to the lower bound and less than or equal to the upper bound:

```sql
value BETWEEN low_value AND high_value
```

If `value`, `low_value`, or `high_value` is null, one or both comparisons can become unknown. `NOT BETWEEN` negates that result, so unknown remains unknown.

```sql
SELECT order_id
FROM orders
WHERE created_at NOT BETWEEN :from_time AND :to_time;
```

If either time parameter is null, the query may return no rows because the condition is undetermined. If parameters are mandatory, validate before sending the query; otherwise, explicitly define the meaning of an open-bounded range.

## 8. `LEFT JOIN`: Conditions in ON Differ from Conditions in WHERE

With outer joins, predicate placement can significantly change the result.

Suppose we want all departments and information about active employees:

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
LEFT JOIN employees AS e
  ON e.department_id = d.department_id
 AND e.status = 'ACTIVE';
```

The condition `e.status = 'ACTIVE'` is in `ON`, so it decides which employee rows count as a match. If a department has no active employees, the department row still appears and columns of `employees` are filled with null.

If the condition is moved to `WHERE`:

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
LEFT JOIN employees AS e
  ON e.department_id = d.department_id
WHERE e.status = 'ACTIVE';
```

Rows without matching employees have `e.status` as null due to null-extension. The condition `e.status = 'ACTIVE'` is then unknown, so those rows are excluded. The query effectively turns the left join result into an inner join with respect to this condition.

Practical rule: put conditions deciding whether a row matches in `ON`; put conditions filtering the final result in `WHERE`. If you want to retain left-side rows without right-side matches, carefully review every predicate referencing right-side columns.

## 9. NULL in JOINs Differs from NULL Created by Outer Joins

Consider a `LEFT JOIN`:

```sql
SELECT o.order_id, c.customer_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id;
```

If `c.customer_name` is null, there are at least two possibilities:

1. There is a matching customer row, but the customer's name in the stored data is null.
2. There is no matching customer row; all `customers` columns were padded with null by the outer join.

Looking only at `customer_name` cannot distinguish these two cases. To distinguish them, check a right-side key guaranteed to be `NOT NULL` when a row exists:

```sql
SELECT o.order_id,
       c.customer_id,
       CASE
           WHEN c.customer_id IS NULL THEN 'NO_MATCH'
           ELSE 'MATCHED'
       END AS customer_match
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id;
```

This example assumes `customers.customer_id` is a non-null key. If the key does not guarantee that, pick another column with a `NOT NULL` constraint.

## 10. `CASE WHEN` Selects Only Branches Evaluating to TRUE

In a searched CASE, a `WHEN` branch is taken only when its condition is true. False and unknown do not select that branch.

```sql
CASE
    WHEN salary > 50000 THEN 'HIGH'
    WHEN salary <= 50000 THEN 'LOW'
    ELSE 'UNKNOWN'
END
```

If salary is null, both conditions are unknown, so the result is `UNKNOWN` from the `ELSE` branch.

Another trap is simple CASE:

```sql
CASE manager_id
    WHEN NULL THEN 'NO_MANAGER'
    ELSE 'HAS_MANAGER'
END
```

Do not use this form to test for null because it relies on ordinary equality comparison. Use searched CASE:

```sql
CASE
    WHEN manager_id IS NULL THEN 'NO_MANAGER'
    ELSE 'HAS_MANAGER'
END
```

If `ELSE` is omitted, SQL returns null when no branch matches. This can cause null to appear in results even when source columns are non-null.

## 11. NULL and Aggregate Functions

Aggregate functions usually ignore null values in their input expressions, whereas `COUNT(*)` still counts rows:

| Expression | Behavior |
| --- | --- |
| `COUNT(*)` | Counts all rows |
| `COUNT(amount)` | Counts rows where amount is non-null |
| `SUM(amount)` | Sums non-null amounts |
| `AVG(amount)` | Computes average over non-null amounts |
| `MIN(amount)`, `MAX(amount)` | Finds min/max among non-null values |

For a set with no non-null input values, `SUM`, `AVG`, `MIN`, and `MAX` usually return null; `COUNT` returns 0. Distinguish among:

- Zero rows.
- Rows exist, yet every column value is null.
- Values exist and sum to 0.

These three cases can carry different business meanings.

For example:

```sql
SELECT
    COUNT(*) AS rows_seen,
    COUNT(amount) AS known_amounts,
    SUM(amount) AS total_amount,
    COALESCE(SUM(amount), 0) AS display_total
FROM payments;
```

`display_total` can be convenient for report UIs, yet it collapses "no known payments" into 0. If business decisions need to distinguish the two states, retain `rows_seen` and `known_amounts` or a status flag.

### `SUM(COALESCE(...))` and `COALESCE(SUM(...))` Differ

The following two expressions do not always share the same meaning:

```sql
SUM(COALESCE(amount, 0))
COALESCE(SUM(amount), 0)
```

The first expression replaces each null amount with 0 before summing. The second sums non-null values and then replaces a null aggregate result with 0. They can produce the same numeric output in many cases, yet they do not mean the same thing when analyzing missing data or combining with other aggregates. Choose based on data policy, not just display output.

One clear difference is an empty input set: `SUM(COALESCE(amount, 0))` still aggregates over zero rows and returns null; `COALESCE(SUM(amount), 0)` converts the null aggregate result to 0. If rows exist and all `amount` values are null, the first adds zeros to yield 0; the second receives null from `SUM(amount)` and converts it to 0. Even when the final number matches, the second expression also covers the zero-row case.

## 12. `GROUP BY`, `DISTINCT`, and Set Operations Have Dedicated Rules

In SQL, rows with null in the same grouping column combination are gathered into the same group. Thus:

```sql
SELECT department_id, COUNT(*)
FROM employees
GROUP BY department_id;
```

can produce a null `department_id` group. This does not contradict `NULL = NULL` being unknown; grouping rules are not ordinary equality comparison.

`DISTINCT`, `UNION` (without `ALL`), `INTERSECT`, and `EXCEPT` also have dedicated duplicate-handling rules. During deduplication, nulls in corresponding positions are treated as not distinct for determining duplicates. Do not infer set-operation behavior from `=`.

## 13. Sorting NULLs and Pagination

Default null ordering can differ across DBMSs. A query like:

```sql
SELECT employee_id, salary
FROM employees
ORDER BY salary;
```

should not be used if the application depends on null placement without verifying the dialect. Some systems support `NULLS FIRST` and `NULLS LAST`:

```sql
ORDER BY salary ASC NULLS LAST, employee_id ASC
```

If the dialect lacks this syntax, a `CASE` expression can place the null group before or after. When paginating, a stable sort order including a unique tie-breaker key is required. Otherwise, rows sharing the same sort key can change order across runs.

## 14. NULL in CHECK, UNIQUE, PRIMARY KEY, and FOREIGN KEY

### CHECK Can Accept UNKNOWN

An easily overlooked point: in SQL, a `CHECK` constraint usually rejects a row only when the expression evaluates to false. If the expression is true or unknown, the row can be accepted.

```sql
CREATE TABLE products (
    price DECIMAL(12, 2),
    CHECK (price > 0)
);
```

This constraint does not necessarily forbid a null `price`, because `NULL > 0` is unknown. If price is mandatory and must exceed 0, combine:

```sql
CREATE TABLE products (
    price DECIMAL(12, 2) NOT NULL,
    CHECK (price > 0)
);
```

Or include `IS NOT NULL` inside `CHECK`, though `NOT NULL` usually expresses the intent more clearly.

### UNIQUE and Multiple NULL Values

The behavior of `UNIQUE` with multiple nulls varies across DBMSs and their options. Some systems allow multiple nulls in a unique column; some treat nulls as not distinct in certain unique constraints/indexes and allow only one occurrence. Some engines provide options controlling how nulls are handled.

If business rules require every row to have a unique value, combine `NOT NULL` with `UNIQUE`. If multiple nulls are needed while known values must be unique, check the specific behavior of your DBMS.

### PRIMARY KEY

A primary key uniquely identifies a row and cannot be null. A `PRIMARY KEY` declaration normally enforces both uniqueness and non-nullability. Do not rely on `UNIQUE` null behavior to substitute for a primary key.

### FOREIGN KEY

With a nullable foreign key, a null value normally does not need to reference a parent row under most DBMS defaults. With multi-column foreign keys, rules when only some columns are null depend on match modes and engine support. If business rules require either all components present or all components null, check DBMS support for `MATCH FULL` or add an appropriate constraint.

## 15. NULL in Update and Delete Conditions

Predicates in `UPDATE` and `DELETE` also follow three-valued logic. For example:

```sql
UPDATE employees
SET bonus = 0
WHERE bonus <> 0;
```

Rows with null `bonus` are not updated because `NULL <> 0` is unknown. If the intent is to set unknown values to 0 as well, write:

```sql
UPDATE employees
SET bonus = 0
WHERE bonus <> 0
   OR bonus IS NULL;
```

Before running updates or deletes on real data, run a `SELECT` with the same condition to inspect the affected row set. This is a simple way to catch nulls causing predicates to select too few or too many rows.

## 16. NULL in Arithmetic and String Expressions

Many ordinary operations propagate null:

```sql
NULL + 5       -- NULL
NULL * 10      -- NULL
NULL / 2       -- NULL
```

Thus, the expression `quantity * unit_price` yields null if either column is null. This may be appropriate if the total cannot be calculated yet; or it may require explicit handling if a null field means "none incurred".

String concatenation behavior varies across DBMSs and operators. Some concatenation operations propagate null; some functions or operators handle it differently. Do not assume null turns into an empty string automatically. Use `COALESCE` when intentional replacement is desired and verify the dialect.

`NULLIF(a, b)` returns null when two expressions are equal, otherwise returning `a`. It is commonly used to avoid division by zero:

```sql
SELECT revenue / NULLIF(quantity, 0) AS unit_revenue
FROM sales;
```

If quantity is 0, the denominator becomes null and the division result becomes null rather than throwing a division-by-zero error in DBMSs supporting this evaluation. If quantity is already null, the result is also null; preserve the distinction between the two cases if business logic differentiates them.

## 17. Logic Traps When Writing Multi-Branch Conditions

Suppose records must be classified as valid when `score >= 70`, invalid when `score < 70`, and pending evaluation if no score is present yet:

```sql
CASE
    WHEN score >= 70 THEN 'VALID'
    WHEN score < 70 THEN 'INVALID'
    ELSE 'PENDING'
END
```

Here null falls into `PENDING`. If an author merely writes:

```sql
WHERE NOT (score >= 70)
```

then null records are not selected. The two snippets do not express the same intent.

When combining multiple predicates, build a case table covering normal values, nulls, and boundaries. Pay special attention to:

- `NOT (A OR B)` and `NOT A AND NOT B` still need evaluation in three-valued logic.
- `A AND B` can be false even if one side is unknown.
- `A OR B` can be true even if one side is unknown.
- A `WHEN` branch is chosen only if its condition is true.

Do not reason about null using two-valued logic intuition when reading SQL queries.

## 18. Writing Safer Queries with NULL

Before finalizing a query, ask yourself:

1. Which columns allow null, and what business meaning does null carry?
2. Which conditions can return unknown?
3. Should unknown rows be excluded, kept, or classified separately?
4. Is there a `NOT IN` receiving a subset that might contain null?
5. Is there a right-side predicate in `WHERE` dropping rows from a `LEFT JOIN`?
6. Is `COUNT(*)` or `COUNT(column)` the right counting semantics?
7. Is `COALESCE` collapsing "unknown" into a confirmed value?
8. Do `CHECK`, `UNIQUE`, and `FOREIGN KEY` have null behaviors matching the contract?
9. Are null ordering and pagination stable on the target DBMS?

A useful practice is creating a small test dataset containing at least one normal value, one boundary value, one null, and one unmatched row. Run the query on that dataset and record the expected outcome for each row.

## 19. Sample Test Case Suite

For a `score` column, you can test the following predicates:

| score | `score > 50` | `NOT (score > 50)` | `score IS NULL` |
| ---: | --- | --- | --- |
| 80 | TRUE | FALSE | FALSE |
| 50 | FALSE | TRUE | FALSE |
| 20 | FALSE | TRUE | FALSE |
| NULL | UNKNOWN | UNKNOWN | TRUE |

For `NOT IN`, include cases for:

- List contains no null and has a matching element.
- List contains no null and has no matching element.
- List contains null and has a matching element.
- List contains null and has no matching element.
- Left-hand value is null.
- Empty subset.

For `LEFT JOIN`, test:

- Matching row exists and descriptive column has a value.
- Matching row exists but descriptive column is null.
- No matching row exists.
- Left-side join key is null.
- Right-side condition placed in `ON` vs. in `WHERE`.

For constraints, test a null row against `CHECK`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY` on the exact target DBMS. Never assume one dialect's behavior applies to another dialect.

## Conclusion

SQL uses three-valued logic to represent undetermined results caused by `NULL`. Because `WHERE`, `HAVING`, and `ON` conditions select only true cases, unknown usually causes rows not to be kept. The most common pitfalls include `= NULL` comparisons, negating conditions, `NOT IN`, predicates in outer joins, `CASE`, aggregates, and constraints.

To write queries matching intent, define the business meaning of null, write null-safe predicates when needed, distinguish join conditions from filter conditions, and test cases with null on both sides. Reading three-valued logic accurately ensures queries not only execute without error, but return the exact dataset business logic requires.
