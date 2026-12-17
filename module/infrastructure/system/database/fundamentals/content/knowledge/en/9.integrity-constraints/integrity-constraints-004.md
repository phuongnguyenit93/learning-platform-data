# FOREIGN KEY and Referenced Record Existence Conditions

## Learning Objectives

After this lesson, learners can:

1. Explain how a **foreign key (`FOREIGN KEY`)** protects **referential integrity**.
2. State the existence condition of a referenced record accurately, distinguishing the **child/referencing table** from the **parent/referenced table**.
3. Predict behavior during **insert, update, and delete** operations, including `NO ACTION`, `RESTRICT`, `CASCADE`, `SET NULL`, and `SET DEFAULT` policies.
4. Understand the impact of `NULL`, composite foreign keys, uniqueness constraints on the referenced side, and constraint checking timing.
5. Write illustrative SQL, identify orphaned records, and design deletion/update rules aligned with business requirements.

This lesson belongs to the **Integrity Constraints** chapter in the `DATABASE_FUNDAMENTALS` module. Foreign keys connect knowledge of tables, primary/candidate keys, SQL, transactions, and concurrent access: a reliable application must preserve valid relationships between records even when multiple users update data concurrently.

## 1. The Problem: An Order Referencing a Nonexistent Customer

Consider two tables in a sales system:

**`khach_hang`**

| id | ten |
| ---: | --- |
| 10 | Nguyễn An |
| 20 | Trần Bình |

**`don_hang`**

| id | khach_hang_id | tong_tien |
| ---: | ---: | ---: |
| 1001 | 10 | 250000 |
| 1002 | 20 | 380000 |
| 1003 | 99 | 150000 |

Order `1003` records `khach_hang_id = 99`, yet **there is no** customer with `id = 99`. If business rules require every order to belong to a valid customer, this record is an **orphan reference**.

Validating only in the application UI is insufficient. A data import program, another API, or manual SQL commands can still introduce errors without shared database-level enforcement.

**FOREIGN KEY** is a constraint that tells the DBMS that the value of one or more columns in the referencing table must **match a valid key value of a row in the referenced table**, except in `NULL` cases permitted by the constraint rules.

```mermaid
flowchart LR
    P["khach_hang (parent table)<br/>id: PRIMARY KEY<br/>10, 20"]
    C["don_hang (child table)<br/>khach_hang_id: FOREIGN KEY<br/>10, 20"]
    C -->|"must reference an<br/>existing key"| P
```

The terms "parent/child" help remember the **direction of reference**, and are not synonymous with object inheritance or organizational hierarchy. A customer row may have **0, 1, or many** orders; a foreign key by itself does not require every customer to have an order.

## 2. Formal Definition of the Referential Condition

Suppose relation `CHA` has referenced key `K` and relation `CON` has corresponding foreign key attribute set `F`. For a mandatory foreign key, every tuple `c` in `CON` must satisfy:

\[
\forall c \in CON,\ \exists p \in CHA:\ c[F]=p[K].
\]

That is: **for every child row, a parent row with a matching key value must be found**.

In SQL, if foreign key columns allow `NULL`, the rule has exceptions depending on the `MATCH` mode, most commonly `MATCH SIMPLE`. Therefore, the statement "every child row must have a parent" is strictly true only when the foreign key is declared **`NOT NULL` on all components** and no other exceptions apply.

### 2.1. Roles of Both Sides

| Component | Example | Role |
| --- | --- | --- |
| Referenced/parent table | `khach_hang` | Contains the rows permitted to serve as reference targets. |
| Referenced target key | `khach_hang.id` | Has appropriate uniqueness, such as a primary key. |
| Referencing/child table | `don_hang` | Contains rows whose values require referential checking. |
| Foreign key column | `don_hang.khach_hang_id` | Value must match a target key, except for valid `NULL` cases. |

**A foreign key does not automatically create a primary key in the child table.** One customer can have many orders, so `don_hang.khach_hang_id` can appear multiple times. If business rules require a one-to-one relationship, an appropriate `UNIQUE` constraint must be added on the foreign key column.

### 2.2. The Referenced Side Must Have an Appropriate Key

A foreign key must reference a column set capable of identifying a single target row. In PostgreSQL, the target can be a **primary key**, the columns of a **valid `UNIQUE` constraint**, or a suitable **non-partial unique index** (per system rules).

For example, a customer table has `id` as primary key and `ma_khach` as a unique business code: a child table can reference either one, provided the target satisfies DBMS rules. You cannot arbitrarily reference a potentially duplicate `ten` column and expect the DBMS to guess which customer is intended.

## 3. Declaring Foreign Keys in SQL

The examples below use **PostgreSQL**. Some error-testing statements are annotated to run independently; syntax, constraint checking behavior, and error messages may differ in MySQL, SQL Server, or SQLite.

```sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL UNIQUE,
    ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    tong_tien NUMERIC(14, 2) NOT NULL CHECK (tong_tien >= 0),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_don_hang_khach_hang
        FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);
```

Meaning of each component:

- `FOREIGN KEY (khach_hang_id)` declares the **child-side column** to be checked.
- `REFERENCES khach_hang(id)` specifies the **target table and key**.
- `NOT NULL` makes having a customer **mandatory** for every order.
- `ON DELETE RESTRICT` prevents deleting a customer that has referencing orders.
- `ON UPDATE CASCADE` allows the DBMS to update the foreign key value when the target key value is validly changed; changing primary keys is rarely needed by design in examples using identity.

Naming the constraint `fk_don_hang_khach_hang` makes it easier to identify in error messages and schema alterations.

### 3.1. Inserting Data in the Right Order

We create the customer first, then create the order using the customer's actual internal ID:

```sql
INSERT INTO khach_hang (ma_khach, ten)
VALUES ('KH-001', 'Nguyễn An');

-- Retrieve the ID via business code; do not assume ID is always 1.
INSERT INTO don_hang (khach_hang_id, tong_tien)
SELECT id, 250000.00
FROM khach_hang
WHERE ma_khach = 'KH-001';
```

Because `ma_khach` is unique, the query selects at most one customer. Application code must check the inserted row count: if the customer code does not exist, `INSERT ... SELECT` may **insert zero rows** without raising a foreign key error. If order creation is required, the application must handle this situation.

### 3.2. Referencing a Nonexistent Key

```sql
-- Intentional error example: assuming no customer exists with id = 999999.
INSERT INTO don_hang (khach_hang_id, tong_tien)
VALUES (999999, 150000.00);
```

With the constraint enforced, PostgreSQL rejects the operation because no matching parent row exists. The data is not stored as an order with an orphaned foreign key.

If the statement runs inside a PostgreSQL transaction and causes an error, the transaction enters an aborted state until `ROLLBACK` or handling via savepoint; do not run consecutive error-demonstrating statements inside the same transaction without accounting for this.

### 3.3. Referencing a Candidate Key Other Than the Primary Key

A unique customer code can also serve as a reference target:

```sql
CREATE TABLE dia_chi_giao_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL,
    dia_chi TEXT NOT NULL,
    CONSTRAINT fk_dia_chi_ma_khach
        FOREIGN KEY (ma_khach)
        REFERENCES khach_hang(ma_khach)
);
```

The existence condition relies on `khach_hang.ma_khach`, which has `UNIQUE` and `NOT NULL`. A foreign key **does not have to** target `PRIMARY KEY` if the DBMS allows referencing another unique key.

However, business codes can change over time. Choosing a stable internal primary key as the target usually reduces work when codes change, especially with many child tables; the final decision depends on business requirements.

## 4. What Does the DBMS Check on INSERT, UPDATE, and DELETE?

A foreign key is a **bidirectional-impact** constraint: modifying the child table can create an invalid reference, and modifying the parent table can turn existing valid references into orphans.

| Operation | Risk | Behavior with Mandatory FK and Appropriate Policy |
| --- | --- | --- |
| **INSERT into child table** | Foreign key value does not match a parent row. | Rejected if no valid parent row exists. |
| **UPDATE foreign key in child table** | Changes to a nonexistent parent key. | New value is checked and rejected if invalid. |
| **DELETE child row** | Ends a reference. | Usually does not violate referential integrity; may be affected by other constraints. |
| **INSERT parent row** | Creates a new reference target. | Does not need existing child rows; not blocked by child FK constraints. |
| **UPDATE referenced key in parent table** | Child rows holding the old value no longer match. | Depends on `ON UPDATE` policy: block or update/handle child rows. |
| **DELETE parent row** | Remaining child rows lose their reference target. | Depends on `ON DELETE` policy: block or apply corresponding action to child rows. |

### 4.1. Why Is Deleting a Customer with Orders Usually Rejected?

With `don_hang` declared `ON DELETE RESTRICT`:

```sql
-- PostgreSQL: rejected if customer KH-001 is referenced by orders.
DELETE FROM khach_hang
WHERE ma_khach = 'KH-001';
```

If deleting the customer were allowed while leaving `don_hang.khach_hang_id` intact, those orders would become orphaned, violating the foreign key guarantee. `RESTRICT` protects integrity by rejecting deletion of a referenced parent row.

### 4.2. Does Editing Non-Key Information Have Any Effect?

```sql
UPDATE khach_hang
SET ten = 'Nguyễn Văn An'
WHERE ma_khach = 'KH-001';
```

Changing `ten` does not affect the `id` key referenced by `don_hang`, so it does not trigger this foreign key error. Only changing **involved key values** or deleting a parent row triggers referential existence checks.

## 5. `ON DELETE`: Handling Child Rows When Deleting a Parent Row

SQL allows declaring **referential actions**. Specific names and support scope vary by DBMS:

| Policy | Meaning When Parent Row Is Deleted | Commonly Considered Scenarios |
| --- | --- | --- |
| `NO ACTION` | Requires the final state at FK check time to have no violations; operation is rejected if references are not validly resolved. | Common default; application decides to handle child rows first. |
| `RESTRICT` | Prevents deleting a referenced parent row; in PostgreSQL, the RESTRICT action itself cannot be deferred like NO ACTION. | Preserving order history, invoices, critical transactions. |
| `CASCADE` | Automatically deletes referencing child rows when parent is deleted. | Child rows only make sense while the parent lives, e.g., dependent configuration items. |
| `SET NULL` | Sets child rows' foreign key column to `NULL`. | Allows keeping child rows after unlinking, if business rules accept missing values. |
| `SET DEFAULT` | Sets child rows' foreign key column to `DEFAULT`. | Used when there is a business-valid default **that also** satisfies the FK. |

**No single policy is right for every relationship.** Automatically deleting orders along with a customer can destroy accounting history; whereas deleting child configuration entries together with their parent configuration can be completely reasonable.

### 5.1. Example of `ON DELETE CASCADE`

An auxiliary settings table may depend entirely on the customer:

```sql
CREATE TABLE tuy_chon_hien_thi (
    khach_hang_id BIGINT PRIMARY KEY
        REFERENCES khach_hang(id) ON DELETE CASCADE,
    giao_dien TEXT NOT NULL DEFAULT 'sang'
);
```

When a customer is **successfully deleted**, the related `tuy_chon_hien_thi` record is deleted along with it. However, if the customer also has orders with `ON DELETE RESTRICT`, **the entire customer deletion statement is rejected**; do not assume the settings record still gets partially deleted. Checks and changes within a statement occur according to DBMS atomicity.

Overusing multi-level `CASCADE` can delete large volumes of data, so propagation paths and affected row counts must be identified before using it on important data.

### 5.2. Example of `ON DELETE SET NULL`

Suppose support tickets can continue to exist after the associated customer is deleted:

```sql
CREATE TABLE ve_ho_tro (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT
        REFERENCES khach_hang(id) ON DELETE SET NULL,
    noi_dung TEXT NOT NULL
);
```

When the customer is deleted, `khach_hang_id` can be set to `NULL` so the ticket is retained. This mechanism is valid **only if** business rules permit tickets without a linked customer. If `khach_hang_id` is `NOT NULL`, attempting `SET NULL` causes a constraint violation when triggered.

### 5.3. `SET DEFAULT` Does Not Guarantee the Default Key Exists

```sql
-- Illustrative idea; customer with id = 0 must exist if using this default.
CREATE TABLE lich_su_tuong_tac (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL DEFAULT 0,
    noi_dung TEXT NOT NULL,
    FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id) ON DELETE SET DEFAULT
);
```

If `khach_hang.id = 0` **does not exist**, resetting the reference to `0` still violates the FK and the delete fails. Any "anonymous customer" record used as a default target, if designed, must be managed as real business data rather than treating `DEFAULT` as a way to bypass referential checks.

## 6. `ON UPDATE`: When a Parent Key Changes

`NO ACTION`, `RESTRICT`, `CASCADE`, `SET NULL`, and `SET DEFAULT` actions can also apply to target key updates, depending on the DBMS.

For example, customer code `ma_khach` is an editable business key:

```sql
CREATE TABLE dat_cho (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL,
    ngay_dat DATE NOT NULL,
    FOREIGN KEY (ma_khach)
        REFERENCES khach_hang(ma_khach)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);
```

If changing `'KH-001'` to `'KH-NEW'` succeeds, the DBMS updates `dat_cho.ma_khach` values referencing the old code via `ON UPDATE CASCADE`. This does not mean every change to customer data updates child rows; it only applies to **the referenced target key value**.

### 6.1. Are `NO ACTION` and `RESTRICT` Identical?

In common intent, both prevent invalid referential states. However, in **PostgreSQL**:

- `NO ACTION` is the default behavior if no policy is specified; constraint checking can be **deferred until transaction end** if declared `DEFERRABLE` and set to deferred.
- `RESTRICT` checks in a way that **does not allow deferring the RESTRICT action**.

This difference matters in transactions that temporarily pass through an invalid state and restore all references before the final check point. Therefore, the two keywords should not be treated as completely synonymous across all DBMSs.

## 7. `NULL` and the "Parent Record Must Exist" Condition

In SQL, `NULL` is not an ordinary identifier key; it represents a missing/unknown/not-applicable value depending on context.

With a **single-column foreign key** in PostgreSQL:

| Child Column Definition | Foreign Key Value | FK Outcome |
| --- | --- | --- |
| `khach_hang_id BIGINT REFERENCES khach_hang(id)` | `10`, parent `id=10` exists | Valid. |
| Same as above | `99`, no parent `id=99` | FK violation. |
| Same as above, allows NULL | `NULL` | Valid for FK; no parent match required. |
| `khach_hang_id BIGINT NOT NULL REFERENCES khach_hang(id)` | `NULL` | `NOT NULL` violation. |

Therefore, when business rules say "every order must have a customer", you must combine:

```sql
khach_hang_id BIGINT NOT NULL REFERENCES khach_hang(id)
```

**`REFERENCES` alone is insufficient** if the column still allows `NULL`.

### 7.1. Composite Foreign Keys and `MATCH SIMPLE`

Suppose a store identifies a product by **branch code + internal product code**, and that pair is unique:

```sql
CREATE TABLE san_pham_chi_nhanh (
    ma_chi_nhanh VARCHAR(10) NOT NULL,
    ma_san_pham VARCHAR(20) NOT NULL,
    ten TEXT NOT NULL,
    PRIMARY KEY (ma_chi_nhanh, ma_san_pham)
);

CREATE TABLE yeu_cau_bo_sung (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_chi_nhanh VARCHAR(10),
    ma_san_pham VARCHAR(20),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    FOREIGN KEY (ma_chi_nhanh, ma_san_pham)
        REFERENCES san_pham_chi_nhanh(ma_chi_nhanh, ma_san_pham)
        MATCH SIMPLE
);
```

With `MATCH SIMPLE` (the default in PostgreSQL), **if at least one component of a composite foreign key is `NULL`, the row is not required to match a parent row**.

| `ma_chi_nhanh` | `ma_san_pham` | Does the FK Require Finding a Parent Record? |
| --- | --- | --- |
| `'CN01'` | `'SP01'` | Yes, must find exact pair `('CN01','SP01')`. |
| `'CN01'` | `NULL` | No, because of a NULL component. |
| `NULL` | `'SP01'` | No, because of a NULL component. |
| `NULL` | `NULL` | No. |

This is why **composite keys with missing parts** must be carefully controlled. If every replenishment request must link to a specific product, add `NOT NULL` to **each column** in the composite foreign key.

### 7.2. `MATCH FULL`: Either All Missing or All Present

With the constraint:

```sql
FOREIGN KEY (ma_chi_nhanh, ma_san_pham)
    REFERENCES san_pham_chi_nhanh(ma_chi_nhanh, ma_san_pham)
    MATCH FULL
```

`MATCH FULL` requires either **all foreign key components are `NULL`**, or **no component is `NULL` and the whole tuple matches a parent record**. Cases where one column has a value and the other is `NULL` are rejected.

`MATCH FULL` fits when a link can be **unspecified**, but once specified, the full key tuple must be provided. It still **does not make the link mandatory**, because all-`NULL` may be valid; to make it mandatory, use `NOT NULL`.

## 8. Does a Foreign Key Protect Data During Concurrent Operations?

Suppose transaction A creates an order referencing customer 10, while transaction B concurrently deletes customer 10. If each application only executes:

```text
SELECT check if customer 10 exists
... time passes ...
INSERT order for customer 10
```

then an earlier check result **does not guarantee** the customer still exists at write time. This is an example of a **race condition / time-of-check to time-of-use (TOCTOU)**.

When an FK is enforced, the DBMS coordinates related operations across transactions using appropriate concurrency mechanisms so that **two transactions cannot commit a referential state violating the constraint**. Depending on execution schedule, one operation may wait, be rejected, or require a transaction retry.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as DBMS
    participant B as Transaction B
    A->>DB: INSERT order referencing customer 10
    B->>DB: DELETE customer 10
    DB-->>A: FK check/coordination
    DB-->>B: FK check/coordination
    Note over A,B: Cannot commit a state where<br/>order exists but customer is gone
```

Foreign keys **do not replace** choosing isolation levels, deadlock handling, retries, and multi-table business transactions. They also cannot automatically guarantee that data in a service outside the DBMS still exists.

## 9. Immediate Check or Deferred to Transaction End?

Some DBMSs, including PostgreSQL, allow declaring constraints `DEFERRABLE` to delay check timing for supported behaviors.

For example, two tables may change referencing keys inside a transaction; temporarily an intermediate command does not match a parent, yet at transaction end it must be valid again. PostgreSQL allows declarations like:

```sql
CREATE TABLE danh_muc (
    ma VARCHAR(20) PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE san_pham (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_danh_muc VARCHAR(20) NOT NULL,
    FOREIGN KEY (ma_danh_muc)
        REFERENCES danh_muc(ma)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY IMMEDIATE
);
```

When necessary:

```sql
BEGIN;
SET CONSTRAINTS ALL DEFERRED;

-- Illustrative example; requires category 'DM-NEW' to exist by transaction end.
INSERT INTO san_pham (ma_danh_muc) VALUES ('DM-NEW');
INSERT INTO danh_muc (ma, ten) VALUES ('DM-NEW', 'Danh mục mới');

COMMIT;
```

When checking is deferred, intermediate states between statements may be temporarily invalid, but **`COMMIT` only succeeds when constraints satisfy conditions at check time**. In the example, if `'DM-NEW'` is not created, the transaction is rejected at the final check step.

This capability does not mean **every** constraint or every referential action can be deferred; syntax, scope, and defaults differ across DBMSs. Allowing deferred checks requires a clear reason and thorough testing.

## 10. Adding a FOREIGN KEY to a Table with Existing Data

When legacy data was not protected by an FK, orphaned records may already exist. A common diagnostic check is a **LEFT JOIN** from child to parent:

```sql
SELECT d.id, d.khach_hang_id
FROM don_hang AS d
LEFT JOIN khach_hang AS k ON k.id = d.khach_hang_id
WHERE d.khach_hang_id IS NOT NULL
  AND k.id IS NULL;
```

This is a **diagnostic** query, not a replacement for constraints. It finds rows with a reference value but no parent. Once the DBMS enforces the FK and data is valid, this query normally returns zero rows—unless an unvalidated constraint exists, data was altered bypassing controls, or other deployment conditions apply.

### 10.1. Constraint Addition Workflow

1. Inventory child tables, data types, target keys, and business relationships.
2. Find orphaned rows, unwanted `NULL` values, and duplicate target keys.
3. Choose how to remediate legacy data: fix foreign keys, restore parent records, remove invalid records, or decide to allow `NULL`, depending on requirements; do not "fix" by pointing all broken references to a single arbitrary ID.
4. Add the FK and verify data using DBMS mechanisms.
5. Test INSERT/UPDATE/DELETE, application flows, key updates, and `ON DELETE` actions.

### 10.2. PostgreSQL Example: `NOT VALID` and `VALIDATE CONSTRAINT`

In PostgreSQL, an FK can be added without validating existing data immediately:

```sql
-- Illustrative for a hypothetical table without this constraint yet:
ALTER TABLE don_hang
ADD CONSTRAINT fk_don_hang_khach_hang_moi
FOREIGN KEY (khach_hang_id) REFERENCES khach_hang(id)
NOT VALID;

-- After cleaning up legacy data:
ALTER TABLE don_hang
VALIDATE CONSTRAINT fk_don_hang_khach_hang_moi;
```

**Do not run this snippet verbatim on the sample table from section 3 without consideration**, because `don_hang` already has another FK for the same relationship. The snippet illustrates the process on a real table **not yet having the FK**.

In PostgreSQL, `NOT VALID` skips scanning to **validate existing data** when adding the constraint, while **new writes or relevant updates still must obey the constraint**. After cleaning legacy data, `VALIDATE CONSTRAINT` checks and confirms valid state. This approach can fit schema-change plans on large tables, though locking and operational impact still need assessment for the specific version.

### 10.3. Indexing the Foreign Key Side

In PostgreSQL, the parent table's `PRIMARY KEY`/`UNIQUE` usually has the index needed to look up target records. **Creating an FK does not automatically create an index on the child-side column**. When deleting or updating a parent key, the DBMS may need to find referencing child rows; if the child table is large, an index can reduce cost.

```sql
-- PostgreSQL: additional index, evaluate based on actual queries and write load.
CREATE INDEX idx_don_hang_khach_hang_id
ON don_hang (khach_hang_id);
```

Indexes consume storage and increase write cost, so measure actual workloads and inspect query plans; not every single FK strictly needs its own index.

## 11. What FOREIGN KEY Does Not Guarantee Automatically

Foreign keys are very useful, but have a **specific** scope of protection:

| Requirement | Does FK Satisfy This Alone? | What Else Is Needed |
| --- | --- | --- |
| Order points to an existing customer ID. | **Yes**, if FK is declared properly and required components are `NOT NULL`. | Ensure constraint is enabled/checked appropriately. |
| Customer must have at least one order. | **No**. | Additional business rule if truly mandatory. |
| Order belongs only to an **active** customer. | **No**; parent row can exist with `trang_thai='da_khoa'`. | Transactions, business validation, or appropriate relationship/constraint design. |
| One customer has at most one order. | **No**. | `UNIQUE` on the referencing column if truly required. |
| Order total equals sum of order lines. | **No**. | Sum calculation, business constraints, and appropriate synchronization. |
| Data in **another DBMS** or external API still exists. | **No**, regular FKs operate within the scope supported by the DBMS. | Dedicated integration design and distributed consistency guarantees. |
| No reference cycles among rows. | **No**, a self-FK can still allow cycles depending on design. | Tree/graph cycle checks via additional rules if needed. |
| A "soft-deleted" parent row is no longer referenced. | **No**, rows with `deleted_at` still exist in the table. | Explicit business rules and soft-delete data design. |

### 11.1. Soft Delete Is Not Row Deletion

```sql
-- Assuming khach_hang has a deleted_at column added in another design.
UPDATE khach_hang
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 10;
```

This statement only modifies a status/data column, **without deleting the row from the table**. Since key `id=10` still exists, orders referencing `10` still satisfy the FK. Preventing new orders for soft-deleted customers requires appropriate business mechanisms; a standard FK only checks **existence of the target key**, without understanding soft-delete status semantics.

## 12. Design Scenario: Learning Platform

A learning platform has `hoc_vien`, `khoa_hoc`, and `dang_ky`. Every enrollment must belong to **an existing learner** and **an existing course**.

```sql
-- PostgreSQL: standalone example
CREATE TABLE hoc_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE khoa_hoc (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE dang_ky (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    hoc_vien_id BIGINT NOT NULL,
    khoa_hoc_id BIGINT NOT NULL,
    ngay_dang_ky DATE NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT fk_dk_hoc_vien
        FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_dk_khoa_hoc
        FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id)
        ON DELETE RESTRICT,
    CONSTRAINT uq_dk_hoc_vien_khoa_hoc UNIQUE (hoc_vien_id, khoa_hoc_id)
);
```

Reading the rules:

1. `NOT NULL` + `FOREIGN KEY` require **both learner and course to exist** when an enrollment is accepted.
2. `ON DELETE RESTRICT` forbids deleting a learner/course if referencing enrollments remain. This prevents orphaned learning records; if business rules allow cancelling enrollments and deleting data, design a separate workflow.
3. `UNIQUE (hoc_vien_id, khoa_hoc_id)` prevents the same learner from enrolling in **the same course twice** assuming one enrollment per pair. If learners can retake courses across cohorts, the unique key must include `dot_hoc` or adjust the model.
4. `DEFAULT CURRENT_DATE` provides a date when omitted; by itself it **does not guarantee** the date aligns with the course's enrollment schedule.

Multiple complementary constraints together protect full business meaning: FK protects **existence of the referenced target**, `UNIQUE` protects **non-duplication of the enrollment key**, `CHECK` can protect **value domains**, and transactions handle concurrent multi-table writes.

## 13. Common Misconceptions

**"There is a foreign key, so every child row definitely has a parent."**  
Not sufficient if the FK column allows `NULL`. Check `NOT NULL` or `MATCH` rules for composite keys.

**"The parent table must have at least one child row."**  
No. An FK constraint points from child to parent; a customer might not have placed any order yet.

**"A child table cannot have two rows with the same foreign key."**  
No. Multiple orders can belong to the same customer. A separate `UNIQUE` is needed if you want one-to-one.

**"Deleting a parent always deletes child rows."**  
No. It depends on `ON DELETE`: restrict, cascade, set NULL, or set default.

**"`NO ACTION` and `RESTRICT` are identical in all DBMSs."**  
No. In PostgreSQL, `NO ACTION` can be deferred when the FK is declared deferrable; `RESTRICT` does not defer the action that way.

**"Having a child-side index already guarantees the parent exists."**  
No. Regular indexes speed up queries and checks; **only an FK** declares the corresponding referential existence constraint.

**"`ON DELETE SET DEFAULT` is guaranteed to solve parent deletion."**  
No. The assigned default value must still be valid for the FK and any other constraints.

**"An FK forbids referencing a locked/soft-deleted customer."**  
No. A standard FK only checks whether the target key exists, not active status rules.

## 14. Self-Check

**Question 1.** An order has `khach_hang_id=50` while `khach_hang` has no `id=50`. If the order column is `NOT NULL REFERENCES khach_hang(id)`, what happens on insert?

*Guided answer:* The DBMS rejects it because the referenced value has no valid parent row.

**Question 2.** If declared as `khach_hang_id BIGINT REFERENCES khach_hang(id)` without `NOT NULL`, can `NULL` be inserted?

*Guided answer:* Yes under a standard single-column FK, unless forbidden by another constraint. `NULL` is not a key to look up in the parent table.

**Question 3.** Table `don_hang` has `ON DELETE CASCADE`. If a customer with 100 orders is successfully deleted, what happens to those orders?

*Guided answer:* Child rows referencing the customer are deleted along with it. One must check whether any other constraints block the whole operation and consider retaining business history.

**Question 4.** Why is `ON DELETE SET NULL` unsuitable if the foreign key column is declared `NOT NULL`?

*Guided answer:* The action attempting to write `NULL` will violate `NOT NULL` when triggered, causing the operation to fail.

**Question 5.** For composite foreign key `(ma_chi_nhanh, ma_san_pham)` using `MATCH SIMPLE`, does tuple `('CN01', NULL)` require finding a parent row? What if changed to `MATCH FULL`?

*Guided answer:* `MATCH SIMPLE` skips parent matching if any component is `NULL`. `MATCH FULL` rejects partially missing tuples, allowing only all-`NULL` or all components present and matching a parent.

**Question 6.** A foreign key ensures the customer exists. Can it be used alone to ensure the customer is not marked `deleted_at`?

*Guided answer:* No. A soft-deleted parent row still exists; separate business rules or state-checking designs are needed.

**Question 7.** Why does running a `SELECT` to check customer existence before `INSERT`ing an order not fully replace an FK under concurrent transactions?

*Guided answer:* Data can change between the check and insert statements. The DBMS enforces the FK during the update/transaction to protect referential integrity.

## Summary

**FOREIGN KEY** protects **the existence of referenced rows**: every foreign key value must match a valid key of a parent row, except where `NULL` is allowed by the constraint definition. Foreign keys also specify how the DBMS handles **updating keys or deleting parent rows** via `ON UPDATE` and `ON DELETE`.

To design constraints properly, you must determine **whether the link is mandatory**, **whether the target key is unique**, **whether `NULL` is allowed**, **what action deleting/updating the parent should cause**, and **how concurrent transactions maintain consistency**. Foreign keys are a solid pillar of the relational model, yet must still work together with `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, transactions, and business logic to operate data stores safely.
