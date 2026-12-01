# AND, OR, and NOT When Expressions Contain UNKNOWN

In SQL, a conditional expression can take **three logical values**: **TRUE**, **FALSE**, or **UNKNOWN**. The UNKNOWN value typically arises when a comparison involves **NULL**. This is **three-valued logic** (*3VL*), which differs from the two-valued logic familiar in many programming languages.

This distinction is especially important with **AND**, **OR**, and **NOT**. For instance: **TRUE OR UNKNOWN = TRUE**, **FALSE AND UNKNOWN = FALSE**, while **NOT UNKNOWN = UNKNOWN**. Misunderstanding these rules can cause queries to silently drop orders without a recorded status, misidentify records with missing information, or miscount groups.

This lesson belongs to the **NULL and Logic** chapter in the **Database SQL** module. The hands-on examples use PostgreSQL; the truth-table principles and filtering by TRUE apply broadly across SQL.

## 1. Where Does UNKNOWN Come From?

Suppose the **is_paid** column of an orders table stores payment status:

| order_id | is_paid | Meaning |
| ---: | --- | --- |
| 101 | TRUE | Confirmed paid |
| 102 | FALSE | Confirmed unpaid |
| 103 | NULL | Unknown / status not yet recorded |

**NULL does not mean FALSE.** For record 103, we cannot assert that the order is paid, nor can we assert that it is unpaid. Hence, the comparison **is_paid = TRUE** evaluates to UNKNOWN if `is_paid` is NULL.

~~~sql
SELECT
    TRUE = TRUE                   AS value_true,
    FALSE = TRUE                  AS value_false,
    NULL::BOOLEAN = TRUE          AS value_unknown,
    NOT (NULL::BOOLEAN = TRUE)    AS still_unknown;
~~~

The last two columns produce SQL NULL, representing UNKNOWN in PostgreSQL's BOOLEAN type. **UNKNOWN is the logical value of an expression; NULL is the marker of a missing data value**. They are closely related, yet the logical value UNKNOWN should not be confused with the text string `'UNKNOWN'` stored by an application.

Common comparison operators such as **=**, **<>**, **<**, **>**, **<=**, and **>=** return UNKNOWN if either operand is NULL:

~~~sql
SELECT
    NULL::INTEGER = 5             AS equal_five,
    NULL::INTEGER <> 5            AS not_equal_five,
    NULL::INTEGER > 5             AS greater_than_five,
    NULL::INTEGER = NULL::INTEGER AS equal_nulls;
~~~

All of these yield UNKNOWN. In particular, **NULL = NULL** is not TRUE in standard comparisons: two unknown values are not automatically considered equal.

To test for the presence or absence of data, use **IS NULL** and **IS NOT NULL**:

~~~sql
SELECT
    NULL::INTEGER IS NULL     AS is_missing,
    NULL::INTEGER IS NOT NULL AS is_present;
~~~

The results are **TRUE** and **FALSE**, respectively. **IS NULL** is a deterministic predicate, unlike **= NULL**.

## 2. Truth Table for AND

Notation: **T** = TRUE, **F** = FALSE, **U** = UNKNOWN.

| A | B | A AND B | Explanation |
| --- | --- | --- | --- |
| T | T | **T** | Both are true |
| T | F | **F** | Side B is false |
| T | U | **U** | Side B is unknown |
| F | T | **F** | Side A is false |
| F | F | **F** | Both sides are false |
| F | U | **F** | Side A is false, so the result is definitely false |
| U | T | **U** | Side A is unknown |
| U | F | **F** | Side B is false, so the result is definitely false |
| U | U | **U** | Both are unknown |

**Rule:** In AND, **FALSE dominates UNKNOWN**. When one side is false, the entire AND condition is false even if the other side is unknown. If neither side is FALSE but UNKNOWN is present, the result is UNKNOWN. Only when both are TRUE is AND equal to TRUE.

~~~sql
SELECT
    TRUE  AND NULL::BOOLEAN AS true_and_unknown,
    FALSE AND NULL::BOOLEAN AS false_and_unknown,
    TRUE  AND TRUE          AS true_and_true;
~~~

The three results are **UNKNOWN**, **FALSE**, and **TRUE**, respectively.

Business example: "Customer is at least 18 years old **and** verified." If the known age is 15, the result is **FALSE** even if verification status is unknown. If the known age is 21 but verification status is unknown, the whole condition is **UNKNOWN**.

## 3. Truth Table for OR

| A | B | A OR B | Explanation |
| --- | --- | --- | --- |
| T | T | **T** | At least one side is true |
| T | F | **T** | Side A is true |
| T | U | **T** | Side A is true, so the result is definitely true |
| F | T | **T** | Side B is true |
| F | F | **F** | Both sides are false |
| F | U | **U** | Side B is unknown |
| U | T | **T** | Side B is true, so the result is definitely true |
| U | F | **U** | Side A is unknown |
| U | U | **U** | Both are unknown |

**Rule:** In OR, **TRUE dominates UNKNOWN**. When one side is definitely true, the entire OR is true. If neither side is TRUE but UNKNOWN is present, the result is UNKNOWN. OR is FALSE only when both sides are FALSE.

~~~sql
SELECT
    TRUE  OR NULL::BOOLEAN AS true_or_unknown,
    FALSE OR NULL::BOOLEAN AS false_or_unknown,
    FALSE OR FALSE         AS false_or_false;
~~~

The three results are **TRUE**, **UNKNOWN**, and **FALSE**, respectively.

Business example: "Order is paid **or** order value exceeds 100,000 VND." If payment status is unknown while the value is 200,000 VND, the entire OR is **TRUE** because the second side is already true.

## 4. Truth Table for NOT

| A | NOT A |
| --- | --- |
| T | **F** |
| F | **T** |
| U | **U** |

**NOT flips TRUE to FALSE and FALSE to TRUE, but does not turn what is unknown into something known.**

~~~sql
SELECT
    NOT TRUE          AS not_true,
    NOT FALSE         AS not_false,
    NOT NULL::BOOLEAN AS not_unknown;
~~~

The results are **FALSE**, **TRUE**, and **UNKNOWN**, respectively.

**You cannot infer that a row not selected by condition A will definitely be selected by NOT A.** A row where A = UNKNOWN is selected by neither A nor NOT A when used alone in WHERE.

### Remember the Three Special Cases

| Expression | Result |
| --- | --- |
| **FALSE AND UNKNOWN** | **FALSE** |
| **TRUE OR UNKNOWN** | **TRUE** |
| **NOT UNKNOWN** | **UNKNOWN** |

The claim "whenever an expression contains NULL, the result is always NULL" is **false** for the first two combinations.

## 5. Preparing an Independent Practice Table

The following examples use a **PostgreSQL temporary table** so they do not affect data from other lessons. The temporary table exists for the current connection session.

~~~sql
CREATE TEMP TABLE logic3_orders (
    order_id        INTEGER PRIMARY KEY,
    total_vnd       INTEGER NOT NULL,
    is_paid         BOOLEAN,
    shipped_at      DATE,
    customer_region TEXT,
    coupon_code     TEXT
);

INSERT INTO logic3_orders
    (order_id, total_vnd, is_paid, shipped_at, customer_region, coupon_code)
VALUES
    (101, 120000, TRUE,  '2026-05-03', 'HN',  'SAVE10'),
    (102,  80000, FALSE, NULL,         'HCM', NULL),
    (103, 150000, NULL,  NULL,         'HN',  NULL),
    (104,  50000, TRUE,  NULL,         NULL,  'FIRST'),
    (105,  90000, TRUE,  '2026-05-06', 'HCM', NULL),
    (106, 200000, NULL,  '2026-05-07', NULL,  'VIP'),
    (107, 110000, TRUE,  NULL,         'HCM', NULL),
    (108,  70000, FALSE, NULL,         'HN',  'LOW');
~~~

Orders **103 and 106** have **is_paid = NULL**; orders **104 and 106** have **customer_region = NULL**. This lets us clearly observe examples of UNKNOWN.

> If you re-run the table creation command in the same session, the table name already exists. Open a new session or explicitly drop **only the temporary table logic3_orders** before recreating it. There is no need to delete real business tables.

## 6. Analyzing AND, OR, NOT Directly on the Data

Suppose condition A is **is_paid** and condition B is **total_vnd >= 100000**. Run:

~~~sql
SELECT
    order_id,
    is_paid,
    total_vnd,
    is_paid AND (total_vnd >= 100000) AS paid_and_large,
    is_paid OR  (total_vnd >= 100000) AS paid_or_large,
    NOT is_paid                        AS not_paid
FROM logic3_orders
ORDER BY order_id;
~~~

Logical results (U indicates BOOLEAN NULL):

| order_id | is_paid (A) | total_vnd >= 100000 (B) | A AND B | A OR B | NOT A |
| ---: | --- | --- | --- | --- | --- |
| 101 | T | T | **T** | **T** | F |
| 102 | F | F | F | F | **T** |
| 103 | U | T | U | **T** | U |
| 104 | T | F | F | **T** | F |
| 105 | T | F | F | **T** | F |
| 106 | U | T | U | **T** | U |
| 107 | T | T | **T** | **T** | F |
| 108 | F | F | F | F | **T** |

**Orders 103 and 106** illustrate the key difference: **UNKNOWN AND TRUE = UNKNOWN**, whereas **UNKNOWN OR TRUE = TRUE**. Although payment status is unknown, we know for sure both orders have high value.

### 6.1. AND in WHERE

~~~sql
SELECT order_id, total_vnd, is_paid
FROM logic3_orders
WHERE is_paid AND total_vnd >= 100000
ORDER BY order_id;
~~~

Returns only orders **101 and 107**. Orders 103 and 106 are excluded because the condition evaluates to UNKNOWN, not because the system confirmed they are unpaid.

### 6.2. OR in WHERE

~~~sql
SELECT order_id, total_vnd, is_paid
FROM logic3_orders
WHERE is_paid OR total_vnd >= 100000
ORDER BY order_id;
~~~

Returns **101, 103, 104, 105, 106, 107**. For 103 and 106, the total-amount side is TRUE, so the entire OR is TRUE.

### 6.3. NOT in WHERE

~~~sql
SELECT order_id, is_paid
FROM logic3_orders
WHERE NOT is_paid
ORDER BY order_id;
~~~

Returns only **102 and 108**. Orders 103 and 106 evaluate to NOT UNKNOWN = UNKNOWN, so they are not selected.

If the requirement is **"retrieve both orders confirmed unpaid and orders with unknown payment status"**, use:

~~~sql
SELECT order_id, is_paid
FROM logic3_orders
WHERE is_paid = FALSE OR is_paid IS NULL
ORDER BY order_id;
~~~

Result: **102, 103, 106, 108**. In PostgreSQL, the condition above can be written concisely as:

~~~sql
WHERE is_paid IS NOT TRUE
~~~

This is a **business semantics** choice: *confirmed FALSE* differs from *not confirmed TRUE*.

## 7. WHERE Keeps Only TRUE: Both FALSE and UNKNOWN Are Excluded

The central rule of the **WHERE** filter is to keep only rows where the condition evaluates to **TRUE**. Both **FALSE** and **UNKNOWN** cause a row to be excluded.

| Result of the WHERE Expression | Is the Row Selected? |
| --- | --- |
| TRUE | **Yes** |
| FALSE | No |
| UNKNOWN | No |

Therefore:

~~~sql
SELECT order_id
FROM logic3_orders
WHERE NOT (is_paid AND total_vnd >= 100000)
ORDER BY order_id;
~~~

returns **102, 104, 105, 108**. NOT of the whole expression is TRUE only if the original expression is FALSE. Orders **103 and 106** are still excluded because the original expression is UNKNOWN.

To receive both **FALSE and UNKNOWN** from the original expression, ask for it explicitly:

~~~sql
SELECT order_id
FROM logic3_orders
WHERE (is_paid AND total_vnd >= 100000) IS NOT TRUE
ORDER BY order_id;
~~~

Result: **102, 103, 104, 105, 106, 108**.

**Common confusion:** "does not satisfy WHERE A" is not identical to "satisfies WHERE NOT A". The case where A = UNKNOWN passes through neither filter.

## 8. IS TRUE, IS FALSE, IS UNKNOWN to Distinguish All Three States

Truth-value tests on BOOLEAN expressions let you identify outcomes explicitly, including UNKNOWN:

| A | A IS TRUE | A IS FALSE | A IS UNKNOWN | A IS NOT TRUE |
| --- | --- | --- | --- | --- |
| TRUE | TRUE | FALSE | FALSE | FALSE |
| FALSE | FALSE | TRUE | FALSE | TRUE |
| UNKNOWN | FALSE | FALSE | TRUE | TRUE |

The predicates **IS TRUE**, **IS FALSE**, **IS UNKNOWN**, **IS NOT TRUE**, **IS NOT FALSE**, and **IS NOT UNKNOWN** return TRUE or FALSE. Do not confuse **NOT A** with **A IS FALSE**: if A = UNKNOWN, then NOT A = UNKNOWN, whereas A IS FALSE = FALSE.

~~~sql
SELECT
    order_id,
    (is_paid AND total_vnd >= 100000) IS TRUE    AS exactly_true,
    (is_paid AND total_vnd >= 100000) IS FALSE   AS exactly_false,
    (is_paid AND total_vnd >= 100000) IS UNKNOWN AS unknown_result
FROM logic3_orders
ORDER BY order_id;
~~~

For example, on order **103**, `exactly_true = FALSE`, `exactly_false = FALSE`, `unknown_result = TRUE`. On order **102**, the three results are FALSE, TRUE, FALSE, respectively.

When A is a BOOLEAN expression, **A IS UNKNOWN** also detects the **A IS NULL** case. However, **IS UNKNOWN** is intended for truth-valued expressions; to check whether a text or numeric column is missing data, use **IS NULL**.

## 9. Precedence: NOT, Then AND, Then OR

In standard logical expressions, the precedence order is:

1. **NOT** is applied first.
2. **AND** is applied next.
3. **OR** is applied last.

Example:

~~~sql
WHERE NOT is_paid OR total_vnd >= 100000
~~~

is interpreted as:

~~~sql
WHERE (NOT is_paid) OR (total_vnd >= 100000)
~~~

Similarly:

~~~sql
WHERE is_paid OR total_vnd >= 100000 AND customer_region = 'HN'
~~~

is interpreted as:

~~~sql
WHERE is_paid OR (
    (total_vnd >= 100000) AND (customer_region = 'HN')
)
~~~

Parenthesizing differently can change which rows are returned, especially when `customer_region` is NULL.

~~~sql
SELECT
    TRUE OR FALSE AND FALSE   AS without_parentheses,
    (TRUE OR FALSE) AND FALSE AS with_parentheses;
~~~

The two results are **TRUE** and **FALSE**. Add parentheses in complex business conditions to reduce the risk of misinterpretation, even when you already know the precedence rules.

### Precedence Does Not Mean Execution Order

SQL does not guarantee that the DBMS always evaluates the left side of AND/OR before the right side like *short-circuit* evaluation in some programming languages. The query optimizer may rewrite execution order when semantically valid.

Therefore, do not rely on the following condition as a guaranteed safeguard against division by zero:

~~~sql
-- Do not rely on the left side to prevent errors on the right side.
WHERE denominator <> 0
  AND numerator / denominator > 10
~~~

In PostgreSQL, you can write an expression that handles a zero denominator explicitly:

~~~sql
WHERE numerator / NULLIF(denominator, 0) > 10
~~~

**NULLIF(denominator, 0)** yields NULL when the denominator is 0; division then produces NULL, comparison produces UNKNOWN, and WHERE excludes the corresponding row.

## 10. De Morgan's Laws and Negation Pitfalls

Both De Morgan's laws still hold under three-valued logic:

\[
\mathrm{NOT}(A\ \mathrm{AND}\ B)
\equiv
(\mathrm{NOT}\ A)\ \mathrm{OR}\ (\mathrm{NOT}\ B)
\]

\[
\mathrm{NOT}(A\ \mathrm{OR}\ B)
\equiv
(\mathrm{NOT}\ A)\ \mathrm{AND}\ (\mathrm{NOT}\ B)
\]

Both sides of each identity produce the same result across **all three** cases: TRUE, FALSE, and UNKNOWN.

~~~sql
SELECT
    order_id,
    NOT (is_paid AND total_vnd >= 100000) AS form_a,
    (NOT is_paid) OR NOT (total_vnd >= 100000) AS form_b
FROM logic3_orders
ORDER BY order_id;
~~~

The two columns `form_a` and `form_b` always hold the same value, even on rows where `is_paid` is NULL.

However, two rules from two-valued logic **no longer always hold**:

- **A OR NOT A** is not always TRUE. When A = UNKNOWN, the expression evaluates to UNKNOWN.
- **A AND NOT A** is not always FALSE. When A = UNKNOWN, the expression evaluates to UNKNOWN.

~~~sql
SELECT
    NULL::BOOLEAN OR  NOT NULL::BOOLEAN AS unknown_or_not_unknown,
    NULL::BOOLEAN AND NOT NULL::BOOLEAN AS unknown_and_not_unknown;
~~~

Both columns produce UNKNOWN. This is why **NOT (x = 5)** cannot be used to retrieve all rows where x differs from 5 **including NULL**.

## 11. Negating Comparisons When a Column Contains NULL

### 11.1. Not Equal to 'HN' Does Not Automatically Include Unknown Regions

~~~sql
SELECT order_id, customer_region
FROM logic3_orders
WHERE customer_region <> 'HN'
ORDER BY order_id;
~~~

The result includes **102, 105, 107** (`region = 'HCM'`). Orders **104 and 106**, which have NULL `customer_region`, are excluded because `NULL <> 'HN'` evaluates to UNKNOWN.

If the business requirement is **"different from HN or missing region information"**, use:

~~~sql
SELECT order_id, customer_region
FROM logic3_orders
WHERE customer_region <> 'HN'
   OR customer_region IS NULL
ORDER BY order_id;
~~~

The result includes **102, 104, 105, 106, 107**.

### 11.2. Null-Handling Comparisons with IS DISTINCT FROM

PostgreSQL supports **IS DISTINCT FROM** and **IS NOT DISTINCT FROM**. They return TRUE/FALSE even when operands are NULL:

~~~sql
SELECT
    NULL::TEXT IS DISTINCT FROM 'HN'              AS null_differs_from_hn,
    NULL::TEXT IS DISTINCT FROM NULL::TEXT        AS two_nulls_differ,
    NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT    AS two_nulls_not_distinct;
~~~

The results are **TRUE, FALSE, TRUE**, respectively. Thus, the condition:

~~~sql
WHERE customer_region IS DISTINCT FROM 'HN'
~~~

selects regions other than `'HN'` as well as NULL regions. This syntax expresses a **null-aware comparison rule**, not an assertion that two unknown values actually represent the same region.

### 11.3. COALESCE Replaces NULL by Convention

~~~sql
SELECT order_id
FROM logic3_orders
WHERE NOT COALESCE(is_paid, FALSE)
ORDER BY order_id;
~~~

Result: **102, 103, 106, 108**. **COALESCE(is_paid, FALSE)** intentionally adopts the convention that NULL status is treated as FALSE; NOT then turns it into TRUE.

Whether this convention is appropriate depends on the business domain. For reports that must separate **"unpaid"** from **"unknown"**, replacing NULL with FALSE can lose important information.

## 12. WHERE, HAVING, JOIN ON, CASE WHEN, and CHECK with UNKNOWN

Not every place where a conditional expression is used reacts the same way to UNKNOWN:

| Location | Behavior When Condition Is UNKNOWN |
| --- | --- |
| **WHERE** | Row is not kept; only TRUE is kept |
| **HAVING** | Group is not kept; only TRUE is kept |
| **JOIN ... ON** | Row pair is not considered a match; only TRUE creates a match |
| **CASE WHEN** | Does not enter that WHEN branch; evaluates next WHEN or ELSE |
| **CHECK** constraint | Does not violate CHECK; only FALSE is rejected |

### 12.1. HAVING Filters Groups

~~~sql
SELECT
    customer_region,
    COUNT(*) AS order_count
FROM logic3_orders
GROUP BY customer_region
HAVING COUNT(*) >= 2
ORDER BY customer_region NULLS LAST;
~~~

HAVING follows WHERE's rule of "only TRUE is kept", except it operates on groups produced by GROUP BY. A group whose HAVING expression returns UNKNOWN will not appear.

### 12.2. JOIN ON Does Not Treat NULL = NULL as TRUE

~~~sql
WITH region_fees(region, fee_vnd) AS (
    VALUES
        ('HN'::TEXT, 15000),
        ('HCM'::TEXT, 20000),
        (NULL::TEXT, 0)
)
SELECT
    o.order_id,
    o.customer_region,
    f.region AS matched_region,
    f.fee_vnd
FROM logic3_orders AS o
LEFT JOIN region_fees AS f
    ON o.customer_region = f.region
ORDER BY o.order_id;
~~~

Orders **104 and 106** have NULL `customer_region`. Even though `region_fees` also has a row with NULL `region`, the comparison **NULL = NULL** remains UNKNOWN and creates no match. Because **LEFT JOIN** is used, the orders still appear, with columns from the fee table set to NULL.

If a business rule **intentionally treats two NULLs as corresponding**, PostgreSQL allows **ON o.customer_region IS NOT DISTINCT FROM f.region**. Apply this only when the relationship between two NULLs is explicitly defined; missing region data is normally not an actual region.

### 12.3. CASE WHEN Selects Only a Branch with TRUE

~~~sql
SELECT
    order_id,
    CASE
        WHEN is_paid AND total_vnd >= 100000 THEN 'Paid - large order'
        WHEN is_paid IS NULL THEN 'Payment unknown'
        WHEN is_paid IS FALSE THEN 'Unpaid'
        ELSE 'Other status'
    END AS payment_label
FROM logic3_orders
ORDER BY order_id;
~~~

Orders **103 and 106** do not enter the first branch because the AND condition is UNKNOWN; they fall into the **is_paid IS NULL** branch. If no WHEN branch matches, SQL chooses ELSE, or returns NULL if there is no ELSE.

### 12.4. CHECK Accepts UNKNOWN

A surprising point: unlike WHERE, a **CHECK** constraint rejects a row only when the condition is **FALSE**. Both TRUE and UNKNOWN satisfy CHECK.

~~~sql
CREATE TEMP TABLE logic3_scores (
    score INTEGER CHECK (score >= 0)
);

INSERT INTO logic3_scores(score)
VALUES (10), (NULL);
~~~

Both rows are accepted, because for NULL, **score >= 0** is UNKNOWN. To forbid NULL, you must also add **NOT NULL**:

~~~sql
CREATE TEMP TABLE logic3_required_scores (
    score INTEGER NOT NULL CHECK (score >= 0)
);
~~~

CHECK controls the **value domain**; NOT NULL enforces **presence of data**. The two constraints complement each other.

## 13. The NOT IN Trap When a List Contains NULL

A classic example of UNKNOWN:

~~~sql
SELECT
    99 NOT IN (10, 20, NULL::INTEGER) AS ninety_nine_not_in,
    10 NOT IN (10, 20, NULL::INTEGER) AS ten_not_in;
~~~

Result:

| Expression | Result |
| --- | --- |
| 99 NOT IN (10, 20, NULL) | **UNKNOWN** |
| 10 NOT IN (10, 20, NULL) | **FALSE** |

Think of the first expression as an AND:

~~~sql
99 <> 10 AND 99 <> 20 AND 99 <> NULL
~~~

The first two comparisons are TRUE and the last is UNKNOWN, so the whole expression is UNKNOWN. If placed in WHERE, row 99 is also dropped even though it equals neither 10 nor 20.

**IN** similarly produces UNKNOWN when no element matches and the list contains NULL. Conversely, **10 IN (10, NULL)** is TRUE because one equality match is TRUE.

If a forbidden-ID set contains NULL yet the requirement is "ID does not match any valid forbidden ID", you can filter NULL out of the right-hand list:

~~~sql
SELECT order_id
FROM logic3_orders
WHERE order_id NOT IN (
    SELECT blocked_id
    FROM (VALUES (101), (103), (NULL::INTEGER)) AS blocked(blocked_id)
    WHERE blocked_id IS NOT NULL
)
ORDER BY order_id;
~~~

Or express the requirement with **NOT EXISTS**:

~~~sql
WITH blocked(blocked_id) AS (
    VALUES (101), (103), (NULL::INTEGER)
)
SELECT o.order_id
FROM logic3_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked AS b
    WHERE b.blocked_id = o.order_id
)
ORDER BY o.order_id;
~~~

**EXISTS** checks whether at least one row satisfies the subquery condition and returns TRUE/FALSE; **NOT EXISTS** negates that result. A stray NULL row in the inner table does not turn NOT EXISTS into UNKNOWN. If the outer ID itself can be NULL, decide separately whether to keep or drop rows lacking an ID, because comparing against NULL never forms a match.

## 14. Counting TRUE, FALSE, and UNKNOWN Separately

One way to audit data health is to count rows for each logical outcome of the same condition. For the expression **is_paid AND total_vnd >= 100000**:

~~~sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (
        WHERE (is_paid AND total_vnd >= 100000) IS TRUE
    ) AS condition_true,
    COUNT(*) FILTER (
        WHERE (is_paid AND total_vnd >= 100000) IS FALSE
    ) AS condition_false,
    COUNT(*) FILTER (
        WHERE (is_paid AND total_vnd >= 100000) IS UNKNOWN
    ) AS condition_unknown
FROM logic3_orders;
~~~

Expected result:

| all_orders | condition_true | condition_false | condition_unknown |
| ---: | ---: | ---: | ---: |
| 8 | 2 | 4 | 2 |

Two rows (**101, 107**) are TRUE; four rows (**102, 104, 105, 108**) are FALSE; two rows (**103, 106**) are UNKNOWN. Total: **2 + 4 + 2 = 8**.

If the DBMS does not support the **FILTER** syntax, you can use **SUM(CASE ...)**:

~~~sql
SELECT
    SUM(CASE
        WHEN (is_paid AND total_vnd >= 100000) IS TRUE THEN 1 ELSE 0
    END) AS true_count,
    SUM(CASE
        WHEN (is_paid AND total_vnd >= 100000) IS FALSE THEN 1 ELSE 0
    END) AS false_count,
    SUM(CASE
        WHEN (is_paid AND total_vnd >= 100000) IS UNKNOWN THEN 1 ELSE 0
    END) AS unknown_count
FROM logic3_orders;
~~~

This breakdown is helpful for data quality checks: unknown payment statuses become clearly visible instead of being silently lumped into the FALSE group.

## 15. Common Mistakes and How to Handle Them

| Misconception or Pattern | Consequence | Proper Understanding or Fix |
| --- | --- | --- |
| "NULL is just FALSE." | Equates missing data with negation | NULL normally leads to UNKNOWN in comparisons; FALSE and UNKNOWN differ |
| **column = NULL** | Yields UNKNOWN, fails to find NULL rows | Use **column IS NULL** |
| **column <> NULL** | Yields UNKNOWN, fails to find non-NULL rows | Use **column IS NOT NULL** |
| "AND with UNKNOWN always gives UNKNOWN." | Mispredicts FALSE AND UNKNOWN | Remember FALSE AND UNKNOWN = FALSE |
| "OR with UNKNOWN always gives UNKNOWN." | Mispredicts TRUE OR UNKNOWN | Remember TRUE OR UNKNOWN = TRUE |
| "NOT UNKNOWN = TRUE." | Mispredicts negation | NOT UNKNOWN remains UNKNOWN |
| "WHERE NOT A gets all rows not matching A." | Misses rows where A = UNKNOWN | Consider **A IS NOT TRUE** if you want both FALSE and UNKNOWN |
| Using **NOT IN** with a list containing NULL | Even non-matching rows are excluded | Consider **NOT EXISTS**, or filter NULLs per business rules |
| Habitually writing **COALESCE(flag, FALSE)** | Erases the difference between FALSE and UNKNOWN | Only substitute NULL when backed by a business rule |
| Omitting parentheses when mixing AND and OR | Easy to misread precedence | Use parentheses in compound conditions |
| Thinking CHECK (x > 0) forbids NULL | CHECK accepts UNKNOWN | Add **NOT NULL** if x is required |
| Relying on "AND stops immediately when left side is false" | Can error due to SQL optimization | Write safe expressions independent of evaluation order |

## 16. Practice Exercises

Using the **logic3_orders** table and the truth tables above:

1. Predict before running: **TRUE AND NULL::BOOLEAN**, **FALSE AND NULL::BOOLEAN**, **TRUE OR NULL::BOOLEAN**, **FALSE OR NULL::BOOLEAN**, and **NOT NULL::BOOLEAN**.
2. Filter orders that are **paid and worth at least 100,000 VND**. Why are orders 103 and 106 absent from the result?
3. Filter orders that are **paid or worth at least 100,000 VND**. Compare the row count with Exercise 2.
4. Write two queries: one retrieving only orders **confirmed unpaid**, and the other retrieving **both unpaid orders and orders with unknown payment status**.
5. Compare **WHERE NOT (is_paid AND total_vnd >= 100000)** with **WHERE (is_paid AND total_vnd >= 100000) IS NOT TRUE**. Explain the difference.
6. Find orders where **customer_region differs from 'HN'**, then adjust the condition to also include orders missing region information.
7. Write a condition combining **NOT**, **AND**, and **OR**. Add parentheses to express the business intent clearly; try changing the parentheses and observe the result.
8. Separately count orders where **is_paid AND total_vnd >= 100000** evaluates to TRUE, FALSE, and UNKNOWN.
9. Predict what **105 NOT IN (101, 103, NULL)** evaluates to. Use **NOT EXISTS** to rewrite "order ID is not in the forbidden list".
10. Create a temporary table with **CHECK (discount >= 0)** and try inserting `discount = NULL`. Recreate it with **NOT NULL** and explain the difference.

### Quick Self-Check

**Question 1:** A = UNKNOWN, B = FALSE. What is **NOT (A OR B)**?

**Answer:** A OR B = UNKNOWN, so NOT (A OR B) = **UNKNOWN**.

**Question 2:** A = UNKNOWN, B = TRUE. What are **A AND B** and **A OR B**?

**Answer:** A AND B = **UNKNOWN**; A OR B = **TRUE**.

**Question 3:** Is a row with `is_paid = NULL` selected by **WHERE NOT is_paid**?

**Answer:** **No**. NOT UNKNOWN is UNKNOWN, whereas WHERE only selects TRUE.

**Question 4:** Why is **FALSE AND UNKNOWN = FALSE**, while **FALSE OR UNKNOWN = UNKNOWN**?

**Answer:** AND only needs one false operand to be definitely false; OR cannot confirm falsehood while the remaining operand is still undetermined.

## 17. Key Takeaways to Apply

**UNKNOWN is SQL's third logical value**, usually produced by comparisons involving NULL. In compound expressions, **FALSE dominates UNKNOWN in AND**, **TRUE dominates UNKNOWN in OR**, and **NOT preserves UNKNOWN**. WHERE/HAVING conditions keep only TRUE; ON matches pairs only when TRUE; CHECK rejects only FALSE.

When designing queries, explicitly decide whether unknown data should appear in the output. Choose **AND**, **OR**, **NOT**, **IS NULL**, **IS [NOT] TRUE**, **IS UNKNOWN**, **IS DISTINCT FROM**, or **COALESCE** based on business meaning rather than implicitly treating NULL as FALSE.
