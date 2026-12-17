# Default Values and Computed Columns: Roles and Limits

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **default values (`DEFAULT`)** and **computed/generated columns** in database schemas.
2. Distinguish when values are determined, whether they can be overridden, automatic recomputation, and expression limits of both mechanisms.
3. Write and explain illustrative PostgreSQL SQL statements from `CREATE TABLE`, `INSERT`, and `UPDATE` to `ALTER TABLE`.
4. Recognize the difference between **stored/persisted** and **virtual** computed columns, along with storage, write, and query trade-offs.
5. Choose the right mechanism for initial values, row-derived fields, and complex business rules, avoiding confusing `DEFAULT` with integrity constraints or automatic update triggers.

This lesson belongs to the **Data Types** chapter of the `DATABASE_FUNDAMENTALS` module. Selecting types, setting constraints, designing keys, and defining how columns receive values are tightly connected in the relational model. A clear schema communicates **when values are assigned**, **who may modify them**, and **what invariants the DBMS guarantees**.

## 1. Real-World Problem: Users Do Not Send Every Field

Suppose a sales app stores order line items with these fields:

| Field | Meaning | Desired Data Source |
| --- | --- | --- |
| `so_luong` | Units purchased by the customer. | Supplied by user or ordering flow. |
| `don_gia` | Unit price locked at order time. | Pricing workflow locks on order creation. |
| `trang_thai` | Initial status of the record. | Set to `moi` if unspecified. |
| `tao_luc` | Record creation timestamp. | Filled by DBMS on row insert. |
| `thanh_tien` | Line item subtotal. | Derived from `so_luong × don_gia`. |

There are **two different needs**:

- For `trang_thai` and `tao_luc`: we need an **initial value** when the application omits it.
- For `thanh_tien`: we need a **value derived from other columns in the same row**; whenever quantity or unit price changes, the subtotal must reflect the updated values.

SQL provides different mechanisms for these two needs:

```mermaid
flowchart TD
    A["Row about to be inserted or updated"] --> B{"What is the column's role?"}
    B -->|"Initial value when omitted"| C["DEFAULT"]
    B -->|"Derived from other columns<br/>in the same row"| D["Generated / Computed column"]
    B -->|"Rules spanning multiple rows,<br/>tables, or side effects"| E["Application, transactions, triggers,<br/>or suitable mechanisms"]
    C --> F["Constraints NOT NULL, CHECK,<br/>UNIQUE... validate correctness"]
    D --> F
    E --> F
```

## 2. `DEFAULT`: Value Assigned When Unspecified

A **default value** is a value or expression the DBMS uses for a column **when an insert operation does not supply a value for that column**, subject to DBMS syntax and rules.

PostgreSQL example:

```sql
CREATE TABLE phieu_yeu_cau (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    noi_dung TEXT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'dang_xu_ly', 'da_dong')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Both columns with DEFAULT are omitted during INSERT.
INSERT INTO phieu_yeu_cau (noi_dung)
VALUES ('Kiểm tra đơn hàng mới')
RETURNING id, noi_dung, trang_thai, tao_luc;
```

The DBMS inserts the row with the app-provided `noi_dung`, `trang_thai = 'moi'`, and `tao_luc` evaluated from the default expression.

### 2.1. Two Ways to Request the Default

In PostgreSQL, you can **omit the column from the column list** or pass the `DEFAULT` keyword explicitly:

```sql
-- Omit status column: uses default.
INSERT INTO phieu_yeu_cau (noi_dung)
VALUES ('Yêu cầu A');

-- Specify DEFAULT explicitly: also uses default.
INSERT INTO phieu_yeu_cau (noi_dung, trang_thai)
VALUES ('Yêu cầu B', DEFAULT);

-- Supply a valid value: bypasses default.
INSERT INTO phieu_yeu_cau (noi_dung, trang_thai)
VALUES ('Yêu cầu C', 'dang_xu_ly');
```

**`DEFAULT` does not mean a mandatory fixed value.** It is merely a *fallback when omitted*; statements can supply another value as long as it satisfies the column's type and constraints.

### 2.2. Omitting a Column Differs from Passing `NULL`

This is the single most important distinction when learning `DEFAULT`:

| INSERT Form | Intent | Behavior with `DEFAULT 'moi'` and `NOT NULL` |
| --- | --- | --- |
| Omit `trang_thai` from column list. | No value provided. | DBMS uses `'moi'`. |
| Pass `trang_thai = DEFAULT`. | Explicitly request default. | DBMS uses `'moi'`. |
| Pass `trang_thai = 'dang_xu_ly'`. | Supply specific value. | DBMS stores `'dang_xu_ly'` if valid. |
| Pass `trang_thai = NULL`. | Explicitly pass `NULL`. | PostgreSQL rejects due to `NOT NULL`; **does not substitute `'moi'`**. |

Error example when explicitly passing `NULL`:

```sql
-- PostgreSQL: fails due to NOT NULL.
INSERT INTO phieu_yeu_cau (noi_dung, trang_thai)
VALUES ('Yêu cầu D', NULL);
```

When a column has **no explicit `DEFAULT`**, omitting it typically defaults to `NULL` unless another mechanism applies; if the column is `NOT NULL`, the insert fails. Exceptions such as identity columns, generated columns, or product-specific features depend on the DBMS.

### 2.3. Constant Defaults vs. Expression Defaults

Default values can be:

- **Constants**, such as `DEFAULT 0`, `DEFAULT 'moi'`.
- **DBMS expressions**, such as `DEFAULT CURRENT_TIMESTAMP`, generating a UUID via an appropriate function, or pulling the next sequence value.

```sql
-- PostgreSQL: three distinct initialization patterns.
CREATE TABLE tac_vu (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL,
    uu_tien INTEGER NOT NULL DEFAULT 3 CHECK (uu_tien BETWEEN 1 AND 5),
    da_hoan_thanh BOOLEAN NOT NULL DEFAULT FALSE,
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Default expressions are evaluated by the DBMS when generating the value. Notably in PostgreSQL, `CURRENT_TIMESTAMP` reflects **the start of the current transaction**; multiple inserts inside one transaction can receive the same timestamp. If exact per-operation wall-clock execution time is needed, choose a temporal mechanism matching your goal and DBMS.

**Important limit:** In PostgreSQL, a `DEFAULT` expression cannot directly reference **other columns of the same row**; thus you cannot write `thanh_tien DEFAULT (so_luong * don_gia)`. That case belongs to a **computed/generated column** or another solution.

### 2.4. Does `DEFAULT` Re-Run on Updates?

**Not by default.** If an existing row has `trang_thai = 'moi'`, an `UPDATE` changing only `noi_dung` will not reset status or creation time:

```sql
-- Assume row id = 1 exists.
UPDATE phieu_yeu_cau
SET noi_dung = 'Đã bổ sung mô tả'
WHERE id = 1;

-- Resetting status via DEFAULT is an explicit action:
UPDATE phieu_yeu_cau
SET trang_thai = DEFAULT
WHERE id = 1;
```

To automatically record a **last-updated** timestamp, use application update logic, triggers, or DBMS-specific features like `ON UPDATE` clauses. Never assume `DEFAULT CURRENT_TIMESTAMP` automatically refreshes `updated_at` on every row edit.

## 3. Computed Columns: Values Derived from Expressions

A **computed column** (or **generated column**) stores or exposes a value computed from a schema-defined expression. In many DBMSs, that expression may reference **other columns within the same row**.

Order line example:

\[
\text{thanh\_tien} = \text{so\_luong} \times \text{don\_gia}
\]

This expresses a functional dependency: the subtotal does not need to be submitted from the UI if it always equals quantity times locked unit price.

### 3.1. PostgreSQL Example with a Stored Generated Column

```sql
CREATE TABLE chi_tiet_don (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12, 2) NOT NULL CHECK (don_gia >= 0),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'xac_nhan', 'da_huy')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    thanh_tien NUMERIC(20, 2)
        GENERATED ALWAYS AS (so_luong * don_gia) STORED
);

INSERT INTO chi_tiet_don (so_luong, don_gia)
VALUES (3, 125000.00)
RETURNING id, so_luong, don_gia, thanh_tien, trang_thai;
```

Derived value:

| `so_luong` | `don_gia` | `thanh_tien` | `trang_thai` |
| ---: | ---: | ---: | --- |
| 3 | 125,000.00 | 375,000.00 | moi |

`thanh_tien` is computed by the DBMS from the two source columns. We use `NUMERIC` for exact decimal monetary representation, sized wide enough for the assumed domain. Choose actual precision and rounding per business rules; numeric types alone do not model taxes or promotions.

Updating quantity:

```sql
-- Assume the newly inserted row has id = 1.
UPDATE chi_tiet_don
SET so_luong = 4
WHERE id = 1
RETURNING so_luong, don_gia, thanh_tien;

-- With unchanged unit price 125000.00:
-- thanh_tien = 4 * 125000.00 = 500000.00
```

With `STORED`, the DBMS recalculates the generated column whenever dependent source columns change per engine rules and writes the result to the table. If the application instead maintained a plain `thanh_tien` column, developers would have to ensure every write path recomputed it consistently—an easy source of drift across multiple services.

### 3.2. Can You Write Directly to a Generated Column?

With PostgreSQL's `GENERATED ALWAYS AS ... STORED`, a generated column cannot receive arbitrary application values:

```sql
-- PostgreSQL: cannot supply an explicit value for a generated column.
INSERT INTO chi_tiet_don (so_luong, don_gia, thanh_tien)
VALUES (3, 125000.00, 1);

-- Change source values so the DBMS recomputes it:
UPDATE chi_tiet_don
SET don_gia = 130000.00
WHERE id = 1;
```

The first `INSERT` is an **intentional error example**; run it separately to observe the error message. You cannot treat a generated column as a free input field. Whether the `DEFAULT` keyword is accepted on generated columns and detailed restrictions depend on the DBMS product.

### 3.3. How Does a Generated Column Differ from `DEFAULT`?

| Criterion | `DEFAULT` | Generated / Computed Column |
| --- | --- | --- |
| **Primary purpose** | Supply initial value when omitted. | Represent a value derived from an expression. |
| **When evaluated** | On insert (or when `DEFAULT` is explicitly requested). | On insert/update of source columns or on read, depending on mode. |
| **References same-row columns?** | PostgreSQL forbids in default expressions. | Usually allowed in generated expressions, with limits. |
| **Auto-updates when source changes?** | No, unless explicitly re-applied. | Yes, per expression definition and DBMS execution. |
| **Can app assign arbitrary values?** | Yes, if valid for type/constraints. | Normally forbidden when declared always-generated. |
| **Allows volatile time functions?** | Often allowed, e.g., creation timestamp. | Usually forbids non-deterministic or time-varying expressions. |
| **Guarantees all values are valid?** | No; still needs types and constraints. | Guarantees consistency with expression; still needs business checks. |

## 4. Two Ways to Implement Generated Columns: STORED and VIRTUAL

Depending on the DBMS, computed columns can be physically persisted or calculated on demand:

**STORED / PERSISTED:** The expression result is stored alongside table row data; the system recomputes and saves it whenever source columns change. Exact keywords and rules vary by product.

**VIRTUAL / non-persisted:** The expression result is computed during query reads or evaluation; it does not occupy dedicated row storage in the same way as `STORED`.

```mermaid
flowchart TD
    A["Source data in a row<br/>so_luong, don_gia"] --> B{"Implementation mode"}
    B --> C["STORED / PERSISTED"]
    B --> D["VIRTUAL"]
    C --> E["Computed during write<br/>and persisted"]
    D --> F["Computed on read or<br/>during expression evaluation"]
    E --> G["SELECT receives<br/>maintained value"]
    F --> G
```

| Criterion | STORED / PERSISTED | VIRTUAL / Non-Persisted |
| --- | --- | --- |
| Table storage | Consumes extra space for computed values. | Saves storage for derived values. |
| Write cost | Higher, as values must be computed and written. | Lower write overhead for derived fields. |
| Read cost | Reads precomputed values directly. | Uses CPU to compute at query time. |
| Indexing on column | Support varies by product. | Also varies by product, expression, and index type. |
| Availability | Depends on syntax, version, function rules, and data types. | Depends on syntax, version, function rules, and data types. |

Never assert categorically that `VIRTUAL` is always slow on reads or `STORED` is always better: planners, caches, indexes, read/write ratios, and expression cost all influence real performance. Some engines also provide computed columns or expression indexes with optimizations beyond these two labels.

## 5. Expression Limits: Not Every Formula Belongs in a Generated Column

### 5.1. Expressions Must Obey DBMS Rules

In **PostgreSQL**, for instance, generated column expressions must use **immutable** functions and operators as defined by the engine; they cannot arbitrarily reference other rows, other tables, or subqueries, nor reference other generated columns under certain restrictions.

Thus this formula fits naturally:

```text
thanh_tien = so_luong * don_gia
```

Whereas a formula like:

```text
tuoi_hien_tai = nam_hien_tai - nam_sinh
```

does not belong in a static generated column if `nam_hien_tai` depends on today's date. Age advances with time **even when the row is untouched**, while a `STORED` column only recalculates on row updates. In PostgreSQL, referencing `CURRENT_DATE` also fails the `immutable` requirement.

To show current age, compute it at query time when needed:

```sql
-- PostgreSQL: compute age from birth date on read rather than a generated column.
SELECT id,
       ngay_sinh,
       EXTRACT(YEAR FROM age(CURRENT_DATE, ngay_sinh)) AS tuoi
FROM khach_hang;
```

This assumes a `khach_hang(id, ngay_sinh)` table with `DATE` column `ngay_sinh`. Output updates automatically as calendar days pass without rewriting rows.

### 5.2. Never Replace Multi-Row Aggregations with Generated Columns

A formula like "total amount of **all line items in order #10**" spans multiple rows:

\[
\operatorname{SUM}_{\text{lines in order}}(\text{so\_luong}\times\text{don\_gia})
\]

That differs from `thanh_tien` of **one line item**. Do not attempt to make a generated column reach across other rows to sum an order. Instead, depending on needs:

- Compute directly with `SUM` and `GROUP BY` in queries.
- Use a view or materialized view per DBMS capabilities.
- Store precomputed totals in a parent table maintained consistently via transactions, triggers, or structured workflows if read performance or audit snapshots demand it.

### 5.3. Computed Columns Still Need Types and Bounds

`thanh_tien` can still overflow if quantity or unit price grows huge. Generated columns **do not eliminate overflow, truncation, or rounding risks**. Check:

- Types and ranges of **source columns**.
- Types of **intermediate expressions**.
- Type and precision of the **result column**.
- Rounding rules, taxes, discounts, and currency units.

For example, `NUMERIC(12,2)` allows at most 10 integer digits; large quantities multiplied by prices can easily require wider `NUMERIC` precision. Pricing must also clearly distinguish pre-tax, post-tax, discounted, and order-locked amounts.

### 5.4. Generated Columns Do Not Replace Integrity Constraints

The DBMS can calculate `so_luong × don_gia` accurately yet **cannot know** whether the unit price is legitimate, whether negative stock is allowed, or whether the customer qualifies for a discount. You still need:

- `NOT NULL` to enforce required source inputs.
- `CHECK` to bound domains, e.g., `so_luong > 0`, `don_gia >= 0`.
- `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` to protect identity and references.
- Transactions and business checks for multi-row invariants and workflows.

## 6. When Altering Schemas, Are Existing Rows Backfilled?

On an **existing column**, changing the default expression for future inserts does not modify previously stored values:

```sql
-- PostgreSQL, applied to the existing phieu_yeu_cau table.
ALTER TABLE phieu_yeu_cau
ALTER COLUMN trang_thai SET DEFAULT 'dang_xu_ly';

-- New rows omitting trang_thai receive 'dang_xu_ly'.
INSERT INTO phieu_yeu_cau (noi_dung)
VALUES ('Yêu cầu sau khi đổi mặc định');

-- Existing rows with trang_thai='moi' stay unchanged
-- unless explicitly updated with UPDATE.
```

For `ALTER TABLE ... ADD COLUMN ... DEFAULT ...`, how existing rows are populated or displayed and the DDL cost **depend on the DBMS, version, expression, and rollout strategy**; never extrapolate `SET DEFAULT` "future rows only" semantics blindly to adding new columns.

If the business truly needs to **change existing rows**, execute an explicit data operation:

```sql
-- Caution: this mutates existing data.
-- Run only when business rules genuinely require transitioning existing states.
UPDATE phieu_yeu_cau
SET trang_thai = 'dang_xu_ly'
WHERE trang_thai = 'moi';
```

Such an update can trigger operational side effects, audit impacts, and heavy locks on large rows; carefully craft `WHERE` filters and verify impact. Altering a generated column's expression or switching between `STORED` and `VIRTUAL` also carries restrictions and may require recomputing data, rebuilding indexes, or rewriting tables.

## 7. Comparing DEFAULT, Generated Columns, Triggers, and Views

In database design, **no single mechanism fits every requirement**.

| Mechanism | Best Suited For | Key Limitations |
| --- | --- | --- |
| **`DEFAULT`** | Initial status, boolean flags, insert timestamps, default generated IDs. | Applies when omitted on insert; does not recompute when other columns change. |
| **Generated / computed column** | Area = width × height, line subtotal = qty × price, same-row normalized expressions when valid. | Restricted expressions; cannot arbitrarily query other rows/tables or volatile current time. |
| **Trigger** | Reacting to `INSERT`/`UPDATE`/`DELETE`, audit logging, complex DBMS-side invariants. | Adds overhead and complexity; can create hidden side effects if poorly designed. |
| **View** | Query-time derived values, joining tables and logical projections. | Regular views do not persist results; query cost depends on definition and optimizer. |
| **Materialized view / summary table** | Multi-row aggregations for frequent analytical reads. | Requires refresh/consistency maintenance; freshness depends on engine and schedule. |
| **Application + transactions** | Business workflows, authorization, multi-table updates, external calls. | All write paths must share rules; rely on proper transactions and DBMS constraints. |

### 7.1. Example: Order Prices Must Be Locked at Purchase Time

If a `san_pham` table holds **current list prices**, never define order line subtotals as dynamically computed from the **changing** price in the products table. Historical orders must store the `don_gia` **locked at checkout**:

```text
san_pham:
  id=101, gia_niem_yet_hien_tai=135000

chi_tiet_don:
  san_pham_id=101, so_luong=3, don_gia_da_chot=125000
  thanh_tien=3 * 125000=375000
```

Future catalog price increases must not retroactively alter past order totals. A **generated column** can derive `thanh_tien` from `don_gia_da_chot` and `so_luong` on the same row, while **capturing and locking the unit price** remains the responsibility of the checkout workflow.

### 7.2. Example: `created_at` and `updated_at` Are Different

`tao_luc TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` works well as an initial creation timestamp on row insert. By contrast, `cap_nhat_luc` representing *last modification* requires an explicit update mechanism: application assignment on update, a DBMS trigger, or product-specific auto-update support.

Turning `cap_nhat_luc` into a generated column referencing `CURRENT_TIMESTAMP` does not work, since current time advances independently of row writes. There is no universal rule like "every timestamp is a generated column."

## 8. Syntax and Support Differ Across DBMSs

### 8.1. PostgreSQL

PostgreSQL supports `DEFAULT` and `GENERATED ALWAYS AS (expression) STORED` as shown above. Support for `VIRTUAL` and expression constraints depends on the exact PostgreSQL version. `GENERATED ... AS IDENTITY` is a **sequence-backed identity generator**, not a same-row arithmetic formula like `so_luong * don_gia`.

### 8.2. MySQL

MySQL supports both `VIRTUAL` and `STORED` generated columns with its own rules on permitted functions and expressions. Certain versions/modes also differ from PostgreSQL in default expressions and validation checks.

### 8.3. SQL Server

SQL Server commonly uses `AS (expression)` for **computed columns**, adding `PERSISTED` when eligible. Defaults are defined via **DEFAULT constraints**. Determinism, precision, and indexability rules must be checked against the deployed version's docs.

### 8.4. SQLite

SQLite supports `VIRTUAL` and `STORED` generated columns in modern versions, with its own restrictions on expressions and schema alterations. Because SQLite uses flexible typing, test actual coercion and constraint behavior carefully.

Common lesson: **shared concepts do not guarantee identical syntax, evaluation timing, function restrictions, or indexing capabilities**. During migrations, verify every column and test `INSERT`, `UPDATE`, constraint failures, and schema alterations.

## 9. Design Pitfalls and Fixes

| Error-Prone Practice | Problem | Fix |
| --- | --- | --- |
| Setting `DEFAULT 'moi'` assuming status can only ever be `'moi'`. | Other arbitrary values can still be inserted. | Add `NOT NULL` and `CHECK`/domain constraints. |
| Sending `NULL` expecting the DBMS to apply `DEFAULT`. | Explicit `NULL` does not trigger normal defaults. | Omit column on `INSERT` or pass `DEFAULT`; define input rules clearly. |
| Using `DEFAULT CURRENT_TIMESTAMP` for `updated_at`. | Does not auto-update on row edits. | Use update logic, trigger, or engine-specific support. |
| Storing `thanh_tien` as a plain column computed in multiple services. | Easily drifts if one write path forgets to recalculate. | Use a generated column when same-row and supported by the DBMS. |
| Using a generated column for current age from birth date. | Age changes with time; expression is typically invalid for generated columns. | Compute in `SELECT` or a suitable view. |
| Using a generated column to sum rows in another table. | Exceeds row-level expression limits in most DBMSs. | Use aggregate queries, views, or maintained summary tables. |
| Picking `STORED` for every formula. | Increases table size and write cost without guaranteed read gains. | Measure workloads; evaluate `VIRTUAL`, query expressions, and indexes. |
| Changing `DEFAULT` expecting old rows to change. | `SET DEFAULT` on an existing column leaves existing rows untouched. | Run a controlled backfill/`UPDATE` if genuinely needed. |

## 10. Practical Scenario

A support ticket system must store:

- `muc_do`: priority 1 to 5, default 3.
- `trang_thai`: default `'moi'`, only `'moi'`, `'dang_xu_ly'`, `'dong'`.
- `tao_luc`: ticket creation timestamp.
- `gio_xu_ly`: total work hours.
- `chi_phi_uoc_tinh`: equals `gio_xu_ly × don_gia_gio`; both source fields live in the same row and are non-negative.

A PostgreSQL design:

```sql
CREATE TABLE yeu_cau_ho_tro (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mo_ta TEXT NOT NULL,
    muc_do INTEGER NOT NULL DEFAULT 3
        CHECK (muc_do BETWEEN 1 AND 5),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'dang_xu_ly', 'dong')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    gio_xu_ly NUMERIC(8, 2) NOT NULL DEFAULT 0
        CHECK (gio_xu_ly >= 0),
    don_gia_gio NUMERIC(12, 2) NOT NULL CHECK (don_gia_gio >= 0),
    chi_phi_uoc_tinh NUMERIC(20, 2)
        GENERATED ALWAYS AS (gio_xu_ly * don_gia_gio) STORED
);

INSERT INTO yeu_cau_ho_tro (mo_ta, don_gia_gio)
VALUES ('Khôi phục dữ liệu sao lưu', 150000.00)
RETURNING id, muc_do, trang_thai, gio_xu_ly, chi_phi_uoc_tinh;
```

The inserted row gets `muc_do=3`, `trang_thai='moi'`, `gio_xu_ly=0`, and `chi_phi_uoc_tinh=0`. `don_gia_gio` has no default, forcing callers to provide a valid rate.

Assuming the new ticket has `id=1`:

```sql
UPDATE yeu_cau_ho_tro
SET gio_xu_ly = 2.5,
    trang_thai = 'dang_xu_ly'
WHERE id = 1
RETURNING gio_xu_ly, don_gia_gio, chi_phi_uoc_tinh, trang_thai;

-- chi_phi_uoc_tinh = 2.5 * 150000.00 = 375000.00
```

**Consideration:** `gio_xu_ly` represents *processing hours*, matching `don_gia_gio` (hourly rate). If the business instead tracked **processing minutes**, the formula would need unit conversion (e.g., dividing minutes by 60) to stay unit-consistent. Column names and formulas are vital to semantically sound data design.

## 11. Self-Check

**Question 1.** With `trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'`, what happens when `INSERT` omits the column, passes `DEFAULT`, or passes `NULL`?

*Hint:* The first two assign `'moi'`; passing explicit `NULL` violates `NOT NULL` in PostgreSQL.

**Question 2.** If `thanh_tien` is a generated column from `so_luong * don_gia`, why should callers not submit `thanh_tien` separately on order creation?

*Hint:* The DBMS computes it from source columns per schema definition; manual assignment may be rejected and creates conflicting sources of truth.

**Question 3.** Why does `DEFAULT CURRENT_TIMESTAMP` not keep `updated_at` accurate when rows are updated?

*Hint:* Defaults apply on initial row insertion or when `DEFAULT` is explicitly requested; they do not automatically fire on every `UPDATE`.

**Question 4.** Which should be computed at query time instead of a `STORED` generated column: `so_luong * don_gia` or `tuoi_hien_tai`?

*Hint:* Current age depends on advancing calendar time even when the row is unchanged. Quantity × unit price depends solely on stable same-row columns and fits well.

**Question 5.** After running `ALTER TABLE ... ALTER COLUMN trang_thai SET DEFAULT 'dang_xu_ly'`, do older rows with `trang_thai='moi'` automatically change?

*Hint:* No. `SET DEFAULT` changes future default behavior and leaves existing rows untouched.

**Question 6.** When should `STORED` be evaluated instead of `VIRTUAL`?

*Hint:* Weigh read/write ratio, expression compute cost, storage budget, and DBMS indexing support; neither is universally optimal.

## Summary

**`DEFAULT`** supplies **initial values when unspecified**—it does not make a column immutable and never replaces `NOT NULL`, `CHECK`, or other constraints. **Generated/computed columns** **maintain or expose values derived from expressions**, usually over source columns in the same row. Depending on the DBMS, values are either persisted (`STORED`) or computed on read (`VIRTUAL`), trading off storage, write overhead, and query performance.

When designing relational columns, ask three questions: **Does this column need an initial fallback or a derived formula? When must its value change? Do DBMS integrity rules and expression limits properly protect business semantics?** Clear answers guide the right choice among `DEFAULT`, generated columns, constraints, views, triggers, and application logic.
