# Single-Column Constraints, Multi-Column Constraints, and Business Rules

> **Chapter:** Integrity Constraints  
> **Module:** DATABASE_FUNDAMENTALS

A sales system might execute an `INSERT` statement successfully yet still store nonsensical data: an item quantity of `-3`, a paid order whose paid amount is less than its total amount, or an order belonging to business A referencing a customer of business B. These bugs do not just skew reports; they can disrupt reconciliation, concurrent transactions, and the reliability of connected systems.

**Integrity constraints** are conditions defining **valid data states**. A database management system (DBMS) can enforce many conditions right when data is written, helping protect correctness whether operations originate from applications, import jobs, or concurrent connections.

This lesson focuses on three scopes to distinguish: **single-column constraints**, **multi-column constraints**, and **business rules requiring evaluation across multiple rows, multiple tables, or an entire workflow**. The content connects tables, primary/foreign keys, the relational model, SQL, transactions, concurrent access, indexing, and data operations in the DATABASE_FUNDAMENTALS module.

## Learning Objectives

After this lesson, you can:

1. Explain what integrity constraints are and why application-UI validation alone is insufficient.
2. Use `NOT NULL`, data types, `DEFAULT`, `CHECK`, and `UNIQUE` to protect data at the **single-column** level.
3. Use multi-column `CHECK`, composite `UNIQUE`, and composite `FOREIGN KEY` to protect **correlations between fields**.
4. Distinguish constraints checking **one row** from rules that must inspect **multiple rows or multiple tables**.
5. Explain the roles of **transactions, locking, and isolation levels** when enforcing business rules under concurrent load.
6. Recognize each mechanism's limits and build a plan for testing and rolling out constraints onto existing data.

## 1. What Are Integrity Constraints?

In the relational model, each table describes a kind of data; constraints define which values or value combinations are permitted to exist in the database. If an operation violates a DBMS-enforced constraint, that operation is typically rejected or the transaction cannot complete until the violation is resolved per the active mechanism.

Examples:

- A product has a **non-negative** selling price.
- A product code **cannot repeat** within a defined scope.
- An order has `paid_amount_vnd` **no greater than** `total_amount_vnd`.
- An order of tenant A **cannot be linked** to a customer belonging to tenant B.
- Order total value must **match line details** according to agreed calculation and rounding rules.

These conditions differ in the **scope of information needed for validation**.

| Scope | Question | Typical Mechanism |
|---|---|---|
| **One column of one row** | Is price negative? Is name left blank? | Data type, `NOT NULL`, `CHECK` |
| **Multiple columns in one row** | Does paid amount exceed total due? | `CHECK` on a multi-column expression |
| **Multiple rows in one table** | Are there two customers with the same code in one tenant? | Composite `UNIQUE`, primary key, appropriate unique index |
| **Relationships across tables** | Does the referenced customer exist and belong to the right tenant? | `FOREIGN KEY`, including composite foreign keys |
| **Multiple rows/tables and multiple steps** | Does line sum equal order header total? Are we overselling stock? | Data design, transactions, locking, triggers, or controlled business services |

An important principle: **the more clearly a condition is expressed and enforced close to where data is stored, the less it depends on every application writing identical checks**. However, not every rule can be expressed by a single `CHECK` or `UNIQUE` clause.

### Integrity Is Not Just "The Column Has the Right Type"

An integer `-10` is completely valid for type `INTEGER`, yet may be **invalid for inventory quantity**. A non-empty customer code can still **collide with another customer's code**. A foreign key referencing an existing customer can still have the **wrong tenant scope** if the design lacks appropriate constraints.

Therefore, we must combine **value domains**, **identity**, **relationships**, and **business rules**.

## 2. Single-Column Constraints: Controlling Individual Values

Single-column constraints ensure a field is stored with the right type, present when mandatory, within allowed range, and optionally unique when business rules require.

### 2.1. Product Table Example

The SQL examples below use **PostgreSQL**. Other DBMSs may differ in syntax and execution details.

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(32) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    price_vnd NUMERIC(18,0) NOT NULL CHECK (price_vnd >= 0),
    stock_qty INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    discount_pct NUMERIC(5,2) NOT NULL DEFAULT 0
                 CHECK (discount_pct BETWEEN 0 AND 100),
    CONSTRAINT ck_sku_not_blank CHECK (BTRIM(sku) <> '')
);
```

Meaning:

| Component | What Is Protected | What Is **Not** Automatically Protected |
|---|---|---|
| `NUMERIC(18,0)` | Exact decimal precision with declared digits; stores whole VND in this example | Whether the price matches the business price catalog |
| `NOT NULL` | Column must contain a non-`NULL` SQL value | Whether the string has useful content or only whitespace |
| `CHECK (price_vnd >= 0)` | Non-negative price when present | Whether price must exceed 0 or match catalog rates |
| `DEFAULT 0` | Supplies 0 when inserting without specifying the column or specifying `DEFAULT` | Does not turn an explicitly passed `NULL` into 0 |
| `UNIQUE (sku)` | No two rows share the same SKU per DBMS matching rules | Does not automatically resolve letter-case differences, whitespace, or semantically mistyped codes |
| `CHECK (BTRIM(sku) <> '')` | Blocks codes made only of standard spaces | Does not normalize all Unicode whitespace characters automatically |

Valid insert statement:

```sql
INSERT INTO products (sku, product_name, price_vnd, stock_qty)
VALUES ('SP-001', 'Sổ tay', 25000, 12)
RETURNING product_id, sku, stock_qty, discount_pct;
-- stock_qty = 12; discount_pct = 0 via DEFAULT
```

The following statements are **isolated test cases intentionally causing errors**; do not run them as a succeeding batch:

```sql
-- Violates CHECK: negative price.
INSERT INTO products (sku, product_name, price_vnd)
VALUES ('SP-002', 'Bút', -100);

-- Violates NOT NULL: product_name missing.
INSERT INTO products (sku, price_vnd)
VALUES ('SP-003', 5000);

-- Violates UNIQUE: SKU already exists.
INSERT INTO products (sku, product_name, price_vnd)
VALUES ('SP-001', 'Sản phẩm khác', 10000);
```

### 2.2. `NULL`, `CHECK`, and `NOT NULL` Are Different Mechanisms

In PostgreSQL, a `CHECK` condition is violated when the expression evaluates to **FALSE**. If the expression returns **UNKNOWN** due to `NULL`, a plain `CHECK` usually **does not reject**.

```sql
CREATE TABLE demo_quantities (
    quantity INTEGER CHECK (quantity >= 0)
);

-- The following row is still valid in PostgreSQL:
INSERT INTO demo_quantities (quantity) VALUES (NULL);
```

Because `NULL >= 0` evaluates to UNKNOWN, the `CHECK` above does not replace `NOT NULL`. If quantity must always have a value:

```sql
CREATE TABLE demo_quantities_required (
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

Similarly, `UNIQUE` on a nullable column depends on DBMS and configuration. In PostgreSQL, standard `UNIQUE` allows **multiple `NULL` values**; thus mandatory unique codes need `NOT NULL` alongside it. Extensions like `NULLS NOT DISTINCT` can alter behavior when explicitly declared.

### 2.3. `DEFAULT` Is Not an Input Data Constraint

Suppose `stock_qty` has `DEFAULT 0 NOT NULL`:

- `INSERT` **omitting `stock_qty`** from the column list -> DBMS applies default value 0.
- `INSERT` passing `stock_qty = DEFAULT` -> applies default value 0.
- `INSERT` passing `stock_qty = NULL` -> **violates `NOT NULL`**; default does not convert it to 0.
- `INSERT` passing `stock_qty = -2` -> violates `CHECK (stock_qty >= 0)`.

This is the difference between an **initial value** and an **allowed-value rule**. Only use default 0 if "newly created product starts with 0 stock" matches business logic; if "not yet inventoried" differs from "0", use an appropriate status model.

## 3. Multi-Column Constraints Within the Same Row

Some rules cannot be checked column by column because meaning depends on **relationships between columns**:

- `paid_amount_vnd <= total_amount_vnd`;
- `delivery_date >= order_date` when a delivery date exists;
- `status = 'PAID'` only when paid amount equals total amount;
- Promotional discounted price does not exceed original price, if required by system policy.

In PostgreSQL, table-level `CHECK` can inspect multiple columns **of the same row**. The example below also uses a composite foreign key to protect customer scope in the next section.

### 3.1. Initializing Tenant, Customer, and Order Tables

To give subsequent examples a shared context, we create three tables:

```sql
CREATE TABLE tenants (
    tenant_id BIGINT PRIMARY KEY,
    tenant_name VARCHAR(100) NOT NULL
);

CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_code VARCHAR(24) NOT NULL,
    full_name VARCHAR(150) NOT NULL,

    CONSTRAINT ck_customer_code_nonblank
        CHECK (BTRIM(customer_code) <> ''),
    CONSTRAINT uq_customer_code_per_tenant
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customer_id_per_tenant
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_id BIGINT NOT NULL,
    order_date DATE NOT NULL DEFAULT CURRENT_DATE,
    delivery_date DATE,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT'
           CHECK (status IN ('DRAFT', 'OPEN', 'PAID', 'CANCELLED')),
    total_amount_vnd NUMERIC(18,0) NOT NULL
                     CHECK (total_amount_vnd >= 0),
    paid_amount_vnd NUMERIC(18,0) NOT NULL DEFAULT 0
                    CHECK (paid_amount_vnd >= 0),

    CONSTRAINT ck_paid_not_above_total
        CHECK (paid_amount_vnd <= total_amount_vnd),

    CONSTRAINT ck_paid_status_consistent
        CHECK (status <> 'PAID'
               OR paid_amount_vnd = total_amount_vnd),

    CONSTRAINT ck_delivery_not_before_order
        CHECK (delivery_date IS NULL
               OR delivery_date >= order_date),

    CONSTRAINT fk_order_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
```

In `orders`, the constraints represent three semantic groups:

| Constraint | Scope | Meaning |
|---|---|---|
| `CHECK (total_amount_vnd >= 0)` | Single column | Total amount is non-negative |
| `CHECK (paid_amount_vnd >= 0)` | Single column | Paid amount is non-negative |
| `ck_paid_not_above_total` | **Two columns in same row** | Cannot pay more than order total in this illustrative model |
| `ck_paid_status_consistent` | **Status and two amount columns** | If status is PAID, the two amounts must match |
| `ck_delivery_not_before_order` | **Two date columns** | Delivery date, if present, is not before order date |
| `fk_order_customer_same_tenant` | **Two tables and two key columns** | Order links only to a customer of the exact same tenant |

This business example **permits orders with total amount 0 and PAID status**, and does not force every fully paid order to automatically become PAID. If business rules require "PAID **if and only if** paid in full", define a tighter constraint and handle zero-amount orders, refunds, `CANCELLED` status, etc. clearly. Do not impose a seemingly logical rule without confirming with business owners.

### 3.2. How to Read Conditional Expressions

Constraint:

```sql
CHECK (status <> 'PAID'
       OR paid_amount_vnd = total_amount_vnd)
```

means: "Either the order **does not** have status PAID, or the paid amount must equal the total amount." Because `status` and both amount columns are `NOT NULL`, this condition is free from UNKNOWN ambiguity caused by `NULL` on those columns.

Delivery date constraint:

```sql
CHECK (delivery_date IS NULL
       OR delivery_date >= order_date)
```

allows **unknown/unassigned delivery dates** via `NULL`, yet if a delivery date is present it cannot precede the order date. Using `IS NULL` is an intentional business decision, not treating `NULL` as a special date.

### 3.3. Creating Valid Data

```sql
INSERT INTO tenants (tenant_id, tenant_name)
VALUES (1, 'Cửa hàng A'), (2, 'Cửa hàng B');

-- Two tenants can use the same customer code.
INSERT INTO customers (tenant_id, customer_code, full_name)
VALUES (1, 'C001', 'An'), (2, 'C001', 'Bình');

-- Look up technical key in the right tenant to create an order.
INSERT INTO orders
    (tenant_id, customer_id, status,
     total_amount_vnd, paid_amount_vnd)
SELECT
    c.tenant_id, c.customer_id, 'OPEN', 120000, 0
FROM customers AS c
WHERE c.tenant_id = 1 AND c.customer_code = 'C001';
```

Data is valid because the two customers sharing code `C001` belong to **different tenants** and the order references a customer of **tenant 1**.

The following statements illustrate **rejected** cases; test them individually, not bundled inside an unhandled transaction:

```sql
-- Violates UNIQUE(tenant_id, customer_code).
INSERT INTO customers (tenant_id, customer_code, full_name)
VALUES (1, 'C001', 'Người khác');

-- Violates CHECK: paid amount exceeds order total.
UPDATE orders
SET paid_amount_vnd = total_amount_vnd + 1
WHERE status = 'OPEN';

-- Violates CHECK: unpaid in full yet marked PAID.
UPDATE orders
SET status = 'PAID'
WHERE status = 'OPEN' AND paid_amount_vnd < total_amount_vnd;
```

Note that `UPDATE` may affect 0 rows if data has changed; to verify expectations above, use the clean `OPEN` dataset created in section 3.3.

## 4. Multi-Column and Multi-Row Constraints: Composite Keys

### 4.1. Scoped Composite Unique Keys

In `customers`:

```sql
CONSTRAINT uq_customer_code_per_tenant
    UNIQUE (tenant_id, customer_code)
```

This is a condition **across all rows of the table**, not an independent single-row `CHECK`. It guarantees no **two rows share the same value pair** `(tenant_id, customer_code)`, while permitting:

| tenant_id | customer_code | full_name | Valid? |
|---:|---|---|---|
| 1 | C001 | An | Yes |
| 2 | C001 | Bình | Yes |
| 1 | C002 | Chi | Yes |
| 1 | C001 | Dũng | **No** if coexisting with the first row |

`UNIQUE(tenant_id, customer_code)` does not mean **each tenant can have only one customer**; it only forbids **duplicating the same code within the same tenant**. This is also why **uniqueness scope** must be defined before choosing constraints.

Distinguish:

- `UNIQUE (customer_code)`: code unique **table-wide**.
- `UNIQUE (tenant_id, customer_code)`: code unique **within a tenant**.
- `PRIMARY KEY (customer_id)`: technical identifier of each customer row.

A table can have a technical primary key while simultaneously protecting **multiple business keys** with unique constraints.

### 4.2. Composite Foreign Keys Prevent Cross-Tenant References

Orders have both `tenant_id` and `customer_id`. Using only:

```sql
FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
```

only confirms **the customer exists**; it **does not verify** the customer belongs to the same tenant as the order. An order for tenant 2 could reference a `customer_id` belonging to tenant 1 without an additional rule.

Therefore, `orders` uses:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, customer_id)
```

The `(tenant_id, customer_id)` pair on the order must appear on the exact same row in `customers`. Both `tenant_id` and `customer_id` in `orders` are `NOT NULL`, preventing a `NULL` FK component from altering referential checking under default rules.

To illustrate a cross-tenant order error, the statement below intentionally takes a `customer_id` from tenant 1 while writing `tenant_id = 2`:

```sql
INSERT INTO orders
    (tenant_id, customer_id, status,
     total_amount_vnd, paid_amount_vnd)
SELECT 2, c.customer_id, 'OPEN', 10000, 0
FROM customers AS c
WHERE c.tenant_id = 1 AND c.customer_code = 'C001';
-- Rejected by fk_order_customer_same_tenant.
```

In PostgreSQL, the column set referenced by a foreign key must satisfy appropriate primary key/unique key conditions. Hence we declared `UNIQUE (tenant_id, customer_id)` on `customers` even though `customer_id` is already the table-wide primary key.

**Security boundary:** composite foreign keys protect link correctness, **and do not replace tenant authorization**, API permission checks, or row-level user isolation mechanisms.

## 5. Business Rules Extending Beyond One Row

Not every constraint fits inside a `CHECK`. For example:

> "An order's total amount must equal the sum of `quantity × unit_price` across all detail lines belonging to that order."

This involves **multiple `order_items` rows** and **one `orders` row**. A standard row-level `CHECK` in PostgreSQL **cannot rely on subqueries or other rows** to enforce such invariants.

### 5.1. Adding the Order Details Table

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(18,0) NOT NULL
                   CHECK (unit_price_vnd >= 0),

    PRIMARY KEY (order_id, line_no)
);
```

`PRIMARY KEY (order_id, line_no)` ensures **each line number appears at most once per order**. `FOREIGN KEY (order_id)` ensures the referenced order exists; `CHECK` validates quantity and unit price.

For our illustrative order totaling `120000` VND, we add an item line with quantity 2 and unit price 60000 VND:

```sql
INSERT INTO order_items
    (order_id, line_no, quantity, unit_price_vnd)
SELECT
    o.order_id, 1, 2, 60000
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
WHERE c.tenant_id = 1
  AND c.customer_code = 'C001'
  AND o.total_amount_vnd = 120000;
```

Run on the clean lesson dataset with a matching order, the line sum equals the order header total. However, **nothing in the current DDL forces these totals to stay equal**: someone could update a line's quantity without updating the order total.

### 5.2. Query to Detect Mismatched Data

```sql
SELECT
    o.order_id,
    o.total_amount_vnd,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS item_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.total_amount_vnd
HAVING o.total_amount_vnd
       <> COALESCE(SUM(i.quantity * i.unit_price_vnd), 0);
```

This query returns orders whose **header total differs from their line-item sum**. `COALESCE` converts a `NULL` sum to 0 when there are no detail lines, per the rule used here.

This is a **discrepancy-detection check**, not a mechanism forcing every write to produce a valid state. It also assumes **no taxes, discounts, or other fees**, and that `unit_price_vnd` uses the same VND unit as `total_amount_vnd`. If real pricing policies include those charges, the formula must change accordingly.

### 5.3. Options for Protecting Cross-Table Rules

| Approach | When Appropriate | Limitations / Trade-offs |
|---|---|---|
| **Do not store redundant totals** | Total can be computed from details on demand | Computing sums at read time may be costly |
| **Store total and update in same transaction** | Need fast total reads and clear update rules | Must ensure **every** write path and concurrent handler preserves consistency |
| **Triggers in the DBMS** | Want checks or synchronization near storage | Must design locking, errors, and write contention carefully; triggers are not immune to race conditions |
| **Write through a controlled service** | Control all modifications via one access point | Direct writes bypassing the service can still break invariants unless permissions are restricted |
| **Periodic reconciliation** | Detect discrepancies from external sources or legacy data | Detects **after** divergence occurs, rather than preventing it immediately |

In systems requiring strict invariants, designs must consider **transaction boundaries**, **locks protecting shared resources**, **isolation levels**, and error handling. For instance, two transactions adding detail lines simultaneously might both read the same stale total. If each transaction updates the total independently without coordination, the final result can diverge even when each transaction looks right in isolation.

## 6. Rules Across Multiple Rows in the Same Table

### 6.1. When Table-Wide `UNIQUE` Does Not Match Business Logic

Suppose each tenant can create multiple coupons with the same code over time, yet **at any given moment at most one active coupon can exist per tenant–code pair**.

`UNIQUE (tenant_id, coupon_code)` forbids even **inactive** coupons from sharing a code, which is too strict. PostgreSQL supports **partial unique indexes**:

```sql
CREATE TABLE coupons (
    coupon_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    coupon_code VARCHAR(32) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE UNIQUE INDEX uq_active_coupon_per_tenant
ON coupons (tenant_id, coupon_code)
WHERE is_active;
```

Meaning:

- Multiple **inactive** coupons with the same code can be stored within a tenant.
- Among rows with `is_active = TRUE`, each `(tenant_id, coupon_code)` pair can appear only once.
- `is_active NOT NULL` clarifies what "active" means.
- This is a PostgreSQL feature; syntax and equivalent capabilities depend on the DBMS.

**Note:** a **partial unique index** is not equivalent to a table-wide unique key for serving as a standard foreign key target. If another table needs to reference a coupon, reference `coupon_id` (the primary key).

### 6.2. Non-Overlapping Time Interval Rules

For example, "a meeting room cannot have two **overlapping** bookings" requires comparing **two or more rows**. `CHECK (end_at > start_at)` only confirms **each individual row has a valid interval**; it does not detect two different rows using the same room and intersecting.

Possible solutions include:

- An **exclusion constraint** over time ranges in PostgreSQL where the model and indexes support it.
- A booking procedure with verified **transactions, locking, and conflict handling**.
- Business-service enforcement paired with appropriate write-contention protection.

Simply running `SELECT` to check "no overlapping schedule yet" and then `INSERT` **is not concurrency-safe** if two transactions both fail to see each other's uncommitted reservation.

### 6.3. Group Count or Sum Rules

Conditions like "each course has at most 30 learners", "each person can owe at most a fixed credit limit", or "total sold quantity cannot exceed stock" require checking **a set of records and update timing**. They generally cannot be enforced by a row-level `CHECK` on the enrollment table, and instead require transactional design or data structures allowing consistent updates.

## 7. Transactions and Concurrency Are Part of Business Integrity

### 7.1. Example: Selling Without Exceeding Stock

Suppose `products` has `stock_qty = 5`. Two concurrent requests each try to sell 3 items. If each request:

1. `SELECT stock_qty`, sees 5;
2. concludes stock is sufficient;
3. writes `UPDATE stock_qty = 2`;

then both requests may believe they sold 3 items while final stock only dropped by 3, not 6. This is a **lost update caused by an unsafe check-then-write**.

In PostgreSQL, one approach for **a single inventory row** is a conditional update in a single statement:

```sql
UPDATE products
SET stock_qty = stock_qty - 3
WHERE product_id = 15
  AND stock_qty >= 3
RETURNING product_id, stock_qty;
```

- If the product exists and at least 3 units remain, the statement updates and returns the modified row.
- If the product **does not exist** or **lacks stock**, it returns **0 rows**.
- When two `UPDATE` statements contend on the same row in PostgreSQL, row-locking and re-evaluation mechanics under this pattern prevent both from deducting past available stock.

`CHECK (stock_qty >= 0)` is the **final guardrail** preventing negative stock; however, checking non-negativity alone does not ensure all sales requests are processed accurately. The application must inspect the **updated row count**, then complete or reject the transaction accordingly.

If a transaction also creates an order, deducts multiple products, records a payment, or emits events, **atomicity and multi-step coordination** must be designed carefully. You cannot take a single-row update example and extrapolate that all multi-table rules are automatically safe.

### 7.2. Distinguishing Defense Layers

| Layer | Responsibility |
|---|---|
| **Schema constraints** | Eliminate forbidden values/key pairs/states representable in the DBMS |
| **Transactions** | Group operations that must succeed or fail as a single unit |
| **Concurrency mechanisms** | Coordinate competing updates; isolation levels and locks dictate what can happen |
| **Application / business services** | Complex business decisions, permissions, error UX, and interactions with external systems |
| **Reconciliation and monitoring** | Detect data drift from ingestion feeds, legacy bugs, rule changes, or integrations |

Never rely on **just one layer**. For example, `UNIQUE` prevents duplicate codes in the DBMS even if two apps generate the same code concurrently, yet the application must still handle the duplicate error meaningfully instead of returning an obscure technical error.

### 7.3. Constraint Check Timing

Many constraints are checked immediately during write operations. Some DBMSs, including PostgreSQL, support declaring **`DEFERRABLE`** on certain constraint types, such as foreign keys and unique constraints; when configured appropriately, check timing can be postponed until transaction end.

This **does not mean** invalid data is accepted permanently: a transaction commits successfully only if constraints are satisfied at check time. Not every constraint type supports deferral; in PostgreSQL, standard `CHECK` and `NOT NULL` cannot use this mechanism the same way.

Use deferral when you clearly understand multi-step transition needs; do not use it to mask flawed designs or operation ordering.

## 8. Which Rules Belong in the Database vs. the Application?

The practical answer is usually **both**, with a clear source of truth.

### Rules Preferable to Declare in the DBMS

- Primary keys, foreign keys, and properly scoped uniqueness.
- Mandatory columns and simple value domains.
- Relationships among a few columns of one row, such as paid amount not exceeding total.
- Multi-row conditions supported by appropriate DBMS indexes/constraints.

Reason: they can be enforced **uniformly across every write path**, including direct SQL, import jobs, or a second application, within permission and configuration boundaries.

### Rules Often Requiring Additional Business Logic

- "Customers receive refunds within N days per the policy active on purchase date."
- "Only authorized personnel may confirm an order."
- "Selling price comes from an active-period price list and contract discount tier."
- "When shipping inventory, call the carrier system and send an email."
- "A payment request must not execute twice at an external gateway."

These rules may require state, history, authorization checks, multi-table queries, or external services. The DBMS still protects the **internal data invariants** it controls. Interactions with external systems typically require **idempotency**, reliable messaging, and compensating workflows; a single SQL transaction cannot guarantee atomicity across external services.

**Selection rule:** enforce directly with declarative constraints whenever feasible; use verified transactions and logic for what cannot be declared; add reconciliation when data comes from multiple sources.

## 9. Adding Constraints to Tables with Existing Data

In a running system, adding a new constraint is not just editing DDL. If historical data already violates the rule, the DBMS may reject adding the constraint or fail validation.

For example, to require all customer codes to be non-blank:

1. **Audit legacy data:** are there `NULL`s, `''`, whitespace-only codes, or duplicates?
2. **Define remediation rules:** fix records, backfill identifiers, or split indistinguishable records.
3. **Audit active write paths:** can apps or import jobs still produce invalid data?
4. **Add the constraint:** evaluate table locking, index build duration, and load impact.
5. **Re-verify data:** run independent checks and monitor errors during rollout.
6. **Prepare rollback plan:** know how to revert if application features prove incompatible.

In PostgreSQL, certain constraints like **`CHECK`** and **`FOREIGN KEY`** can be added with **`NOT VALID`** to postpone scanning and verifying legacy data, followed by **`VALIDATE CONSTRAINT`**. New writes and updates are still checked immediately under the new rule. **Do not apply this blindly to all constraint types**: `UNIQUE`, for example, requires its own unique-index build and duplicate-handling strategy.

Example query to check orders with invalid payment amounts before deploying a constraint:

```sql
SELECT order_id, total_amount_vnd, paid_amount_vnd
FROM orders
WHERE paid_amount_vnd > total_amount_vnd;
```

Note: in this lesson's DDL, that rule **is already declared**, so a clean database contains no such rows. This query is useful when surveying a **legacy system lacking the constraint**, not evidence that PostgreSQL permits violations on the example table.

### Rules Evolve When Business Evolves

Suppose new business rules allow **overpaying to create an advance credit balance**. Then `paid_amount_vnd <= total_amount_vnd` may no longer hold. Before dropping or relaxing the constraint, clarify:

- Does the advance balance belong to **the order** or a separate **ledger/credit account**?
- How are refunds, allocations, and cancelled orders handled?
- Do existing reports assume overpayments never occur?
- Are data migrations and API contract changes needed?

**Constraints reflect chosen business rules**, not immutable truths for all systems.

## 10. Testing Constraints: Valid, Invalid, and Concurrent Cases

A strong test strategy does not only run a few succeeding `INSERT`s. Build a **scenario matrix**:

| Scenario | Expected Outcome | Control Mechanism |
|---|---|---|
| Create product with price 0 | Accepted if free items are allowed | `CHECK (price_vnd >= 0)` |
| Create product with price −1 | Rejected | `CHECK` |
| Create product with blank SKU | Rejected | `NOT NULL` + `CHECK` |
| Create two products with same SKU | Reject duplicate record | `UNIQUE` |
| Create customer `C001` in tenant 1 and tenant 2 | Accepted | `UNIQUE(tenant_id, customer_code)` |
| Create two customers `C001` in tenant 1 | Rejected | Composite `UNIQUE` |
| Tenant 2 order references tenant 1 customer | Rejected | Composite `FOREIGN KEY` |
| Write paid_amount greater than total_amount | Rejected | Two-column `CHECK` |
| Mark PAID before full payment | Rejected | Status-coupled `CHECK` |
| Two transactions sell 3 units each from stock 5 | Both must not succeed per design | Conditional update + locking/transaction |
| Edit order details without updating order header total | Detected or prevented, depending on architecture | Reconciliation query / trigger / transaction |

In integration testing, use **multiple real connections** to test write contention. Sequential statements inside one session cannot adequately simulate concurrency bugs.

After schema changes, verify further:

- No legacy data loss, no duplicate keys or broken references introduced.
- Application displays meaningful messages on constraint errors.
- Added indexes do not unacceptably degrade `INSERT`/`UPDATE` throughput or storage.
- Backup, restore, and data import pipelines still meet requirements.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`NOT NULL` guarantees name is non-empty." | It only forbids `NULL`; `''` or whitespace-only strings require another check. |
| "`DEFAULT 0` turns every `NULL` into 0." | `DEFAULT` applies when omitting the column or requesting default; explicit `NULL` is still rejected by `NOT NULL`. |
| "`CHECK (x >= 0)` also forbids `NULL`." | In PostgreSQL, UNKNOWN results from `CHECK` are accepted; `NOT NULL` is needed when mandatory. |
| "A technical primary key prevents duplicate business codes." | A PK on `id` does not automatically enforce `UNIQUE(code)` or `UNIQUE(tenant_id, code)`. |
| "`UNIQUE(tenant_id, code)` means code is system-wide unique." | It only forbids duplicate **pairs**; code can repeat across other tenants. |
| "A foreign key on `customer_id` definitely checks tenant match." | In multi-tenant tables, scoped constraints like a composite FK are needed. |
| "You can use `CHECK` to compute `SUM` of rows in another table." | `CHECK` normally evaluates the row being written; cross-table sums require other designs. |
| "Triggers or pre-INSERT SELECT checks suffice against race conditions." | You must account for transactions, locks, isolation levels, and concurrent connections. |
| "A conditional unique index is identical to table-wide UNIQUE." | Scope and eligibility as a foreign key target can differ. |
| "Having transactions makes all business rules automatically correct." | Transactions provide atomicity/isolation per active mechanism, but invariants must still be defined and enforced properly. |
| "Stricter constraints are always better in every situation." | A constraint misaligned with business rules blocks valid data; verify conditions and change plans. |

## 12. Self-Check Exercises

**Question 1.** A table has `quantity INTEGER CHECK (quantity >= 0)` without `NOT NULL`. In PostgreSQL, is `quantity = NULL` rejected? Why?

**Question 2.** Products have `sku VARCHAR(32) NOT NULL UNIQUE`. Why can `''` still be accepted without an additional `CHECK`?

**Question 3.** Compare `UNIQUE(customer_code)` with `UNIQUE(tenant_id, customer_code)` when customer codes only need to be unique per tenant.

**Question 4.** An order has `tenant_id = 2` and a `customer_id` belonging to tenant 1. Is `FOREIGN KEY(customer_id)` alone enough to enforce the "same-tenant customer" rule?

**Question 5.** Write a `CHECK` condition requiring `delivery_date` not to precede `order_date` while allowing delivery date to be absent.

**Question 6.** What does `CHECK (status <> 'PAID' OR paid_amount_vnd = total_amount_vnd)` protect? Does it automatically force every fully paid order to transition to PAID?

**Question 7.** Why not use a simple row-level `CHECK` to guarantee the sum of `order_items` matches `orders.total_amount_vnd`?

**Question 8.** When two concurrent requests both assign a product code, why is running an application-side duplicate `SELECT` before `INSERT` insufficient?

**Question 9.** Is table-wide `UNIQUE(tenant_id, coupon_code)` appropriate if business rules allow coupon codes to be reused after deactivation? Which PostgreSQL mechanism fits?

**Question 10.** Stock is 5; two concurrent requests each sell 3 units. State the idea for an update statement that refuses to oversell stock in a single-row example.

**Question 11.** A legacy table has data violating a new `CHECK`. Why shouldn't you add the constraint without auditing history and active write applications?

### Suggested Answers

1. **Not rejected by that `CHECK` alone**: `NULL >= 0` yields UNKNOWN and PostgreSQL `CHECK` accepts UNKNOWN. To require a quantity, add `NOT NULL`.
2. `''` is a valid string, distinct from `NULL`. `UNIQUE` forbids duplicates but **does not forbid the first empty string**; a content `CHECK` is needed.
3. The first requires codes unique **table-wide**; the second requires unique **tenant–code pairs**, allowing codes to repeat across tenants.
4. **Insufficient.** A single-column FK only checks the customer exists; a composite FK `(tenant_id, customer_id)` enforces same-tenant linking as shown in the schema.
5. `CHECK (delivery_date IS NULL OR delivery_date >= order_date)`, with `order_date NOT NULL` per design.
6. If status is PAID then paid amount **must equal** total amount. It **does not** force all fully paid orders to become PAID.
7. Because it requires reading and aggregating **multiple rows in another table**, beyond standard `CHECK` scope; requires appropriate aggregation/transaction/trigger or alternative mechanisms.
8. Both connections can observe "code not present yet" before either inserts. DBMS `UNIQUE` prevents two duplicate records from being accepted.
9. Table-wide `UNIQUE` may be too strict. A **partial unique index** applying only to `is_active = TRUE` coupons may fit.
10. `UPDATE products SET stock_qty = stock_qty - 3 WHERE product_id = ... AND stock_qty >= 3 RETURNING ...`; check whether a row was updated.
11. Legacy data can cause constraint addition to fail; old write paths can continue producing errors. Audit, clean data, test, assess locks/load, and validate according to plan.

## Takeaways

- **Single-column constraints** protect presence, type, value domain, and certain uniqueness rules for individual attributes.
- **Multi-column constraints** can protect relationships among values **within one row** (`CHECK`) or uniqueness of **key combinations across rows** (composite `UNIQUE`).
- **Composite foreign keys** help protect business-scoped relationships, such as orders and customers belonging to the same tenant.
- **Cross-row/cross-table rules** like detail sums, capacity limits, and stock require examining transactions, concurrency, and additional mechanisms; `CHECK` cannot solve everything.
- **DBMS, application, and operational testing** each play a part: declare constraints properly, handle errors meaningfully, monitor impact, and verify when rules change.
