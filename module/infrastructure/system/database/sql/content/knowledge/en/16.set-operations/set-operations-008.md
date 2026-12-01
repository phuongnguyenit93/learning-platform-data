# Operator Precedence and Using Parentheses

When combining the results of multiple `SELECT` statements, SQL provides three familiar set operators: **`UNION`**, **`INTERSECT`**, and **`EXCEPT`**. Each answers a different question: retrieve rows belonging to either set, retrieve rows present in both sets, or retrieve rows from the first set that are absent from the second.

However, when a query contains **three or more `SELECT` branches**, the question is no longer only “which operator should I use?” but also **“which operation runs first?”**. For example:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c;
```

This query is easily misread as “combine A and B first, then take the intersection with C”. In **PostgreSQL**, that reading is **incorrect**: `INTERSECT` has higher precedence than `UNION`, so SQL evaluates **B intersected with C first**, and only then unions with A.

**Parentheses** clarify and explicitly override how operations are grouped. In this lesson, parentheses serve both as a tool for **controlling semantics** and as a way to keep SQL readable, testable, and less dependent on DBMS-specific precedence rules.

This lesson belongs to the **Set Operations** chapter of the Database SQL module. Primary examples use **PostgreSQL**; notes on portability across DBMSs and versions appear later in the lesson.

## 1. Quick review of the three set operators

Suppose we have three ID sets:

```text
A = {1, 2, 3, 4}
B = {3, 4, 5}
C = {4, 5, 6}
```

Under **set** semantics, each element appears at most once.

| Operator | Mathematical notation | Meaning | Result with A and B |
|---|---|---|---|
| `UNION` | A ∪ B | In A **or** B, or both | `{1,2,3,4,5}` |
| `INTERSECT` | A ∩ B | In **both** A and B | `{3,4}` |
| `EXCEPT` | A \ B | In A but **not in** B | `{1,2}` |

SQL examples:

```sql
-- Union: all IDs appearing in A or B.
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b;

-- Intersection: IDs present in both A and B.
SELECT member_id FROM setlab_a
INTERSECT
SELECT member_id FROM setlab_b;

-- Difference: IDs only from A that are not in B.
SELECT member_id FROM setlab_a
EXCEPT
SELECT member_id FROM setlab_b;
```

**Three important notes:**

1. `UNION`, `INTERSECT`, and `EXCEPT` default to **`DISTINCT`** behavior: duplicate rows are eliminated in the operation's result. The `ALL` variant changes how occurrence counts are handled; see Section 9.
2. `EXCEPT` is **non-commutative**: `A EXCEPT B` usually differs from `B EXCEPT A`.
3. Row-set operations **do not guarantee display ordering**. To enforce order, put `ORDER BY` at the right query level.

```text
A EXCEPT B = {1,2}
B EXCEPT A = {5}
```

Never equate `EXCEPT` with “taking the difference between two sets in both directions”. If you need symmetric difference, express that explicitly, e.g., `(A EXCEPT B) UNION (B EXCEPT A)`.

## 2. Practice data and reading results

So every example can run in PostgreSQL, we create three **temporary tables**, each with one `member_id INTEGER` column. Using the `setlab_` prefix avoids confusion with real business tables.

```sql
CREATE TEMP TABLE setlab_a (member_id INTEGER NOT NULL);
CREATE TEMP TABLE setlab_b (member_id INTEGER NOT NULL);
CREATE TEMP TABLE setlab_c (member_id INTEGER NOT NULL);

INSERT INTO setlab_a (member_id)
VALUES (1), (2), (3), (4);

INSERT INTO setlab_b (member_id)
VALUES (3), (4), (5);

INSERT INTO setlab_c (member_id)
VALUES (4), (5), (6);

SELECT 'A' AS source, member_id FROM setlab_a
UNION ALL
SELECT 'B', member_id FROM setlab_b
UNION ALL
SELECT 'C', member_id FROM setlab_c
ORDER BY source, member_id;
```

Temporary tables exist within the **current PostgreSQL connection session** and vanish automatically when the session ends. If you re-run `CREATE TEMP TABLE` in the same session, PostgreSQL will report that the table name already exists; open a new session or use a different name. You never need to touch real data to practice.

We will use **`ORDER BY member_id`** to display results in ascending order, but remember: *display ordering comes from `ORDER BY`, not from `UNION` or `INTERSECT` itself*.

## 3. Precedence rules in PostgreSQL

For standard `UNION`, `INTERSECT`, and `EXCEPT`, the rules in **PostgreSQL** are:

1. **Parentheses** explicitly specify which operations are grouped together.
2. Without parentheses altering grouping, **`INTERSECT` binds tighter than `UNION` and `EXCEPT`**.
3. **`UNION` and `EXCEPT` share the same precedence**, associating **left-to-right** when chained at the same level.

Visualize it as:

```text
Precedence in PostgreSQL for set operations

      ( ... )                 Parenthesized grouping
         ↓
      INTERSECT               Higher precedence
         ↓
      UNION / EXCEPT          Equal precedence; left → right associativity
```

These rules govern how the **set expression structure is parsed**. They do not mean the database must physically execute the higher-precedence operation **earlier in wall-clock time**; the optimizer may choose a different execution plan so long as result semantics are preserved.

### 3.1. Correct interpretation with three branches

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c;
```

In PostgreSQL, the grouping is equivalent to:

```text
A UNION (B INTERSECT C)
```

And **not**:

```text
(A UNION B) INTERSECT C
```

Simply placing one pair of parentheses differently **can change the result set**, as shown next.

### 3.2. “Higher precedence” differs from “left-to-right associativity”

Left-to-right associativity applies only when the operators being considered **have the same precedence**. Never read:

```text
A UNION B INTERSECT C
```

as `(A UNION B) INTERSECT C` merely because `UNION` appears earlier in the SQL text. `INTERSECT` has higher precedence, so semantically it groups B and C first.

Conversely, because `UNION` and `EXCEPT` share equal precedence in PostgreSQL, a chain:

```text
A UNION B EXCEPT C
```

is grouped left-to-right as `(A UNION B) EXCEPT C`.

## 4. Decisive example: `UNION` combined with `INTERSECT`

Reusing:

```text
A = {1,2,3,4}
B = {3,4,5}
C = {4,5,6}
```

### 4.1. Without parentheses: `INTERSECT` groups first

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Two-step breakdown:

```text
B INTERSECT C
    = {3,4,5} ∩ {4,5,6}
    = {4,5}

A UNION (B INTERSECT C)
    = {1,2,3,4} ∪ {4,5}
    = {1,2,3,4,5}
```

Result:

| member_id |
|---:|
| 1 |
| 2 |
| 3 |
| 4 |
| 5 |

IDs `1`, `2`, and `3` appear even though they are absent from C, because they belong to **A**, and `INTERSECT C` applied only to **branch B**.

### 4.2. With parentheses: union A and B first

If the business requirement is “get IDs in **A or B**, while **also in C**”, group A and B:

```sql
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Breakdown:

```text
(A UNION B) INTERSECT C
    = {1,2,3,4,5} ∩ {4,5,6}
    = {4,5}
```

Result:

| member_id |
|---:|
| 4 |
| 5 |

### 4.3. Comparison table

| Operator grouping | Result |
|---|---|
| `A UNION (B INTERSECT C)` | `{1,2,3,4,5}` |
| `(A UNION B) INTERSECT C` | `{4,5}` |

Both queries use **the exact same three tables and two operators**, differing only in grouping structure. This is the clearest illustration of why precedence and parentheses matter.

```text
Without parentheses                        With explicit parentheses

    UNION                                      INTERSECT
   /     \                                    /         \
  A    INTERSECT                            UNION        C
       /     \                              /    \
      B       C                            A      B

 A ∪ (B ∩ C)                              (A ∪ B) ∩ C
```

The diagram above is a **semantic expression tree**, not a mandatory physical execution order diagram for the database engine.

## 5. `EXCEPT` combined with `INTERSECT`

`EXCEPT` is set difference; the order in which it applies often changes the result dramatically.

### 5.1. Without parentheses: intersect B and C first

```sql
SELECT member_id FROM setlab_a
EXCEPT
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

PostgreSQL parses this as:

```text
A EXCEPT (B INTERSECT C)
```

Evaluation:

```text
B ∩ C = {4,5}
A \ {4,5} = {1,2,3}
```

The result is `{1,2,3}`.

### 5.2. Using parentheses to subtract first, then intersect

```sql
(SELECT member_id FROM setlab_a
 EXCEPT
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Breakdown:

```text
(A EXCEPT B) INTERSECT C
    = {1,2} ∩ {4,5,6}
    = {}   -- empty set
```

The query returns **0 rows**.

### 5.3. What changed?

| Syntax | Meaning | Result |
|---|---|---|
| `A EXCEPT (B INTERSECT C)` | Remove from A only IDs present in **both** B and C | `{1,2,3}` |
| `(A EXCEPT B) INTERSECT C` | Find IDs in A but not in B, which must also be in C | `{}` |

Without parentheses, merely seeing `EXCEPT` written first can mislead readers into imagining the wrong structure. When combining `EXCEPT` with another operator, **write explicit parentheses** even if you already know PostgreSQL's precedence rules.

## 6. `UNION` and `EXCEPT` share equal precedence: left-to-right association

In PostgreSQL:

```text
A UNION B EXCEPT C
```

is grouped as:

```text
(A UNION B) EXCEPT C
```

Not `A UNION (B EXCEPT C)`.

### 6.1. Union-then-subtract example

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
EXCEPT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Result:

```text
A ∪ B = {1,2,3,4,5}
(A ∪ B) \ C = {1,2,3}
```

If you want “keep all of A, and add only IDs from B that are not in C”, write:

```sql
SELECT member_id FROM setlab_a
UNION
(SELECT member_id FROM setlab_b
 EXCEPT
 SELECT member_id FROM setlab_c)
ORDER BY member_id;
```

Now:

```text
B \ C = {3}
A ∪ (B \ C) = {1,2,3,4}
```

ID `4` was removed in `(A ∪ B) \ C`, yet **stays** in `A ∪ (B \ C)` because A is preserved intact. Parentheses express two distinct business requirements.

### 6.2. The direction of `EXCEPT` also matters

```sql
SELECT member_id FROM setlab_a
EXCEPT
SELECT member_id FROM setlab_b
UNION
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Under left-to-right association:

```text
(A \ B) ∪ C
    = {1,2} ∪ {4,5,6}
    = {1,2,4,5,6}
```

Compare with:

```sql
SELECT member_id FROM setlab_a
EXCEPT
(SELECT member_id FROM setlab_b
 UNION
 SELECT member_id FROM setlab_c)
ORDER BY member_id;
```

Result:

```text
A \ (B ∪ C)
    = {1,2,3,4} \ {3,4,5,6}
    = {1,2}
```

**Remember:** `EXCEPT` is neither commutative nor generally **associative** like addition:

```text
(A \ B) \ C   usually differs from   A \ (B \ C)
```

Therefore, when chaining two or more `EXCEPT` operations, keeping or moving parentheses can change the result.

## 7. Combining multiple operations: read as an expression tree

If a query has many operators, do not parse it by scanning straight left-to-right. **Group it into subtrees**.

Example:

```text
A UNION B INTERSECT C EXCEPT D
```

Under PostgreSQL rules, `B INTERSECT C` groups first. Then `UNION` and `EXCEPT` share equal precedence and associate left-to-right:

```text
(A UNION (B INTERSECT C)) EXCEPT D
```

In SQL:

```sql
(SELECT member_id FROM setlab_a
 UNION
 (SELECT member_id FROM setlab_b
  INTERSECT
  SELECT member_id FROM setlab_c))
EXCEPT
SELECT member_id FROM another_table;
```

`another_table` is an illustrative table name not created in the practice dataset; the example merely shows structure. To run it, substitute a table with a compatible `member_id` column.

### 7.1. A quick evaluation workflow

A practical checklist:

1. Circle any existing pairs of parentheses.
2. Within each unparenthesized scope, group `INTERSECT` operations first.
3. Group remaining `UNION` and `EXCEPT` operations **left-to-right** per PostgreSQL rules.
4. Sketch the tree or write the expression in `A, B, C` notation.
5. Restate it in plain words to verify the tree matches the business requirement.

For instance, “customers in A **or** B, who must also be in C and **not** in D” is expressed as:

```text
((A UNION B) INTERSECT C) EXCEPT D
```

Contrast that with:

```text
A UNION (B INTERSECT (C EXCEPT D))
```

In the latter expression, members of A are retained even if they are absent from C or present in D. Parentheses must reflect **filtering intent**, not shorthand habits.

## 8. Parentheses in set operations differ from parentheses in `WHERE`

SQL learners are accustomed to using parentheses when mixing `AND` and `OR`:

```sql
SELECT customer_id
FROM customers
WHERE (is_active = TRUE OR is_vip = TRUE)
  AND country_code = 'VN';
```

Parentheses here group **boolean predicates** inside **a single** `SELECT` statement.

In set operations, parentheses group **entire `SELECT` queries**:

```sql
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c;
```

The two kinds of parentheses operate at **two different logical levels**.

### 8.1. Parentheses inside `WHERE` do not alter set operation order

```sql
SELECT member_id
FROM setlab_a
WHERE (member_id >= 2 AND member_id <= 4)
UNION
SELECT member_id
FROM setlab_b
INTERSECT
SELECT member_id
FROM setlab_c;
```

The parentheses around `(member_id >= 2 AND member_id <= 4)` only filter branch A. They **do not turn** `A UNION (B INTERSECT C)` into `(A UNION B) INTERSECT C`.

To change set operation order, parentheses must **enclose the `SELECT ... UNION ...` branches**, not just `WHERE` predicates.

### 8.2. Avoid confusing with arithmetic expression parentheses

```sql
SELECT (price * quantity) - discount AS amount
FROM order_lines;
```

Parentheses here govern arithmetic evaluation inside one `SELECT`, whereas set-operation parentheses govern how **row sets** combine. Both are grouping tools, yet their scope and operands differ completely.

## 9. How do `ALL` and `DISTINCT` affect results?

In SQL, tables often contain **potentially duplicate rows** unless a unique constraint enforces uniqueness on the exact selected columns. Consequently, SQL set operations also deal with **row occurrence counts** (*bag/multiset semantics*).

### 9.1. Deduplication is the default

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b;
```

Default `UNION` corresponds to `UNION DISTINCT`: each ID in the result appears once. Likewise, `INTERSECT` and `EXCEPT` remove duplicate copies in their results by default.

```sql
SELECT member_id FROM setlab_a
UNION DISTINCT
SELECT member_id FROM setlab_b;
```

Explicitly spells out `DISTINCT`; in standard queries, plain `UNION` suffices.

### 9.2. `UNION ALL` preserves occurrences

```sql
SELECT member_id FROM setlab_a
UNION ALL
SELECT member_id FROM setlab_b
ORDER BY member_id;
```

Since both A and B contain IDs `3` and `4`, the result has:

```text
1, 2, 3, 3, 4, 4, 5
```

By contrast, `UNION` yields:

```text
1, 2, 3, 4, 5
```

**`ALL` does not change the operator precedence of `UNION`, `INTERSECT`, or `EXCEPT`**. It changes how a specific operator handles **duplicate copies**.

### 9.3. `INTERSECT ALL` and `EXCEPT ALL`

PostgreSQL supports both:

```sql
SELECT member_id FROM table_a
INTERSECT ALL
SELECT member_id FROM table_b;
```

```sql
SELECT member_id FROM table_a
EXCEPT ALL
SELECT member_id FROM table_b;
```

If a value appears `nA` times in branch A and `nB` times in branch B:

| Operator with `ALL` | Occurrences in output |
|---|---|
| `A UNION ALL B` | `nA + nB` |
| `A INTERSECT ALL B` | `MIN(nA,nB)` |
| `A EXCEPT ALL B` | `MAX(nA-nB,0)` |

For `UNION`, `INTERSECT`, and `EXCEPT` **without `ALL`**, a value appears **0 or 1 time** in the output.

### 9.4. Example with duplicate data

We create two other temporary tables so we do not alter sets A, B, and C:

```sql
CREATE TEMP TABLE setlab_bag_a (value INTEGER);
CREATE TEMP TABLE setlab_bag_b (value INTEGER);

INSERT INTO setlab_bag_a (value)
VALUES (1), (1), (2), (2), (3);

INSERT INTO setlab_bag_b (value)
VALUES (1), (2), (2), (2), (4);
```

In A: `1` appears 2 times, `2` appears 2 times, `3` appears 1 time. In B: `1` appears 1 time, `2` appears 3 times, `4` appears 1 time.

```sql
SELECT value FROM setlab_bag_a
INTERSECT ALL
SELECT value FROM setlab_bag_b
ORDER BY value;
-- 1, 2, 2
```

```sql
SELECT value FROM setlab_bag_a
EXCEPT ALL
SELECT value FROM setlab_bag_b
ORDER BY value;
-- 1, 3
```

Explanation:

- `INTERSECT ALL` keeps `1` exactly `MIN(2,1) = 1` time, and `2` exactly `MIN(2,3) = 2` times.
- `EXCEPT ALL` keeps `1` `MAX(2-1,0) = 1` time, drops `2` since `MAX(2-3,0) = 0`, and keeps `3` once because B lacks `3`.

This is an important demonstration: when using `ALL`, two expressions that look identical as mathematical sets can differ in **row count**.

## 10. Mixing `UNION ALL` with `UNION`: parentheses matter even more

Merely changing grouping structure can change copy counts in the output.

Suppose three small sources:

```text
X = [1,1]      -- two rows with value 1
Y = [1]        -- one row with value 1
Z = [2]        -- one row with value 2
```

### 10.1. Without parentheses

In PostgreSQL, `UNION ALL` and `UNION` have equal precedence and associate left-to-right:

```text
X UNION ALL Y UNION Z
      ↓
(X UNION ALL Y) UNION Z
```

The trailing `UNION` **deduplicates the combined result**, leaving:

```text
1, 2
```

Runnable example:

```sql
WITH
    x(v) AS (VALUES (1), (1)),
    y(v) AS (VALUES (1)),
    z(v) AS (VALUES (2)),
    combined AS (
        SELECT v FROM x
        UNION ALL
        SELECT v FROM y
        UNION
        SELECT v FROM z
    )
SELECT v, COUNT(*) AS times_seen
FROM combined
GROUP BY v
ORDER BY v;
-- v=1 appears 1 time; v=2 appears 1 time.
```

### 10.2. Adding parentheses: Y and Z union separately first

If you want to preserve **both rows of X**, then `UNION ALL` with the deduplicated union of Y and Z:

```text
X UNION ALL (Y UNION Z)
```

```sql
WITH
    x(v) AS (VALUES (1), (1)),
    y(v) AS (VALUES (1)),
    z(v) AS (VALUES (2)),
    combined AS (
        SELECT v FROM x
        UNION ALL
        (SELECT v FROM y
         UNION
         SELECT v FROM z)
    )
SELECT v, COUNT(*) AS times_seen
FROM combined
GROUP BY v
ORDER BY v;
-- v=1 appears 3 times; v=2 appears 1 time.
```

`(Y UNION Z)` produces one `1` and one `2`; `UNION ALL` with X `[1,1]` retains all three rows of `1`. The output differs completely from the unparenthesized version.

**Conclusion:** precedence and parentheses govern not only **which values are selected**, but with `ALL` they also govern **how many times each value appears**.

## 11. When do parentheses change the result, and when don't they?

Not every pair of added parentheses changes the result set.

### 11.1. Same-kind operators are associative at the set level

Under `DISTINCT` set semantics:

```text
(A UNION B) UNION C  =  A UNION (B UNION C)
(A INTERSECT B) INTERSECT C  =  A INTERSECT (B INTERSECT C)
```

Thus, when chaining only plain `UNION` or only plain `INTERSECT`, regrouping generally **does not change the final value set**.

Still, parentheses can improve **structural readability**, and queries may also involve `ALL`, `ORDER BY`, `LIMIT`, or distinct branch expressions that cause output/row counts to change.

### 11.2. `EXCEPT` is not associative that way

```text
(A EXCEPT B) EXCEPT C
```

typically **differs from**:

```text
A EXCEPT (B EXCEPT C)
```

Using our lesson's sets A, B, C:

```text
(A \ B) \ C = {1,2} \ {4,5,6} = {1,2}
A \ (B \ C) = {1,2,3,4} \ {3} = {1,2,4}
```

This counterexample holds even when **no duplicate copies exist**.

### 11.3. Mixed operators generally cannot be regrouped arbitrarily

```text
A UNION (B INTERSECT C)
```

typically differs from:

```text
(A UNION B) INTERSECT C
```

We already saw `{1,2,3,4,5}` vs. `{4,5}`. Even if two queries happen to return the same result on one dataset, **that does not prove logical equivalence across all datasets**.

## 12. Which level does `ORDER BY` belong to?

This is one of the biggest practical traps in set-operation queries.

### 12.1. A trailing `ORDER BY` sorts the overall result

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
ORDER BY member_id DESC;
```

In PostgreSQL, `ORDER BY member_id DESC` at the **end of the set query** sorts **the entire `UNION` result**. Output:

```text
5, 4, 3, 2, 1
```

It **does not sort only branch B**.

### 12.2. A trailing `LIMIT` also applies to the overall result

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
ORDER BY member_id DESC
LIMIT 2;
```

Result:

```text
5, 4
```

Because `UNION` yields `{1,2,3,4,5}`, which is then sorted descending and truncated to the first 2 rows.

### 12.3. To limit each branch individually, use parentheses

Suppose the requirement is: “Take the **two largest IDs from A** and the **two largest IDs from B**, then combine them.”

```sql
(SELECT member_id
 FROM setlab_a
 ORDER BY member_id DESC
 LIMIT 2)
UNION
(SELECT member_id
 FROM setlab_b
 ORDER BY member_id DESC
 LIMIT 2)
ORDER BY member_id;
```

Flow:

```text
A = {1,2,3,4} ── take top 2 ──> {4,3}
B = {3,4,5}   ── take top 2 ──> {5,4}
                                     │
                                     ▼
                         UNION → {3,4,5}
```

Final result is `3,4,5` when sorted ascending.

Compare that with putting `LIMIT 2` **only at the end**, which yielded `5,4` — two distinct requirements:

| Syntax | Requirement implemented | Result |
|---|---|---|
| `A UNION B ORDER BY id DESC LIMIT 2` | Combine all, then take top 2 | `{5,4}` |
| `(top 2 A) UNION (top 2 B)` | Take top 2 from each source, then combine | `{3,4,5}` |

### 12.4. `ORDER BY` inside a branch does not promise global ordering

Even when branches are pre-sorted, an outer `UNION` or `INTERSECT` may use different algorithms and emit rows in another order. If the final output requires ordering, **add `ORDER BY` at the outermost level**.

Example:

```sql
(SELECT member_id FROM setlab_a ORDER BY member_id DESC)
UNION ALL
(SELECT member_id FROM setlab_b ORDER BY member_id DESC);
```

Each branch has `ORDER BY`, yet you must not treat the output order of the **overall `UNION ALL`** as a presentation guarantee. When global order is needed, put `ORDER BY` at the end of the compound statement.

### 12.5. `ORDER BY` on expressions after set operations

In PostgreSQL, an `ORDER BY` attached directly to `UNION`/`INTERSECT`/`EXCEPT` is generally restricted to **output column names or column positions**, rather than arbitrary new expressions.

Simple example:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
ORDER BY member_id DESC;
```

If you need `ORDER BY` on a complex expression, **wrap the set result in an outer query**:

```sql
SELECT result.member_id
FROM (
    SELECT member_id FROM setlab_a
    UNION
    SELECT member_id FROM setlab_b
) AS result
ORDER BY result.member_id % 2, result.member_id;
```

Here `% 2` groups even and odd numbers by remainder; that is an expression on the **outer query**, not a direct sort clause at the set-operation level.

## 13. Using CTEs to name each operation group

When operations grow long, instead of nesting multiple levels of parentheses and `SELECT`s on one screen, name intermediate results using `WITH` (*Common Table Expressions*).

### 13.1. Group A and B first, then intersect with C

```sql
WITH members_in_a_or_b AS (
    SELECT member_id FROM setlab_a
    UNION
    SELECT member_id FROM setlab_b
)
SELECT member_id FROM members_in_a_or_b
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Result `{4,5}`, matching `(A UNION B) INTERSECT C`.

### 13.2. Intersect B and C first, then union with A

```sql
WITH members_in_b_and_c AS (
    SELECT member_id FROM setlab_b
    INTERSECT
    SELECT member_id FROM setlab_c
)
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM members_in_b_and_c
ORDER BY member_id;
```

Result `{1,2,3,4,5}`, matching `A UNION (B INTERSECT C)`.

### 13.3. Multi-step business logic can use clear semantic names

Example target:

> “Get customers in the **Email or App campaign**, who have **verified accounts**, and are **not in the blocked list**.”

Expression model:

```text
((Email UNION App) INTERSECT Verified) EXCEPT Blocked
```

Split into two CTEs:

```sql
WITH
    reached AS (
        SELECT customer_id FROM campaign_email
        UNION
        SELECT customer_id FROM campaign_app
    ),
    reached_and_verified AS (
        SELECT customer_id FROM reached
        INTERSECT
        SELECT customer_id FROM verified_customers
    )
SELECT customer_id FROM reached_and_verified
EXCEPT
SELECT customer_id FROM blocked_customers
ORDER BY customer_id;
```

Tables `campaign_email`, `campaign_app`, `verified_customers`, and `blocked_customers` are **illustrative schemas**, not created in the `setlab_` script above. The query demonstrates naming intermediate results by **business semantics** rather than `step1`, `step2`.

**A CTE is not a promise of better performance**. Depending on DBMS and version, the optimizer may inline CTEs into a single plan or evaluate them separately. The guaranteed benefit here is **explicit, verifiable set-operation structure**.

## 14. Rules for column count, data types, and column names

`UNION`, `INTERSECT`, and `EXCEPT` combine **rows of matching shape**. In standard SQL, branches must:

1. Have the **same number of columns**.
2. Have **positionally compatible data types** so the DBMS can determine result types.
3. Carry the **same business meaning** at each matching position.

### 14.1. Data is compared by column position

```sql
SELECT member_id, 'A' AS source
FROM setlab_a
UNION
SELECT member_id, 'B' AS source
FROM setlab_b
ORDER BY member_id, source;
```

Here each row has two columns `(member_id, source)`. Rows `(3,'A')` and `(3,'B')` **differ**, so `UNION` keeps both even though `member_id` matches. Deduplication evaluates **all selected columns**, not the ID column alone.

If the goal is “IDs appearing at least once in A or B”, select only `member_id`:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b;
```

### 14.2. Differing column names do not error, yet positions must match

```sql
SELECT member_id AS id FROM setlab_a
UNION
SELECT member_id AS some_other_name FROM setlab_b;
```

In PostgreSQL, result column names are typically taken from the **first branch** (`id` here), whereas row comparison matches **by column position**, not by later-branch aliases.

Never rely on matching column names expecting SQL to pair them automatically if they sit in different positions. For instance, pairing `(customer_id, order_date)` with `(order_date, customer_id)` either causes a type error or produces nonsensical data if types happen to align.

### 14.3. Every expression must have compatible types

If one branch selects `INTEGER` and the other selects text that cannot be converted to a common type, the DBMS raises an error.

```sql
-- Control source types explicitly instead of letting SQL guess per engine.
SELECT CAST(member_id AS TEXT) AS identifier FROM setlab_a
UNION
SELECT CAST(member_id AS TEXT) FROM setlab_b;
```

Cast only when semantically sound. For example, numeric ID `42` and text identifier `'042'` may not be business-equivalent; casting to `INTEGER` strips leading zeros.

### 14.4. Sort keys on compound results

Because output column names follow the first branch, define clear aliases right in the first branch when `ORDER BY` is needed:

```sql
SELECT member_id AS result_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
ORDER BY result_id;
```

Do not expect an alias appearing only in the second branch to become the shared column name.

## 15. `NULL`, duplicate rows, and set operations

An important distinction between **`=` comparisons** and **set-operation deduplication**:

```sql
SELECT NULL = NULL;
-- Logical value is UNKNOWN/NULL, not TRUE.
```

However, in default deduplicating `UNION`/`INTERSECT`/`EXCEPT`, rows with `NULL` at matching positions are treated as **not distinct for duplicate evaluation**: rows matching across all columns, including matching `NULL`s, count as duplicates for set calculation.

### 15.1. `UNION` retains one copy of a `NULL` row

```sql
SELECT v
FROM (VALUES (NULL::INTEGER), (NULL::INTEGER), (1)) AS a(v)
UNION
SELECT v
FROM (VALUES (NULL::INTEGER), (2)) AS b(v)
ORDER BY v NULLS FIRST;
```

The result has **one `NULL` row**, followed by `1`, `2` (per the stated sort order).

With `UNION ALL`, all three `NULL` rows from both branches **are preserved**.

### 15.2. `INTERSECT` can return a `NULL` row

```sql
SELECT v
FROM (VALUES (NULL::INTEGER), (1)) AS a(v)
INTERSECT
SELECT v
FROM (VALUES (NULL::INTEGER), (2)) AS b(v);
-- One NULL row.
```

This is not `WHERE a.v = b.v`, where `NULL = NULL` yields `UNKNOWN`. `INTERSECT` applies **set-level duplicate row** semantics.

### 15.3. `EXCEPT` can eliminate a `NULL` row

```sql
SELECT v
FROM (VALUES (NULL::INTEGER), (1)) AS a(v)
EXCEPT
SELECT v
FROM (VALUES (NULL::INTEGER), (2)) AS b(v);
-- Only 1 remains; the NULL row was subtracted out.
```

With `ALL`, `NULL` copy counts also follow `EXCEPT ALL`'s formula—for example, two `NULL` copies on the left minus one `NULL` copy on the right leaves one copy.

### 15.4. Why be careful when rewriting as a JOIN?

An `EXCEPT` query can subtract rows containing `NULL` under set semantics, whereas a `JOIN` using `a.value = b.value` **does not match `NULL` with `NULL`**. Rewriting `EXCEPT` as `LEFT JOIN ... WHERE b.key IS NULL` without checking key constraints and `NULL`s can alter the output.

When rewriting a set operation into `JOIN`, `EXISTS`, or `NOT EXISTS` for optimization, verify:

- Whether duplicate rows can occur.
- Whether any comparison key column is nullable.
- Whether the problem requires **set** (`DISTINCT`) or **multiset** (`ALL`) semantics.
- Which **full tuple of columns** defines a duplicate row.

## 16. Differences among `UNION`, `UNION ALL`, and `OR` predicates

Some queries look deceptively similar:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b;
```

vs. a query using `WHERE ... OR ...` on a single combined table. Structurally they are not identical:

- `UNION` **combines two query results**, potentially from different tables or different filters, then deduplicates across all output columns.
- `OR` combines **boolean conditions inside one `WHERE` clause** of a single query.
- `UNION ALL` combines rows **without deduplicating**.

When using two branches over the **same table** with different predicates:

```sql
SELECT product_id FROM products WHERE is_active = TRUE
UNION
SELECT product_id FROM products WHERE is_featured = TRUE;
```

if `product_id` is unique and `NOT NULL`, the ID output can match:

```sql
SELECT product_id
FROM products
WHERE is_active = TRUE OR is_featured = TRUE;
```

However, `UNION ALL` returns an ID **twice** if a product is both active and featured, whereas a normal `SELECT ... WHERE ... OR ...` returns only one table row for that product. That is why you should never replace set formulas with `OR` simply because the English word “or” appears in both descriptions.

## 17. Patterns with `LIMIT`, `OFFSET`, and pagination

When `UNION`/`INTERSECT`/`EXCEPT` results must be paginated, distinguish:

### 17.1. Paginating the **combined result**

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
ORDER BY member_id ASC
LIMIT 2 OFFSET 2;
```

The union is `1,2,3,4,5`; sorted ascending, skipping the first two rows and taking the next two yields `3,4`.

For stable pagination, `ORDER BY` should produce a **deterministic** total order using one or more tie-breaker keys when rows tie. Here `member_id` alone is unique after `UNION`, which suffices for total ordering.

### 17.2. Limiting each branch **before combining** is not global pagination

```sql
(SELECT member_id
 FROM setlab_a
 ORDER BY member_id
 LIMIT 2 OFFSET 0)
UNION
(SELECT member_id
 FROM setlab_b
 ORDER BY member_id
 LIMIT 2 OFFSET 0)
ORDER BY member_id;
```

Branch A takes `{1,2}`, branch B takes `{3,4}`, and the union gives `{1,2,3,4}`. This is not “page 1 of 2 rows from A union B”; it is **merging page 1 from each individual source**.

### 17.3. `ORDER BY` does not override precedence rules

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id DESC;
```

`ORDER BY` sorts only **after `A UNION (B INTERSECT C)` has been evaluated**. It does not cause `UNION` to run first, nor can it substitute for parentheses around `(A UNION B)`.

## 18. When should you use parentheses even when the DBMS has precedence rules?

Several strong reasons:

**First: SQL code should mirror the business question.** If the requirement is “A or B, and also in C”, the statement:

```sql
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c;
```

makes that obvious even to readers who have not memorized precedence rules.

**Second: when mixing `EXCEPT`, direction and exclusion scope are easily misread.** `A EXCEPT (B UNION C)` and `(A EXCEPT B) UNION C` differ greatly; parentheses prevent subjective misinterpretation.

**Third: with `ALL`, parentheses affect whether duplicates are dropped or kept.** `A UNION ALL (B UNION C)` and `(A UNION ALL B) UNION C` can return different row counts.

**Fourth: per-branch `ORDER BY`/`LIMIT` must be parenthesized for independent top-N.** Left at the very end, they apply to the combined result.

**Fifth: cross-DBMS portability.** Engines differ in associativity rules and support for `INTERSECT`, `EXCEPT`, and `ALL`; parenthesizing according to business intent lowers migration risk.

### 18.1. Avoid pointless nested parentheses

A simple query with just:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b;
```

does not need five layers of parentheses “just to be safe”. Use parentheses where there are **multiple operators**, **ambiguous grouping**, or **branches with their own `ORDER BY`/`LIMIT`**. For very long chains, CTEs naming each step are clearer than deeply nested parentheses.

## 19. Portability across DBMSs

The core semantics of the three set operators are widespread, yet **supported syntax, precedence, and parenthesization rules** vary by engine or version.

| Topic | Cross-system notes |
|---|---|
| `UNION` | Widely supported; deduplicates by default |
| `UNION ALL` | Widely supported; preserves duplicates |
| `INTERSECT` | Widely supported, though precedence in long expressions can vary |
| `EXCEPT` | Widely supported; some systems/versions differ in keyword name or support |
| `INTERSECT ALL` / `EXCEPT ALL` | Not available on every DBMS; check specific version |
| `ORDER BY` and `LIMIT` | Pagination syntax and per-branch limiting syntax can differ |
| `NULL` and deduplication | Verify row-matching rules whenever rewriting as `JOIN` |
| Types, collation | Can change whether two string rows count as equal |

### 19.1. Key PostgreSQL rule

In PostgreSQL:

```text
INTERSECT has higher precedence than UNION and EXCEPT.
UNION and EXCEPT associate left-to-right at equal precedence.
```

`ALL` or `DISTINCT` affects **duplicate rows**, never overriding that precedence rule.

### 19.2. Do not assume every database parses operator chains like PostgreSQL

For example, some SQL engines/versions evaluate set operators at equal precedence left-to-right, whereas PostgreSQL gives `INTERSECT` higher precedence. Therefore, when porting a query containing both `UNION` and `INTERSECT`, the safest habit is to **parenthesize explicitly per intent before migrating**:

```sql
-- Intent: in A or B, and also in C.
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c;
```

Even when the target system also gives `INTERSECT` higher precedence like PostgreSQL, those parentheses eliminate guesswork. When migrating, also check whether parenthesized branches, aliases, top-N syntax, and `ALL` variants are supported.

### 19.3. Why test with datasets that produce diverging results?

If you pick test data:

```text
A = {1}
B = {1}
C = {1}
```

then both groupings:

```text
A UNION (B INTERSECT C)
(A UNION B) INTERSECT C
```

return `{1}`. Such a test **fails to catch** precedence bugs.

In this lesson, A `{1,2,3,4}`, B `{3,4,5}`, and C `{4,5,6}` were chosen so the two groupings produce distinct outputs `{1,2,3,4,5}` and `{4,5}`. When writing SQL tests, include elements **only in A**, **shared by B/C**, **only in C**, and targeted overlaps.

## 20. Performance and execution plans

Set operations may require **sorting**, **hash tables**, or other methods to detect duplicates, intersections, and differences. `UNION ALL` generally avoids the deduplication step `UNION` performs, though never assume it is universally faster in every specific query once `JOIN`s, filters, limits, and optimizer plans are involved.

### 20.1. Parentheses are a semantic requirement first

The two expressions:

```text
A UNION (B INTERSECT C)
(A UNION B) INTERSECT C
```

cannot be benchmarked against each other as two ways of optimizing the same task, because **they return two different sets** on our sample data. Before running `EXPLAIN`, verify both queries implement the exact same business requirement.

### 20.2. CTEs and temporary tables are not automatically faster

CTEs improve SQL readability by naming `(A UNION B)` or `(B INTERSECT C)`. However, they do not guarantee **compute-once physical materialization**, nor do they guarantee faster execution than parentheses. Engines optimize them differently by version.

### 20.3. Set operations compare all selected columns

If you only need IDs, select just the ID column:

```sql
SELECT member_id FROM setlab_a
INTERSECT
SELECT member_id FROM setlab_b;
```

If you include descriptive columns that vary across sources, two rows sharing the same ID **cease to match** for intersection or deduplication. Beyond **semantics**, wider rows also increase processing resource usage.

### 20.4. Inspecting plans when genuinely needed

PostgreSQL supports:

```sql
EXPLAIN
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c;
```

You can run `EXPLAIN ANALYZE` in practice environments when real timings are needed. Still, the primary task in this lesson is **reading expressions accurately**, not benchmarking two SQL queries that compute different results.

## 21. Common mistakes and how to fix them

| Misconception or SQL pattern | Problem | How to fix |
|---|---|---|
| Reading `A UNION B INTERSECT C` straight left-to-right | PostgreSQL gives `INTERSECT` higher precedence | Write `A UNION (B INTERSECT C)` or `(A UNION B) INTERSECT C` explicitly |
| Thinking `UNION` runs first because it appears first | Text position does not dictate precedence | Learn precedence levels and use parentheses |
| Treating `EXCEPT` as a two-way difference | `A EXCEPT B` differs from `B EXCEPT A` | Identify which side is subtracted from which |
| Writing `A UNION B EXCEPT C` when intending to subtract C only from B | C is being subtracted from **A union B** | Write `A UNION (B EXCEPT C)` |
| Assuming `A EXCEPT B EXCEPT C` associates arbitrarily | Set difference is not associative in general | Parenthesize per exact requirement |
| Thinking `ALL` changes precedence order | `ALL` only controls duplicate copies | Analyze precedence and `ALL` mode separately |
| Using `UNION ALL` and expecting duplicate IDs to disappear | `ALL` preserves duplicates | Use `UNION` when one row per ID is needed |
| Running `UNION` on `(id, source)` expecting each ID once | Duplicates are evaluated **across both columns** | Select only the columns defining an element |
| Putting `LIMIT` at the end when wanting top 2 per source | Trailing `LIMIT` caps the **combined result** | Wrap each branch with its own `ORDER BY ... LIMIT` |
| Thinking branch `ORDER BY` dictates overall result order | Outer set operations do not promise branch order | Add `ORDER BY` at the outermost query |
| Adding parentheses to `WHERE` thinking it groups set operations | `WHERE` parentheses and `SELECT` parentheses act at different levels | Enclose the `SELECT ... UNION ...` branches |
| Using `NULL = NULL` to explain `INTERSECT` | `=` logic differs from set-operation duplicate matching | Distinguish predicate equality from row-set matching |
| Ignoring DBMS differences | Operator chain evaluation can vary by engine/version | Parenthesize explicitly and test on distinguishing data |
| Benchmarking two queries with different results | Not solving the same task | Confirm semantic equivalence before optimizing |

## 22. Hands-on practice: write and predict each query first

Use the three temporary tables `setlab_a`, `setlab_b`, and `setlab_c` created in Section 2. No extra tables are needed for the following queries.

### 22.1. Query 1: default precedence

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Before running, predict **5 rows**: `1,2,3,4,5`. Then rewrite with parentheses:

```sql
SELECT member_id FROM setlab_a
UNION
(SELECT member_id FROM setlab_b
 INTERSECT
 SELECT member_id FROM setlab_c)
ORDER BY member_id;
```

The result stays identical because parentheses **make the already-applied grouping explicit**.

### 22.2. Query 2: forcing union first

```sql
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

The query returns **2 rows**: `4,5`.

### 22.3. Query 3: comparing two ways to use `EXCEPT`

```sql
-- Option A: A minus the overlap of B and C.
SELECT member_id FROM setlab_a
EXCEPT
(SELECT member_id FROM setlab_b
 INTERSECT
 SELECT member_id FROM setlab_c)
ORDER BY member_id;
-- 1,2,3.
```

```sql
-- Option B: elements in A not in B, then intersected with C.
(SELECT member_id FROM setlab_a
 EXCEPT
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
-- 0 rows.
```

### 22.4. Query 4: difference of union vs. union of difference

```sql
-- (A UNION B) EXCEPT C.
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
EXCEPT
SELECT member_id FROM setlab_c
ORDER BY member_id;
-- 1,2,3.
```

```sql
-- A UNION (B EXCEPT C).
SELECT member_id FROM setlab_a
UNION
(SELECT member_id FROM setlab_b
 EXCEPT
 SELECT member_id FROM setlab_c)
ORDER BY member_id;
-- 1,2,3,4.
```

### 22.5. Query 5: separating steps with CTEs

```sql
WITH
    candidates AS (
        SELECT member_id FROM setlab_a
        UNION
        SELECT member_id FROM setlab_b
    ),
    accepted AS (
        SELECT member_id FROM candidates
        INTERSECT
        SELECT member_id FROM setlab_c
    )
SELECT member_id
FROM accepted
ORDER BY member_id;
-- 4,5.
```

The CTE expresses two named steps: build candidates from A/B, then keep only candidates present in C.

## 23. Self-study exercises

The exercises below use A `{1,2,3,4}`, B `{3,4,5}`, and C `{4,5,6}` unless noted otherwise. For each exercise, **write the set expression using A, B, C and parentheses first**, then translate to SQL.

### Exercise 1 — Reading precedence

In PostgreSQL, how is:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
INTERSECT
SELECT member_id FROM setlab_c;
```

grouped? Which IDs appear in the result?

### Exercise 2 — Changing the scope of `INTERSECT`

Write a parenthesized SQL query retrieving IDs **in A or B**, and **also in C**. Predict the row count.

### Exercise 3 — `EXCEPT` first or `INTERSECT` first?

Predict the results:

```text
A EXCEPT B INTERSECT C
(A EXCEPT B) INTERSECT C
```

Explain why one can be empty while the other is not.

### Exercise 4 — Two ways to use `EXCEPT`

Given:

```text
(A UNION B) EXCEPT C
A UNION (B EXCEPT C)
```

Which ID appears in the second expression but not in the first? Explain the difference in **one sentence**.

### Exercise 5 — Left-to-right association

Without parentheses, how does PostgreSQL interpret `A EXCEPT B UNION C`? Compute the result. Then compute `A EXCEPT (B UNION C)`.

### Exercise 6 — `UNION` only

Compare `(A UNION B) UNION C` with `A UNION (B UNION C)` under default deduplication. Do they produce the same value set? Why does this exercise not prove all set operations are associative?

### Exercise 7 — `UNION ALL` and duplicate copies

Both A and B contain ID `3`. Compare how many times `3` appears in:

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b;
```

and:

```sql
SELECT member_id FROM setlab_a
UNION ALL
SELECT member_id FROM setlab_b;
```

### Exercise 8 — Mixing `ALL` with `DISTINCT`

Given X `[1,1]`, Y `[1]`, Z `[2]`. How many rows with value `1` do these two groupings produce:

```text
(X UNION ALL Y) UNION Z
X UNION ALL (Y UNION Z)
```

Explain.

### Exercise 9 — Per-source Top-N

Write an SQL query retrieving the **2 largest IDs from A** and the **2 largest IDs from B**, then `UNION` and sort ascending. Why does `ORDER BY ... LIMIT 2` at the end alone **fail** the requirement?

### Exercise 10 — Paginating a combined union

Write a query combining A and B, deduplicating, sorting IDs ascending, and returning **2 rows starting from the third row**. Predict the result.

### Exercise 11 — Two columns altering deduplication

If one branch returns `(3,'A')` and the other returns `(3,'B')`, will `UNION` keep only one row for ID 3? Why?

### Exercise 12 — `NULL` in intersection

Suppose source L has `{NULL,1}` and source R has `{NULL,2}`. Predict:

```text
L UNION R
L INTERSECT R
L EXCEPT R
```

Explain why `INTERSECT` can return a `NULL` row even though `NULL = NULL` does not return `TRUE`.

### Exercise 13 — Translating business rules into parentheses

A system has four ID sets:

- `Email`: Email campaign recipients.
- `App`: App campaign recipients.
- `Verified`: verified users.
- `Blocked`: blocked users.

Write the set expression and SQL for:

> “Select users in at least one of Email/App, who **must be verified**, and **are not blocked**.”

### Exercise 14 — Empty set and `EXCEPT`

Suppose C is the empty set. Predict `(A EXCEPT B) UNION C` and `A EXCEPT (B UNION C)`. Is this case sufficient to prove the two expressions are always equivalent?

### Exercise 15 — Choosing the semantically accurate statement

Requirement: “Keep all of A intact, and only add IDs in B that **do not appear in C**.” Choose among:

```text
1. (A UNION B) EXCEPT C
2. A UNION (B EXCEPT C)
3. (A EXCEPT C) UNION B
```

Explain using an ID present in both A and C.

<details>
<summary>Suggested answers and explanations</summary>

**Exercise 1:** PostgreSQL evaluates `A UNION (B INTERSECT C)`. Since `B ∩ C = {4,5}`, the result is `{1,2,3,4,5}`.

**Exercise 2:**

```sql
(SELECT member_id FROM setlab_a
 UNION
 SELECT member_id FROM setlab_b)
INTERSECT
SELECT member_id FROM setlab_c
ORDER BY member_id;
```

Result `{4,5}`, **2 rows**.

**Exercise 3:** Unparenthesized: `A \ (B ∩ C) = {1,2,3}`. Parenthesized: `(A \ B) ∩ C = {1,2} ∩ {4,5,6} = {}`, **0 rows**.

**Exercise 4:** ID **4** appears only in `A UNION (B EXCEPT C)` because A is preserved intact, whereas in `(A UNION B) EXCEPT C`, ID 4 is removed because it belongs to C.

**Exercise 5:** Unparenthesized: `(A EXCEPT B) UNION C = {1,2,4,5,6}`. For `A EXCEPT (B UNION C)`, the result is `{1,2}`.

**Exercise 6:** Both yield `{1,2,3,4,5,6}` because set union is associative. However, `EXCEPT` or mixing `UNION`/`INTERSECT` does not permit arbitrary regrouping.

**Exercise 7:** `UNION` has **one** row with ID 3; `UNION ALL` has **two** rows with ID 3. `ALL` retains duplicate copies.

**Exercise 8:** `(X UNION ALL Y) UNION Z` deduplicates at the outermost `UNION`, leaving **one** copy of `1`. `X UNION ALL (Y UNION Z)` keeps both `1`s from X plus one copy from Y/Z, so `1` appears **three** times.

**Exercise 9:**

```sql
(SELECT member_id FROM setlab_a ORDER BY member_id DESC LIMIT 2)
UNION
(SELECT member_id FROM setlab_b ORDER BY member_id DESC LIMIT 2)
ORDER BY member_id;
```

Result `{3,4,5}`. Placing `LIMIT 2` at the end takes the **two highest IDs of the union** (`5,4`), rather than two from each source.

**Exercise 10:**

```sql
SELECT member_id FROM setlab_a
UNION
SELECT member_id FROM setlab_b
ORDER BY member_id
LIMIT 2 OFFSET 2;
```

Result `3,4` (two rows after skipping IDs 1 and 2).

**Exercise 11:** No; `(3,'A')` and `(3,'B')` differ in the **second column**, so `UNION` keeps **both**. To deduplicate by ID, select only the ID or define grouping rules first.

**Exercise 12:** `L UNION R = {NULL,1,2}`, `L INTERSECT R = {NULL}`, `L EXCEPT R = {1}`. Set operations determine duplicate rows via set semantics, not simply via `NULL = NULL` in `WHERE`.

**Exercise 13:** Expression `((Email UNION App) INTERSECT Verified) EXCEPT Blocked`.

```sql
WITH reached AS (
    SELECT customer_id FROM campaign_email
    UNION
    SELECT customer_id FROM campaign_app
),
verified_reached AS (
    SELECT customer_id FROM reached
    INTERSECT
    SELECT customer_id FROM verified_customers
)
SELECT customer_id FROM verified_reached
EXCEPT
SELECT customer_id FROM blocked_customers
ORDER BY customer_id;
```

Table names are **illustrative schemas**, absent from the `setlab_` script.

**Exercise 14:** When C is empty, `(A \ B) ∪ C = A \ B = {1,2}` and `A \ (B ∪ C) = A \ B = {1,2}`. The two expressions **coincide when C is empty**, which does not prove general equivalence.

**Exercise 15:** Choose **2. `A UNION (B EXCEPT C)`**. ID `4` belongs to both A and C and must stay per “keep all of A intact”. Option 1 subtracts ID 4 from the A/B union; option 3 still adds all of B including IDs in C.

</details>

## 24. Checklist before using set operations in production queries

Whenever you have **two or more set operations** in the same SQL query, ask yourself:

1. **What set does each `SELECT` branch represent?** Label A/B/C by business meaning.
2. **Is the target result a union, intersection, or difference?** Write the parenthesized formula before writing SQL.
3. **Is `INTERSECT` present?** In PostgreSQL, it has higher precedence than `UNION` and `EXCEPT`.
4. **Is `UNION` paired with `EXCEPT`?** They share equal precedence and associate left-to-right in PostgreSQL; difference is non-commutative.
5. **Must duplicate copies be preserved?** Choose `UNION` vs. `UNION ALL`, `INTERSECT` vs. `INTERSECT ALL`, `EXCEPT` vs. `EXCEPT ALL`.
6. **Which columns define a “duplicate row”?** SQL compares all selected columns, never inferring a business key automatically.
7. **Are `NULL`s or strings with special collations involved?** Do not confuse set semantics with `=` in `WHERE`.
8. **Which level do `ORDER BY`, `LIMIT`, and `OFFSET` belong to?** For per-branch top-N, wrap each branch in parentheses; to sort/paginate the overall result, place them at the outermost level.
9. **Must the query run across multiple DBMSs?** Parenthesize explicitly per intended semantics rather than relying on default precedence; verify syntax and `ALL` support on target engines.
10. **Would CTEs present the business steps more clearly?** CTEs name intermediate sets and simplify testing, though they do not guarantee performance gains.

A pattern worth remembering:

```sql
-- Requirement: (A or B) and C, then exclude D.
WITH ab AS (
    SELECT member_id FROM source_a
    UNION
    SELECT member_id FROM source_b
),
abc AS (
    SELECT member_id FROM ab
    INTERSECT
    SELECT member_id FROM source_c
)
SELECT member_id FROM abc
EXCEPT
SELECT member_id FROM source_d
ORDER BY member_id;
```

`source_a`, `source_b`, `source_c`, and `source_d` are illustrative names to be replaced with actual tables or CTEs. What matters is that **each step carries a clear meaning** and the exclusion scope is unambiguous.

**Final principle:** With set operations, **parentheses are part of the query's semantics**. Choose grouping based on the business question, know default precedence when parentheses are absent, and place `ORDER BY`/`LIMIT` at the right level. When you do that, multi-set queries stop being an unpredictable chain of keywords and become a clear logical expression you can explain and verify against data.
