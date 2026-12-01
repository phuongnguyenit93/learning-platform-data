# Operator Precedence, Parentheses, and Nested Expressions

In SQL, a condition does not depend solely on **which operators appear**, but also on **how those operators are grouped into expressions**. Two nearly identical statements can return completely different row sets simply because of a missing pair of parentheses.

For example, the following condition:

```sql
WHERE status = 'paid'
   OR status = 'pending' AND amount >= 100
```

does not mean "paid or pending orders **and** all having an amount of at least 100." Because `AND` has higher precedence than `OR`, SQL interprets it as:

```sql
WHERE status = 'paid'
   OR (status = 'pending' AND amount >= 100)
```

If the requirement is **orders with status `paid` or `pending` that also have an amount of at least 100**, you must write:

```sql
WHERE (status = 'paid' OR status = 'pending')
  AND amount >= 100
```

This lesson focuses on SQL expression semantics: **operator precedence**, **associativity**, **parentheses**, **nested expressions**, and the impact of `NULL` values. Examples run on PostgreSQL; many principles apply broadly across SQL, though exact precedence of certain operators and casting rules can vary across DBMSs.

## 1. Preparing Practice Data

Run the following in a PostgreSQL session for practice. A temporary table exists only for the duration of the current session.

```sql
CREATE TEMP TABLE sql_operator_demo (
    order_id      INTEGER PRIMARY KEY,
    status        TEXT,
    amount        NUMERIC(10, 2) NOT NULL,
    discount_rate NUMERIC(4, 2)
        CHECK (discount_rate BETWEEN 0 AND 1),
    is_priority   BOOLEAN
);

INSERT INTO sql_operator_demo (
    order_id, status, amount, discount_rate, is_priority
) VALUES
    (1, 'paid',      120.00, 0.10, TRUE),
    (2, 'pending',    80.00, NULL, FALSE),
    (3, 'paid',       40.00, 0.00, FALSE),
    (4, 'cancelled', 200.00, NULL, TRUE),
    (5, 'pending',   150.00, 0.20, TRUE),
    (6, NULL,         60.00, NULL, FALSE),
    (7, 'paid',      200.00, NULL, NULL);
```

There are seven sample orders with deliberate edge values: order `3` is paid yet below 100; order `5` is pending and above 100; order `6` has no status; order `7` has an unknown priority flag. They help distinguish **true**, **false**, and **unknown** cases.

In the sections below, all queries use `sql_operator_demo` unless explicitly noted as standalone examples.

## 2. Distinguishing Four Easily Confused Concepts

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Precedence** | Without parentheses, which operator binds to operands first? | `a + b * c` groups as `a + (b * c)` |
| **Associativity** | When multiple operators share the same precedence level, in which direction do they group? | `20 - 6 - 2` groups as `(20 - 6) - 2` |
| **Parentheses** | Which sub-expression grouping did the author explicitly specify? | `(a + b) * c` overrides default grouping |
| **Evaluation/Execution Order** | In what physical sequence does the DBMS compute, filter, and optimize parts of the query? | The optimizer may reorder condition checks in `WHERE` |

**Key point:** Precedence and parentheses define the **logical structure** of an expression. They do **not** guarantee that SQL will execute operations strictly left-to-right or stop as soon as one side of `AND`/`OR` suffices to determine the outcome.

Do not confuse two separate ideas:

- `(A OR B) AND C` clearly specifies **which conditions must hold together**.
- "Evaluate `A` first, and if false skip `B`" is an assumption about **evaluation order**, and you should not rely on it to prevent runtime errors or side effects.

## 3. Precedence Levels to Remember When Reading Queries

To read most real-world conditions, use this mental table from highest precedence to lowest:

| Intuitive Level | Operator / Expression Group | Example |
| --- | --- | --- |
| Explicit grouping | `(...)` | `(amount + 20) * 2` |
| Arithmetic | Multiplication, division, modulo; then addition, subtraction | `a + b * c` |
| Comparisons and predicates | `=`, `<>`, `<`, `>=`, `IN`, `BETWEEN`, `LIKE`, `IS NULL`, ... | `amount >= 100` |
| Logical negation | `NOT` | `NOT (status = 'paid')` |
| Logical conjunction | `AND` | `is_priority IS TRUE AND amount > 100` |
| Logical disjunction | `OR` | `status = 'paid' OR status = 'pending'` |

This table is a **foundational mental model**, not an exhaustive precedence table for *every* operator in *every* DBMS. For example, PostgreSQL has specific rules for `::` type casts, user-defined operators, exponentiation `^`, `BETWEEN`, and predicates. SQL Server, MySQL, and Oracle also differ on string operators, boolean types, or fine-grained precedence. For hard-to-read expressions or mixed operator categories, **adding parentheses according to business intent** is the clearest and most portable choice across DBMSs.

For typical Boolean conditions, commit this order to memory:

```text
NOT  →  AND  →  OR
```

Thus, for valid conditions `A`, `B`, `C`:

```sql
-- Default logical structure:
A OR B AND C

-- Equivalent explicit structure:
A OR (B AND C)

-- A condition with a different meaning:
(A OR B) AND C
```

`A`, `B`, and `C` above are **hypothetical condition placeholders**, not runnable column names.

## 4. Arithmetic: Precedence, Associativity, and Parentheses

### 4.1. Multiplication/Division Before Addition/Subtraction

```sql
SELECT
    10 - 2 * 3   AS default_result,
    (10 - 2) * 3 AS grouped_result;
```

The two results are:

| Expression | Grouping | Result |
| --- | --- | ---: |
| `10 - 2 * 3` | `10 - (2 * 3)` | 4 |
| `(10 - 2) * 3` | `(10 - 2) * 3` | 24 |

Parentheses do more than improve readability; they can **change the result**.

### 4.2. Same Precedence Level: Check Associativity

Subtraction, division, and other common arithmetic operators typically associate left-to-right at the same precedence level:

```sql
SELECT
    20 - 6 - 2    AS subtraction_default,
    20 - (6 - 2)  AS subtraction_grouped,
    20 / 5 * 2    AS division_default,
    20 / (5 * 2)  AS division_grouped;
```

In PostgreSQL with the integers in this example, the results are `12`, `16`, `8`, and `2`, respectively.

Note that "left-to-right associativity" is a **syntactic grouping rule**, not a guarantee that the server executes each operation in that exact physical sequence.

### 4.3. Data Types Also Affect the Result

Parentheses are no substitute for understanding data types. In PostgreSQL:

```sql
SELECT
    5 / 2       AS integer_division,
    5.0 / 2     AS numeric_division,
    (5::NUMERIC) / 2 AS explicit_numeric_division;
```

- `5 / 2` uses integer operands and returns `2` (fractional part truncated).
- `5.0 / 2` and `5::NUMERIC / 2` perform decimal division, returning `2.5`.

When exact monetary amounts or ratios are required, choose an appropriate `NUMERIC` type and explicit rounding rules; do not expect parentheses to turn integer division into decimal division.

### 4.4. Nesting Multiple Layers to Compute Discounted Price

Suppose `discount_rate` ranges from `0` to `1`; `NULL` is **defined in this example** as no discount:

```sql
SELECT
    order_id,
    amount,
    discount_rate,
    ROUND(
        amount * (1 - COALESCE(discount_rate, 0)),
        2
    ) AS amount_after_discount
FROM sql_operator_demo
ORDER BY order_id;
```

Read the expression from the inside out:

1. `COALESCE(discount_rate, 0)` selects the discount rate, replacing `NULL` with `0` per the stated rule.
2. `(1 - ...)` computes the remaining fraction payable.
3. `amount * (...)` multiplies the original amount by the remaining fraction.
4. `ROUND(..., 2)` rounds to two decimal places.

For order `1`, the discounted amount is `120.00 * (1 - 0.10) = 108.00`. For order `5`, the result is `150.00 * (1 - 0.20) = 120.00`.

**Distinguish clearly:** Parentheses around `1 - COALESCE(...)` change calculation grouping, whereas parentheses in `COALESCE(...)` and `ROUND(...)` delimit function arguments. Both look like `(...)` but serve different syntactic roles.

## 5. Booleans: Why `AND` and `OR` Are the Most Common Pitfall

### 5.1. Check the Result Set Instead of Only Eyeballing the SQL

Compare these two queries:

```sql
-- Query A: all paid orders; plus pending orders >= 100.
SELECT order_id, status, amount
FROM sql_operator_demo
WHERE status = 'paid'
   OR status = 'pending' AND amount >= 100
ORDER BY order_id;
```

```sql
-- Query B: both paid and pending orders must have amount >= 100.
SELECT order_id, status, amount
FROM sql_operator_demo
WHERE (status = 'paid' OR status = 'pending')
  AND amount >= 100
ORDER BY order_id;
```

Results on the practice data:

| Query | Returned `order_id`s | Why? |
| --- | --- | --- |
| A | `1, 3, 5, 7` | `paid` is included regardless of amount; `pending` is included only when `amount >= 100` |
| B | `1, 5, 7` | Status must be one of the two allowed values **and** amount must be at least 100 |

Order `3` has an amount of only `40.00`: it immediately exposes the difference between the two conditions.

### 5.2. `NOT` Negation Must Have Explicit Scope

```sql
SELECT order_id, status
FROM sql_operator_demo
WHERE NOT (status = 'paid' OR status = 'pending')
ORDER BY order_id;
```

This query returns only order `4` (`cancelled`). This grouping negates **the entire status disjunction**.

Conversely:

```sql
WHERE NOT (status = 'paid') OR status = 'pending'
```

negates **only** `status = 'paid'` and then combines it with `pending` via `OR`. The two expressions have different meanings.

De Morgan's laws are a useful tool:

```text
NOT (A AND B)  ⇔  (NOT A) OR (NOT B)
NOT (A OR B)   ⇔  (NOT A) AND (NOT B)
```

These equivalences still hold under SQL's three-valued logic. However, for conditions involving `NULL`, preserve `UNKNOWN` semantics when analyzing output; "does not satisfy the condition" in `WHERE` does not always mean its negation evaluates to `TRUE`.

### 5.3. Grouping Access-Control Conditions

Parentheses do not only affect reports; they can also alter what data a user is permitted to see. Suppose an application lets an account view documents **within organization 10** if the document is owned by that user or marked public.

```sql
-- Wrong intent: public documents from other organizations leak through.
SELECT document_id
FROM documents
WHERE organization_id = 10
  AND owner_id = 20
   OR is_public = TRUE;
```

`AND` binds tighter than `OR`, so SQL parses this as `(organization_id = 10 AND owner_id = 20) OR is_public = TRUE`. A public document from another organization passes this filter.

```sql
-- Expresses the requirement accurately:
SELECT document_id
FROM documents
WHERE organization_id = 10
  AND (owner_id = 20 OR is_public = TRUE);
```

Table `documents` is a standalone scenario example, not part of the temp dataset. In a real application, organization/user values come from authentication context and should be passed via query parameters; parentheses ensure the intended **authorization semantics** are preserved.

## 6. `NULL` Values: Three-Valued Logic and Parentheses

SQL uses three truth states in many expressions: `TRUE`, `FALSE`, and `UNKNOWN`. Most comparisons against `NULL` produce `UNKNOWN`, not `TRUE` or `FALSE`.

Key rules:

| Expression | Result |
| --- | --- |
| `TRUE AND UNKNOWN` | `UNKNOWN` |
| `FALSE AND UNKNOWN` | `FALSE` |
| `TRUE OR UNKNOWN` | `TRUE` |
| `FALSE OR UNKNOWN` | `UNKNOWN` |
| `NOT UNKNOWN` | `UNKNOWN` |

Here `UNKNOWN` represents a SQL Boolean `NULL` value.

Test it directly:

```sql
SELECT
    TRUE AND NULL::BOOLEAN    AS and_unknown,
    FALSE AND NULL::BOOLEAN   AS and_false,
    TRUE OR NULL::BOOLEAN     AS or_true,
    FALSE OR NULL::BOOLEAN    AS or_unknown,
    NOT NULL::BOOLEAN         AS not_unknown;
```

Columns in the "unknown" positions return `NULL`. Parentheses **never** turn `UNKNOWN` into `FALSE` or `TRUE`.

### 6.1. Why Does `NOT (status = 'paid')` Omit Rows Where `status IS NULL`?

```sql
SELECT order_id, status
FROM sql_operator_demo
WHERE NOT (status = 'paid')
ORDER BY order_id;
```

This query returns orders `2`, `4`, and `5`. For order `6`:

```text
status = 'paid'        → UNKNOWN
NOT (status = 'paid')  → UNKNOWN
WHERE UNKNOWN          → row is filtered out
```

`WHERE` keeps only rows where the condition evaluates to `TRUE`. To include rows with a missing status, state it explicitly:

```sql
SELECT order_id, status
FROM sql_operator_demo
WHERE status <> 'paid'
   OR status IS NULL
ORDER BY order_id;
```

PostgreSQL also offers a `NULL`-safe comparison operator:

```sql
SELECT order_id
FROM sql_operator_demo
WHERE status IS DISTINCT FROM 'paid'
ORDER BY order_id;
```

Here both queries return `2, 4, 5, 6`. `IS DISTINCT FROM` is available in PostgreSQL and several other DBMSs, though you should not assume every engine supports it identically.

### 6.2. Parentheses Cannot Fix the `NOT IN` + `NULL` Trap

```sql
SELECT
    1 IN (1, NULL)     AS value_found,
    2 IN (1, NULL)     AS value_unknown,
    2 NOT IN (1, NULL) AS negation_unknown;
```

The results are `TRUE`, `NULL`, and `NULL`, respectively. Reason: `2` is not found in the list, yet the `NULL` element prevents "not equal to any value in the list" from being proven true.

This example is especially critical when `NOT IN` receives results from a subquery that may contain `NULL`. For "no related record exists" problems, `NOT EXISTS` is usually clearer and avoids this `NULL` pitfall.

## 7. Predicates `BETWEEN`, `IN`, `LIKE`, and Parenthesizing

Predicates produce logical conditions. Some resemble compound operators visually, but each is its own **syntactic construct**.

### 7.1. `BETWEEN ... AND ...`: This `AND` Belongs to the Range Predicate

```sql
SELECT order_id, amount
FROM sql_operator_demo
WHERE (amount BETWEEN 80 AND 150)
  AND (status = 'paid' OR status = 'pending')
ORDER BY order_id;
```

`BETWEEN 80 AND 150` is inclusive of both `80` and `150`. The outer `AND` is a **separate** logical operator joining the two predicates. The query returns `1`, `2`, and `5`.

This can be expanded to:

```sql
WHERE (amount >= 80 AND amount <= 150)
  AND (status = 'paid' OR status = 'pending')
```

For ordinary numeric values without side effects, both forms express the same range requirement. Wrapping larger predicates in parentheses helps readers avoid confusing `BETWEEN`'s `AND` with the `AND` connecting conditions. `NOT BETWEEN` negates the range predicate; make grouping explicit if adjacent expressions are complex.

### 7.2. `IN`: Value Lists and Accompanying Conditions

```sql
SELECT order_id, status, amount
FROM sql_operator_demo
WHERE status IN ('paid', 'pending')
  AND amount >= 100
ORDER BY order_id;
```

The result is `1`, `5`, `7`, equivalent to `(status = 'paid' OR status = 'pending') AND amount >= 100` on the sample data.

The parentheses in `IN ('paid', 'pending')` enclose the **value list**. When grouping part of a Boolean expression, add **parentheses around the expression itself**, such as `(status IN (...) OR is_priority IS TRUE) AND amount >= 100`.

### 7.3. `LIKE`: Combining Pattern Matching with Other Conditions

```sql
SELECT order_id, status
FROM sql_operator_demo
WHERE (status LIKE 'p%')
  AND amount >= 100
ORDER BY order_id;
```

In `LIKE 'p%'`, `%` matches any sequence of zero or more characters. For example, it matches `paid` or `pending`, returning `1, 5, 7` after the amount condition. Case sensitivity and extended pattern operators can vary by DBMS or configuration.

### 7.4. Avoid Chained Comparisons Like in Mathematics

In mathematics, we write `0 < x < 100`. In SQL, write two comparisons joined with `AND`:

```sql
WHERE amount > 0
  AND amount < 100
```

Never rely on chained comparison syntax; depending on the DBMS, it may be rejected or produce unintended semantics.

## 8. Nested Expressions: `CASE`, `COALESCE`, Functions, and Subqueries

An SQL expression can contain multiple sub-expressions. Each layer should have **one clear responsibility**; this makes both results and business meaning easy to verify.

### 8.1. `CASE` Combining Multiple Conditions

```sql
SELECT
    order_id,
    status,
    amount,
    CASE
        WHEN status = 'paid' AND amount >= 100
            THEN 'paid_large'
        WHEN status = 'paid'
            THEN 'paid_small'
        WHEN status = 'pending' AND amount >= 100
            THEN 'pending_large'
        ELSE 'other'
    END AS order_group
FROM sql_operator_demo
ORDER BY order_id;
```

Classification results:

| `order_id` | `order_group` |
| --- | --- |
| 1 | `paid_large` |
| 2 | `other` |
| 3 | `paid_small` |
| 4 | `other` |
| 5 | `pending_large` |
| 6 | `other` |
| 7 | `paid_large` |

`CASE` evaluates `WHEN` branches in order and selects the first matching branch. Therefore, the broader `status = 'paid'` branch must come **after** `status = 'paid' AND amount >= 100`; if reversed, `paid_large` orders would be captured immediately by the broader branch. When a `WHEN` condition evaluates to `UNKNOWN`, it is not treated as true and falls through to the next branch or `ELSE`.

### 8.2. Nesting `CASE`, `COALESCE`, and Arithmetic

Suppose only paid orders count toward recognized revenue; for `paid` orders, apply the discount rate if present:

```sql
SELECT
    order_id,
    CASE
        WHEN status = 'paid'
            THEN ROUND(
                amount * (1 - COALESCE(discount_rate, 0)),
                2
            )
        ELSE 0::NUMERIC
    END AS recognized_amount
FROM sql_operator_demo
ORDER BY order_id;
```

Read from the inside out:

1. `COALESCE(discount_rate, 0)` handles missing discount rates.
2. `1 - ...` calculates the remaining proportion.
3. `amount * ...` computes the discounted amount.
4. `ROUND(..., 2)` rounds the value.
5. `CASE` returns that value only when status is `paid`; all other statuses, including `NULL`, return `0` per the reporting rule.

Direct aggregation version:

```sql
SELECT SUM(
    CASE
        WHEN status = 'paid'
            THEN amount * (1 - COALESCE(discount_rate, 0))
        ELSE 0
    END
) AS total_recognized_amount
FROM sql_operator_demo;
```

On the sample data, the result is `348.00` (`108.00 + 40.00 + 200.00`). This is the **metric definition for this exercise**; in real commerce systems, revenue may also depend on refunds, taxes, fees, recognition timing, and other business rules.

### 8.3. A Parenthesized Subquery Is a Sub-Expression

Find `paid` orders whose amount is **greater than the average** of `paid` orders:

```sql
SELECT order_id, amount
FROM sql_operator_demo
WHERE status = 'paid'
  AND amount > (
      SELECT AVG(amount)
      FROM sql_operator_demo
      WHERE status = 'paid'
  )
ORDER BY order_id;
```

The inner subquery returns **one value**: the average of `120`, `40`, and `200`, which is `120`. The outer expression compares each order against that value, so only order `7` with `amount = 200` is returned.

Parentheses here delimit a **scalar subquery**, unlike Boolean grouping parentheses such as `(A OR B)`. If a subquery in a scalar position returns multiple rows, PostgreSQL raises an error; if it returns zero rows, the scalar result is `NULL`, and the outer comparison becomes `UNKNOWN`.

### 8.4. Same Symbol, Different Roles for Parentheses

| Pattern | Role |
| --- | --- |
| `(a + b) * c` | Arithmetic grouping |
| `(A OR B) AND C` | Boolean condition grouping |
| `ROUND(value, 2)` | Function argument list |
| `status IN ('paid', 'pending')` | Value set for the `IN` predicate |
| `amount > (SELECT AVG(amount) ...)` | Encloses a scalar subquery |
| `COUNT(*) OVER (PARTITION BY status)` | Window specification for a window function |
| `FROM (SELECT ...) AS t` | Encloses a derived table |

Do not remove or shift parentheses out of habit. First identify whether they **group operations**, **belong to function syntax**, or **bound a subquery**.

## 9. Expression Structure Does Not Equal Execution Order

An SQL statement describes the desired result set. The optimizer is free to pick an execution plan, including transforming or reordering how certain expressions are evaluated, as long as query semantics are preserved.

### 9.1. Do Not Rely on `AND` to Guard Against Division by Zero

At first glance, the following condition looks safe because "`denominator <> 0` is checked first":

```sql
-- Do not rely on the first condition to guarantee evaluation order.
WHERE denominator <> 0
  AND numerator / denominator > 10
```

SQL does not guarantee that division occurs only after the left-hand check in textual order. When safe division is needed, encode the guard directly into the divisor:

```sql
WITH measurements (numerator, denominator) AS (
    VALUES
        (100.0, 0.0),
        (100.0, 4.0)
)
SELECT
    numerator,
    denominator,
    numerator / NULLIF(denominator, 0) AS safe_ratio
FROM measurements;
```

`NULLIF(denominator, 0)` returns `NULL` when the denominator is 0, so the division yields `NULL` instead of raising a division-by-zero error. The other row returns `25.0`. If a report needs to substitute `NULL` with a default value, apply `COALESCE` **only after** confirming that default value is semantically valid.

Additional note: `CASE` expresses conditional branching, yet it is not an absolute barrier for every error-prone sub-expression in all phases—especially constants folded early by the optimizer. For hazardous operations, explicit safe constructs like `NULLIF` are clearer than assumptions about evaluation order.

### 9.2. Parentheses Do Not Override Aggregation Rules Either

```sql
SELECT status, SUM(amount) AS total_amount
FROM sql_operator_demo
WHERE amount >= 100
GROUP BY status
HAVING SUM(amount) >= 200;
```

`WHERE` filters **individual rows** before aggregation; `HAVING` logically filters **groups** after aggregation. Wrapping `SUM(amount)` in parentheses does not make `SUM` valid inside a same-level `WHERE`.

A helpful mental model for logical query processing order is:

```text
FROM / JOIN → WHERE → GROUP BY → HAVING
            → SELECT → ORDER BY → LIMIT
```

This is a semantic model, **not a mandatory physical execution order** of the SQL engine. For queries with window functions, `DISTINCT`, or subqueries, additional logical stages apply.

## 10. Writing Readable, Less Error-Prone Expressions

When a condition mixes `AND` and `OR`, **wrap business groups in parentheses**, even if you know the default precedence. This immediately confirms your intent to readers:

```sql
SELECT order_id, status, amount, is_priority
FROM sql_operator_demo
WHERE (status = 'paid' OR status = 'pending')
  AND (amount >= 100 OR is_priority IS TRUE)
ORDER BY order_id;
```

This query has two clear groups: accepted statuses and amount/priority criteria. Orders `1, 5, 7` satisfy both; order `3` fails because its amount is below 100 and it is not priority.

When expressions grow long, format across multiple lines by parenthesis nesting level:

```sql
WHERE
    (
        status = 'paid'
        OR status = 'pending'
    )
    AND (
        amount >= 100
        OR (
            is_priority IS TRUE
            AND amount >= 50
        )
    )
```

Nested parentheses help only when they clarify grouping. If an expression remains too long to read easily, extract intermediate calculations into CTE columns:

```sql
WITH classified AS (
    SELECT
        order_id,
        status,
        amount,
        (status IN ('paid', 'pending')) AS eligible_status,
        (amount >= 100 OR is_priority IS TRUE) AS eligible_value
    FROM sql_operator_demo
)
SELECT order_id, status, amount
FROM classified
WHERE eligible_status AND eligible_value
ORDER BY order_id;
```

For Boolean columns that can contain `NULL`, never assume every intermediate evaluation is strictly two-valued. In the example above, the final filter retains only rows where **both flags are `TRUE`**.

Good habits to cultivate:

- Write the requirement in plain words first—such as "status is A or B **and** amount is at least X"—then map each phrase to a `(...)` group.
- Use a consistent parenthesizing style across code and documentation, especially in authorization, financial, and status filters.
- Parenthesize subtraction, division, and percentage expressions explicitly, since associativity and numeric types can change results.
- Whenever `NULL` can occur, clarify whether it means "unknown," "not applicable," or may be replaced with a default.
- For deeply nested expressions, verify the inner part's output first before combining into the full statement.
- Use parameterized queries for application inputs; adding parentheses is no substitute for SQL injection defenses.
- Build a small boundary dataset (at threshold, below threshold, `NULL`, ties, or exceptions) to verify query semantics.

## 11. Practice Exercises and Suggested Answers

All exercises use the `sql_operator_demo` table created at the start of the lesson. Predict the returned `order_id`s **before running** the query.

### Exercise 1 — Predict Precedence

```sql
SELECT order_id
FROM sql_operator_demo
WHERE status = 'paid'
   OR status = 'cancelled' AND amount < 100
ORDER BY order_id;
```

**Answer:** `1, 3, 7`. No `cancelled` order is under 100, yet every `paid` order satisfies the first branch. The expression is parsed as:

```sql
WHERE (status = 'paid')
   OR (status = 'cancelled' AND amount < 100)
```

### Exercise 2 — Change the Requirement Using Parentheses

Requirement: "Retrieve orders with status `paid` or `cancelled` **and** amount under 100." Fix Exercise 1.

```sql
SELECT order_id
FROM sql_operator_demo
WHERE (status = 'paid' OR status = 'cancelled')
  AND amount < 100
ORDER BY order_id;
```

**Answer:** Only order `3`, because it is `paid` and has `amount = 40.00`.

### Exercise 3 — Handling `NULL` Under Negation

Predict why the query below does not return order `6`, and rewrite it to include order `6`.

```sql
SELECT order_id
FROM sql_operator_demo
WHERE NOT (status = 'paid')
ORDER BY order_id;
```

**Explanation:** `NULL = 'paid'` evaluates to `UNKNOWN`, and `NOT UNKNOWN` remains `UNKNOWN`. `WHERE` filters that row out. You can fix it as:

```sql
SELECT order_id
FROM sql_operator_demo
WHERE status <> 'paid'
   OR status IS NULL
ORDER BY order_id;
```

**Answer:** `2, 4, 5, 6`.

### Exercise 4 — Combining Classification and Arithmetic

Requirement: compute the discounted amount only for `paid` orders with `amount >= 100`; all other orders receive `0`. Default `discount_rate = 0` if missing.

```sql
SELECT
    order_id,
    CASE
        WHEN status = 'paid' AND amount >= 100 THEN
            ROUND(
                amount * (1 - COALESCE(discount_rate, 0)),
                2
            )
        ELSE 0::NUMERIC
    END AS eligible_amount
FROM sql_operator_demo
ORDER BY order_id;
```

**Answer:** Order `1` gets `108.00`, order `7` gets `200.00`, and all remaining orders get `0.00` (trailing decimal display may vary by client). Total eligible amount is `308.00`.

### Exercise 5 — Reasoning About a Long Expression

```sql
WHERE status = 'paid'
  AND amount >= 100
   OR status = 'pending'
  AND is_priority IS TRUE
```

**Task:** Rewrite with parentheses preserving the exact meaning, then state which orders are selected.

```sql
WHERE (status = 'paid' AND amount >= 100)
   OR (status = 'pending' AND is_priority IS TRUE)
```

**Answer:** `1, 5, 7`. Two condition groups are joined by `OR`. Every order in each group must satisfy both sub-conditions.

## 12. When Should You Add Parentheses?

Parentheses are the most direct way to express **the SQL author's intent**. You do not need parentheses around every column or simple comparison, but use them whenever mixing operator categories in one expression, combining `AND` with `OR`/`NOT`, computing monetary amounts and ratios, or nesting `CASE`, functions, and subqueries.

To check a tricky expression, follow this sequence:

1. Identify atomic expressions, such as `status = 'paid'` or `amount >= 100`.
2. Group expressions according to business meaning and add parentheses before optimizing the SQL.
3. Check whether `NULL` can occur; if so, trace the `UNKNOWN` cases as well.
4. Verify data types and non-commutative operations such as subtraction and division.
5. Test with boundary cases to confirm the exact result set.
6. Only after semantics are correct should you examine execution plans and performance.

Once you master the distinction between **expression structure**, **three-valued logic**, and **query execution**, you will read complex SQL more accurately and write far more reliable filters, calculations, access rules, and reports.
