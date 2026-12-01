# UPDATE with Filter Conditions and New Value Expressions in SQL

> **Module:** Database SQL  
> **Chapter:** Updates and Deletes  
> **Lesson:** UPDATE with Filter Conditions and New Value Expressions

Data in an application constantly changes: product prices increase or decrease, inventory is adjusted, orders transition between states, addresses are updated, balances change, and business records are corrected. The **UPDATE** statement allows you to change column values of existing rows in a table. This statement is powerful yet dangerous: a missing WHERE condition can modify an entire table; an incorrect arithmetic expression can produce negative prices; an update based on an old value can be applied twice if the application retries; and multiple concurrent transactions can cause lost updates.

This lesson focuses on two inseparable decisions:

1. **Which rows are allowed to be modified?** — WHERE conditions, identifying keys, status, NULL, time ranges, and permission scopes.
2. **How is the new value determined?** — Constants, old values, arithmetic expressions, CASE, COALESCE, subquery results, or data from another table.

Data-modification examples must be practiced in a **test** database, never run directly on a production system.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Write the basic **UPDATE ... SET ... WHERE ...** syntax correctly and distinguish it from INSERT and DELETE.
- Use WHERE to accurately select rows by key, status, group, time range, and combined conditions.
- Update one or more columns using fixed values or expressions based on currently stored values.
- Use CASE, COALESCE, ROUND, and date/time functions in SET.
- Understand NULL behavior and three-valued logic in UPDATE.
- Write UPDATE with EXISTS, NOT EXISTS, scalar subqueries, and dialect-specific UPDATE JOIN/FROM.
- Prevent UPDATE errors when a source table has multiple rows matching a single target row.
- Preview the target row set and new values, check affected row counts, and use COMMIT/ROLLBACK.
- Prevent lost updates using database-side relative updates and optimistic locking.
- Know when constraints, auditing, data versioning, idempotency, and transactions are needed.
- Distinguish syntax across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
- Execute parameterized UPDATE statements from Java/JDBC.
- Design tests for boundary values, NULL, negative numbers, multiple rows, constraint errors, and concurrent operations.

## 2. Basic Syntax and Meaning

SQL pattern:

~~~sql
UPDATE ten_bang
SET ten_cot_1 = bieu_thuc_1,
    ten_cot_2 = bieu_thuc_2
WHERE dieu_kien;
~~~

- **UPDATE ten_bang** specifies the table containing the rows to modify.
- **SET** defines the new values for one or more columns.
- **WHERE** selects the rows that satisfy the condition.
- **Bieu_thuc** can be a literal, a formula on old columns, CASE, a function, or a subquery permitted by the DBMS.

Example:

~~~sql
UPDATE san_pham
SET gia_ban = 120000
WHERE ma_san_pham = 'P01';
~~~

This statement sets the price of P01 to **120000**, regardless of its previous price.

Whereas:

~~~sql
UPDATE san_pham
SET gia_ban = gia_ban * 1.10
WHERE ma_san_pham = 'P01';
~~~

increases the price of P01 by **10% calculated from the currently stored price**.

### 2.1. UPDATE Does Not Automatically Create Rows

If P99 does not exist:

~~~sql
UPDATE san_pham
SET gia_ban = 50000
WHERE ma_san_pham = 'P99';
~~~

it typically modifies no rows. To achieve "insert if absent, update if present," you need a DBMS-specific UPSERT/MERGE mechanism.

### 2.2. UPDATE Can Affect Multiple Rows

~~~sql
UPDATE san_pham
SET trang_thai = 'TAM_NGUNG'
WHERE ma_danh_muc = 'A';
~~~

If there are 500 rows belonging to A, 500 rows can be updated. SQL does not restrict UPDATE to modifying only one row.

| Statement | Action |
|---|---|
| INSERT | Add new records |
| UPDATE | Modify existing records |
| DELETE | Remove records |
| DBMS-specific MERGE/UPSERT | Combine insert and update based on match condition |

## 3. Preparing the Sample Table and Data

Suppose we have the table:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham VARCHAR(20) PRIMARY KEY,
    ten_san_pham VARCHAR(100) NOT NULL,
    ma_danh_muc VARCHAR(20),
    gia_ban DECIMAL(12, 2) NOT NULL,
    so_luong_ton INTEGER NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    phien_ban INTEGER NOT NULL DEFAULT 1,
    ngay_cap_nhat TIMESTAMP,
    CONSTRAINT ck_gia CHECK (gia_ban >= 0),
    CONSTRAINT ck_ton CHECK (so_luong_ton >= 0)
);
~~~

Test data:

| Code | Name | Category | Price | Stock | Status | Version |
|---|---|---|---:|---:|---|---:|
| P01 | Bút bi | A | 100000.00 | 10 | ACTIVE | 1 |
| P02 | Sổ tay | A | 200000.00 | 0 | ACTIVE | 1 |
| P03 | Thước | B | 50000.00 | 20 | ACTIVE | 1 |
| P04 | Hộp đựng | B | 80000.00 | 4 | STOP | 1 |
| P05 | Hàng khác | NULL | 0.00 | 3 | ACTIVE | 1 |

One way to load data on DBMSs that support multi-row VALUES in INSERT:

~~~sql
INSERT INTO san_pham (
    ma_san_pham, ten_san_pham, ma_danh_muc,
    gia_ban, so_luong_ton, trang_thai, phien_ban
)
VALUES
 ('P01', 'Bút bi',   'A', 100000.00, 10, 'ACTIVE', 1),
 ('P02', 'Sổ tay',   'A', 200000.00,  0, 'ACTIVE', 1),
 ('P03', 'Thước',    'B',  50000.00, 20, 'ACTIVE', 1),
 ('P04', 'Hộp đựng', 'B',  80000.00,  4, 'STOP',   1),
 ('P05', 'Hàng khác',NULL,     0.00, 3, 'ACTIVE', 1);
~~~

Oracle 19c has different ways to load multiple rows, such as INSERT ALL or individual INSERT statements. To predict outcomes in the following sections, **each independent example is evaluated from the initial table state**, unless sequential operations are explicitly stated.

Inspect the data:

~~~sql
SELECT ma_san_pham, gia_ban, so_luong_ton, trang_thai
FROM san_pham
ORDER BY ma_san_pham;
~~~

## 4. Assigning a Fixed Value to a Column

Simple update statement:

~~~sql
UPDATE san_pham
SET trang_thai = 'ACTIVE'
WHERE ma_san_pham = 'P04';
~~~

P04 changes from STOP to ACTIVE.

Columns not listed in SET are not directly reassigned by the statement. However, **triggers**, auto-updating columns, auditing mechanisms, or constraint side effects may produce additional changes depending on the DBMS design.

### 4.1. Choosing a Reliable Key

To modify a single product, prefer the identifying key:

~~~sql
WHERE ma_san_pham = 'P04'
~~~

Do not search solely by display name:

~~~sql
WHERE ten_san_pham = 'Hộp đựng'
~~~

because names can duplicate, change, or differ in diacritics and collation.

### 4.2. UPDATE with an Unsatisfied Condition

If P01 is currently ACTIVE:

~~~sql
UPDATE san_pham
SET trang_thai = 'ACTIVE'
WHERE ma_san_pham = 'P01'
  AND trang_thai = 'STOP';
~~~

no rows match. The statement can succeed syntactically while **modifying no data**.

## 5. The Biggest Risk: Forgetting WHERE

The following statement is valid on many systems:

~~~sql
UPDATE san_pham
SET trang_thai = 'STOP';
~~~

It can modify **all products**.

If you only want to stop one category:

~~~sql
UPDATE san_pham
SET trang_thai = 'STOP'
WHERE ma_danh_muc = 'B';
~~~

If you only want to stop one product:

~~~sql
UPDATE san_pham
SET trang_thai = 'STOP'
WHERE ma_san_pham = 'P03';
~~~

**WHERE determines the scope of impact.** A syntactically valid condition that is too broad still corrupts data.

### 5.1. Preview Before Modifying

~~~sql
SELECT
    ma_san_pham,
    ma_danh_muc,
    trang_thai
FROM san_pham
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE'
ORDER BY ma_san_pham;
~~~

On the sample data, this returns P01 and P02. Only then run:

~~~sql
UPDATE san_pham
SET trang_thai = 'REVIEW'
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

Note: A preview SELECT **does not lock the data in place**. Another transaction can modify the table between SELECT and UPDATE; consistency requires appropriate isolation/locking.

## 6. Combining AND, OR, and Parentheses

~~~sql
UPDATE san_pham
SET trang_thai = 'REVIEW'
WHERE (ma_danh_muc = 'A' OR ma_danh_muc = 'B')
  AND trang_thai = 'ACTIVE';
~~~

This statement selects P01, P02, and P03; it does not select P04 because it is STOP, nor P05 because it is not in A/B.

If you omit the parentheses:

~~~sql
WHERE ma_danh_muc = 'A'
   OR ma_danh_muc = 'B'
  AND trang_thai = 'ACTIVE'
~~~

**AND usually has higher precedence than OR.** The condition above is equivalent to:

~~~sql
WHERE ma_danh_muc = 'A'
   OR (ma_danh_muc = 'B' AND trang_thai = 'ACTIVE')
~~~

It can select even category A products that are STOP, contrary to the original intent.

### 6.1. Only Modify When Still in an Allowed State

~~~sql
UPDATE don_hang
SET trang_thai = 'DA_GIAO'
WHERE ma_don = 'D001'
  AND trang_thai = 'DANG_GIAO';
~~~

The prior-state condition expresses part of a **state transition**. If the order has already been canceled or delivered, UPDATE does not match, preventing arbitrary transitions from invalid states.

## 7. NULL in WHERE: Three-Valued Logic

In SQL, comparisons with NULL usually return **UNKNOWN**, not TRUE or FALSE.

~~~sql
WHERE ma_danh_muc = NULL
~~~

is not the way to find products without a category.

Correct:

~~~sql
UPDATE san_pham
SET ma_danh_muc = 'KHAC'
WHERE ma_danh_muc IS NULL;
~~~

With the sample data, only P05 changes category.

### 7.1. Negation Does Not Automatically Include NULL

~~~sql
WHERE ma_danh_muc <> 'A'
~~~

only reliably selects values other than A **that are not NULL**. P05 has ma_danh_muc NULL and is not selected because NULL <> 'A' evaluates to UNKNOWN.

If business logic also wants NULL:

~~~sql
WHERE ma_danh_muc <> 'A'
   OR ma_danh_muc IS NULL
~~~

### 7.2. NOT IN Can Be Affected by NULL

~~~sql
UPDATE san_pham
SET trang_thai = 'REVIEW'
WHERE ma_danh_muc NOT IN (
    SELECT ma_danh_muc FROM danh_muc_cam
);
~~~

If the subquery contains NULL, NOT IN may fail to return rows you expect to be "not in the list." For "no related row exists" semantics, consider NOT EXISTS:

~~~sql
UPDATE san_pham
SET trang_thai = 'REVIEW'
WHERE NOT EXISTS (
    SELECT 1
    FROM danh_muc_cam c
    WHERE c.ma_danh_muc = san_pham.ma_danh_muc
);
~~~

Even so, a product with NULL ma_danh_muc will not match a NULL in the child table via equality; you must explicitly define the policy for NULL keys.

## 8. Assigning a New Value Based on the Old Value

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton + 5
WHERE ma_san_pham = 'P01';
~~~

P01 increases from 10 to **15**.

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 2
WHERE ma_san_pham = 'P01';
~~~

P01 decreases from 10 to **8**, when evaluated independently from the initial data.

Distinguish:

| SET Expression | Meaning |
|---|---|
| so_luong_ton = 5 | Set stock to exactly 5 |
| so_luong_ton = so_luong_ton + 5 | Increase by 5 |
| so_luong_ton = so_luong_ton - 5 | Decrease by 5 |
| gia_ban = gia_ban * 1.10 | Increase by 10% |
| gia_ban = gia_ban * 0.90 | Decrease by 10% |
| gia_ban = gia_ban + 10000 | Increase by 10000 currency units |

A row with price 100000 becomes 110000 after a 10% increase; a row with price 200000 becomes 220000. Each row is computed from **that row's own value**, not from the updated price of another row.

## 9. Percentage Price Increases and Decreases

Suppose we increase prices by 10% for active products in category A:

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 1.10, 2)
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

Expected result:

| Code | Old Price | New Price |
|---|---:|---:|
| P01 | 100000.00 | 110000.00 |
| P02 | 200000.00 | 220000.00 |

Reduce P03 by 15%:

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 0.85, 2)
WHERE ma_san_pham = 'P03';
~~~

P03 drops from 50000 to 42500.

### 9.1. DECIMAL Matters for Money

For unit prices and currency, use exact decimal numeric types such as **DECIMAL/NUMERIC** with appropriate precision and scale. FLOAT/DOUBLE have binary representation rounding errors and require caution for monetary values.

Column example:

~~~sql
gia_ban DECIMAL(12, 2)
~~~

allows storing prices to the type's specified precision, though it does not by itself guarantee a correct financial formula.

### 9.2. Rounding Is Not a Minor Detail

You must agree on:

- **Half-up**, **half-even**, or another rounding rule?
- Round per line or after summing?
- Appropriate precision for the currency?
- Could numeric literals undergo implicit conversion or integer division?

Across different DBMSs, ROUND, casting, and multiplication results can differ by data type, so test on the target system.

### 9.3. Beware of Integer Division

~~~sql
SET gia_ban = gia_ban * (110 / 100)
~~~

may not yield a factor of 1.10 on every system if 110 and 100 are evaluated with integer division. Use decimal literals or explicit CAST to the proper type:

~~~sql
SET gia_ban = gia_ban * CAST(1.10 AS DECIMAL(5, 2))
~~~

and validate bounds on the new value.

## 10. Avoiding Negative Inventory Updates

If P01 has 10 in stock, the statement:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 12
WHERE ma_san_pham = 'P01';
~~~

could produce -2 and be rejected by CHECK. It is better to **update only when stock is sufficient**:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 2
WHERE ma_san_pham = 'P01'
  AND so_luong_ton >= 2;
~~~

If asked to subtract 12, the condition fails and no row is modified.

### 10.1. Validating the Quantity Parameter

The expression:

~~~sql
so_luong_ton = so_luong_ton - :qty
~~~

with qty = -3 will **increase** stock by 3. Therefore, you must validate **qty > 0** at the application layer and/or database layer.

### 10.2. CHECK and WHERE Have Different Roles

- **WHERE stock >= qty**: restricts which rows are allowed to be modified.
- **CHECK(stock >= 0)**: rejects new values that violate the invariant if the DBMS enforces constraints.
- **Transactions and locking**: ensure related steps do not race improperly.

Do not rely on one protection layer to replace all others.

## 11. Updating Multiple Columns at Once

~~~sql
UPDATE san_pham
SET trang_thai = 'HET_HANG',
    phien_ban = phien_ban + 1,
    ngay_cap_nhat = CURRENT_TIMESTAMP
WHERE ma_san_pham = 'P02'
  AND so_luong_ton = 0;
~~~

This statement simultaneously changes the status, increments the version, and records the timestamp.

### 11.1. Does SET Always Read Old Values?

Many DBMSs evaluate column expressions in SET using the row's old values. However, **MySQL single-table UPDATE** has left-to-right column assignment rules that can cause different behavior. For example:

~~~sql
UPDATE bang_mau
SET a = b,
    b = a
WHERE id = 1;
~~~

should not be assumed to be a **portable way to swap a and b**. If you need to swap two columns, verify how it behaves on the target DBMS or use an explicit approach that captures both original values.

### 11.2. Cross-Column Dependencies

If a single SET clause changes don_gia and also computes thanh_tien, you must know whether thanh_tien should use the **old or new unit price**. Use an explicit formula or precompute the agreed expression rather than relying on incidental evaluation order.

## 12. CASE: Computing New Values Conditionally

Syntax:

~~~sql
CASE
    WHEN dieu_kien_1 THEN gia_tri_1
    WHEN dieu_kien_2 THEN gia_tri_2
    ELSE gia_tri_mac_dinh
END
~~~

Example classifying inventory status:

~~~sql
UPDATE san_pham
SET trang_thai = CASE
    WHEN so_luong_ton = 0 THEN 'HET_HANG'
    WHEN so_luong_ton < 5 THEN 'SAP_HET'
    ELSE 'ACTIVE'
END
WHERE trang_thai IN ('ACTIVE', 'HET_HANG', 'SAP_HET');
~~~

Predicted result from the sample table:

| Code | Stock | Resulting Status |
|---|---:|---|
| P01 | 10 | ACTIVE |
| P02 | 0 | HET_HANG |
| P03 | 20 | ACTIVE |
| P04 | 4 | STOP, unchanged |
| P05 | 3 | SAP_HET |

**WHERE** decides which rows are considered. **CASE** decides which value is assigned to the selected rows.

### 12.1. WHEN Order Matters Greatly

Incorrect when trying to distinguish out-of-stock:

~~~sql
CASE
    WHEN so_luong_ton < 5 THEN 'SAP_HET'
    WHEN so_luong_ton = 0 THEN 'HET_HANG'
    ELSE 'ACTIVE'
END
~~~

Because 0 < 5, a quantity of 0 is matched by the first branch first. It is better to check **= 0 first**, then check **< 5**.

### 12.2. Missing ELSE Can Produce NULL

~~~sql
SET trang_thai = CASE
    WHEN so_luong_ton = 0 THEN 'HET_HANG'
END
~~~

If a row does not match any WHEN, CASE returns NULL. If the column is NOT NULL, the statement may fail; if nullable, the old status may be lost.

If you want to keep the existing value when unmatched:

~~~sql
ELSE trang_thai
~~~

or use WHERE to restrict the scope.

### 12.3. CASE for Multiple Rate Groups

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(
    gia_ban * CASE
        WHEN ma_danh_muc = 'A' THEN 1.10
        WHEN ma_danh_muc = 'B' THEN 1.05
        ELSE 1.00
    END,
    2
)
WHERE trang_thai = 'ACTIVE';
~~~

A increases by 10%, B by 5%, other categories keep their price; STOP row P04 is outside the UPDATE scope.

## 13. COALESCE and Missing Data

COALESCE returns the first non-NULL expression.

~~~sql
UPDATE san_pham
SET ma_danh_muc = COALESCE(ma_danh_muc, 'KHAC')
WHERE ma_danh_muc IS NULL;
~~~

Here it is equivalent to assigning 'KHAC' directly because WHERE only matches rows that are currently NULL.

### 13.1. NULL Plus a Number Is Still NULL

If stock is nullable:

~~~sql
SET so_luong_ton = so_luong_ton + 5
~~~

and so_luong_ton is NULL, the result is usually NULL.

You can write:

~~~sql
SET so_luong_ton = COALESCE(so_luong_ton, 0) + 5
~~~

but **only if NULL means 0 in business terms**. If NULL means "not yet counted," turning it into 0 destroys important information.

### 13.2. NULL Differs from Empty String

~~~sql
UPDATE khach_hang
SET ghi_chu = NULL
WHERE ma_khach = 'K1';
~~~

differs from:

~~~sql
UPDATE khach_hang
SET ghi_chu = ''
WHERE ma_khach = 'K1';
~~~

Many DBMSs distinguish NULL from an empty string, whereas Oracle traditionally treats empty strings as NULL in many contexts. You must clarify the rules when migrating data between systems.

## 14. Expressions Using Multiple Columns

Suppose table chi_tiet_don has:

~~~text
ma_don, ma_san_pham, so_luong, don_gia, ty_le_giam, thanh_tien
~~~

Where ty_le_giam is a ratio from 0 to 1:

~~~sql
UPDATE chi_tiet_don
SET thanh_tien = ROUND(
    so_luong * don_gia * (1 - ty_le_giam),
    2
)
WHERE ma_don = 'D001';
~~~

If ty_le_giam stores **10** to mean 10%, the formula above is wrong. You must standardize how percentages are stored or divide by 100 using an appropriate decimal type.

Items to verify:

1. Currency units and quantity units.
2. NULLs in so_luong/don_gia/ty_le_giam.
3. Negative numbers and allowed value ranges.
4. Rounding and overflow.
5. Effects when the same statement modifies don_gia and computes thanh_tien.

SQL cannot automatically detect whether an expression is valid in terms of **units of measure and business policy**.

## 15. WHERE with Numeric Ranges and Boundary Values

Reduce prices by 5% for prices in **[50000,100000)**:

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 0.95, 2)
WHERE gia_ban >= 50000
  AND gia_ban < 100000;
~~~

P03 and P04 are selected from the sample data. P01 with price exactly 100000 is **not** selected.

### 15.1. BETWEEN Includes Both Endpoints

~~~sql
WHERE gia_ban BETWEEN 50000 AND 100000
~~~

is typically equivalent to:

~~~sql
WHERE gia_ban >= 50000
  AND gia_ban <= 100000
~~~

Thus P01 gets selected as well. This is a common boundary bug when writing UPDATE statements for pricing policies.

### 15.2. Do Not Confuse Monetary Amounts with Percentages

- Reduce by 10%: gia_ban * 0.90.
- Reduce by 10000: gia_ban - 10000.
- Reduce a rate by 10 percentage points: rate - 0.10, not rate * 0.90.

Write out the business description and units before turning it into a SET formula.

## 16. Time-Based Updates

Suppose you want to change the status of orders placed on **April 10, 2026**:

~~~sql
UPDATE don_hang
SET trang_thai = 'CAN_DOI_SOAT'
WHERE thoi_diem_dat >= :report_start
  AND thoi_diem_dat < :report_end
  AND trang_thai = 'MOI';
~~~

With **report_start** as the start of April 10 and **report_end** as the start of April 11 in the business timezone, the half-open interval **[start,end)** covers the entire day without guessing fractional-second precision.

Do not write an upper bound of **23:59:59.999** if the column can have different or higher precision.

### 16.1. Current Date and Time Values

~~~sql
UPDATE don_hang
SET ngay_cap_nhat = CURRENT_TIMESTAMP
WHERE ma_don = 'D001';
~~~

CURRENT_TIMESTAMP is widely supported, though its data type, precision, and display timezone can vary by system.

### 16.2. Adding Seven Days by DBMS

**PostgreSQL:**

~~~sql
UPDATE hop_dong
SET ngay_het_han = ngay_het_han + INTERVAL '7 days'
WHERE ma_hop_dong = 'HD01';
~~~

**MySQL:**

~~~sql
UPDATE hop_dong
SET ngay_het_han = DATE_ADD(ngay_het_han, INTERVAL 7 DAY)
WHERE ma_hop_dong = 'HD01';
~~~

**SQL Server:**

~~~sql
UPDATE hop_dong
SET ngay_het_han = DATEADD(day, 7, ngay_het_han)
WHERE ma_hop_dong = 'HD01';
~~~

**Oracle Database:** for a DATE column, add the number of days:

~~~sql
UPDATE hop_dong
SET ngay_het_han = ngay_het_han + 7
WHERE ma_hop_dong = 'HD01';
~~~

**SQLite:** when the column stores timestamps in a format understood by datetime functions:

~~~sql
UPDATE hop_dong
SET ngay_het_han = datetime(ngay_het_han, '+7 days')
WHERE ma_hop_dong = 'HD01';
~~~

The patterns above **are not verbatim portable across DBMSs**; in SQLite storing DATE as text dates, you can use date(...) to preserve the format.

### 16.3. Seven Calendar Days Are Not Seven Business Days

If a contract needs **five business days added**, you must use a business/holiday calendar. Adding seven calendar days does not automatically handle holidays.

### 16.4. DST and Timezones

In regions with Daylight Saving Time, a local day can be 23 or 25 hours long. To UPDATE by **local calendar day**, determine the start of two consecutive days in the business timezone and convert to the stored timestamp type, rather than always adding a fixed 24 hours to an instant.

## 17. Updating Strings with Functions

Normalizing whitespace:

~~~sql
UPDATE khach_hang
SET ten_hien_thi = TRIM(ten_hien_thi)
WHERE ten_hien_thi IS NOT NULL;
~~~

Normalizing codes to uppercase:

~~~sql
UPDATE san_pham
SET ma_nhom_hien_thi = UPPER(ma_nhom_hien_thi)
WHERE ma_nhom_hien_thi IS NOT NULL;
~~~

Do not blindly apply UPPER/LOWER to every identifier: Unicode, collation, accents, and casing rules may carry business meaning.

### 17.1. String Concatenation Differs Across DBMSs

PostgreSQL/Oracle/SQLite commonly support the **||** concatenation operator. SQL Server commonly uses **+** or CONCAT, while MySQL commonly uses CONCAT. When the existing column is NULL, concatenation also requires an explicit NULL policy.

Cross-system conceptual example when CONCAT behaves as expected:

~~~sql
SET ghi_chu = CONCAT(COALESCE(ghi_chu, ''), ' [DA_XAC_NHAN]')
~~~

Re-running the statement can append the suffix a second time. If it must not repeat, add an idempotency condition or check the note state.

## 18. Scalar Subquery in SET

Suppose we have table danh_muc:

~~~sql
CREATE TABLE danh_muc (
    ma_danh_muc VARCHAR(20) PRIMARY KEY,
    ty_le_tang DECIMAL(5, 4) NOT NULL
);
~~~

Data:

| Category Code | Increase Rate |
|---|---:|
| A | 0.1000 |
| B | 0.0500 |

To increase prices according to the rate table:

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(
    gia_ban * (
        1 + (
            SELECT d.ty_le_tang
            FROM danh_muc d
            WHERE d.ma_danh_muc = san_pham.ma_danh_muc
        )
    ),
    2
)
WHERE trang_thai = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM danh_muc d
      WHERE d.ma_danh_muc = san_pham.ma_danh_muc
  );
~~~

### 18.1. A Scalar Subquery Must Have the Right Cardinality

A subquery used in a single-value position is expected to return:

- **One row, one column:** uses that value.
- **No rows:** usually produces NULL.
- **Multiple rows:** many DBMSs raise an error because multiple rows cannot be treated as a single value.

The danh_muc table has a PRIMARY KEY to guarantee one rate per category.

### 18.2. Why Add EXISTS?

If there is no matching category, the subquery has no value, arithmetic with NULL can produce NULL, and then attempting to assign it to a NOT NULL gia_ban fails. EXISTS ensures only products with a rate source are updated.

If business logic allows categories without a rate to keep their price, you can use COALESCE, but **only when that is an intentional policy**.

## 19. EXISTS and NOT EXISTS in WHERE

If you only need to know whether a product has **at least one order pending delivery**:

~~~sql
UPDATE san_pham
SET trang_thai = 'TAM_GIU'
WHERE trang_thai = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM chi_tiet_don ct
      JOIN don_hang d
        ON d.ma_don = ct.ma_don
      WHERE ct.ma_san_pham = san_pham.ma_san_pham
        AND d.trang_thai = 'CHO_GIAO'
  );
~~~

EXISTS checks **existence** without needing source columns for SET. A product with 50 pending orders is still **one target row** evaluated for update.

Conversely:

~~~sql
UPDATE san_pham
SET trang_thai = 'CHUA_TUNG_BAN'
WHERE NOT EXISTS (
    SELECT 1
    FROM chi_tiet_don ct
    WHERE ct.ma_san_pham = san_pham.ma_san_pham
);
~~~

marks products that have no corresponding row in order details. However, whether "never sold" includes canceled orders, archived data, and test orders is a **business rule** that must be stated clearly.

### 19.1. When to Use EXISTS Instead of UPDATE JOIN?

If you do not need columns from the other table to compute the new value, EXISTS usually expresses "has / does not have a relationship" more directly and reduces the risk of multiple matching source rows.

If SET needs a rate, price, or quantity from another table, use a subquery or the appropriate UPDATE FROM/JOIN syntax after ensuring uniqueness of the source value.

## 20. UPDATE from Another Table by Dialect

### 20.1. PostgreSQL — UPDATE ... FROM

~~~sql
UPDATE san_pham AS p
SET gia_ban = ROUND(p.gia_ban * (1 + d.ty_le_tang), 2)
FROM danh_muc AS d
WHERE d.ma_danh_muc = p.ma_danh_muc
  AND p.trang_thai = 'ACTIVE';
~~~

### 20.2. SQL Server — UPDATE alias FROM JOIN

~~~sql
UPDATE p
SET p.gia_ban = ROUND(p.gia_ban * (1 + d.ty_le_tang), 2)
FROM dbo.san_pham AS p
JOIN dbo.danh_muc AS d
    ON d.ma_danh_muc = p.ma_danh_muc
WHERE p.trang_thai = 'ACTIVE';
~~~

### 20.3. MySQL — UPDATE JOIN SET

~~~sql
UPDATE san_pham AS p
JOIN danh_muc AS d
  ON d.ma_danh_muc = p.ma_danh_muc
SET p.gia_ban = ROUND(p.gia_ban * (1 + d.ty_le_tang), 2)
WHERE p.trang_thai = 'ACTIVE';
~~~

### 20.4. Oracle — Correlated Subquery or MERGE

Oracle commonly uses a scalar subquery as in section 18 or MERGE:

~~~sql
MERGE INTO san_pham p
USING danh_muc d
ON (p.ma_danh_muc = d.ma_danh_muc)
WHEN MATCHED THEN
    UPDATE SET p.gia_ban =
        ROUND(p.gia_ban * (1 + d.ty_le_tang), 2)
    WHERE p.trang_thai = 'ACTIVE';
~~~

MERGE has its own rules regarding source-to-target matching, determinism, and columns appearing in ON. Do not treat it as a verbatim drop-in replacement for every UPDATE JOIN.

### 20.5. SQLite — Recent Versions with UPDATE FROM

SQLite 3.33.0+ supports UPDATE FROM in a style close to PostgreSQL:

~~~sql
UPDATE san_pham AS p
SET gia_ban = ROUND(p.gia_ban * (1 + d.ty_le_tang), 2)
FROM danh_muc AS d
WHERE d.ma_danh_muc = p.ma_danh_muc
  AND p.trang_thai = 'ACTIVE';
~~~

DECIMAL precision in SQLite must be examined separately due to its flexible type system.

| DBMS | Common Pattern for Updating from a Related Source |
|---|---|
| PostgreSQL | UPDATE target SET ... FROM source WHERE ... |
| SQL Server | UPDATE alias SET ... FROM target JOIN source |
| MySQL | UPDATE target JOIN source SET ... WHERE ... |
| Oracle | Scalar subquery/MERGE depending on version |
| Newer SQLite | UPDATE target SET ... FROM source WHERE ... |

## 21. One Target Row Matching Multiple Source Rows

Suppose table khuyen_mai has:

| Category | Increase Rate |
|---|---:|
| A | 0.10 |
| A | 0.20 |

If you UPDATE category A products via JOIN, each P01/P02 row can match **two rates**. The resulting price chosen may be **non-deterministic** or raise an error, depending on the DBMS and statement.

Do not treat "UPDATE succeeded" as proof that the result is correct.

### 21.1. Solution 1: Guarantee a Unique Source

If business rules allow only one rate per category:

~~~sql
UNIQUE (ma_danh_muc)
~~~

on the source table is the appropriate constraint.

### 21.2. Solution 2: Pick One Source by an Explicit Rule

If business rules want the highest increase rate:

~~~sql
SELECT ma_danh_muc, MAX(ty_le_tang) AS ty_le_tang
FROM khuyen_mai
GROUP BY ma_danh_muc;
~~~

Then JOIN with the grouped result. However, **MAX is only right if policy requires MAX**. For promotions with effective dates or priorities, you may need the latest valid record rather than the maximum value.

### 21.3. Verify the Grain

Before updating from a JOIN, ask:

> Does each **target row identified by ma_san_pham** have exactly **one** set of source values to assign?

If not, resolve the cardinality issue first.

## 22. UPDATE Using Aggregate Results

Suppose table khach_hang has column tong_so_don, and don_hang stores ma_khach:

~~~sql
UPDATE khach_hang
SET tong_so_don = (
    SELECT COUNT(*)
    FROM don_hang d
    WHERE d.ma_khach = khach_hang.ma_khach
);
~~~

COUNT(*) always returns a numeric value even when there are no matching rows (0), unlike a scalar subquery selecting a regular column which may return NULL when no rows match.

### 22.1. Performance of Correlated Subqueries

On large tables, correlated queries can be expensive. Consider:

- An index on don_hang.ma_khach.
- Pre-aggregating with GROUP BY and then UPDATE FROM/JOIN.
- Updating only customers related to recently changed orders.
- Execution plans and DBMS statistics.

### 22.2. Precomputed Aggregates Can Become Stale

If orders are inserted or deleted concurrently, a stored tong_so_don may no longer match. You need a mechanism to maintain consistency or recompute aggregates when needed.

## 23. Self-Referencing UPDATE on the Same Table

Conceptual example marking products priced above average:

~~~sql
UPDATE san_pham
SET trang_thai = 'GIA_CAO'
WHERE gia_ban > (
    SELECT AVG(gia_ban)
    FROM san_pham
);
~~~

**Not every DBMS accepts the same form of self-reading the target table inside a subquery.** MySQL has restrictions on an UPDATE directly re-reading the target table; a derived table/CTE or alternative formulation is needed. You must check which snapshot the average price is computed from and what the execution plan does.

If requirements call for using a fixed average price **before the update**, determine it explicitly with an appropriate transaction/CTE/computation source rather than relying on undocumented behavior.

## 24. UPDATE and Transactions

A transaction can group multiple statements into a single logical unit:

~~~sql
BEGIN;

UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 1.10, 2)
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';

SELECT ma_san_pham, gia_ban
FROM san_pham
WHERE ma_danh_muc = 'A'
ORDER BY ma_san_pham;

-- If accepting the changes:
COMMIT;

-- Or to cancel before committing:
-- ROLLBACK;
~~~

The snippet illustrates **two choices**, not running COMMIT and ROLLBACK back-to-back in the same transaction.

### 24.1. Differences in Starting Transactions

| DBMS | Common Syntax |
|---|---|
| PostgreSQL | BEGIN |
| MySQL | START TRANSACTION |
| SQL Server | BEGIN TRANSACTION |
| Oracle | DML transactions typically start implicitly; explicit COMMIT/ROLLBACK |
| SQLite | BEGIN |

Autocommit, table engines, DDL inside transactions, triggers, and errors behave differently. Understand your actual environment before assuming an UPDATE can always be rolled back.

### 24.2. ROLLBACK After COMMIT Does Not Undo Committed Changes

ROLLBACK while a transaction is still open can usually undo DML in that transaction. After COMMIT, a new ROLLBACK **does not restore pre-commit data**. Important updates need backups, audit trails, or undo scripts.

### 24.3. SELECT Before UPDATE Does Not Lock Data

Two transactions can modify the same data between your preview and your UPDATE. When you need a stable row set, use appropriate isolation, locks, or version predicates.

## 25. Checking the Updated Row Count

An UPDATE filtering by a unique key typically expects **at most 1 row**. If the count is 0, possible causes include:

- The key does not exist.
- The old status does not match.
- Insufficient stock.
- Version mismatch.
- The row was modified or deleted by another transaction.

For category-wide updates, many rows may be affected and must be evaluated against expectations.

### 25.1. Matched Rows vs. Changed Rows

For example, P01 is already ACTIVE:

~~~sql
UPDATE san_pham
SET trang_thai = 'ACTIVE'
WHERE ma_san_pham = 'P01';
~~~

One row **matches WHERE**, but the final value does not change. DBMSs/drivers may report **matched** or **changed** row counts differently depending on configuration and API. Do not assume the returned count has the same meaning across all systems.

### 25.2. Update Only When the Value Differs

~~~sql
UPDATE san_pham
SET trang_thai = 'ACTIVE'
WHERE ma_san_pham = 'P01'
  AND (
      trang_thai IS NULL
      OR trang_thai <> 'ACTIVE'
  );
~~~

If the column is NOT NULL, you can omit the IS NULL branch. In DBMSs with IS DISTINCT FROM, you can use an appropriate null-safe condition.

Triggers and automatic updated_at columns may still fire even when SET assigns an unchanged value; verify the configuration.

## 26. RETURNING, OUTPUT, and Post-UPDATE Values

### 26.1. PostgreSQL

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 1.10, 2)
WHERE ma_san_pham = 'P01'
RETURNING ma_san_pham, gia_ban, phien_ban;
~~~

RETURNING returns the updated rows and post-update values. Support for returning both old and new values simultaneously has version-specific syntax; do not assume all PostgreSQL versions support the same OLD/NEW alias syntax.

### 26.2. SQLite 3.35+

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton + 5
WHERE ma_san_pham = 'P01'
RETURNING ma_san_pham, so_luong_ton;
~~~

### 26.3. SQL Server

~~~sql
UPDATE dbo.san_pham
SET gia_ban = gia_ban * 1.10
OUTPUT
    deleted.ma_san_pham,
    deleted.gia_ban AS gia_cu,
    inserted.gia_ban AS gia_moi
WHERE ma_san_pham = 'P01';
~~~

OUTPUT can read values from the inserted/deleted pseudo-tables. When a table has triggers, direct OUTPUT may have restrictions; check the configuration.

### 26.4. Oracle

Oracle supports RETURNING ... INTO in PL/SQL / OUT variable contexts:

~~~sql
UPDATE san_pham
SET gia_ban = gia_ban * 1.10
WHERE ma_san_pham = :ma
RETURNING gia_ban INTO :gia_moi;
~~~

Do not confuse this with a SELECT returning a ResultSet like PostgreSQL.

### 26.5. MySQL

In mainstream MySQL versions, UPDATE does not have a general RETURNING clause with the same syntax as PostgreSQL. You can check the row count and then SELECT within a transaction, or use another suitable mechanism. MariaDB and MySQL are separate products with different feature sets.

## 27. Lost Updates and Concurrent Edits to the Same Row

Suppose P01 has stock 10. Two transactions both read 10:

~~~text
T1 reads 10, sells 2 -> app computes 8.
T2 reads 10, sells 3 -> app computes 7.
T1 writes stock = 8.
T2 writes stock = 7.
~~~

The final result becomes 7, even though total sold was 5 and true stock should be **5**. This is a **lost update**: one modification is overwritten.

### 27.1. Relative Update in the Database

Instead of reading and sending an absolute value:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 2
WHERE ma_san_pham = 'P01'
  AND so_luong_ton >= 2;
~~~

The other transaction similarly subtracts 3. In a DBMS with transactions and proper row locking, these UPDATE operations can be serialized on the row, reducing the risk of overwriting with stale application-computed values.

However, **the overall workflow** still needs transactions, isolation, deadlock/timeout handling, retries, and synchronization with orders.

### 27.2. Optimistic Locking with a Version Column

The application reads P01 with phien_ban = 1. When updating:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 2,
    phien_ban = phien_ban + 1,
    ngay_cap_nhat = CURRENT_TIMESTAMP
WHERE ma_san_pham = 'P01'
  AND phien_ban = 1
  AND so_luong_ton >= 2;
~~~

If another transaction has already incremented the version, WHERE no longer matches. The application must treat 0 rows as **a possible conflict or unmet condition**, never silently returning success.

Every competing code path on the same entity must maintain the version consistently. If one UPDATE modifies the row but forgets to increment phien_ban, optimistic locking can fail.

### 27.3. Pessimistic Locking

PostgreSQL/MySQL/Oracle support SELECT ... FOR UPDATE to lock rows according to product rules. SQL Server uses different lock hints, and SQLite uses its own transaction/write-lock mechanism. Locking coordinates access but can increase contention or deadlocks; keep transactions short and handle errors.

## 28. Preventing Price-Increase Jobs from Running Repeatedly

Suppose a 10% price-increase campaign runs:

~~~sql
UPDATE san_pham
SET gia_ban = gia_ban * 1.10
WHERE ma_danh_muc = 'A';
~~~

P01: 100000 → 110000 after the first run; if run again: **121000**.

This statement is **not idempotent**.

| SET | Same Final Value When Re-Run? |
|---|---|
| trang_thai = 'ACTIVE' | Usually yes, aside from audit/triggers |
| so_luong_ton = so_luong_ton + 5 | No |
| gia_ban = gia_ban * 1.10 | No |
| gia_ban = gia_goc * 1.10 | Possibly, if gia_goc is fixed and fits business rules |

Control strategies:

- A campaign ID and an applied-tracking table with UNIQUE.
- An idempotency key for business write requests.
- Appropriate flags/versions updated in the same transaction.
- Computing prices from an immutable base price if the requirement is a baseline-derived price.

Merely running a SELECT for "not yet applied" before UPDATE without constraints/transactions can still fail under concurrency.

## 29. Updating by ID List and Authorization Scope

~~~sql
UPDATE san_pham
SET trang_thai = 'REVIEW'
WHERE ma_san_pham IN ('P01', 'P03', 'P05');
~~~

IN selects rows whose keys appear in the list; duplicate IDs in the list do not cause a row to be updated multiple times.

Cases to handle:

- Empty lists (`IN ()` is invalid on many systems).
- Oversized lists exceeding parameter limits.
- Non-existent, unauthorized, or already-deleted IDs.
- Identical keys across different tenants.

### 29.1. Multi-Tenant Systems Must Enforce Reliable Scope

~~~sql
UPDATE san_pham
SET trang_thai = 'REVIEW'
WHERE tenant_id = ?
  AND ma_san_pham = ?;
~~~

This pattern applies to real-world tables with a tenant_id column. The tenant must come from the **server's authenticated context**, never trusting arbitrary client-supplied tenant values.

## 30. Batch Updates

There is no portable syntax to limit updated row counts across all DBMSs.

**MySQL** supports ORDER BY/LIMIT for single-table UPDATE subject to version rules:

~~~sql
UPDATE cong_viec
SET trang_thai = 'DANG_XU_LY'
WHERE trang_thai = 'CHO'
ORDER BY ma_cong_viec
LIMIT 100;
~~~

**SQL Server** has UPDATE TOP(...), but TOP does not guarantee order by itself; select stable IDs if you need strictly the first 100 rows.

**PostgreSQL** commonly uses a CTE to select keys:

~~~sql
WITH duoc_chon AS (
    SELECT id
    FROM cong_viec
    WHERE trang_thai = 'CHO'
    ORDER BY id
    LIMIT 100
)
UPDATE cong_viec AS c
SET trang_thai = 'DANG_XU_LY'
FROM duoc_chon AS d
WHERE c.id = d.id;
~~~

In a multi-worker environment, the CTE pattern above is not enough to stop two workers from grabbing the same job. You may need FOR UPDATE SKIP LOCKED or an appropriate DBMS concurrency mechanism.

**Do not use an increasing OFFSET** on a dataset where the UPDATE itself changes the WHERE condition: rows can be skipped as processed records leave the paginated set.

## 31. Constraints, Triggers, and Foreign Key Relationships

UPDATE is governed by more than just WHERE/SET:

- **NOT NULL** rejects invalid NULL values.
- **CHECK** can block negative prices or stock.
- **UNIQUE/PRIMARY KEY** blocks duplicate keys.
- **FOREIGN KEY** blocks references to non-existent parent rows.
- **ON UPDATE CASCADE** can update child foreign keys when a parent key changes, depending on schema design.
- **Triggers** can write audit logs or modify secondary data.
- **Generated/computed columns** may disallow direct SET assignment.
- **Views** may only be updatable under specific conditions.

### 31.1. Changing a Primary Key Is a Sensitive Operation

~~~sql
UPDATE san_pham
SET ma_san_pham = 'P99'
WHERE ma_san_pham = 'P01';
~~~

If P01 is referenced by orders, UPDATE may be blocked by an FK or trigger cascading updates. Do not modify identifying keys when the actual requirement is only changing the **display name**.

### 31.2. UPDATE and Soft Delete

~~~sql
UPDATE san_pham
SET trang_thai = 'DA_XOA'
WHERE ma_san_pham = 'P01';
~~~

is called a **soft delete** when the application hides a record without physically deleting it. It differs from DELETE:

- FK relationships remain intact.
- Read queries must filter out deleted statuses.
- UNIQUE constraints may still reserve keys of soft-deleted rows.
- Actual data purging and auditing processes must be designed separately.

## 32. Pre- and Post-UPDATE Control Workflow

**Step 1 — Clearly define the business condition.**

Example: "Increase prices by 10% for ACTIVE products in category A, exactly once per campaign."

**Step 2 — SELECT to preview the exact target rows.**

~~~sql
SELECT ma_san_pham, gia_ban, trang_thai
FROM san_pham
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

**Step 3 — Test-calculate the new values with SELECT without modifying data.**

~~~sql
SELECT
    ma_san_pham,
    gia_ban AS gia_cu,
    ROUND(gia_ban * 1.10, 2) AS gia_du_kien
FROM san_pham
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

**Step 4 — Ensure campaign/idempotency tracking and an appropriate transaction.**

**Step 5 — Run UPDATE with the exact condition.**

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 1.10, 2)
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

**Step 6 — Verify affected row count and post-update values**, optionally using RETURNING/OUTPUT depending on the DBMS.

**Step 7 — COMMIT or ROLLBACK** per policy, saving audit logs/backups for significant changes.

Previewing is essential, but it **does not replace concurrency control**.

## 33. UPDATE via Java/JDBC

Example deducting inventory using PreparedStatement:

~~~java
String sql = """
    UPDATE san_pham
    SET so_luong_ton = so_luong_ton - ?,
        phien_ban = phien_ban + 1
    WHERE ma_san_pham = ?
      AND so_luong_ton >= ?
      AND phien_ban = ?
      AND trang_thai = 'ACTIVE'
    """;

int quantity = 2;
String productId = "P01";
int expectedVersion = 1;

if (quantity <= 0) {
    throw new IllegalArgumentException("Quantity must be > 0");
}

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, quantity);
    ps.setString(2, productId);
    ps.setInt(3, quantity);
    ps.setInt(4, expectedVersion);

    int affected = ps.executeUpdate();
    if (affected == 1) {
        System.out.println("Update successful");
    } else {
        System.out.println(
            "Not found, insufficient stock, or version conflict"
        );
    }
}
~~~

In multi-tenant applications, add the tenant condition to WHERE. If inventory deduction must accompany order insertion, both operations must be inside the **same transaction** when using one database.

### 33.1. Why Use PreparedStatement?

- Avoids concatenating user input into SQL and reduces SQL injection risk.
- Binds numeric, string, and date/time types properly.
- Makes update conditions easy to control.
- Makes it easy to inspect row counts and SQL errors.

PreparedStatement generally **cannot bind table or column names**. If the UI lets users pick which column to update, the server must enforce an explicit allowlist of column names rather than arbitrary string concatenation.

### 33.2. Affected Rows Conventions

Do not inspect only the returned number; when the result is 0, you may need to re-read the row to distinguish non-existence, insufficient stock, version mismatch, or invalid status. Across DBMSs/drivers, **matched rows** and **changed rows** may be reported differently when assigning an unchanged value.

## 34. Integrated Scenario: Deducting Stock and Recording an Order

A customer buys two units of P01:

~~~text
BEGIN TRANSACTION
    |
    +-- Validate input qty > 0, tenant, and permissions
    |
    +-- UPDATE inventory:
    |   stock = stock - qty
    |   WHERE product = P01
    |     AND stock >= qty
    |     AND status = ACTIVE
    |     AND tenant = currentTenant
    |
    +-- If row count is not as expected:
    |       ROLLBACK, return appropriate response
    |
    +-- INSERT order/order items, along with idempotency key
    |
    +-- If constraint/INSERT fails:
    |       ROLLBACK
    |
    +-- If all steps succeed:
            COMMIT
~~~

If inventory deduction is committed but order creation fails, the system loses inventory without a corresponding order. If order creation is committed first and inventory deduction fails, an order can exist despite insufficient stock.

When all steps reside in the **same transactional database**, a transaction guarantees atomicity. If external payment services are involved, a single SQL transaction generally cannot roll back external side effects; you need saga/outbox/idempotency patterns at the architectural level.

### 34.1. Retries Can Deduct Stock Twice

If a client loses connection after COMMIT and resends the request, and the application fails to recognize the already-processed request, it can deduct stock a second time. You need a **unique request_id** or idempotency key enforced at the DB level with consistent retry handling.

## 35. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Forgetting WHERE | Modifies entire table | Preview, transaction, scope check |
| WHERE on non-unique name | Modifies multiple entities | Use identifying key |
| Missing tenant in WHERE | Modifies wrong organization's data | Filter tenant from trusted context |
| Wrong AND/OR precedence | Broadens update scope | Add explicit parentheses |
| WHERE col = NULL | Fails to match NULL | Use IS NULL |
| Assuming WHERE col <> x includes NULL | Skips NULL rows | Add OR IS NULL when needed |
| NOT IN with subquery containing NULL | May return unexpectedly empty set | NOT EXISTS / explicit NULL policy |
| SET absolute price instead of relative | Wrong formula | Distinguish assignment vs calculation |
| Running 10% increase SET twice | Compound 21% increase | Idempotency / campaign tracking |
| Deducting stock without checking sufficiency | Negative stock / CHECK error | WHERE stock >= qty |
| Accepting negative qty | Subtraction becomes addition | Validate input |
| Casual use of FLOAT for money | Precision errors | DECIMAL/NUMERIC, explicit ROUND |
| Broad CASE branch before narrow branch | Misclassification | Order WHEN branches by priority |
| CASE missing ELSE | Unexpected NULLs | ELSE old column or WHERE |
| Unconditionally COALESCE NULL to 0 | Hides missing data | Define NULL semantics |
| SET subquery returns multiple rows | Error or non-deterministic result | UNIQUE / explicit source selection |
| Subquery returns no rows | Assigns NULL | EXISTS or intentional fallback policy |
| UPDATE JOIN one target to many sources | Non-deterministic value | Ensure cardinality |
| Using wrong dialect for UPDATE JOIN | Syntax error | Check DBMS and version |
| Swapping two columns in SET without verifying | Behavior differs across systems | Follow DBMS semantics |
| Previewing with SELECT then assuming data stays static | Race condition | Transaction / isolation / version |
| Ignoring row count | Assumes update succeeded | Check and respond appropriately |
| Writing absolute value from prior SELECT | Lost update | Relative UPDATE / locking |
| Forgetting to increment version on write | Broken optimistic lock | Consistent version rules |
| Assuming ROLLBACK undoes COMMIT | Cannot recover data | Backup / audit / recovery |
| Batching without stable key/ID | Missed or duplicated rows | Stable key selection, locking |
| Filtering dates up to 23:59:59 | Misses fractional seconds | Half-open interval |
| Arbitrarily changing primary key | FK/cascade side effects | Understand constraints |
| Updating historical price records | Loses past pricing | Effective-date versioning / as-of |

## 36. Key Test Cases

| Case | What to Verify |
|---|---|
| Single valid key | Only the one target row is modified |
| Non-existent key | No automatic INSERT; appropriate response |
| Multiple rows in same category | Exact set matching WHERE is modified |
| Disallowed status | Not modified |
| Price at exact lower bound | Selected if >= |
| Price at exact upper bound | Not selected if < |
| Filter column contains NULL | Uses IS NULL / correct policy |
| Exact sufficient stock | Stock becomes 0 after deduction |
| Insufficient stock | Not deducted |
| Zero or negative quantity | Rejected |
| Price increase re-run | Detects non-idempotent behavior |
| Subquery with no source row | Does not wrongly assign NULL |
| Subquery with multiple source rows | Does not pick ambiguous data |
| CASE with multiple matching WHENs | Correct priority branch taken |
| CASE with no match | Correct ELSE applied |
| Decimal near limits | No overflow or bad rounding |
| Assigning unchanged value | Understand matched/changed rows |
| Triggers/audit | Side effects match design |
| FK/UNIQUE/CHECK errors | Transaction handles cleanly |
| Version already changed | UPDATE does not overwrite |
| Two requests deducting stock concurrently | No lost updates |
| Mid-transaction failure | No partial/inconsistent data left |
| Different tenant with same ID | Not modified |
| Timestamp right on day boundary | Half-open [start,end) works properly |
| Retry after timeout | Business operation not applied twice |

## 37. Practice Exercises with Answers

The dataset is the san_pham table from section 3, and each exercise starts independently from the initial data unless stated otherwise. UPDATE statements are intended only for a practice environment.

### Exercise 1 — Set a Fixed Price

Set gia_ban of P01 to 130000.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET gia_ban = 130000
WHERE ma_san_pham = 'P01';
~~~

</details>

### Exercise 2 — Increase Stock

Increase stock of P03 by 7. What is the new stock?

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton + 7
WHERE ma_san_pham = 'P03';
~~~

Stock goes from 20 to **27**.

</details>

### Exercise 3 — Filtered Price Increase

Increase prices by 10% for ACTIVE products in category A.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 1.10, 2)
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

P01 increases to 110000; P02 increases to 220000.

</details>

### Exercise 4 — UPDATE Missing WHERE

What happens if you write SET trang_thai='STOP' without a WHERE clause?

<details>
<summary>Answer</summary>

It can change **every row** to STOP. Always add a scoping condition and preview with SELECT.

</details>

### Exercise 5 — Out of Stock

Change only ACTIVE rows with 0 stock to HET_HANG. Which code is modified?

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET trang_thai = 'HET_HANG'
WHERE trang_thai = 'ACTIVE'
  AND so_luong_ton = 0;
~~~

Only **P02**.

</details>

### Exercise 6 — CASE by Stock

Stock 0 is HET_HANG, 1 to 4 is SAP_HET, otherwise ACTIVE. Do not modify STOP rows.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET trang_thai = CASE
    WHEN so_luong_ton = 0 THEN 'HET_HANG'
    WHEN so_luong_ton < 5 THEN 'SAP_HET'
    ELSE 'ACTIVE'
END
WHERE trang_thai <> 'STOP';
~~~

P02 becomes HET_HANG; P05 becomes SAP_HET; P04 remains STOP.

</details>

### Exercise 7 — NULL

Assign 'KHAC' where category code is NULL.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET ma_danh_muc = 'KHAC'
WHERE ma_danh_muc IS NULL;
~~~

P05 changes.

</details>

### Exercise 8 — Negation and NULL

Why does WHERE ma_danh_muc <> 'A' skip P05?

<details>
<summary>Answer</summary>

Because P05 has ma_danh_muc NULL; comparing <> with NULL evaluates to UNKNOWN. To include NULL as well, add **OR ma_danh_muc IS NULL**.

</details>

### Exercise 9 — Boundary Values

Reduce prices by 5% for prices from 50000 up to (but below) 100000. Which codes are selected?

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 0.95, 2)
WHERE gia_ban >= 50000
  AND gia_ban < 100000;
~~~

P03 and P04; P01 has price 100000 so it does not satisfy the upper bound.

</details>

### Exercise 10 — Safe Stock Deduction

Deduct 6 from P01 stock if sufficient.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 6
WHERE ma_san_pham = 'P01'
  AND so_luong_ton >= 6;
~~~

Stock drops from 10 to 4.

</details>

### Exercise 11 — Negative Quantity

Why must qty = -3 be rejected before executing stock = stock - qty?

<details>
<summary>Answer</summary>

Because subtracting a negative number will **increase stock by 3**. Validate qty > 0 before binding; a stock >= 0 constraint will not catch this business bug.

</details>

### Exercise 12 — Non-Idempotent

P01 costs 100000. Run a 10% price increase twice. What is the final price?

<details>
<summary>Answer</summary>

100000 → 110000 → **121000**. Relative calculations are not idempotent; campaign tracking is needed if it should run only once.

</details>

### Exercise 13 — Multiple Columns

Transition P02 to HET_HANG, increment version by 1, and record the timestamp.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET trang_thai = 'HET_HANG',
    phien_ban = phien_ban + 1,
    ngay_cap_nhat = CURRENT_TIMESTAMP
WHERE ma_san_pham = 'P02'
  AND so_luong_ton = 0;
~~~

</details>

### Exercise 14 — CASE Missing ELSE

What is the risk if CASE only has WHEN stock=0 THEN 'HET_HANG' and updates the whole table?

<details>
<summary>Answer</summary>

Rows with non-zero stock can receive NULL, corrupting status or causing a NOT NULL error. Add ELSE or a scoping WHERE clause.

</details>

### Exercise 15 — Scalar Subquery with No Source

If SET gia = (SELECT gia_moi ...), but the subquery returns no rows, what happens?

<details>
<summary>Answer</summary>

A scalar subquery usually returns NULL when no rows match. Use EXISTS to avoid updating rows without a source, or an intentional default rule.

</details>

### Exercise 16 — Multiple Matching Sources

A product matches two rate entries in an UPDATE JOIN. Can you rely on the DBMS to automatically pick the right one?

<details>
<summary>Answer</summary>

**No.** Value selection may be non-deterministic or throw an error. You need a unique source constraint or an explicit selection rule, such as the price record effective at the time.

</details>

### Exercise 17 — EXISTS

Mark products that already appear in order details as DA_CO_DON.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET trang_thai = 'DA_CO_DON'
WHERE EXISTS (
    SELECT 1
    FROM chi_tiet_don ct
    WHERE ct.ma_san_pham = san_pham.ma_san_pham
);
~~~

</details>

### Exercise 18 — Dialect

Which DBMS commonly uses the UPDATE ... JOIN ... SET syntax?

<details>
<summary>Answer</summary>

**MySQL**. PostgreSQL uses UPDATE ... SET ... FROM; SQL Server uses UPDATE alias ... FROM ... JOIN; Oracle commonly uses subqueries/MERGE.

</details>

### Exercise 19 — Lost Update

Why can two transactions both reading stock 10—one writing 8 and one writing 7—lose one stock deduction?

<details>
<summary>Answer</summary>

Both new values are calculated from the same old value. The later write overwrites the earlier write. You need database-side relative updates, transactions/locking, or proper optimistic locking.

</details>

### Exercise 20 — Version

Write an UPDATE deducting 2 from P01 stock only when phien_ban=4, while incrementing the version.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - 2,
    phien_ban = phien_ban + 1
WHERE ma_san_pham = 'P01'
  AND so_luong_ton >= 2
  AND phien_ban = 4;
~~~

If no row is modified, the application must handle the conflict or unmet condition.

</details>

### Exercise 21 — Preview

Write a SELECT showing old prices and expected prices after a 10% increase for ACTIVE products in A.

<details>
<summary>Answer</summary>

~~~sql
SELECT
    ma_san_pham,
    gia_ban AS gia_cu,
    ROUND(gia_ban * 1.10, 2) AS gia_moi
FROM san_pham
WHERE ma_danh_muc = 'A'
  AND trang_thai = 'ACTIVE';
~~~

</details>

### Exercise 22 — ROLLBACK

You spot an UPDATE with the wrong WHERE inside an uncommitted transaction. What can you do?

<details>
<summary>Answer</summary>

If the operation is in a transaction that supports rollback, run **ROLLBACK before COMMIT**. After COMMIT, you need a different recovery/reversal procedure.

</details>

### Exercise 23 — PostgreSQL RETURNING

Write an UPDATE increasing P01's price by 10% and returning the new price.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET gia_ban = ROUND(gia_ban * 1.10, 2)
WHERE ma_san_pham = 'P01'
RETURNING ma_san_pham, gia_ban;
~~~

</details>

### Exercise 24 — Soft Delete

To hide P03 from lists while preserving historical relationships, choose UPDATE or DELETE?

<details>
<summary>Answer</summary>

Use **UPDATE trang_thai = 'DA_XOA'** (soft delete). Remember to filter status on reads, keep audit trails, and note that constraints/FKs remain active.

</details>

### Exercise 25 — Date Bounds

Why is filtering dates with [day start, next day start) usually better than an upper bound of 23:59:59?

<details>
<summary>Answer</summary>

Because timestamps have fractional seconds and varying precisions. An exclusive upper bound at the start of the next day avoids missing values near the end of the day when boundaries are computed in the business timezone.

</details>

### Exercise 26 — SET Evaluation Order

Why shouldn't you assume SET a=b, b=a swaps two columns properly on every DBMS?

<details>
<summary>Answer</summary>

Some systems (notably MySQL single-table UPDATE) have different evaluation-order rules for column assignments. Use a specifically compatible approach and verify old/new value semantics.

</details>

### Exercise 27 — Affected Rows

P01 is already ACTIVE; UPDATE SET trang_thai='ACTIVE' WHERE id='P01'. Can you conclude the value actually changed?

<details>
<summary>Answer</summary>

**No.** The row matched WHERE, but the status did not change. Matched/changed row counts and triggers/audits may behave differently depending on the DBMS/driver.

</details>

### Exercise 28 — Multi-Tenant

Two tenants both have product code P01. What must be added to WHERE so you don't modify the wrong tenant?

<details>
<summary>Answer</summary>

Add **tenant_id = :current_tenant** to WHERE alongside ma_san_pham = 'P01'. The tenant must come from a trusted security context.

</details>

### Exercise 29 — Historical Data

Why can overwriting an old price with UPDATE corrupt past order reports?

<details>
<summary>Answer</summary>

Prices applied in the past are lost. If changes over time must be preserved, keep price versions with valid_from/valid_to ranges and query as-of.

</details>

### Exercise 30 — Comprehensive Business Case

Write an UPDATE deducting 3 from P01 stock, only when ACTIVE, sufficient stock exists, and tenant and version match; simultaneously record the timestamp and increment the version.

<details>
<summary>Answer</summary>

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - ?,
    phien_ban = phien_ban + 1,
    ngay_cap_nhat = CURRENT_TIMESTAMP
WHERE tenant_id = ?
  AND ma_san_pham = ?
  AND trang_thai = 'ACTIVE'
  AND so_luong_ton >= ?
  AND phien_ban = ?;
~~~

Bind qty=3 at the two corresponding positions, tenant from the authenticated context, product code P01, and the previously read version. The actual table is assumed to have a tenant_id column. Check the affected row count and place the update alongside order recording in an appropriate transaction.

</details>

## 38. Conclusion and Key Principles to Remember

1. **UPDATE** modifies existing rows; **SET** computes new values, and **WHERE** limits the scope of modification.
2. **Omitting WHERE** can modify an entire table. Preview with SELECT, verify permissions, and use appropriate transactions.
3. **SET gia = 120000** differs from **SET gia = gia * 1.10**; relative expressions are not automatically idempotent.
4. **CASE** determines new values by branch; **WHERE** selects rows. Missing ELSE can produce NULL.
5. **NULL** follows three-valued logic in WHERE; IS NULL and NULL-handling rules must be explicit.
6. **DECIMAL/NUMERIC** and ROUND rules are critical when updating money; new values must stay within type and constraint limits.
7. A **scalar subquery** must have appropriate cardinality; UPDATE JOIN/FROM must never allow a target row to match conflicting source rows.
8. **PostgreSQL, SQL Server, MySQL, Oracle, and SQLite** differ in cross-table update syntax, date arithmetic, RETURNING/OUTPUT, and row-limit patterns.
9. When deducting inventory, use a relative expression and **stock >= qty**, and validate qty > 0.
10. **Optimistic locking** with a version column detects modified rows; the application must handle the 0-row case.
11. **Transactions** group related steps, but do not replace idempotency, concurrency checks, or auditing.
12. **Matched rows** and **changed rows** are not synonymous across all DBMSs/drivers.
13. For multi-tenant systems, ID lists, and batches, authorization scopes, keys, and filter conditions must be complete.
14. For prices and historical data, overwriting with UPDATE may be unsuitable; use effective-dated versioning and point-in-time queries.
15. A safe UPDATE must **select the right rows**, **compute the right new values**, and **preserve consistency under concurrent operations**.

### DBMS Reference Documentation

Consult the official documentation for your exact DBMS and version when implementing:

- **PostgreSQL Documentation:** UPDATE, UPDATE FROM, RETURNING, Explicit Locking, Transaction Isolation.
- **MySQL Reference Manual:** UPDATE Statement, InnoDB Locking, NULL Handling, Numeric Functions.
- **Microsoft Learn — Transact-SQL:** UPDATE, OUTPUT Clause, CASE, ROUND, Locking and Transaction Isolation.
- **Oracle Database SQL Language Reference:** UPDATE Statement, MERGE, RETURNING Clause, Constraints, Date Arithmetic.
- **SQLite Documentation:** UPDATE, UPDATE FROM, RETURNING Clause, Transactions, Date And Time Functions.
- **Java JDBC:** PreparedStatement, executeUpdate, Transaction Management.

**Self-check question before running UPDATE:** **"Which rows will change, what data are the new values computed from, and if it runs again or someone else edits concurrently, will the result still be correct?"** Being able to answer those three questions is the foundation of accurate and safe UPDATE operations.
