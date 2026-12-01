# When to Use DEFAULT, CHECK, or FOREIGN KEY Instead of Triggers

In **Database SQL**, triggers allow a database to automatically run a block of logic when events such as `INSERT`, `UPDATE`, or `DELETE` occur. Triggers are very useful for certain problems, yet **they should not be the default choice for every data rule**.

Suppose an e-commerce system requires:

- New orders receive status `DRAFT` if the caller omits status.
- Line-item quantity must be greater than 0.
- Orders must reference an existing customer.
- Product SKUs must not repeat.
- When an order transitions to `PAID`, a confirmation timestamp must be present.
- Status **transition history** from `DRAFT` to `CONFIRMED` must be recorded.

You could write triggers for all of those. However, a much cleaner design uses **`DEFAULT` for initial values, `CHECK` for single-row validity conditions, and `FOREIGN KEY` for referential relationships**, combined with `NOT NULL` and `UNIQUE` where needed. **Triggers should only handle work that declarative mechanisms cannot fully express**, such as comparing old and new values to guard state transitions or recording complex audits.

This lesson belongs to the **Trigger** chapter and focuses on the design question: **when should you replace triggers with built-in DBMS defaults/constraints, why, and when are triggers still needed**. Primary examples use **PostgreSQL**, followed by comparisons with MySQL/MariaDB, SQL Server, Oracle, and SQLite.

## 1. Priority Principle: Declare Rules First, Triggers Second

A helpful decision path:

```text
What do you want to guarantee?
             |
             v
   Value when INSERT omits column?
       | Yes
       +----> DEFAULT or IDENTITY
             |
             v
   Column must have a value?
       | Yes
       +----> NOT NULL
             |
             v
   Condition depends only on same-row columns?
       | Yes
       +----> CHECK
             |
             v
   Value must be unique?
       | Yes
       +----> UNIQUE / PRIMARY KEY
             |
             v
   Must reference a row in another table?
       | Yes
       +----> FOREIGN KEY
             |
             v
   Logic depends on OLD/NEW, multiple rows,
   side actions, or specialized rules?
       |
       +----> Consider triggers/procedures,
              transactions, locks, and application logic
```

This is not a rigid checklist for every single case. One requirement may **combine** multiple mechanisms, such as `DEFAULT 'DRAFT'` + `NOT NULL` + `CHECK (status IN (...))`. The key point is: **do not use a trigger to simulate a constraint the DBMS already enforces natively with proper semantics**.

### Quick Decision Table

| Requirement | First mechanism to consider | Why is a trigger usually unnecessary? |
| --- | --- | --- |
| New order defaults to `DRAFT` | `DEFAULT 'DRAFT'` | DBMS fills it automatically when the column is omitted or `DEFAULT` is passed |
| Creation time defaults to current time | `DEFAULT CURRENT_TIMESTAMP` | No extra UPDATE statement needed |
| Quantity must be positive | `CHECK (quantity > 0)` + `NOT NULL` | Single-row rule, directly declarative |
| Discount percentage from 0 to 100% | `CHECK (discount_pct BETWEEN 0 AND 100)` + `NOT NULL` | Visible and enforced on every write |
| Customer must exist | `FOREIGN KEY (customer_id) REFERENCES customers(...)` | DBMS protects integrity across inserts, updates, and deletes |
| SKU must not duplicate | `UNIQUE (sku)` | DBMS handles concurrency instead of a trigger running `SELECT` |
| Auto-incrementing ID | `IDENTITY` / auto-increment / sequence per DBMS | Built-in key generation |
| Line total = quantity × price × (1 − discount) | Generated/computed column when suitable | DBMS computes from columns in the same row |
| Disallow reverting `PAID` to `DRAFT` | Trigger or procedure controlling transitions | Must compare **old and new** statuses |
| Audit before/after values on UPDATE | Trigger or dedicated auditing/CDC | `DEFAULT`/`CHECK`/`FK` do not store event history |
| Aggregate balance across transactions must stay consistent | Transaction/ledger model, proper locking; triggers may assist | Multi-row/concurrency problem unsolvable by single-row CHECK |
| Send email when order is placed | Outbox + application worker, or event pipeline | External side effects shouldn't rely directly on hard-to-retry triggers |

## 2. Why Are Declarative Constraints Usually Better Than Triggers?

A constraint like:

```sql
CHECK (quantity > 0)
```

states **what data state is permitted to exist**, rather than describing procedural steps to check and throw errors.

From a design standpoint, declarative constraints offer substantial advantages:

1. **Readable straight from the schema:** anyone inspecting the table DDL immediately sees the rule.
2. **Applies to all standard write paths:** services, admin tools, and batch imports all obey the constraint without duplicating checks.
3. **DBMS manages consistency:** especially for `UNIQUE` and `FOREIGN KEY` under concurrency.
4. **Less procedural code:** no custom trigger functions, OLD/NEW variables, trigger ordering, or custom exceptions for simple rules.
5. **Inspectable metadata:** migration tools, introspection, and admins can query constraint names and types.
6. **Easy data-contract testing:** attempt an invalid insert and expect the constraint to reject it.
7. **Optimization opportunities:** some DBMS optimizers leverage keys, `NOT NULL`, or foreign key metadata during planning; specifics vary by engine.

Conversely, triggers are easy to miss when inspecting column DDL and can hide side logic invisible from an initial `INSERT`. A seemingly simple command might touch multiple tables and introduce unexpected latency or locks.

**This does not mean triggers are always slow or constraints are always free.** `FOREIGN KEY` still incurs lookups, indexes, and locks; `CHECK` still evaluates expressions. Yet when a built-in primitive fits the rule, constraints are usually **more direct and maintainable**.

## 3. DEFAULT: Automatically Supplying Values When Omitted

Suppose when creating a new order, the default initial status is `DRAFT`.

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'DRAFT'
);
```

When executing:

```sql
INSERT INTO orders (order_id) VALUES (1);
```

the DBMS supplies `'DRAFT'` for `status`.

Without `DEFAULT`, someone might write a trigger:

```sql
-- Conceptual only; actual trigger syntax varies by DBMS.
IF NEW.status IS NULL THEN
    NEW.status := 'DRAFT';
END IF;
```

That duplicates simple logic `DEFAULT` was built for. Using a trigger also blurs the boundary between "caller omitted the column" and "caller intentionally passed NULL."

### DEFAULT Does Not Restrict Values to Valid Ones

`DEFAULT 'DRAFT'` only sets the fallback value. If a caller passes:

```sql
INSERT INTO orders (order_id, status)
VALUES (2, 'UNKNOWN');
```

then `DEFAULT` **does not reject** `UNKNOWN`. You must add:

```sql
CHECK (status IN ('DRAFT', 'CONFIRMED', 'PAID', 'CANCELLED'))
```

or use a lookup table + FK.

**Clear distinction:** `DEFAULT` answers "what value if none is provided?", whereas `CHECK` answers "which provided values are valid?".

## 4. DEFAULT and NULL: A Very Common Misconception

In PostgreSQL and many DBMSs, these statements **behave differently**:

```sql
-- Column status is omitted, so DEFAULT applies:
INSERT INTO orders (order_id) VALUES (3);

-- Explicitly requests the default value:
INSERT INTO orders (order_id, status)
VALUES (4, DEFAULT);

-- Explicitly passes NULL:
INSERT INTO orders (order_id, status)
VALUES (5, NULL);
```

With `status TEXT NOT NULL DEFAULT 'DRAFT'`:

- Row 3 receives `DRAFT`.
- Row 4 receives `DRAFT`.
- Row 5 fails `NOT NULL`—**it is not silently replaced by DRAFT**.

Thus, if an application sends `NULL` instead of omitting the column, `DEFAULT` will not rescue the data. If business rules want `NULL` converted to `DRAFT`, decide whether to:

- Update the application to **omit the column** when status is absent;
- Use `COALESCE` or API logic when building the `INSERT`;
- Use a DBMS-specific feature such as **Oracle `DEFAULT ON NULL`** when suitable;
- Or intentionally use a trigger to transform `NULL`, after weighing the semantics.

Before adding a trigger, ask: **is NULL an invalid value to reject, or shorthand for "not provided"?** Those two answers lead to different API contracts.

## 5. Dynamic Defaults: Timestamps and Auto-Generated Keys

`DEFAULT` is not limited to constant strings.

### 5.1. Creation Time

PostgreSQL:

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

The DBMS supplies the value when `INSERT` omits the column. No "before insert, assign timestamp" trigger is needed.

**Watch timestamp semantics:** in PostgreSQL, `CURRENT_TIMESTAMP` reflects **transaction** start time; multiple statements in the same transaction can receive identical timestamps. If business logic needs exact wall-clock time per statement/call, evaluate `clock_timestamp()` and its trade-offs rather than swapping functions blindly.

### 5.2. Primary Keys

Modern PostgreSQL:

```sql
order_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
```

`IDENTITY` is the built-in choice for sequence-backed keys. Never write a trigger doing `MAX(id) + 1`—manual `MAX+1` triggers suffer severe race conditions under concurrent writes.

Equivalent mechanisms across engines:

- PostgreSQL: `GENERATED ... AS IDENTITY` or sequences.
- MySQL/MariaDB: `AUTO_INCREMENT`.
- SQL Server: `IDENTITY` or sequences.
- Oracle: identity/sequences.
- SQLite: `INTEGER PRIMARY KEY` / rowid mechanics.

**Do not assume auto-generated IDs are always gapless.** Rollbacks, sequence caching, and concurrency create gaps; primary identifiers are not contiguous legal document numbers.

## 6. DEFAULT Does Not Mean "Auto-Update on UPDATE"

A column:

```sql
updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
```

gets defaulted on **INSERT** when omitted, but **does not automatically update** on every `UPDATE` unless a specific DBMS feature handles it.

If `updated_at` must always reflect the last modification:

- Have the **application/procedure** set `updated_at = CURRENT_TIMESTAMP` in every UPDATE.
- Use DBMS-specific auto-update timestamp syntax where available.
- If not all UPDATE paths are controlled by the application, a **BEFORE UPDATE trigger** is a reasonable solution.

PostgreSQL example — using a trigger when auto-updating is genuinely needed:

```sql
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;
```

This is only the **trigger function**, not yet attached to a table. A working trigger also requires `CREATE TRIGGER ... BEFORE UPDATE ... FOR EACH ROW EXECUTE FUNCTION ...`. This lesson omits installing it in the lab to keep focus on where `DEFAULT` stops short.

**Rule of thumb:** initial `created_at` usually belongs to `DEFAULT`; `updated_at` reflects a **change event** and may need application logic or a trigger.

## 7. CHECK: Invariants Evaluable from a Single Row

`CHECK` expresses a condition every row must satisfy when inserted or modified.

Example:

```sql
CREATE TABLE order_lines (
    line_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL
        CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL
        CHECK (unit_price >= 0),
    discount_pct NUMERIC(5,2) NOT NULL DEFAULT 0
        CHECK (discount_pct BETWEEN 0 AND 100)
);
```

Rules:

- Quantity must be a positive integer.
- Unit price must be non-negative.
- Discount must lie between 0 and 100.
- If discount is omitted, default to 0.

**No three separate triggers are needed** to enforce these. The DBMS enforces each constraint automatically on write.

### CHECK Can Reference Multiple Columns **in the Same Row**

```sql
CREATE TABLE booking_slots (
    slot_id INTEGER PRIMARY KEY,
    starts_at TIMESTAMP NOT NULL,
    ends_at TIMESTAMP NOT NULL,
    CHECK (ends_at > starts_at)
);
```

The condition `ends_at > starts_at` compares two columns of **the same row**, making it a great fit for CHECK.

Another single-row example:

```sql
CHECK (
    status <> 'PAID'
    OR confirmed_at IS NOT NULL
)
```

Meaning: if an order's status is PAID, `confirmed_at` must be present. Pair with `status NOT NULL` and a status-domain constraint so NULL or invalid statuses don't slip through.

## 8. CHECK and Three-Valued Logic: UNKNOWN Is Not FALSE

SQL uses `TRUE`, `FALSE`, and `UNKNOWN` (from `NULL`).

In most DBMSs, including PostgreSQL, `CHECK` rejects a row only when the expression evaluates to **FALSE**; if it evaluates to **TRUE or UNKNOWN**, it passes.

Example:

```sql
CREATE TABLE samples (
    quantity INTEGER CHECK (quantity > 0)
);
```

The command:

```sql
INSERT INTO samples (quantity) VALUES (NULL);
```

succeeds because `NULL > 0` is UNKNOWN, **not FALSE**.

When quantity is mandatory:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Therefore, "greater than 0" and "required" should be expressed as **`CHECK` + `NOT NULL`**.

### Missing ELSE or Nullable Columns Can Yield UNKNOWN

For example:

```sql
CHECK (status IN ('DRAFT', 'PAID'))
```

if `status IS NULL`, the expression evaluates to UNKNOWN. Declare:

```sql
status TEXT NOT NULL DEFAULT 'DRAFT'
    CHECK (status IN ('DRAFT', 'PAID'))
```

Never write a status-checking trigger before understanding CHECK's NULL semantics.

## 9. CHECK Is Not a Tool for Querying Other Tables

Consider a requirement that sounds close to CHECK:

> "When creating an order line, `unit_price` must equal the product's current price in `products`."

This rule **references data in another row/table**. In PostgreSQL, CHECK is designed for conditions on **the current row** and does not support subqueries querying other tables directly inside CHECK expressions.

This is invalid in PostgreSQL:

```sql
-- Invalid for CHECK in PostgreSQL:
CHECK (
    unit_price = (
        SELECT list_price
        FROM products
        WHERE products.product_id = order_lines.product_id
    )
)
```

Some developers hide queries inside a function called from CHECK. That is **semantically unsafe**: a row valid at insert time silently becomes invalid later when the product price changes in `products`, without the order line's CHECK re-running. PostgreSQL expects row CHECK expressions to be stable; table-reading functions inside CHECK also break dump/restore and function updates.

### Product Catalog Price vs. Locked Order Price Mean Different Things

In commerce systems, an order line's unit price should **snapshot the locked price at purchase time**, not stay equal to the **current** list price forever. When `products` changes prices later, historical orders must not change retroactively.

A clean design:

- `products.list_price`: current catalog price, with a non-negative CHECK.
- `order_lines.unit_price`: locked sale price on the line, with a non-negative CHECK.
- `order_lines.product_id`: FK ensuring the referenced product exists.
- Application/procedure locks the price when creating the order per business rules.

If the database must populate prices automatically, evaluate a procedure or trigger with clear locking/concurrency semantics—**never treat `DEFAULT` as a dynamic lookup into the products table**.

## 10. FOREIGN KEY: Existence Relationships Between Tables

A `FOREIGN KEY` constraint enforces that a value in a child table references a valid key in a parent table, subject to NULL rules.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

When executing:

```sql
INSERT INTO orders (order_id, customer_id)
VALUES (1, 9999);
```

without customer 9999, the DBMS rejects it with an FK violation.

**You do not need a trigger** like:

```text
BEFORE INSERT ON orders:
    SELECT COUNT(*) FROM customers WHERE id = NEW.customer_id;
    IF count = 0 THEN SIGNAL ERROR;
```

A manual existence-checking trigger suffers **race conditions**: one transaction checks that the parent exists, while another deletes the parent before the child insert finishes. A native FK uses the DBMS's internal locking and referential checks properly.

### FKs Protect Multiple Directions

An FK doesn't just guard `INSERT` on the child table. It also guards:

- `UPDATE` of the child table's referencing key.
- `UPDATE` of the parent table's referenced key.
- `DELETE` of a referenced parent row.

Depending on `ON DELETE` / `ON UPDATE`, the DBMS rejects the change or executes the declared action—no hand-written trigger required.

## 11. ON DELETE and ON UPDATE: Cases Where No Trigger Is Needed

Common FK actions:

| Action | General meaning | Scenario |
| --- | --- | --- |
| `NO ACTION` | Reject if the relationship is violated at the appropriate check time | Orders must not lose their referenced customer |
| `RESTRICT` | Reject the action breaking the relationship; differs in check timing from `NO ACTION` in DBMSs with deferred constraints | Disallow deleting a product currently in use |
| `CASCADE` | Propagate parent deletes/updates to matching child records | Delete line items when deleting a test order |
| `SET NULL` | Set child key to NULL when parent row is deleted/updated | Optional relationship allowing an absent parent |
| `SET DEFAULT` | Set child key to its default value when action fires | Valid only if the default references an existing parent |

Example:

```sql
FOREIGN KEY (order_id)
REFERENCES orders(order_id)
ON DELETE CASCADE
```

No `AFTER DELETE ON orders` trigger is needed to delete matching `order_lines` if **the business rule genuinely wants line items deleted with the order**.

However, never enable CASCADE merely to silence FK errors. For orders with legal retention obligations, **cascading deletes can violate audit and compliance rules**. Prefer `RESTRICT`, soft deletes, or archiving workflows.

### SET NULL Must Be Compatible with NOT NULL

If `customer_id` is `NOT NULL`, `ON DELETE SET NULL` is incompatible: when the action executes, it fails with a NOT NULL error. Design relationship nullability before picking the FK action.

### SET DEFAULT Must Still Reference a Valid Parent

If `customer_id DEFAULT 0` is set while `customers` has no customer 0, `SET DEFAULT` still fails the FK check. Defaults do not exempt a column from foreign key validation.

## 12. FOREIGN KEYs Can Span Multiple Columns

A multi-tenant system may allow identical product codes across different tenants. Checking `product_id` alone might not prevent cross-tenant references.

Structural example:

```sql
CREATE TABLE tenant_products (
    tenant_id INTEGER NOT NULL,
    product_code TEXT NOT NULL,
    product_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, product_code)
);

CREATE TABLE tenant_order_lines (
    line_id BIGINT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    product_code TEXT NOT NULL,
    FOREIGN KEY (tenant_id, product_code)
        REFERENCES tenant_products(tenant_id, product_code)
);
```

The composite FK ensures the **`(tenant_id, product_code)` pair** in the child table exists in the parent table. No trigger is needed to check tenant alignment manually.

**Column order in the FK list matters:** `FOREIGN KEY (tenant_id, product_code) REFERENCES ... (tenant_id, product_code)` matches positionally. Swapping child column order when types are compatible risks silent business-key mismatches.

### Composite FKs and NULLs

With PostgreSQL's default `MATCH SIMPLE`, a composite FK skips the referential check if **any column** in the tuple is NULL. If full references are mandatory, declare `NOT NULL` on all participating columns, or consider `MATCH FULL` when an all-NULL or all-non-NULL policy is desired and supported.

## 13. FOREIGN KEYs Require a Unique Key on the Parent Table

An FK cannot point arbitrarily to non-unique columns in the parent table. The target must be a valid key per DBMS rules, usually `PRIMARY KEY` or `UNIQUE`.

Example:

```sql
CREATE TABLE product_catalog (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE order_products (
    order_id BIGINT NOT NULL,
    sku TEXT NOT NULL,
    FOREIGN KEY (sku) REFERENCES product_catalog(sku)
);
```

If `sku` were not unique, "which parent row" is referenced would be ambiguous; hence a unique key is required.

Also verify data-type compatibility, collations, and comparison rules between child and parent columns; requirements vary across DBMSs.

### An FK Does Not Automatically Create an Index on the Child Table

The parent table has an index from its PK/UNIQUE. However, **PostgreSQL does not automatically create an index on referencing columns in the child table simply because an FK was declared**.

For large tables, consider:

```sql
CREATE INDEX ix_order_lines_order_id
ON order_lines(order_id);
```

if workloads frequently look up lines by order, join on `order_id`, or delete/update parent keys. Indexes add write and storage overhead, so base indexing decisions on real workloads rather than blindly indexing every FK everywhere.

## 14. UNIQUE and NOT NULL Also Frequently Replace Triggers

Even though this lesson's title names `DEFAULT`, `CHECK`, and `FOREIGN KEY`, evaluating triggers also involves:

- `NOT NULL`: column must hold a value.
- `PRIMARY KEY`: unique, non-NULL identifier.
- `UNIQUE`: disallows duplicates across specified columns, with engine-specific NULL rules.
- `EXCLUDE` or specialized constraints in supporting engines: e.g., preventing overlapping time intervals.

Business example ("each product has a unique SKU"):

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE
);
```

Do not write a trigger:

```text
BEFORE INSERT:
    IF EXISTS (SELECT 1 FROM products WHERE sku = NEW.sku)
    THEN error
```

Two sessions can both observe the SKU missing and both insert. `UNIQUE` enforces uniqueness safely under concurrency via the DBMS.

### Unique and NULL

Most DBMSs allow multiple `NULL` rows in a `UNIQUE` column by default, though rules vary by engine and version. If SKU is required, combine `NOT NULL UNIQUE`. Never assume "`UNIQUE` implies `NOT NULL`."

### Enum-Style Value Domains

When the status list is small and fixed:

```sql
CHECK (status IN ('DRAFT', 'CONFIRMED', 'PAID', 'CANCELLED'))
```

is simple. When statuses are **managed reference data** with descriptions, active flags, or additions that shouldn't require DDL migrations, use a **status lookup table + FOREIGN KEY**. Triggers do not become better merely because the list of statuses grows longer.

## 15. Generated/Computed Columns: When Values Depend on the Same Row

Suppose line total is:

\[
\text{line\_total}
=\text{quantity}\times\text{unit\_price}\times(1-\text{discount\_pct}/100)
\]

An option cleaner than a trigger is a **generated column**:

```sql
-- PostgreSQL supports STORED generated columns.
line_total NUMERIC(16,2)
    GENERATED ALWAYS AS (
        quantity * unit_price * (1 - discount_pct / 100)
    ) STORED
```

Advantages:

- Computed automatically from the declared formula without repeating it across INSERT/UPDATE paths.
- Prevents bugs where the app updates `quantity` and forgets to update `line_total`.
- Schema metadata documents the relationship between columns.

Limitations:

- Expression rules and generated column kinds differ by DBMS and version.
- In PostgreSQL, generated expressions have constraints including immutability requirements and no subqueries referencing other tables.
- Same-row definitions cannot compute "order total = sum of all order lines," because that is a **multi-row** aggregation.

### DEFAULT Differs from Generated Columns

`DEFAULT` sets a value only when omitted on INSERT. A generated column is always recomputed from its expression whenever the row changes per DBMS rules, and normally **disallows users from writing an arbitrary value directly into that column**.

Never write a trigger to mirror a computed formula when your DBMS provides suitable generated/computed columns and no special requirement dictates otherwise.

## 16. PostgreSQL Hands-On: Building a Schema Without Triggers

This section builds a small sales schema where core rules are protected **without any custom triggers**.

Environment: modern PostgreSQL supporting identity and stored generated columns. Run only in a learning database; these DDL/DML commands are not for production data.

### 16.1. Creating the Schema and Customers Table

```sql
CREATE SCHEMA sql357;

CREATE TABLE sql357.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    CONSTRAINT uq_sql357_customers_email UNIQUE (email)
);
```

Rules:

- `PRIMARY KEY` for ID.
- `NOT NULL` for name and email.
- `UNIQUE` for email.

This checks duplicate **email strings per database comparison rules**, without automatically normalizing whitespace, Unicode, or case. To treat `A@example.invalid` and `a@example.invalid` as identical, design appropriate normalization/collation/expression indexing rather than assuming `UNIQUE(TEXT)` handles it automatically.

### 16.2. Creating the Products Table

```sql
CREATE TABLE sql357.products (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    list_price NUMERIC(12,2) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT uq_sql357_products_sku UNIQUE (sku),
    CONSTRAINT ck_sql357_products_price
        CHECK (list_price >= 0)
);
```

Here:

- `active DEFAULT TRUE`: default value for new products.
- `list_price NOT NULL CHECK >= 0`: price cannot be negative or NULL.
- `sku UNIQUE`: prevents duplicate SKUs.

No trigger is needed to check `list_price` or SKU uniqueness.

### 16.3. Creating the Orders Table

```sql
CREATE TABLE sql357.orders (
    order_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    confirmed_at TIMESTAMPTZ,

    CONSTRAINT fk_sql357_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES sql357.customers(customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_sql357_orders_status
        CHECK (status IN (
            'DRAFT', 'CONFIRMED', 'PAID', 'CANCELLED'
        )),

    CONSTRAINT ck_sql357_orders_paid_confirmed
        CHECK (status <> 'PAID' OR confirmed_at IS NOT NULL),

    CONSTRAINT ck_sql357_orders_dates
        CHECK (
            confirmed_at IS NULL
            OR confirmed_at >= created_at
        )
);
```

All these rules are declarative:

| Rule | Feature |
| --- | --- |
| Generate ID if omitted | `GENERATED BY DEFAULT AS IDENTITY` |
| Set creation time if column omitted | `DEFAULT CURRENT_TIMESTAMP` |
| Default status DRAFT | `DEFAULT 'DRAFT'` |
| Status cannot be NULL | `NOT NULL` |
| Status in allowed set | `CHECK status IN (...)` |
| PAID orders require confirmation timestamp | `CHECK (status <> 'PAID' OR confirmed_at IS NOT NULL)` |
| Confirmation time not before creation time | `CHECK (confirmed_at IS NULL OR confirmed_at >= created_at)` |
| Referenced customer must exist | `FOREIGN KEY` |
| Prevent deleting customer with orders | `ON DELETE RESTRICT` |

What is **not** protected yet: which sequence of states the order **transitioned through**. A current row with `status = 'PAID'` and valid `confirmed_at` doesn't tell us whether its previous state was `DRAFT` or `CONFIRMED`. Later sections show when triggers/procedures are needed for that.

### 16.4. Creating the Order Lines Table

```sql
CREATE TABLE sql357.order_lines (
    order_line_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price NUMERIC(12,2) NOT NULL,
    discount_pct NUMERIC(5,2) NOT NULL DEFAULT 0,
    line_total NUMERIC(16,2)
        GENERATED ALWAYS AS (
            quantity * unit_price * (1 - discount_pct / 100)
        ) STORED,

    CONSTRAINT ck_sql357_lines_quantity
        CHECK (quantity > 0),

    CONSTRAINT ck_sql357_lines_price
        CHECK (unit_price >= 0),

    CONSTRAINT ck_sql357_lines_discount
        CHECK (discount_pct BETWEEN 0 AND 100),

    CONSTRAINT fk_sql357_lines_order
        FOREIGN KEY (order_id)
        REFERENCES sql357.orders(order_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_sql357_lines_product
        FOREIGN KEY (product_id)
        REFERENCES sql357.products(product_id)
        ON DELETE RESTRICT
);
```

Enforced automatically:

- Quantity defaults to 1, and must be positive.
- Discount defaults to 0, and cannot be negative or exceed 100.
- Unit price is non-negative.
- Line total is computed from three columns in the same row.
- Every line must belong to an existing order and reference an existing product.
- Deleting an order in the lab deletes its lines; products are protected against deletion while referenced.

**This is an illustrative choice**: in real production systems, `ON DELETE CASCADE` on sales records may violate retention rules; choose deletion policies to match business compliance.

### 16.5. Child Indexes for Frequently Used FKs

```sql
CREATE INDEX ix_sql357_orders_customer
ON sql357.orders(customer_id);

CREATE INDEX ix_sql357_lines_order
ON sql357.order_lines(order_id);

CREATE INDEX ix_sql357_lines_product
ON sql357.order_lines(product_id);
```

Indexes are not strictly required for an FK to be valid. They aid JOINs, child lookups, and parent key delete/update checks depending on table size and workload. On small lab tables, the planner may still choose sequential scans.

## 17. Inserting Valid Data: Observing DEFAULT and CHECK

### 17.1. Customers and Products

```sql
INSERT INTO sql357.customers
    (customer_id, full_name, email)
VALUES
    (1, 'An', 'an@example.invalid'),
    (2, 'Binh', 'binh@example.invalid');

INSERT INTO sql357.products
    (product_id, sku, product_name, list_price)
VALUES
    (101, 'BOOK-SQL', 'SQL Book', 120000.00),
    (102, 'NOTE-A5', 'Notebook', 50000.00);
```

Omitting `active` sets it to `TRUE`.

```sql
SELECT product_id, sku, active
FROM sql357.products
ORDER BY product_id;
```

Expected output: both products have `active = true`.

### 17.2. Creating an Order Without status or created_at

```sql
INSERT INTO sql357.orders
    (order_id, customer_id)
VALUES
    (5001, 1)
RETURNING order_id, customer_id, created_at, status;
```

Result:

- `order_id = 5001`.
- `customer_id = 1`.
- `created_at` set by database.
- `status = 'DRAFT'`.

Because we used `GENERATED BY DEFAULT AS IDENTITY`, the lab lets us pass ID 5001 explicitly for convenience. In real apps, omit the ID column and capture the database-generated ID with `RETURNING` to use on child lines.

### 17.3. Creating Order Lines Using Default Discount

```sql
INSERT INTO sql357.order_lines
    (order_line_id, order_id, product_id, quantity, unit_price)
VALUES
    (1, 5001, 101, 2, 120000.00),
    (2, 5001, 102, 1,  50000.00);

SELECT
    order_line_id,
    order_id,
    product_id,
    quantity,
    unit_price,
    discount_pct,
    line_total
FROM sql357.order_lines
ORDER BY order_line_id;
```

Result:

| order_line_id | quantity | unit_price | discount_pct | line_total |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 120000.00 | 0.00 | 240000.00 |
| 2 | 1 | 50000.00 | 0.00 | 50000.00 |

Combined total is **290000.00**, excluding shipping/taxes if applicable.

### 17.4. Updating the Same Row: Generated Column Auto-Updates

```sql
UPDATE sql357.order_lines
SET discount_pct = 10
WHERE order_line_id = 1
RETURNING
    order_line_id,
    quantity,
    unit_price,
    discount_pct,
    line_total;
```

Line 1 gets `line_total = 216000.00` because:

\[
2 \times 120000 \times (1 - 10/100) = 216000
\]

No `AFTER UPDATE` trigger is needed to recompute `line_total`. Combined total is now **266000.00**.

Note: `line_total` is a generated column, so never attempt to `INSERT` or `UPDATE` an explicit value into it directly. DBMS rules for generated columns differ.

## 18. Testing CHECK Errors: Invalid Data Is Rejected

Run **each statement separately** in PostgreSQL, as these intentionally fail.

### 18.1. Negative Quantity

```sql
-- Expected CHECK error ck_sql357_lines_quantity.
INSERT INTO sql357.order_lines
    (order_id, product_id, quantity, unit_price)
VALUES
    (5001, 101, -1, 100000.00);
```

DBMS rejects it because `quantity > 0` is FALSE.

### 18.2. Discount Over 100

```sql
-- Expected CHECK error ck_sql357_lines_discount.
INSERT INTO sql357.order_lines
    (order_id, product_id, quantity, unit_price, discount_pct)
VALUES
    (5001, 101, 1, 100000.00, 120);
```

No trigger is needed to recompute and reject invalid discounts; `CHECK` handles it directly.

### 18.3. Negative Price

```sql
-- Expected CHECK error ck_sql357_products_price.
INSERT INTO sql357.products
    (product_id, sku, product_name, list_price)
VALUES
    (103, 'INVALID', 'Bad product', -5);
```

### 18.4. Status Outside Allowed List

```sql
-- Expected CHECK error ck_sql357_orders_status.
INSERT INTO sql357.orders
    (order_id, customer_id, status)
VALUES
    (5002, 1, 'UNKNOWN');
```

### 18.5. PAID Order Missing confirmed_at

```sql
-- Expected CHECK error ck_sql357_orders_paid_confirmed.
UPDATE sql357.orders
SET status = 'PAID'
WHERE order_id = 5001;
```

This demonstrates a constraint **between two columns in the same row**. To allow it:

```sql
UPDATE sql357.orders
SET
    status = 'PAID',
    confirmed_at = CURRENT_TIMESTAMP
WHERE order_id = 5001;
```

The second UPDATE satisfies CHECK as long as confirmation time is not earlier than creation time.

**Note:** CHECK inspects **the row's final state at statement end** without knowing which prior status it transitioned from. To strictly enforce `DRAFT -> CONFIRMED -> PAID`, a single-row CHECK alone is insufficient.

## 19. Testing FOREIGN KEY Errors: No Existence-Checking Triggers Needed

### 19.1. Non-Existent Customer

```sql
-- Expected FOREIGN KEY error fk_sql357_orders_customer.
INSERT INTO sql357.orders
    (order_id, customer_id)
VALUES
    (5003, 9999);
```

Customer 9999 does not exist, so `INSERT` is rejected.

### 19.2. Non-Existent Product

```sql
-- Expected FOREIGN KEY error fk_sql357_lines_product.
INSERT INTO sql357.order_lines
    (order_id, product_id, quantity, unit_price)
VALUES
    (5001, 9999, 1, 10000.00);
```

### 19.3. Cannot Delete Customer with Orders

```sql
-- Expected FK error because customer 1 is still referenced by orders.
DELETE FROM sql357.customers
WHERE customer_id = 1;
```

### 19.4. CASCADE Without Hand-Written Triggers

In the lab, if you run:

```sql
-- ONLY when cleaning up order 5001 in a test environment:
-- DELETE FROM sql357.orders WHERE order_id = 5001;
```

then via FK `ON DELETE CASCADE`, that order's `order_lines` are deleted automatically—no trigger looping over child rows required. The line is **commented out to avoid destroying data used in subsequent exercises**.

## 20. Testing UNIQUE and NOT NULL Errors

### 20.1. Duplicate Email

```sql
-- Expected UNIQUE error uq_sql357_customers_email.
INSERT INTO sql357.customers
    (customer_id, full_name, email)
VALUES
    (3, 'Cuong', 'an@example.invalid');
```

### 20.2. Passing NULL to a Column with DEFAULT + NOT NULL

```sql
-- Expected NOT NULL error: DEFAULT does not replace an explicit NULL.
INSERT INTO sql357.orders
    (order_id, customer_id, status)
VALUES
    (5004, 1, NULL);
```

Default `'DRAFT'` only applies when the column is omitted or `DEFAULT` is passed, never overriding an explicit `NULL`.

### 20.3. UPDATEs Are Also Protected by Constraints

```sql
-- Expected CHECK error; constraints apply on UPDATE too, not just INSERT.
UPDATE sql357.products
SET list_price = -100
WHERE product_id = 101;
```

Constraints protect **UPDATE** as well as creation.

In PostgreSQL, CHECK/FK/UNIQUE/NOT NULL violations carry specific SQLSTATE codes, allowing applications to classify errors cleanly without parsing message strings. When testing error statements inside an explicit `BEGIN` transaction, run `ROLLBACK` once the transaction enters an aborted state.

## 21. Transactions and Concurrency: Why Constraints Beat Manual Checks

A trigger simulating an FK might:

1. `SELECT` the parent table to see if the key exists.
2. If found, allow inserting into the child table.

Yet concurrently, another transaction may be deleting that parent row. Without proper locking and isolation across both trigger and app, a pre-check cannot prevent broken references under every concurrent interleaving.

DBMS FKs integrate referential checks with internal locking and transactional mechanics. The same holds for unique indexes: two sessions inserting the same key concurrently are serialized/rejected cleanly, unlike a naive existence check.

### Race Condition Example When Manually Checking SKU

```text
Session A                     Session B
---------                     ---------
SELECT sku='X' -> not found
                              SELECT sku='X' -> not found
INSERT sku='X'                INSERT sku='X'
             \                 /
              \               /
               UNIQUE constraint
               enforces uniqueness
```

Without `UNIQUE`, both sessions think "we checked" and write duplicates. A trigger checking `EXISTS` does not eliminate the race without proper locking.

**Never remove DB constraints after adding application or trigger checks.** Early checks improve UX messages; constraints remain the final barrier across all write paths and concurrent transactions.

## 22. CHECK and FK Differ in Check Timing

In PostgreSQL:

- Standard `CHECK` and `NOT NULL` are checked during the write operation and **are not deferrable** in PostgreSQL.
- `FOREIGN KEY` can be declared `DEFERRABLE` to postpone checking within a transaction per DBMS rules.
- `UNIQUE` and `PRIMARY KEY` also have deferrable variants in PostgreSQL.
- `RESTRICT` lacks `NO ACTION`'s deferral behavior when deferred checking is needed.

Conceptual example:

```sql
CREATE TABLE parent_demo (
    id INTEGER PRIMARY KEY
);

CREATE TABLE child_demo (
    id INTEGER PRIMARY KEY,
    parent_id INTEGER,
    CONSTRAINT fk_child_parent
        FOREIGN KEY (parent_id)
        REFERENCES parent_demo(id)
        DEFERRABLE INITIALLY DEFERRED
);
```

In an appropriate transaction, you can insert child first and parent second so the relationship is valid by the deferred check point. This illustrates **constraint check timing**, not a reason to replace FKs with triggers.

Some DBMSs do not support deferred FKs with identical syntax or semantics. Never copy this statement verbatim to MySQL or SQL Server assuming it works the same way.

## 23. When Are Triggers Actually Valuable?

Three major problem categories often warrant considering triggers.

### 23.1. Needing Both **Before and After** State

Examples:

- Allowing only `DRAFT -> CONFIRMED -> PAID`.
- Disallowing reverting `PAID` back to `DRAFT`.
- Disallowing editing `unit_price` on an already-locked line.
- Prohibiting changing business keys once in use.

CHECK only inspects **the current row**, lacking `OLD.status` to compare against `NEW.status`. A `BEFORE UPDATE` trigger can enforce transitions, or an application/procedure can manage state transitions explicitly.

### 23.2. Recording Change History

For example, storing:

| entity_id | old_status | new_status | changed_at |
| --- | --- | --- | --- |
| 5001 | DRAFT | CONFIRMED | ... |
| 5001 | CONFIRMED | PAID | ... |

`DEFAULT` cannot record state-transition events. An `AFTER UPDATE` trigger or dedicated CDC/auditing system fits, with clear transaction and privilege design.

### 23.3. Event-Driven Updates Across Multiple Tables or Rows

For instance, maintaining a summary table when lines are added/removed, or synchronizing related state inside the same database. Triggers can work **when this must stay tightly coupled to the source write transaction**.

However, weigh carefully:

- Would a view or materialized view satisfy the read need?
- Must summary data be synchronously consistent immediately?
- How many times will the trigger fire if a statement updates 10,000 rows?
- Are INSERT, UPDATE, and DELETE branches all handled?
- Are there deadlock, recursion, or double-counting risks?
- Can a set-based stored procedure handle it more efficiently?

**Do not treat triggers as a hammer for every complex business workflow**, especially non-rollbackable external side effects like emails or API calls.

## 24. Reasonable Trigger Example: Preventing Backward Status Transitions

In PostgreSQL, building on our lab tables, a trigger can enforce a **state transition** rule that single-row CHECKs cannot express.

Simple business rules:

- `DRAFT -> CONFIRMED` is valid.
- `CONFIRMED -> PAID` is valid.
- Transitioning from any status to `CANCELLED` is allowed only if not yet PAID.
- Cannot revert status from `PAID` or `CANCELLED` to an earlier status.
- Assigning the same status to itself is not a state transition.

Create function:

```sql
CREATE OR REPLACE FUNCTION sql357.guard_order_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status IS NOT DISTINCT FROM OLD.status THEN
        RETURN NEW;
    END IF;

    IF OLD.status = 'DRAFT'
       AND NEW.status IN ('CONFIRMED', 'CANCELLED') THEN
        RETURN NEW;
    END IF;

    IF OLD.status = 'CONFIRMED'
       AND NEW.status IN ('PAID', 'CANCELLED') THEN
        RETURN NEW;
    END IF;

    RAISE EXCEPTION USING
        ERRCODE = '23514',
        MESSAGE = 'Invalid order status transition',
        DETAIL = format(
            'order_id=%s: %s -> %s',
            OLD.order_id, OLD.status, NEW.status
        );
END;
$$;
```

Attach trigger:

```sql
CREATE TRIGGER trg_sql357_order_status
BEFORE UPDATE OF status ON sql357.orders
FOR EACH ROW
EXECUTE FUNCTION sql357.guard_order_status();
```

Now:

```sql
-- While order 5001 is DRAFT:
UPDATE sql357.orders
SET status = 'CONFIRMED',
    confirmed_at = CURRENT_TIMESTAMP
WHERE order_id = 5001;
```

is valid.

Next:

```sql
UPDATE sql357.orders
SET status = 'PAID'
WHERE order_id = 5001;
```

is valid **provided** `confirmed_at` is already populated and not earlier than `created_at`; CHECK constraints still apply.

However:

```sql
-- Expected trigger error:
UPDATE sql357.orders
SET status = 'DRAFT'
WHERE order_id = 5001;
```

is rejected. A plain CHECK constraint does not know the old status was PAID to enforce this.

### Why Keep DEFAULT, CHECK, and FK Alongside the Trigger?

This trigger only governs **transitions on `UPDATE OF status`**. It does not replace:

- `DEFAULT 'DRAFT'` on order creation.
- `NOT NULL` and CHECK on valid status values.
- CHECK requiring confirmation timestamp for PAID.
- FK requiring the customer to exist.

This example illustrates **complementarity**, not competition: **constraints protect valid states; triggers protect transitions from old state to new state.**

### Limitations of This Example

The trigger fires only on `UPDATE OF status`. An `INSERT` could supply `status='PAID'` and a valid `confirmed_at` directly since CHECK permits it; if every order must start at `DRAFT`, add an `INSERT` rule or funnel all writes through controlled APIs/procedures. Never assume `BEFORE UPDATE OF status` covers row creation.

This is a learning example; production systems may need additional statuses, role authorization, audits, and a dedicated transition policy table.

## 25. Should You Use a Trigger to Copy Unit Price from Products?

Another requirement:

> "When inserting `order_lines` without passing `unit_price`, fetch `products.list_price` at that moment."

Standard `DEFAULT` cannot dynamically look up a row in **another table** using an ID from the same row. `CHECK` does not populate values; `FOREIGN KEY` only verifies the product exists without copying prices.

Options to evaluate:

1. **Application/procedure** reads the price, validates eligibility/discounts, and writes the `unit_price` snapshot in **the same transaction**, with clear concurrency handling.
2. **BEFORE INSERT trigger** fetches the product price if strictly required at the database layer across all write paths; handle missing/deleted products, price updates, privileges, locks, and testing.
3. **Never storing snapshot price** and always joining current price — usually **unsuitable** when historical order prices must remain fixed.

When multiple sales channels, promotions, regional pricing, and taxes exist, pricing logic grows complex; avoid stuffing all of it into a trigger merely to avoid calling a procedure.

**Conclusion:** this problem **cannot be solved by simple DEFAULT**, yet a trigger is **not automatically the best choice either**.

## 26. Multi-Row Data Checks: Do Not Fake Them with CHECK

Example rule:

> "No two room bookings may overlap in time for the same room."

This condition spans **multiple rows**, not two columns of a single row. A CHECK like:

```sql
CHECK (ends_at > starts_at)
```

only ensures each individual interval is valid—**it cannot stop two intervals from overlapping**.

In PostgreSQL, consider an **exclusion constraint** using a range type and appropriate operators, conceptually:

```sql
-- PostgreSQL concept: requires appropriate data types, extensions,
-- and range design before production use.
EXCLUDE USING gist (
    room_id WITH =,
    during WITH &&
)
```

This enforces non-overlapping intervals cleanly without a race-prone manual `SELECT EXISTS` trigger. It is a specialized feature with no universal syntax across all DBMSs.

If your DBMS lacks an equivalent constraint, triggers/procedures may be needed, provided **concurrency and isolation** are properly controlled. A trigger running "SELECT for overlaps then INSERT" **does not guarantee correctness** when two transactions run simultaneously.

## 27. Triggers and Multi-Row Aggregated Data

Example: "`orders.total_amount` must equal the sum of `order_lines.line_total`."

A CHECK on `orders` cannot directly run:

```sql
-- NOT suitable as a single-row CHECK:
CHECK (orders.total_amount = (
    SELECT SUM(line_total)
    FROM order_lines
    WHERE order_id = orders.order_id
))
```

If you want to store a materialized total, strategies include:

- **Do not store the total:** compute `SUM(line_total) GROUP BY order_id` on demand.
- **View:** expose the computed total without duplicating data.
- **Materialized view / summary table:** tolerate refresh lag with a clear schedule.
- **Transactional procedure:** every detail edit updates the order total under an explicit locking strategy.
- **Trigger:** keep total synchronized on detail insert/update/delete, handling multi-row statements, all DML branches, and race conditions.

Common bugs when maintaining aggregates via triggers:

1. Handling only `INSERT`, forgetting `UPDATE quantity` and `DELETE`.
2. Applying wrong deltas during `UPDATE`.
3. Deadlocks from locking headers and lines in inconsistent orders.
4. Per-row trigger overhead blowing up on bulk imports.
5. Double-counting because application code also updates the total.
6. Failing to validate at transaction end across sequential edits.

**Some multi-row invariants even require end-of-transaction validation** rather than holding at every intermediate step. Constraint, procedure, and trigger designs must reflect that timing.

## 28. Triggers Should Not Perform Hard-to-Rollback External Work

Side effects such as:

- Sending order confirmation emails.
- Calling HTTP APIs.
- Sending push notifications.
- Writing files outside the DB.
- Charging payment providers.

should generally not happen directly inside triggers when they cannot roll back with the database transaction. What can happen:

```text
UPDATE orders SET status='PAID'
      |
      v
Trigger sends "payment received" email
      |
      v
DB transaction later executes ROLLBACK
      |
      v
Email was sent yet database says NOT PAID
```

A much safer pattern is the **transactional outbox**:

1. Within the same transaction, write the business change and an event record to an **outbox table**.
2. Once committed, an external worker reads committed events.
3. The worker sends emails/API calls with **retries and idempotency**.
4. Track delivery status, avoiding duplicates if the worker crashes and retries.

Triggers can write to the outbox if DB-layer capture is required, which **never means the trigger should call external systems directly**.

## 29. Performance and Observability

### 29.1. Per-Row vs. Per-Statement Trigger Cost

Some DBMSs offer both **row-level** and **statement-level** triggers. When updating 100,000 rows:

- A per-row trigger can execute 100,000 times.
- A per-statement trigger can process the set in one invocation, depending on how the DBMS exposes old/new sets.
- Triggers querying additional tables add significant I/O and locks beyond the original SQL.

PostgreSQL example:

```sql
UPDATE sql357.products
SET active = FALSE
WHERE product_id IN (101, 102);
```

If a `BEFORE UPDATE FOR EACH ROW` trigger exists, it fires once per updated row. If the rule is simply "`active` cannot be NULL," `NOT NULL DEFAULT TRUE` is simpler and adds zero procedural code.

### 29.2. Constraints Also Have Costs

- `CHECK` evaluates expressions on relevant writes.
- `UNIQUE` maintains an index.
- `FOREIGN KEY` performs referential lookups and may lock/read indexes.
- `ON DELETE CASCADE` can modify many rows.

Thus, you cannot assert "constraints are always faster than triggers" as an absolute number. Still, when the DBMS provides a built-in primitive for the rule, constraints are usually **clearer, less bug-prone, and easier to optimize and observe** than equivalent manual trigger logic.

### 29.3. Metadata and Error Messages

Named constraints let logs and tests pinpoint exact violations:

- `ck_sql357_lines_quantity`.
- `fk_sql357_orders_customer`.
- `uq_sql357_products_sku`.

In PostgreSQL, standard SQLSTATEs include:

| Violation | SQLSTATE |
| --- | --- |
| `NOT NULL` | `23502` |
| `FOREIGN KEY` | `23503` |
| `UNIQUE` | `23505` |
| `CHECK` | `23514` |

Applications can map errors to stable business messages. **Never parse raw error message text**, which can change across versions and locales.

If you merely want friendlier user messages, **you do not need to replace constraints with triggers**. The application layer can inspect SQLSTATE and constraint names to generate appropriate messages.

## 30. Schema Evolution and Adding Constraints to Existing Data

If a table already contains invalid legacy rows, adding a constraint fails because old rows violate it. Never skip data cleanup and substitute a trigger just to "get the deployment through."

A safe migration process:

1. Confirm the exact rule and inspect existing data.
2. Identify violating rows before adding the constraint.
3. Clean up data or document business exceptions.
4. Add the constraint using the DBMS mechanism.
5. Validate existing data.
6. Monitor new write errors and update applications if needed.
7. Remove legacy triggers only after confirming no secondary logic is lost.

### PostgreSQL: NOT VALID for CHECK/FK in Migrations

Example on our practice table:

```sql
-- Illustrates adding a new condition:
ALTER TABLE sql357.products
ADD CONSTRAINT ck_sql357_products_price_upper
CHECK (list_price <= 1000000000)
NOT VALID;
```

In PostgreSQL, `NOT VALID` lets you add CHECK or FK constraints **without immediately scanning all existing rows**, while the new constraint still enforces validity on **newly inserted or updated rows**.

After cleaning legacy rows:

```sql
ALTER TABLE sql357.products
VALIDATE CONSTRAINT ck_sql357_products_price_upper;
```

Do not think `NOT VALID` means the constraint is "inactive": it only **defers validating historical rows**, while still protecting new writes.

**Note:** `NOT VALID` does not apply arbitrarily to every constraint type, and syntax differs by DBMS. PostgreSQL supports it for CHECK/FK under specific conditions; never copy it blindly onto `NOT NULL` or `UNIQUE`.

## 31. ALTER DEFAULT and ALTER CHECK Do Not Retroactively Fix Old Data

Example:

```sql
ALTER TABLE sql357.products
ALTER COLUMN active SET DEFAULT FALSE;
```

Changing DEFAULT applies to **future inserts omitting the column**; it does not update existing `active=TRUE` rows.

Similarly, adding:

```sql
ALTER TABLE sql357.products
ADD CONSTRAINT ck_sql357_products_nonnegative
CHECK (list_price >= 0);
```

on a populated table normally scans existing rows unless using migration paths like `NOT VALID`. Because our lab table already has a non-negative price constraint, this second statement is illustrative only and unnecessary to run.

When business rules evolve, changing `DEFAULT`, adding `CHECK`, and **migrating legacy rows** are three distinct tasks.

## 32. Constraint Naming Discipline and Clear Structure

Name constraints explicitly:

```sql
CONSTRAINT ck_order_lines_quantity CHECK (quantity > 0),
CONSTRAINT fk_order_lines_order
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
CONSTRAINT uq_products_sku UNIQUE (sku)
```

Benefits:

- Easy to identify violation sources in logs.
- Migrations have stable names for `DROP CONSTRAINT` or replacement.
- Schema reviews immediately see which rules protect the table.
- Unit/integration tests can assert exact constraint names.
- Easy to distinguish multiple FKs pointing to the same table.

Respect DBMS identifier length limits and casing rules. Never embed sensitive information in names or rely solely on auto-generated names that shift across schema rebuilds.

### Querying PostgreSQL Metadata

Example:

```sql
SELECT
    conname,
    contype,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'sql357.orders'::regclass
ORDER BY conname;
```

In PostgreSQL, `contype` encodes PK/UNIQUE/FK/CHECK and other constraint types. Querying catalog metadata verifies what constraints are actually active in the database rather than guessing from application code.

Default/generated column expressions can likewise be inspected via DBMS introspection tools or `information_schema` depending on the engine.

## 33. MySQL/MariaDB: Watch Versions and Storage Engines

MySQL/MariaDB support DEFAULT, CHECK, and FK with important historical differences.

### DEFAULT

```sql
-- MySQL/MariaDB illustration:
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
);
```

`AUTO_INCREMENT` handles ID generation; no `MAX(id)+1` trigger is needed.

### CHECK

```sql
-- Syntax on modern versions that enforce CHECK:
CREATE TABLE items (
    item_id BIGINT PRIMARY KEY,
    quantity INT NOT NULL,
    CONSTRAINT chk_items_quantity CHECK (quantity > 0)
);
```

**Very important:** older **MySQL versions** parsed `CHECK` syntax yet **ignored enforcement**; MySQL began enforcing `CHECK` in version **8.0.16**. For MariaDB, verify behavior on your exact version. Never see `CHECK` in DDL and assume data is protected without verifying engine enforcement.

### FOREIGN KEY

In MySQL, FK enforcement depends on the storage engine (typically **InnoDB**) and matching index/data-type requirements. Avoid non-FK engines or disabling FK checks.

Details of `NO ACTION`, `RESTRICT`, and deferred checking also differ from PostgreSQL. Never assume MySQL has PostgreSQL-style `DEFERRABLE INITIALLY DEFERRED`.

### Should Triggers Replace CHECK on Legacy Versions?

If an old engine lacks CHECK enforcement, triggers can serve as a workaround. Treat that strictly as a **documented compatibility decision**, with version notes, tests, and an upgrade plan—never carry legacy workarounds into modern engines as default practice.

## 34. SQL Server: DEFAULT Constraints, CHECK, FK, and Computed Columns

SQL Server supports the corresponding declarative mechanisms:

```sql
-- SQL Server illustration:
CREATE TABLE dbo.Items (
    ItemId BIGINT IDENTITY(1,1) PRIMARY KEY,
    Quantity INT NOT NULL CONSTRAINT DF_Items_Quantity DEFAULT (1),
    UnitPrice DECIMAL(12,2) NOT NULL,
    CONSTRAINT CK_Items_Quantity CHECK (Quantity > 0),
    CONSTRAINT CK_Items_UnitPrice CHECK (UnitPrice >= 0)
);
```

Specific points:

- SQL Server uses named **DEFAULT constraints**, helpful during migrations.
- `IDENTITY` generates IDs.
- **Computed columns** evaluate same-row expressions using SQL Server syntax, including `PERSISTED` options where eligible.
- `FOREIGN KEY` supports standard referential actions.
- `CHECK` follows UNKNOWN/NULL rules, so pair with `NOT NULL`.

### SQL Server Triggers Process Row Sets

SQL Server uses `inserted` and `deleted` logical tables in triggers; an `UPDATE` can affect **many rows**. Writing triggers as if only one row exists is a common bug source.

When only `Quantity > 0` is needed, CHECK is both shorter and immune to "reading one row from `inserted` and dropping the rest."

Disabling/re-enabling constraints in SQL Server can also leave constraints in **trusted vs. untrusted** states; check trust metadata during migrations and tuning rather than assuming every defined constraint has validated all historical rows.

## 35. Oracle Database: DEFAULT, CHECK, FK, and Identity

Oracle also provides:

- `DEFAULT`, plus **`DEFAULT ON NULL`** in supporting versions.
- `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY`.
- Identity columns and sequences for key generation.
- Triggers for cases needing before/after values or custom procedural logic.

Conceptual Oracle example:

```sql
CREATE TABLE items (
    item_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    quantity NUMBER DEFAULT 1 NOT NULL,
    unit_price NUMBER(12,2) NOT NULL,
    CONSTRAINT ck_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_items_price CHECK (unit_price >= 0)
);
```

**Do not equate Oracle's `DEFAULT ON NULL` with PostgreSQL's standard `DEFAULT`.** This is a classic example of why "does passing NULL apply the default?" must be verified against the exact DBMS and DDL.

Oracle also has distinct rules for empty strings vs. NULLs and deferrable constraints; verify them whenever statuses, SKUs, or IDs use string types.

## 36. SQLite: Constraints Exist, but FKs Must Be Enabled/Verified

SQLite supports DEFAULT, CHECK, NOT NULL, UNIQUE, and FOREIGN KEY declarations, with one crucial configuration caveat.

Example:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    CHECK (status IN ('DRAFT', 'PAID')),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

For FKs to be enforced in SQLite, you normally must enable them **per connection**:

```sql
PRAGMA foreign_keys = ON;
```

This must be run appropriately **before starting a transaction**; changing `PRAGMA foreign_keys` inside an open transaction may not take effect as expected. Applications must ensure every connection applies the setting and never silently leaves FK checking off.

SQLite triggers use different syntax from PL/pgSQL. Never write triggers to check parent–child existence when FKs support it—confirm FKs are actually enabled first.

SQLite also has specific restrictions around `ALTER TABLE`, generated columns, and DEFAULT expressions; check version compatibility when designing migrations.

## 37. Conceptual Comparison Across DBMSs

| Capability | PostgreSQL | MySQL/MariaDB | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| DEFAULT when column omitted | Yes | Yes | Yes | Yes | Yes |
| CHECK enforced | Yes | Historically version-dependent; MySQL 8.0.16+ | Yes | Yes | Yes |
| FK | Yes | Yes on supporting engines/configs, typically InnoDB | Yes | Yes | Requires `PRAGMA` enabled per connection |
| Identity / auto-increment | `IDENTITY`/sequence | `AUTO_INCREMENT` | `IDENTITY`/sequence | identity/sequence | `INTEGER PRIMARY KEY`/rowid |
| Generated / computed column | Yes, per version and kind | Yes, per version | Computed column | Virtual/computed mechanisms | Yes on supporting versions |
| Deferred FK | Yes under applicable rules | Not like PostgreSQL | Not like PostgreSQL | Yes when declared | Has deferred FKs per SQLite rules |
| Trigger OLD/NEW or equivalent | PL/pgSQL `OLD/NEW` | `OLD/NEW` per engine syntax | `inserted/deleted` | `:OLD/:NEW` | `OLD/NEW` in triggers |

Key point: **the "constraints first" design principle applies broadly**, while exact capabilities, check timing, error reporting, and alterability depend on **engine and version**.

## 38. When Is Application Validation Still Needed?

Constraints form a protective barrier, yet do not replace UI/API validation.

Examples:

- The UI warns "quantity must be greater than 0" before sending a request.
- The API validates email format per product rules prior to INSERT.
- Application logic checks whether a product can be sold to a given user.
- Services translate SQLSTATE/constraint names into clear business errors.

Benefits of multi-layered validation:

```text
UI: early, helpful feedback
  |
  v
API: authentication, authorization, business rules
  |
  v
DB: NOT NULL / DEFAULT / CHECK / UNIQUE / FOREIGN KEY
  |
  v
Data protected across all write paths
```

However, **never replace database constraints with client-side validation**. Clients can be bypassed and hit race conditions. Constraints protect policy invariants at the data source, while application validation delivers good UX and business context.

## 39. Design Checklist Before Writing a Trigger

Before creating a trigger, ask:

1. **Is this an initialization rule?** If it only fills omitted columns: use `DEFAULT`.
2. **Is the column required?** Use `NOT NULL`.
3. **Can the condition be evaluated from the current row?** Use `CHECK`.
4. **Need uniqueness?** Use `UNIQUE` or `PRIMARY KEY`.
5. **Referencing another table?** Use `FOREIGN KEY` with the right action.
6. **Value derived from same-row columns?** Check generated/computed columns.
7. **Non-overlapping intervals?** Check specialized constraints (like PostgreSQL `EXCLUDE`) before writing triggers.
8. **Need both OLD and NEW?** A state-transition trigger or procedure may fit.
9. **Need to update another table?** Triggers can work, provided multi-row writes, write paths, and locks are controlled.
10. **Need event auditing?** Weigh triggers, CDC, audit features, and retention.
11. **Are there external side effects?** Use a transactional outbox, idempotency, and workers.
12. **Concurrent transactions?** Never trust a manual `SELECT EXISTS` to guard invariants.
13. **Adding constraints to legacy data?** Plan migrations, validation, and bad-row cleanup.
14. **Need performance benchmarks?** Inspect plans and measure under representative workloads.
15. **Which DBMS and version?** Confirm CHECK/FK/DEFAULT enforcement works as expected.
16. **Need nicer error messages?** Map SQLSTATE + constraint names—don't add triggers just for error formatting.
17. **Must triggers run during bulk loads, migrations, or replication?** Verify system policies and settings.
18. **Should a post-trigger error roll back the entire transaction?** Verify transaction ownership and external side effects.

A sign of good design is that **each mechanism has one clear job**: defaults initialize values, constraints protect data invariants, and triggers handle events/transitions constraints cannot express.

## 40. Practice Exercises

Use schema `sql357` from Sections 16–20, unless a question asks for theoretical design. Run error-testing statements individually, not inside an open transaction without handling rollbacks.

### Exercise 1 — Choosing the Right Tool

Match each requirement with `DEFAULT`, `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, generated column, trigger, or application/outbox:

a. New accounts default to `active = TRUE` when omitted.

b. Quantity is required and must be greater than 0.

c. SKU codes must never duplicate.

d. `order_lines.product_id` must exist in `products`.

e. `line_total` equals the formula from `quantity`, `unit_price`, and `discount_pct` on the same row.

f. Prohibit transitioning status from `PAID` back to `DRAFT`.

g. Send an email after the confirmation transaction commits.

### Exercise 2 — DEFAULT and NULL

For column `status TEXT NOT NULL DEFAULT 'DRAFT'`, predict the outcome when:

a. Omitting the column in INSERT.

b. Passing `DEFAULT`.

c. Passing `NULL`.

Why can a trigger converting NULL into DRAFT silently alter an API contract?

### Exercise 3 — CHECK with NULL

Why can `quantity INTEGER CHECK (quantity > 0)` still accept NULL? Rewrite it to require a positive integer.

### Exercise 4 — Multi-Column Same-Row CHECK

Write a constraint for a schedule table with `starts_at, ends_at` ensuring end time is after start time. What else must be declared if both columns are required?

### Exercise 5 — PAID Status Constraint

Write a CHECK requiring `confirmed_at IS NOT NULL` when `status = 'PAID'`. Does that CHECK guarantee the order previously passed through `CONFIRMED`? Why?

### Exercise 6 — FOREIGN KEY Instead of Triggers

Design `orders.customer_id` referencing `customers.customer_id`, disallowing deleting a customer who still has orders. Why does a trigger checking existence with a plain SELECT carry concurrency risks?

### Exercise 7 — ON DELETE CASCADE

When deleting an order, which FK clause deletes its order lines automatically? Why shouldn't every invoicing system use CASCADE?

### Exercise 8 — Computed Monetary Column

With `quantity=2`, `unit_price=120000`, and `discount_pct=10`, calculate `line_total`. Explain what advantages a generated column has over a trigger updating the total column.

### Exercise 9 — Tenant-Scoped Composite FK

A system allows the same product code across tenants A and B. Sketch the PK on `products` and FK on `order_lines` to prevent referencing another tenant's product.

### Exercise 10 — CHECK Cannot Query Another Table

Why shouldn't you call a function querying `products.list_price` inside a CHECK on `order_lines.unit_price`? If orders must preserve the price at purchase time, what model makes sense?

### Exercise 11 — UNIQUE and Races

Two transactions both `SELECT` seeing an SKU absent and both INSERT. Which constraint protects properly? Why doesn't a pre-INSERT `SELECT` trigger guarantee uniqueness?

### Exercise 12 — Migration

A legacy products table contains a few negative prices. You want to add a non-negative price CHECK. Outline the steps to clean legacy data, add the constraint, and validate. In PostgreSQL, what does `NOT VALID` do?

### Exercise 13 — When Triggers Are Needed

For the rule disallowing `PAID -> DRAFT`, why is `CHECK (status IN (...))` insufficient? In a PostgreSQL trigger, which values must be compared?

### Exercise 14 — updated_at

A table has `updated_at DEFAULT CURRENT_TIMESTAMP`. A user updates row content without touching `updated_at`. Does its value auto-update in PostgreSQL? Propose two ways to ensure `updated_at` reflects modifications.

### Exercise 15 — Trigger Sending Email

Explain what happens if a trigger sends an email before the transaction containing `UPDATE status` rolls back. Propose an outbox alternative.

### Exercise 16 — PostgreSQL Testing

Using the lab schema, write SQL statements to:

a. Insert a product omitting `active` and query `active`.

b. Insert an order line with `quantity = 0` to observe CHECK.

c. Insert an order line with a non-existent `product_id` to observe FK.

d. Update `discount_pct` of line 1 to 25 and read `line_total`.

### Exercise 17 — DBMS Differences

List what to verify when porting the same constraint design to legacy MySQL, SQL Server, Oracle, and SQLite. Why can't you simply trust that `CHECK`/`FK` keywords in DDL behave identically everywhere?

### Exercise 18 — Order Total

Why isn't `orders.total_amount = SUM(order_lines.line_total)` a same-row CHECK? Give two trigger-free designs and one case where a trigger could be acceptable.

## 41. Answer Hints

**Exercise 1.** a `DEFAULT TRUE`; b `NOT NULL CHECK(quantity > 0)`; c `UNIQUE(sku)`; d `FOREIGN KEY(product_id)`; e generated/computed column; f trigger or procedure enforcing transitions; g outbox + post-commit worker/events.

**Exercise 2.** Omitting the column or passing `DEFAULT` assigns `DRAFT`. Passing `NULL` fails `NOT NULL`. A trigger silently turning NULL into the default masks callers submitting invalid input, so it must be decided explicitly in the API contract.

**Exercise 3.** `NULL > 0` evaluates to UNKNOWN, and CHECK does not treat UNKNOWN as FALSE. Use:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

**Exercise 4.**

```sql
starts_at TIMESTAMP NOT NULL,
ends_at   TIMESTAMP NOT NULL,
CHECK (ends_at > starts_at)
```

Having CHECK without NOT NULL still lets UNKNOWN pass if either timestamp is NULL.

**Exercise 5.**

```sql
CHECK (status <> 'PAID' OR confirmed_at IS NOT NULL)
```

It has no access to `OLD.status` or transition history, so it cannot guarantee the order passed through `CONFIRMED`.

**Exercise 6.**

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
ON DELETE RESTRICT
```

An FK coordinates referential integrity across concurrent writers/deleters; a manual `SELECT` trigger without proper locking suffers race conditions.

**Exercise 7.** `FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE`. However, invoices/legal records often require retention; CASCADE is a business policy decision, not a shortcut around FK errors.

**Exercise 8.** `2 × 120000 × (1 − 10/100) = 216000`. Generated columns eliminate the risk of forgetting to recompute totals when an input column changes.

**Exercise 9.**

```sql
-- Parent:
PRIMARY KEY (tenant_id, product_code)

-- Child:
FOREIGN KEY (tenant_id, product_code)
REFERENCES tenant_products(tenant_id, product_code)
```

Pair with `NOT NULL` on child key columns.

**Exercise 10.** Single-row CHECKs are not meant to validate across tables, and query-calling functions won't re-evaluate when parent prices change. Store `order_lines.unit_price` as a **locked price snapshot**, with an FK to product and a non-negative CHECK; have a procedure/application price the order at creation time.

**Exercise 11.** `UNIQUE(sku)`. Pre-checking with an unlocked SELECT lets two sessions both proceed and insert duplicates; UNIQUE is the authoritative concurrency-safe guard.

**Exercise 12.** Identify and fix negative rows first, add the constraint, validate legacy data, and update applications. In PostgreSQL, `ADD CONSTRAINT ... CHECK (...) NOT VALID` skips scanning old rows immediately while still enforcing new writes; follow up with `VALIDATE CONSTRAINT`.

**Exercise 13.** CHECK only knows whether the **post-UPDATE** status is in the allowed list; it doesn't see the prior status. Triggers compare `OLD.status` and `NEW.status` to validate the transition.

**Exercise 14.** `DEFAULT CURRENT_TIMESTAMP` does not re-run on UPDATE. Set `updated_at` in every UPDATE via API/procedures, or use a `BEFORE UPDATE` trigger if multiple uncontrolled write paths exist.

**Exercise 15.** The sent email cannot be recalled even though the database rolled back. Write to an outbox in the same transaction, and have a worker dispatch only committed events with retries and idempotency.

**Exercise 16.**

```sql
-- a: product defaults active=true when omitted.
INSERT INTO sql357.products
    (product_id, sku, product_name, list_price)
VALUES
    (104, 'PEN-01', 'Pen', 10000);
SELECT product_id, active
FROM sql357.products
WHERE product_id = 104;

-- b: expected CHECK error.
INSERT INTO sql357.order_lines
    (order_id, product_id, quantity, unit_price)
VALUES
    (5001, 101, 0, 1000);

-- c: expected FK error.
INSERT INTO sql357.order_lines
    (order_id, product_id, quantity, unit_price)
VALUES
    (5001, 9999, 1, 1000);

-- d: generated column recalculates automatically.
UPDATE sql357.order_lines
SET discount_pct = 25
WHERE order_line_id = 1
RETURNING quantity, unit_price, discount_pct, line_total;
```

With quantity 2, unit_price 120000, and discount 25%, `line_total = 180000`. Statements b and c intentionally error and should be run individually or rolled back properly.

**Exercise 17.** Legacy MySQL versions parsed CHECK without enforcing it; check MySQL/MariaDB version, storage engine, and FK settings. SQL Server has named DEFAULT constraints, computed columns, and trusted/untrusted constraint state; Oracle has `DEFAULT ON NULL` and identity nuances; SQLite requires enabling `PRAGMA foreign_keys = ON` per connection. Identical DDL keywords do not guarantee identical runtime semantics.

**Exercise 18.** Order totals aggregate **multiple rows** in `order_lines`, beyond the scope of a single-row CHECK on `orders`. Compute dynamically via `SUM` in queries/views, or use a refreshed materialized view. If an immediately synchronized stored total within the same transaction is mandatory across all write paths, a trigger handling INSERT/UPDATE/DELETE, concurrency, and bulk operations can be considered.

## 42. Cleaning Up the Practice Environment

Once finished, drop only the objects **created by this lesson** inside your test database:

```sql
-- PostgreSQL; run only after confirming the schema belongs to this lab.
DROP SCHEMA sql357 CASCADE;
```

This deletes tables, constraints, indexes, and triggers/functions inside the schema; `CASCADE` can also affect dependent objects outside the schema per PostgreSQL rules. **Never run in production or a shared schema** without checking dependencies first.

## 43. Conclusion

For any data rule, ask **"Can the DBMS declare this directly in the schema?"** before writing a trigger.

- Use **`DEFAULT`** to supply values when columns are omitted on row creation; it **does not override explicit `NULL`s** in most DBMSs and does not auto-update on UPDATE.
- Use **`NOT NULL` + `CHECK`** for single-row validity conditions, keeping UNKNOWN/NULL logic in mind.
- Use **`FOREIGN KEY`** for existence integrity and parent–child update/delete policies instead of race-prone manual `SELECT` triggers.
- Use **`PRIMARY KEY`/`UNIQUE`** for uniqueness, **generated/computed columns** for same-row formulas, and specialized constraints where supported by your DBMS.
- Reserve **triggers or procedures** for rules requiring **`OLD`/`NEW`** comparisons, event auditing, multi-row/multi-table synchronization, or invariants declarative constraints cannot express—while designing transactions, concurrency, and observability properly.

**A good trigger is not one that does everything, but one that handles only the logic that DEFAULT, CHECK, FOREIGN KEY, and built-in constraints cannot express correctly or completely.**
