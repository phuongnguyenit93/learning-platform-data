# Filtering Rows with WHERE in SQL

> **Topic:** Database SQL → Basic Queries  
> **Key takeaway:** The **WHERE** clause selects rows (records) that satisfy a condition in an SQL query. This lesson focuses on syntax, combining conditions, and handling **NULL**, while explaining subtle differences that commonly cause bugs in real-world queries.

## 1. Learning Objectives

After this lesson, you will be able to:

- Write **SELECT ... FROM ... WHERE ...** statements to retrieve the exact rows needed.
- Use comparison operators **=**, **<>**, **>**, **>=**, **<**, **<=**.
- Combine conditions using **AND**, **OR**, **NOT**, and parentheses to avoid operator-precedence mistakes.
- Filter by value lists with **IN**, ranges with **BETWEEN**, string patterns with **LIKE**, and missing data with **IS NULL**.
- Understand why comparisons against **NULL** evaluate to **UNKNOWN**, and why WHERE keeps only rows where the condition evaluates to **TRUE**.
- Distinguish WHERE from **HAVING**, **ON** conditions in JOINs, and **ORDER BY**.
- Write parameterized filters in applications, avoiding direct concatenation of user input into SQL strings.
- Recognize WHERE expressions that can cause queries to return wrong rows or use indexes poorly.

## 2. What Is WHERE?

**WHERE** is the clause used to **filter rows** in SQL: only rows for which the conditional expression evaluates to true (**TRUE**) proceed into the query result.

Basic structure:

~~~sql
SELECT col_1, col_2, ...
FROM table_name
WHERE condition;
~~~

For example, select products priced above 100,000:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban > 100000;
~~~

In this statement:

- **SELECT** specifies which **columns** appear in the output.
- **FROM** identifies the table or data source to read from.
- **WHERE** determines **which rows** are retained.
- The semicolon **;** terminates the statement in many SQL tools.

A key distinction: **SELECT column names** chooses which fields to display; **WHERE** chooses which rows satisfy a condition. A query might select three columns and return thousands of rows, or select ten columns and return zero rows.

If WHERE is omitted, a typical query reads all rows from the chosen source unless another clause affects the output row count.

~~~sql
-- Retrieve the ID and name columns of all products.
SELECT ma_san_pham, ten_san_pham
FROM san_pham;
~~~

~~~sql
-- Retrieve only products currently on sale.
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE dang_ban = 1;
~~~

**WHERE does not modify stored data** when used in SELECT. It only decides which rows belong to the result. However, WHERE in UPDATE and DELETE determines which rows are updated or deleted, so it must be verified carefully.

## 3. Illustrative Dataset

Suppose a retail system has the following **san_pham** table. The **gia_ban** column is in Vietnamese dong, **so_luong_ton** is the unit count in stock, and **dang_ban** uses the convention **1 = active** and **0 = discontinued**.

| ma_san_pham | ten_san_pham | danh_muc | gia_ban | so_luong_ton | dang_ban | ngay_tao |
|---:|---|---|---:|---:|---:|---|
| 101 | Sổ tay | Văn phòng phẩm | 45000 | 100 | 1 | 2026-01-10 |
| 102 | Bút gel | Văn phòng phẩm | 18000 | 0 | 1 | 2026-01-12 |
| 103 | Tai nghe | Điện tử | 350000 | 12 | 1 | 2026-02-01 |
| 104 | Bàn phím | Điện tử | 750000 | 5 | 0 | 2026-02-15 |
| 105 | Bình nước | Gia dụng | 120000 | 20 | 1 | 2026-03-01 |
| 106 | Đèn bàn | Gia dụng | NULL | 8 | 1 | 2026-03-20 |
| 107 | Chuột không dây | Điện tử | 250000 | 4 | 1 | 2026-04-05 |
| 108 | Bút bi | Văn phòng phẩm | 12000 | 200 | 1 | 2026-04-12 |

Queries in this lesson assume the table exists with the columns, types, and rows above. **NULL** in product 106's price means the price is unspecified in the sample data, not that the price is 0. The `ngay_tao` column is a date type (**DATE**), not a character string. When running date-filtered queries in a real DBMS, pass date parameters with the proper type through your driver.

Product IDs are assumed unique. Thus, when distinguishing rows or enforcing stable ordering, **ma_san_pham** can be used.

## 4. Filtering with Comparison Operators

### 4.1. Common Operators

| SQL Operator | Meaning | Example |
|---|---|---|
| **=** | Equal to | gia_ban = 120000 |
| **<>** | Not equal to | danh_muc <> 'Điện tử' |
| **>** | Greater than | gia_ban > 100000 |
| **>=** | Greater than or equal to | gia_ban >= 100000 |
| **<** | Less than | gia_ban < 50000 |
| **<=** | Less than or equal to | gia_ban <= 50000 |

Example retrieving products priced **100,000 or higher**:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban >= 100000
ORDER BY ma_san_pham;
~~~

Based on the sample data, the result has IDs **103, 104, 105, 107**. Product 106 has a NULL price so it is **not** retained; this is explained in the NULL section.

Filter products in the `Điện tử` category:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE danh_muc = 'Điện tử'
ORDER BY ma_san_pham;
~~~

The result has IDs **103, 104, 107**.

Filter products with zero stock:

~~~sql
SELECT ma_san_pham, ten_san_pham, so_luong_ton
FROM san_pham
WHERE so_luong_ton = 0;
~~~

The result contains only **Bút gel (102)**.

### 4.2. Equality Sign vs. Assignment Sign

In SQL, equality comparison is written with **=**, not **==** as in many programming languages. Some DBMSs may accept extended operators, but **=** is the portable standard form.

~~~sql
-- Recommended syntax:
WHERE dang_ban = 1
~~~

~~~sql
-- Do not use Java/C habits:
WHERE dang_ban == 1
~~~

In languages like Java, **=** is usually the assignment operator. In SQL conditions, **=** denotes equality comparison. SQL also has separate assignment contexts, such as **SET gia_ban = 120000** in UPDATE.

### 4.3. String Values and Quotes

String values in SQL are normally enclosed in **single quotes**:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE danh_muc = 'Gia dụng';
~~~

Using double quotes for string values can cause errors or be interpreted as identifiers (column/table names) in many DBMSs. Double quotes have a distinct meaning in SQL identifier syntax.

String values are also subject to database comparison rules and **collation**. For instance, whether **'búT gel'** equals **'Bút gel'** can depend on case-sensitivity and accent-sensitivity settings. Never assume text equality behaves identically across every DBMS.

### 4.4. Filtering Decimal Numbers

If **gia_ban** is **DECIMAL/NUMERIC**, an expression like the following is semantically valid:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban >= 120000.00;
~~~

For prices, use exact decimal types and standardize parameter binding. Never store prices as strings and expect **'120000' > '90000'** to yield numeric comparison results, because string comparison and numeric comparison have different semantics.

## 5. Combining Multiple Conditions with AND

**AND** requires **every component condition** to be true for the overall expression to be TRUE.

Requirement: "Find products that are active, in stock, and priced at 100,000 or more."

~~~sql
SELECT
    ma_san_pham,
    ten_san_pham,
    gia_ban,
    so_luong_ton
FROM san_pham
WHERE dang_ban = 1
  AND so_luong_ton > 0
  AND gia_ban >= 100000
ORDER BY ma_san_pham;
~~~

Result:

| ma_san_pham | ten_san_pham | gia_ban | so_luong_ton |
|---:|---|---:|---:|
| 103 | Tai nghe | 350000 | 12 |
| 105 | Bình nước | 120000 | 20 |
| 107 | Chuột không dây | 250000 | 4 |

Why were the other products excluded?

- **101**: price below 100,000.
- **102**: out of stock and price below 100,000.
- **104**: discontinued, even though price and stock meet the conditions.
- **106**: NULL price, cannot verify price is 100,000 or more.
- **108**: price below 100,000.

Use **AND** when business rules require multiple criteria simultaneously. Putting each condition on its own line makes queries easier to read and edit.

## 6. Combining Conditions with OR

**OR** requires **at least one component condition** to be true.

For example, select products belonging to **Điện tử** or **Gia dụng**:

~~~sql
SELECT ma_san_pham, ten_san_pham, danh_muc
FROM san_pham
WHERE danh_muc = 'Điện tử'
   OR danh_muc = 'Gia dụng'
ORDER BY ma_san_pham;
~~~

The result has IDs **103, 104, 105, 106, 107**.

A product satisfying both branches of OR still appears only once per source row in a simple SELECT query. OR is not like UNION ALL and does not duplicate rows.

### 6.1. How Do AND and OR Differ?

| Expression | Meaning |
|---|---|
| A **AND** B | A is true **and** B is true |
| A **OR** B | A is true **or** B is true, possibly both |
| **NOT** A | Negates A |
| (A **OR** B) **AND** C | Must satisfy C and at least one of A/B |

Choose AND or OR based on the business question, not on which one "returns more rows".

## 7. Operator Precedence: NOT, AND, OR, and Parentheses

When combining multiple logical operators, SQL follows standard precedence:

1. **NOT**.
2. **AND**.
3. **OR**.

Comparisons and specialized operators apply according to expression grammar rules; when combining independent conditions, remembering the order above is essential.

Consider:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE danh_muc = 'Điện tử'
   OR danh_muc = 'Gia dụng'
  AND dang_ban = 1;
~~~

That statement is equivalent to grouping as:

~~~sql
WHERE danh_muc = 'Điện tử'
   OR (danh_muc = 'Gia dụng' AND dang_ban = 1)
~~~

It **still selects Bàn phím (104)** because it is in Điện tử, even though it is discontinued.

If the real intent is "active **and** in Điện tử or Gia dụng", parentheses must be used:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE (danh_muc = 'Điện tử' OR danh_muc = 'Gia dụng')
  AND dang_ban = 1
ORDER BY ma_san_pham;
~~~

The result has IDs **103, 105, 106, 107**, excluding 104 because it is no longer on sale.

**Practical rule:** whenever mixing AND and OR, add parentheses to express the exact condition grouping from the business requirement. Never rely on readers memorizing operator precedence to understand a query.

## 8. Negating with NOT

**NOT** inverts a condition's truth value: TRUE becomes FALSE, FALSE becomes TRUE; UNKNOWN remains UNKNOWN.

For example, find products **not** in the Điện tử category:

~~~sql
SELECT ma_san_pham, ten_san_pham, danh_muc
FROM san_pham
WHERE NOT (danh_muc = 'Điện tử')
ORDER BY ma_san_pham;
~~~

With the sample data, the result is **101, 102, 105, 106, 108**.

A simpler way to write it:

~~~sql
SELECT ma_san_pham, ten_san_pham, danh_muc
FROM san_pham
WHERE danh_muc <> 'Điện tử'
ORDER BY ma_san_pham;
~~~

Both expressions share the same meaning for normal comparisons. However, if **danh_muc** were NULL, both conditions would evaluate to UNKNOWN and the row would be excluded. "Not equal to a value" in SQL **does not automatically** mean "include every row missing that value".

### 8.1. Be Careful When Negating Conditions with NULL

~~~sql
SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE NOT (gia_ban >= 300000);
~~~

The result contains products with known prices below 300,000: **101, 102, 105, 107, 108**. Product **106** does not appear because **NULL >= 300000** is UNKNOWN and **NOT UNKNOWN** remains UNKNOWN.

If the business rule wants "products priced under 300,000 **or** without a price":

~~~sql
SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE gia_ban < 300000
   OR gia_ban IS NULL
ORDER BY ma_san_pham;
~~~

Now product **106** is included.

## 9. Filtering Against a Value List with IN

When comparing a column against multiple values, **IN** is usually cleaner and easier to read than a chain of ORs:

~~~sql
SELECT ma_san_pham, ten_san_pham, danh_muc
FROM san_pham
WHERE danh_muc IN ('Điện tử', 'Gia dụng')
ORDER BY ma_san_pham;
~~~

With the sample data, the result has IDs **103, 104, 105, 106, 107**.

That expression means the same as:

~~~sql
WHERE danh_muc = 'Điện tử'
   OR danh_muc = 'Gia dụng'
~~~

To find products **not** in those two categories:

~~~sql
SELECT ma_san_pham, ten_san_pham, danh_muc
FROM san_pham
WHERE danh_muc NOT IN ('Điện tử', 'Gia dụng')
ORDER BY ma_san_pham;
~~~

Result: **101, 102, 108**, all in Văn phòng phẩm.

### 9.1. The NULL Trap in NOT IN

Suppose you write:

~~~sql
-- Trap illustration:
SELECT ma_san_pham, danh_muc
FROM san_pham
WHERE danh_muc NOT IN ('Điện tử', NULL);
~~~

Any row with **danh_muc = 'Điện tử'** makes IN TRUE, so NOT IN is FALSE. For categories other than Điện tử, comparing against NULL yields UNKNOWN, causing IN and NOT IN to stay UNKNOWN. WHERE drops UNKNOWN rows. On the current dataset, that query returns zero rows.

**NOT IN with a subquery** requires even greater care:

~~~sql
-- Prone to surprising results if danh_muc in the subquery contains NULL.
SELECT s.ma_san_pham
FROM san_pham s
WHERE s.danh_muc NOT IN (
    SELECT m.ten_danh_muc
    FROM danh_muc_bi_chan m
);
~~~

To avoid this trap, ensure the inner set contains no NULLs—for example, filter **WHERE m.ten_danh_muc IS NOT NULL** if consistent with business logic. In many "no related record" problems, **NOT EXISTS** expresses intent more clearly and safely.

### 9.2. Empty IN Lists

Avoid generating SQL like **IN ()** when the application receives an empty filter list, as this syntax is rejected by many DBMSs. The application layer must decide explicitly: does an empty list mean **match no products** or **skip this filter criterion**? Those two interpretations produce completely different queries, so never pick one arbitrarily.

## 10. Filtering Ranges with BETWEEN

**BETWEEN** checks whether a value lies within a range **inclusive of both endpoints**:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban BETWEEN 50000 AND 300000
ORDER BY ma_san_pham;
~~~

The result has IDs **105 (120,000)** and **107 (250,000)**.

This condition is equivalent to two comparisons:

~~~sql
WHERE gia_ban >= 50000
  AND gia_ban <= 300000
~~~

Notes:

- **BETWEEN** is **inclusive** of both bounds, so values equal to 50,000 or 300,000 are selected.
- If the price is NULL, **gia_ban BETWEEN ...** is not TRUE, so WHERE drops the row.
- **NOT BETWEEN** likewise does not automatically include NULL values.
- For text data, BETWEEN applies the DBMS's string/collation comparison rules, unlike numeric ordering.
- Ranges must be ordered properly; **BETWEEN 300000 AND 50000** does not automatically swap endpoints for the user.

### 10.1. Prefer Half-Open Intervals for Dates and Times

If **ngay_tao** is a DATE column, querying from 2026-03-01 through the end of 2026-03-31 can use two date parameters:

~~~sql
SELECT ma_san_pham, ten_san_pham, ngay_tao
FROM san_pham
WHERE ngay_tao >= ?
  AND ngay_tao < ?
ORDER BY ngay_tao, ma_san_pham;
~~~

In a JDBC application, bind the first parameter to **2026-03-01** and the second to **2026-04-01**, both with the proper date type. That interval covers all of March without including April 1.

Using **>= start_day** paired with **< next_day** is especially helpful when the column is a **TIMESTAMP**, because you do not have to guess the exact fractional-second precision of the end of day. If data is stored with time zones or as absolute instants, define the time zone and conversion rules explicitly.

The **?** sign is a JDBC parameter placeholder, not standalone SQL that executes in any query editor. The Java example later shows how to bind parameters.

## 11. Pattern Matching Strings with LIKE

**LIKE** matches a string against a pattern, commonly using two wildcards:

| Symbol | Meaning |
|---|---|
| **%** | Zero or more arbitrary characters |
| **_** | Exactly one character per DBMS character rules |

For example, find products whose name starts with "Bút":

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ten_san_pham LIKE 'Bút%'
ORDER BY ma_san_pham;
~~~

Result: **102 (Bút gel)** and **108 (Bút bi)**.

Find products containing "bàn" anywhere in the name:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ten_san_pham LIKE '%bàn%';
~~~

Results can depend on **collation** and case-sensitivity rules. Under case-insensitive matching, the query matches **Bàn phím (104)** and **Đèn bàn (106)**. In a case-sensitive environment, **'Bàn phím'** starts with uppercase B, so the lowercase pattern **'%bàn%'** might only match Đèn bàn. If business rules require identical results across engines, standardize collation or use appropriate normalization/matching mechanisms.

A fixed pattern of two characters after "Bút ":

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ten_san_pham LIKE 'Bút __';
~~~

This pattern matches names starting with **Bút** + space + **exactly two following characters**. In the sample set, **Bút bi** matches, whereas **Bút gel** has three characters after the space and does not match. With complex Unicode or specialized collations, check how your DBMS defines a "character".

### 11.1. Distinguishing LIKE from =

~~~sql
WHERE ten_san_pham = 'Bút%'
~~~

This compares against the literal string **Bút%**, without treating % as a wildcard.

~~~sql
WHERE ten_san_pham LIKE 'Bút%'
~~~

This selects names **starting with Bút**.

### 11.2. Searching for Literal % or _ Characters

In many DBMSs, the **ESCAPE** clause specifies a character used to escape wildcards. For example, to find names containing a percent sign:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ten_san_pham LIKE '%!%%' ESCAPE '!';
~~~

In this pattern, **!%** means a literal **%**, while the outer two % signs are wildcards. No product in the sample table contains %, so the result is empty.

When a LIKE pattern comes from user input, handle **%**, **_**, and the escape character according to search requirements: did the user intend a wildcard or a literal search? Always pass the pattern via a driver parameter.

### 11.3. NOT LIKE and NULL

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ten_san_pham NOT LIKE 'Bút%';
~~~

This query selects products not starting with Bút, **provided the name is not NULL**. If a row has **ten_san_pham = NULL**, **NOT LIKE** does not evaluate to TRUE and the row disappears. Add **OR ten_san_pham IS NULL** if missing names must be included.

## 12. NULL and Three-Valued Logic in WHERE

SQL uses three-valued logic:

| Condition Value | Meaning | Does WHERE Keep the Row? |
|---|---|---|
| **TRUE** | Condition is true | Yes |
| **FALSE** | Condition is false | No |
| **UNKNOWN** | Neither known true nor false | No |

An ordinary comparison involving a NULL operand typically yields UNKNOWN:

~~~sql
-- When gia_ban = NULL:
gia_ban > 100000      -- UNKNOWN
gia_ban = 0           -- UNKNOWN
gia_ban <> 0          -- UNKNOWN
gia_ban = NULL        -- UNKNOWN
NOT (gia_ban > 0)     -- UNKNOWN
~~~

Therefore:

~~~sql
-- Does not properly find products missing a price:
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE gia_ban = NULL;
~~~

The correct form is **IS NULL**:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE gia_ban IS NULL;
~~~

The result includes **Đèn bàn (106)**.

Find products **with a known price**:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE gia_ban IS NOT NULL
ORDER BY ma_san_pham;
~~~

The result contains every ID except **106**.

### 12.1. AND and OR with UNKNOWN

Key truth-table rules:

| Expression | Result |
|---|---|
| **NOT UNKNOWN** | UNKNOWN |
| **TRUE AND UNKNOWN** | UNKNOWN |
| **FALSE AND UNKNOWN** | FALSE |
| **TRUE OR UNKNOWN** | TRUE |
| **FALSE OR UNKNOWN** | UNKNOWN |

For Đèn bàn (106), **gia_ban >= 100000** is UNKNOWN, whereas **danh_muc = 'Gia dụng'** is TRUE:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE gia_ban >= 100000
   OR danh_muc = 'Gia dụng';
~~~

Product 106 **is selected** because **UNKNOWN OR TRUE = TRUE**.

If OR is changed to AND, product 106 is excluded because **UNKNOWN AND TRUE = UNKNOWN**.

### 12.2. Do Not Turn NULL into 0 Without a Business Rule

~~~sql
SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE COALESCE(gia_ban, 0) < 50000;
~~~

This query selects both products priced **under 50,000** and products **with no price** because 0 substituted for NULL. On the sample data, it returns IDs **101, 102, 106, 108**.

If you only want products genuinely priced under 50,000:

~~~sql
SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE gia_ban < 50000
ORDER BY ma_san_pham;
~~~

The result has only **101, 102, 108**.

COALESCE is useful when business rules explicitly define how missing values should be substituted. Otherwise, turning NULL into a concrete value can distort reports.

## 13. Filtering with EXISTS When Conditions Depend on Another Table

WHERE does not only compare values within a single table; it can check **whether related rows exist or do not exist** in another table.

Suppose we add the **chi_tiet_don_hang** table:

| ma_don_hang | ma_san_pham | so_luong |
|---:|---:|---:|
| 5001 | 101 | 2 |
| 5002 | 103 | 1 |
| 5003 | 103 | 3 |
| 5004 | 105 | 1 |
| 5005 | 107 | 2 |

Requirement: "Find products that have appeared in order line items."

~~~sql
SELECT
    s.ma_san_pham,
    s.ten_san_pham
FROM san_pham s
WHERE EXISTS (
    SELECT 1
    FROM chi_tiet_don_hang c
    WHERE c.ma_san_pham = s.ma_san_pham
)
ORDER BY s.ma_san_pham;
~~~

The result has IDs **101, 103, 105, 107**.

**EXISTS** returns TRUE if the subquery produces at least one matching row, even if other columns in that row are NULL. The items in the subquery's SELECT list do not directly affect existence, so **SELECT 1** is a common convention.

To find products **that have never appeared** in order line items:

~~~sql
SELECT
    s.ma_san_pham,
    s.ten_san_pham
FROM san_pham s
WHERE NOT EXISTS (
    SELECT 1
    FROM chi_tiet_don_hang c
    WHERE c.ma_san_pham = s.ma_san_pham
)
ORDER BY s.ma_san_pham;
~~~

Result: **102, 104, 106, 108**.

### 13.1. Distinguishing EXISTS from JOIN

A JOIN normally creates one output row for each pair of matching rows. Since product 103 appears in two order line items, a direct JOIN would produce two rows for that product unless DISTINCT or grouping is applied.

EXISTS only asks **whether at least one matching row exists**, so each product in the outer table remains a single distinct row. For existence checks, EXISTS usually expresses the intent directly without needing to deduplicate JOIN output.

## 14. WHERE with JOIN: Distinguishing Row Filtering from Join Conditions

Suppose we have the **don_hang** table:

| ma_don_hang | ma_khach_hang | trang_thai |
|---:|---:|---|
| 9001 | 1 | PAID |
| 9002 | 1 | CANCELLED |
| 9003 | 2 | PENDING |

And the **khach_hang** table:

| ma_khach_hang | ten_khach_hang |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

### 14.1. INNER JOIN

~~~sql
SELECT
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE d.trang_thai = 'PAID';
~~~

Result: **An — 9001**. INNER JOIN pairs rows matching the ON condition, and WHERE retains only pairs with status PAID.

### 14.2. LEFT JOIN: Putting a Condition in ON vs. WHERE Gives Different Results

Requirement: "Display **all customers**, along with any paid order ID if present."

~~~sql
SELECT
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
ORDER BY k.ma_khach_hang;
~~~

Result:

| ten_khach_hang | ma_don_hang |
|---|---:|
| An | 9001 |
| Bình | NULL |
| Chi | NULL |

If the status filter is moved down to WHERE:

~~~sql
SELECT
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE d.trang_thai = 'PAID';
~~~

The result has only **An — 9001**. Bình has a PENDING order and gets filtered out; Chi has no orders, receives NULL for the right-side status column, so the WHERE condition evaluates to UNKNOWN and drops Chi too.

**Rule:** With OUTER JOINs, **ON** determines which rows match for joining, whereas **WHERE** filters resulting rows after the logical join step. When unmatched outer rows must be preserved, placing conditions in the right clause is crucial.

## 15. WHERE in the Logical Processing Order of SELECT

The syntactic writing order is typically:

~~~sql
SELECT ...
FROM ...
WHERE ...
GROUP BY ...
HAVING ...
ORDER BY ...;
~~~

But to understand the result, use a simple logical processing model:

~~~text
FROM / JOIN     -> form the source row set
WHERE           -> filter individual rows before grouping
GROUP BY        -> form groups (if any)
HAVING          -> filter groups (if any)
SELECT          -> select and compute output columns
ORDER BY        -> sort the final result
~~~

This is a **mental model of semantics**, not a claim that the DBMS executes steps physically in that exact sequence. The optimizer may relocate filters, push predicates into indexes, or choose another plan so long as the final result is preserved.

### 15.1. WHERE Cannot Directly Use Aggregate Functions to Filter Groups

Suppose **chi_tiet_don_hang** has the rows from section 13. Requirement: "Which products appear in at least two order line items?"

Wrong:

~~~sql
-- Invalid in a standard WHERE clause:
SELECT ma_san_pham, COUNT(*) AS so_dong
FROM chi_tiet_don_hang
WHERE COUNT(*) >= 2
GROUP BY ma_san_pham;
~~~

The aggregate `COUNT(*)` is defined per group, whereas WHERE filters individual rows **before** groups are formed.

Right:

~~~sql
SELECT ma_san_pham, COUNT(*) AS so_dong
FROM chi_tiet_don_hang
GROUP BY ma_san_pham
HAVING COUNT(*) >= 2;
~~~

Result: **ma_san_pham = 103**, **so_dong = 2**.

### 15.2. WHERE Before GROUP BY Is Still Very Useful

If you only want to sum quantities for lines with **so_luong >= 2**:

~~~sql
SELECT
    c.ma_san_pham,
    SUM(c.so_luong) AS tong_so_luong
FROM chi_tiet_don_hang c
WHERE c.so_luong >= 2
GROUP BY c.ma_san_pham
ORDER BY c.ma_san_pham;
~~~

WHERE filters out rows with quantity under 2 before SUM/GROUP BY. HAVING can also be added if you want to filter **groups after aggregation**.

## 16. Do Not Reference a SELECT Column Alias in the Same Query Block's WHERE

A common mistake:

~~~sql
-- Usually errors: WHERE cannot see the gia_sau_thue alias defined in SELECT.
SELECT
    ma_san_pham,
    gia_ban * 1.08 AS gia_sau_thue
FROM san_pham
WHERE gia_sau_thue >= 300000;
~~~

In the logical processing model, WHERE executes before the SELECT output list is named. Some dialects have exceptions, but you should not rely on them in portable SQL.

You can repeat the original expression:

~~~sql
SELECT
    ma_san_pham,
    gia_ban * 1.08 AS gia_sau_thue
FROM san_pham
WHERE gia_ban * 1.08 >= 300000;
~~~

Or use a CTE:

~~~sql
WITH bang_gia AS (
    SELECT
        ma_san_pham,
        ten_san_pham,
        gia_ban * 1.08 AS gia_sau_thue
    FROM san_pham
)
SELECT
    ma_san_pham,
    ten_san_pham,
    gia_sau_thue
FROM bang_gia
WHERE gia_sau_thue >= 300000;
~~~

In the outer query block, **gia_sau_thue** has become a column of the `bang_gia` source and can be used in WHERE.

In many DBMSs, output column aliases are allowed in the final **ORDER BY**:

~~~sql
SELECT
    ma_san_pham,
    gia_ban * 1.08 AS gia_sau_thue
FROM san_pham
ORDER BY gia_sau_thue DESC;
~~~

**WHERE** filters rows, whereas **ORDER BY** sorts result rows. Adding ORDER BY does not make an out-of-scope alias valid in WHERE.

## 17. WHERE and ORDER BY: Filtering Does Not Mean Sorting

The query:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE dang_ban = 1;
~~~

selects active products, but **guarantees no display order**. If you need results sorted by ascending price:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE dang_ban = 1
ORDER BY gia_ban ASC, ma_san_pham ASC;
~~~

Where **gia_ban = NULL** rows appear depends on the DBMS and NULLS FIRST/LAST options if supported. You can use CASE to explicitly push NULLs to the end across multiple DBMSs:

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE dang_ban = 1
ORDER BY
    CASE WHEN gia_ban IS NULL THEN 1 ELSE 0 END,
    gia_ban ASC,
    ma_san_pham ASC;
~~~

Adding **ma_san_pham** as a tie-breaker keeps ordering stable when two products share the same price.

If the application needs **the first N rows**, combine ORDER BY with the row-limiting syntax for your DBMS: LIMIT in PostgreSQL/MySQL/SQLite, TOP or OFFSET/FETCH in SQL Server, or FETCH FIRST in modern Oracle. Do not assume one row-limiting syntax runs everywhere.

## 18. WHERE in UPDATE and DELETE

WHERE is also used to **select affected rows** in update and delete statements:

~~~sql
-- Update only the product with ID 102.
UPDATE san_pham
SET so_luong_ton = 50
WHERE ma_san_pham = 102;
~~~

~~~sql
-- Syntax illustration only. Do not run real deletes without verification.
DELETE FROM san_pham
WHERE dang_ban = 0;
~~~

Take special care:

- **UPDATE without WHERE** can update every row in the table.
- **DELETE without WHERE** can delete every row in the table.
- If WHERE contains NULLs or complex AND/ORs, the affected row count may surprise you.
- In critical environments, test the condition with **SELECT** first, verify the expected row count, run within an appropriate transaction, and check the affected row count after writing.
- Also review locking policies, referential constraints, transactions, and DBMS privileges.

Example verifying the condition before updating:

~~~sql
SELECT ma_san_pham, ten_san_pham, so_luong_ton
FROM san_pham
WHERE ma_san_pham = 102;
~~~

Only after confirming the target rows match your intent should you reuse the same condition in UPDATE.

## 19. Passing Parameters into WHERE in Java JDBC

In real applications, filter values come from users or external services. Never concatenate input directly into SQL strings:

~~~java
// Unsafe and prone to quote/data-type errors:
String sql = "SELECT * FROM san_pham WHERE danh_muc = '" + input + "'";
~~~

This exposes **SQL injection** risks and breaks whenever text contains single quotes.

With JDBC, use **PreparedStatement** and **?** placeholders:

~~~java
String sql = """
    SELECT ma_san_pham, ten_san_pham, gia_ban
    FROM san_pham
    WHERE danh_muc = ?
      AND dang_ban = ?
      AND gia_ban >= ?
    ORDER BY ma_san_pham
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "Điện tử");
    statement.setInt(2, 1);
    statement.setBigDecimal(3, new java.math.BigDecimal("200000"));

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            int ma = result.getInt("ma_san_pham");
            String ten = result.getString("ten_san_pham");
            java.math.BigDecimal gia =
                result.getBigDecimal("gia_ban");

            System.out.println(ma + " - " + ten + " - " + gia);
        }
    }
}
~~~

With the sample data, the query selects **Tai nghe (103)** and **Chuột không dây (107)**. Product 104 is in Điện tử and priced above 200,000, yet **dang_ban = 0**, so it is excluded.

Benefits of prepared statements:

- Values are passed via parameterization rather than spliced into SQL syntax.
- Exact data types can be bound, such as **setBigDecimal**, **setInt**, **setDate**, or **setObject** with an explicit type.
- Easy to keep a stable query shape across varying filter inputs.

**Parameters only represent values**; they cannot substitute for table names, column names, or SQL keywords. If users can choose a sort field or search column, the application must map that choice against an **allowlist of permitted identifiers** and assemble the syntax safely.

### 19.1. Optional Filters

Suppose a search screen has an optional **category** and an optional **minimum price**. A simple approach constructs the SQL from predefined conditions, appending predicates only when the user supplies criteria; each value is still bound via PreparedStatement.

Pseudocode:

~~~text
base SQL: SELECT ... FROM san_pham WHERE 1 = 1
if category present:
    append " AND danh_muc = ?"
    bind category
if minPrice present:
    append " AND gia_ban >= ?"
    bind minPrice
append " ORDER BY ma_san_pham"
~~~

**WHERE 1 = 1** is always TRUE, simplifying appending AND clauses. It is not required WHERE syntax and is unnecessary in static SQL. When filters grow complex, use a query builder or structured logic to manage parentheses and parameter order safely.

If a criterion **is not provided**, never bind NULL to **= ?** expecting the filter to be ignored. **col = NULL** is UNKNOWN in standard SQL. "Do not filter by column" and "find rows where column is NULL" are two distinct requirements.

### 19.2. Parameterized List Filters

When using IN with a variable-length list, most PreparedStatement APIs cannot universally bind an entire list into a single **?** placeholder. Applications usually generate the matching number of **placeholders** or use DBMS-specific table/array APIs if supported.

Example with three IDs:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ma_san_pham IN (?, ?, ?);
~~~

Then bind each ID to its position. For an empty list, the application must handle it explicitly as discussed in the IN section.

## 20. Row Filtering and Performance: Which Conditions Use Indexes?

WHERE affects not only correctness, but also performance. In many cases, an **index** lets the DBMS locate matching rows quickly without scanning the entire table.

For example, with an appropriate index on **ma_san_pham**, the query:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ma_san_pham = 107;
~~~

can use it to locate the target row faster.

Whether the DBMS **actually chooses an index** depends on data volume, statistics, selectivity, index structure, and the optimizer. Never assume that simply using `=` in WHERE guarantees an index scan.

### 20.1. Avoid Unnecessary Transformations on Columns in Filter Conditions

Suppose the product table has an index on **gia_ban**. Two expressions may serve similar goals yet differ in index usability:

~~~sql
-- Usually more favorable for range searches on a raw-column index.
SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE gia_ban >= 100000;
~~~

~~~sql
-- Computing on the column can prevent a regular index from being used directly.
SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE gia_ban * 1.10 >= 110000;
~~~

If an operation can be algebraically rewritten **without changing types, rounding, or NULL semantics**, keeping the raw column bare makes optimization easier. However, never rewrite arithmetic blindly if numeric types, rounding, or precision could diverge.

A date/time example:

~~~sql
-- Pattern that can support a range scan on a ngay_tao index.
WHERE ngay_tao >= ?
  AND ngay_tao < ?
~~~

versus calling a month/year extraction function on the column inside WHERE. Wrapping a column in a function can hinder a standard index, though some DBMSs support **functional/expression indexes** or specialized optimizations.

### 20.2. LIKE and Prefixes

~~~sql
WHERE ten_san_pham LIKE 'Bút%'
~~~

Patterns with a fixed prefix can sometimes leverage an appropriate index, depending on collation and index type.

~~~sql
WHERE ten_san_pham LIKE '%bút%'
~~~

Patterns starting with % rarely use a standard B-tree index for prefix lookup. For full-text search over large datasets, evaluate indexes or search engines suited to your DBMS.

### 20.3. Do Not Add Too Many Conditions on Guesswork

Adding more AND conditions does not automatically make a query faster, since the DBMS still evaluates selectivity and access paths. Queries with OR across multiple columns can also affect index usage. When performance matters, inspect **EXPLAIN** or your DBMS's execution plan tool, compare estimated vs. actual row counts, and measure on realistic data scales.

The first priority is **semantic correctness**; only then optimize and measure performance. Never alter filter logic merely to force an index if that change alters the result.

## 21. Common Mistakes When Using WHERE

| Mistake / Misconception | Consequence | Correct Syntax or Thinking |
|---|---|---|
| Using **==** out of programming habit | Non-portable, usually a syntax error | Use **=** |
| Using **email = NULL** | Condition is UNKNOWN | Use **email IS NULL** |
| Using **email <> NULL** | Condition is UNKNOWN | Use **email IS NOT NULL** |
| Omitting parentheses in AND/OR | Filters the wrong group of rows | Parenthesize condition groups explicitly |
| Using **BETWEEN** and forgetting endpoints are included | Extra or missing boundary rows | Use >= and <= when explicit clarity helps |
| Using **BETWEEN** on TIMESTAMP up to midnight 00:00 | Misses end-of-day records | Use >= start day and < next day |
| Using **LIKE** when exact equality is meant | Wildcards can broaden matches | Use **=** for exact equality |
| Using **NOT IN** with a subquery containing NULL | Can return no expected rows | Filter out NULL or consider NOT EXISTS |
| Writing **WHERE COUNT(*) > ...** | Aggregates do not exist at the WHERE step | Use HAVING |
| Using a SELECT alias in same-level WHERE | Usually fails name resolution | Repeat expression or use CTE/subquery |
| Putting a right-side LEFT JOIN filter in WHERE | Eliminates unmatched left rows | Put appropriate join predicates in ON |
| Treating **NULL** as **0** or empty string | Corrupts missing-data semantics | Use IS NULL; only COALESCE when business rules allow |
| Forgetting WHERE in UPDATE/DELETE | Can modify or delete every row | Verify with SELECT and check row counts before writing |
| Concatenating user input strings into SQL | SQL injection or quote errors | Use PreparedStatement and bind parameters |
| Assuming WHERE sorts results | Output order is indeterminate | Add ORDER BY |
| Believing the left side of AND always executes first | Errors or surprises when the optimizer reorders predicates | Write safe expressions without relying on physical order |

## 22. Practice Exercises

Use the **san_pham** table from section 3 for exercises 1 to 8, and the corresponding tables from earlier sections for exercises 9–10.

### Exercise 1 — Filtering with Comparisons

Write a query retrieving the ID, name, and price of products with **gia_ban <= 50000**. Predict which IDs are selected.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban <= 50000
ORDER BY ma_san_pham;
~~~

Result: **101, 102, 108**. Product 106 has a NULL price so it is not kept.

</details>

### Exercise 2 — Combining AND

Retrieve products that are **active**, **in stock**, and **priced under 300,000**.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE dang_ban = 1
  AND so_luong_ton > 0
  AND gia_ban < 300000
ORDER BY ma_san_pham;
~~~

Result: **101, 105, 107, 108**. Product 102 is out of stock; 106 has no price; 103 costs 350,000; 104 is discontinued.

</details>

### Exercise 3 — Parentheses and OR

Requirement: "Retrieve active products in **Điện tử** or **Gia dụng**." Which option is right?

~~~sql
-- A
WHERE danh_muc = 'Điện tử'
   OR danh_muc = 'Gia dụng'
  AND dang_ban = 1
~~~

~~~sql
-- B
WHERE (danh_muc = 'Điện tử' OR danh_muc = 'Gia dụng')
  AND dang_ban = 1
~~~

<details>
<summary>Answer Hint</summary>

**B matches the intent.** In A, AND has higher precedence than OR, so Điện tử products are kept even if discontinued. B returns **103, 105, 106, 107**.

</details>

### Exercise 4 — IN

Write a query retrieving products in Văn phòng phẩm or Gia dụng.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE danh_muc IN ('Văn phòng phẩm', 'Gia dụng')
ORDER BY ma_san_pham;
~~~

Result: **101, 102, 105, 106, 108**.

</details>

### Exercise 5 — BETWEEN

Retrieve products priced **from 120,000 to 350,000**, inclusive of both endpoints.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban BETWEEN 120000 AND 350000
ORDER BY ma_san_pham;
~~~

Result: **103, 105, 107**. Prices equal to 120,000 or 350,000 are both kept.

</details>

### Exercise 6 — LIKE

Retrieve products whose name **starts with "Bút"**.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE ten_san_pham LIKE 'Bút%'
ORDER BY ma_san_pham;
~~~

Result: **102, 108**.

</details>

### Exercise 7 — NULL

Requirement: "Retrieve products priced at 100,000 or more **or without a specified price**."

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, ten_san_pham, gia_ban
FROM san_pham
WHERE gia_ban >= 100000
   OR gia_ban IS NULL
ORDER BY ma_san_pham;
~~~

Result: **103, 104, 105, 106, 107**. Writing **gia_ban = NULL** on the OR branch will not achieve this intent.

</details>

### Exercise 8 — Negation

Does the following query select product 106?

~~~sql
SELECT ma_san_pham
FROM san_pham
WHERE NOT (gia_ban > 50000);
~~~

<details>
<summary>Answer Hint</summary>

**No.** For product 106, NULL `gia_ban` makes **gia_ban > 50000** = UNKNOWN. **NOT UNKNOWN** remains UNKNOWN, so WHERE drops the row. The selected IDs are **101, 102, 108**.

</details>

### Exercise 9 — WHERE and HAVING

From the **chi_tiet_don_hang** table, write a query counting how many detail lines each product has and displaying only products appearing in **at least two lines**.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT ma_san_pham, COUNT(*) AS so_dong
FROM chi_tiet_don_hang
GROUP BY ma_san_pham
HAVING COUNT(*) >= 2;
~~~

Result: **ma_san_pham = 103, so_dong = 2**. Do not put COUNT(*) directly in WHERE because WHERE filters individual rows before GROUP BY.

</details>

### Exercise 10 — LEFT JOIN

Retrieve all customers and their PAID order IDs, including customers with no PAID orders.

<details>
<summary>Answer Hint</summary>

~~~sql
SELECT k.ten_khach_hang, d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
ORDER BY k.ma_khach_hang;
~~~

With the data in section 14, the result is **An — 9001**, **Bình — NULL**, **Chi — NULL**. Putting the status predicate inside ON lets LEFT JOIN keep customers without matching orders.

</details>

### Exercise 11 — Describing a Real-World Filter

An application has search fields: **product name keyword**, **optional category**, **minimum price**, **maximum price**, **active products only**. List what needs to be handled when translating these filters into WHERE.

<details>
<summary>Answer Hint</summary>

- Product name: use LIKE with an appropriate pattern, deciding how to handle user-entered **%** and **_** characters.
- Category: add **danh_muc = ?** when selected; omit the condition if unselected rather than binding NULL to equality.
- Min/max price: bind numeric values with the proper type, clarifying **>=**, **<=**, and endpoint inclusivity.
- Active only: use **dang_ban = 1** per the sample table convention.
- Independent criteria are normally joined with **AND**, using OR groups if the user selects multiple categories or keywords.
- Use PreparedStatement; never concatenate input values directly into SQL.
- Decide whether NULL-priced products should be kept or excluded, and test empty-filter cases.
- If results are paginated, add a deterministic ORDER BY and DBMS-appropriate pagination syntax.

</details>

## 23. Capstone Scenario: Writing WHERE from a Business Requirement

Suppose the store needs a report:

> "Find products that are **active**, **in stock**, priced **between 100,000 and 400,000**, in **Điện tử or Gia dụng**. Display highest price first, breaking ties by ascending product ID."

Break the requirement down into clauses:

| Requirement | SQL Condition |
|---|---|
| Active | dang_ban = 1 |
| In stock | so_luong_ton > 0 |
| Price from 100,000 to 400,000 | gia_ban BETWEEN 100000 AND 400000 |
| Điện tử or Gia dụng | danh_muc IN ('Điện tử', 'Gia dụng') |
| Price descending, ID ascending | ORDER BY gia_ban DESC, ma_san_pham ASC |

Complete query:

~~~sql
SELECT
    ma_san_pham,
    ten_san_pham,
    danh_muc,
    gia_ban,
    so_luong_ton
FROM san_pham
WHERE dang_ban = 1
  AND so_luong_ton > 0
  AND gia_ban BETWEEN 100000 AND 400000
  AND danh_muc IN ('Điện tử', 'Gia dụng')
ORDER BY gia_ban DESC, ma_san_pham ASC;
~~~

Result:

| ma_san_pham | ten_san_pham | danh_muc | gia_ban | so_luong_ton |
|---:|---|---|---:|---:|
| 103 | Tai nghe | Điện tử | 350000 | 12 |
| 107 | Chuột không dây | Điện tử | 250000 | 4 |
| 105 | Bình nước | Gia dụng | 120000 | 20 |

Here, the WHERE clause excluded Bàn phím (104) because it is discontinued, Đèn bàn (106) because its price is unspecified, and Văn phòng phẩm products because they are outside the requested categories.

If the requirement changes to "also include products without a price", simply replace the price condition with an explicitly parenthesized group:

~~~sql
WHERE dang_ban = 1
  AND so_luong_ton > 0
  AND (gia_ban BETWEEN 100000 AND 400000 OR gia_ban IS NULL)
  AND danh_muc IN ('Điện tử', 'Gia dụng')
~~~

Then Đèn bàn (106) is added to the result. When sorting, specify where NULL should appear if identical output across DBMSs is desired.

## 24. Final Takeaways

1. **WHERE filters rows**: only TRUE keeps a row; both FALSE and UNKNOWN are excluded from the result.
2. Use **=**, **<>**, **>**, **>=**, **<**, **<=** for comparisons; use **IN**, **BETWEEN**, and **LIKE** where appropriate.
3. **AND** requires all conditions true, **OR** requires at least one true, and **NOT** negates a condition; use **parentheses** whenever mixing AND and OR.
4. **NULL is not 0 or FALSE**. Use **IS NULL** to find missing values and **IS NOT NULL** to find present values.
5. **NOT IN** with a subquery containing NULL can yield unexpected results. For "no related record" checks, consider **NOT EXISTS**.
6. **WHERE filters before GROUP BY**; **HAVING filters after GROUP BY**. Do not use aggregate functions in a standard WHERE clause to filter groups.
7. **WHERE and JOIN ... ON** play different roles, especially with LEFT JOIN.
8. **WHERE guarantees no row order**. To sort output, add ORDER BY.
9. When filter values come from users, use **prepared statements and parameterization** for both safety and type accuracy.
10. First make sure the query **returns the exact rows required by business logic**; only then examine indexes, execution plans, and performance tuning.

### Further Reference

When applying these concepts to a specific product, consult the official documentation for **PostgreSQL (SELECT, WHERE, Comparison Functions and Operators)**, **MySQL (SELECT Statement, Comparison Functions, LIKE)**, **Microsoft SQL Server / Transact-SQL (SELECT — WHERE, Search Condition)**, **Oracle Database SQL Language Reference (Conditions, SELECT)**, and **SQLite (SELECT, Expressions)**. These systems share the same SQL foundation while differing in data types, collations, functions, parameter syntax, and specific features; always verify against your exact DBMS version and driver.
