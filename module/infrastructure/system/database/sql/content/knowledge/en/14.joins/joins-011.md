# JOINs with NULLs, Duplicate Keys, and Missing Referential Data in SQL

> **Module:** Database SQL  
> **Chapter:** Table Joins  
> **Lesson:** JOINs with NULLs, Duplicate Keys, and Missing Referential Data

When connecting tables with **JOIN**, a query must not only be syntactically valid—it must accurately reflect the **data relationships**. A key column containing **NULL**, a customer ID absent from the customers table, or an unexpectedly duplicated key can drop rows, introduce NULL rows, or multiply metrics severalfold. These bugs are especially dangerous in revenue reporting, authorization checks, data synchronization, and integrity audits.

This lesson focuses on three tightly linked scenarios:

1. **NULL in JOIN conditions:** why two NULL values do not match under the **=** operator, and how INNER/OUTER JOINs handle unmatched rows.
2. **Duplicate keys:** why a single key value appearing multiple times can create multiple pairs of rows, causing wrong counts and sums.
3. **Missing references:** when a row has a foreign key pointing to a non-existent parent key, how to detect and handle it through queries, constraints, or ingestion pipelines.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of the **ON condition** and the rule that a row pair matches only when the condition evaluates to **TRUE**.
- Distinguish **pre-existing NULLs in data** from **NULLs generated to pad rows in an OUTER JOIN**.
- Predict the results of **INNER JOIN**, **LEFT JOIN**, **RIGHT JOIN**, and **FULL OUTER JOIN** when two tables have NULL keys or keys missing from the other table.
- Calculate row counts when keys repeat, especially in **one-to-many** and **many-to-many** relationships.
- Detect **orphan records**, missing key values, and rule-violating duplicate keys with SQL.
- Properly use **COUNT(*)**, **COUNT(column)**, **COUNT(DISTINCT ...)**, **EXISTS/NOT EXISTS**, and pre-JOIN aggregation when needed.
- Distinguish placing filter conditions in **ON** vs. **WHERE**, especially in LEFT JOINs.
- Understand the roles of **PRIMARY KEY**, **UNIQUE**, **FOREIGN KEY**, and **NOT NULL**, as well as their limitations when ingested data is unchecked.
- Recognize dialect differences regarding NULL-safe comparisons and FULL OUTER JOIN support.

## 2. Sample Data Model

We use two primary tables:

**khach_hang**

| ma_khach_hang | ten_khach_hang |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

Assume **ma_khach_hang** is the primary key (**PRIMARY KEY**), so in this clean customers table each ID appears at most once and is never NULL.

**don_hang**

| ma_don_hang | ma_khach_hang | trang_thai | tong_tien |
|---:|---:|---|---:|
| 101 | 1 | PAID | 200000 |
| 102 | 1 | PENDING | 150000 |
| 103 | 2 | PAID | 300000 |
| 104 | NULL | CANCELLED | 90000 |
| 105 | 999 | PAID | 500000 |
| 106 | 2 | PAID | NULL |

Assume **ma_don_hang** is the primary key of the orders table; **ma_khach_hang** in orders references the customer; **tong_tien** is nullable.

Three scenarios are planted intentionally in the sample data:

- **Order 104:** customer ID is **NULL**, meaning no customer reference value is set yet.
- **Order 105:** customer ID is **999**, yet `khach_hang` has no customer 999. This is an **orphan reference**.
- **Order 106:** has a valid customer (ID 2), yet **tong_tien = NULL**, helping distinguish a real matched row from an OUTER JOIN NULL-padded row.

**Important note:** if the orders table has an **enforced FOREIGN KEY** pointing to customers' primary key, a record referencing 999 normally could not be inserted like this. The sample dataset **illustrates dirty ingested data**, such as staging tables, pre-constraint data, data loaded while constraint checks were disabled, or a database without declared relationships. Orphan data should never be treated as normal when referential integrity is properly enforced.

### 2.1. Hypothetical Schema Before FOREIGN KEY Enforcement

~~~sql
CREATE TABLE khach_hang (
    ma_khach_hang INTEGER PRIMARY KEY,
    ten_khach_hang VARCHAR(100) NOT NULL
);

CREATE TABLE don_hang (
    ma_don_hang INTEGER PRIMARY KEY,
    ma_khach_hang INTEGER,
    trang_thai VARCHAR(20) NOT NULL,
    tong_tien DECIMAL(12, 2)
);
~~~

This uses fairly standard SQL syntax; numeric type definitions, table creation syntax, and constraints vary slightly by DBMS. Because there is **no FOREIGN KEY yet** on `don_hang`, we can observe reference 999 to practice anomaly detection.

### 2.2. Three Concepts to Distinguish Before Joining

| Concept | Example | Interpretation |
|---|---|---|
| Primary key | `khach_hang.ma_khach_hang` | Uniquely identifies one customer |
| Referencing/foreign key | `don_hang.ma_khach_hang` | Value used to link an order to a customer |
| JOIN condition | `d.ma_khach_hang = k.ma_khach_hang` | Rule forming matched pairs across two tables |

A column **used logically as a foreign key** does not necessarily have a **FOREIGN KEY** constraint declared and enforced. A JOIN can still be written even when the DBMS does not know about or enforce that relationship.

---

## 3. JOIN Operates on Row Pairs

For the condition:

~~~sql
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
~~~

picture SQL evaluating candidate row pairs from both sources:

~~~text
Customer 1 (An)     + Order 101 (customer ID 1)    -> match
Customer 1 (An)     + Order 102 (customer ID 1)    -> match
Customer 1 (An)     + Order 103 (customer ID 2)    -> no match
Customer 2 (Bình)   + Order 103 (customer ID 2)    -> match
Customer 2 (Bình)   + Order 106 (customer ID 2)    -> match
Any customer        + Order 104 (customer ID NULL) -> no match with =
Any customer        + Order 105 (customer ID 999)  -> no match
~~~

In standard SQL, the **ON** condition uses three-valued logic (**TRUE**, **FALSE**, **UNKNOWN**). A pair of rows counts as a **match** only when the ON expression evaluates to **TRUE**.

If the condition evaluates to **FALSE** or **UNKNOWN**, that pair is not selected as a match. Next, the JOIN type determines whether **unmatched rows** on the left/right side are preserved by padding with NULL.

**INNER JOIN** keeps matched pairs. **LEFT/RIGHT/FULL OUTER JOIN** add rules for preserving unmatched rows.

## 4. NULL in ON Conditions: Why Doesn't Equality Match?

Suppose:

~~~sql
d.ma_khach_hang = k.ma_khach_hang
~~~

When **d.ma_khach_hang = NULL**, comparing it against customer ID 1, 2, 3, or 4 does not yield a definite FALSE—it yields **UNKNOWN**.

Typical truth table results:

| Condition | Logical result |
|---|---|
| `1 = 1` | TRUE |
| `1 = 2` | FALSE |
| `NULL = 1` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> 1` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `1 IS NULL` | FALSE |

**NULL = NULL is not TRUE.** Two missing values are not evidence that two known values are equal.

Consequence for JOIN:

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
JOIN don_hang d
    ON k.ma_khach_hang = d.ma_khach_hang;
~~~

Order 104 has a NULL customer ID, so **it joins with no customer**. Nor will it automatically join with a customer row whose key is NULL under **=**, if the design allows NULLs on both sides.

### 4.1. Do Not Use = NULL to Find Missing Keys

~~~sql
-- Wrong intent:
SELECT ma_don_hang
FROM don_hang
WHERE ma_khach_hang = NULL;
~~~

Right way:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE ma_khach_hang IS NULL;
~~~

Result on the sample set: **104**.

To exclude orders without a customer ID:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE ma_khach_hang IS NOT NULL;
~~~

Result: **101, 102, 103, 105, 106**.

### 4.2. NULL Keys and Non-Existent Keys Are Two Different Errors

- **Order 104:** has no reference key yet; the target customer cannot be known from this column alone.
- **Order 105:** has a concrete reference key **999**, yet no corresponding customer exists.

Do not lump both together simply as "NULL in JOIN" and handle them identically. One lacks a **key value**; the other has an **invalid key value relative to the parent source**. They may require different data-remediation policies.

## 5. INNER JOIN: Only Matching Pairs

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang,
    d.trang_thai,
    d.tong_tien
FROM khach_hang k
INNER JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang, d.ma_don_hang;
~~~

Result:

| ma_khach_hang | ten_khach_hang | ma_don_hang | trang_thai | tong_tien |
|---:|---|---:|---|---:|
| 1 | An | 101 | PAID | 200000 |
| 1 | An | 102 | PENDING | 150000 |
| 2 | Bình | 103 | PAID | 300000 |
| 2 | Bình | 106 | PAID | NULL |

There are **4 rows**:

- Customer 1 pairs with orders 101 and 102.
- Customer 2 pairs with orders 103 and 106.
- Customers 3 and 4 have no orders and do not appear.
- Order 104 (NULL key) and order 105 (key 999) find no customer and do not appear.

**INNER JOIN does not modify or delete base records.** It only excludes unmatched pairs from the **query result**. Records 104 and 105 remain in `don_hang`.

### 5.1. JOIN Does Not Mean "Each Left Row Takes at Most One Right Row"

An INNER JOIN on customer ID can return **multiple rows per customer**, because the foreign key in orders is allowed to repeat across multiple orders. That is a valid **one-to-many** relationship, not necessarily an error.

Only when business logic requires **one row per customer** should you aggregate, use EXISTS, or select a single representative record—rather than expecting INNER JOIN to limit row counts by itself.

## 6. LEFT JOIN: Keeping Every Row on the Left Side

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang,
    d.tong_tien
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang, d.ma_don_hang;
~~~

Result:

| ma_khach_hang | ten_khach_hang | ma_don_hang | tong_tien |
|---:|---|---:|---:|
| 1 | An | 101 | 200000 |
| 1 | An | 102 | 150000 |
| 2 | Bình | 103 | 300000 |
| 2 | Bình | 106 | NULL |
| 3 | Chi | NULL | NULL |
| 4 | Dũng | NULL | NULL |

There are **6 rows**: the four matched rows from INNER JOIN plus the two customers without orders.

For **Chi** and **Dũng**, columns from **d** are padded with NULL because no orders matched. For **Bình**, however, order **106** is a real record: **d.ma_don_hang = 106**, while **d.tong_tien = NULL** was already NULL in the source table.

This is a critical lesson: **you cannot use a nullable right-side column to conclude with certainty that "no JOIN row matched".**

### 6.1. Identifying Unmatched Rows Using a NOT NULL Key on the Right Table

Since **d.ma_don_hang** is a NOT NULL primary key:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE d.ma_don_hang IS NULL
ORDER BY k.ma_khach_hang;
~~~

Result: **Chi (3)** and **Dũng (4)**.

The condition **d.ma_don_hang IS NULL** is safe for this intent because every real order row has a non-NULL `ma_don_hang`. A NULL in that column after LEFT JOIN signals that no matching order row exists.

If replaced with:

~~~sql
WHERE d.tong_tien IS NULL
~~~

then **Bình (2)** would also appear because order 106 is real yet lacks a total amount. The query would misclassify Bình as having no orders.

### 6.2. One Left Row Can Still Appear Multiple Times

LEFT JOIN keeps **at least one row per left row** (absent further `WHERE` filtering), but does not guarantee **at most one row**. Customer An has two orders and therefore appears twice, not once.

## 7. RIGHT JOIN: Keeping Every Row on the Right Side

If we reverse which side is preserved:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang,
    d.ma_khach_hang AS ma_khach_trong_don
FROM khach_hang k
RIGHT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY d.ma_don_hang;
~~~

Result:

| ma_khach_hang | ten_khach_hang | ma_don_hang | ma_khach_trong_don |
|---:|---|---:|---:|
| 1 | An | 101 | 1 |
| 1 | An | 102 | 1 |
| 2 | Bình | 103 | 2 |
| NULL | NULL | 104 | NULL |
| NULL | NULL | 105 | 999 |
| 2 | Bình | 106 | 2 |

There are **6 rows** because every order is preserved, including orders 104 and 105 that found no customer.

Notable points:

- Order **104**: **k.ma_khach_hang is NULL** from failing to match; **d.ma_khach_hang is NULL** from the order data itself.
- Order **105**: **k.ma_khach_hang is NULL** from failing to match; **d.ma_khach_hang = 999** reveals the invalid reference ID.

RIGHT JOIN can generally be rewritten as **LEFT JOIN** by swapping the two tables:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang,
    d.ma_khach_hang AS ma_khach_trong_don
FROM don_hang d
LEFT JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang
ORDER BY d.ma_don_hang;
~~~

Placing the orders table on the left is usually easier to read when the goal is **keeping all orders**. Moreover, RIGHT JOIN support in older SQLite versions is limited; switching to LEFT JOIN improves portability.

## 8. FULL OUTER JOIN: Keeping Both Sides

FULL OUTER JOIN preserves:

1. All matched row pairs.
2. Unmatched left-side rows (right columns padded with NULL).
3. Unmatched right-side rows (left columns padded with NULL).

~~~sql
SELECT
    k.ma_khach_hang AS ma_khach_trong_bang_khach,
    k.ten_khach_hang,
    d.ma_don_hang,
    d.ma_khach_hang AS ma_khach_trong_don
FROM khach_hang k
FULL OUTER JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

With **4 matched pairs**, **2 customers without orders**, and **2 orders without customers**, FULL OUTER JOIN returns **8 rows**.

| Row category | Examples | Row count |
|---|---|---:|
| Matched on both sides | 1–101, 1–102, 2–103, 2–106 | 4 |
| Customers table only | 3–NULL, 4–NULL | 2 |
| Orders table only | NULL–104, NULL–105 | 2 |
| **Total** | | **8** |

**Portability:** PostgreSQL and SQL Server support FULL OUTER JOIN; Oracle Database supports it too. MySQL lacks direct FULL OUTER JOIN syntax in mainstream versions; SQLite supports RIGHT/FULL OUTER JOIN starting from **3.39.0**. When unsupported by a DBMS, it can be emulated with LEFT JOIN plus unmatched rows from the other side, paying careful attention to **UNION ALL**, non-null anti-join check keys, and duplicate keys. Never blindly convert FULL JOIN into two INNER JOINs or an unguarded UNION that can lose or collapse rows.

### 8.1. Finding Unmatched Cases on Both Sides

On a DBMS supporting FULL OUTER JOIN:

~~~sql
SELECT
    k.ma_khach_hang AS ma_khach,
    d.ma_don_hang,
    d.ma_khach_hang AS ma_khach_trong_don
FROM khach_hang k
FULL OUTER JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE k.ma_khach_hang IS NULL
   OR d.ma_don_hang IS NULL;
~~~

The result catches: **customer 3**, **customer 4**, **order 104**, **order 105**. The detection condition uses two assumed NOT NULL primary keys, so NULL in either key means no matching row exists.

### 8.2. Quick Comparison of JOIN Types

| Type | Matched rows | Left-only rows | Right-only rows |
|---|---|---|---|
| INNER JOIN | Kept | Dropped | Dropped |
| LEFT JOIN | Kept | Kept | Dropped |
| RIGHT JOIN | Kept | Dropped | Kept |
| FULL OUTER JOIN | Kept | Kept | Kept |

This table describes **row retention** by the JOIN operation before any outer-level WHERE clauses. If a subsequent WHERE clause runs, even rows preserved by OUTER JOIN can be filtered out.

## 9. ON and WHERE Differ When Working with OUTER JOINs

This is a very common production bug.

Requirement:

> **List all customers, along with their paid orders if any; keep customers who have no PAID orders.**

### 9.1. Putting the Status Condition in ON

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang,
    d.trang_thai
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
ORDER BY k.ma_khach_hang, d.ma_don_hang;
~~~

Result:

| Customer | PAID order | Notes |
|---|---:|---|
| An | 101 | PENDING order 102 is not matched |
| Bình | 103 | PAID |
| Bình | 106 | PAID |
| Chi | NULL | No PAID orders |
| Dũng | NULL | No PAID orders |

There are **5 rows**. The PAID condition inside ON determines **which orders count as matching**, while LEFT JOIN still keeps customers with no matching order.

### 9.2. Moving the Condition Down to WHERE

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE d.trang_thai = 'PAID'
ORDER BY k.ma_khach_hang, d.ma_don_hang;
~~~

Only **An–101**, **Bình–103**, and **Bình–106** remain (3 rows).

For Chi and Dũng, **d.trang_thai** is NULL from LEFT JOIN padding. **NULL = 'PAID'** evaluates to **UNKNOWN**; WHERE keeps only TRUE, so both customers are dropped.

The output effectively becomes an INNER JOIN filtered by PAID, violating the requirement to keep all customers.

### 9.3. Is Adding OR d.ma_don_hang IS NULL Always Equivalent to ON?

You may encounter:

~~~sql
WHERE d.trang_thai = 'PAID'
   OR d.ma_don_hang IS NULL
~~~

This **is not always equivalent** to putting the status condition in ON.

For example, suppose a customer has **only one PENDING order** and no PAID orders. A key-based LEFT JOIN still matches the PENDING row, so **d.ma_don_hang is not NULL**. WHERE then drops the PENDING row; that customer **disappears**, even though the requirement was to keep every customer.

Putting the PAID criterion in ON, or using a properly filtered subquery, directly expresses "keep customer, attach PAID orders if any".

### 9.4. Does a Condition Belong to the Relationship or the Result?

Ask yourself:

- **Does the condition decide whether two rows should pair together?** Usually belongs in ON.
- **Does the condition decide whether the final post-join row should remain?** Usually belongs in WHERE.
- **Must unmatched rows on the OUTER JOIN side be kept?** Avoid filtering them out with conditions that do not return TRUE when the other side is NULL.

With INNER JOIN, many predicates can move between ON and WHERE equivalently, yet with OUTER JOIN you must be especially careful.

## 10. Duplicate Keys: Why Can a JOIN Multiply Rows?

Standard SQL queries use **multiset (bag) semantics**: each matching row can contribute to multiple output combinations. JOIN does not deduplicate automatically.

Suppose an import staging table **khach_hang_nhap** has a duplicate-ID error:

| ma_khach_hang | ten_khach_hang |
|---:|---|
| 1 | An |
| 2 | Bình |
| 2 | Bình (re-imported record) |

And the orders table has:

| ma_don_hang | ma_khach_hang |
|---:|---:|
| 101 | 1 |
| 102 | 1 |
| 103 | 2 |
| 106 | 2 |

If you JOIN:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang_nhap k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY d.ma_don_hang, k.ten_khach_hang;
~~~

The result will have:

| Customer from import source | Order | Occurrences |
|---|---|---:|
| An (ID 1) | 101 | 1 |
| An (ID 1) | 102 | 1 |
| Bình (ID 2) | 103 | 1 |
| Bình (re-imported record, ID 2) | 103 | 1 |
| Bình (ID 2) | 106 | 1 |
| Bình (re-imported record, ID 2) | 106 | 1 |

Total **6 rows**, even though the orders table only has four matching order IDs.

Because each order with customer ID 2 matches **two rows** with ID 2 in the imported customers table, orders 103 and 106 each generate **two result rows**.

### 10.1. Formula for Matching Pairs per Key

Suppose for a specific key value **v**:

- The left table has **L(v)** rows with key v.
- The right table has **R(v)** rows with key v.

When joining on **a.key = b.key** with **non-NULL v**, the number of matched pairs produced by that key is:

\[
L(v) \times R(v)
\]

Example:

| Key | Left rows | Right rows | INNER JOIN pairs |
|---|---:|---:|---:|
| 1 | 1 | 2 | 2 |
| 2 | 2 | 2 | 4 |
| 3 | 1 | 0 | 0 |
| 4 | 0 | 3 | 0 |
| **Total matched** | | | **6** |

If a key has **3 rows on the left** and **4 rows on the right**, JOIN generates **12 pairs**, not 3, 4, or 7 rows.

For NULL keys, ordinary **=** creates no matches, so multiplication does not apply directly as with a normal key v. If using a specialized operator treating two NULLs as equal, the output multiplies by the NULL counts on both sides.

### 10.2. Valid Key Repetition vs. Erroneous Key Duplication

**Repeated key values are not always bugs.** It depends on the relationship.

- **Customer 1 has two orders:** `don_hang.ma_khach_hang` appears twice, completely valid in a one-customer–many-orders relationship.
- **Customer 2 appears twice in a customers table requiring one ID per customer:** a bug, because that column should be a primary/UNIQUE key.
- **Order details repeat the same `ma_don_hang` multiple times:** valid when each row is a different product, provided the detail table's real key (e.g., `ma_don_hang + so_dong`) is enforced.
- **Many-to-many junction table:** each key repeats on its side by design; a proper composite key is required.

Before labeling something a "duplicate", identify the **candidate keys** and the grain of each table.

## 11. One-to-One, One-to-Many, and Many-to-Many Relationships

| Relationship | Example | Effect during JOIN |
|---|---|---|
| **One-to-one** | A customer and an extended profile with a UNIQUE key | Each left row matches at most one right row |
| **One-to-many** | One customer has many orders | One customer can appear across multiple rows |
| **Many-to-many** | An order has many products and a product is in many orders | Must go through a junction/detail table; row counts can be large |
| **Wrong join key** | Joining only on matching customer names | Produces false pairs and can multiply rows |

Example:

~~~sql
SELECT
    k.ma_khach_hang,
    d.ma_don_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

Here, clean data still generates multiple rows per customer because the orders table has a repeating referencing key. That is not a sign of a "broken" JOIN.

**One row in a JOIN output represents one matched pair of source rows**, unless the query also aggregates or deduplicates. Thus, establish the desired **grain** before writing SELECT and GROUP BY.

## 12. Detecting Duplicate Keys with GROUP BY and HAVING

If source table **khach_hang_nhap** is expected to have only one row per customer ID:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_lan_xuat_hien
FROM khach_hang_nhap
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang
HAVING COUNT(*) > 1
ORDER BY so_lan_xuat_hien DESC, ma_khach_hang;
~~~

Result on the dirty data from Section 10: **ma_khach_hang = 2**, **so_lan_xuat_hien = 2**.

To retrieve all full rows sharing duplicate keys for inspection:

~~~sql
WITH khoa_trung AS (
    SELECT ma_khach_hang
    FROM khach_hang_nhap
    WHERE ma_khach_hang IS NOT NULL
    GROUP BY ma_khach_hang
    HAVING COUNT(*) > 1
)
SELECT k.*
FROM khach_hang_nhap k
JOIN khoa_trung t
    ON t.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang, k.ten_khach_hang;
~~~

Rows with key 2 are returned for review. If the staging table has its own surrogate row ID (such as **id_nhap**), select it too so identical rows can be distinguished.

### 12.1. NULL Keys Also Need Their Own Check

GROUP BY groups NULL-key rows into one bucket. However, NULL keys do not match each other under **=** in a JOIN. You can split checks into:

~~~sql
-- Rows missing a key:
SELECT *
FROM khach_hang_nhap
WHERE ma_khach_hang IS NULL;
~~~

and:

~~~sql
-- Keys with repeated values:
SELECT ma_khach_hang, COUNT(*) AS so_dong
FROM khach_hang_nhap
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang
HAVING COUNT(*) > 1;
~~~

This keeps **missing keys** distinct from **duplicated concrete keys**.

### 12.2. GROUP BY Does Not Prove Uniqueness Over Time

A duplicate-check query only reflects data **at the moment of reading**. If the application allows concurrent inserts without a UNIQUE/PRIMARY KEY constraint, a SELECT checking "not duplicated yet" followed by INSERT still suffers race conditions. To enforce uniqueness in the database, use constraints or unique indexes with the right semantics.

## 13. Beware of COUNT(*) After a JOIN

Requirement: "How many orders does each customer have?"

Incorrect LEFT JOIN usage:

~~~sql
SELECT
    k.ma_khach_hang,
    COUNT(*) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang;
~~~

For **Chi** and **Dũng**, LEFT JOIN still produces **one row padded with NULL on the right**. COUNT(*) counts that result row and returns **1**, even though the customer has zero orders.

Correct approach when **d.ma_don_hang** is a NOT NULL primary key:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang, k.ten_khach_hang
ORDER BY k.ma_khach_hang;
~~~

Result:

| Customer | Orders |
|---|---:|
| An (1) | 2 |
| Bình (2) | 2 |
| Chi (3) | 0 |
| Dũng (4) | 0 |

**COUNT(column)** ignores NULL values. Because **d.ma_don_hang** is NULL only on LEFT JOIN-padded rows (real orders have non-NULL primary keys), COUNT(d.ma_don_hang) accurately counts matching order rows.

### 13.1. COUNT(nullable column) Can Also Be Wrong

~~~sql
SELECT
    k.ma_khach_hang,
    COUNT(d.tong_tien) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang;
~~~

Customer Bình has two orders, 103 and 106, yet **order 106's tong_tien is NULL**. COUNT(d.tong_tien) returns **1**, not 2.

When counting related rows, choose a **NOT NULL identifier column** on the right table, or structure the query at the exact business grain.

### 13.2. COUNT(DISTINCT ...) Does Not Fix Everything

If joining to an order-details table produces multiple rows per order:

~~~sql
SELECT
    k.ma_khach_hang,
    COUNT(DISTINCT d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
LEFT JOIN chi_tiet_don_hang ct
    ON ct.ma_don_hang = d.ma_don_hang
GROUP BY k.ma_khach_hang;
~~~

COUNT(DISTINCT d.ma_don_hang) gives the right count of distinct orders, yet it **does not guarantee other SUMs in the same query are right**. When details multiply rows, SUM(d.tong_tien) will still be overcounted.

## 14. One-to-Many JOINs Can Corrupt Monetary Sums

Suppose there is also a **chi_tiet_don_hang** table:

| ma_don_hang | ma_san_pham | so_luong |
|---:|---:|---:|
| 101 | 10 | 1 |
| 101 | 11 | 2 |
| 102 | 12 | 1 |
| 103 | 13 | 1 |

Order 101 has **two detail lines**, yet the order's total amount has only **one value** (`200000`) in `don_hang`.

If you JOIN and immediately SUM the order table's amount column:

~~~sql
-- Risks multiplying order amounts by detail line counts.
SELECT
    d.ma_khach_hang,
    SUM(d.tong_tien) AS tong_tien
FROM don_hang d
JOIN chi_tiet_don_hang ct
    ON ct.ma_don_hang = d.ma_don_hang
GROUP BY d.ma_khach_hang;
~~~

For customer An:

~~~text
Order 101 matches 2 detail lines: 200000 + 200000
Order 102 matches 1 detail line: 150000
SUM after JOIN = 550000
~~~

Yet the true total of the two orders is:

~~~text
200000 + 150000 = 350000
~~~

**The bug is summing at the wrong grain**, not a bug in SUM itself.

### 14.1. Do Not Use SUM(DISTINCT tong_tien) to Mask the Bug

Someone might try:

~~~sql
SUM(DISTINCT d.tong_tien)
~~~

Yet if a customer has **two distinct orders that both total 200000**, SUM(DISTINCT tong_tien) counts 200000 only once. It deduplicates **equal monetary amounts**, not repeated rows by **order ID**.

Fixes must follow actual keys and data granularity.

### 14.2. Pre-Aggregate Each Source Before Joining

If you only need total amount per customer, skip joining details:

~~~sql
SELECT
    ma_khach_hang,
    SUM(tong_tien) AS tong_tien_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

If product quantities are also needed, aggregate both sources separately:

~~~sql
WITH tien_theo_khach AS (
    SELECT
        ma_khach_hang,
        COUNT(*) AS so_don,
        SUM(tong_tien) AS tong_tien
    FROM don_hang
    WHERE ma_khach_hang IS NOT NULL
    GROUP BY ma_khach_hang
),
so_luong_theo_khach AS (
    SELECT
        d.ma_khach_hang,
        SUM(ct.so_luong) AS tong_so_luong
    FROM don_hang d
    JOIN chi_tiet_don_hang ct
        ON ct.ma_don_hang = d.ma_don_hang
    WHERE d.ma_khach_hang IS NOT NULL
    GROUP BY d.ma_khach_hang
)
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COALESCE(t.so_don, 0) AS so_don,
    COALESCE(t.tong_tien, 0) AS tong_tien,
    COALESCE(s.tong_so_luong, 0) AS tong_so_luong
FROM khach_hang k
LEFT JOIN tien_theo_khach t
    ON t.ma_khach_hang = k.ma_khach_hang
LEFT JOIN so_luong_theo_khach s
    ON s.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang;
~~~

The CTEs clearly guarantee:

- **tien_theo_khach:** one row per customer ID.
- **so_luong_theo_khach:** one row per customer ID.
- **khach_hang:** one row per customer due to PRIMARY KEY.

Joining sources guaranteed to have **one row per key** drastically reduces the risk of multiplying revenue by line items. If real data still has duplicate keys inside a CTE or customers table, handle that separately; never assume using a CTE automatically guarantees uniqueness.

**COALESCE note:** turning a NULL SUM into 0 is a presentation/reporting policy. If an unknown amount differs from an actual zero total, keep NULL or display an additional missing-data flag.

## 15. Missing References: What Is an Orphan Record?

An **orphan record** in a parent–child relationship is typically a child record that has a **non-NULL reference key** yet **no corresponding parent record**.

In the sample data:

- Order 105 has **ma_khach_hang = 999**.
- The customers table has no **ma_khach_hang = 999**.
- Therefore, order 105 is an **orphan** in the order → customer relationship.

Order 104 has **ma_khach_hang = NULL**. It is an **unlinked** record, though whether it is called an "orphan" depends on data-quality definitions. Many reports separate the two groups:

1. **Missing foreign key value:** key IS NULL.
2. **Key present, parent missing:** key IS NOT NULL and no parent record is found.

Separating the two informs remediation:

- Missing keys may need customer info backfilled, or may be allowed if the business accepts unassigned orders.
- Invalid ID 999 may stem from an input bug, bad mapping, improper parent deletion, or unsynced parent data.

### 15.1. Finding Orphans with LEFT JOIN

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang
FROM don_hang d
LEFT JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang
WHERE d.ma_khach_hang IS NOT NULL
  AND k.ma_khach_hang IS NULL
ORDER BY d.ma_don_hang;
~~~

Result:

| ma_don_hang | ma_khach_hang |
|---:|---:|
| 105 | 999 |

Explanation:

- **d.ma_khach_hang IS NOT NULL** requires the order to declare a customer ID.
- **k.ma_khach_hang IS NULL** requires no customer row to match.
- Together they isolate **populated keys missing a target record**.

### 15.2. Finding Orphans with NOT EXISTS

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang
FROM don_hang d
WHERE d.ma_khach_hang IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM khach_hang k
      WHERE k.ma_khach_hang = d.ma_khach_hang
  )
ORDER BY d.ma_don_hang;
~~~

The result is also **105**.

**NOT EXISTS** asks "no parent row satisfies the condition", which is often clearer for **anti-join** problems. It never multiplies rows if the parent table happens to contain duplicate rows for the same key; as soon as at least one row exists, EXISTS is TRUE.

### 15.3. Finding All Orders That Fail to Match a Customer

If the requirement includes **both missing keys and keys without a customer**:

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang
FROM don_hang d
LEFT JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang
WHERE k.ma_khach_hang IS NULL
ORDER BY d.ma_don_hang;
~~~

Result: **104** and **105**.

This is the set of **orders unmatched to a customer**, broader than orphans defined strictly as "key present but parent missing".

## 16. Classifying Reference Status Using CASE

A useful data-quality report explains **why** each order failed to match:

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang,
    CASE
        WHEN d.ma_khach_hang IS NULL THEN 'THIEU_KHOA'
        WHEN k.ma_khach_hang IS NULL THEN 'THAM_CHIEU_MO_COI'
        ELSE 'HOP_LE'
    END AS tinh_trang_tham_chieu
FROM don_hang d
LEFT JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang
ORDER BY d.ma_don_hang;
~~~

On the sample data:

| ma_don_hang | ma_khach_hang | tinh_trang_tham_chieu |
|---:|---:|---|
| 101 | 1 | HOP_LE |
| 102 | 1 | HOP_LE |
| 103 | 2 | HOP_LE |
| 104 | NULL | THIEU_KHOA |
| 105 | 999 | THAM_CHIEU_MO_COI |
| 106 | 2 | HOP_LE |

The WHEN order is intentional:

1. If the order's key is NULL, classify as **THIEU_KHOA** (missing key) first.
2. If the key has a value yet no customer is found, classify as **THAM_CHIEU_MO_COI** (orphan reference).
3. Otherwise it validly matches the current customers table (**HOP_LE**).

This is a good example of not lumping NULLs and orphans into a vague "JOIN error" label.

### 16.1. Summarizing Record Counts by Status

You can wrap the classification in a CTE:

~~~sql
WITH kiem_tra AS (
    SELECT
        d.ma_don_hang,
        CASE
            WHEN d.ma_khach_hang IS NULL THEN 'THIEU_KHOA'
            WHEN k.ma_khach_hang IS NULL THEN 'THAM_CHIEU_MO_COI'
            ELSE 'HOP_LE'
        END AS tinh_trang
    FROM don_hang d
    LEFT JOIN khach_hang k
        ON k.ma_khach_hang = d.ma_khach_hang
)
SELECT
    tinh_trang,
    COUNT(*) AS so_don
FROM kiem_tra
GROUP BY tinh_trang;
~~~

On the sample data: **HOP_LE = 4**, **THIEU_KHOA = 1**, **THAM_CHIEU_MO_COI = 1**.

This query assumes **khach_hang.ma_khach_hang** is unique. If the customers table has duplicate keys, LEFT JOIN can multiply valid rows before GROUP BY, skewing COUNT(*). When auditing untrusted sources, check **uniqueness** or use EXISTS to classify without multiplying rows.

## 17. Classifying References When the Parent Table Has Duplicate Keys

If parent data comes from a staging table that may contain duplicate IDs, EXISTS-based classification keeps each order appearing exactly once:

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang,
    CASE
        WHEN d.ma_khach_hang IS NULL THEN 'THIEU_KHOA'
        WHEN EXISTS (
            SELECT 1
            FROM khach_hang_nhap k
            WHERE k.ma_khach_hang = d.ma_khach_hang
        ) THEN 'CO_KHACH'
        ELSE 'THAM_CHIEU_MO_COI'
    END AS tinh_trang
FROM don_hang d
ORDER BY d.ma_don_hang;
~~~

Even if the staging table has **two customers with ID 2**, EXISTS returns TRUE once for "does customer ID 2 exist?". The query keeps **one row per order** in the outer table.

Yet **at least one matching row existing** does not prove the parent table is clean: duplicate parent keys still violate identity rules. Thus, you need **two separate checks**:

- Check **referential existence** with EXISTS/NOT EXISTS.
- Check **parent key uniqueness** with GROUP BY/HAVING or constraints.

### 17.1. One Summary Metric Cannot Replace Both Checks

If you only count post-JOIN rows, an abnormally large count might be caused by:

- One customer legitimately having many orders.
- Duplicate keys in the customers table.
- A miswritten JOIN condition producing unintended pairs.
- An extra one-to-many details table.
- A composite key missing a column.
- Source data already duplicated before the JOIN.

To diagnose, inspect **each source's keys** and the **relationship multiplicity**, rather than looking solely at total returned rows.

## 18. PRIMARY KEY, UNIQUE, FOREIGN KEY, and NOT NULL

Data constraints prevent many JOIN errors before they ever happen.

### 18.1. PRIMARY KEY

A primary key uniquely identifies a record and forbids NULL in key columns under standard SQL semantics:

~~~sql
CREATE TABLE khach_hang (
    ma_khach_hang INTEGER PRIMARY KEY,
    ten_khach_hang VARCHAR(100) NOT NULL
);
~~~

A customer cannot have two rows with the same `ma_khach_hang` when the constraint is enforced. This guarantees a JOIN from orders to customers yields **at most one customer row** per valid reference key.

### 18.2. UNIQUE

UNIQUE prevents duplicate key values according to the DBMS's constraint policy. For nullable columns, how multiple NULLs are handled under UNIQUE **varies across products and options**. Do not assume UNIQUE always treats two NULLs as duplicates or always permits multiple NULLs.

If the business requires customer ID to be mandatory and unique, **PRIMARY KEY** or an appropriately designed **NOT NULL + UNIQUE** is much clearer than a nullable UNIQUE column.

### 18.3. FOREIGN KEY

A foreign key declares a reference relationship to a parent table:

~~~sql
CREATE TABLE don_hang (
    ma_don_hang INTEGER PRIMARY KEY,
    ma_khach_hang INTEGER,
    trang_thai VARCHAR(20) NOT NULL,
    tong_tien DECIMAL(12, 2),
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (ma_khach_hang)
        REFERENCES khach_hang(ma_khach_hang)
);
~~~

In many DBMSs, a foreign key column **is allowed to be NULL** unless NOT NULL is specified; when non-NULL, it must reference a valid key in the parent table (aside from deferred checks or special configurations).

With this structure:

- **ma_khach_hang = 1**: accepted because customer 1 exists.
- **ma_khach_hang = 999**: rejected by FOREIGN KEY because customer 999 does not exist.
- **ma_khach_hang = NULL**: accepted if the column is nullable, under single-column foreign key semantics.

If every order must belong to a customer:

~~~sql
ma_khach_hang INTEGER NOT NULL
~~~

combined with FOREIGN KEY prevents both **missing keys** and **non-existent keys**, provided constraints are enforced.

### 18.4. A Foreign Key Does Not Mean a JOIN Happens Automatically

FOREIGN KEY protects data relationships, yet SELECT queries still must write explicit JOINs:

~~~sql
SELECT d.ma_don_hang, k.ten_khach_hang
FROM don_hang d
JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang;
~~~

Do not assume the DBMS automatically traverses from orders to customers just because a foreign key is declared.

### 18.5. Rules When Deleting a Parent Record

A FOREIGN KEY can specify behaviors when a parent key is deleted or updated, depending on design and DBMS:

- **RESTRICT / NO ACTION:** rejects operations that would break references (exact check timing varies across engines).
- **ON DELETE CASCADE:** deletes related child records when the parent is deleted.
- **ON DELETE SET NULL:** sets the child's foreign key to NULL if column nullability and constraints permit.
- **ON DELETE SET DEFAULT:** applies a default value per engine support and constraints.

Example:

~~~sql
CONSTRAINT fk_don_hang_khach
FOREIGN KEY (ma_khach_hang)
REFERENCES khach_hang(ma_khach_hang)
ON DELETE SET NULL
~~~

This rule fits when you want to keep order history while allowing unlinking a deleted customer. However, it turns the relationship into a **missing key** upon customer deletion and may not fit audit requirements.

Never choose CASCADE casually just to avoid FOREIGN KEY errors: cascading deletes can wipe out critical data.

## 19. Why Do Orphans Still Exist Even When FOREIGN KEY Is Designed?

Common sources include:

1. **Staging/import tables** without constraints to accept external data.
2. **Constraints disabled or left unvalidated** during bulk loads or migrations.
3. **Legacy data** predating the addition of FOREIGN KEY constraints.
4. **Broken key mapping** due to source system changes, ID renumbering, or joining keys from mismatched domains.
5. **Asynchronous ingestion:** child records arrive before parent records in a pipeline, creating temporary gaps in staging.
6. **Application-only logic:** relationships modeled only in docs or an ORM layer, with no enforced FOREIGN KEY in the DBMS.
7. **Incomplete composite keys:** a value exists under a different tenant rather than the intended tenant.

When orphans appear, investigate root causes and business rules before acting. Sometimes the parent table simply hasn't finished loading, and the right fix is **completing synchronization** rather than deleting child rows.

### 19.1. Adding a FOREIGN KEY to a Table That Already Has Dirty Data

If `don_hang` already holds order 105 referencing 999, adding a validated FOREIGN KEY constraint normally fails or requires data cleanup first. How constraints are enforced, "trusted/validated" states, and deferred validation work varies by DBMS.

General workflow:

1. Audit NULLs and orphans in the child table.
2. Determine whether missing-parent rows are true errors or an incomplete pipeline.
3. Fix mappings, backfill missing parents, or quarantine/resolve invalid rows per approved policy.
4. Verify parent key uniqueness.
5. Add or revalidate the FOREIGN KEY using the DBMS's features.
6. Monitor to catch recurring ingestion failures.

**Never treat a failed constraint creation as a signal to blindly delete data.**

## 20. Composite Keys: Omitting One Column Creates "False Matches"

In multi-tenant enterprise systems, ID 15 can exist in multiple tenants. An identifying key might be the pair:

~~~text
(tenant_id, ma_khach_hang)
~~~

Suppose:

**khach_hang**

| tenant_id | ma_khach_hang | ten_khach_hang |
|---|---:|---|
| A | 15 | An - Tenant A |
| B | 15 | Bình - Tenant B |

**don_hang**

| tenant_id | ma_don_hang | ma_khach_hang |
|---|---:|---:|
| A | 201 | 15 |

Wrong JOIN:

~~~sql
SELECT
    d.ma_don_hang,
    k.ten_khach_hang
FROM don_hang d
JOIN khach_hang k
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

Order A–201 matches **both A–15 and B–15**, producing two rows and risking cross-tenant data leaks or mismatches.

Right JOIN:

~~~sql
SELECT
    d.tenant_id,
    d.ma_don_hang,
    k.ten_khach_hang
FROM don_hang d
JOIN khach_hang k
    ON d.tenant_id = k.tenant_id
   AND d.ma_khach_hang = k.ma_khach_hang;
~~~

Only **A–15** matches order A–201.

**Rule:** references must include **all columns forming the relationship identity**, never just identically named columns or part of a composite key.

When relationships use composite keys, corresponding FOREIGN KEYs should also point to the composite unique key within the right domain. NULL rules in composite foreign keys differ across MATCH modes and DBMSs; do not mechanically apply single-column foreign key assumptions.

## 21. Type Mismatches, Whitespace, and Collation Can Create "False Missing References"

Not every unmatched row is caused by a genuinely absent parent key. Sometimes two values **look alike** yet do not compare equal in the DBMS or were transformed inconsistently:

- Table A stores numeric **101**; table B stores string **'00101'**.
- Codes contain leading/trailing spaces, e.g., **'AB12'** vs. **' AB12 '**.
- Case-sensitive string keys, e.g., **'abc'** vs. **'ABC'**.
- Different Unicode normalization forms: precomposed characters vs. base + combining marks.
- Different charsets/collations giving different comparison rules.
- Mismatched customer-ID mapping versions between two systems.

Do not immediately write:

~~~sql
ON TRIM(LOWER(a.ma)) = TRIM(LOWER(b.ma))
~~~

to "fix" every unmatched dataset. That can **merge two keys meant to stay distinct**, multiply rows, or prevent standard index usage. For identifiers, establish a **formal normalization specification** and clean data during ingestion or migration.

If one column is numeric and the other is text, implicit casting can fail, convert unexpectedly, or cripple optimization. A sound JOIN compares **design-compatible data types**.

### 21.1. NATURAL JOIN and USING Do Not Replace Understanding Keys

Some DBMSs support:

~~~sql
FROM bang_a a
JOIN bang_b b USING (ma_khach_hang)
~~~

USING is concise when key columns share names and compatible semantics, yet it remains subject to the exact same NULL and duplicate-key rules as standard equality joins.

**NATURAL JOIN** infers all shared column names as join predicates. It is risky in evolving schemas: adding an identically named column to two tables can silently alter the JOIN condition. When debugging NULLs, duplicates, or orphans, **explicit ON** is usually easiest to inspect.

## 22. NULL-Safe Comparisons When Business Rules Want Two NULLs to Match

Sometimes data is not a PK–FK relationship, but rather **comparing two attribute sets** where the business intentionally treats **two NULL values as equivalent**.

SQL provides:

~~~sql
a.cot IS NOT DISTINCT FROM b.cot
~~~

In supporting DBMSs, this returns TRUE when:

- Both non-NULL values are equal.
- **Both are NULL**.

Comparison examples:

| a | b | a = b | a IS NOT DISTINCT FROM b |
|---|---|---|---|
| 2 | 2 | TRUE | TRUE |
| 2 | 3 | FALSE | FALSE |
| 2 | NULL | UNKNOWN | FALSE |
| NULL | 2 | UNKNOWN | FALSE |
| NULL | NULL | UNKNOWN | TRUE |

PostgreSQL supports `IS [NOT] DISTINCT FROM`; SQL Server added it in 2022; MySQL commonly uses the NULL-safe equality operator **`<=>`**; other engines have their own syntax and limits.

In many systems, an equivalent logical expression is:

~~~sql
ON a.ma = b.ma
OR (a.ma IS NULL AND b.ma IS NULL)
~~~

**Do not use that by default for foreign key relationships.** If the left table has **3 rows with NULL keys** and the right table has **2 rows with NULL keys**, a join treating NULL = NULL creates **3 × 2 = 6 matched pairs** for the NULL group alone—rarely representing six meaningful business links.

### 22.1. Why Can COALESCE to a Sentinel Value Be Dangerous?

A common trick:

~~~sql
ON COALESCE(a.ma, -1) = COALESCE(b.ma, -1)
~~~

If **-1** ever exists as a real key on one side, it falsely merges with NULL. Even if -1 does not appear today, that assumption can break in the future or during migrations. Wrapping columns in functions can also block index usage.

If you need NULL-safe comparison, use the **DBMS's native null-safe operator** or an intentionally designed explicit condition; if modeling a foreign key relationship, check keys per data rules instead of joining NULLs together.

## 23. NOT IN and NOT EXISTS When Finding Unreferenced Records

A query to "find orders belonging to no customer" is often written with NOT IN:

~~~sql
SELECT d.ma_don_hang
FROM don_hang d
WHERE d.ma_khach_hang NOT IN (
    SELECT k.ma_khach_hang
    FROM khach_hang k
);
~~~

With a clean `khach_hang` table having a NOT NULL primary key, the subquery contains no NULLs. The query returns **order 105** yet **omits order 104** because **d.ma_khach_hang = NULL** makes NOT IN evaluate to UNKNOWN.

If the subquery's key column **also contains NULL**, NOT IN can unexpectedly return an empty set.

### 23.1. Use NOT EXISTS for "No Matching Row" Intent

~~~sql
SELECT d.ma_don_hang, d.ma_khach_hang
FROM don_hang d
WHERE NOT EXISTS (
    SELECT 1
    FROM khach_hang k
    WHERE k.ma_khach_hang = d.ma_khach_hang
)
ORDER BY d.ma_don_hang;
~~~

On the sample data, the result includes **104 and 105**:

- Order 104: NULL key matches no customer key under `=`.
- Order 105: key 999 has no customer.

If you only want orphans **with a populated key**, add:

~~~sql
WHERE d.ma_khach_hang IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM khach_hang k
      WHERE k.ma_khach_hang = d.ma_khach_hang
  )
~~~

Result is only **105**.

**EXISTS/NOT EXISTS is not "poisoned by UNKNOWN" the way NOT IN is when NULL appears in the list.** EXISTS simply tests whether at least one row satisfies the subquery. Still, comparisons inside the subquery follow NULL semantics, so define your policy for NULL foreign keys clearly.

### 23.2. Finding Customers Without Orders Using NOT EXISTS

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
)
ORDER BY k.ma_khach_hang;
~~~

Result: **Chi (3)** and **Dũng (4)**.

This approach **does not multiply customer rows** even if a customer has many orders. It directly asks **"no matching order exists"**, whereas INNER JOIN constructs pairs of matching rows.

## 24. Duplicate-Key JOINs and DISTINCT: When Appropriate, When Not

One attempt to "fix" unexpectedly high row counts:

~~~sql
SELECT DISTINCT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang_nhap k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

This collapses two source rows with the same name into one display row, yet **does not verify whether the underlying data is clean**. If two duplicate-key records have different names, both still appear; adding another column to SELECT changes DISTINCT's result again.

DISTINCT is appropriate when the true **intent** is "a list of distinct column combinations". It never substitutes for unique key constraints, orphan remediation, or analyzing JOIN granularity.

If you merely want customers **who have at least one order**, clearer is:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

This relies on a clean customers table with one row per ID. If the customers table itself has duplicate keys, EXISTS returns every duplicate customer row; hence the source data must still be fixed.

## 25. Multi-Table JOINs: Cascading Row-Multiplication Risk

Suppose the relationships are:

~~~text
khach_hang (1) --- (N) don_hang (1) --- (N) chi_tiet_don_hang
                                          |
                                         (N)
                                          |
                                       san_pham
~~~

When joining customer → order → details, a customer appears **once per detail line of each order**, not once per customer or once per order.

If you also join another table that has multiple rows per order (such as multi-installment payments), the combinations **cross-multiply across child groups**.

Example:

- An order has **3 product detail lines**.
- The same order has **2 payment rows**.

Joining both child tables directly on `ma_don_hang` can produce:

~~~text
3 detail lines × 2 payment rows = 6 result rows
~~~

If you SUM detail quantities after the JOIN, each detail line gets counted twice. If you SUM payment amounts, each payment gets counted three times.

### 25.1. Separate Aggregations at the Right Grain

~~~sql
WITH tien_thanh_toan AS (
    SELECT
        ma_don_hang,
        SUM(so_tien) AS da_thanh_toan
    FROM thanh_toan
    GROUP BY ma_don_hang
),
so_luong_san_pham AS (
    SELECT
        ma_don_hang,
        SUM(so_luong) AS so_luong
    FROM chi_tiet_don_hang
    GROUP BY ma_don_hang
)
SELECT
    d.ma_don_hang,
    t.da_thanh_toan,
    s.so_luong
FROM don_hang d
LEFT JOIN tien_thanh_toan t
    ON t.ma_don_hang = d.ma_don_hang
LEFT JOIN so_luong_san_pham s
    ON s.ma_don_hang = d.ma_don_hang;
~~~

Each CTE aggregates down to **one row per order ID**, and only then do we JOIN. This avoids cross-multiplying two multi-row child sources. `thanh_toan` is just an example table name; payment rules depend on business logic (refunds, failed payments, multiple currencies, etc.).

## 26. Testing JOINs with Purpose-Built Data

A test suite containing only valid, non-NULL, unique keys rarely uncovers bugs. Design test cases covering these scenarios:

| Test category | Data | What to verify |
|---|---|---|
| One-to-one match | 1 left key ↔ 1 right key | Returns exactly 1 pair |
| One-to-many match | 1 left key ↔ 2 orders | Returns 2 pairs, not collapsed |
| Left key with no right match | Customers 3, 4 with no orders | INNER drops, LEFT keeps |
| Right key with no left match | Order 105 pointing to 999 | INNER drops, RIGHT keeps |
| NULL right key | Order 104 | `=` does not match, classified as `THIEU_KHOA` |
| Duplicate parent key | 2 customers sharing ID 2 in staging | JOIN multiplies orders for ID 2 |
| Real row with NULL column | Order 106 with NULL `tong_tien` | Not confused with outer-padded rows |
| Multi-row children in two tables | 3 details, 2 payments | Avoids 6-row multiplication when summing |
| Composite key | Two tenants sharing customer ID | JOIN uses both `tenant_id` and customer ID |
| Type/collation mismatch | `'abc'`/`'ABC'`, `101`/`'00101'` | Behavior matches identity rules |
| NOT IN list containing NULL | NULL in subquery | Avoids unexpected empty results |
| Empty source table | Empty table | Understand INNER/OUTER JOIN behavior |
| Concurrent data changes | Parent deleted / child inserted in transaction | Check isolation level and constraints |

### 26.1. Expected Row Count Reference Table on Sample Data

With the 4-row customers table and 6-row orders table from Section 2:

| Query | Expected rows |
|---|---:|
| INNER JOIN on customer ID | 4 |
| LEFT JOIN customers → orders | 6 |
| RIGHT JOIN customers → orders | 6 |
| FULL OUTER JOIN | 8 |
| LEFT JOIN + WHERE `d.ma_don_hang IS NULL` | 2 |
| Orders d LEFT JOIN customers k + WHERE `k.ma_khach_hang IS NULL` | 2 |
| Populated-key orphans (`d.ma_khach_hang IS NOT NULL`, missing parent) | 1 |

Use this reference table as an **oracle** for your test suite. If actual row counts differ, re-check source data, JOIN conditions, duplicate counts, and extra WHERE filters.

### 26.2. Do Not Validate Using Row Counts Alone

Two different queries can both return **6 rows** while containing completely different data. Therefore, tests should compare **key-pair sets** or detailed output:

~~~text
Expected INNER JOIN:
(1, 101)
(1, 102)
(2, 103)
(2, 106)
~~~

For outer joins, explicitly assert unmatched rows and padded NULLs. If row order is part of the test assertion, include an explicit **ORDER BY**; JOIN alone guarantees no order.

## 27. Distinguishing Data Errors from Query Bugs

A JOIN query can return missing or zero rows because of:

1. **No real relationship:** the foreign key is legitimately NULL or no business link exists.
2. **Dirty data:** non-existent reference ID, duplicate parent key, unnormalized values.
3. **Broken JOIN:** joined wrong columns, omitted composite key column, used INNER instead of LEFT.
4. **WHERE dropping OUTER JOIN rows:** e.g., `d.trang_thai = 'PAID'` in WHERE.
5. **Incompatible types/collations:** comparing two keys stored differently.
6. **Over-filtered input set:** a CTE or derived table already dropped needed rows.
7. **Concurrent modifications:** separate queries reading different snapshots.

Debugging approach:

- Check **each table individually** to confirm source rows exist.
- Inspect **key values** of the missing records.
- Check for **NULLs** and **duplicate keys** in both sources.
- Try **LEFT JOIN displaying both left and right keys** to pinpoint mismatches.
- Review **ON**, **WHERE**, and full composite keys.
- Verify constraints and data types.
- Only after semantics are correct, evaluate performance and execution plans.

## 28. Performance: Indexes, Selectivity, and Cardinality

Beyond correctness, NULLs and duplicate keys affect expected row counts processed by the DBMS.

### 28.1. Indexes on Reference Columns

A large orders table is frequently joined on **don_hang.ma_khach_hang**. Depending on the DBMS and query patterns, an index on this column can speed up finding each customer's orders:

~~~sql
CREATE INDEX idx_don_hang_ma_khach
ON don_hang (ma_khach_hang);
~~~

**Do not assume FOREIGN KEY always auto-creates an index on the child table.** That depends on the DBMS and configuration. PRIMARY KEY/UNIQUE normally include supporting structures to enforce uniqueness, though physical organization varies.

### 28.2. Duplicate Keys Alter Cardinality

If a key value repeats many times in both sources, JOIN row counts can surge. The optimizer relies on table statistics, key distributions, and constraints to estimate **cardinality** (row counts). Stale statistics or severe data skew can lead to poor plans.

Primary key and unique constraints help the DBMS infer uniqueness, provided the data actually honors those constraints.

### 28.3. Avoid Unnecessary Key Transformations in ON

~~~sql
-- Can prevent using a regular index on the underlying key.
ON CAST(d.ma_khach_hang AS VARCHAR(20)) = k.ma_khach_text
~~~

or:

~~~sql
ON TRIM(LOWER(a.ma)) = TRIM(LOWER(b.ma))
~~~

can incur CPU overhead and semantic hazards. It is better to enforce a **uniform key format at ingestion** or use an intentionally designed normalized column / functional index, rather than casting inside every JOIN.

### 28.4. Correct Data First, Optimize Second

Never add DISTINCT just to shrink row counts or switch LEFT JOIN to INNER JOIN just for a "faster" plan when unmatched rows must be preserved. Distinguish **queries slow due to legitimately large data** from **broken queries exploding row counts**.

Use execution plan tools like **EXPLAIN**, **EXPLAIN ANALYZE**, or DBMS equivalents to inspect chosen plans, estimated vs. actual rows, and costs. Never guess from syntax alone which JOIN style is always fastest.

## 29. Applying This in Java/JDBC

Java applications commonly query orders along with customer names. When missing references are possible, choose **INNER** or **LEFT** according to intent.

### 29.1. Displaying All Orders, Including Those Without a Customer

~~~java
String sql = """
    SELECT
        d.ma_don_hang,
        d.ma_khach_hang,
        k.ten_khach_hang,
        d.tong_tien
    FROM don_hang d
    LEFT JOIN khach_hang k
        ON k.ma_khach_hang = d.ma_khach_hang
    ORDER BY d.ma_don_hang
    """;

try (PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        int maDon = rs.getInt("ma_don_hang");
        String tenKhach = rs.getString("ten_khach_hang");
        java.math.BigDecimal tongTien =
            rs.getBigDecimal("tong_tien");

        System.out.println(
            maDon + " | " +
            (tenKhach == null ? "(customer not found)" : tenKhach) +
            " | " + tongTien
        );
    }
}
~~~

In this example, **getString** returns Java `null` when the SQL column is NULL. For nullable integer columns, **getInt** returns `0` for SQL NULL, requiring **rs.wasNull()** immediately afterward to distinguish a real zero; alternatively, use an object-typed driver API.

Do not rely solely on **tenKhach == null** to conclude **no customer record exists** if the real customers table allows nullable `ten_khach_hang`. To classify reliably, also SELECT **k.ma_khach_hang** (non-NULL primary key when matched) and **d.ma_khach_hang** to distinguish missing keys from orphans.

### 29.2. Filtering One Specific Customer with a Parameter

~~~java
String sql = """
    SELECT d.ma_don_hang, d.tong_tien
    FROM don_hang d
    WHERE d.ma_khach_hang = ?
    ORDER BY d.ma_don_hang
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 2);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("ma_don_hang"));
        }
    }
}
~~~

This filters orders by customer ID and does not need to JOIN customers if only order fields are needed. Using `PreparedStatement` passes typed parameters safely and avoids string-concatenating SQL from user input.

If the parameter is NULL, **d.ma_khach_hang = ?** bound to NULL will not match order 104. When looking for unassigned orders, use **d.ma_khach_hang IS NULL** per business rules.

### 29.3. Avoid "Fixing" Orphans with Implicit Fallback Values

Suppose the app wants to replace every unfound customer name with **'Walk-in customer'**:

~~~sql
SELECT
    d.ma_don_hang,
    COALESCE(k.ten_khach_hang, 'Walk-in customer') AS ten_hien_thi
FROM don_hang d
LEFT JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang;
~~~

This is **strictly a display label**; it does not turn order 105 into an order belonging to "Walk-in customer" in the data model. For accurate business processing, carry the **reference status** and original key value so data errors are not hidden.

## 30. Common Mistakes and Fixes

| Misconception/mistake | Consequence | Fix |
|---|---|---|
| Thinking **NULL = NULL** in ON is TRUE | Rows with NULL keys do not match as expected | Check with `IS NULL`; use null-safe JOIN only if business requires |
| Using INNER JOIN to find orders without customers | Unmatched rows are dropped from result | Use `don_hang LEFT JOIN khach_hang` and check right key `IS NULL` |
| Lumping NULL keys together with key 999 | Cannot tell missing data from orphan references | Classify `THIEU_KHOA` vs. `THAM_CHIEU_MO_COI` separately |
| Using **d.tong_tien IS NULL** to find customers with no orders | Real orders with NULL amount get misclassified | Check right table's `NOT NULL` key or use `NOT EXISTS` |
| Using **COUNT(*)** after LEFT JOIN to count orders | Customers without orders are counted as 1 | Use `COUNT(d.ma_don_hang)` |
| Using **COUNT(d.tong_tien)** to count orders | Orders with NULL amount are skipped | Use the `NOT NULL` order identifier |
| Putting right-table filter of LEFT JOIN in WHERE | Unmatched left rows get eliminated | Put matching conditions in `ON` when left side must stay |
| Assuming LEFT JOIN returns one row per customer | Customers with multiple orders still appear in multiple rows | Use `GROUP BY`/`EXISTS`/top-1 selection per requirement |
| Assuming duplicate keys in any table are bugs | Foreign keys legitimately repeat in one-to-many links | Identify grain and real keys before diagnosing |
| Duplicate keys in parent table go unchecked | JOIN multiplies child data | Enforce `PRIMARY KEY`/`UNIQUE`; check duplicates in staging |
| Using DISTINCT to hide rising row counts | Masks bugs and fails to ensure accurate sums | Inspect JOIN conditions and key uniqueness |
| Using `SUM(DISTINCT tien)` to fix repeated SUM | Two valid orders with the same amount get collapsed | Aggregate at the right order/customer grain |
| Using NOT IN on a set containing NULL | Can drop expected records | Use `NOT EXISTS` or handle NULLs explicitly |
| Omitting `tenant_id` in composite key join | Wrong matches and tenant data-leak risk | JOIN on the complete composite key |
| Using `COALESCE(khoa, -1)` in ON | NULL can falsely match a real `-1` key | Use explicit null-safe design or clean data |
| Expecting FOREIGN KEY to auto-JOIN tables | Queries must still state relationships | Write `ON` explicitly |
| Adding FK while orphan data exists without cleanup | Migration/constraint fails or stays unvalidated | Audit and clean data beforehand |
| Using NATURAL JOIN without checking schema | Adding an identically named column alters JOIN condition | Use explicit `ON` |
| Assuming JOIN sorts output automatically | Row order is never guaranteed | Place `ORDER BY` at the end |

## 31. Self-Practice Exercises

The exercises below use `khach_hang` and `don_hang` from Section 2 unless another table is specified. Each exercise includes a suggested answer for self-checking.

### Exercise 1 — Counting INNER JOIN Rows

With the four customers 1, 2, 3, 4 and six orders 101–106 in the sample dataset, how many rows does this query return?

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
INNER JOIN don_hang d
    ON k.ma_khach_hang = d.ma_khach_hang;
~~~

<details>
<summary>Suggested answer</summary>

**4 rows:** `(1,101)`, `(1,102)`, `(2,103)`, `(2,106)`. Order 104 has a NULL customer ID, order 105 points to 999, and customers 3 and 4 have no orders.

</details>

### Exercise 2 — How Many Rows in LEFT JOIN?

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON k.ma_khach_hang = d.ma_khach_hang;
~~~

How many rows are in the result and why?

<details>
<summary>Suggested answer</summary>

**6 rows:** four matched pairs plus customers 3 and 4 (with no orders) preserved via two rows padded with NULL on the order side.

</details>

### Exercise 3 — Real Data NULL vs. LEFT JOIN NULL?

When LEFT JOINing customers → orders, a result row shows:

~~~text
ma_khach_hang = 2, ma_don_hang = 106, tong_tien = NULL
~~~

Can you conclude customer 2 has never placed an order?

<details>
<summary>Suggested answer</summary>

**No.** Order 106 really exists, and that order's own `tong_tien` column is NULL. To find customers without orders, check **d.ma_don_hang IS NULL**, since `ma_don_hang` is a NOT NULL primary key on real orders.

</details>

### Exercise 4 — Distinguishing Orphans from Missing Keys

Which order has a **NULL key** and which order has an **orphan reference** in the sample data?

<details>
<summary>Suggested answer</summary>

**Order 104** has `ma_khach_hang` NULL (missing key); **order 105** has `ma_khach_hang = 999` while customer 999 does not exist (orphan with a populated key).

</details>

### Exercise 5 — Querying Populated-Key Orphans

Write a query returning order ID and customer ID of **orders whose `ma_khach_hang` is non-NULL yet no matching customer exists**.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT d.ma_don_hang, d.ma_khach_hang
FROM don_hang d
WHERE d.ma_khach_hang IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM khach_hang k
      WHERE k.ma_khach_hang = d.ma_khach_hang
  );
~~~

Result: **105, 999**. You can also use LEFT JOIN + checking the right table key `IS NULL` alongside `d.ma_khach_hang IS NOT NULL`.

</details>

### Exercise 6 — Why Does WHERE Differ from ON?

Requirement: "all customers, with PAID orders if any". Should **d.trang_thai = 'PAID'** go in ON or WHERE of a LEFT JOIN?

<details>
<summary>Suggested answer</summary>

Place it in **ON**:

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID';
~~~

If placed in WHERE, customers 3 and 4 with NULL-padded rows get dropped because `NULL = 'PAID'` is UNKNOWN.

</details>

### Exercise 7 — Pair Count with Duplicate Keys

Left table has **3 rows** with key X; right table has **4 rows** with key X. How many pairs does INNER JOIN on key X produce?

<details>
<summary>Suggested answer</summary>

**12 pairs (3 × 4)**, assuming the ON condition only requires key X equality and no other predicate filters pairs. Multiset JOIN does not automatically drop duplicates.

</details>

### Exercise 8 — Valid Key Repetition or Bug?

A customer has two orders both with `ma_khach_hang = 2`. Does this violate key rules? What if `khach_hang` has two rows with `ma_khach_hang = 2`?

<details>
<summary>Suggested answer</summary>

Two orders sharing customer ID 2 is **valid** in a one-to-many relationship. However, two rows in the customers table with `ma_khach_hang = 2` is **invalid** if `ma_khach_hang` is defined as PRIMARY KEY or required to be unique.

</details>

### Exercise 9 — Counting Orders After LEFT JOIN

Write a query counting orders per customer, including customers with no orders showing 0.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang, k.ten_khach_hang;
~~~

Result: customer 1 = 2, customer 2 = 2, customer 3 = 0, customer 4 = 0.

</details>

### Exercise 10 — Why Is SUM After JOIN Wrong?

Order 101 has `tong_tien = 200000` and two detail lines; order 102 has `tong_tien = 150000` and one detail line. If you JOIN orders to details and then `SUM(tong_tien)` of orders, what is the result for customer 1? What is the true total?

<details>
<summary>Suggested answer</summary>

After JOIN: **200000 + 200000 + 150000 = 550000**. The true total across the two orders is **200000 + 150000 = 350000**. Sum from the orders table at the per-order grain or pre-aggregate separately before joining.

</details>

### Exercise 11 — Can SUM(DISTINCT) Solve It?

If two distinct orders both have `tong_tien = 200000`, how can **SUM(DISTINCT tong_tien)** corrupt the report?

<details>
<summary>Suggested answer</summary>

`SUM(DISTINCT tong_tien)` sums **once per distinct monetary amount**, so two valid distinct orders with equal amounts get counted only once, understating revenue. It is not a way to deduplicate by order ID.

</details>

### Exercise 12 — Multi-Tenant JOIN

Customers table has `(A, 15)` and `(B, 15)`. An order belongs to tenant A, customer ID 15. Which columns must be joined?

<details>
<summary>Suggested answer</summary>

Include the full composite key:

~~~sql
ON d.tenant_id = k.tenant_id
AND d.ma_khach_hang = k.ma_khach_hang
~~~

Joining only on `ma_khach_hang` can pair the order with tenant B's customer, corrupting data and risking tenant isolation.

</details>

### Exercise 13 — NOT IN with NULL

Does this condition:

~~~sql
WHERE d.ma_khach_hang NOT IN (1, 2, NULL)
~~~

reliably return order 105 with customer ID 999?

<details>
<summary>Suggested answer</summary>

**No.** For 999, `=1` and `=2` are FALSE while `=NULL` is UNKNOWN; `NOT IN` evaluates to UNKNOWN, so WHERE drops the row. Use `NOT EXISTS` or handle NULLs in the subquery properly.

</details>

### Exercise 14 — FULL OUTER JOIN

On the sample dataset, how many matched, left-only, right-only, and total rows does FULL OUTER JOIN produce?

<details>
<summary>Suggested answer</summary>

**4 matched**, **2 customer-only** (customers 3, 4), **2 order-only** (orders 104, 105), total **8 rows**.

</details>

### Exercise 15 — Should NULL Match NULL?

Suppose table A has 3 rows with NULL keys and table B has 2 rows with NULL keys. With **a.k IS NOT DISTINCT FROM b.k**, how many pairs do the NULL rows alone generate, and what should you consider?

<details>
<summary>Suggested answer</summary>

It generates **6 pairs (3 × 2)** when the operator is supported and no other predicates apply. Verify that the business genuinely wants all NULLs grouped together as matches; that is usually inappropriate for missing foreign keys.

</details>

### Exercise 16 — Customers with Orders, Without Multiplying by Order Count

Requirement: "list customers who have at least one order", one row per customer. Choose INNER JOIN + DISTINCT or EXISTS?

<details>
<summary>Suggested answer</summary>

With a valid primary key on customers, **EXISTS** directly expresses intent without multiplying rows:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

Result: customers 1 and 2.

</details>

### Exercise 17 — Does FOREIGN KEY Allow NULL?

If `don_hang.ma_khach_hang` has a FOREIGN KEY to `khach_hang(ma_khach_hang)` **without NOT NULL**, will a NULL customer ID be rejected under standard single-column foreign key semantics?

<details>
<summary>Suggested answer</summary>

Usually **no**. A single-column FOREIGN KEY allows NULL when the column is nullable, while non-NULL values must match a valid parent key. To require every order to have a customer, add NOT NULL (alongside FOREIGN KEY).

</details>

### Exercise 18 — Test Case Against Row Multiplication

An order has **3 detail lines** and **2 payment rows**. If you JOIN both child tables on `ma_don_hang` without pre-aggregating, how many rows can appear for that order? What is the fix?

<details>
<summary>Suggested answer</summary>

It can produce **6 rows** for that order. Aggregate the details table to one row/order and the payments table to one row/order first, then JOIN both aggregated sets onto the orders table. Aggregations must respect each table's business rules.

</details>

### Exercise 19 — Identifying Reasons for Non-Matching

Write a `CASE` classifying each order into **THIEU_KHOA**, **THAM_CHIEU_MO_COI**, or **HOP_LE**.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT
    d.ma_don_hang,
    CASE
        WHEN d.ma_khach_hang IS NULL THEN 'THIEU_KHOA'
        WHEN k.ma_khach_hang IS NULL THEN 'THAM_CHIEU_MO_COI'
        ELSE 'HOP_LE'
    END AS tinh_trang
FROM don_hang d
LEFT JOIN khach_hang k
    ON k.ma_khach_hang = d.ma_khach_hang;
~~~

The result yields **104 = THIEU_KHOA**, **105 = THAM_CHIEU_MO_COI**, and the remaining orders **HOP_LE** when customer keys are unique.

</details>

### Exercise 20 — Debugging Doubled JOIN Totals

After a data import, a per-customer order query returns double the amount for customer Bình. There is no evidence new orders were added. Name the first three places to inspect.

<details>
<summary>Suggested answer</summary>

Check:

1. **Are parent keys duplicated?** Run `GROUP BY ma_khach_hang HAVING COUNT(*) > 1` on the source customers table.
2. **Did the JOIN add a one-to-many table?** Such as order details or payments multiplying order rows.
3. **Is the ON condition missing a composite key column?** Such as missing `tenant_id` or source system/type ID.

Also compare order row counts before JOIN against post-JOIN row counts per order ID, rather than hiding discrepancies with DISTINCT.

</details>

## 32. Synthesis Scenario: Reconciling Orders and Customers

Suppose a data team needs a report:

> "For every customer in the official list, show customer name, PAID order count, and PAID total amount; keep customers without PAID orders. Also produce an independent report for orders without an assigned customer and orders referencing a non-existent customer."

Separate the **two goals**:

1. **Customer business report:** use only orders validly matched to customers, guaranteeing one row per customer.
2. **Data-quality report:** keep all orders to catch errors or missing references.

### 32.1. Per-Customer Report

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don_paid,
    COALESCE(SUM(d.tong_tien), 0) AS tong_tien_paid
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
GROUP BY
    k.ma_khach_hang,
    k.ten_khach_hang
ORDER BY k.ma_khach_hang;
~~~

Result on the sample data:

| Customer | PAID orders | PAID total amount |
|---|---:|---:|
| An (1) | 1 | 200000 |
| Bình (2) | 2 | 300000 |
| Chi (3) | 0 | 0 |
| Dũng (4) | 0 | 0 |

**Explaining Bình's result:** Bình has two PAID orders, 103 (`300000`) and 106 (`NULL`). `COUNT(d.ma_don_hang) = 2`, whereas `SUM(tong_tien)` skips NULL and equals `300000`. That is the **known sum**, not proof of a complete total across all orders.

To check how many PAID orders lack an amount:

~~~sql
SELECT
    k.ma_khach_hang,
    COUNT(d.ma_don_hang) AS so_don_paid,
    COUNT(d.tong_tien) AS so_don_paid_co_tien,
    COUNT(d.ma_don_hang) - COUNT(d.tong_tien)
        AS so_don_paid_thieu_tien
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
GROUP BY k.ma_khach_hang;
~~~

For Bình: **2 PAID orders**, **1 PAID order with amount**, **1 PAID order missing amount**.

Do not blindly treat **Bình's total of 300000** as complete when one order has no value yet.

### 32.2. Reference Integrity Audit Report

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang,
    CASE
        WHEN d.ma_khach_hang IS NULL THEN 'THIEU_KHOA'
        WHEN NOT EXISTS (
            SELECT 1
            FROM khach_hang k
            WHERE k.ma_khach_hang = d.ma_khach_hang
        ) THEN 'MO_COI'
        ELSE 'HOP_LE'
    END AS tinh_trang
FROM don_hang d
ORDER BY d.ma_don_hang;
~~~

This query does not need to JOIN customer data, because it only checks **existence**. It preserves exactly one row per order, even if the customer source (in another scenario) has duplicate keys.

### 32.3. Why Not Use One Huge JOIN for Everything?

Trying to cram valid orders, unlinked orders, and a one-row-per-customer report into a single `SELECT GROUP BY` without isolating grain leads to:

- Orders 104/105 vanishing when grouping by customers from the official table.
- Orders without customers collapsing into a single ambiguous NULL group.
- Customers without orders disappearing under INNER JOIN.
- `COUNT(*)` counting padded rows and giving a fake order count of 1.
- Adding details multiplying monetary sums.
- Missing amounts masked by `COALESCE(SUM(...), 0)`.

**Separating business reporting from data-quality auditing** keeps SQL cleaner, easier to test, and avoids forcing one result set to serve two conflicting meanings.

## 33. JOIN Troubleshooting Workflow in Real Projects

When row counts or monetary sums look wrong, follow this sequence:

### Step 1 — Confirm the Desired Grain

Do you need **one row per customer**, **one row per order**, or **one row per product line**? Multiple rows per customer can be completely right when reporting per order.

### Step 2 — Verify Source Rows Exist

~~~sql
SELECT COUNT(*) FROM khach_hang;
SELECT COUNT(*) FROM don_hang;
~~~

Count each table individually. For specific suspects, filter by key and inspect raw values:

~~~sql
SELECT *
FROM don_hang
WHERE ma_don_hang = 105;
~~~

### Step 3 — Check for NULLs

~~~sql
SELECT COUNT(*) AS so_don_thieu_ma_khach
FROM don_hang
WHERE ma_khach_hang IS NULL;
~~~

### Step 4 — Check for Orphans

~~~sql
SELECT COUNT(*) AS so_don_mo_coi
FROM don_hang d
WHERE d.ma_khach_hang IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM khach_hang k
      WHERE k.ma_khach_hang = d.ma_khach_hang
  );
~~~

### Step 5 — Check for Duplicates in Sources Expected to Be Unique

~~~sql
SELECT ma_khach_hang, COUNT(*) AS so_dong
FROM khach_hang_nhap
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang
HAVING COUNT(*) > 1;
~~~

If joining to a main table with an enforced PRIMARY KEY, the duplicate key may lurk in **another table in the JOIN chain** or in an incomplete composite key.

### Step 6 — Check Row Counts After Each JOIN

For three-table queries, break them into intermediate checks. Watch how row counts grow when adding the details JOIN—whether it matches detail row counts or spikes unexpectedly due to duplicate keys.

### Step 7 — Review ON and WHERE

With LEFT JOIN, check whether a right-side predicate was placed in WHERE and dropped left rows.

### Step 8 — Verify Composite Keys and Data Types

Inspect `tenant_id`, source system IDs, numeric/string types, collations, whitespace, and normalization rules before changing JOIN predicates.

### Step 9 — Choose Remediation Strategy

You may need to backfill parent records, fix key mappings, reload data, add constraints, or quarantine dirty records. Avoid automated updates/deletes on rows whose root cause is unknown.

### Step 10 — Validate Expected Output by Key Pairs

Verify not just total row counts, but also **(ma_khach_hang, ma_don_hang)** pairs and unmatched rows. Add NULL, duplicate, and orphan cases to regression tests.

## 34. Final Takeaways

1. **JOIN builds row pairs according to ON.** Under ordinary equality, matches occur only on TRUE; comparing NULL with `=` yields UNKNOWN and produces no match.
2. **INNER JOIN** keeps only matched pairs; **LEFT/RIGHT/FULL OUTER JOIN** also keep unmatched rows on corresponding sides padded with NULL.
3. **Pre-existing NULLs in a record** differ from **NULLs generated by OUTER JOIN**. To detect unmatched rows, check a NOT NULL key on the potentially missing side, never an arbitrary nullable column.
4. **ON and WHERE differ**, especially in OUTER JOINs. Moving a right-column predicate to WHERE can eliminate left rows you meant to keep.
5. **Repeating foreign keys in a child table** are normal in one-to-many relationships; **repeating parent keys** usually violate design when uniqueness is required.
6. For a non-NULL key appearing **L** times on the left and **R** times on the right, an equality JOIN can generate **L × R pairs**.
7. **COUNT(*)** after LEFT JOIN can count padded rows; **COUNT(right-side NOT NULL key)** is better for counting matched right records.
8. **SUM after a one-to-many JOIN** can multiply amounts; **SUM(DISTINCT value)** does not fix every case. Aggregate at the right grain before joining.
9. **NULL in a child key** and **child key missing from parent** are two distinct states. Classify them separately for investigation and cleanup.
10. **NOT EXISTS** usually fits checking for absent related records; **NOT IN** can yield unexpected empty results when NULLs appear.
11. **PRIMARY KEY, UNIQUE, FOREIGN KEY, and NOT NULL** play complementary roles in enforcing uniqueness, referential existence, and mandatory keys.
12. For **composite keys**, join on **all identifying columns**. Missing `tenant_id` or part of a key creates false matches and data security risks.
13. When debugging JOINs, **verify requirements, check each source, NULLs, duplicates, orphans, ON/WHERE, and row counts after each JOIN** before trying DISTINCT or changing JOIN types.
14. JOIN test suites should include **matched, unmatched, NULL keys, duplicate keys, orphan references, one-to-many, and many-to-many data**; a query running without error does not prove the output is right.

### DBMS Reference Documentation

When implementing in a specific system, consult official version-specific docs under topics such as **JOIN syntax**, **NULL and three-valued logic**, **PRIMARY KEY**, **FOREIGN KEY**, **UNIQUE**, **EXISTS**, **aggregate functions**, and **query execution plans**:

- **PostgreSQL Documentation:** *Table Expressions / Joined Tables*, *Comparison Functions and Operators*, *Constraints*, *Subquery Expressions*.
- **MySQL Reference Manual:** *JOIN Clause*, *Working with NULL Values*, *Foreign Key Constraints*, *Comparison Functions and Operators*.
- **Microsoft Learn — Transact-SQL:** *FROM and JOIN*, *NULL and UNKNOWN*, *Primary and Foreign Key Constraints*, *EXISTS*.
- **Oracle Database SQL Language Reference:** *Joins*, *Nulls*, *Conditions*, *Integrity Constraints*.
- **SQLite Documentation:** *SELECT*, *Foreign Key Support*, *NULL Handling*, *Query Planner*.

**Core message:** when a JOIN returns fewer or more rows than expected, do not only ask "INNER or LEFT?". Ask **"what condition defines a valid link, how many times does each key appear, and how should NULLs or missing parent records be interpreted?"**. Answering those three questions prevents subtle SQL bugs that easily slip past happy-path test data.
