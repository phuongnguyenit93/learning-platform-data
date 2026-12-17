# Splitting Multivalued Attributes and Repeating Groups into Child Tables

## Learning Objectives

After this lesson, learners will be able to:

1. Identify **multivalued attributes** and **repeating groups** in a table design.
2. Explain why stuffing multiple independent values into one cell or creating columns `phone_1`, `phone_2`, `phone_3` makes constraint checking, querying, and updating difficult.
3. Redesign into a **parent – child table** or **junction table**, choosing appropriate primary keys, foreign keys, uniqueness constraints, and link cardinalities.
4. Write illustrative PostgreSQL SQL to insert, query, update, delete, and migrate data from legacy structures.
5. Distinguish relational model requirements from practical choices such as arrays/JSON, while recognizing scenarios needing ordering, duplicate records, or historical preservation.

This lesson belongs to the **Relational Design** chapter in the `DATABASE_FUNDAMENTALS` module. This knowledge connects entity models with **tables, keys, integrity constraints, normalization, and SQL**; it is especially useful when migrating data from spreadsheets, forms, or unnormalized initial schemas into an RDBMS.

## 1. Recognizing the Problem from a Real-World Table

Suppose a customer care system needs to store that a customer can have multiple phone numbers. Initial design:

| ma_khach | ho_ten | dien_thoai_1 | dien_thoai_2 | dien_thoai_3 |
| --- | --- | --- | --- | --- |
| 101 | Nguyễn An | 0900000001 | 0283000001 | `NULL` |
| 102 | Trần Bình | 0900000002 | `NULL` | `NULL` |
| 103 | Lê Chi | 0900000003 | 0900000004 | 0900000005 |

At first glance, the table looks simple. However, try answering:

- If customer `103` gets a **fourth phone number**, where do you add it?
- To find **every customer with number 0900000004**, how many columns must you check?
- To count each customer's phone numbers, how many `NULL` values must you handle?
- If each number also has a **type** (mobile/landline), **priority**, and **verification date**, how many column groups must you add?

Columns `dien_thoai_1`, `dien_thoai_2`, `dien_thoai_3` form a **repeating group**: they carry the same kind of information and differ only by numbered position.

Another common pattern:

| ma_khach | ho_ten | ds_dien_thoai |
| --- | --- | --- |
| 101 | Nguyễn An | `0900000001,0283000001` |
| 102 | Trần Bình | `0900000002` |
| 103 | Lê Chi | `0900000003,0900000004,0900000005` |

In the second table, the number list is stuffed into **a delimited string**. Every search, edit, or check on individual numbers must split and parse the string; individual numbers **lack independent column structure** to enforce constraints.

**Usually appropriate relational solution:** shift from "one customer row holds multiple phone slots" to **each phone number is one row in a child table**, linked to the customer.

## 2. How Do Multivalued Attributes and Repeating Groups Differ?

### 2.1. Multivalued Attributes

A **multivalued attribute** describes a characteristic where **one entity can have multiple values**. Examples:

- A customer has multiple phone numbers.
- An employee has multiple skills.
- A product has multiple images.
- An order contains multiple line items, each with its own quantity and unit price.

In an entity–relationship (ER) model, phone number can be viewed as a multivalued attribute of customer; when translating to a relational model, we usually create a child entity/table to store each value and its accompanying attributes.

**Note:** "Multivalued" refers to **business rules**, not splitting every value into characters or smallest pieces. For example, a phone number is one logical value; we do not create a separate row for each digit.

### 2.2. Repeating Groups

A **repeating group** is an implementation placing multiple occurrences of the same structure inside **a single row**:

```text
email_1, email_2, email_3

san_pham_1, so_luong_1, don_gia_1,
san_pham_2, so_luong_2, don_gia_2,
san_pham_3, so_luong_3, don_gia_3
```

A repeating group can consist of **a single repeating field** (multiple phones), or **a repeating tuple of fields** (each order line having product, quantity, unit price).

Both representations look different yet expose the same mismatch: **the number of elements varies per entity, whereas the table's column count is fixed**.

### 2.3. Relationship to First Normal Form (1NF)

In the **traditional relational model**, attributes of a tuple must take values from defined domains and not contain *repeating groups that must be manipulated like multiple child entities*. Therefore, extracting lists of independent values into separate tuples is a foundational step when designing for **First Normal Form (1NF)**.

However, avoid overly rigid interpretations claiming **every array, JSON, or composite type automatically "violates 1NF."** Modern SQL and DBMSs support rich value types; "atomicity" also depends on how domains and desired operations are defined. In this lesson, splitting is driven by the need to **identify, validate, search, link, and update individual elements as independent records**.

> Practical rule: **If elements in a list may be searched individually, edited individually, flagged individually, or referenced individually, consider modeling each element as a related row.**

## 3. Converting a Multivalued Attribute into a Parent – Child Table

For the phone number problem, redesign as:

```mermaid
erDiagram
    KHACH_HANG ||--o{ SO_DIEN_THOAI_KHACH : "has"
    KHACH_HANG {
      bigint id PK
      text ho_ten
    }
    SO_DIEN_THOAI_KHACH {
      bigint id PK
      bigint khach_hang_id FK
      text so_dien_thoai
      text loai
      boolean la_mac_dinh
    }
```

In the diagram:

- `KHACH_HANG` stores **one row per customer**.
- `SO_DIEN_THOAI_KHACH` stores **one row per attachment of a phone number to a customer**.
- `khach_hang_id` is a foreign key: each phone record belongs to a real customer.
- A customer has **0..N** phone numbers if the business allows creating a customer before adding a number.
- Each phone record has **1..1** customer if `khach_hang_id` is mandatory and has an FK.

### 3.1. Implementation in PostgreSQL

```sql
CREATE TABLE khach_hang (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE so_dien_thoai_khach (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    so_dien_thoai VARCHAR(30) NOT NULL,
    loai VARCHAR(20) NOT NULL DEFAULT 'khac'
        CHECK (loai IN ('di_dong', 'co_dinh', 'khac')),
    la_mac_dinh BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id)
        ON DELETE CASCADE,
    CONSTRAINT ck_so_dien_thoai_khong_rong
        CHECK (length(btrim(so_dien_thoai)) > 0),
    CONSTRAINT uq_khach_so_dien_thoai
        UNIQUE (khach_hang_id, so_dien_thoai)
);

-- PostgreSQL example: at most one default number per customer.
CREATE UNIQUE INDEX uq_mot_sdt_mac_dinh_moi_khach
ON so_dien_thoai_khach (khach_hang_id)
WHERE la_mac_dinh;
```

Explanation:

- `PRIMARY KEY (id)` gives each **phone row** its own identifier, useful if storing verification history or type changes.
- `FOREIGN KEY` + `NOT NULL` ensures a phone row has an existing customer.
- `UNIQUE (khach_hang_id, so_dien_thoai)` prevents storing **the same phone string twice for one customer** within the assumption scope; it **does not** forbid two customers from using the same number.
- The conditional unique index `WHERE la_mac_dinh` ensures each customer has **at most one** number marked default; it **does not ensure a customer has at least one default number**.
- `ON DELETE CASCADE` is an illustrative choice: deleting a customer deletes related numbers. For historical or legal retention requirements, evaluate `RESTRICT`, soft delete, or another policy.

**Important:** Uniqueness checks compare string values using the DBMS's comparison rules. Formats like `0900000001`, `+84900000001`, or spaces can be treated as **different**, even though they refer to the same real-world number. If the business requires uniqueness by normalized number, define normalization rules (e.g., E.164 matching context), enforcement location, and tests before declaring `UNIQUE`.

### 3.2. Inserting Data After Splitting

```sql
INSERT INTO khach_hang (id, ho_ten) VALUES
    (101, 'Nguyễn An'),
    (102, 'Trần Bình'),
    (103, 'Lê Chi');

INSERT INTO so_dien_thoai_khach
    (khach_hang_id, so_dien_thoai, loai, la_mac_dinh)
VALUES
    (101, '0900000001', 'di_dong', TRUE),
    (101, '0283000001', 'co_dinh', FALSE),
    (102, '0900000002', 'di_dong', TRUE),
    (103, '0900000003', 'di_dong', TRUE),
    (103, '0900000004', 'di_dong', FALSE),
    (103, '0900000005', 'di_dong', FALSE);
```

When a customer adds a new number, simply **insert a child row**, no `ALTER TABLE` needed:

```sql
INSERT INTO so_dien_thoai_khach
    (khach_hang_id, so_dien_thoai, loai)
VALUES
    (103, '0900000006', 'di_dong');
```

To change the default number, respect the unique constraint:

```sql
-- Run in one transaction so no intermediate state is visible.
BEGIN;

UPDATE so_dien_thoai_khach
SET la_mac_dinh = FALSE
WHERE khach_hang_id = 103
  AND la_mac_dinh = TRUE;

UPDATE so_dien_thoai_khach
SET la_mac_dinh = TRUE
WHERE khach_hang_id = 103
  AND so_dien_thoai = '0900000004';

COMMIT;
```

The snippet illustrates the update sequence **inside a transaction**. Under concurrent transactions changing the default number, proper coordination is needed—such as locking the customer row, handling `UNIQUE` conflicts, and retrying the transaction; merely writing `BEGIN/COMMIT` does not eliminate all race conditions. The application must also verify that the second `UPDATE` actually found the target number.

## 4. Splitting Repeating Groups with Multiple Attributes: Order Lines

A repeating group can contain a **tuple of fields**. For example, an orders table designed as:

| don_id | ngay_dat | san_pham_1 | so_luong_1 | don_gia_1 | san_pham_2 | so_luong_2 | don_gia_2 |
| ---: | --- | --- | ---: | ---: | --- | ---: | ---: |
| 5001 | 2026-12-01 | SP01 | 2 | 120000 | SP02 | 1 | 75000 |

If an order has 3, 10, or 100 products, this design does not scale naturally. Another risk is **mixing order-level data** (order date) with **line-level data** (product, quantity, unit price).

A better relational design:

```mermaid
erDiagram
    DON_HANG ||--o{ DONG_DON_HANG : "contains"
    DON_HANG {
      bigint id PK
      date ngay_dat
      text trang_thai
    }
    DONG_DON_HANG {
      bigint don_hang_id PK,FK
      integer stt_dong PK
      text ma_san_pham
      integer so_luong
      numeric don_gia_da_chot
    }
```

```sql
CREATE TABLE don_hang (
    id BIGINT PRIMARY KEY,
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'nhap'
        CHECK (trang_thai IN ('nhap', 'xac_nhan', 'huy'))
);

CREATE TABLE dong_don_hang (
    don_hang_id BIGINT NOT NULL
        REFERENCES don_hang(id) ON DELETE CASCADE,
    stt_dong INTEGER NOT NULL CHECK (stt_dong > 0),
    ma_san_pham VARCHAR(30) NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_da_chot NUMERIC(14, 2) NOT NULL
        CHECK (don_gia_da_chot >= 0),
    PRIMARY KEY (don_hang_id, stt_dong)
);
```

Each line holds **all co-occurring attributes of a single occurrence**: product, quantity, locked-in unit price. No need to add `san_pham_4` or `so_luong_4` columns when an order grows in line count.

### 4.1. Identifying Order Lines: Why Use a Composite Key?

In the example, `(don_hang_id, stt_dong)` is a composite key:

- `don_hang_id` identifies the order.
- `stt_dong` distinguishes lines **within the same order**.
- Two different orders can both have line number `1`.

Example:

```sql
INSERT INTO don_hang (id, ngay_dat)
VALUES (5001, DATE '2026-12-01');

INSERT INTO dong_don_hang
    (don_hang_id, stt_dong, ma_san_pham, so_luong, don_gia_da_chot)
VALUES
    (5001, 1, 'SP01', 2, 120000.00),
    (5001, 2, 'SP02', 1,  75000.00);
```

An alternative design can use an auto-generated `dong_id BIGINT` as primary key and add `UNIQUE (don_hang_id, stt_dong)` to protect line sequence numbers. Both are valid if they match identification and referencing needs.

**Do not assume `UNIQUE (don_hang_id, ma_san_pham)` by default:** some businesses allow the same product on multiple lines due to promotions, batches, locked prices, or differing taxes. Only constrain uniqueness on that pair if the business requires merging into one line.

### 4.2. Preserve Historical Values

A product's current list price can change. If an order line must represent the transaction **at placement time**, keep the line's `don_gia_da_chot`, rather than querying the latest price and recomputing history. Later you can add a `san_pham` table and an FK from `ma_san_pham` to valid codes, though the FK only checks product existence; it does not lock in sale prices.

**Order total** can be computed from the sum of lines:

```sql
SELECT dh.id,
       COALESCE(
           SUM(ddh.so_luong * ddh.don_gia_da_chot),
           0::numeric
       ) AS tong_tien
FROM don_hang AS dh
LEFT JOIN dong_don_hang AS ddh ON ddh.don_hang_id = dh.id
WHERE dh.id = 5001
GROUP BY dh.id;
-- 2*120000 + 1*75000 = 315000
```

`LEFT JOIN` ensures an order with zero lines is still returned; `SUM` over an empty contributing set returns `NULL`, so `COALESCE` turns it into `0`. Rounding and tax/discount rules must be defined separately if required by the business.

**A note on mandatory participation:** With the FK from line → order, each line must have an order; yet an order **can still have 0 lines**. If only orders in `xac_nhan` status must have at least one line, add lifecycle rules and transaction controls; a standard FK does not ensure "every order must have lines."

## 5. From Multivalued Attributes to Many-to-Many Relationships

Not every "list of multiple values" only needs a child table holding a string. For example, **employees have many skills**, and simultaneously **a skill belongs to many employees**.

If a skill has a code, name, description, and is used for recruiting analytics, treat `KY_NANG` as **a separate entity**, linked to employees through an intermediate table:

```mermaid
erDiagram
    NHAN_VIEN ||--o{ NHAN_VIEN_KY_NANG : "has"
    KY_NANG ||--o{ NHAN_VIEN_KY_NANG : "assigned_to"
```

```sql
CREATE TABLE nhan_vien (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE ky_nang (
    id BIGINT PRIMARY KEY,
    ten TEXT NOT NULL UNIQUE
);

CREATE TABLE nhan_vien_ky_nang (
    nhan_vien_id BIGINT NOT NULL
        REFERENCES nhan_vien(id) ON DELETE CASCADE,
    ky_nang_id BIGINT NOT NULL
        REFERENCES ky_nang(id) ON DELETE RESTRICT,
    cap_do INTEGER NOT NULL CHECK (cap_do BETWEEN 1 AND 5),
    ngay_danh_gia DATE,
    PRIMARY KEY (nhan_vien_id, ky_nang_id)
);
```

Benefits:

- Skill names are managed once in `ky_nang`; renaming a skill does not require updating multiple strings across employee records.
- `nhan_vien_ky_nang` expresses **the relationship** and link attributes like `cap_do`, `ngay_danh_gia`.
- The composite primary key prevents **one employee from having two links to the same skill** in the current model.
- Both FKs ensure the referenced employee and skill actually exist.

If the business requires storing **multiple assessments of the same skill over time**, `(nhan_vien_id, ky_nang_id)` is no longer enough to identify every assessment. You can then split out an assessment history table or add a timestamp/attempt key; do not delete history just to keep the old key.

## 6. Choosing Keys and Constraints After Splitting

Creating a child table does not end at moving values into new rows. Decide **what object one child row is**, **whether it can repeat**, and **who owns it**.

| Case | Commonly Considered Key | Related Constraints |
| --- | --- | --- |
| Phone numbers attached to a customer | Auto-generated `id`; or `(khach_hang_id, so_dien_thoai)` if suitable | FK to customer; `UNIQUE` per allowed duplicate scope; optional `loai`, `la_mac_dinh`. |
| Ordered line items | `(don_hang_id, stt_dong)` or auto-generated `dong_id` | FK to order, `CHECK` on quantity and price, unique sequence within order. |
| Employee – skill | `(nhan_vien_id, ky_nang_id)` | Two FKs; `CHECK` on level; adjust key if storing multi-period history. |
| Product images | `hinh_anh_id` or `(san_pham_id, stt_hien_thi)` | FK to product; display order, URL, image type, thumbnail flag. |

### 6.1. Is Keeping Duplicate Elements Valid?

Distinguish between:

- Two entries **duplicated by mistake** (e.g., same phone number, same type for the same customer): usually forbid with an appropriate `UNIQUE`.
- Two occurrences that are **valid and independent** (e.g., two lines of the same product with different promotional prices): keep both with distinct line identities.

Do not apply `DISTINCT` or `UNIQUE` mechanically before understanding business rules; removing duplicates improperly can **erase quantities, occurrences, or history**.

### 6.2. Preserving Order When Order Matters

SQL relations **have no fixed row order**. If an image list must display by position, or order lines need user-defined sequence numbers, store an attribute:

```text
san_pham_id | hinh_anh_id | stt_hien_thi
------------+-------------+--------------
200         | 8001        | 1
200         | 8002        | 2
200         | 8003        | 3
```

When reading, always `ORDER BY stt_hien_thi` (add a tie-breaker key if positions can collide). You can use `UNIQUE (san_pham_id, stt_hien_thi)` if two images of the same product cannot share a position.

If order **has no business meaning**, do not invent a sequence number just to mimic positions in an input string.

### 6.3. Link Cardinality Limits

`FOREIGN KEY` and `NOT NULL` ensure **each child row has a parent**, not that **each parent has at least one child**. `UNIQUE` ensures **at most one** within the specified scope; it does not ensure **at least one**.

For instance, "every active customer must have at least one verified phone number" needs extra rules based on customer status, checking upon activation and upon deleting the last number, and concurrency handling via transactions or appropriate constraint mechanisms. Completely forbidding creating customers without a number can hinder draft profile entry.

## 7. Querying After Splitting Tables

Splitting tables does not make data harder to use. SQL provides `JOIN`, `EXISTS`, and aggregations to reconstruct desired views while keeping underlying data structured.

### 7.1. Finding a Customer by a Phone Number

```sql
SELECT k.id, k.ho_ten
FROM khach_hang AS k
JOIN so_dien_thoai_khach AS s
  ON s.khach_hang_id = k.id
WHERE s.so_dien_thoai = '0900000004';
```

The query checks **one phone column** instead of writing `dien_thoai_1 = ... OR dien_thoai_2 = ...`. On large tables, consider an index on `so_dien_thoai` when searching by number across all customers is common; `UNIQUE (khach_hang_id, so_dien_thoai)` in that column order is not necessarily optimal for queries filtering only by phone number.

### 7.2. Finding Customers Without a Phone Number

```sql
SELECT k.id, k.ho_ten
FROM khach_hang AS k
WHERE NOT EXISTS (
    SELECT 1
    FROM so_dien_thoai_khach AS s
    WHERE s.khach_hang_id = k.id
);
```

`NOT EXISTS` directly expresses "no child row exists," unlike checking an empty string column or checking all three numbered columns for `NULL` in the old design.

### 7.3. Counting Phone Numbers per Customer

```sql
SELECT k.id,
       k.ho_ten,
       COUNT(s.id) AS so_luong_sdt
FROM khach_hang AS k
LEFT JOIN so_dien_thoai_khach AS s
  ON s.khach_hang_id = k.id
GROUP BY k.id, k.ho_ten
ORDER BY k.id;
```

`LEFT JOIN` preserves customers **without numbers**. Use `COUNT(s.id)` so dummy `NULL` rows generated by `LEFT JOIN` are not counted. Conversely, `COUNT(*)` in this query could return `1` even when the customer has no phone numbers.

### 7.4. Returning a List for Display

At the UI or API layer, child rows can be aggregated into an array/list when querying:

```sql
-- PostgreSQL: list of numbers ordered by phone row ID, NULL when customer has none.
SELECT k.id,
       k.ho_ten,
       ARRAY_AGG(s.so_dien_thoai ORDER BY s.id)
           FILTER (WHERE s.id IS NOT NULL) AS cac_so
FROM khach_hang AS k
LEFT JOIN so_dien_thoai_khach AS s
  ON s.khach_hang_id = k.id
GROUP BY k.id, k.ho_ten
ORDER BY k.id;
```

**Split on storage, aggregate on read** is a sound choice when elements need independent management while the UI wants to display a list. `ORDER BY s.id` in the example only gives a stable order by ID; if business priority order is needed, include a priority field.

### 7.5. Avoiding Unintended Row Multiplication When JOINing Multiple Child Tables

Suppose a customer has **2 phone numbers** and **3 addresses**. Joining both child tables directly in a single query produces:

```text
khach_hang (1 row)
  × so_dien_thoai (2 rows)
  × dia_chi (3 rows)
  = 6 combined result rows
```

Uncontrolled counts/sums can get multiplied. To compute both phone count and address count, a clear approach is **aggregating each child table separately and then combining results**. Illustrative query assuming `dia_chi(khach_hang_id, id)` exists:

```sql
WITH dem_sdt AS (
    SELECT khach_hang_id, COUNT(*) AS so_sdt
    FROM so_dien_thoai_khach
    GROUP BY khach_hang_id
),
dem_dia_chi AS (
    SELECT khach_hang_id, COUNT(*) AS so_dia_chi
    FROM dia_chi
    GROUP BY khach_hang_id
)
SELECT k.id,
       COALESCE(s.so_sdt, 0) AS so_sdt,
       COALESCE(d.so_dia_chi, 0) AS so_dia_chi
FROM khach_hang AS k
LEFT JOIN dem_sdt AS s ON s.khach_hang_id = k.id
LEFT JOIN dem_dia_chi AS d ON d.khach_hang_id = k.id;
```

This snippet is a **query pattern example**: `dia_chi` was not created in the DDL above. The lesson here is understanding **row cardinality** when combining multiple one-to-many relationships.

## 8. Safely Migrating Legacy Data to Child Tables

Splitting tables in a populated system requires a **migration** plan, not just creating new tables. Parent–child links must be preserved, missing/duplicate values handled, and record counts reconciled.

### 8.1. Example from a Comma-Separated Phone String

Suppose the old table has this structure:

```sql
-- Assumed source data, only to illustrate conversion.
CREATE TABLE khach_hang_legacy (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL,
    ds_dien_thoai TEXT
);

INSERT INTO khach_hang_legacy (id, ho_ten, ds_dien_thoai)
VALUES
    (201, 'Nguyễn An',  '0900000001, 0283000001'),
    (202, 'Trần Bình', '0900000002'),
    (203, 'Lê Chi',    NULL);
```

The example below assumes target tables `khach_hang` and `so_dien_thoai_khach` **were already created in Section 3**, and IDs `201..203` do not yet exist in the target:

```sql
BEGIN;

INSERT INTO khach_hang (id, ho_ten)
SELECT id, ho_ten
FROM khach_hang_legacy;

WITH tach_so AS (
    SELECT c.id AS khach_hang_id,
           btrim(x.so) AS so_dien_thoai
    FROM khach_hang_legacy AS c
    CROSS JOIN LATERAL
        regexp_split_to_table(COALESCE(c.ds_dien_thoai, ''), ',')
        AS x(so)
)
INSERT INTO so_dien_thoai_khach (khach_hang_id, so_dien_thoai)
SELECT DISTINCT khach_hang_id, so_dien_thoai
FROM tach_so
WHERE so_dien_thoai <> '';

COMMIT;
```

Meaning:

- Migrate **customers first, phone numbers second** so FKs can validate target references.
- PostgreSQL's `regexp_split_to_table` splits the source string by **comma**; `btrim` strips leading/trailing whitespace; `COALESCE` handles `NULL`.
- `SELECT DISTINCT` here **intentionally deduplicates identical number strings per customer**, assuming the business does not need the same number twice per customer. If historical data must keep each occurrence, **do not use `DISTINCT`** and adjust the key/identity model accordingly.
- Target foreign keys, `CHECK`, and `UNIQUE` constraints help catch problems during migration.

**Important limitation:** comma splitting only works if the source data uses a **simple delimiter convention** and commas never appear inside stored values. It is not a general CSV parser supporting quotes/escapes; nor does it handle varying number formats, country codes, extensions, or verification. With messy data, clean systematically and log bad records before loading.

### 8.2. Verification and Reconciliation

After migration, verify:

1. **Parent completeness:** migrated customer count vs. source, distinguishing old/new customers if run multiple times.
2. **Child completeness:** expected phone count after deduplicating per policy.
3. **Foreign keys:** zero orphan child rows.
4. **Normalization:** stored values match valid phone formats per business rules.
5. **Application queries:** UI reads from new tables without accidentally taking only one number or duplicating customers.

Example finding source customers with a non-empty number list that lack child rows:

```sql
SELECT c.id, c.ds_dien_thoai
FROM khach_hang_legacy AS c
WHERE NULLIF(btrim(COALESCE(c.ds_dien_thoai, '')), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM so_dien_thoai_khach AS s
      WHERE s.khach_hang_id = c.id
  );
```

This query detects only **one class of anomaly**, not proving every customer has all expected phone numbers; some values might have been skipped, mis-normalized, or merged. Total and per-customer reconciliation remain necessary.

### 8.3. Migrating a Live System

For small datasets with a write freeze, a single migration transaction may suffice. For large tables under continuous operation, a phased plan is typically needed:

1. Create new tables and appropriate constraints/indexes.
2. Backfill historical data in idempotent batches.
3. Sync **changes occurring during backfill** via dual-write, CDC, or a designed and tested mechanism.
4. Reconcile counts, values, and business queries.
5. Switch the application to read/write the new schema, monitor errors, and keep a rollback path.
6. Drop legacy columns only after confirming zero remaining dependents and meeting data retention requirements.

When updating both tables in one business operation, use **transactions** to avoid updating only parent or only child. When multiple services write concurrently, clearly define the source of truth and conflict handling; relying on `FOREIGN KEY` alone does not solve synchronization problems.

## 9. Advantages and Trade-Offs After Splitting

| Aspect | Repeating Columns / Delimited Strings | Child Table with Separate Rows |
| --- | --- | --- |
| **Element count** | Limited by column count, or requires parsing strings. | Add rows without changing schema. |
| **Finding an element** | Multi-column conditions or error-prone string search. | Use `WHERE` and an index on the element field. |
| **Per-element constraints** | Hard to apply `UNIQUE`/`CHECK`/FK individually. | Easy to define keys and constraints on child rows. |
| **Attributes of each element** | Must create multiple repeating column groups. | Add attribute columns to the child table. |
| **Preventing duplicates** | Complex comparisons across slots. | `UNIQUE` scoped to business rules. |
| **Updating one element** | May need to rewrite entire string or target the right column slot. | `UPDATE`/`DELETE` by child row key. |
| **Table count and JOINs** | Fewer tables for simple forms. | More tables, requiring `JOIN`s and lifecycle management. |
| **List results for APIs** | May already have one string. | Aggregate rows when returning a list. |
| **Data operations** | Hard to evolve model, constraints easily drift. | Clearer ownership and integrity; needs proper indexes and transactions. |

**Splitting does not automatically make queries faster.** JOINs, row counts, indexes, and DBMS statistics affect execution cost. However, child tables enable consistent data modeling, giving the optimizer and constraints a solid foundation to work effectively for required queries.

### 9.1. Indexes and Performance

In PostgreSQL, declaring an FK **does not automatically create an index on the child table**. Common queries fetch numbers by customer or find customers by a number:

```sql
-- UNIQUE (khach_hang_id, so_dien_thoai) in Section 3 already creates
-- an index suitable for lookups by khach_hang_id.

-- If system-wide lookup by phone number is common:
CREATE INDEX idx_so_dien_thoai_tim_kiem
ON so_dien_thoai_khach (so_dien_thoai);
```

Indexes increase storage and write cost; do not add every imaginable index. Base choices on actual queries, selectivity, and execution plans. On intermediate tables with composite keys, index column order also determines usefulness for reverse-direction queries.

## 10. When Is Splitting into a Child Table Not Strictly Necessary?

Splitting is primarily needed when individual elements **matter as separate data units**. In other cases, array or JSON types can be reasonable choices if supported by the DBMS:

- Flexible descriptive data, rarely filtered or updated element-by-element.
- A structured value read/written by the application as **one unit**, with no requirement for foreign keys to individual elements.
- Immutable event/log records needing to preserve raw source payloads for later lookup or analysis.
- Small structures not needing rich relational queries, with appropriate validation of schema, size, and format.

For example, a JSON field holding UI settings can make sense if the entire config is updated by version without cross-referencing subkeys. Conversely, for `ds_ma_khoa_hoc` storing courses a user enrolled in, storing an ID array complicates **FKs, duplicate prevention, per-enrollment attributes, searching, and authorization**; an `enrollments` table has clear advantages.

| Decision Question | Favors Child Table | Could Consider Array/JSON |
| --- | --- | --- |
| Need to identify, edit/delete individual elements? | Yes. | Rarely. |
| Need FKs to another table for individual elements? | Yes. | No. |
| Need uniqueness checks on individual elements? | Yes. | No, or validly checked elsewhere. |
| Own attributes like status, creation date? | Yes. | Usually no. |
| Frequently filter, JOIN, aggregate by element? | Yes. | Rarely; mostly read as a whole. |
| Data acts as an independent event payload? | Possible, not mandatory. | Can be suitable. |

**Do not equate "contains JSON" with "unnormalized" in every circumstance.** The right decision rests on domain semantics, query patterns, integrity requirements, and actual DBMS capabilities.

## 11. Common Mistakes

**Mistake 1: "There are at most three phones, so just make three columns."**  
If the three-number limit is a firm rule and each slot has a distinct role, three columns can fit a specialized model. However, if the three slots are just "first/second/third number" of a varying set, that is a repeating group and a child table scales better.

**Mistake 2: "Once split out, no constraints are needed."**  
False. FK, `NOT NULL`, `UNIQUE`, `CHECK`, primary keys, and delete/update rules must match business logic. Otherwise the child table can still accumulate orphan or invalid duplicate data.

**Mistake 3: "All duplicate rows must be deleted."**  
False. Duplicate phone entries from typos differ from two independent transaction lines for the same product. Know the data unit and uniqueness criterion before deduplicating.

**Mistake 4: "Having a child → parent FK means every parent must have at least one child."**  
No. An FK ensures each child row points to a valid parent; a parent may have zero child rows. Minimum requirements on the parent side need separate logic.

**Mistake 5: "After moving to child rows, results automatically preserve original order."**  
No. SQL guarantees no order without `ORDER BY`. If position matters, store a meaningful position column.

**Mistake 6: "Just JOIN multiple child tables and COUNT, and it's right."**  
No. Joining two one-to-many relationships can multiply result rows. Aggregate each table separately or control join granularity.

**Mistake 7: "Child tables are always faster than JSON or arrays."**  
No. Good relational modeling aids integrity and multi-angle queries, but performance depends on workload, volume, indexes, execution plans, and update costs.

**Mistake 8: "Running one data-migration command finishes the job."**  
No. You must verify counts, consistency, dirty-data handling, concurrent updates during cutover, application queries, and rollback plans.

## 12. Practice Exercises

**Exercise 1 — Identifying repeating groups.** What is wrong with `NHAN_VIEN(id, ten, ky_nang_1, ky_nang_2, ky_nang_3)` if each person has an unlimited number of skills?

*Hint:* Columns vary with skill count; hard to query, update, and prevent duplicates. Create `KY_NANG` and `NHAN_VIEN_KY_NANG` if skills are a shared catalog.

**Exercise 2 — Choosing keys.** `DONG_DON_HANG(don_id, stt_dong, ma_sp, so_luong)` allows the same product code to appear twice in an order. Should `(don_id, ma_sp)` be the primary key?

*Hint:* No, because two valid lines could share that pair. `(don_id, stt_dong)` or a separate line ID is more suitable.

**Exercise 3 — Minimum rule.** Every confirmed order must have at least one line. Is `dong_don_hang.don_id NOT NULL REFERENCES don_hang(id)` enough?

*Hint:* Not yet. Check upon confirmation and when deleting/moving the last line using an appropriate transaction/business constraint mechanism.

**Exercise 4 — Missing records.** A customer may provide no phone number. In a child-table design, should you store a row with `so_dien_thoai = NULL` or omit creating a phone row?

*Hint:* Usually **do not create a child row** to represent missing numbers. Only create a row when a valid number exists; this simplifies `NOT NULL` and `UNIQUE`.

**Exercise 5 — Ordering.** A product has five images and users can drag-and-drop to reorder them. What must be added to the images table?

*Hint:* A display order column scoped to the product, appropriate uniqueness/conflict controls, and `ORDER BY` queries.

**Exercise 6 — JOIN row multiplication.** A customer has 2 phones and 4 addresses; joining both child tables by customer can produce how many rows for that customer?

*Hint:* Up to `2 × 4 = 8` rows. Aggregate separately to count both subsets or avoid multiplying values in sums.

**Exercise 7 — Migration.** Legacy phone data contains `0900 000 001` and `+84900000001`, both denoting the same number per business rules. Does `SELECT DISTINCT` on the raw strings remove the duplicate?

*Hint:* No. Systematic normalization and data inspection are required before enforcing uniqueness.

## Summary

A **multivalued attribute** is a characteristic taking multiple values on one entity; a **repeating group** places multiple occurrences of the same field or tuple of fields inside a single row. When individual elements need independent identification, validation, querying, or modification, the **parent – child table** or **junction table** model keeps data structured and scales by **rows rather than columns**.

Good design goes beyond splitting data: define **child row keys, foreign keys, uniqueness constraints, link cardinalities, meaningful ordering, deletion policies, and historical values**. Then write SQL, test queries, handle transactions, and plan migrations. The goal is not merely achieving a normal form on paper, but building a database that is **understandable, consistent, queryable, and sustainably operable**.
