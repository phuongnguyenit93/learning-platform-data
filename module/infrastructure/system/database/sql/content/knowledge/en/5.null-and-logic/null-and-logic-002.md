# Three-Valued Logic TRUE, FALSE, and UNKNOWN in SQL

> **Topic:** Database SQL → NULL and Logic  
> **Focus:** In SQL, conditions do not only evaluate to true (**TRUE**) and false (**FALSE**). When data contains **NULL**, many expressions evaluate to **UNKNOWN**. Understanding this third state helps you write accurate WHERE, JOIN, HAVING, CHECK, NOT IN clauses, and queries that handle missing data.

## 1. Lesson Objectives

After studying this lesson, you will be able to:

- Explain why SQL uses **three-valued logic** (abbreviated **3VL**).
- Distinguish the data value **NULL** from the logical result **UNKNOWN**, as well as from **FALSE**, the number **0**, and the empty string **''**.
- Accurately evaluate the truth tables for **NOT**, **AND**, and **OR** when UNKNOWN is involved.
- Predict which rows are kept in **WHERE**, **HAVING**, and **JOIN ... ON** conditions; understand why **CHECK** handles UNKNOWN differently from WHERE.
- Avoid common pitfalls with **= NULL**, **<>**, **NOT IN**, string comparisons, negated conditions, and data aggregations.
- Intentionally handle NULL using **IS NULL**, **IS NOT NULL**, **COALESCE**, **CASE**, **NOT EXISTS**, or null-safe comparison operators where supported by the DBMS.
- Distinguish standard SQL semantics from implementation differences across PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite.

## 2. The Problem Stemming from Missing Data Values

Consider a customer table:

| ma_khach_hang | ten_khach_hang | email | tuoi |
|---:|---|---|---:|
| 1 | An | an@example.com | 25 |
| 2 | Bình | NULL | 17 |
| 3 | Chi | chi@example.com | NULL |
| 4 | Dũng | NULL | 32 |
| 5 | Em | em@example.com | NULL |

Assume **ma_khach_hang** is the primary key, and **email** and **tuoi** allow NULL.

In an application, a NULL email might occur because the customer has not provided an email; a NULL age might occur because the customer did not enter a birth date. SQL uses **NULL** to represent the **absence of a data value** in a column or expression. The business reason behind the absence might be "unknown", "not entered", "not applicable", or "hidden"; a NULL value by itself **does not indicate** which reason applies.

Now ask: "Is Chi 18 years old or older?"

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE tuoi >= 18;
~~~

For **An**, the expression **25 >= 18** is TRUE. For **Bình**, **17 >= 18** is FALSE. For **Chi**, the age is NULL, so it is impossible to confirm whether the condition is true or false using that comparison alone. The logical result of **NULL >= 18** is **UNKNOWN**.

This is where SQL differs from the two-valued logic commonly found in programming:

- **TRUE**: the condition is determined to be true.
- **FALSE**: the condition is determined to be false.
- **UNKNOWN**: it cannot be determined whether the condition is true or false under the current operation because required information is missing.

**UNKNOWN is the state of a condition's result; NULL is the marker for the absence of a value in data.** The two concepts are closely related but are not the same kind of entity. In SQL, an UNKNOWN conditional expression typically corresponds to a logical NULL value in systems with a BOOLEAN type; the character string **'UNKNOWN'** should not be confused with the logical state UNKNOWN itself.

### 2.1. NULL Is Not Zero, FALSE, or an Empty String

| Representation | Meaning |
|---|---|
| **0** | A specific number equal to zero |
| **FALSE** | A condition determined to be false |
| **''** | A character string of length 0 in DBMSs that distinguish empty strings from NULL |
| **NULL** | No data value present at that position |
| **UNKNOWN** | A logical result not determined to be TRUE or FALSE |

For example, a customer with age **0** (even if invalid in business terms) is different from a customer with age **NULL**. When reporting ages, arbitrarily converting NULL to 0 can distort statistics.

**Dialect note:** Oracle Database traditionally treats zero-length character strings as NULL in many contexts; many other DBMSs distinguish the two values. Therefore, testing empty strings and NULL on the exact DBMS in use is necessary.

## 3. Why Does Using the Equals Sign with NULL Not Work as Expected?

In SQL, standard comparison operators such as **=**, **<>**, **<**, **>**, **<=**, and **>=** produce UNKNOWN if either operand is NULL.

| Expression | Logical Result |
|---|---|
| **25 = 25** | TRUE |
| **25 = 17** | FALSE |
| **25 <> 17** | TRUE |
| **NULL = 25** | UNKNOWN |
| **NULL <> 25** | UNKNOWN |
| **NULL = NULL** | UNKNOWN |
| **NULL <> NULL** | UNKNOWN |
| **NULL > 0** | UNKNOWN |
| **0 * NULL = 0** | UNKNOWN, because multiplying by NULL normally yields NULL |

**NULL = NULL does not return TRUE**. Even though both positions lack values, SQL does not infer that they hold the same known value. A row missing two values is not proof that the two actual values are equal.

Therefore, the following query fails to find customers with a NULL email:

~~~sql
-- Wrong intent: email = NULL evaluates to UNKNOWN, not TRUE.
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE email = NULL;
~~~

The right way:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE email IS NULL;
~~~

Based on the sample table, the result includes **Bình (2)** and **Dũng (4)**.

Conversely, to find people who have an email:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE email IS NOT NULL;
~~~

The result includes **An (1)**, **Chi (3)**, and **Em (5)**.

**IS NULL** and **IS NOT NULL** are specialized predicates for testing NULL status and return TRUE/FALSE. They are not equality comparisons in the usual sense.

## 4. Truth Tables of Three-Valued Logic

In two-valued logic, every condition is only TRUE or FALSE. In SQL's 3VL, a condition can also be UNKNOWN.

Shorthand notation used in the tables:

- **T** = TRUE.
- **F** = FALSE.
- **U** = UNKNOWN.

The tables below show SQL logical semantics for **NOT**, **AND**, and **OR**.

### 4.1. NOT — Negating a Condition

| P | NOT P |
|---|---|
| T | F |
| F | T |
| U | U |

If it is unknown whether **P** is true or false, negating it does not create new information either.

Example:

~~~sql
-- With tuoi = NULL:
tuoi >= 18         -- UNKNOWN
NOT (tuoi >= 18)   -- UNKNOWN
~~~

This is why **NOT (tuoi >= 18)** does not mean "include everyone not confirmed to be 18 or older". People whose age is unknown are still not selected by that NOT condition.

### 4.2. AND — Both Conditions Must Be True

| P | Q | P AND Q |
|---|---|---|
| T | T | T |
| T | F | F |
| T | U | U |
| F | T | F |
| F | F | F |
| F | U | F |
| U | T | U |
| U | F | F |
| U | U | U |

How to reason about it:

- If **at least one side is definitely FALSE**, the entire **AND** is FALSE.
- If **both sides are TRUE**, the result is TRUE.
- In all remaining cases, UNKNOWN is present so the result is UNKNOWN.

Example:

~~~text
(tuoi >= 18) AND (ten_khach_hang = 'Chi')
   UNKNOWN     AND          TRUE           = UNKNOWN

(tuoi >= 18) AND (ma_khach_hang = -1)
   UNKNOWN     AND          FALSE          = FALSE
~~~

Even when age is unknown, the condition "customer ID equals -1" is definitely false for a row with ID 3; the entire AND expression becomes FALSE.

### 4.3. OR — Only One Condition Needs to Be True

| P | Q | P OR Q |
|---|---|---|
| T | T | T |
| T | F | T |
| T | U | T |
| F | T | T |
| F | F | F |
| F | U | U |
| U | T | T |
| U | F | U |
| U | U | U |

How to reason about it:

- If **at least one side is definitely TRUE**, the entire **OR** is TRUE.
- If **both sides are FALSE**, the result is FALSE.
- All remaining cases involving UNKNOWN yield UNKNOWN.

Example:

~~~text
(tuoi >= 18) OR (ma_khach_hang = 3)
   UNKNOWN    OR          TRUE            = TRUE

(tuoi >= 18) OR (ma_khach_hang = -1)
   UNKNOWN    OR          FALSE           = UNKNOWN
~~~

### 4.4. Quick Reference Table

| Operator | Key Rule to Remember |
|---|---|
| **NOT UNKNOWN** | UNKNOWN |
| **FALSE AND UNKNOWN** | FALSE |
| **TRUE AND UNKNOWN** | UNKNOWN |
| **TRUE OR UNKNOWN** | TRUE |
| **FALSE OR UNKNOWN** | UNKNOWN |
| **UNKNOWN AND UNKNOWN** | UNKNOWN |
| **UNKNOWN OR UNKNOWN** | UNKNOWN |

**Important:** Truth tables describe **logical results**, not a guarantee that the DBMS will evaluate the left operand before the right operand or always short-circuit once the outcome is known. The optimizer may transform and reorder expressions; you should not rely on the written order of **AND/OR** to prevent division-by-zero errors or other error-prone expressions.

## 5. WHERE Only Keeps Rows Whose Condition Is TRUE

In a SELECT statement, the **WHERE** clause evaluates the condition for each row before passing that row to the next processing stage.

| Result of the WHERE Condition | Is the Row Kept? |
|---|---|
| TRUE | Yes |
| FALSE | No |
| UNKNOWN | No |

This is the core rule: **WHERE does not need to distinguish FALSE from UNKNOWN to decide whether to keep a row; only TRUE is kept**.

With the sample data:

~~~sql
SELECT ma_khach_hang, ten_khach_hang, tuoi
FROM khach_hang
WHERE tuoi >= 18
ORDER BY ma_khach_hang;
~~~

Result:

| ma_khach_hang | ten_khach_hang | tuoi |
|---:|---|---:|
| 1 | An | 25 |
| 4 | Dũng | 32 |

Bình is excluded due to FALSE. Chi and Em are excluded due to UNKNOWN.

### 5.1. "Underage" Does Not Include "Unknown Age"

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE NOT (tuoi >= 18);
~~~

The result contains only **Bình** (age 17). Chi and Em still do not appear.

If the business requirement asks for "all people **not confirmed** to be 18 or older", you must explicitly specify the missing-data policy:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE tuoi < 18
   OR tuoi IS NULL
ORDER BY ma_khach_hang;
~~~

The result includes **Bình, Chi, Em**.

Two distinct business questions:

1. **"Who is definitely under 18?"** → **WHERE tuoi < 18**.
2. **"Who has not been proven to be 18 or older?"** → **WHERE tuoi < 18 OR tuoi IS NULL**.

You should not turn missing data into a definitive conclusion about a person's age.

### 5.2. Inequality Comparisons Also Skip NULL Rows

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE email <> 'an@example.com';
~~~

The result includes only customers whose email differs from that value and is **not NULL**: **Chi (3)** and **Em (5)**. Bình and Dũng have NULL emails, so **NULL <> 'an@example.com'** is UNKNOWN; they are not kept.

To retrieve **every customer except the one whose email is exactly 'an@example.com'**, including customers without an email:

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE email <> 'an@example.com'
   OR email IS NULL
ORDER BY ma_khach_hang;
~~~

Result: **2, 3, 4, 5**.

## 6. Three-Valued Logic Breaks Some Intuitions from Two-Valued Logic

### 6.1. P OR NOT P Is No Longer Always TRUE

In two-valued logic, **P OR NOT P** is true for every P (law of excluded middle). Now consider:

~~~text
P = (tuoi >= 18) with tuoi = NULL

P          = UNKNOWN
NOT P      = UNKNOWN
P OR NOT P = UNKNOWN
~~~

Therefore, the query:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE tuoi >= 18
   OR NOT (tuoi >= 18);
~~~

Does **not** return all customers. It only returns customers with non-NULL ages; Chi and Em are excluded.

To actually retrieve all rows while still illustrating all three cases:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE tuoi >= 18
   OR tuoi < 18
   OR tuoi IS NULL;
~~~

Of course, when no filtering is needed, you can simply omit WHERE.

### 6.2. P AND NOT P Is Not Always FALSE

When P = UNKNOWN:

~~~text
P AND NOT P = UNKNOWN AND UNKNOWN = UNKNOWN
~~~

This does **not** mean a row exists that is "both true and false". It means the compound expression still lacks enough information to decide. In WHERE, UNKNOWN is excluded just like FALSE, so the difference only becomes visible when inspecting the logical value or applying further operations.

### 6.3. Some Laws Still Hold

The distributive and De Morgan laws in SQL's three-valued logic remain useful:

~~~text
NOT (P AND Q) = (NOT P) OR (NOT Q)
NOT (P OR Q)  = (NOT P) AND (NOT Q)
~~~

However, when **P** is UNKNOWN, you cannot simply replace **NOT P** with a condition guaranteed to select every row outside the set where P is true. At the query layer, NULL must be handled explicitly if the business logic requires partitioning all rows into two complementary groups.

## 7. Observing TRUE, FALSE, and UNKNOWN Directly in SQL

To express condition results in a readable way across DBMSs, you can use **CASE** to return text labels.

~~~sql
SELECT
    ma_khach_hang,
    ten_khach_hang,
    tuoi,
    CASE
        WHEN tuoi >= 18 THEN 'TRUE'
        WHEN NOT (tuoi >= 18) THEN 'FALSE'
        ELSE 'UNKNOWN'
    END AS ket_qua_dieu_kien
FROM khach_hang
ORDER BY ma_khach_hang;
~~~

Using the sample data:

| ma_khach_hang | ten_khach_hang | tuoi | ket_qua_dieu_kien |
|---:|---|---:|---|
| 1 | An | 25 | TRUE |
| 2 | Bình | 17 | FALSE |
| 3 | Chi | NULL | UNKNOWN |
| 4 | Dũng | 32 | TRUE |
| 5 | Em | NULL | UNKNOWN |

In **CASE WHEN**, only a branch whose condition is TRUE is chosen. If a condition is FALSE or UNKNOWN, SQL evaluates the next branch or falls through to ELSE.

In this example:

- Age 25 or 32 → first branch.
- Age 17 → second branch, because **NOT (FALSE)** is TRUE.
- Age NULL → neither WHEN is TRUE → ELSE branch.

**'TRUE'**, **'FALSE'**, and **'UNKNOWN'** in the statement above are **string labels we defined ourselves**, not a requirement that the DBMS store these three strings as a BOOLEAN type.

### 7.1. Classifying Missing Values for Business Purposes

~~~sql
SELECT
    ma_khach_hang,
    CASE
        WHEN tuoi IS NULL THEN 'NO_INFO'
        WHEN tuoi >= 18 THEN 'ADULT'
        ELSE 'UNDERAGE'
    END AS nhom_tuoi
FROM khach_hang;
~~~

Checking the NULL case first ensures missing information receives the right label. This is usually a clearer way to express business rules than letting UNKNOWN appear and hoping WHERE happens to handle it as desired.

## 8. IS NULL, IS NOT NULL, and Null-Safe Comparisons

### 8.1. Checking for Absence

~~~sql
-- Has email:
WHERE email IS NOT NULL

-- Missing email:
WHERE email IS NULL
~~~

These two expressions evaluate to TRUE/FALSE even when email is NULL. They partition data into two non-overlapping sets covering all rows.

### 8.2. Comparing Whether Two Values Differ, Even with NULL

Standard SQL provides **IS DISTINCT FROM** and **IS NOT DISTINCT FROM**, which give two-valued comparison semantics even when NULL is present:

| a | b | a = b | a IS NOT DISTINCT FROM b | a IS DISTINCT FROM b |
|---|---|---|---|---|
| 5 | 5 | TRUE | TRUE | FALSE |
| 5 | 7 | FALSE | FALSE | TRUE |
| 5 | NULL | UNKNOWN | FALSE | TRUE |
| NULL | 5 | UNKNOWN | FALSE | TRUE |
| NULL | NULL | UNKNOWN | TRUE | FALSE |

Thus:

- **IS NOT DISTINCT FROM** treats two NULLs as "not distinct" for comparison purposes.
- **IS DISTINCT FROM** treats NULL and a non-NULL value as distinct.
- Neither operator **returns UNKNOWN**.

Illustrative example:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE email IS NOT DISTINCT FROM NULL;
~~~

Semantically, this is equivalent to **WHERE email IS NULL**.

**Portability:** PostgreSQL and several other DBMSs support these operators directly; SQL Server added support in version 2022. SQLite has equivalent syntax in modern versions, while MySQL typically uses the null-safe comparison operator **<=>**. Because support, operator names, and versions vary, **IS NULL** remains the most portable and readable choice when simply checking whether a value is NULL.

### 8.3. Why Not Arbitrarily Use COALESCE for NULL Comparisons?

A common pattern:

~~~sql
WHERE COALESCE(email, '') = ''
~~~

In systems that distinguish NULL from empty strings, this expression **lumps together NULL emails and empty-string emails**. It is not strictly equivalent to **email IS NULL**.

Similarly, for numbers:

~~~sql
WHERE COALESCE(tuoi, 0) = 0
~~~

groups together ages that are truly 0 and ages that are unknown. You must verify whether this merging aligns with business requirements.

## 9. IN and NOT IN When the Comparison Set Contains NULL

This is one of the most important traps of three-valued logic.

### 9.1. IN Combines Multiple Equality Comparisons

Semantically, the expression:

~~~sql
ma_khach_hang IN (1, 3, 5)
~~~

is roughly equivalent to:

~~~sql
ma_khach_hang = 1
OR ma_khach_hang = 3
OR ma_khach_hang = 5
~~~

For ID 3, the result is TRUE. For ID 2, all comparisons are FALSE, so the result is FALSE.

But if the set contains NULL:

~~~sql
ma_khach_hang IN (1, 3, NULL)
~~~

for ID 2:

~~~text
2 = 1      -> FALSE
2 = 3      -> FALSE
2 = NULL   -> UNKNOWN

FALSE OR FALSE OR UNKNOWN -> UNKNOWN
~~~

The IN condition is not TRUE, so WHERE excludes row ID 2.

For ID 1:

~~~text
TRUE OR FALSE OR UNKNOWN -> TRUE
~~~

As long as one value definitely matches, IN is TRUE, even if the set contains NULL.

### 9.2. NOT IN with NULL Can Exclude All Unmatched Rows

Consider:

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE ma_khach_hang NOT IN (1, 3, NULL);
~~~

A mistaken intuition is that the result contains 2, 4, and 5. In reality, for IDs 2, 4, and 5, the IN condition evaluates to UNKNOWN, so NOT IN is **NOT UNKNOWN = UNKNOWN**, and WHERE excludes those rows.

For IDs 1 or 3, IN is TRUE, so NOT IN is FALSE, and they are also excluded. Consequently, this example **returns no rows at all**.

When the set comes from a subquery, the bug is even harder to spot:

~~~sql
-- Risky if don_hang.ma_khach_hang contains NULL.
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE k.ma_khach_hang NOT IN (
    SELECT d.ma_khach_hang
    FROM don_hang d
);
~~~

If the subquery returns even a single NULL value, every customer whose ID does not match a concrete ID can be excluded because of UNKNOWN.

### 9.3. Using NOT EXISTS for "No Related Record"

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

**EXISTS** only asks whether the subquery produces any row satisfying the condition. It returns TRUE or FALSE, never UNKNOWN simply because a column in a subquery row contains NULL. **NOT EXISTS** is therefore generally better suited for finding customers with no related orders.

One distinction to note: if the **outer table's key can also be NULL**, NOT EXISTS with regular equality does not treat two NULLs as matching; re-check the business requirement if that can happen. In this example, **k.ma_khach_hang** is a primary key and thus non-NULL.

If you still use NOT IN, you can filter out NULLs from the subquery:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE k.ma_khach_hang NOT IN (
    SELECT d.ma_khach_hang
    FROM don_hang d
    WHERE d.ma_khach_hang IS NOT NULL
);
~~~

For a non-NULL outer key as in this example, this avoids the NULL-in-subquery trap. However, **NOT EXISTS** usually expresses the intent "no related record exists" more clearly.

### 9.4. EXISTS and NOT EXISTS

| Subquery | EXISTS (...) | NOT EXISTS (...) |
|---|---|---|
| Returns at least one row | TRUE | FALSE |
| Returns no rows | FALSE | TRUE |
| Returns a row whose selected columns contain NULL | TRUE | FALSE |

The presence of NULL in the **SELECT list values** of the subquery does not make EXISTS evaluate to UNKNOWN. What matters is whether the subquery returns **rows**.

## 10. BETWEEN, LIKE, and Other Comparisons

Many common SQL predicates are still affected by NULL.

### 10.1. BETWEEN

~~~sql
SELECT ma_khach_hang, tuoi
FROM khach_hang
WHERE tuoi BETWEEN 18 AND 30;
~~~

If **tuoi** is NULL, the two boundary comparisons cannot be determined true/false, so BETWEEN evaluates to UNKNOWN. WHERE excludes the row.

**NOT BETWEEN** does not automatically include NULL ages either:

~~~sql
SELECT ma_khach_hang, tuoi
FROM khach_hang
WHERE tuoi NOT BETWEEN 18 AND 30;
~~~

In the sample data, Bình (17) and Dũng (32) satisfy the condition; Chi and Em have NULL ages and do not match because the condition is UNKNOWN.

### 10.2. LIKE

~~~sql
SELECT ma_khach_hang, email
FROM khach_hang
WHERE email LIKE '%@example.com';
~~~

With a NULL email, LIKE evaluates to UNKNOWN, so the row does not appear. **NOT LIKE** also evaluates to UNKNOWN when email is NULL.

If the business rule is "email does not belong to this domain or no email has been provided", you need:

~~~sql
SELECT ma_khach_hang, email
FROM khach_hang
WHERE email NOT LIKE '%@example.com'
   OR email IS NULL;
~~~

### 10.3. Arithmetic Operations

In standard arithmetic operations, a NULL input makes the operation's result NULL:

~~~sql
SELECT
    tong_tien,
    tong_tien * 0.10 AS thue_du_kien
FROM don_hang;
~~~

If **tong_tien** is NULL, **thue_du_kien** is normally NULL, not 0. Subsequently, a condition such as **thue_du_kien > 0** will evaluate to UNKNOWN if placed in another query block.

Do not conclude that "NULL participating in any expression turns everything into UNKNOWN": UNKNOWN is the state of a **logical condition**; arithmetic operations normally produce the data value **NULL**. Moreover, functions like COALESCE, IS NULL checks, and aggregate functions have their own rules.

## 11. JOIN ... ON: TRUE Creates a Match, FALSE/UNKNOWN Does Not

Given an orders table:

| ma_don_hang | ma_khach_hang | trang_thai | tong_tien |
|---:|---:|---|---:|
| 101 | 1 | PAID | 200000 |
| 102 | 2 | PENDING | NULL |
| 103 | NULL | PAID | 100000 |
| 104 | 3 | PAID | 300000 |

Here, order **103** is not yet linked to a defined customer.

### 11.1. INNER JOIN Only Selects Row Pairs Where ON Is TRUE

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang;
~~~

The result contains pairs **(1, 101)**, **(2, 102)**, and **(3, 104)**.

Order 103 has **d.ma_khach_hang = NULL**, so **NULL = k.ma_khach_hang** is UNKNOWN for every customer. It matches no one. Order 103 cannot match another row with a NULL customer ID using the **=** operator either.

**In a standard JOIN's ON condition, only TRUE creates a match; both FALSE and UNKNOWN fail to match.**

### 11.2. LEFT JOIN Still Preserves Unmatched Left-Side Rows

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang;
~~~

The result includes the matching rows above plus **Dũng (4)** and **Em (5)**, with **ma_don_hang = NULL** because there is no matching order row.

Key point: NULL in right-side columns of a LEFT JOIN result **may result from finding no matching row**, not necessarily because an actual order row stored NULL in its original column.

### 11.3. Placing a Condition in ON vs. Placing It in WHERE

**Approach A — only join paid orders while still keeping every customer:**

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
ORDER BY k.ma_khach_hang;
~~~

Using the sample data:

| ma_khach_hang | ten_khach_hang | ma_don_hang |
|---:|---|---:|
| 1 | An | 101 |
| 2 | Bình | NULL |
| 3 | Chi | 104 |
| 4 | Dũng | NULL |
| 5 | Em | NULL |

**Approach B — join all orders then use WHERE to filter paid orders:**

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE d.trang_thai = 'PAID'
ORDER BY k.ma_khach_hang;
~~~

The result retains only **An (101)** and **Chi (104)**. For Bình, status PENDING evaluates to FALSE. For Dũng and Em, the right side is padded with NULL, so **NULL = 'PAID'** is UNKNOWN; WHERE filters them out.

**Takeaway:** conditions in **ON** determine which row pairs match; conditions in **WHERE** filter the result after the logical JOIN step. With an OUTER JOIN, moving a condition from ON to WHERE can drop rows you intended to keep.

### 11.4. Finding Customers Without Orders: Choose a Reliable Column to Check

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE d.ma_don_hang IS NULL;
~~~

If **ma_don_hang** is a NOT NULL primary key, this condition selects only customers with no matching order row.

Do not substitute **WHERE d.tong_tien IS NULL** when a real order's total amount can be NULL. In the sample data, Bình has order 102 with a NULL total amount, so that substitution would misclassify Bình as "having no orders".

When appropriate, **NOT EXISTS** expresses the intent more clearly:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

## 12. HAVING and Aggregate Expressions Also Follow 3VL Rules

**HAVING** filters groups created by GROUP BY. Like WHERE, HAVING only keeps groups whose condition evaluates to TRUE.

Example:

~~~sql
SELECT
    d.ma_khach_hang,
    SUM(d.tong_tien) AS tong_tien
FROM don_hang d
GROUP BY d.ma_khach_hang
HAVING SUM(d.tong_tien) > 150000;
~~~

With the sample data:

- Customer 1 group: SUM = 200000, comparison TRUE → kept.
- Customer 2 group: only has an order with NULL amount, SUM = NULL, comparison UNKNOWN → excluded.
- Customer 3 group: SUM = 300000, TRUE → kept.
- NULL customer ID group (order 103): SUM = 100000, FALSE → excluded.

The result includes customer groups **1** and **3**.

If you also want to see groups with an undetermined total amount, you must state the condition:

~~~sql
SELECT
    d.ma_khach_hang,
    SUM(d.tong_tien) AS tong_tien
FROM don_hang d
GROUP BY d.ma_khach_hang
HAVING SUM(d.tong_tien) > 150000
    OR SUM(d.tong_tien) IS NULL;
~~~

This query additionally keeps customer group 2. However, that is a **business decision**: never assume a NULL SUM means "total amount is greater than 150000".

## 13. How Do COUNT, SUM, AVG, and GROUP BY Handle NULL?

Three-valued logic explains filtering conditions; aggregate functions have their **own rules for NULL data**.

Consider the **don_hang** table above:

| Aggregate Expression | Result | Explanation |
|---|---:|---|
| **COUNT(*)** | 4 | Counts every row, regardless of which columns are NULL |
| **COUNT(ma_khach_hang)** | 3 | Ignores rows where ma_khach_hang is NULL |
| **COUNT(tong_tien)** | 3 | Ignores the NULL total amount on order 102 |
| **SUM(tong_tien)** | 600000 | Sums 200000 + 100000 + 300000; ignores NULL |
| **AVG(tong_tien)** | 200000 | Average of the 3 non-NULL values |

Query:

~~~sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(ma_khach_hang) AS so_dong_co_khach,
    COUNT(tong_tien) AS so_dong_co_tien,
    SUM(tong_tien) AS tong_tien,
    AVG(tong_tien) AS trung_binh
FROM don_hang;
~~~

**COUNT(*)** does not "ignore NULL rows"; it counts rows. **COUNT(col)** is what ignores rows where **col** is NULL.

### 13.1. Aggregating All NULLs Differs from a Sum of Zero

If a group contains rows but every **tong_tien** value is NULL, **SUM(tong_tien)** returns NULL (under standard SQL semantics), not 0. On an empty input set, **COUNT** returns 0, whereas **SUM** generally returns NULL.

If the business decides to treat missing total-amount data as 0:

~~~sql
SELECT
    d.ma_khach_hang,
    COALESCE(SUM(d.tong_tien), 0) AS tong_tien_hien_thi
FROM don_hang d
GROUP BY d.ma_khach_hang;
~~~

This is useful for reporting, but **can mask missing data**. Consider also displaying **COUNT(d.tong_tien)** or an incomplete-data flag when you need to distinguish "zero amount" from "unknown total".

### 13.2. GROUP BY Groups NULL Values Together

This often surprises learners:

~~~sql
SELECT
    d.ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang d
GROUP BY d.ma_khach_hang
ORDER BY d.ma_khach_hang;
~~~

Although **NULL = NULL** is UNKNOWN, rows with NULL `ma_khach_hang` are placed into the same group in GROUP BY. SQL uses a **not distinct** rule for grouping rather than regular **=** equality to form groups.

At the same time:

- **SELECT DISTINCT col** typically collapses multiple rows with NULL `col` into a single NULL value in the result.
- **COUNT(DISTINCT col)** counts only distinct **non-NULL** values, following the `COUNT(col)` rule.
- **UNION** (without ALL) removes duplicate rows according to set semantics, where NULLs are handled consistently with duplicate elimination.

Do not mistakenly infer that because two NULLs are not equal under **=**, GROUP BY or DISTINCT must split them into separate groups.

### 13.3. UNIQUE and NULL Follow Different Rules Than GROUP BY

**UNIQUE** constraints and unique indexes vary in how they treat NULL depending on the DBMS, key type, and specific options. Some systems allow multiple rows with NULL in a UNIQUE column, while others have stricter rules. Therefore, do not use GROUP BY behavior or **NULL = NULL** to guess a DBMS's UNIQUE policy.

## 14. CHECK: UNKNOWN Can Be Accepted

This is a critical distinction between filtering conditions and constraint conditions.

In SQL, a standard **CHECK** constraint is satisfied whenever the check expression is **not FALSE**. In other words, both TRUE and UNKNOWN **do not violate CHECK**; only FALSE violates it.

Example:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(100) NOT NULL,
    so_luong INTEGER,
    CONSTRAINT ck_so_luong_duong CHECK (so_luong > 0)
);
~~~

Assuming the DBMS enforces CHECK according to standard SQL semantics:

| so_luong | CHECK (so_luong > 0) | Rejected by CHECK? |
|---:|---|---|
| 10 | TRUE | No |
| 0 | FALSE | Yes |
| -3 | FALSE | Yes |
| NULL | UNKNOWN | No |

Beginners often assume **CHECK (so_luong > 0)** automatically requires a quantity to be entered. Not so: **so_luong = NULL** can still be accepted.

If the business requires quantity to always be a positive integer:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(100) NOT NULL,
    so_luong INTEGER NOT NULL,
    CONSTRAINT ck_so_luong_duong CHECK (so_luong > 0)
);
~~~

**NOT NULL** requires a value to be present; **CHECK** requires that value to be greater than 0.

### 14.1. Comparing Where Conditions Are Evaluated

| Context | TRUE | FALSE | UNKNOWN |
|---|---|---|---|
| **WHERE** | Keeps row | Excludes row | Excludes row |
| **HAVING** | Keeps group | Excludes group | Excludes group |
| **JOIN ... ON** | Creates match | No match | No match |
| **Standard CHECK** | Accepted | Violated | Accepted |

With **LEFT/RIGHT/FULL OUTER JOIN**, an unmatched row may still be preserved with the missing side's columns padded with NULL. The table above describes whether the **ON condition creates a match**, not the final output of the entire OUTER JOIN.

**Version note:** some historical DBMSs/versions accepted CHECK syntax without actually enforcing it. When data quality enforcement matters, use a supporting version and test the constraint directly.

## 15. UPDATE and DELETE: UNKNOWN Also Does Not Select Rows to Modify

The rule that WHERE only keeps TRUE applies beyond SELECT.

~~~sql
UPDATE khach_hang
SET trang_thai = 'NEEDS_VERIFICATION'
WHERE tuoi < 18;
~~~

Assume the table has a **trang_thai** column. The statement above updates people known to be under 18; people with NULL age are not updated because the condition is UNKNOWN.

Similarly:

~~~sql
DELETE FROM khach_hang
WHERE email <> 'an@example.com';
~~~

If executed, this deletes customers whose email differs from the given value **and is not NULL**, but does not delete customers with a NULL email. This illustrates semantics; do not run DELETE on real data without confirming the exact requirement.

If the goal is to also target people who have not declared an email, the condition must state so explicitly:

~~~sql
WHERE email <> 'an@example.com'
   OR email IS NULL
~~~

In UPDATE/DELETE, misunderstanding UNKNOWN can cause required records to be skipped or business rules to be misapplied.

## 16. COALESCE, NULLIF, and CASE: Tools for Intentional NULL Handling

### 16.1. COALESCE — Return the First Non-NULL Value

~~~sql
SELECT
    k.ma_khach_hang,
    COALESCE(k.email, 'NOT_PROVIDED') AS email_hien_thi
FROM khach_hang k;
~~~

**COALESCE(email, 'NOT_PROVIDED')** returns the original email if non-NULL; if NULL, it returns the string **'NOT_PROVIDED'**.

COALESCE **does not modify stored data**; it only determines the resulting expression value, unless used inside a data-writing statement.

For numbers:

~~~sql
SELECT
    d.ma_don_hang,
    COALESCE(d.tong_tien, 0) AS tong_tien_hien_thi
FROM don_hang d;
~~~

This displays 0 instead of NULL, though you must distinguish a **missing value** from a **true value of 0**. Substitution is only appropriate when business logic permits it.

### 16.2. NULLIF — Return NULL When Two Values Are Equal

~~~sql
SELECT NULLIF(10, 10);  -- NULL
SELECT NULLIF(10, 20);  -- 10
~~~

One use case is preventing division by zero in expressions:

~~~sql
SELECT
    so_san_pham,
    tong_doanh_thu / NULLIF(so_san_pham, 0) AS doanh_thu_trung_binh
FROM thong_ke;
~~~

If **so_san_pham = 0**, NULLIF produces NULL, and division normally returns NULL instead of performing division by zero. Data types and arithmetic error handling still depend on the DBMS. Writing it this way expresses intent more reliably than assuming:

~~~sql
WHERE so_san_pham <> 0
  AND tong_doanh_thu / so_san_pham > 100
~~~

will always evaluate the left side of WHERE before performing the division.

### 16.3. CASE — Expressing Policy for Missing Data

~~~sql
SELECT
    k.ma_khach_hang,
    CASE
        WHEN k.email IS NULL THEN 'MISSING_EMAIL'
        WHEN k.email LIKE '%@example.com' THEN 'EMAIL_EXAMPLE'
        ELSE 'OTHER_EMAIL'
    END AS loai_email
FROM khach_hang k;
~~~

Putting the **IS NULL** branch first ensures missing data is clearly categorized. The statement is easier to read than trying to convert NULL into a sentinel value and then comparing normally.

### 16.4. Should You Use IS TRUE, IS FALSE, IS UNKNOWN?

SQL provides truth-value tests in certain contexts, such as **IS TRUE**, **IS FALSE**, or **IS UNKNOWN**. However, support, syntax, and BOOLEAN types vary across DBMSs; SQL Server traditionally lacks a standalone BOOLEAN column type in the same way PostgreSQL has one.

If you need cross-DBMS queries, **CASE WHEN ... ELSE**, **IS NULL**, and explicit conditions are usually easier to control than relying on every system accepting the same truth-value test syntax.

## 17. NULL in Compound Conditions: Step-by-Step Analysis

Consider the requirement: "Select customers who have an example.com email **and** are at least 18 years old".

~~~sql
SELECT
    ma_khach_hang,
    ten_khach_hang,
    email,
    tuoi
FROM khach_hang
WHERE email LIKE '%@example.com'
  AND tuoi >= 18
ORDER BY ma_khach_hang;
~~~

Let's trace each customer:

| Customer | email LIKE pattern | tuoi >= 18 | AND | In Result? |
|---|---|---|---|---|
| An | TRUE | TRUE | TRUE | Yes |
| Bình | UNKNOWN | FALSE | FALSE | No |
| Chi | TRUE | UNKNOWN | UNKNOWN | No |
| Dũng | UNKNOWN | TRUE | UNKNOWN | No |
| Em | TRUE | UNKNOWN | UNKNOWN | No |

In Bình's row, **UNKNOWN AND FALSE = FALSE**; the missing email does not alter the overall outcome because the age condition is already definitely false.

In Dũng's row, **UNKNOWN AND TRUE = UNKNOWN**. Dũng meets the age requirement, but it is unknown whether the email matches the pattern, so the row does not satisfy the full condition.

### 17.1. Replacing AND with OR

~~~sql
SELECT
    ma_khach_hang,
    ten_khach_hang
FROM khach_hang
WHERE email LIKE '%@example.com'
   OR tuoi >= 18
ORDER BY ma_khach_hang;
~~~

| Customer | email LIKE pattern | tuoi >= 18 | OR | In Result? |
|---|---|---|---|---|
| An | TRUE | TRUE | TRUE | Yes |
| Bình | UNKNOWN | FALSE | UNKNOWN | No |
| Chi | TRUE | UNKNOWN | TRUE | Yes |
| Dũng | UNKNOWN | TRUE | TRUE | Yes |
| Em | TRUE | UNKNOWN | TRUE | Yes |

Chi and Em are kept because one side is already TRUE, even though age is UNKNOWN. Dũng is kept because age is known to be at least 18, even though email is UNKNOWN.

### 17.2. Applying NOT to the Entire Condition

Suppose you want to select customers who "do not meet the requirement of having both an example.com email and age >= 18":

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE NOT (
    email LIKE '%@example.com'
    AND tuoi >= 18
);
~~~

The result contains only **Bình**: because the age condition is FALSE, AND becomes FALSE, and NOT turns it into TRUE.

Chi, Dũng, and Em produce UNKNOWN for AND, and NOT UNKNOWN remains UNKNOWN. If the business wants to **also include cases lacking enough information to confirm**, you must express that policy, for example:

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE NOT (
    email LIKE '%@example.com'
    AND tuoi >= 18
)
OR email IS NULL
OR tuoi IS NULL;
~~~

This condition is designed to retrieve everyone not confirmed to meet both criteria; with the sample data it selects **Bình, Chi, Dũng, Em** and excludes **An**. When writing negated conditions in real applications, clarify whether customers with missing data should be kept or excluded.

## 18. NULL in Subqueries and Quantified Comparisons

Besides IN/NOT IN, SQL provides quantified comparisons against subquery results, such as **= ANY** or **> ALL**. These can return UNKNOWN when NULL values exist and no comparison suffices to establish TRUE/FALSE.

The idea:

- **x = ANY (set of values)** means "there is at least one value equal to x"; if no value matches yet an UNKNOWN comparison occurs, the result can be UNKNOWN.
- **x > ALL (set of values)** must exceed every value; if any comparison is FALSE the whole condition is FALSE, whereas if none is FALSE but UNKNOWN occurs, the condition can be UNKNOWN.
- On an empty set, **ANY** evaluates to FALSE and **ALL** evaluates to TRUE according to quantified logic, even if that edge case feels unintuitive.

Support for **ANY/ALL** syntax and subquery limitations vary by DBMS. Learners should grasp the principle: **NULL in a subquery result can make questions like "not in any?" or "greater than all?" indeterminate**. When expressing "a matching row exists / does not exist", consider EXISTS/NOT EXISTS.

## 19. NULL Sort Order Is Not a Result of UNKNOWN

**ORDER BY** sorts data values; it does not directly evaluate TRUE/FALSE/UNKNOWN conditions like WHERE does. Where NULL appears in ascending/descending order depends on the DBMS and configuration.

Example:

~~~sql
SELECT ma_khach_hang, email
FROM khach_hang
ORDER BY email ASC;
~~~

One DBMS may place NULL before strings; another may place NULL last. Some systems support **NULLS FIRST** or **NULLS LAST**, though not every system supports the same syntax across all versions.

If you want **NULLs at the end** using a widely portable CASE approach:

~~~sql
SELECT
    ma_khach_hang,
    email
FROM khach_hang
ORDER BY
    CASE WHEN email IS NULL THEN 1 ELSE 0 END ASC,
    email ASC,
    ma_khach_hang ASC;
~~~

- Non-NULL email values get sort key 0, so they come first.
- NULL emails get sort key 1, so they come after.
- **ma_khach_hang** serves as a tie-breaker for stable ordering when emails are identical.

Do not infer that **NULL = NULL** being UNKNOWN means two NULLs "cannot be sorted next to each other". ORDER BY rules, GROUP BY rules, and equality comparison rules are separate rules in SQL.

## 20. Notable Dialect Differences

Basic 3VL semantics are widely shared, while feature support and exact behavior differ across DBMSs.

| Issue | Implementation Notes |
|---|---|
| Comparing with NULL | Most standard comparisons produce UNKNOWN; use IS NULL / IS NOT NULL to check for NULL |
| Null-safe comparison | PostgreSQL has IS [NOT] DISTINCT FROM; MySQL has **<=>**; SQL Server has IS [NOT] DISTINCT FROM since SQL Server 2022; check version for others |
| BOOLEAN type | PostgreSQL has a true BOOLEAN type; SQL Server commonly uses BIT; MySQL commonly uses a corresponding numeric type; SQLite uses dynamic typing |
| Empty string values | Oracle traditionally treats empty strings as NULL in many contexts; other systems usually distinguish them |
| NULL ordering in ORDER BY | Defaults and NULLS FIRST/LAST syntax may vary |
| CHECK and UNIQUE | Test constraint enforcement per DBMS, version, and settings; UNIQUE with NULL varies |
| NULL-related functions | COALESCE is widespread; ISNULL, IFNULL, NVL, and proprietary functions differ in syntax/behavior |
| Compatibility settings | Certain legacy settings or compatibility modes can affect NULL behavior; do not rely on special modes in portable SQL |

One historical case worth knowing is SQL Server's **ANSI_NULLS** option, which previously affected comparing NULL with **=**/**<>**. In modern versions, follow standard semantics and write **IS NULL** rather than relying on legacy configuration to make **= NULL** "work".

Any dialect comparison table is only a guide. In production, always check the **exact product, version, and configuration**.

## 21. Working with NULL via JDBC in Java Applications

At the SQL layer, NULL causes UNKNOWN in comparisons. At the Java layer, NULL also affects how data is read and bound through JDBC.

### 21.1. Reading a Nullable Numeric Column

~~~java
String sql = "SELECT ma_khach_hang, tuoi FROM khach_hang WHERE ma_khach_hang = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, 3);

    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            int tuoi = rs.getInt("tuoi");
            boolean tuoiBiNull = rs.wasNull();

            if (tuoiBiNull) {
                System.out.println("Customer has not declared age");
            } else {
                System.out.println("Age: " + tuoi);
            }
        }
    }
}
~~~

With **ResultSet.getInt**, JDBC returns the primitive Java value **0** when the SQL column is NULL; you must call **wasNull()** immediately after reading that column if you need to distinguish NULL from a true 0. Alternatively, use **getObject** with the appropriate object type when supported by the driver.

### 21.2. Binding a NULL Parameter Does Not Change SQL Semantics

~~~java
String sql = "SELECT ma_khach_hang FROM khach_hang WHERE email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setNull(1, java.sql.Types.VARCHAR);

    try (ResultSet rs = statement.executeQuery()) {
        // email = NULL still evaluates to UNKNOWN on rows,
        // so this is not how to find undeclared emails.
    }
}
~~~

If you need to find NULL emails, use a SQL query with **email IS NULL**. If a filter can accept either a specific value or NULL, the application should use two query branches or generate the appropriate predicate rather than binding NULL to **=** and expecting matches.

Pseudocode example:

~~~text
if emailFilter is null:
    use WHERE email IS NULL
else:
    use WHERE email = ?; bind emailFilter
~~~

**Parameterization** remains essential for passing values safely and with proper types. It prevents SQL string concatenation from user input, but it does not turn **= NULL** into **IS NULL**.

## 22. Step-by-Step Workflow for Reasoning About a Condition with NULL

When encountering a complex SQL condition, follow this sequence.

### Step 1: Identify Nullable Columns

From the schema and business rules, determine which columns allow NULL, which are NOT NULL keys, and whether NULL can be introduced by an OUTER JOIN.

### Step 2: Break the Expression into Smaller Conditions

Example:

~~~sql
WHERE (tuoi >= 18 OR email IS NOT NULL)
  AND thanh_pho = 'Hanoi'
~~~

Let:

~~~text
P = tuoi >= 18
Q = email IS NOT NULL
R = thanh_pho = 'Hanoi'
~~~

### Step 3: Evaluate T/F/U for Each Subcondition

If `tuoi` is NULL then **P = U**. If `email` is NULL then **Q = F** (not U, because IS NOT NULL returns T/F). If `thanh_pho = 'Hanoi'`, **R = T**.

### Step 4: Apply Truth Tables and Parentheses

~~~text
(P OR Q) AND R
= (U OR F) AND T
= U AND T
= U
~~~

### Step 5: Apply the Rules of the Clause Context

If the condition is in **WHERE**, the row is excluded. If it is a standard **CHECK** constraint, UNKNOWN does not violate the constraint. If it is in an **INNER JOIN ON** clause, it does not create a match.

### Step 6: Confirm the Missing-Data Policy

If business requirements dictate treating a NULL age as "ineligible", specify that handling explicitly. Do not assume UNKNOWN behaves like FALSE everywhere, as that fails for CHECK constraints or subsequent operations.

## 23. Common Mistakes and How to Fix Them

| Misconception / Pattern | Problem | Proper Handling |
|---|---|---|
| **email = NULL** | Result is UNKNOWN, cannot find NULL emails | **email IS NULL** |
| **email <> NULL** | Result is UNKNOWN, cannot find non-NULL emails | **email IS NOT NULL** |
| **NOT (tuoi >= 18)** to get everyone not verified as an adult | NULL ages remain UNKNOWN and are filtered out | Add **OR tuoi IS NULL** if missing data should be included |
| **ma NOT IN (SELECT nullable_col ...)** | NULL in the subquery can turn the condition UNKNOWN | **NOT EXISTS** or filter NULLs in the subquery when appropriate |
| **CHECK (so_luong > 0)** to require entering a quantity | CHECK allows UNKNOWN | Add **so_luong NOT NULL** |
| **COUNT(cot) = COUNT(*)** | COUNT(cot) ignores NULL | Use the appropriate count form |
| **SUM(cot) = 0** when all values are NULL | SUM can return NULL | Only use **COALESCE(SUM(cot), 0)** if business logic permits |
| Moving a right-table filter of LEFT JOIN from ON to WHERE | Unmatched rows are dropped due to FALSE/UNKNOWN | Keep the match filter in ON when the left side must be preserved |
| Finding unmatched rows via **d.cot_nullable IS NULL** | Matched rows can still have a nullable column equal to NULL | Check a NOT NULL key on the right side or use NOT EXISTS |
| **COALESCE(cot, 0) = 0** to check for NULL | Merges NULL with true 0 | Use IS NULL when checking strictly for absence |
| Assuming **P OR NOT P** is always TRUE | If P is UNKNOWN, the whole expression is UNKNOWN | Handle NULL explicitly |
| Believing AND always evaluates the left side first | Optimizers do not guarantee physical evaluation order | Write order-independent safe expressions using NULLIF or suitable constructs |

## 24. Self-Check Exercises

### Exercise 1. Evaluate Truth Values

Given **P = UNKNOWN** and **Q = FALSE**, compute:

1. NOT P
2. P AND Q
3. P OR Q
4. NOT (P OR Q)

<details>
<summary>Suggested Answer</summary>

1. **NOT UNKNOWN = UNKNOWN**.
2. **UNKNOWN AND FALSE = FALSE**.
3. **UNKNOWN OR FALSE = UNKNOWN**.
4. **NOT UNKNOWN = UNKNOWN**.

</details>

### Exercise 2. Selecting Rows with WHERE

Using the customer table from Section 2, what IDs does the following query return?

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE tuoi < 18 OR email IS NULL
ORDER BY ma_khach_hang;
~~~

<details>
<summary>Suggested Answer</summary>

- An: FALSE OR FALSE = FALSE → excluded.
- Bình: TRUE OR TRUE = TRUE → kept.
- Chi: UNKNOWN OR FALSE = UNKNOWN → excluded.
- Dũng: FALSE OR TRUE = TRUE → kept.
- Em: UNKNOWN OR FALSE = UNKNOWN → excluded.

Result: **2, 4**.

</details>

### Exercise 3. Why Does NOT IN Return No Rows?

~~~sql
SELECT 1 AS ma
WHERE 1 NOT IN (2, NULL);
~~~

Predict the result.

<details>
<summary>Suggested Answer</summary>

**1 IN (2, NULL)** corresponds to **FALSE OR UNKNOWN = UNKNOWN**. Negating UNKNOWN yields UNKNOWN, so WHERE excludes the row; the result is empty.

Note that writing a constant SELECT without FROM varies across SQL dialects; this example illustrates semantics and may require syntax adjustment for the target DBMS.

</details>

### Exercise 4. CHECK and NOT NULL

Given the table:

~~~sql
CREATE TABLE hang_hoa (
    ma INTEGER PRIMARY KEY,
    khoi_luong DECIMAL(10, 2),
    CHECK (khoi_luong > 0)
);
~~~

Is a row with **khoi_luong = NULL** rejected by CHECK under standard SQL semantics? What is required to enforce a positive, non-NULL weight?

<details>
<summary>Suggested Answer</summary>

No. **NULL > 0** is UNKNOWN, and CHECK does not treat UNKNOWN as a violation. You must add **NOT NULL** to `khoi_luong` while keeping `CHECK (khoi_luong > 0)`.

</details>

### Exercise 5. COUNT and SUM

A table contains the following monetary values: **100**, **NULL**, **200**, **NULL**.

Determine:

- COUNT(*)
- COUNT(tien)
- SUM(tien)
- AVG(tien)

<details>
<summary>Suggested Answer</summary>

**COUNT(*) = 4**, **COUNT(tien) = 2**, **SUM(tien) = 300**, **AVG(tien) = 150**.

These aggregate functions ignore NULL values by definition, except `COUNT(*)` which counts all rows.

</details>

### Exercise 6. LEFT JOIN and WHERE

An application needs to list all customers alongside recent paid orders, including customers with no paid orders yet. Should **d.trang_thai = 'PAID'** be placed in ON or WHERE of the LEFT JOIN?

<details>
<summary>Suggested Answer</summary>

Place it in **ON**:

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID';
~~~

If placed in WHERE, customers without paid orders are excluded because the right-side status may be NULL (UNKNOWN when compared) or another status (FALSE).

</details>

### Exercise 7. Distinguishing NULL and UNKNOWN

Explain the difference between:

~~~sql
tong_tien * 0.10
~~~

and:

~~~sql
tong_tien * 0.10 > 5000
~~~

when **tong_tien = NULL**.

<details>
<summary>Suggested Answer</summary>

The arithmetic expression **tong_tien * 0.10** returns the data value **NULL**. The comparison expression **tong_tien * 0.10 > 5000** evaluates to the logical state **UNKNOWN** because it compares a NULL value against a number.

</details>

### Exercise 8. Writing the Right Condition for the Requirement

Business requirement: "Retrieve customers **not confirmed to have an example.com email**", including those who have not entered an email.

Write the WHERE condition.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT ma_khach_hang, email
FROM khach_hang
WHERE email NOT LIKE '%@example.com'
   OR email IS NULL;
~~~

**NOT LIKE** alone will not select NULL emails, because NOT UNKNOWN remains UNKNOWN.

</details>

### Exercise 9. True or False?

Statement: "Because NULL = NULL evaluates to UNKNOWN, rows with NULL in the same column are guaranteed to be split into different groups in GROUP BY."

<details>
<summary>Suggested Answer</summary>

**False.** GROUP BY places NULL values into a single shared group according to SQL's grouping rules, which differ from **=** comparisons. SELECT DISTINCT also handles NULL using its own deduplication rule.

</details>

### Exercise 10. Evaluating a Compound Condition

Given **P = UNKNOWN**, **Q = TRUE**, and **R = FALSE**, evaluate:

~~~text
(P AND Q) OR (NOT R AND NOT P)
~~~

If this is a WHERE condition, is the row kept?

<details>
<summary>Suggested Answer</summary>

~~~text
(P AND Q) = UNKNOWN AND TRUE = UNKNOWN
(NOT R AND NOT P) = TRUE AND UNKNOWN = UNKNOWN
UNKNOWN OR UNKNOWN = UNKNOWN
~~~

WHERE excludes the row because the result is not TRUE.

</details>

## 25. Key Takeaways

1. **NULL** indicates the absence of a data value; **UNKNOWN** indicates a condition that cannot be determined TRUE or FALSE under the current evaluation.
2. With standard comparison operators, NULL usually leads to UNKNOWN: **NULL = NULL**, **NULL <> 5**, and **NULL > 0** are neither TRUE nor FALSE.
3. **NOT UNKNOWN = UNKNOWN**, **FALSE AND UNKNOWN = FALSE**, and **TRUE OR UNKNOWN = TRUE**. Knowing the truth tables helps predict complex conditions.
4. **WHERE/HAVING** keep only TRUE; **JOIN ON** creates matches only on TRUE; standard **CHECK** accepts TRUE or UNKNOWN and rejects only FALSE.
5. Use **IS NULL/IS NOT NULL** to check for absence; never substitute **= NULL**/**<> NULL**.
6. **NOT IN** can hit the NULL-in-subquery trap. When searching for "no related record", **NOT EXISTS** usually expresses the intent more safely.
7. **COUNT(*)** counts rows, whereas **COUNT(col)** ignores NULL; **SUM/AVG** ignore NULL values, yet the SUM of an all-NULL group can still be NULL.
8. **GROUP BY/DISTINCT** group NULLs together, unlike the **=** comparison operator.
9. **COALESCE**, **CASE**, and **NULLIF** help handle missing data, but replacing NULL with 0 or an empty string must always be grounded in business requirements.
10. When writing production SQL, **explicitly define missing-data policy**, test with NULL rows, and verify against the documentation of your exact DBMS and version.

### Further Reference

You can consult each DBMS's official SQL documentation under **NULL values**, **comparison operators**, **Boolean expressions**, **logical operators**, **subquery expressions**, **aggregate functions**, **JOIN**, and **CHECK constraints**:

- **PostgreSQL Documentation:** sections *Comparison Functions and Operators*, *Logical Operators*, *Conditional Expressions*, *Subquery Expressions*.
- **MySQL Reference Manual:** sections *Working with NULL Values*, *Logical Operators*, *Comparison Functions and Operators*.
- **Microsoft Learn — Transact-SQL:** sections *NULL and UNKNOWN*, *Search Condition*, *IS NULL*, *EXISTS*, *CHECK Constraints*.
- **Oracle Database SQL Language Reference:** sections *Nulls*, *Conditions*, *Logical Conditions*, *IN Condition*.
- **SQLite Documentation:** sections *SQL Language Expressions*, *NULL Handling*, *CHECK Constraints*.

The examples in this lesson illustrate general SQL logic; specific syntax or behavior must be verified on your target DBMS and version.
