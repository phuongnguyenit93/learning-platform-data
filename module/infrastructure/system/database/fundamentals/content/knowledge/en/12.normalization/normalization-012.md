# Step-by-Step Normalization of an Orders Table and Post-Decomposition Data Verification

## Learning objectives

After this hands-on lesson, learners can:

1. Identify **repeating groups**, **partial key dependencies**, **transitive dependencies**, and anomalies in an initial orders table.
2. Analyze **candidate keys** and **functional dependencies (FDs)**, then transform a table step-by-step from an unsuitable layout through **1NF → 2NF → 3NF** with clear reasoning.
3. Design `KHACH_HANG`, `SAN_PHAM`, `DON_HANG`, and `DONG_DON_HANG` tables with primary keys, foreign keys, and domain constraints.
4. Write PostgreSQL SQL to **load source data, migrate data, reconstruct order views**, and detect conflicting data.
5. **Reconcile after decomposition** using record counts, key sets, row-level comparisons, and order totals; understand the limits of each verification check.
6. Explain why **locked-in selling prices**, transaction history, referential integrity, and migration transactions must be designed explicitly, even after the schema reaches normal form.

This lesson belongs to the **Data Normalization** chapter of the `DATABASE_FUNDAMENTALS` module. It is a practical exercise connecting entity modeling, the relational model, basic SQL, keys, integrity constraints, and data operations principles. All examples use **PostgreSQL**; other DBMS products may use different syntax or migration mechanisms.

## 1. Context and business scope

A store currently keeps customer, order, product, and order-line details in a spreadsheet. The system must satisfy:

- A **customer** can place many orders; each order belongs to **exactly one** customer.
- Each **order** contains multiple lines; each line has its own sequence number within the order.
- Each **order line** records one product, quantity, and **unit price locked at order time**.
- A **product** has a current name and current listed price. Listed price **does not necessarily equal** the locked price on every line.
- Customer code `ma_khach`, product code `ma_sp`, and order code `ma_don` are assigned **uniquely** by the business and never reused for different objects.
- Within an order, `stt_dong` is unique, though two different orders can both have line `1`.

**Simplifying assumptions for practice:** Customer code determines the **current** customer name; product code determines the **current** product name and listed price; an order line determines quantity, product code, and locked selling price. Name versions, multiple tax rates, multiple currencies, returns, complex discounts, and split shipments are excluded. Those cases are discussed separately in the extended-design notes.

### 1.1. Unsuitable data: one order, multiple repeating columns

A legacy table might be structured as:

```text
ma_don | ma_khach | ten_khach | ngay_dat
       | ma_sp_1 | ten_sp_1 | so_luong_1 | don_gia_1
       | ma_sp_2 | ten_sp_2 | so_luong_2 | don_gia_2
       | ma_sp_3 | ten_sp_3 | so_luong_3 | don_gia_3
```

This is a **repeating group**: groups `*_1`, `*_2`, `*_3` all describe an "order line," differing only by position.

Consequences:

- An order with four products requires adding new columns or special workarounds.
- Second and third line columns are left blank when an order has only one line.
- Querying by product code must search across multiple columns.
- Constraints for positive quantity, non-negative price, and valid product code must repeat across each column group.

For the relational model in this lesson, we need **one row per occurrence of an order line** instead of a new set of columns per occurrence. This is the data-organization step before analyzing further normal forms.

## 2. Step 1 — Converting repeating groups into a 1NF structure for analysis

Instead of columns `ma_sp_1`, `ma_sp_2`, each order line becomes a data row with order code and line sequence number:

```text
DON_HANG_PHANG(
    ma_don,
    stt_dong,
    ngay_dat,
    ma_khach,
    ten_khach,
    ma_sp,
    ten_sp,
    gia_niem_yet,
    so_luong,
    don_gia_chot
)
```

The word "**flat**" (`PHANG`) emphasizes that each row represents one order line. In the traditional relational approach, attributes are managed under distinct value domains with no repeating column groups treated like lists. Thus this structure is suitable for analyzing **First Normal Form (1NF)** and subsequent functional dependencies.

| ma_don | stt_dong | ngay_dat | ma_khach | ten_khach | ma_sp | ten_sp | gia_niem_yet | so_luong | don_gia_chot |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| D1001 | 1 | 2026-12-01 | K01 | Nguyễn An | P01 | Keyboard | 500000 | 2 | 450000 |
| D1001 | 2 | 2026-12-01 | K01 | Nguyễn An | P02 | Mouse | 300000 | 1 | 280000 |
| D1002 | 1 | 2026-12-02 | K02 | Trần Bình | P01 | Keyboard | 500000 | 1 | 475000 |
| D1003 | 1 | 2026-12-03 | K01 | Nguyễn An | P02 | Mouse | 300000 | 3 | 270000 |
| D1003 | 2 | 2026-12-03 | K01 | Nguyễn An | P03 | Mouse Pad | 100000 | 2 | 90000 |
| D1004 | 1 | 2026-12-04 | K03 | Lê Chi | P03 | Mouse Pad | 100000 | 1 | 95000 |

**Expected counts for the sample dataset:** 6 order lines, 4 orders, 3 customers, and 3 products.

> The table above has no `ma_sp_1`/`ma_sp_2` column groups and each cell serves as a single value from its defined domain. However, customer name, product name, and listed price still **repeat across rows**. 1NF **does not mean** all redundancy disappears.

### 2.1. Creating the source table for practice

To observe migration clearly, the following staging table **does not yet apply** primary keys, foreign keys, or strict constraints to every column. It represents source data that must be verified before loading into the target schema.

```sql
-- PostgreSQL. Run on a test database, in the order presented in this lesson.
CREATE TABLE don_hang_phang (
    ma_don VARCHAR(20),
    stt_dong INTEGER,
    ngay_dat DATE,
    ma_khach VARCHAR(20),
    ten_khach TEXT,
    ma_sp VARCHAR(20),
    ten_sp TEXT,
    gia_niem_yet NUMERIC(12, 2),
    so_luong INTEGER,
    don_gia_chot NUMERIC(12, 2)
);

INSERT INTO don_hang_phang (
    ma_don, stt_dong, ngay_dat, ma_khach, ten_khach,
    ma_sp, ten_sp, gia_niem_yet, so_luong, don_gia_chot
)
VALUES
    ('D1001', 1, DATE '2026-12-01', 'K01', 'Nguyễn An',
     'P01', 'Keyboard', 500000.00, 2, 450000.00),
    ('D1001', 2, DATE '2026-12-01', 'K01', 'Nguyễn An',
     'P02', 'Mouse', 300000.00, 1, 280000.00),
    ('D1002', 1, DATE '2026-12-02', 'K02', 'Trần Bình',
     'P01', 'Keyboard', 500000.00, 1, 475000.00),
    ('D1003', 1, DATE '2026-12-03', 'K01', 'Nguyễn An',
     'P02', 'Mouse', 300000.00, 3, 270000.00),
    ('D1003', 2, DATE '2026-12-03', 'K01', 'Nguyễn An',
     'P03', 'Mouse Pad', 100000.00, 2, 90000.00),
    ('D1004', 1, DATE '2026-12-04', 'K03', 'Lê Chi',
     'P03', 'Mouse Pad', 100000.00, 1, 95000.00);
```

### 2.2. Counting rows and computing source total before transformation

```sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(DISTINCT ma_don) AS so_don,
    COUNT(DISTINCT ma_khach) AS so_khach,
    COUNT(DISTINCT ma_sp) AS so_san_pham,
    SUM(so_luong * don_gia_chot) AS tong_tien_nguon
FROM don_hang_phang;
```

With the 6 sample rows, expected result:

| so_dong | so_don | so_khach | so_san_pham | tong_tien_nguon |
| ---: | ---: | ---: | ---: | ---: |
| 6 | 4 | 3 | 3 | 2740000.00 |

Totals per order:

| Order | Formula | Total amount |
| --- | --- | ---: |
| D1001 | `2 × 450000 + 1 × 280000` | 1180000 |
| D1002 | `1 × 475000` | 475000 |
| D1003 | `3 × 270000 + 2 × 90000` | 990000 |
| D1004 | `1 × 95000` | 95000 |
| **Total** | | **2740000** |

**Purpose of the baseline:** After decomposing, we must prove source data was preserved under the chosen rules. If row counts drop or total revenue changes without a documented business decision, that signals a migration bug.

## 3. Step 2 — Identifying candidate keys and functional dependencies

We should not split tables by gut feeling. Start with **attribute meanings and constraints**.

### 3.1. Key of each row

Within each order, `stt_dong` is unique. Yet line `1` appears across different orders, and order codes repeat when an order has multiple products. Therefore:

\[
K = \{\text{ma\_don},\ \text{stt\_dong}\}
\]

is the **composite candidate key** of `DON_HANG_PHANG` under the assumptions. Neither `ma_don` nor `stt_dong` can be omitted while preserving uniqueness.

**Note:** This is the **expected business rule** before applying SQL constraints. The staging table was created to inspect source data, so it does not yet enforce a `PRIMARY KEY` for that condition.

### 3.2. Functional dependencies (FDs)

We identify:

```text
(ma_don, stt_dong) -> ma_sp, so_luong, don_gia_chot
ma_don             -> ngay_dat, ma_khach
ma_khach           -> ten_khach
ma_sp              -> ten_sp, gia_niem_yet
```

Read in business terms:

- **One order code** has one order date and one placing customer: `ma_don → ngay_dat, ma_khach`.
- **One customer code** specifies the current customer name within the example's scope: `ma_khach → ten_khach`.
- **One product code** determines the current product name and listed price: `ma_sp → ten_sp, gia_niem_yet`.
- **One (order code, line number) pair** determines the product, quantity, and **actual locked selling price for that exact line**.

```mermaid
flowchart LR
    K["(ma_don, stt_dong)<br/>line key"] --> SP["ma_sp"]
    K --> SL["so_luong"]
    K --> GC["don_gia_chot"]
    MD["ma_don"] --> NGAY["ngay_dat"]
    MD --> KH["ma_khach"]
    KH --> TENKH["ten_khach"]
    SP --> TENSP["ten_sp"]
    SP --> GNY["gia_niem_yet"]
    MD -.-> K
```

**Critical point:** `don_gia_chot` **does not depend solely on `ma_sp`**. Product P01 appears in D1001 at locked price 450000 yet in D1002 at locked price 475000. Moving `don_gia_chot` to the products table would erase each transaction's price history.

### 3.3. Identifying non-prime attributes

Assuming `(ma_don, stt_dong)` is the **sole candidate key**, `ma_don` and `stt_dong` are the two **prime** attributes. All remaining fields are **non-prime** attributes.

The 2NF condition must be checked across **all actual candidate keys**, not just a declared primary key. In this example, do not invent extra candidate keys from coincidental matches/differences in the 6 sample rows.

## 4. Step 3 — Analyzing anomalies and bringing the table to 2NF

**Second Normal Form (2NF)** requires a relation to be in 1NF and **every non-prime attribute to be fully functionally dependent on every candidate key**.

In the flat table:

- `ma_don → ngay_dat, ma_khach`: these attributes depend on only **part** of the composite key `(ma_don, stt_dong)`.
- Because `ma_don → ma_khach → ten_khach`, customer name is also determined by `ma_don` alone, without needing both key components.
- `so_luong` and `don_gia_chot` by assumption require all of `(ma_don, stt_dong)`, so they properly belong at the order-line level.

### 4.1. Update anomaly

Order D1001 has two lines. If updating the order date modifies only one line, a single order ends up with **two different order dates**, violating `ma_don → ngay_dat`.

Customer K01's name also appears multiple times. If changed in one place and not another, the table holds two differing `ten_khach` values for the same `ma_khach`.

### 4.2. Insertion and deletion anomalies

If a new order has no lines yet, the flat table has no reasonable way to store the order while keeping the full line key `(ma_don, stt_dong)`. Deleting D1004's last line can wipe out the date and customer info of that order.

**Lesson:** Order date and customer belong to the **order** level, not individual order lines. That is the partial dependency to separate.

### 4.3. Illustrative 2NF decomposition

Intermediate step:

```text
DON_HANG_2NF(
    ma_don,       -- PK
    ngay_dat,
    ma_khach,
    ten_khach
)

DONG_DON_HANG_2NF(
    ma_don,       -- part of PK, FK -> DON_HANG_2NF
    stt_dong,     -- part of PK
    ma_sp,
    ten_sp,
    gia_niem_yet,
    so_luong,
    don_gia_chot
)
-- Line PK: (ma_don, stt_dong)
```

Why is this an **intermediate step**?

- `DON_HANG_2NF` has single-column key `ma_don`, so there are no partial dependencies on a **composite key** in this table.
- `DONG_DON_HANG_2NF` keeps line-level attributes, yet `ten_sp` and `gia_niem_yet` still have functional dependency `ma_sp → ...`.
- `DON_HANG_2NF` still has `ma_khach → ten_khach`, meaning customer name depends **transitively** on key `ma_don`.

Thus, separating partial-key dependencies **does not remove all redundancy**. 2NF does not require every LHS of an FD to be a superkey; that is checked next in 3NF/BCNF.

## 5. Step 4 — Removing transitive dependencies to achieve 3NF

**Third Normal Form (3NF)** requires that for every non-trivial FD `X → A` (where `A` is a single attribute), **`X` is a superkey or `A` is a prime attribute**.

In the two intermediate tables:

- `ma_khach → ten_khach` violates 3NF in `DON_HANG_2NF`: `ma_khach` is not a superkey, and `ten_khach` is non-prime.
- `ma_sp → ten_sp, gia_niem_yet` violates 3NF in `DONG_DON_HANG_2NF`: `ma_sp` is not a superkey, and both determined attributes are non-prime.

We create **four target tables**:

```text
KHACH_HANG(
    ma_khach,        -- PK
    ten_khach
)

SAN_PHAM(
    ma_sp,           -- PK
    ten_sp,
    gia_niem_yet
)

DON_HANG(
    ma_don,          -- PK
    ma_khach,        -- FK -> KHACH_HANG
    ngay_dat
)

DONG_DON_HANG(
    ma_don,          -- part of PK, FK -> DON_HANG
    stt_dong,        -- part of PK
    ma_sp,           -- FK -> SAN_PHAM
    so_luong,
    don_gia_chot
)
-- PK of DONG_DON_HANG: (ma_don, stt_dong)
```

```mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "places"
    DON_HANG ||--o{ DONG_DON_HANG : "contains"
    SAN_PHAM ||--o{ DONG_DON_HANG : "appears_in"
    KHACH_HANG {
        varchar ma_khach PK
        text ten_khach
    }
    DON_HANG {
        varchar ma_don PK
        varchar ma_khach FK
        date ngay_dat
    }
    SAN_PHAM {
        varchar ma_sp PK
        text ten_sp
        numeric gia_niem_yet
    }
    DONG_DON_HANG {
        varchar ma_don PK,FK
        integer stt_dong PK
        varchar ma_sp FK
        integer so_luong
        numeric don_gia_chot
    }
```

### 5.1. Each table manages one fact

| Table | One row represents | Primary key | Appropriate descriptive attributes |
| --- | --- | --- | --- |
| `KHACH_HANG` | One customer | `ma_khach` | Current `ten_khach` |
| `SAN_PHAM` | One product | `ma_sp` | Current `ten_sp`, `gia_niem_yet` |
| `DON_HANG` | One order | `ma_don` | `ma_khach`, `ngay_dat` |
| `DONG_DON_HANG` | One line of an order | `(ma_don, stt_dong)` | `ma_sp`, `so_luong`, `don_gia_chot` |

Do not copy `ten_khach` into orders or `ten_sp` into lines if those fields are merely meant to represent current parent-table data. When reading requires display, `JOIN` supplies them.

**Intentional exception:** If issued invoices must preserve **buyer name, billing address, or product description at transaction time**, a *snapshot* or versioning model may be needed. That is a **distinct historical fact**, not casual copying of current names. Name and document mutation rules for historical attributes clearly.

### 5.2. Re-checking FDs across the four tables

```text
KHACH_HANG:
  ma_khach -> ten_khach

SAN_PHAM:
  ma_sp -> ten_sp, gia_niem_yet

DON_HANG:
  ma_don -> ma_khach, ngay_dat

DONG_DON_HANG:
  (ma_don, stt_dong) -> ma_sp, so_luong, don_gia_chot
```

Given the stated FDs and assuming no hidden business dependencies, the left-hand side of every non-trivial dependency is the **key of the corresponding table**. Thus this design achieves **3NF**; under the assumed dependencies, these relations also show no BCNF violations.

**Never deduce normal forms from table names or SQL DDL alone.** If a new FD exists—for instance, unit price depending on both product code and contract version or customer pricing tier—re-analyze the schema under those actual rules.

## 6. Step 5 — Declaring target tables in PostgreSQL

Run this SQL after creating `don_hang_phang` in section 2 and before loading target data.

```sql
CREATE TABLE khach_hang (
    ma_khach VARCHAR(20) PRIMARY KEY,
    ten_khach TEXT NOT NULL
);

CREATE TABLE san_pham (
    ma_sp VARCHAR(20) PRIMARY KEY,
    ten_sp TEXT NOT NULL,
    gia_niem_yet NUMERIC(12, 2) NOT NULL
        CHECK (gia_niem_yet >= 0)
);

CREATE TABLE don_hang (
    ma_don VARCHAR(20) PRIMARY KEY,
    ma_khach VARCHAR(20) NOT NULL
        REFERENCES khach_hang(ma_khach) ON DELETE RESTRICT,
    ngay_dat DATE NOT NULL
);

CREATE TABLE dong_don_hang (
    ma_don VARCHAR(20) NOT NULL
        REFERENCES don_hang(ma_don) ON DELETE RESTRICT,
    stt_dong INTEGER NOT NULL CHECK (stt_dong > 0),
    ma_sp VARCHAR(20) NOT NULL
        REFERENCES san_pham(ma_sp) ON DELETE RESTRICT,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_chot NUMERIC(12, 2) NOT NULL
        CHECK (don_gia_chot >= 0),
    PRIMARY KEY (ma_don, stt_dong)
);
```

### 6.1. Role of the constraints

- **`PRIMARY KEY`** ensures each customer, product, order, and (order, line number) pair has a unique identifier.
- **`FOREIGN KEY`** prevents orders from pointing to non-existent customers, lines from pointing to non-existent orders, and lines from pointing to non-existent products.
- **`NOT NULL`** ensures mandatory relationships and fields cannot be omitted.
- **`CHECK`** enforces positive quantities and non-negative unit/list prices within the example's scope.
- **`ON DELETE RESTRICT`** prevents accidentally erasing order/line history while parent records are still referenced; another system may choose different archival/deletion rules per policy.

`CHECK` constraints **do not replace** all business logic. They do not know whether warehouse stock suffices, whether the customer is authorized to purchase, or whether locked prices on completed transactions may be edited. Those rules require transactions, authorization checks, or dedicated business workflows.

### 6.2. Why not store order total in a mandatory column?

Order total from its lines is:

\[
\text{tong\_tien\_don}
=\sum_{\text{lines in order}}
  \text{so\_luong}\times\text{don\_gia\_chot}.
\]

This is a **multi-row aggregation**, not an expression using only columns of a single row. We can **compute it at query time** or design a consistently maintained summary/snapshot table if performance, invoice locking, or auditing requires it. Standard generated columns cannot aggregate multiple rows from another table.

## 7. Step 6 — Validating source data before migration

Do not rush to `INSERT DISTINCT` into target tables. First verify **whether functional dependencies hold in real data** and expected keys have no duplicates.

### 7.1. Checking duplicate line keys

```sql
SELECT ma_don, stt_dong, COUNT(*) AS so_lan
FROM don_hang_phang
GROUP BY ma_don, stt_dong
HAVING COUNT(*) > 1;
```

**Expected on sample data:** 0 rows. If rows appear, decide whether it is a **duplicate entry error** or **two valid lines lacking a distinct identifier**. Do not collapse with `DISTINCT` before clarifying business semantics.

### 7.2. Checking missing or out-of-domain values

```sql
SELECT *
FROM don_hang_phang
WHERE ma_don IS NULL
   OR stt_dong IS NULL
   OR stt_dong <= 0
   OR ngay_dat IS NULL
   OR ma_khach IS NULL
   OR ten_khach IS NULL
   OR ma_sp IS NULL
   OR ten_sp IS NULL
   OR gia_niem_yet IS NULL
   OR gia_niem_yet < 0
   OR so_luong IS NULL
   OR so_luong <= 0
   OR don_gia_chot IS NULL
   OR don_gia_chot < 0;
```

**Expected:** 0 rows. This validates against the lesson's expected constraints, without yet verifying real product catalogs, code formats, tax rules, or external bounds.

### 7.3. Checking `ma_don → (ma_khach, ngay_dat)`

If the same order code appears with **two different customer–date pairs**, the data conflicts:

```sql
SELECT ma_don, COUNT(*) AS so_cau_hinh
FROM (
    SELECT DISTINCT ma_don, ma_khach, ngay_dat
    FROM don_hang_phang
) AS x
GROUP BY ma_don
HAVING COUNT(*) > 1;
```

**Expected:** 0 rows. For instance, D1001 has two lines yet both must carry K01 and date 2026-12-01.

### 7.4. Checking `ma_khach → ten_khach`

```sql
SELECT ma_khach, COUNT(*) AS so_ten_khac_nhau
FROM (
    SELECT DISTINCT ma_khach, ten_khach
    FROM don_hang_phang
) AS x
GROUP BY ma_khach
HAVING COUNT(*) > 1;
```

**Expected:** 0 rows. If K01 has both "Nguyễn An" and "Nguyễn Minh An," identify the **true current name** or genuine historical requirement before loading the customers table. Arbitrarily picking `MIN(ten_khach)` does not solve the business issue and can silently corrupt data.

### 7.5. Checking `ma_sp → (ten_sp, gia_niem_yet)`

```sql
SELECT ma_sp, COUNT(*) AS so_bien_the
FROM (
    SELECT DISTINCT ma_sp, ten_sp, gia_niem_yet
    FROM don_hang_phang
) AS x
GROUP BY ma_sp
HAVING COUNT(*) > 1;
```

**Expected:** 0 rows. If one product has two listed prices in the source data, the source may hold **listed prices from multiple points in time**, rather than simply being corrupted. In that case, fix the **FD assumption and price-version model** before migrating instead of merging arbitrarily.

**NULL check note:** Because step 7.2 requires necessary attributes to be non-`NULL`, the `SELECT DISTINCT` queries above have clear semantics on valid data. If source data allows `NULL` as a meaningful business value, design dedicated validation rules.

## 8. Step 7 — Migrating data from flat table to four tables

Once all checks in section 7 **report no violations** and business assumptions are confirmed, load data in the order **customers → products → orders → lines**.

The example below is for a **test database with initially empty target tables**, run **once**. Do not execute verbatim on target tables containing live production data; design idempotent loading, conflict handling, and reconciliation first.

```sql
BEGIN;

-- 1. One customer row per reconciled code–name pair.
INSERT INTO khach_hang (ma_khach, ten_khach)
SELECT DISTINCT ma_khach, ten_khach
FROM don_hang_phang;

-- 2. One product row per code–description–list-price tuple.
INSERT INTO san_pham (ma_sp, ten_sp, gia_niem_yet)
SELECT DISTINCT ma_sp, ten_sp, gia_niem_yet
FROM don_hang_phang;

-- 3. One row per order, without copying customer name.
INSERT INTO don_hang (ma_don, ma_khach, ngay_dat)
SELECT DISTINCT ma_don, ma_khach, ngay_dat
FROM don_hang_phang;

-- 4. One row per line of each order; preserve locked price.
INSERT INTO dong_don_hang (
    ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
)
SELECT
    ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM don_hang_phang;

COMMIT;
```

**Why is `SELECT DISTINCT` reasonable for the first three tables on validated data?** Under confirmed FDs, rows with the same code must share **the same descriptive attributes**; deduplicating to one customer/product/order tuple is therefore appropriate. If an FD is violated, `DISTINCT` performs no magic: it outputs multiple tuples for the same code, causing the target `PRIMARY KEY` to reject the load or forcing operators to resolve it first.

**Why not use `DISTINCT` for order lines?** Every occurrence of `(ma_don, stt_dong)` must be preserved. If the source has duplicates, investigate; auto-deduplicating erases evidence of bad data or drops valid occurrences lacking distinct identifiers.

In PostgreSQL, if any statement inside a transaction hits a constraint error, the transaction enters an aborted state until `ROLLBACK` or savepoint recovery. If loading fails, fix the data and **re-run the transaction under control**; never assume `COMMIT` succeeded silently.

## 9. Step 8 — Multi-layer reconciliation after decomposition

This is the **most important** part of the lab. "The `INSERT` succeeded with no errors" only proves data passed declared constraints; it **does not prove** every row and value migrated accurately.

### 9.1. Comparing record counts per entity

```sql
SELECT
    (SELECT COUNT(*) FROM don_hang_phang) AS dong_nguon,
    (SELECT COUNT(*) FROM dong_don_hang) AS dong_dich,
    (SELECT COUNT(DISTINCT ma_don) FROM don_hang_phang) AS don_nguon,
    (SELECT COUNT(*) FROM don_hang) AS don_dich,
    (SELECT COUNT(DISTINCT ma_khach) FROM don_hang_phang) AS khach_nguon,
    (SELECT COUNT(*) FROM khach_hang) AS khach_dich,
    (SELECT COUNT(DISTINCT ma_sp) FROM don_hang_phang) AS sp_nguon,
    (SELECT COUNT(*) FROM san_pham) AS sp_dich;
```

**Expected output** on the sample data alone:

| dong_nguon | dong_dich | don_nguon | don_dich | khach_nguon | khach_dich | sp_nguon | sp_dich |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 6 | 4 | 4 | 3 | 3 | 3 | 3 |

If the source also includes customers/products **that never appeared in an order**, the flat table cannot supply that complete catalog. The new schema allows loading such customers and products from **master data sources**; hence checking "3 customers" only verifies the migrated scope, not that the enterprise's entire customer base consists of three people.

### 9.2. Reconciling overall grand total

```sql
SELECT
    (SELECT SUM(so_luong * don_gia_chot)
     FROM don_hang_phang) AS tong_nguon,
    (SELECT SUM(so_luong * don_gia_chot)
     FROM dong_don_hang) AS tong_dich;
```

**Expected:** both equal `2740000.00`.

This is a useful check yet **insufficient**. Two lines with offsetting errors can yield an identical sum; one missing line and one extra line of equal value also leave the sum unchanged.

### 9.3. Reconciling line counts and totals **per order**

```sql
WITH nguon AS (
    SELECT ma_don,
           COUNT(*) AS so_dong,
           SUM(so_luong * don_gia_chot) AS tong_tien
    FROM don_hang_phang
    GROUP BY ma_don
),
dich AS (
    SELECT ma_don,
           COUNT(*) AS so_dong,
           SUM(so_luong * don_gia_chot) AS tong_tien
    FROM dong_don_hang
    GROUP BY ma_don
)
SELECT
    COALESCE(n.ma_don, d.ma_don) AS ma_don,
    n.so_dong AS so_dong_nguon,
    d.so_dong AS so_dong_dich,
    n.tong_tien AS tong_nguon,
    d.tong_tien AS tong_dich
FROM nguon AS n
FULL OUTER JOIN dich AS d ON d.ma_don = n.ma_don
WHERE n.so_dong IS DISTINCT FROM d.so_dong
   OR n.tong_tien IS DISTINCT FROM d.tong_tien
ORDER BY ma_don;
```

**Expected:** 0 rows. The query only outputs **mismatched orders**, including orders present on only one side. `IS DISTINCT FROM` handles nullable comparisons deterministically compared to ordinary `<>`.

| Order | Expected lines | Expected total |
| --- | ---: | ---: |
| D1001 | 2 | 1180000 |
| D1002 | 1 | 475000 |
| D1003 | 2 | 990000 |
| D1004 | 1 | 95000 |

### 9.4. Comparing the full dataset **at line level**

Reconciling on keys, product codes, quantities, and locked unit prices catches discrepancies that sum checks miss.

```sql
-- Rows present in source yet missing or different in target:
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM don_hang_phang
EXCEPT ALL
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM dong_don_hang;

-- Rows present in target yet missing or different in source:
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM dong_don_hang
EXCEPT ALL
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM don_hang_phang;
```

**Expected:** 0 rows from each query. `EXCEPT ALL` differs from `EXCEPT` in that it **does not auto-deduplicate**: tuple multiplicity is also checked. For migrations, this is vital so losing one of two duplicate rows is never masked.

### 9.5. Reconstructing the **entire** flat table via JOIN

Now check reconstructing descriptive attributes from normalized tables:

```sql
SELECT
    dh.ma_don,
    ddh.stt_dong,
    dh.ngay_dat,
    kh.ma_khach,
    kh.ten_khach,
    sp.ma_sp,
    sp.ten_sp,
    sp.gia_niem_yet,
    ddh.so_luong,
    ddh.don_gia_chot
FROM dong_don_hang AS ddh
JOIN don_hang AS dh ON dh.ma_don = ddh.ma_don
JOIN khach_hang AS kh ON kh.ma_khach = dh.ma_khach
JOIN san_pham AS sp ON sp.ma_sp = ddh.ma_sp
ORDER BY dh.ma_don, ddh.stt_dong;
```

We can compare the **reconstructed output** with the source via `EXCEPT ALL`:

```sql
WITH phuc_dung AS (
    SELECT dh.ma_don, ddh.stt_dong, dh.ngay_dat,
           kh.ma_khach, kh.ten_khach,
           sp.ma_sp, sp.ten_sp, sp.gia_niem_yet,
           ddh.so_luong, ddh.don_gia_chot
    FROM dong_don_hang AS ddh
    JOIN don_hang AS dh ON dh.ma_don = ddh.ma_don
    JOIN khach_hang AS kh ON kh.ma_khach = dh.ma_khach
    JOIN san_pham AS sp ON sp.ma_sp = ddh.ma_sp
)
SELECT ma_don, stt_dong, ngay_dat, ma_khach, ten_khach,
       ma_sp, ten_sp, gia_niem_yet, so_luong, don_gia_chot
FROM don_hang_phang
EXCEPT ALL
SELECT ma_don, stt_dong, ngay_dat, ma_khach, ten_khach,
       ma_sp, ten_sp, gia_niem_yet, so_luong, don_gia_chot
FROM phuc_dung;
```

**Expected:** 0 rows. To check bidirectionally, swap both sets around `EXCEPT ALL` and run again. On freshly migrated sample data, both directions must return 0 rows.

**Temporal limit:** Comparing customer names, product names, and listed prices should run **immediately after migration, before catalog tables are updated**. If tomorrow a product's current name changes, JOINing normalized tables returns the new name whereas the source table holds an older name snapshot; that is not necessarily a normalization error, but a **difference between current data and historical data**. Always define the comparison timestamp clearly.

### 9.6. Checking orphan references

Declared FKs prevent new orphan data from forming; still, it helps to know how to diagnose when migrating from unconstrained sources or importing from external systems:

```sql
-- Lines missing a parent order:
SELECT ddh.ma_don, ddh.stt_dong
FROM dong_don_hang AS ddh
LEFT JOIN don_hang AS dh ON dh.ma_don = ddh.ma_don
WHERE dh.ma_don IS NULL;

-- Lines missing a product:
SELECT ddh.ma_don, ddh.stt_dong, ddh.ma_sp
FROM dong_don_hang AS ddh
LEFT JOIN san_pham AS sp ON sp.ma_sp = ddh.ma_sp
WHERE sp.ma_sp IS NULL;

-- Orders missing a customer:
SELECT dh.ma_don, dh.ma_khach
FROM don_hang AS dh
LEFT JOIN khach_hang AS kh ON kh.ma_khach = dh.ma_khach
WHERE kh.ma_khach IS NULL;
```

**Expected:** 0 rows each. These check queries **do not replace** `FOREIGN KEY`: in a concurrent environment, a point-in-time manual check does not protect subsequent writes.

### 9.7. Checking unique keys and missing values

```sql
-- Detect duplicate line keys; with active PK, expected 0 rows.
SELECT ma_don, stt_dong, COUNT(*) AS so_lan
FROM dong_don_hang
GROUP BY ma_don, stt_dong
HAVING COUNT(*) > 1;

-- Check selected domain conditions.
SELECT ma_don, stt_dong, so_luong, don_gia_chot
FROM dong_don_hang
WHERE so_luong <= 0
   OR don_gia_chot < 0
   OR ma_don IS NULL
   OR stt_dong IS NULL
   OR ma_sp IS NULL;
```

**Expected:** 0 rows. In a healthy DBMS, `PRIMARY KEY`, `NOT NULL`, and `CHECK` already protect these conditions. The queries assist auditing special sources or migration environments, without adding constraint enforcement power.

## 10. Intentional error testing after decomposition

The tests below **deliberately violate constraints**. Run each statement separately in a test environment. Inside a PostgreSQL transaction, an error puts the transaction into a failed state requiring `ROLLBACK`.

### 10.1. Rejecting a line belonging to a non-existent order

```sql
-- Assumes order D9999 does not exist.
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D9999', 1, 'P01', 1, 100000.00);
-- Expected: FOREIGN KEY error referencing DON_HANG.
```

### 10.2. Rejecting a line with a non-existent product

```sql
-- Assumes product P9999 does not exist.
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D1001', 3, 'P9999', 1, 100000.00);
-- Expected: FOREIGN KEY error referencing SAN_PHAM.
```

### 10.3. Rejecting duplicate line sequence numbers in the same order

```sql
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D1001', 1, 'P03', 1, 90000.00);
-- Expected: PRIMARY KEY (ma_don, stt_dong) error.
```

### 10.4. Rejecting invalid quantity

```sql
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D1001', 3, 'P03', 0, 90000.00);
-- Expected: CHECK (so_luong > 0) error.
```

### 10.5. Updating a product name in one place

```sql
UPDATE san_pham
SET ten_sp = 'Mechanical Keyboard'
WHERE ma_sp = 'P01';

-- All order lines referencing P01 display the new current name on JOIN.
-- Locked price of D1001/P01 stays 450000.00; D1002/P01 stays 475000.00.
```

The fifth example is a **valid operation** verifying normalization benefits. If you want to compare the full source and target as in section 9.5, run that reconciliation **before** this rename statement or update the baseline under control.

## 11. Lossless join and dependency preservation

A sound decomposition does not merely "look tidier": it must allow recovering necessary information without creating falsely paired records.

### 11.1. Lossless join

In the original schema:

- `ma_don` identifies one order info row (date and customer code).
- `ma_khach` identifies current customer info.
- `ma_sp` identifies current product info.
- `(ma_don, stt_dong)` identifies one order-line row.

After decomposition, join points are **unique keys** of the target tables. For instance, each line has one `ma_don` matching **exactly one** order, and one `ma_sp` matching **exactly one** product. Hence `JOIN`s over FK/PK never multiply one line into two due to duplicate parent records.

An essential condition is that **source FDs must actually hold**. If source data records K01 with two conflicting names, a `KHACH_HANG` table keyed by `ma_khach` cannot store two different "current names" and still reconstruct the legacy flat table verbatim.

### 11.2. Dependency preservation

| Dependency / constraint | Where managed after decomposition? |
| --- | --- |
| `ma_khach → ten_khach` | `KHACH_HANG` table, primary key `ma_khach`. |
| `ma_sp → ten_sp, gia_niem_yet` | `SAN_PHAM` table, primary key `ma_sp`. |
| `ma_don → ngay_dat, ma_khach` | `DON_HANG` table, primary key `ma_don`. |
| `(ma_don, stt_dong) → ma_sp, so_luong, don_gia_chot` | `DONG_DON_HANG` table, composite primary key. |
| Line must reference real order and product. | Two FKs in `DONG_DON_HANG`. |
| Order must reference real customer. | FK in `DON_HANG`. |

This is why we choose tables based on **functional dependencies**, rather than arbitrarily splitting a table and joining on like-named columns.

### 11.3. What is NOT preserved automatically?

Decomposing to 3NF **does not automatically generate constraints** for every business rule:

- "Every **confirmed order** must have at least one line": an FK from line → order does not ensure an order has lines.
- "Inventory must be sufficient before confirmation": involves warehouse stock counts and concurrent transactions.
- "Locked unit price cannot be edited after payment": requires statuses, edit permissions, and business enforcement.
- "Issued invoice total must remain immutable": may need snapshot storage and accounting rules.

Normalization is part of **integrity design**, not a replacement for transactions, concurrency control, or business logic.

## 12. Common pitfalls in the normalization workflow

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| **Separating only order lines, still repeating order date and customer name.** | Partial key and transitive dependencies remain unfixed. | Identify FDs, then separate orders, customers, and products. |
| **Moving `don_gia_chot` to the products table.** | Loses actual per-transaction selling price; old orders change when list price changes. | Keep `don_gia_chot` at the order-line level. |
| **Using `DISTINCT` for every table.** | Can drop valid occurrences or mask corrupted data. | Deduplicate only along verified FDs; keep line keys intact. |
| **Comparing only grand revenue totals.** | Two offsetting errors can yield identical totals. | Reconcile row counts, per-order totals, and tuple diffs with `EXCEPT ALL`. |
| **Comparing only row counts.** | You can have 6 rows yet wrong product codes or line prices. | Compare values per key and reconstruct full rows with JOIN. |
| **Using INNER JOIN to find orders with no lines.** | Zero-line orders disappear from results. | Use `LEFT JOIN`/`NOT EXISTS` for that goal. |
| **Ignoring price/name versions.** | Migration corrupts historical meaning. | Distinguish current info from transaction-time snapshots/versions. |
| **Dropping the old table right after `INSERT` succeeds.** | Impossible to reconcile or roll back if the app hits bugs. | Retain source data per retention policy until sign-off. |
| **Changing schemas while the app writes without synchronization.** | New writes may land on only one side. | Plan batch loads, CDC/dual-write properly, cutover, and reconciliation checks. |

## 13. Real-system application: questions to answer

### 13.1. Does the source table truly represent a single point in time?

In the example data, `ma_sp → gia_niem_yet` was assumed true because `gia_niem_yet` was a consistent **current price** per product code at export time.

If an export spans years of transactions and each line retains the **list price at the time of occurrence**, the same `ma_sp` can validly carry multiple prices over time. Then the true FD may be:

```text
(ma_sp, phien_ban_gia) -> gia_niem_yet
```

or another temporal validity model. **Never force data to fit a false FD just to look 3NF on paper.**

### 13.2. What if a customer changes their name or address?

`KHACH_HANG` manages the current name. Legal invoices or issued documents may need to retain **the buyer's name/address at issuance time**. In that case, add clearly named snapshot attributes (such as `ten_xuat_hoa_don_luc_chot`) on the document entity or store appropriate versions. That is historical business data, not a careless copy of current `ten_khach`.

### 13.3. Can the same product code appear multiple times in one order?

In the example, a line is identified by `(ma_don, stt_dong)`; the same `ma_sp` can appear on different lines due to locked prices, promotions, or warehouse lots. Never add `UNIQUE (ma_don, ma_sp)` automatically if the business permits multiple lines for the same product.

If business rules strictly forbid the same product appearing twice in an order, add the appropriate unique constraint and consider `(ma_don, ma_sp)` as a candidate key; re-run the entire FD analysis under the new rule.

### 13.4. Can a new order have no lines yet?

If the application creates a **draft order** first and adds lines later, `DON_HANG → DONG_DON_HANG` has cardinality `0..N` while in draft. Only upon **confirmation** is at least one line needed.

The DBMS does not infer "confirmed implies has lines" from an FK. You may need transactional checks on state transition, multi-row constraints, or maintained summary mechanisms. Also guard against **deleting the last line of an already confirmed order**.

### 13.5. How to migrate a live running system?

In real environments, the process typically includes:

1. **Establish baseline:** snapshot/time cutoff, total rows, keys, revenue, FD checks, and dirty-data profile.
2. **Prepare target schema:** create PKs, FKs, CHECKs, indexes, and proper permissions.
3. **Clean then load data:** resolve conflicting IDs and missing values; log succeeded/failed row counts.
4. **Sync ongoing changes:** if the source still receives writes, use reliable change capture until final switchover.
5. **Multi-level reconciliation:** row counts, key sets, per-order totals, line diffs, references, and business query outputs.
6. **Application cutover:** test create/edit/delete order flows, permissions, reports, performance, and rollback readiness.
7. **Sign-off and monitoring:** watch constraint errors, data drift, indexes, and transactions; retire legacy data only per retention policy.

Adding tables generally requires more `JOIN`s in queries. When tuning is needed, measure real workloads, add proper indexes on foreign keys/filter columns, or design views/materialized views for reads; **avoid casual denormalization** without a clear consistency maintenance plan.

## 14. Self-check exercises

**Question 1.** Why can `DON_HANG_PHANG`, with six rows and one product per row, still fail 2NF?

*Suggested answer:* Because the composite candidate key is `(ma_don, stt_dong)`, while `ngay_dat` and `ma_khach` depend on `ma_don` alone — part of the key. Eliminating repeating groups only addresses 1NF structure, not partial dependencies.

**Question 2.** In the 2NF step, why can `DON_HANG_2NF(ma_don, ngay_dat, ma_khach, ten_khach)` still fail 3NF?

*Suggested answer:* Because `ma_don → ma_khach → ten_khach`, where `ma_khach` is not a superkey of the table and `ten_khach` is non-prime. `KHACH_HANG` must be separated.

**Question 3.** Product P01 has listed price 500000; two orders locked prices at 450000 and 475000. Which price belongs in `DONG_DON_HANG`?

*Suggested answer:* The locked price of **each line**. `gia_niem_yet` in `SAN_PHAM` is current info under the example's assumptions; it cannot replace historical transaction prices.

**Question 4.** If `COUNT(*)` in both source and target tables is 6, can we conclude data was preserved?

*Suggested answer:* No. Matching counts do not prove keys, product codes, quantities, or unit prices match on every line; use bidirectional `EXCEPT ALL` and other reconciliation checks.

**Question 5.** If total source and target amounts both equal 2740000 yet two orders swapped totals, which query catches it?

*Suggested answer:* Compare `COUNT` and `SUM` **grouped by `ma_don`** as in section 9.3, or compare line details with `EXCEPT ALL`.

**Question 6.** If the source has two different names for `ma_khach='K01'`, why can't `SELECT DISTINCT ma_khach, ten_khach` serve as a data-cleaning step?

*Suggested answer:* `DISTINCT` across both columns still retains two tuples with code K01; `KHACH_HANG` allows only one row per code. Business rules and the correct value must be determined.

**Question 7.** Is an order with zero lines rejected by the `FOREIGN KEY` from `DONG_DON_HANG` to `DON_HANG`?

*Suggested answer:* No. The FK enforces **every line must have an order**, not that every order must have lines. Minimum line rules on the order side must be enforced separately.

**Question 8.** After migration, P01 is renamed from "Keyboard" to "Mechanical Keyboard." Why can a JOIN comparison against the legacy source table show differences even though migration lost zero rows?

*Suggested answer:* JOIN returns the **current product name** from `SAN_PHAM`, whereas the legacy source holds an earlier snapshot. Reconcile at the right point in time or model historical names if needed.

**Question 9.** If two truly identical occurrences existed in the source and both had to be preserved, should `EXCEPT` or `EXCEPT ALL` be used to reconcile occurrence counts?

*Suggested answer:* `EXCEPT ALL`; it accounts for multiplicity. Still, source data should have proper identifiers for distinct occurrences or the key model must change if duplicates are valid.

**Question 10.** When might denormalizing certain attributes be considered after designing 3NF?

*Suggested answer:* When measurable read, reporting, legal snapshot, or performance needs exist alongside a clear maintenance process, constraints, and update timing for copied data. Never denormalize solely to avoid JOINs.

## Summary

Normalizing an orders table in practice is a **reasoning and verification workflow**:

1. **Identify repeating groups**, turning each order line into a data row to get a structure suitable for 1NF analysis.
2. **Find candidate keys and functional dependencies** instead of looking only at column names or sample data.
3. **Split partial-key dependencies** to handle 2NF: order-level data separates from line-level data.
4. **Split transitive dependencies** to achieve 3NF: customer and product info get separate tables linked via foreign keys.
5. **Verify data before and after decomposition**: FDs, duplicate keys, missing values, row counts, per-order totals, bidirectional `EXCEPT ALL`, JOIN reconstruction, and orphan references.

**Reaching normal form does not guarantee an accurate migration.** A solid design both manages every fact in its proper table and **preserves business data—especially locked-in prices**, checks lossless join, and maintains constraints under concurrent transactions. That is the foundation for building and operating consistent, verifiable relational databases.
