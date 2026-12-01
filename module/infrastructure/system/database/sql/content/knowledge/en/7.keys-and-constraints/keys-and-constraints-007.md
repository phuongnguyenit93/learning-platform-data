# ON DELETE, ON UPDATE, and Choosing Referential Actions

In a relational database, a **foreign key** (FK) protects the relationship between a row in a child table and a referenced row in a parent table. However, after creating the relationship, you still must decide what happens when **a parent row is deleted** or **a referenced key value is updated**. SQL provides the `ON DELETE` and `ON UPDATE` clauses to express these decisions at the database level.

Choosing the right referential action prevents orphaned records, avoids unintended data loss, and preserves consistency whether operations come from the application, administrative jobs, or another integration program. Each action should reflect the **business lifecycle** of the data; there is no single choice that fits every foreign key.

> This lesson uses PostgreSQL for its main SQL examples. DBMSs such as MySQL, SQL Server, Oracle, and SQLite differ in supported actions, constraint-checking timing, and syntax. The comparison section near the end highlights key differences to watch for.

## 1. What Relationship Does a Foreign Key Protect?

Suppose there are two tables:

```text
departments (parent table)             employees (child table)
+---------------+--------------+       +-------------+---------------+
| department_id | name         |       | employee_id | department_id |
+---------------+--------------+       +-------------+---------------+
| 10            | Sales        |<------| 1           | 10            |
| 20            | Engineering  |<------| 2           | 20            |
+---------------+--------------+       | 3           | NULL          |
                                       +-------------+---------------+
```

In this model, `departments.department_id` is the primary key (or could be a qualifying unique key), and `employees.department_id` is the foreign key. If the foreign key value is not `NULL`, it must point to a valid referenced key according to the constraint's rules.

There are two distinct scenarios:

1. **Operations on the child table:** inserting an employee with `department_id = 99` when department 99 does not exist. Standard foreign keys reject invalid reference values. The `ON DELETE` and `ON UPDATE` clauses do not turn an invalid foreign key into a valid one.
2. **Operations on the parent table:** deleting department 10 or changing `department_id` from 20 to 200. Here the DBMS must decide how to handle employees still referencing the old value. That is the role of `ON DELETE` and `ON UPDATE`.

**Always view this from the referenced parent row:** `ON DELETE` refers to *deleting the parent row*; `ON UPDATE` refers to *changing the parent key value*. They do not automatically delete or update child rows whenever the child table changes.

A relationship does not require identical column names on both sides; what matters is that the column list in `FOREIGN KEY` corresponds accurately to the referenced column list with DBMS-compatible data types.

## 2. Basic Syntax

Table-level foreign key declaration syntax:

```sql
CREATE TABLE parent_table (
    id BIGINT PRIMARY KEY
);

CREATE TABLE child_table (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT,
    CONSTRAINT fk_child_parent
        FOREIGN KEY (parent_id)
        REFERENCES parent_table (id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);
```

In this example:

- If a `parent_table` row is **deleted**, child rows referencing it are set to `parent_id = NULL`.
- If `parent_table.id` is **updated to a new value**, referencing child rows have their `parent_id` updated to the new value.
- `parent_id` must allow `NULL` for the `SET NULL` action to succeed.
- If a child row inserts or updates `parent_id` to a value absent from the parent table, the FK still rejects it.

Some DBMSs allow declaring the constraint inline on the column definition when the FK has only one column:

```sql
-- PostgreSQL example
CREATE TABLE child_short (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT REFERENCES parent_table(id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);
```

Explicitly naming the constraint with `CONSTRAINT fk_...` is usually helpful when reading error logs, changing rules, or writing migrations.

## 3. Five Common Referential Actions

Common SQL actions:

| Action | When Deleting/Changing a Parent Row's Key | Conditions and Meaning |
|---|---|---|
| `NO ACTION` | Does not modify child data automatically; if invalid references remain when the constraint is checked, the operation is rejected | Usually the **default** when no action is specified; check timing can be deferred on DBMSs supporting deferrable constraints |
| `RESTRICT` | Prevents deleting/changing the parent key if referencing child rows still exist | Emphasizes forbidding the operation while references exist; in PostgreSQL, differs from `NO ACTION` in check deferrability |
| `CASCADE` | Deletes child rows when the parent is deleted; updates the FK in child rows when the parent key changes | Fits lifecycle-dependent relationships or when keys must stay synchronized |
| `SET NULL` | Sets the relevant foreign key column(s) in child rows to `NULL` | Column must allow `NULL`; the link is severed while child rows remain |
| `SET DEFAULT` | Sets the foreign key column(s) in child rows to their defined default value | Default value must still satisfy the FK, unless it is an allowed `NULL`; requires a genuinely meaningful "default" policy |

The same action keyword can mean very different things in the two clauses. For example, `ON DELETE CASCADE` **deletes child rows**, whereas `ON UPDATE CASCADE` **updates the FK value in child rows** without deleting them.

You can combine different rules on the same relationship, such as `ON DELETE RESTRICT ON UPDATE CASCADE`. Choose based on business rules for two independent events: **parent deletion** and **parent key update**.

## 4. `ON DELETE RESTRICT` and `ON DELETE NO ACTION`: Blocking Deletion While References Exist

For data that must be retained for reconciliation, history, or auditing, deleting a parent row while child rows still exist is usually wrong. For instance, you should not allow deleting a customer account that still has invoices unless an appropriate archiving or transfer workflow is in place.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(14,2) NOT NULL,
    CONSTRAINT fk_invoice_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON DELETE RESTRICT
        ON UPDATE RESTRICT
);
```

Suppose `customers` has `customer_id = 10` and `invoices` holds an invoice referencing 10:

```sql
DELETE FROM customers WHERE customer_id = 10;
```

The DBMS rejects the operation because child rows remain. Only after handling the references according to business rules (such as archiving, reassigning, or legitimately deleting child records) can the parent be deleted. Never drop the constraint just to "delete faster."

### Distinguishing `NO ACTION` and `RESTRICT`

In **PostgreSQL**, neither action modifies child rows automatically, yet they differ in **when checking occurs**:

- `NO ACTION` is the default and can be checked later if the FK is declared `DEFERRABLE` and currently in deferred mode.
- `RESTRICT` blocks modifying a referenced row without allowing deferral to fix the relationship in a later step.
- When the constraint is checked immediately, the observed outcome is normally identical: any operation creating an invalid reference is rejected.

PostgreSQL example allowing temporary reordering within **a single transaction** when the FK uses `NO ACTION DEFERRABLE INITIALLY DEFERRED`:

```sql
CREATE TABLE deferred_parent (
    id INTEGER PRIMARY KEY
);

CREATE TABLE deferred_child (
    id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL,
    CONSTRAINT fk_deferred_child
        FOREIGN KEY (parent_id)
        REFERENCES deferred_parent(id)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY DEFERRED
);

INSERT INTO deferred_parent (id) VALUES (1);
INSERT INTO deferred_child (id, parent_id) VALUES (101, 1);

BEGIN;

-- Temporarily leaves a reference to 1 within the same transaction.
DELETE FROM deferred_parent WHERE id = 1;

-- Clean up child rows before the transaction ends.
DELETE FROM deferred_child WHERE parent_id = 1;

COMMIT;
```

At `COMMIT`, no child row points to the deleted parent, so the final state is valid. If the child deletion were omitted, `COMMIT` would fail due to the lingering invalid reference. This mechanism does not mean the DBMS permits **permanently storing** orphaned data.

**Do not generalize this distinction to all DBMSs.** For instance, MySQL InnoDB effectively treats `NO ACTION` like `RESTRICT` because it does not support PostgreSQL-style deferred FK checks; other engines have their own deferred constraint mechanisms or limitations.

## 5. `ON DELETE CASCADE`: Child Rows Disappear with the Parent Row

`CASCADE` is useful when child rows **only have meaning while the parent exists**, such as items in a temporary shopping cart or configuration records owned by an entity. When the parent is deleted, the DBMS automatically deletes referencing child rows.

```sql
CREATE TABLE shopping_carts (
    cart_id BIGINT PRIMARY KEY,
    owner_id BIGINT NOT NULL
);

CREATE TABLE cart_items (
    cart_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (cart_id, product_id),
    CONSTRAINT fk_cart_items_cart
        FOREIGN KEY (cart_id)
        REFERENCES shopping_carts(cart_id)
        ON DELETE CASCADE
);
```

Suppose cart `cart_id = 900` has two items:

```sql
INSERT INTO shopping_carts (cart_id, owner_id)
VALUES (900, 101);

INSERT INTO cart_items (cart_id, product_id, quantity)
VALUES (900, 1, 2), (900, 2, 1);

DELETE FROM shopping_carts WHERE cart_id = 900;
```

Result: cart 900 and **both of its `cart_items` rows** are deleted. A single delete on a parent table can affect many rows or propagate across multiple FK levels if child tables also specify `ON DELETE CASCADE`.

```text
shopping_carts [900]  --DELETE-->
      │
      └── ON DELETE CASCADE
             ├── cart_items [900, 1]  --deleted-->
             └── cart_items [900, 2]  --deleted-->
```

### When Should You Avoid Cascading Deletes?

- **Paid orders** and their line items usually must be preserved for reconciliation, auditing, or refunds. Do not reason "an order is the parent, so deleting an order should delete all its lines" when business rules require keeping history.
- **Customers and invoices** are not lifecycle-owned in the sense that every invoice should vanish if a customer is removed. You may need to anonymize personal data, retain legal records, or block deletion.
- **Audit logs** may need to be retained even after the source entity is deleted. Snapshot-style designs need enough data to explain an event without depending on the parent row existing forever.

A cascading delete is a real data-modification operation; in DBMSs with triggers on child tables, cascaded deletes may fire those triggers. Understand the affected row counts, lock duration, transaction impact, and how the application writes logs or invalidates caches.

**Distinction:** `DELETE FROM parent` obeys FK rules; `TRUNCATE` has engine-specific mechanisms and restrictions, so never assume it performs the exact same behavior as `ON DELETE CASCADE`.

## 6. `ON DELETE SET NULL`: Keep the Child Row, Sever the Link

Suppose an employee remains in the system when their old department is dissolved and may temporarily have no new department assigned. Severing the link while preserving the employee row is a reasonable behavior.

```sql
CREATE TABLE ref_departments (
    department_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE ref_employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department_id BIGINT,
    CONSTRAINT fk_ref_employee_department
        FOREIGN KEY (department_id)
        REFERENCES ref_departments(department_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

INSERT INTO ref_departments (department_id, name)
VALUES (10, 'Sales'), (20, 'Engineering');

INSERT INTO ref_employees (employee_id, full_name, department_id)
VALUES
    (1, 'An', 10),
    (2, 'Bình', 10),
    (3, 'Chi', 20),
    (4, 'Dũng', NULL);
```

When `Sales` is deleted:

```sql
DELETE FROM ref_departments WHERE department_id = 10;

SELECT employee_id, department_id
FROM ref_employees
ORDER BY employee_id;
```

Result:

| employee_id | department_id |
|---:|---:|
| 1 | `NULL` |
| 2 | `NULL` |
| 3 | 20 |
| 4 | `NULL` |

The two former Sales employees remain, with only their department link set to `NULL`.

**Essential requirement:** the target column of `SET NULL` must allow `NULL`. If `department_id BIGINT NOT NULL` were declared, deleting the parent would fail when trying to set child rows to `NULL`. Writing `ON DELETE SET NULL` **does not automatically remove a `NOT NULL` constraint**.

Also ensure "no department" is a meaningful state. If every employee must belong to a department, choosing `RESTRICT` and transferring them to another department before deleting the old one expresses the rule better.

## 7. `ON DELETE SET DEFAULT`: Switch to a Valid Default Link

`SET DEFAULT` instructs the DBMS to replace the foreign key in child rows with the **column's default value**. This is only appropriate when the application has a genuinely meaningful fallback value, such as an "Uncategorized" category.

PostgreSQL example:

```sql
CREATE TABLE product_categories (
    category_id BIGINT PRIMARY KEY,
    category_name TEXT NOT NULL
);

-- The fallback category must actually exist in the parent table.
INSERT INTO product_categories (category_id, category_name)
VALUES (0, 'Uncategorized'),
       (10, 'Electronics'),
       (20, 'Books');

CREATE TABLE catalog_products (
    product_id BIGINT PRIMARY KEY,
    category_id BIGINT NOT NULL DEFAULT 0,
    product_name TEXT NOT NULL,
    CONSTRAINT fk_catalog_product_category
        FOREIGN KEY (category_id)
        REFERENCES product_categories(category_id)
        ON DELETE SET DEFAULT
        ON UPDATE CASCADE
);

INSERT INTO catalog_products (product_id, category_id, product_name)
VALUES (100, 10, 'Laptop');

DELETE FROM product_categories WHERE category_id = 10;

SELECT product_id, category_id FROM catalog_products;
-- (100, 0)
```

When category 10 is deleted, product 100 moves to category 0, and since category 0 exists in the parent table, the FK remains valid.

If `DEFAULT 0` is set while **no parent row has key 0**, applying the default creates an invalid reference and the delete is rejected. Likewise, when no explicit `DEFAULT` is defined, a column's default is typically `NULL`; if the column is `NOT NULL`, the action cannot succeed for referencing child rows. `SET DEFAULT` does not bypass `NOT NULL` or foreign keys.

**Do not use a dummy value like 0 just to get past errors.** The "Uncategorized" record must be recognized by the business and protected against accidental deletion. Also verify your target DBMS because not every engine supports `SET DEFAULT` for FKs; for example, MySQL InnoDB does not implement `SET DEFAULT` as PostgreSQL does.

## 8. `ON UPDATE`: What Happens When the Referenced Key Changes?

`ON UPDATE` applies when **the referenced parent key value changes**, not when other columns on the parent row are updated. For example:

```sql
-- Only updating the name, not department_id:
UPDATE ref_departments
SET name = 'Product Engineering'
WHERE department_id = 20;
```

This operation does not trigger `ON UPDATE CASCADE`, because `department_id` remains 20.

However, if the key itself changes:

```sql
UPDATE ref_departments
SET department_id = 200
WHERE department_id = 20;
```

In `ref_employees` from the previous section, the constraint declared `ON UPDATE CASCADE`, so employee `employee_id = 3` automatically updates `department_id` from 20 to 200. The employee keeps their identity; only the foreign key value updates to continue pointing to the same parent row.

| `ON UPDATE` Action | When Parent Key Changes from 20 to 200 |
|---|---|
| `NO ACTION` | If references to 20 remain at check time, rejects the violating state; can be deferred per DBMS mechanisms |
| `RESTRICT` | Blocks changing the parent key while references to 20 remain |
| `CASCADE` | Updates child foreign keys from 20 to 200 |
| `SET NULL` | Sets child foreign keys referencing 20 to `NULL` |
| `SET DEFAULT` | Sets child foreign keys referencing 20 to a valid default value |

**Warning:** `ON UPDATE SET NULL` and `ON UPDATE SET DEFAULT` cause child rows **to lose their link to the parent entity whose code changed**, even though the parent entity still exists. Use them only when that matches actual business semantics. For mutable natural codes where the link must persist, `ON UPDATE CASCADE` is usually clearer. For stable surrogate primary keys that should never change, `ON UPDATE RESTRICT` or `NO ACTION` is appropriate.

### Surrogate Primary Keys vs. Business Keys

For `order_id` or `customer_id` generated as stable identifiers, applications rarely need to update primary keys. Thus `ON UPDATE` design should not become an excuse to mutate IDs that business rules consider immutable.

If a foreign key references a mutable business code such as `sku`, `username`, or `department_code`, consider two options:

1. Allow code changes and use `ON UPDATE CASCADE` to preserve relationships.
2. Reference a stable surrogate primary key; keep the business code under `UNIQUE` and update it independently of foreign keys.

The second option usually avoids cascading updates across child tables, though you must still enforce duplicate-code rules and handle external integration impacts.

## 9. Composite Foreign Keys and Referential Actions

A referenced key can consist of multiple columns—for example, document codes unique within each organization:

```sql
CREATE TABLE tenant_documents (
    tenant_id BIGINT NOT NULL,
    document_code VARCHAR(30) NOT NULL,
    title TEXT NOT NULL,
    PRIMARY KEY (tenant_id, document_code)
);

CREATE TABLE tenant_document_items (
    tenant_id BIGINT NOT NULL,
    document_code VARCHAR(30) NOT NULL,
    line_no INTEGER NOT NULL,
    description TEXT NOT NULL,
    PRIMARY KEY (tenant_id, document_code, line_no),
    CONSTRAINT fk_document_items
        FOREIGN KEY (tenant_id, document_code)
        REFERENCES tenant_documents (tenant_id, document_code)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);
```

Here, **both `tenant_id` and `document_code` form the referenced key**. Deleting document `(10, 'DOC-A')` only deletes child lines matching that exact tuple; document `(20, 'DOC-A')` in another tenant is untouched. Changing the document code from `DOC-A` to `DOC-B` in tenant 10 causes `ON UPDATE CASCADE` to update the **corresponding composite foreign key** on child lines.

### When `SET NULL` Meets a Composite Key

With a composite FK, standard `SET NULL` sets the relevant foreign key columns to `NULL` according to DBMS syntax/behavior. If any of those columns belongs to the child table's `PRIMARY KEY` or has `NOT NULL`, the action cannot assign `NULL` and fails.

PostgreSQL has special syntax allowing you to specify **the exact subset of columns to set to `NULL` on `ON DELETE`**, such as keeping `tenant_id` while clearing only the `document_code` reference:

```sql
-- PostgreSQL-specific example:
CREATE TABLE document_notes (
    note_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    document_code VARCHAR(30),
    note_text TEXT NOT NULL,
    CONSTRAINT fk_document_notes
        FOREIGN KEY (tenant_id, document_code)
        REFERENCES tenant_documents (tenant_id, document_code)
        ON DELETE SET NULL (document_code)
);
```

This preserves tenant scoping when the document is deleted. Under the default composite FK matching mode `MATCH SIMPLE`, once `document_code` is `NULL`, the FK tuple containing a `NULL` element is not required to match a parent row. **This is engine-specific syntax**; do not copy it verbatim to other DBMSs.

If SQL/PostgreSQL `MATCH FULL` is used on a composite key, partially `NULL` states are invalid: all components must either be `NULL` together or non-`NULL` together (and validly match a parent). Coordinate `NULL` policy, composite keys, and referential actions to match the exact requirement.

## 10. Referential Actions and Transaction Atomicity

FK actions are executed by the DBMS as part of the enclosing operation and transaction. A `DELETE` cascading across multiple tables can modify or remove many rows. If a mandatory rule is violated, the operation must not leave an invalid committed relational state; exact rollback and atomicity scope depend on the DBMS, storage engine, and transaction usage.

For example, before deleting a parent with many children:

```sql
BEGIN;

-- Preview how many child rows will be affected.
SELECT COUNT(*) AS cart_item_count
FROM cart_items
WHERE cart_id = 901;

-- Delete only after business safety is confirmed.
DELETE FROM shopping_carts
WHERE cart_id = 901;

-- COMMIT if the result is right, or ROLLBACK otherwise.
COMMIT;
```

The `COUNT(*)` query here only reports information as of its read snapshot; under concurrent writes, the count can change. Critical operations need proper transaction boundaries, locking, or isolation levels rather than treating `SELECT COUNT(*)` as an absolute guarantee.

### Multi-Level Impact

```text
accounts
   └─ON DELETE CASCADE─> projects
                           └─ON DELETE CASCADE─> tasks
                                                   └─ON DELETE CASCADE─> task_comments
```

A single command deleting an account can wipe out all projects, tasks, and comments if every link uses cascade. That may be appropriate for ephemeral data, yet dangerous for historical records. Never choose `CASCADE` purely for convenience without understanding the full relationship graph.

When cyclic references exist among tables, operation order, deferrability, `NOT NULL` constraints, and DBMS cascading-path limits must all be evaluated. Never assume cascades automatically resolve cycles.

## 11. Notable Differences Across DBMSs

| DBMS | Key Considerations for FKs and Referential Actions |
|---|---|
| **PostgreSQL** | Supports `NO ACTION`, `RESTRICT`, `CASCADE`, `SET NULL`, `SET DEFAULT` in `ON DELETE`/`ON UPDATE`. `NO ACTION` can be deferred when declared `DEFERRABLE`; `RESTRICT` does not follow the same deferral mechanism. Supports column lists for `ON DELETE SET NULL/SET DEFAULT` in recent versions. |
| **MySQL (InnoDB)** | Supports `CASCADE`, `SET NULL`, `RESTRICT`, and `NO ACTION`; `NO ACTION` behaves like immediate `RESTRICT`. InnoDB does not support the `SET DEFAULT` FK action. Requires a storage engine supporting FKs. |
| **SQL Server** | Supports `NO ACTION`, `CASCADE`, `SET NULL`, `SET DEFAULT` on FKs per product syntax. Restricts multiple cascade paths or cascade cycles; inspect the relationship diagram carefully. Lacks PostgreSQL-style deferred constraints. |
| **SQLite** | Supports common FK actions, but foreign key enforcement must be **enabled per connection** when not enabled by default, e.g., `PRAGMA foreign_keys = ON;`. `RESTRICT` can fail immediately even when the FK is deferred. |
| **Oracle Database** | Commonly uses `ON DELETE CASCADE` and `ON DELETE SET NULL`; lacks a matching `ON UPDATE CASCADE` clause in standard FK definitions. Supports `DEFERRABLE` constraints, requiring dedicated design for parent key updates. |

This is an orientation summary, not a substitute for version-specific documentation. Syntax, limits, and FK checking also depend on version, edition, storage engine, and configuration. For instance, PostgreSQL `ON UPDATE CASCADE` examples cannot be reused verbatim in Oracle.

**SQLite:** when testing foreign key examples, enable enforcement before creating or modifying related data:

```sql
PRAGMA foreign_keys = ON;
```

Without enabling it, some SQLite environments accept violating rows and do not execute referential actions as expected. In applications using connection pools, ensure FK enforcement is applied to every connection; verify actual runtime state in production.

## 12. Performance, Indexes, and Operations

Referential actions are not purely semantic declarations; they require the DBMS to locate related child rows whenever a parent is deleted or changes its key.

### 12.1. Indexes on Foreign Keys

In PostgreSQL, creating a primary key or `UNIQUE` constraint automatically creates a parent-side index. However, **declaring an FK on a child table does not automatically create an index on the FK columns**. If the child table is large, parent-driven checks, deletes, or updates can become expensive without an appropriate index.

```sql
-- Helpful when deleting/updating parent keys or querying many child rows by parent.
CREATE INDEX idx_cart_items_cart_id
ON cart_items (cart_id);

CREATE INDEX idx_ref_employees_department_id
ON ref_employees (department_id);
```

For `cart_items`, `PRIMARY KEY (cart_id, product_id)` already exists; depending on the DBMS and implementation, that PK index may **already serve** lookups by `cart_id`, making `idx_cart_items_cart_id` redundant. Before adding indexes, inspect existing indexes and execution plans. That is why you should not create extra indexes mechanically.

In other DBMSs, automatic index creation or FK index requirements can differ. For composite foreign keys, pay attention to column order and actual query patterns.

### 12.2. Cost of Data Modifications

- `ON DELETE CASCADE` may have to delete thousands or millions of child rows.
- `ON UPDATE CASCADE` may update many foreign keys and trigger secondary index or downstream updates.
- `SET NULL`/`SET DEFAULT` are still child-row `UPDATE` operations that can affect triggers, indexes, and transaction logs.
- `RESTRICT`/`NO ACTION` do not modify child rows, yet the DBMS still must check references, which can acquire locks and wait under concurrent transactions.

Use controlled transactions, operational rollout plans, affected-row monitoring, and safeguards appropriate to real data volumes.

### 12.3. Constraints and Application Logic Must Align

If the application manually deletes child rows and then deletes the parent while the FK also specifies `ON DELETE CASCADE`, simplify and clarify the flow to avoid redundant work, unexpected events, or misreported deleted row counts. ORMs like Hibernate/JPA also have object-level *cascade* concepts; **ORM cascades and DBMS FK actions are two separate mechanisms**. Configure them consistently and know whether the application or the DBMS is deleting records.

Do not disable foreign key checks to avoid errors during data imports unless executing a controlled migration or recovery procedure that includes full integrity verification before resuming normal traffic.

## 13. Changing FK Actions When Business Rules Evolve

When a relationship initially uses `ON DELETE RESTRICT` but later needs to sever links upon parent deletion, you can change the constraint to `SET NULL` after ensuring the child column allows `NULL`.

PostgreSQL example assuming `ref_employees` has `fk_ref_employee_department` from Section 6:

```sql
ALTER TABLE ref_employees
    DROP CONSTRAINT fk_ref_employee_department;

ALTER TABLE ref_employees
    ADD CONSTRAINT fk_ref_employee_department
    FOREIGN KEY (department_id)
    REFERENCES ref_departments (department_id)
    ON DELETE RESTRICT
    ON UPDATE CASCADE;
```

These two commands illustrate changing the policy **to `RESTRICT`**; the constraint name stays the same while the parent-delete rule changes. In production, wrap migration steps in an appropriate transaction when your DBMS supports transactional DDL, check data state, and verify permissions before deploying.

Changing `CASCADE` → `RESTRICT` or vice versa is never a purely syntactic edit: it changes data retention and deletion semantics. Review application flows, APIs, background jobs, triggers, backup strategies, and audit requirements.

## 14. Choosing Actions Based on Business Rules

To pick the right action, first ask: **If the parent no longer exists, does the child row still make sense?** Then ask: **If the parent key changes, must child rows keep pointing to that same entity?**

| Scenario | Suggested `ON DELETE` | Suggested `ON UPDATE` | Reason |
|---|---|---|---|
| Temporary shopping cart and its items | `CASCADE` | `RESTRICT` or `CASCADE` per key policy | Cart items usually have no meaning once the cart is deleted |
| Customers and invoices needing history | `RESTRICT`/`NO ACTION` | Usually `RESTRICT` with stable IDs | Prevent losing invoices through accidental customer deletion |
| Employees and optional departments | `SET NULL` | `CASCADE` if department codes can change | Keep employees while allowing temporary unassigned status |
| Products and a real "Uncategorized" category | `SET DEFAULT` | `CASCADE` if category keys change | Keep products and move them to a valid fallback category |
| Junction table for ephemeral entities | Often `CASCADE` on each FK | Per key-change needs | Junction row has no meaning if either entity is deleted |
| Audit logs | Usually `RESTRICT` or snapshot/separate history design | Avoid mutating used keys | Avoid breaking the event trail |
| Mutable business key | Depends on child lifecycle | `CASCADE` if the link must persist | Keep FKs synchronized when parent code changes |
| Immutable surrogate primary key | Depends on child lifecycle | `NO ACTION`/`RESTRICT` usually suffices | No need to cascade updates to IDs that are never meant to change |

These choices are **suggestions based on business assumptions**, not rigid rules. For example, in systems subject to personal-data erasure requests, removing a customer may involve anonymization steps, keeping invoices under legal retention rules, and deleting personalization data. A single `ON DELETE CASCADE` might not capture that entire workflow.

### Practical Decision Tree

```text
Is deleting the parent row valid under business rules?
  ├─ No → NO ACTION / RESTRICT
  └─ Yes
      │
      ├─ Does the child row exist solely because of the parent row?
      │      └─ Yes → Consider ON DELETE CASCADE
      │
      ├─ Should the child row survive with the link cleared?
      │      └─ Yes → Consider ON DELETE SET NULL
      │
      └─ Is there a real, appropriate default parent entity?
             └─ Yes → Consider ON DELETE SET DEFAULT

Can the referenced key change?
  ├─ No → NO ACTION / RESTRICT usually fits
  └─ Yes
      ├─ Child rows must keep pointing to the same entity → ON UPDATE CASCADE
      └─ Link should be cleared / reset to default → SET NULL / SET DEFAULT
```

Never use `SET NULL` on a mandatory `NOT NULL` column, and never use `SET DEFAULT` without a valid fallback parent row. In all cases, keep the **foreign key** so the DBMS continues blocking invalid references during normal writes.

## 15. Design Mistakes and How to Fix Them

| Mistake | Impact | Remedy |
|---|---|---|
| Assuming `ON DELETE CASCADE` only clears the child's FK | Accidentally deletes the child rows themselves | Use only when the child's lifecycle depends on the parent |
| Choosing `CASCADE` on relationships requiring audit history | Loses records needed for reconciliation/auditing | Block deletion, archive/anonymize safely, or use snapshots |
| Choosing `SET NULL` on a `NOT NULL` column | Parent deletion fails when child rows exist | Allow `NULL` if business rules permit, or choose another action |
| Choosing `SET DEFAULT` without a default parent row | Produces an invalid FK; operation is rejected | Create/protect a valid default parent or change the policy |
| Thinking `NO ACTION` always differs completely from `RESTRICT` | Mispredicts when violations are rejected | Check DBMS behavior and `DEFERRABLE` settings |
| Thinking `ON UPDATE CASCADE` fires when any parent column updates | Misunderstands the trigger event | Only changes to the referenced key value apply |
| Ignoring multi-level cascade chains | One command can modify/delete huge numbers of rows | Audit the full FK graph and transaction impact |
| Neglecting child-side FK column indexes | Parent operations can slow down when child tables grow | Review existing indexes and query plans |
| Copying PostgreSQL syntax verbatim to every DBMS | DDL errors or unexpected runtime behavior | Verify product, version, and storage engine |
| Confusing ORM cascade with DB FK cascade | Inconsistent application and DB behavior | Define clear policies at each layer |

## 16. Case-Study Exercises

### Exercise 1: Deleting a Category While Keeping Products

A product management system has an optional category. When a category is deleted, products must remain in the catalog with their category field marked "unassigned."

**Question:** Which action should you choose, and what condition does the child column need?

**Suggested answer:** `ON DELETE SET NULL`; `product.category_id` must allow `NULL`. If you instead want to move products to a real "Uncategorized" record, you can use `SET DEFAULT` when supported by the DBMS and backed by a valid default row.

### Exercise 2: Deleting a Paid Order

An order has generated invoices, payments, and line items. The system must keep history for auditing.

**Question:** Should you use `ON DELETE CASCADE` on all relationships?

**Suggested answer:** Do not default to that. You need a data retention policy. `RESTRICT` or `NO ACTION` can block deletion while references exist; use a cancelled/closed order status instead of physical deletion, or design archival and anonymization workflows as required.

### Exercise 3: Changing a Department Code

Table `departments` uses `department_code` as the referenced key. The code changes from `ENG` to `DEV`, and employees must remain in the same department.

**Question:** Which `ON UPDATE` action should you choose?

**Suggested answer:** `ON UPDATE CASCADE` if business rules truly permit changing parent codes and the DBMS supports it. To avoid bulk updates, reference a stable `department_id` and manage `department_code` with a separate unique constraint.

### Exercise 4: `NO ACTION` vs. `RESTRICT` in a Transaction

In PostgreSQL, an FK is declared `ON DELETE NO ACTION DEFERRABLE INITIALLY DEFERRED`. A transaction deletes the parent first, deletes the child second, and then commits.

**Question:** Why can this transaction succeed?

**Suggested answer:** Temporary FK-violating states are allowed inside the transaction while checking is deferred, as long as invalid references are resolved before commit. With `RESTRICT`, you cannot rely on this deferral mechanism to delete a currently referenced parent.

### Exercise 5: Clearing Part of a Composite Key

A child table has FK `(tenant_id, document_code)` referencing a parent table; `tenant_id` is mandatory while `document_code` is optional. When a document is deleted, notes must remain within their original tenant.

**Question:** Is applying `ON DELETE SET NULL` to the entire key reasonable?

**Suggested answer:** Not if it attempts to set `tenant_id NOT NULL` to `NULL`. In PostgreSQL, you can use `ON DELETE SET NULL (document_code)` paired with `MATCH SIMPLE` semantics; in other DBMSs, design the schema/syntax accordingly.

## Conclusion

`ON DELETE` and `ON UPDATE` are part of the **lifecycle contract between parent and child tables**. Use `NO ACTION`/`RESTRICT` to block operations that would break references; `CASCADE` when child rows truly depend on the parent lifecycle or must track new parent keys; `SET NULL` to keep child rows while clearing the link; and `SET DEFAULT` to fall back to a valid default entity.

When choosing actions, first establish retention rules, whether parents can be deleted, whether keys can mutate, whether the FK is optional, multi-level cascade impact, and DBMS support. A well-designed FK definition both **prevents orphaned data** and ensures deletes and updates reflect business rules predictably in production.
