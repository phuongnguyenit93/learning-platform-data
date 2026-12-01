# ANY, SOME, and ALL in Comparison Predicates

A SQL query can compare a value not only against **one other value**. Often the requirement is to compare against **an entire set of values** returned by a *subquery*: "Is this product's price higher than **at least one** phone?", "Is this salary higher than **all** salaries in a reference group?", or "Does this order ID equal **any** ID in an exclusion list?"

SQL provides the keywords **`ANY`**, **`SOME`**, and **`ALL`** to express **quantified comparisons**. These keywords follow a comparison operator and precede a subquery that returns **one column**:

```sql
expression comparison_operator ANY  (subquery)
expression comparison_operator SOME (subquery)
expression comparison_operator ALL  (subquery)
```

Understanding their exact semantics matters more than memorizing syntax, because results can be surprising when a subquery returns **0 rows**, contains **`NULL`**, or includes duplicate values. This lesson is part of the **Subqueries** chapter of Database SQL, using PostgreSQL as the primary hands-on environment while noting where other DBMSs differ.

## 1. Core Idea: Comparing Against a Set Instead of a Single Number

Consider the reference values `12` and `24`. With the same number `20`, these three questions differ:

| Question | Expression | Result |
|---|---|---|
| Is 20 greater than **one of** 12, 24? | `20 > ANY (...)` | `TRUE` because `20 > 12` |
| Is 20 greater than **every** value in 12, 24? | `20 > ALL (...)` | `FALSE` because `20 > 24` is false |
| Is 20 greater than **at least one** value in 12, 24? | `20 > SOME (...)` | `TRUE`, equivalent to `ANY` |

In logical terms:

- **`ANY` / `SOME`** expresses that **there exists at least one** reference value making the comparison true.
- **`ALL`** expresses that **every** reference value must make the comparison true.
- `SOME` is simply a **synonym** for `ANY` in this comparison form; there is no difference in the number of rows required.

```text
Value under test: 20       Reference set: {12, 24}

20 > ANY {12, 24}
    ├── 20 > 12  → TRUE  ──> only one TRUE needed → TRUE
    └── 20 > 24  → FALSE

20 > ALL {12, 24}
    ├── 20 > 12  → TRUE
    └── 20 > 24  → FALSE ──> a single FALSE suffices → FALSE
```

PostgreSQL example without tables:

```sql
SELECT
    20 > ANY (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS greater_than_some,
    20 > SOME (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS greater_than_some_synonym,
    20 > ALL (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS greater_than_everyone;
```

The results are `TRUE`, `TRUE`, `FALSE`. This illustrates an **uncorrelated subquery**: the value sets on the right do not depend on any row from the outer query.

## 2. Exact Syntax Structure

### 2.1. An Operator Precedes the Quantifier

```sql
SELECT column_name
FROM outer_table
WHERE column_name > ANY (
    SELECT compared_value
    FROM inner_table
    WHERE ...
);
```

Reading left to right:

1. Take the `column_name` value from the current row of the outer query.
2. The subquery returns a set of `compared_value` items.
3. Use the `>` operator to compare the outer value against each value in the set.
4. Combine those comparisons according to `ANY`/`SOME` or `ALL`.

Common comparison operators:

| Form | Meaning when the reference set has non-`NULL` values |
|---|---|
| `x = ANY (subquery)` | `x` equals at least one value in the set |
| `x <> ANY (subquery)` | `x` differs from at least one value in the set |
| `x > ANY (subquery)` | `x` is greater than at least one value in the set |
| `x >= ANY (subquery)` | `x` is greater than or equal to at least one value |
| `x < ANY (subquery)` | `x` is less than at least one value |
| `x <= ANY (subquery)` | `x` is less than or equal to at least one value |
| `x = ALL (subquery)` | `x` equals every value in the set |
| `x <> ALL (subquery)` | `x` differs from every value in the set |
| `x > ALL (subquery)` | `x` is greater than every value in the set |
| `x >= ALL (subquery)` | `x` is greater than or equal to every value |
| `x < ALL (subquery)` | `x` is less than every value in the set |
| `x <= ALL (subquery)` | `x` is less than or equal to every value |

The right-hand side is normally a subquery **returning a single column** with a type comparable to the left-hand expression. It can return **many rows**, one row, or zero rows.

### 2.2. `ANY` Does Not Replace the Operator

Do not write:

```sql
-- Invalid quantified comparison syntax:
-- WHERE price_million ANY (SELECT price_million FROM ...);
```

You must include an operator:

```sql
WHERE price_million > ANY (
    SELECT price_million FROM comparison_lab_products
);
```

Nor is this a `SELECT ANY(...)` function to grab an arbitrary element. Here, `ANY` **combines comparison results** rather than picking a random sample row.

### 2.3. Distinguishing Quantified Comparisons from Scalar Subqueries

A scalar subquery used as a single value must return **at most one row and one column**:

```sql
-- Only valid if inner_table actually returns at most one row.
SELECT *
FROM outer_table
WHERE amount > (SELECT one_amount FROM inner_table WHERE ...);
```

If the subquery returns multiple rows, many DBMSs fail in scalar form. With `ANY`/`ALL`, **multiple rows are expected**:

```sql
SELECT *
FROM outer_table
WHERE amount > ALL (
    SELECT one_amount
    FROM inner_table
    WHERE ...
);
```

The outcome is **one logical value per outer row** (`TRUE`, `FALSE`, or `UNKNOWN`), not a JOIN that emits columns for each child row.

## 3. Sample Data: Products and Prices

To see the difference between "at least one" and "all," we use the `comparison_lab_products` table, where **each row is one product**.

| product_id | product_name | category | price_million | is_active |
|---:|---|---|---:|---|
| 1 | Laptop Basic | Laptop | 20.00 | TRUE |
| 2 | Laptop Pro | Laptop | 28.00 | TRUE |
| 3 | Laptop Max | Laptop | 35.00 | FALSE |
| 4 | Phone Basic | Phone | 12.00 | TRUE |
| 5 | Phone Pro | Phone | 24.00 | TRUE |
| 6 | Phone Draft | Phone | `NULL` | TRUE |
| 7 | Tablet Basic | Tablet | 7.00 | TRUE |
| 8 | Tablet Pro | Tablet | 18.00 | TRUE |
| 9 | Mouse | Accessory | 1.00 | TRUE |
| 10 | Keyboard | Accessory | 3.00 | TRUE |
| 11 | Gift Voucher | Gift | `NULL` | TRUE |

`price_million` is measured in **millions of VND** with type `NUMERIC(8,2)`; for example, 20.00 means 20 million VND. `NULL` means the price has not been determined yet, **not 0 VND**.

The three values in the `Phone` category are:

```text
Phone Basic = 12
Phone Pro   = 24
Phone Draft = NULL
```

To start with clear two-value comparisons, the initial examples **filter out `NULL` prices inside the subquery**:

```sql
SELECT q.price_million
FROM comparison_lab_products AS q
WHERE q.category = 'Phone'
  AND q.price_million IS NOT NULL;
-- Returns 12.00 and 24.00 (no guaranteed order without ORDER BY).
```

The end of this lesson includes a **complete script to create the temporary table and insert the data**, so you can run all these SQL queries in PostgreSQL.

## 4. `> ANY`: Greater Than at Least One Value

Requirement: "List active products whose price is **higher than at least one priced phone**."

```sql
SELECT
    p.product_id,
    p.product_name,
    p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million > ANY (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
  )
ORDER BY p.product_id;
```

Result:

| product_id | product_name | price_million |
|---:|---|---:|
| 1 | Laptop Basic | 20.00 |
| 2 | Laptop Pro | 28.00 |
| 5 | Phone Pro | 24.00 |
| 8 | Tablet Pro | 18.00 |

Because the list of phone prices is `{12,24}`, `p.price_million > ANY (...)` only requires a product to be **more expensive than 12** so that at least one comparison is true.

A common reasoning mistake is reading `> ANY` in everyday English as "greater than any price, i.e., greater than all of them." That is **not** what `ANY` means in SQL. Here `ANY` means **at least one element matches**.

### 4.1. A Product Can Belong to the Reference Set Itself

The result includes `Phone Pro` at 24: it is higher than **Phone Basic** at 12, even though it is itself one of the phones in the comparison set. A subquery does not exclude the current outer row unless you add a condition to do so.

If the requirement is "compared against **other products**," clarify whether the same `product_id` should be excluded. In a **correlated** subquery, you can add `q.product_id <> p.product_id`; Section 10 explains this.

### 4.2. Replacing `ANY` with `SOME`

```sql
SELECT p.product_id, p.product_name
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million > SOME (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
  )
ORDER BY p.product_id;
```

The result is identical to `> ANY`. In this comparison context, **`SOME` and `ANY` are two ways to write the exact same meaning**. `SOME` sometimes reads more naturally in English, while `ANY` appears more frequently in SQL examples.

## 5. `> ALL`: Greater Than Every Value

Another requirement: "Which active products are **more expensive than all priced phones**?"

```sql
SELECT
    p.product_id,
    p.product_name,
    p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million > ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
  )
ORDER BY p.product_id;
```

Only one row is returned:

| product_id | product_name | price_million |
|---:|---|---:|
| 2 | Laptop Pro | 28.00 |

The reference prices are 12 and 24; a product must beat **both**. `Laptop Basic` at 20 fails because 20 is not greater than 24. `Laptop Max` at 35 passes the price comparison, but is filtered out by `p.is_active = TRUE`.

```text
                      ANY              ALL
Laptop Basic 20   20 > 12 TRUE     20 > 12 TRUE
                  20 > 24 FALSE    20 > 24 FALSE
                  ─────────────    ─────────────
                  TRUE             FALSE

Laptop Pro   28   28 > 12 TRUE     28 > 12 TRUE
                  28 > 24 TRUE     28 > 24 TRUE
                  ─────────────    ─────────────
                  TRUE             TRUE
```

When the reference set is **non-empty**, contains no `NULL`s, and the comparison uses standard ordering, `> ALL` corresponds to "greater than the **maximum** of the set." However, rewriting to `MAX()` requires caution around **empty sets** and **`NULL`**—see Section 12.

## 6. Not Just `>`: Meaning Changes with the Operator

`ANY`/`ALL` do not mean "greater than" on their own. The **operator preceding them** determines the comparison type.

Given `{12,24}`:

| Expression | Result | Explanation |
|---|---|---|
| `20 > ANY {12,24}` | `TRUE` | 20 > 12 |
| `20 > ALL {12,24}` | `FALSE` | 20 is not > 24 |
| `20 < ANY {12,24}` | `TRUE` | 20 < 24 |
| `20 < ALL {12,24}` | `FALSE` | 20 is not < 12 |
| `24 >= ALL {12,24}` | `TRUE` | 24 ≥ 12 and 24 ≥ 24 |
| `12 <= ALL {12,24}` | `TRUE` | 12 ≤ 12 and 12 ≤ 24 |
| `24 = ANY {12,24}` | `TRUE` | Matches 24 |
| `24 = ALL {12,24}` | `FALSE` | 24 does not equal 12 |
| `24 <> ANY {12,24}` | `TRUE` | 24 differs from 12 |
| `24 <> ALL {12,24}` | `FALSE` | 24 does not differ from 24 itself |

The table uses **mathematical shorthand**; in SQL you must write a subquery:

```sql
SELECT
    24 = ANY (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS equals_some,
    24 <> ANY (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS differs_from_some,
    24 <> ALL (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS differs_from_every_value;
```

The results are `TRUE`, `TRUE`, `FALSE`. Crucial takeaway: **`<> ANY` does not mean "not in the set."** It merely asks whether there is at least one element **different** from the tested value. As soon as the set holds two distinct values, almost any value—even one inside the set—makes `<> ANY` evaluate to `TRUE`.

### 6.1. Quick Reading Rules Table

| SQL phrase | Correct reading |
|---|---|
| `= ANY` | Equal to **at least one** |
| `<> ANY` | Different from **at least one** |
| `< ANY` | Less than **at least one** |
| `> ANY` | Greater than **at least one** |
| `= ALL` | Equal to **every** |
| `<> ALL` | Different from **every** |
| `< ALL` | Less than **every** |
| `> ALL` | Greater than **every** |

Whenever you see `ANY` or `ALL`, never interpret the quantifier in isolation; always read **both the operator and the quantifier together**.

## 7. Empty Sets: The Most Surprising Case

A subquery can return **0 rows**, such as a `Camera` category with no products yet:

```sql
SELECT price_million
FROM comparison_lab_products
WHERE category = 'Camera';
-- 0 rows in sample data.
```

In SQL, for standard quantified comparisons:

- **`x op ANY (empty set)` returns `FALSE`.** No element exists to witness "at least one."
- **`x op ALL (empty set)` returns `TRUE`.** No counterexample exists to falsify "every element satisfies it."

```sql
SELECT
    20 > ANY (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS any_empty,
    20 > ALL (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS all_empty;
-- FALSE, TRUE.
```

`ALL` over an empty set is known in logic as **vacuous truth**. This can surprise developers who interpret "priced higher than all cameras" as implicitly requiring "there must be cameras to compare against."

### 7.1. When "No Data to Compare Against" Is a Distinct Requirement

Suppose policy requires a product to be more expensive than **every** product in `Camera`, **and `Camera` must have at least one valid price**. `> ALL` alone is not enough:

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.price_million IS NOT NULL
  AND EXISTS (
      SELECT 1
      FROM comparison_lab_products AS q
      WHERE q.category = 'Camera'
        AND q.price_million IS NOT NULL
  )
  AND p.price_million > ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Camera'
        AND q.price_million IS NOT NULL
  );
```

On the sample data, this returns **0 rows** because `EXISTS` fails. It expresses: **reference data exists, and the price exceeds all of it**.

### 7.2. Even an Outer `NULL` Behaves Differently on an Empty Set

```sql
SELECT
    CAST(NULL AS NUMERIC) > ANY (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS null_any_empty,
    CAST(NULL AS NUMERIC) > ALL (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS null_all_empty;
-- FALSE and TRUE.
```

The result **does not depend on the outer value** when the reference set is empty, because zero individual comparisons are performed. That is another important reason to add `p.price_million IS NOT NULL` if business rules allow only priced products.

## 8. `NULL` and Three-Valued Logic in `ANY`/`ALL`

SQL is not strictly two-valued (`TRUE` and `FALSE`); comparisons involving `NULL` usually produce **`UNKNOWN`**, which many SQL clients display as `NULL`.

In the following examples, we use standard arithmetic comparison operators, which yield `UNKNOWN` whenever either operand is `NULL`.

### 8.1. Combination Rules for Non-Empty Sets

**`ANY` / `SOME`:**

1. **At least one comparison is `TRUE`** → overall result `TRUE`.
2. No `TRUE`, but at least one `UNKNOWN` → overall result `UNKNOWN`.
3. Every comparison is `FALSE` → overall result `FALSE`.

**`ALL`:**

1. **At least one comparison is `FALSE`** → overall result `FALSE`.
2. No `FALSE`, but at least one `UNKNOWN` → overall result `UNKNOWN`.
3. Every comparison is `TRUE` → overall result `TRUE`.

An **empty set** is the special base case: `ANY` yields `FALSE`, `ALL` yields `TRUE`.

| Illustrative expression | `ANY` | `ALL` | Why? |
|---|---|---|---|
| `5 > {2,8}` | `TRUE` | `FALSE` | One true, one false |
| `5 > {8,10}` | `FALSE` | `FALSE` | Both false |
| `5 > {2,NULL}` | `TRUE` | `UNKNOWN` | One true, one unknown |
| `5 > {8,NULL}` | `UNKNOWN` | `FALSE` | One false, one unknown |
| `5 > {NULL}` | `UNKNOWN` | `UNKNOWN` | Only an unknown comparison |
| `5 > {}` | `FALSE` | `TRUE` | Empty set |

The `{...}` notation in the table is **mathematical set notation for explanation**, not valid SQL literal syntax across engines.

### 8.2. Testing `NULL` Directly in PostgreSQL

```sql
SELECT
    5 > ANY (
        SELECT v FROM (VALUES (2), (NULL::integer)) AS s(v)
    ) AS true_and_unknown_any,
    5 > ALL (
        SELECT v FROM (VALUES (2), (NULL::integer)) AS s(v)
    ) AS true_and_unknown_all,
    5 > ANY (
        SELECT v FROM (VALUES (8), (NULL::integer)) AS s(v)
    ) AS false_and_unknown_any,
    5 > ALL (
        SELECT v FROM (VALUES (8), (NULL::integer)) AS s(v)
    ) AS false_and_unknown_all;
```

The results are `TRUE`, `NULL`, `NULL`, `FALSE`. In PostgreSQL, `NULL::integer` makes the sample column's data type explicit.

### 8.3. `WHERE` Accepts Only `TRUE`

In `WHERE`, rows evaluating to `FALSE` **or** `UNKNOWN` are dropped. Therefore:

```sql
SELECT p.product_id, p.product_name
FROM comparison_lab_products AS p
WHERE p.price_million > ALL (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
);
```

The subquery returns **12, 24, and `NULL`**. For `Laptop Pro` at 28:

```text
28 > 12    → TRUE
28 > 24    → TRUE
28 > NULL  → UNKNOWN
--------------------------------
28 > ALL (12,24,NULL) → UNKNOWN
```

Because `WHERE` discards `UNKNOWN`, `Laptop Pro` is dropped even though it exceeds **every known phone price**. To state "compared against phones **with known prices**," be explicit:

```sql
WHERE p.price_million > ALL (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
)
```

**Do not blindly filter out `NULL` in every query**: excluding `NULL` is a business decision. If missing data should render the comparison indeterminate, keep it or handle it with a dedicated check status.

### 8.4. Outer `NULL` Values Must Also Be Handled

If `p.price_million IS NULL`, comparing it against any **non-empty** set of normal numeric values yields `UNKNOWN`. So when the requirement calls for products with valid prices, state it explicitly:

```sql
WHERE p.price_million IS NOT NULL
  AND p.price_million >= ALL (...)
```

This becomes especially critical when the subquery can be **empty**: without `IS NOT NULL`, `NULL >= ALL (empty)` still evaluates to `TRUE`.

## 9. `= ANY`, `<> ALL`, `IN`, and `NOT IN`

This is the most common group of equivalences—and also the easiest to misread.

### 9.1. `= ANY` Is Equivalent to `IN (subquery)`

```sql
-- Way 1: using the ANY quantifier.
SELECT p.product_id, p.product_name
FROM comparison_lab_products AS p
WHERE p.price_million = ANY (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
)
ORDER BY p.product_id;
```

Can also be written as:

```sql
-- Way 2: IN with a subquery.
SELECT p.product_id, p.product_name
FROM comparison_lab_products AS p
WHERE p.price_million IN (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
)
ORDER BY p.product_id;
```

On the sample data, both return **Phone Basic (4)** and **Phone Pro (5)**. `= ANY` has the exact same membership semantics as `IN (subquery)`, including three-valued `NULL` handling.

### 9.2. `<> ALL` Is Equivalent to `NOT IN (subquery)`

To select products whose price **does not match any phone price**, over a non-`NULL` reference set:

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.price_million IS NOT NULL
  AND p.price_million <> ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
  )
ORDER BY p.product_id;
```

The `p.price_million <> ALL (...)` predicate can also be written as:

```sql
p.price_million NOT IN (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
)
```

On the sample table without filtering `is_active`, the IDs whose price does not match `{12,24}` are **1, 2, 3, 7, 8, 9, 10**.

### 9.3. The `NULL` Trap in `NOT IN`

If you omit `q.price_million IS NOT NULL`, the right-hand set is `{12,24,NULL}`:

```sql
SELECT
    20 NOT IN (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Phone'
    ) AS not_in_with_null,
    20 <> ALL (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Phone'
    ) AS not_equal_all_with_null;
-- Both return NULL/UNKNOWN.
```

20 does not equal 12 or 24, yet SQL does not know whether 20 **differs from `NULL`**. When all known values differ from 20 and a `NULL` is present, both `NOT IN` and `<> ALL` return `UNKNOWN`, not `TRUE`.

Inside `WHERE`, this condition will **drop** a product priced at 20. That is why `NOT IN` with a subquery that can return `NULL` frequently causes unexpected empty results.

### 9.4. Never Substitute `<> ANY` for `<> ALL`

Compare:

```sql
SELECT
    24 <> ANY (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS different_from_some,
    24 <> ALL (
        SELECT v FROM (VALUES (12), (24)) AS s(v)
    ) AS different_from_every;
-- TRUE and FALSE.
```

24 **differs from 12**, so `<> ANY` evaluates to `TRUE` even though 24 **is in the set**. When the goal is "not in the list," use `NOT IN`/`<> ALL` (handling `NULL` properly) or `NOT EXISTS`, **never `<> ANY`**.

### 9.5. Negating Quantified Comparisons

Under three-valued logic for standard comparison operators:

```text
NOT (x = ANY S)   corresponds to   x <> ALL S
NOT (x > ANY S)   corresponds to   x <= ALL S
NOT (x > ALL S)   corresponds to   x <= ANY S
```

These equivalences preserve `UNKNOWN` behavior under three-valued logic for ordinary comparisons, provided both sides use the **same set S** and comparison types. Note especially:

```text
NOT (x <> ANY S)  is NOT  x <> ALL S.
```

Safe reading trick: **flip the comparison operator AND swap the quantifier** (`ANY` ↔ `ALL`) using De Morgan's laws, instead of guessing by sticking `NOT` in front.

## 10. Correlated Subqueries: The Reference Set Changes per Outer Row

Earlier queries compared every product against **the same set of phone prices**. Many requirements instead compare against rows **in the same group** as the current product.

Example: "Find active products with the **highest price in each category**, allowing ties."

```sql
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million IS NOT NULL
  AND p.price_million >= ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = p.category
        AND q.is_active = TRUE
        AND q.price_million IS NOT NULL
  )
ORDER BY p.category, p.product_id;
```

The **correlation predicate** is:

```sql
q.category = p.category
```

`q` is the inner alias; `p` is the outer alias. For each product `p`, the reference set consists of **prices of active, priced products in the same category**.

Result:

| category | product_id | product_name | price_million |
|---|---:|---|---:|
| Accessory | 10 | Keyboard | 3.00 |
| Laptop | 2 | Laptop Pro | 28.00 |
| Phone | 5 | Phone Pro | 24.00 |
| Tablet | 8 | Tablet Pro | 18.00 |

`Laptop Max` at 35 is excluded because it is inactive. The `Gift` category only has a `NULL` price so no row is selected; `p.price_million IS NOT NULL` excludes it before `ALL` is evaluated.

### 10.1. Why Use `>= ALL` Instead of `> ALL`?

The subquery above **includes product `p` itself** in the reference set, because `p` belongs to the same category and is active. Consequently, for any non-`NULL` price, `p.price_million > p.price_million` is always `FALSE`. Using `> ALL` would let no product pass the comparison against itself.

To select the highest price **including itself**, use:

```sql
p.price_million >= ALL (...)
```

The highest-priced product satisfies `>=` against every price in its category. If **two products tie for highest**, both are returned—the right result for "all tied highest-priced products."

### 10.2. When You Need Exactly One Product per Category

`>= ALL` can return **multiple rows** for a category when there is a tie. If the business requires **one unique representative**, define a tie-breaker such as smallest `product_id` first and use `ROW_NUMBER()` or an equivalent row-selection strategy.

```sql
WITH ranked AS (
    SELECT
        product_id,
        product_name,
        category,
        price_million,
        ROW_NUMBER() OVER (
            PARTITION BY category
            ORDER BY price_million DESC, product_id ASC
        ) AS rn
    FROM comparison_lab_products
    WHERE is_active = TRUE
      AND price_million IS NOT NULL
)
SELECT product_id, product_name, category, price_million
FROM ranked
WHERE rn = 1
ORDER BY category;
```

This is a **different goal** from returning all tied maximums. Do not slap `LIMIT 1` onto a whole-table query if you need one representative **per category**.

### 10.3. Requiring at Least One **Other** Reference Product

Suppose the problem is "products priced strictly higher than **every other product** in their category," excluding `p` itself from the subquery:

```sql
SELECT p.product_id, p.product_name, p.category, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million IS NOT NULL
  AND p.price_million > ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = p.category
        AND q.product_id <> p.product_id
        AND q.is_active = TRUE
        AND q.price_million IS NOT NULL
  );
```

If a category has only **one priced product**, its reference set is empty and `> ALL` returns `TRUE`. If the requirement strictly requires **at least one competitor**, add `EXISTS` with the same inner predicates to verify existence:

```sql
AND EXISTS (
    SELECT 1
    FROM comparison_lab_products AS q
    WHERE q.category = p.category
      AND q.product_id <> p.product_id
      AND q.is_active = TRUE
      AND q.price_million IS NOT NULL
)
```

Excluding the outer row itself, requiring other group members to exist, and handling ties are **three separate design decisions**. Never conflate them into a single assumption.

## 11. Using `ANY`/`ALL` with Employee Data: Same Structure, Different Questions

In a hypothetical HR table `employees(employee_id, department, salary_million, is_active)`:

**Query A — "Which employees earn more than at least one person in the `'Kinh doanh'` (Sales) department?"**

```sql
SELECT e.employee_id, e.salary_million
FROM employees AS e
WHERE e.salary_million > ANY (
    SELECT s.salary_million
    FROM employees AS s
    WHERE s.department = 'Kinh doanh'
      AND s.salary_million IS NOT NULL
);
```

**Query B — "Which employees earn more than everyone in the `'Kinh doanh'` (Sales) department?"**

```sql
SELECT e.employee_id, e.salary_million
FROM employees AS e
WHERE e.salary_million > ALL (
    SELECT s.salary_million
    FROM employees AS s
    WHERE s.department = 'Kinh doanh'
      AND s.salary_million IS NOT NULL
);
```

**Query C — "Who earns among the highest salaries in their own department?"**

```sql
SELECT e.employee_id, e.department, e.salary_million
FROM employees AS e
WHERE e.salary_million IS NOT NULL
  AND e.salary_million >= ALL (
    SELECT s.salary_million
    FROM employees AS s
    WHERE s.department = e.department
      AND s.salary_million IS NOT NULL
  );
```

Query C is a **correlated query** because of `s.department = e.department`. These queries illustrate the pattern on another hypothetical schema; the hands-on script in Section 18 creates only the product table.

In real systems, you may need to filter active employees and valid salaries in **both the outer and inner queries**. Comparing mismatched populations because you forgot a filter on one side yields syntactically valid SQL that answers the wrong business question.

## 12. Relationship to `MIN` and `MAX`: When Equivalent, When Different

For a **non-empty set of all non-`NULL` values** and standard ordering comparisons:

| Quantified form | Equivalent scalar comparison |
|---|---|
| `x > ANY S` | `x > MIN(S)` |
| `x >= ANY S` | `x >= MIN(S)` |
| `x < ANY S` | `x < MAX(S)` |
| `x <= ANY S` | `x <= MAX(S)` |
| `x > ALL S` | `x > MAX(S)` |
| `x >= ALL S` | `x >= MAX(S)` |
| `x < ALL S` | `x < MIN(S)` |
| `x <= ALL S` | `x <= MIN(S)` |

Example using the non-`NULL` Phone price set `{12,24}`:

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million > (
      SELECT MAX(q.price_million)
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
  )
ORDER BY p.product_id;
```

With a non-empty comparison set and valid prices, this matches `> ALL` from Section 5: only `Laptop Pro` (`product_id = 2`).

### 12.1. Empty Sets Separate the Two Forms

```sql
SELECT
    20 > ALL (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS using_all,
    20 > (
        SELECT MAX(price_million)
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS using_max;
```

In PostgreSQL:

- `using_all` is **`TRUE`**, because the comparison set is empty.
- `MAX(price_million)` over an empty set returns **`NULL`**; `20 > NULL` yields **`UNKNOWN`**.

Therefore, **never claim `> ALL` can always be replaced by `> MAX` in every case**.

### 12.2. `NULL` Makes `MAX` and `ALL` Diverge

`MAX` and `MIN` typically **ignore `NULL`**. Meanwhile, `ALL` must combine a comparison against `NULL` to yield `UNKNOWN` whenever no comparison is `FALSE`.

Given `{12,24,NULL}`:

```sql
SELECT
    28 > ALL (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Phone'
    ) AS all_including_null,
    28 > (
        SELECT MAX(price_million)
        FROM comparison_lab_products
        WHERE category = 'Phone'
    ) AS greater_than_max;
-- NULL/UNKNOWN and TRUE.
```

For a `MAX` comparison to mean "higher than **every known price**," verify that at least one non-`NULL` price exists and exclude `NULL`s intentionally. If the business treats a `NULL` price as an unresolved error, do not silently ignore it.

### 12.3. Use `MIN`/`MAX` When You Want an Explicit Threshold

If the requirement is "price higher than the **highest listed phone price**," `MAX` can express the business intent naturally:

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.price_million > (
    SELECT MAX(q.price_million)
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
);
```

Yet if no phone has a price, `MAX` returns `NULL` and the outer query selects no rows. That may be the exact desired behavior—unlike `> ALL` on an empty set—so choose deliberately.

## 13. Relationship to `EXISTS` and `NOT EXISTS`

`ANY`/`ALL` express **a comparison against a set of values**; `EXISTS`/`NOT EXISTS` express **the existence of rows** meeting a condition.

### 13.1. `> ANY` and `EXISTS`

Requirement: "There exists at least one phone priced lower than product `p`."

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million IS NOT NULL
  AND EXISTS (
      SELECT 1
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
        AND p.price_million > q.price_million
  )
ORDER BY p.product_id;
```

With known prices, the selected products match the `> ANY` query in Section 4.

**Logic note:** `EXISTS` always returns `TRUE`/`FALSE`, whereas `> ANY` can return `UNKNOWN` due to `NULL`. Inside `WHERE`, both `FALSE` and `UNKNOWN` are dropped, so the two forms can select the **same rows** even though their **boolean expression values** differ in `NULL` edge cases.

### 13.2. `> ALL` and "No Counterexample Exists"

"Price of `p` is greater than every valid Phone price" can be phrased as "**there does not exist** a valid Phone price **greater than or equal to** `p`'s price":

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active = TRUE
  AND p.price_million IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
        AND q.price_million >= p.price_million
  )
ORDER BY p.product_id;
```

When both inner and outer prices are **non-`NULL`**, `NOT EXISTS` selects the same rows as `p.price_million > ALL (valid Phone prices)`. Still:

- If the valid Phone set is **empty**, `NOT EXISTS` is `TRUE`, just like `> ALL` on an empty set.
- If at least one Phone is required, add `EXISTS`.
- If `NULL` is not filtered out, do not swap mechanically, because `UNKNOWN` comparisons inside the subquery's `WHERE` do not produce counterexample rows.

### 13.3. `NOT EXISTS` Instead of `NOT IN` for Row-Based Relationships

Example: find products with a known price **that matches no phone's price**:

```sql
SELECT p.product_id, p.product_name
FROM comparison_lab_products AS p
WHERE p.price_million IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million = p.price_million
  )
ORDER BY p.product_id;
```

If `q.price_million IS NULL`, `q.price_million = p.price_million` is `UNKNOWN`, so the missing-price row does not create a **match**. This expresses the rule "no phone record carries the **same known price**."

It can differ from `NOT IN` when the list contains `NULL`. Neither option is universally right for every domain; decide whether "unknown price" should be ignored, raise an error, or make the result indeterminate.

## 14. Duplicates, Row Counts, and `ORDER BY` Inside Subqueries

### 14.1. Duplicate Values Do Not Change Quantifiers

For standard comparison operators, the set `{12,24}` and the multiset `{12,12,24}` yield identical results for `20 > ANY` and `20 > ALL`:

- `ANY` only needs at least one comparison to be true.
- `ALL` only needs every comparison to be true.
- Repeating an identical comparison does not alter logical outcomes.

Therefore, `SELECT DISTINCT price_million` inside the subquery is **usually unnecessary for `ANY`/`ALL` correctness**. You can evaluate it for execution-plan tuning if needed, but do not add `DISTINCT` by reflex.

### 14.2. `ORDER BY` in the Reference Set Does Not Mean "Check the First Price"

```sql
SELECT p.product_id
FROM comparison_lab_products AS p
WHERE p.price_million > ANY (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
    ORDER BY q.price_million DESC
);
```

`ANY` does not stop at "the first sorted price." It checks existence over the set, not positional row retrieval. Here `ORDER BY` inside the subquery is **logically unnecessary** and may add needless sorting work depending on the optimizer.

If the true intent is "compared against the **highest price**," use `MAX`, or `> ALL` after deciding empty-set and `NULL` rules. Never use `ORDER BY` as an indirect substitute for a quantifier.

### 14.3. `LIMIT` Inside the Subquery Changes the Compared Set

```sql
WHERE p.price_million > ALL (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
    ORDER BY q.price_million DESC
    LIMIT 1
)
```

On the sample data, the set is restricted to the **single highest price**, 24. Then `> ALL` compares against just that one price. In PostgreSQL, this can match `> MAX` when the group has prices, yet it is a **different subquery**: you actively replaced the original set with a truncated one.

Without a proper `ORDER BY`, `LIMIT 1` gives no guarantee which row is picked. With `NULL` present, `NULL` sort order also affects which row gets chosen.

## 15. PostgreSQL Distinction: `ANY (subquery)` vs. `ANY (array)`

PostgreSQL supports two forms that look deceptively similar:

**1. Comparing against rows from a subquery:**

```sql
SELECT 20 > ANY (
    SELECT v
    FROM (VALUES (12), (24)) AS t(v)
) AS subquery_any;
```

**2. Comparing against elements of a PostgreSQL array:**

```sql
SELECT 20 > ANY (ARRAY[12, 24]) AS array_any;
```

Both return `TRUE`. Yet keep them distinct:

| Form | What is on the right-hand side? | Notes |
|---|---|---|
| `op ANY (SELECT ...)` | Subquery returning one column, multiple rows | Primary form covered in the **Subqueries** chapter |
| `op ANY (ARRAY[...])` | A PostgreSQL **array** | Uses array types, constructors, and PostgreSQL type inference |
| `op ALL (ARRAY[...])` | A PostgreSQL array | Checks every element under array rules |

An empty-array example:

```sql
SELECT
    20 > ANY (ARRAY[]::INTEGER[]) AS any_empty_array,
    20 > ALL (ARRAY[]::INTEGER[]) AS all_empty_array;
-- FALSE and TRUE.
```

**Do not copy** `ARRAY[...]` syntax straight into MySQL, SQL Server, or SQLite expecting standard SQL. Those engines have different list/array mechanisms or do not support an equivalent syntax.

### 15.1. A `NULL` Array and a `NULL` Element Are Not the Same

In PostgreSQL, an **empty array** differs from an **array containing a `NULL` element**, and both differ from an **array expression that is itself `NULL`**. For example:

```sql
SELECT
    5 = ANY (ARRAY[]::INTEGER[]) AS empty_array_result,
    5 = ANY (ARRAY[NULL]::INTEGER[]) AS null_element_result,
    5 = ANY (NULL::INTEGER[]) AS null_array_result;
-- FALSE, NULL, NULL.
```

Watch for this if an application passes ID lists via array parameters. For relational table subqueries, focus on row count and `NULL` values inside the **subquery's result column**.

## 16. Differences Across DBMSs

| DBMS | Quantified comparison support | Notes |
|---|---|---|
| PostgreSQL | `ANY`, `SOME`, `ALL` with subqueries; also has an array form | Distinguish three-valued logic, empty sets, and array syntax |
| MySQL | `ANY`, `SOME`, `ALL` in subquery comparisons | Verify operand types and implicit conversion rules |
| SQL Server | Supports comparisons with `ALL`, `ANY`, `SOME` | Watch for `UNKNOWN` results when reference values contain `NULL` |
| SQLite | Does not directly support PostgreSQL-style `ANY`/`ALL` subquery quantifiers | Express using `EXISTS`, `NOT EXISTS`, or appropriate aggregates |

Query translation mindset:

```sql
-- Meaning: at least one reference price is lower than the current price.
-- PostgreSQL / engines supporting quantified comparisons:
WHERE p.price_million > ANY (
    SELECT q.price_million
    FROM products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
)
```

An equivalent `EXISTS` form for **filtering rows**:

```sql
WHERE EXISTS (
    SELECT 1
    FROM products AS q
    WHERE q.category = 'Phone'
      AND q.price_million IS NOT NULL
      AND p.price_million > q.price_million
)
```

While `EXISTS` is available across engines, data types, aliases, correlated subqueries, and optimizers differ. **Portability** is not just swapping keywords—you must test `NULL`, empty sets, and implicit type conversions that could alter results.

## 17. Performance and Choosing Syntax

### 17.1. Do Not Assume Correlated Subqueries Always Run Like Loops

Logically, you can imagine each row `p` looking up set `q` to compare. Yet a SQL optimizer **does not necessarily run an independent subquery per row**. Depending on the DBMS and data, it can transform the query into a join, semi-join, anti-join, aggregate, or index scan.

Consequently, do not assert that `ANY` is always slower than `EXISTS`, or `ALL` is always slower than `MAX`. To know what actually happens, inspect the execution plan for **your specific query and data**.

### 17.2. Indexes Can Help Locate the Reference Set

For queries that regularly filter `q.category` and compare `q.price_million`, a well-chosen index can help on large tables:

```sql
-- PostgreSQL: example index design to evaluate.
CREATE INDEX idx_comparison_lab_category_price
ON comparison_lab_products (category, price_million);
```

This example illustrates the mechanism; on an 11-row practice table, a small sequential scan can easily beat an index scan. Weigh query frequency, `NULL` ratios, `is_active` predicates, and actual plans.

### 17.3. Filter the Reference Set Properly Before Comparing

For "higher than every **currently listed Phone** price," state explicitly:

```sql
WHERE q.category = 'Phone'
  AND q.is_active = TRUE
  AND q.price_million IS NOT NULL
```

In our sample data, all Phones happen to be active, so `q.is_active` does not alter the known prices. On real data, omitting it could pull discontinued products into the benchmark.

Treat reference-set filters as **part of the question's definition**, not merely a performance trick.

### 17.4. Keep Data Types Consistent

If the outer price is numeric while the inner column stores strings, comparisons may fail or implicitly cast according to engine rules. Store prices in an appropriately precise numeric type like `NUMERIC`, timestamps in temporal types, and avoid converting IDs to strings unnecessarily.

When using `ANY`/`ALL` with `NULL`, **clarity about data meaning and missing-value rules** matters far more than shaving off a few characters of syntax.

## 18. PostgreSQL Practice Script

Run the script below in a connection to your **practice database**. `comparison_lab_products` is a **temporary table** and disappears when the PostgreSQL session ends.

```sql
CREATE TEMP TABLE comparison_lab_products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(30) NOT NULL,
    price_million NUMERIC(8, 2),
    is_active BOOLEAN NOT NULL
);

INSERT INTO comparison_lab_products
    (product_id, product_name, category, price_million, is_active)
VALUES
    (1,  'Laptop Basic', 'Laptop',   20.00, TRUE),
    (2,  'Laptop Pro',   'Laptop',   28.00, TRUE),
    (3,  'Laptop Max',   'Laptop',   35.00, FALSE),
    (4,  'Phone Basic',  'Phone',    12.00, TRUE),
    (5,  'Phone Pro',    'Phone',    24.00, TRUE),
    (6,  'Phone Draft',  'Phone',    NULL,  TRUE),
    (7,  'Tablet Basic','Tablet',    7.00, TRUE),
    (8,  'Tablet Pro',  'Tablet',   18.00, TRUE),
    (9,  'Mouse',       'Accessory', 1.00, TRUE),
    (10, 'Keyboard',    'Accessory', 3.00, TRUE),
    (11, 'Gift Voucher','Gift',      NULL,  TRUE);

SELECT product_id, product_name, category, price_million, is_active
FROM comparison_lab_products
ORDER BY product_id;
```

Because it is a `TEMP` table, re-running the entire script in the **same connection** without dropping the table will cause `CREATE TEMP TABLE` to report that it already exists. Open a fresh learning session or pick a new table name intentionally. You never need to alter a real production product table to practice comparisons.

### 18.1. Comparing `ANY`, `SOME`, and `ALL` Side by Side

```sql
SELECT
    p.product_id,
    p.product_name,
    p.price_million,
    p.price_million > ANY (
        SELECT q.price_million
        FROM comparison_lab_products AS q
        WHERE q.category = 'Phone'
          AND q.price_million IS NOT NULL
    ) AS higher_than_any_phone,
    p.price_million > SOME (
        SELECT q.price_million
        FROM comparison_lab_products AS q
        WHERE q.category = 'Phone'
          AND q.price_million IS NOT NULL
    ) AS higher_than_some_phone,
    p.price_million > ALL (
        SELECT q.price_million
        FROM comparison_lab_products AS q
        WHERE q.category = 'Phone'
          AND q.price_million IS NOT NULL
    ) AS higher_than_all_phones
FROM comparison_lab_products AS p
ORDER BY p.product_id;
```

For priced products:

- Laptop Basic (20): `ANY = TRUE`, `SOME = TRUE`, `ALL = FALSE`.
- Laptop Pro (28): all three are `TRUE`.
- Phone Pro (24): `ANY = TRUE`, `SOME = TRUE`, `ALL = FALSE` because the operator is **strictly greater than**, not **greater than or equal to** 24.
- Tablet Basic (7): all three are `FALSE`.
- Phone Draft and Gift Voucher (`NULL` price): results are `NULL`/`UNKNOWN` because the filtered Phone set is **non-empty**.

### 18.2. Requiring the Reference Category to Have at Least One Price

```sql
-- Select the Camera category (no products in the sample data).
SELECT
    p.product_id,
    p.product_name
FROM comparison_lab_products AS p
WHERE p.is_active
  AND p.price_million IS NOT NULL
  AND EXISTS (
      SELECT 1
      FROM comparison_lab_products AS q
      WHERE q.category = 'Camera'
        AND q.price_million IS NOT NULL
  )
  AND p.price_million > ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Camera'
        AND q.price_million IS NOT NULL
  );
-- 0 rows: no valid Camera price set exists to compare against.
```

### 18.3. Selecting the Highest-Priced Active Product in Each Category

```sql
SELECT p.category, p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active
  AND p.price_million IS NOT NULL
  AND p.price_million >= ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = p.category
        AND q.is_active
        AND q.price_million IS NOT NULL
  )
ORDER BY p.category, p.product_id;
```

The result is Keyboard, Laptop Pro, Phone Pro, and Tablet Pro; Gift Voucher is omitted because its price is undefined.

## 19. Self-Practice Exercises

Use the `comparison_lab_products` table. For each exercise, write down **in plain words** what outer value is compared against **which set**, whether the quantifier requires **at least one** or **all**, and whether empty sets/`NULL` need handling.

### Exercise 1 — `ANY` and `ALL` on the Same Set

The reference set is `{12, 24}`. Predict the result of these four expressions:

```text
20 > ANY {12,24}
20 > ALL {12,24}
28 > ANY {12,24}
28 > ALL {12,24}
```

Write a PostgreSQL query using a `VALUES` subquery to verify.

### Exercise 2 — Using `SOME`

Write a SQL query returning **active** products priced **lower than at least one known phone price**, using `SOME` and `ORDER BY product_id`. Predict the product IDs.

### Exercise 3 — Adding `=` to the Operator

Compare `24 > ALL {12,24}` with `24 >= ALL {12,24}`. Does 24 pass each condition? Why?

### Exercise 4 — The `<> ANY` Trap

Evaluate `24 <> ANY {12,24}` and `24 <> ALL {12,24}`. If the requirement is "product price **not in `{12,24}`**," which expression fits and what should you check regarding `NULL`?

### Exercise 5 — Empty Set

Evaluate:

```sql
SELECT
    50 > ANY (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS any_result,
    50 > ALL (
        SELECT price_million
        FROM comparison_lab_products
        WHERE category = 'Camera'
    ) AS all_result;
```

If policy requires at least one Camera to exist, what condition must you add?

### Exercise 6 — `NULL` in the Phone Set

Without filtering out `NULL` phone prices, predict `28 > ALL (Phone prices)` and `28 > ANY (Phone prices)`. Explain using the three individual comparisons against 12, 24, and `NULL`.

### Exercise 7 — `NOT IN` and `NOT EXISTS`

Why might 20 fail `20 NOT IN (SELECT price_million FROM ... WHERE category='Phone')`, even though 20 differs from 12 and 24? Write a `NOT EXISTS` query expressing "no phone **has a price equal to 20**."

### Exercise 8 — Highest per Category

Write a correlated query finding active products whose price is greater than or equal to **every active priced product** in the same category. Use `>= ALL`, retain tied highest-priced products, and exclude `NULL` prices.

### Exercise 9 — `> ALL` on a Singleton Set

Suppose the reference set is `{18}`. What does `20 > ALL {18}` mean? Does it differ logically from `20 > 18`? What happens if the set becomes empty?

### Exercise 10 — `MAX` Cannot Always Replace `ALL`

Explain the difference between:

```sql
20 > ALL (SELECT price_million FROM comparison_lab_products
          WHERE category = 'Camera')
```

and:

```sql
20 > (SELECT MAX(price_million) FROM comparison_lab_products
      WHERE category = 'Camera')
```

### Exercise 11 — Reference Set Varying by Outer Row

Explain why `q.category = p.category` makes the subquery **correlated**, and why using `p.price_million > ALL (...)` **without excluding `p` itself** selects no priced product when the set includes `p`.

### Exercise 12 — Rewriting to `EXISTS`

Rewrite "product `p` is more expensive than **at least one** priced phone" using `EXISTS`. State the condition under which **`WHERE` row filtering** matches `> ANY`, and why the two boolean expressions can still differ when `NULL` appears.

<details>
<summary>Solution Hints</summary>

**Exercise 1:** `TRUE`, `FALSE`, `TRUE`, `TRUE`.

```sql
SELECT
    20 > ANY (SELECT v FROM (VALUES (12), (24)) AS s(v)) AS a,
    20 > ALL (SELECT v FROM (VALUES (12), (24)) AS s(v)) AS b,
    28 > ANY (SELECT v FROM (VALUES (12), (24)) AS s(v)) AS c,
    28 > ALL (SELECT v FROM (VALUES (12), (24)) AS s(v)) AS d;
```

**Exercise 2:** Use `< SOME` (equivalent to `< ANY`); Phone Pro at 24 is the maximum, so active products priced below 24 are selected: **1, 4, 7, 8, 9, 10**.

```sql
SELECT p.product_id, p.product_name, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active
  AND p.price_million < SOME (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
  )
ORDER BY p.product_id;
```

**Exercise 3:** `24 > ALL {12,24}` is `FALSE` because 24 is not **strictly greater than** 24; `24 >= ALL {12,24}` is `TRUE` because 24 is greater than or equal to both values.

**Exercise 4:** `24 <> ANY {12,24}` is `TRUE` because 24 differs from 12; `24 <> ALL {12,24}` is `FALSE` because 24 equals itself in the set. For "not in set," use `<> ALL`/`NOT IN` with explicit `NULL` rules, or `NOT EXISTS` with matching predicates.

**Exercise 5:** `any_result = FALSE`, `all_result = TRUE`. To require at least one Camera with a valid price, add an `EXISTS` check on the same reference set.

**Exercise 6:** `28 > 12` is `TRUE`, `28 > 24` is `TRUE`, `28 > NULL` is `UNKNOWN`; hence `> ALL` yields `UNKNOWN`, while `> ANY` yields `TRUE`.

**Exercise 7:** `NOT IN` can evaluate to `UNKNOWN` because the set contains a `NULL` price. Express "no phone price equals 20" as:

```sql
SELECT NOT EXISTS (
    SELECT 1
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone'
      AND q.price_million = 20
) AS no_phone_price_20;
-- TRUE.
```

**Exercise 8:**

```sql
SELECT p.product_id, p.product_name, p.category, p.price_million
FROM comparison_lab_products AS p
WHERE p.is_active
  AND p.price_million IS NOT NULL
  AND p.price_million >= ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = p.category
        AND q.is_active
        AND q.price_million IS NOT NULL
  )
ORDER BY p.category, p.product_id;
```

Result: **Keyboard (10)**, **Laptop Pro (2)**, **Phone Pro (5)**, **Tablet Pro (8)**.

**Exercise 9:** On a single-element set, `20 > ALL {18}` equals `20 > 18`, which is `TRUE`. When the set becomes empty, `> ALL` remains `TRUE`, whereas comparing against a single value only makes sense when that value exists.

**Exercise 10:** `> ALL` on an empty Camera set is `TRUE`; `MAX` on an empty set returns `NULL`, making `20 > NULL` evaluate to `UNKNOWN`. You cannot swap the two without accounting for empty sets.

**Exercise 11:** The subquery references `p.category` from the outer row, so the price set changes for each `p`. If the set includes `p` itself, `p.price > p.price` is `FALSE`, causing `> ALL` to fail; use `>= ALL` to allow ties at the maximum, or exclude `p` by ID if the business strictly requires comparing against others.

**Exercise 12:**

```sql
SELECT p.product_id, p.product_name
FROM comparison_lab_products AS p
WHERE p.is_active
  AND EXISTS (
      SELECT 1
      FROM comparison_lab_products AS q
      WHERE q.category = 'Phone'
        AND q.price_million IS NOT NULL
        AND p.price_million > q.price_million
  )
ORDER BY p.product_id;
```

For standard numeric comparisons, `EXISTS` is `TRUE` precisely when at least one Phone price satisfies `>`. Inside `WHERE`, the selected rows match `> ANY`; however, `EXISTS` never returns `UNKNOWN`, whereas `> ANY` can return `UNKNOWN` if the set contains `NULL`.

</details>

## 20. Common Mistakes Table

| Misconception or bad pattern | Where is it wrong? | Right approach |
|---|---|---|
| "`> ANY` means greater than all prices" | `ANY` only requires **one** comparison to be true | Use `> ALL` when you need greater than **all** |
| "`SOME` differs from `ANY`" | Both words are synonyms in quantified comparisons | Pick one consistently |
| "`<> ANY` means `NOT IN`" | Only requires differing from **one** element | `<> ALL`/`NOT IN` or `NOT EXISTS` |
| "`> ALL` on an empty set is false" | No counterexample exists; SQL returns `TRUE` | Add `EXISTS` if a reference set is mandatory |
| "Outer `NULL` always makes `ALL` return `NULL`" | `ALL(empty)` is still `TRUE` | Check empty sets and add `IS NOT NULL` as needed |
| "Inner `NULL` does not affect `> ALL`" | Can turn the result into `UNKNOWN` | Define a missing-data policy |
| "`NOT IN` ignores `NULL` in the list" | `NULL` can turn the result into `UNKNOWN` | Filter `NULL` intentionally or use `NOT EXISTS` |
| "`> ALL` always equals `> MAX`" | Differs on empty sets or with `NULL` | Only swap after handling edge cases |
| "`> ALL` selects the highest-priced record in a group" | If the set includes the record itself, `>` against itself fails | Use `>= ALL` or exclude the row itself |
| "`DISTINCT` is required for `ANY`/`ALL`" | Duplicate values do not alter quantifier logic | Add only for a specific reason |
| "Subquery `ORDER BY` decides which price `ANY` tries first" | Quantifiers do not process rows positionally | Remove redundant sorting or define the target set |
| "Correlated subqueries always physically run once per row" | Optimizers can rewrite the execution plan | Use `EXPLAIN` to inspect the actual engine |
| "Every SQL engine supports `ANY(ARRAY[...])`" | That is PostgreSQL-specific array syntax | Separate array syntax from subquery syntax |
| "The comparison subquery will always have at least one row" | Subqueries can legitimately be empty | Define empty-set semantics |

## 21. Workflow for Choosing `ANY`/`SOME`/`ALL`

Before using quantifiers in SQL, answer:

1. **What is the outer value?** Price, salary, timestamp, quantity, or ID?
2. **Where does the reference set come from?** Same category, same department, a status list, or another table?
3. **Is the condition "at least one" or "all"?** Choose `ANY`/`SOME` or `ALL` accordingly.
4. **Which operator captures the comparison?** `=`, `<>`, `>`, `>=`, `<`, `<=` have very different meanings.
5. **Can the set be empty?** Remember `ANY(empty) = FALSE`, `ALL(empty) = TRUE`; add `EXISTS` if at least one reference value is mandatory.
6. **Can `NULL` appear?** Decide whether to skip, treat as indeterminate, or flag a data error instead of letting three-valued logic surprise you.
7. **Is the subquery correlated?** If the set depends on the outer row, use clear aliases and place predicates on the right side.
8. **Is the outer row compared against itself?** For finding extrema, `>= ALL` is often better than `> ALL`.
9. **Should ties all be returned or only one row?** `>= ALL` keeps all tied maximums, while `ROW_NUMBER` with a tie-breaker picks one representative.
10. **Should you rewrite the syntax?** Consider `IN`, `NOT EXISTS`, `MIN`, or `MAX` when they express business rules more naturally, without ignoring `NULL` or empty sets.

Three patterns worth remembering:

```sql
-- 1. Higher than at least one known phone price.
WHERE p.price_million > ANY (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone' AND q.price_million IS NOT NULL
)

-- 2. Higher than all known phone prices.
WHERE p.price_million > ALL (
    SELECT q.price_million
    FROM comparison_lab_products AS q
    WHERE q.category = 'Phone' AND q.price_million IS NOT NULL
)

-- 3. Reaches the highest price in its own category, allowing ties.
WHERE p.price_million IS NOT NULL
  AND p.price_million >= ALL (
      SELECT q.price_million
      FROM comparison_lab_products AS q
      WHERE q.category = p.category
        AND q.price_million IS NOT NULL
  )
```

**`ANY`/`SOME` answers "does at least one value satisfy the comparison?" while `ALL` answers "does every value satisfy it?"** Reading them together with the comparison operator, reference set, `NULL` rules, and empty-set behavior lets you express complex subquery filters accurately, cleanly, and verifiably.
