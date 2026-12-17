# CHECK and the Limits of Data Validation Conditions

An order with a negative total amount, a discount exceeding 100%, or a time interval whose end date is earlier than its start date are all invalid data. If validation occurs only in the application UI, invalid data can still enter the database through import scripts, other services, or direct SQL operations. **The `CHECK` constraint** helps enforce part of the validity rules right where data is stored.

However, `CHECK` has a clear scope. It does not by itself guarantee a record has all mandatory values, does not replace foreign keys or unique constraints, and cannot alone enforce rules that depend on data from multiple rows or multiple tables. Understanding **which conditions it can enforce**, **which conditions are insufficient**, and **how to verify results** is the goal of this lesson.

This lesson belongs to the **Integrity Constraints** chapter of the **DATABASE_FUNDAMENTALS** module, connecting knowledge of data types, tables, keys, SQL, transactions, concurrent access, and database operations. The hands-on examples use **PostgreSQL**; other RDBMSs may differ in syntax, limitations, and constraint management.

## 1. What Is CHECK?

`CHECK` is an **integrity constraint** declaring that each data row must satisfy a **boolean condition expression**. The relational database management system (RDBMS) evaluates the condition when write operations affect the relevant row.

Example:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT products_unit_price_nonnegative
        CHECK (unit_price >= 0)
);
```

The rule here is that unit price must be **non-negative**:

- `unit_price = 50000`: valid.
- `unit_price = 0`: valid under the `>= 0` rule.
- `unit_price = -100`: invalid; the RDBMS rejects the operation creating that row.
- `unit_price = NULL`: rejected by **`NOT NULL`**, not by `CHECK`.

Importantly, `CHECK` protects **the validity of stored values** according to the declared condition. It **does not inherently know** whether price must be greater than 0, or whether 0 is valid for a free product: those semantics must be specified by the designer.

### Where Does CHECK Fit Among Constraints?

| Constraint | Main Rule | Example |
|---|---|---|
| `NOT NULL` | Column must have a value, cannot be `NULL` | Product code must not be missing |
| `PRIMARY KEY` | Uniquely identifies a row, non-`NULL` | `product_id` |
| `UNIQUE` | No duplicate values or value combinations per RDBMS rules | Product `sku` |
| `FOREIGN KEY` | Ensures valid referenced value | Order must point to an existing customer |
| **`CHECK`** | Evaluates a logical condition on a row | Non-negative price, discount between 0–100 |
| `DEFAULT` | Provides a default value when unspecified | `status` defaults to `'NEW'` |

`DEFAULT` is not a mechanism for rejecting bad data. It only populates a value when applicable; if the application deliberately passes an invalid value, **constraints** such as `CHECK` or `NOT NULL` are the required layer of control.

## 2. How Is a CHECK Expression Evaluated?

In SQL, conditions can produce three outcomes: **`TRUE`, `FALSE`, and `UNKNOWN`**. `UNKNOWN` commonly arises when a comparison expression involves `NULL`.

**A `CHECK` constraint passes when the expression evaluates to `TRUE` or `UNKNOWN`; it rejects when the expression is `FALSE`.**

| `CHECK` Expression Result | Row Accepted? | Meaning |
|---|---|---|
| `TRUE` | Yes | Condition is satisfied |
| `FALSE` | **No** | Constraint violation |
| `UNKNOWN` | **Yes** | Condition is not proven false; usually due to `NULL` |

This rule differs from `WHERE` in queries: `WHERE` only keeps rows where the condition is `TRUE`, while both `FALSE` and `UNKNOWN` are excluded from results.

### Why Does CHECK Not Replace NOT NULL?

Look at the following table:

```sql
CREATE TABLE payments_demo (
    payment_id BIGINT PRIMARY KEY,
    amount NUMERIC(12, 2),
    CONSTRAINT payments_amount_positive CHECK (amount > 0)
);
```

Try three values:

| `amount` | `amount > 0` | Insert Result |
|---:|---|---|
| `100.00` | `TRUE` | Accepted |
| `-10.00` | `FALSE` | Rejected |
| `NULL` | `UNKNOWN` | **Accepted** |

If payment amount **must be present and greater than 0**, the proper declaration is:

```sql
CREATE TABLE payments_strict (
    payment_id BIGINT PRIMARY KEY,
    amount NUMERIC(12, 2) NOT NULL,
    CONSTRAINT payments_strict_amount_positive CHECK (amount > 0)
);
```

- `NOT NULL` ensures the data is **present**.
- `CHECK (amount > 0)` ensures the present value is **positive**.

One could write `CHECK (amount IS NOT NULL AND amount > 0)` to require both, but `NOT NULL` expresses the intent more clearly and is generally better supported by schema management tools.

### Be Careful with Multi-Column Conditions Involving NULL

```sql
CREATE TABLE price_ranges_demo (
    range_id BIGINT PRIMARY KEY,
    min_price NUMERIC(12, 2),
    max_price NUMERIC(12, 2),
    CHECK (min_price <= max_price)
);
```

The row `(min_price = NULL, max_price = 500)` **is not rejected by this `CHECK`**, because `NULL <= 500` evaluates to `UNKNOWN`.

There are two sensible design approaches, depending on business rules:

**Approach A: Require both values.**

```sql
CREATE TABLE price_ranges_required (
    range_id BIGINT PRIMARY KEY,
    min_price NUMERIC(12, 2) NOT NULL,
    max_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT price_ranges_ordered CHECK (min_price <= max_price)
);
```

**Approach B: Allow omitting the lower or upper bound of the range.**

```sql
CREATE TABLE price_ranges_optional (
    range_id BIGINT PRIMARY KEY,
    min_price NUMERIC(12, 2),
    max_price NUMERIC(12, 2),
    CONSTRAINT price_ranges_ordered_optional
      CHECK (
          min_price IS NULL
          OR max_price IS NULL
          OR min_price <= max_price
      )
);
```

In Approach B, `NULL` has a **predefined meaning** of "start or end of range is unspecified". Writing the condition explicitly helps readers understand the intent, even though a simple comparison would also yield `UNKNOWN` and be accepted by `CHECK`.

**Rule of thumb:** Before writing `CHECK`, determine precisely **which columns are mandatory**, **which columns are optional**, and **what `NULL` means** in the business domain.

## 3. Two Declaration Positions: Column Constraints and Table Constraints

In SQL, `CHECK` can be declared at the **column** level or at the **table** level.

### Column-Level Constraint

```sql
CREATE TABLE stock_items (
    item_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    discount_percent NUMERIC(5, 2) NOT NULL
        CHECK (discount_percent BETWEEN 0 AND 100)
);
```

This style is easy to read for single-column rules. `BETWEEN 0 AND 100` is inclusive of both endpoints, equivalent to `>= 0 AND <= 100` for non-`NULL` values.

### Table-Level Constraint

```sql
CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    starts_at TIMESTAMP NOT NULL,
    ends_at TIMESTAMP NOT NULL,
    CONSTRAINT reservations_valid_interval CHECK (starts_at < ends_at)
);
```

The condition `starts_at < ends_at` involves **two columns in the same row**, so it is naturally expressed as a table-level constraint. In PostgreSQL, a `CHECK` constraint placed beside a column can also reference other columns; placement is typically chosen for readability. In other SQL systems, exact syntax rules may vary.

A **constraint name** such as `reservations_valid_interval` makes error messages and schema management operations clearer. If unnamed, the RDBMS auto-generates a name using its own conventions.

## 4. End-to-End Example: Constraining Order Data

Suppose a sales system has the following rules:

1. Order ID must not be missing or duplicated.
2. An order must belong to an existing customer.
3. Total amount must be non-negative.
4. Discount must be between 0% and 100%.
5. Status can only be `'NEW'`, `'PAID'`, or `'CANCELLED'`.
6. If an expected delivery date is given, it cannot be earlier than the order date.

Not all of the rules above **should rely solely on `CHECK`**. Choose the right tool for each kind:

| Rule | Appropriate Mechanism |
|---|---|
| Order ID mandatory | `PRIMARY KEY` (already implies non-`NULL`) |
| Order ID unique | `PRIMARY KEY` |
| Customer exists | `FOREIGN KEY` with `NOT NULL` |
| Total amount non-negative | `CHECK` and `NOT NULL` |
| Discount within range | `CHECK` and `NOT NULL` |
| Status within allowed set | `CHECK`, or lookup table + `FOREIGN KEY` if the list changes often |
| Delivery date not before order date | `CHECK` across two columns; specify clearly whether `NULL` is permitted |

### Step 1: Create the Structure (PostgreSQL)

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    expected_delivery_on DATE,
    total_amount NUMERIC(12, 2) NOT NULL,
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0,
    status VARCHAR(12) NOT NULL DEFAULT 'NEW',

    CONSTRAINT orders_total_nonnegative
        CHECK (total_amount >= 0),

    CONSTRAINT orders_discount_range
        CHECK (discount_percent BETWEEN 0 AND 100),

    CONSTRAINT orders_status_allowed
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),

    CONSTRAINT orders_delivery_after_order
        CHECK (
            expected_delivery_on IS NULL
            OR expected_delivery_on >= ordered_on
        )
);
```

This definition captures constraints pertaining to a single order row. It **does not yet** enforce every sales business rule, such as verifying payment results with a payment gateway, reserving inventory, or summing product line items.

### Step 2: Insert Valid Data

```sql
INSERT INTO customers (customer_id, full_name)
VALUES (101, 'An'), (102, 'Bình');

INSERT INTO orders
    (order_id, customer_id, ordered_on,
     expected_delivery_on, total_amount, discount_percent, status)
VALUES
    (1001, 101, DATE '2026-12-01',
     DATE '2026-12-03', 500000, 10, 'NEW'),
    (1002, 102, DATE '2026-12-02',
     NULL, 0, 0, 'PAID');
```

Both rows are valid: order 1002 has no expected delivery date yet, so `expected_delivery_on` is allowed to be `NULL`. `total_amount = 0` is also valid because the condition is **non-negative**, rather than **strictly positive**.

### Step 3: Intentionally Test Invalid Cases

The statements below **demonstrate errors**; run **each statement individually** in autocommit mode; do not run all of them in a single transaction expecting later statements to continue normally. In PostgreSQL, when a statement fails inside an explicit transaction, the transaction enters an aborted state and typically requires `ROLLBACK` before continuing.

```sql
-- Violates CHECK orders_total_nonnegative.
INSERT INTO orders (order_id, customer_id, ordered_on, total_amount)
VALUES (1003, 101, DATE '2026-12-04', -500);

-- Violates CHECK orders_discount_range.
INSERT INTO orders
    (order_id, customer_id, ordered_on, total_amount, discount_percent)
VALUES (1004, 101, DATE '2026-12-04', 100000, 120);

-- Violates CHECK orders_status_allowed.
INSERT INTO orders
    (order_id, customer_id, ordered_on, total_amount, status)
VALUES (1005, 101, DATE '2026-12-04', 100000, 'UNKNOWN');

-- Violates CHECK orders_delivery_after_order.
INSERT INTO orders
    (order_id, customer_id, ordered_on, expected_delivery_on, total_amount)
VALUES (1006, 101, DATE '2026-12-04', DATE '2026-12-03', 100000);
```

Distinguish these from the two errors below:

```sql
-- Rejected by NOT NULL, not CHECK.
INSERT INTO orders (order_id, customer_id, ordered_on, total_amount)
VALUES (1007, 101, DATE '2026-12-04', NULL);

-- Rejected by FOREIGN KEY, not CHECK.
INSERT INTO orders (order_id, customer_id, ordered_on, total_amount)
VALUES (1008, 999999, DATE '2026-12-04', 100000);
```

### Step 4: CHECK Is Also Evaluated on Updates

```sql
-- Valid: status is an allowed value.
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001;

-- Invalid: will be rejected because total amount is negative.
UPDATE orders
SET total_amount = -1
WHERE order_id = 1001;
```

Constraints protect the state of data stored in the table, not just data at `INSERT` time. After the failed `UPDATE` in an autocommit practice environment, the `total_amount` of order 1001 remains its previous value.

## 5. First Limit: CHECK Primarily Inspects Data Within One Row

A `CHECK` constraint fits conditions decidable from **columns of the row being written** and stable operations. It **is not a general-purpose tool for querying other rows or other tables**.

The following requirements **cannot be reliably solved by a standard CHECK alone**:

| Rule | Why CHECK Is Insufficient | Better Design Approach |
|---|---|---|
| `sku` does not duplicate between two products | Needs comparison across multiple rows | `UNIQUE` or `PRIMARY KEY` |
| Order's customer must exist | Needs lookup in another table | `FOREIGN KEY` |
| An account cannot have more than 5 active sessions | Needs counting multiple rows | Transaction with locking/concurrency coordination, protected counter, or alternative design |
| Two bookings for the same room must not overlap in time | Needs comparing time intervals across multiple rows | Exclusion constraint in PostgreSQL where suitable, or transactions/locking |
| Order total must equal sum of order line items | Needs aggregation across child table | Transaction logic, appropriate triggers, or controlled data model |
| Daily transaction count does not exceed a threshold | Needs aggregation across multiple records | Atomic counter/control, appropriate transactional workflow |

### Anti-Pattern: Checking Cross-Table Sums with CHECK

The idea "order total must equal sum of order lines" leads to a seemingly plausible expression:

```sql
-- NOT a valid way to write CHECK in PostgreSQL.
-- Shown only to illustrate a flawed idea; do not run.
CHECK (
    total_amount = (
        SELECT SUM(quantity * unit_price)
        FROM order_items
        WHERE order_items.order_id = orders.order_id
    )
)
```

PostgreSQL **does not allow subqueries like this in `CHECK`**. More importantly, if a condition depends on other rows or other tables, data can change in those places **without updating the row containing the CHECK**, leaving the condition un-reevaluated at the right time.

Solutions may include computing and updating the total within the **same transaction** as the order lines; using carefully designed triggers; or avoiding storing derived values if they can be computed on read. In all cases, **concurrent writes** and failure conditions must be handled, not just writing a formula.

### CHECK and Foreign Keys Do Not Replace Each Other Either

Do not write `CHECK (customer_id > 0)` and conclude the customer exists. That condition only verifies the ID is positive, not whether a row with that ID exists in `customers`. `FOREIGN KEY` is what expresses **referential integrity**.

## 6. Second Limit: CHECK Does Not Automatically Enforce Time-Dependent Rules

A rule such as "a promo coupon is only valid until expiration" **changes meaning as time passes** even when the record is never updated.

Example to avoid:

```sql
-- IDEA NOT TO USE as a CHECK to maintain validity forever.
-- Do not run this example.
CHECK (expires_at >= CURRENT_TIMESTAMP)
```

Suppose when inserting the record, `expires_at` is tomorrow. Once tomorrow passes, the expression becomes false, yet the record **was never updated**, so a write-time `CHECK` does not automatically "raise an error" or alter data status as the clock ticks.

In PostgreSQL, `CHECK` expressions are also expected to produce immutable/stable outcomes for the same row data. Using functions whose results vary with time, randomness, external state, or other tables can cause unreliable behavior and backup/restore issues.

**Better approach:** use a query checking validity at time of use, for example:

```sql
-- Assuming table coupons(code, expires_at, is_active) exists.
SELECT code
FROM coupons
WHERE code = 'SAVE10'
  AND is_active = TRUE
  AND expires_at > CURRENT_TIMESTAMP;
```

This is a **read query checking current validity**, not a constraint guaranteeing coupons stay unexpired. If active status changes are needed, use business workflows or scheduled jobs. Coupon redemption must also be concurrency-protected if usage limits exist.

## 7. Third Limit: CHECK Does Not Solve Transaction Contention

Suppose an inventory table has the constraint:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL,
    CONSTRAINT inventory_quantity_nonnegative
        CHECK (quantity >= 0)
);
```

`CHECK (quantity >= 0)` helps **prevent storing negative numbers**. However, sales business rules require something else too: **two users must not both receive confirmation for buying the last remaining unit**.

If the application follows a "read quantity -> decide to sell -> write new value" sequence without concurrency control, two transactions can read the same stale state and both decide to sell. Depending on how writes occur, final data might stay non-negative yet the business has confirmed more orders than real stock.

A direct, conditional update in a transactional RDBMS is:

```sql
-- Example: deduct exactly 1 unit if stock remains.
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1;
```

The application must inspect the **actual updated row count**: 1 row means stock reservation succeeded under the condition; 0 rows means insufficient stock or product not found. In a complete ordering workflow, inventory updates and order creation must be coordinated within the same appropriate transaction; consider retries, connection errors, and isolation levels as well.

Core point: **CHECK protects valid values within a row, while correctness under concurrent contention requires transactions and proper atomic operations**.

### CHECK Cannot Express All Multi-Row Invariants

Another example is "each account has at most three active logged-in devices". This condition requires **counting rows** in a sessions table; two transactions adding sessions concurrently can conflict. A concurrency-safe session-limit mechanism is needed; `CHECK (device_count <= 3)` on an auxiliary counter row is only useful if the way **`device_count` is maintained** is also correct.

## 8. Fourth Limit: Function Stability and External Data Dependencies

In PostgreSQL, `CHECK` allows many valid SQL expressions, yet assumes the expression's outcome **does not change when the same row holds the same values**. Constraints are not designed to automatically re-run whenever the body of a user-defined function is modified.

Example of a risky idea:

```sql
-- Assuming an application-managed function.
-- NOT recommended to embed mutable rules like this:
CHECK (is_valid_business_code(code))
```

If `is_valid_business_code` reads external config tables, depends on time, or has its logic changed in a later deployment, existing rows can become "invalid" under the new rule without any update triggering re-evaluation by the RDBMS. Changing function definitions can also cause issues during data restoration.

Prefer conditions that are **explicit, depend only on columns of the same row, and have stable semantics**. For business value sets that change frequently, consider **lookup tables and foreign keys**. When rules must change, manage them via migrations that audit existing data.

### Watch Out with String and Numeric Formatting Functions

For example, `CHECK (char_length(trim(title)) > 0)` sensibly forbids strings of regular spaces, but may not handle all Unicode whitespace characters or name normalization rules. Similarly, numeric range constraints like `CHECK (price > 0)` do not replace choosing the **right data type**; for currency needing exact decimals, `NUMERIC` is usually preferable over floating-point types in standard cases.

**The more critical the rule, the more precisely valid values must be defined and tested against boundary data.**

## 9. CHECK Is Not All Application Input Validation

The RDBMS is responsible for protecting **core data invariants**, yet user-experience logic and business workflows still belong in appropriate layers.

| Responsibility | Where Commonly Implemented | Example |
|---|---|---|
| Immediate feedback as user types | UI/application | Show "Discount must be between 0 and 100" before submitting |
| Single-row value invariants | `CHECK`, `NOT NULL`, and data types | Do not store negative money or unknown statuses |
| Identity and references | `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` | No duplicate order IDs, no referencing missing customers |
| Multi-step / multi-row rules | Transactions, conditional operations, triggers when suitable | Deduct stock and create order atomically |
| Time-varying or external rules | Business workflows, point-of-use queries, verification jobs | Coupon expiration, checking external payment status |
| Security and access permissions | Authorization, authentication, least privilege, access control | Staff can only edit orders within permitted scope |

For example, telling a user that a promo code is invalid should be displayed clearly in the application. Yet the DBMS still needs proper constraints to block bad data arriving via other write paths. If both layers check the same rule, application validation must align semantically with what the database enforces.

## 10. Adding or Modifying CHECK on a Table with Existing Data

Introducing new constraints to an active table is harder than creating an empty table, because incompatible data may already exist.

### Step 1: Audit Data Before Adding

Suppose `orders` previously allowed negative `total_amount`. To find rows violating the non-negative rule:

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount < 0;
```

If the column allows `NULL` and business rules require it non-missing, check separately:

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount IS NULL;
```

Or for complex expressions, in PostgreSQL you can find the exact rows that would be rejected by `CHECK` using `IS FALSE`:

```sql
SELECT order_id, total_amount
FROM orders
WHERE (total_amount >= 0) IS FALSE;
```

In the expression above, `NULL` produces `UNKNOWN`, so it **does not appear in the CHECK-violation set**; it only violates if `NOT NULL` or another non-missing constraint is also present.

### Step 2: Add CHECK via ALTER TABLE

Example adding a maximum total limit to the `orders` table created in section 4:

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_total_reasonable
CHECK (total_amount <= 1000000000);
```

In PostgreSQL, adding a constraint normally scans existing data; if any row violates it, adding the constraint fails. On large tables, validation can take time and requires considering locking impact during migration.

### Step 3: When Staged Rollout Is Needed in PostgreSQL

PostgreSQL offers `NOT VALID` for `CHECK` to add a constraint **without scanning and validating all existing rows at add time**:

```sql
-- Only run this approach if the same constraint name was not added in Step 2.
ALTER TABLE orders
ADD CONSTRAINT orders_total_reasonable
CHECK (total_amount <= 1000000000) NOT VALID;
```

In this state, new and updated rows must still satisfy the constraint, while old rows remain unvalidated for the moment. After remediating legacy data, run:

```sql
ALTER TABLE orders
VALIDATE CONSTRAINT orders_total_reasonable;
```

If violating rows remain, validation fails and must be resolved before retrying. **`NOT VALID` does not disable the constraint for all new writes.**

The options in Step 2 and Step 3 are **mutually exclusive alternatives**. Do not run both verbatim with the same constraint name on the same table.

### When Modifying an Existing CHECK

Do not silently change business rules while ignoring legacy data. In PostgreSQL, you can typically **drop and recreate** the constraint via a planned migration:

```sql
-- Example of changing a threshold, only after the new rule is approved.
ALTER TABLE orders
DROP CONSTRAINT orders_total_reasonable;

ALTER TABLE orders
ADD CONSTRAINT orders_total_reasonable
CHECK (total_amount <= 2000000000);
```

These two statements merely illustrate syntax. Before real deployment, consider DDL transactions, table locks, existing data, dependent applications, and rollback plans. Do not arbitrarily relax rules just to let rejected data pass.

## 11. RDBMS Differences and Operational Limits

SQL shares a common standard, yet `CHECK` implementation capabilities vary by database system and version:

- **PostgreSQL:** supports `CHECK`, named constraints, `ALTER TABLE ... ADD CONSTRAINT`, and `NOT VALID`/`VALIDATE CONSTRAINT`; disallows subqueries in `CHECK` and assumes expression stability.
- **MySQL:** whether `CHECK` is enforced depends on version; verify your running version actually **enforces** constraints rather than merely parsing syntax.
- **SQLite:** supports `CHECK`, though altering existing table structures to add constraints to pre-existing tables has specific limitations.
- **SQL Server, Oracle, and others:** differ in definition syntax, enabling/disabling, legacy data validation, and error reporting; consult system-specific documentation.

Therefore, on a real database, do not just check that `CREATE TABLE` executes. Test **inserting an intentionally violating row**, **updating a row to invalid data**, and inspect the response. When migrating between systems, re-verify all constraints and `NULL` behavior.

### How Useful Are Names and Error Messages?

A representative PostgreSQL message on `CHECK` violation may include the constraint name, such as:

```text
ERROR: new row for relation "orders" violates check constraint "orders_discount_range"
```

Clear names help pinpoint issues, log accurately, and map technical errors to understandable user messages. Do not expose raw internal database error details directly to end users; the application layer should translate them into appropriate messages while preserving operational logs.

## 12. Common CHECK Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `CHECK (price > 0)` without `NOT NULL` | `NULL` is still accepted | Add `NOT NULL` if price is mandatory |
| `CHECK (a <= b)` with nullable `a`, `b` without considering meaning | Rows missing one interval endpoint slip through | Define meaning of `NULL` and write conditions explicitly |
| Using only `CHECK (customer_id > 0)` | Does not prove the customer exists | Use `FOREIGN KEY` |
| Using `CHECK` for unique codes | Does not control duplicates across rows | Use `UNIQUE` or `PRIMARY KEY` |
| Trying to put a subquery inside `CHECK` | Incompatible with RDBMS syntax or check model | Change design, use transactions, triggers, or appropriate constraints |
| Using `CURRENT_TIMESTAMP` for "always unexpired" rules | Existing rows are not re-evaluated as time passes | Check validity at time of use |
| Using functions reading external data or changing over time | Old rows may become invalid without being re-checked | Keep expressions stable; manage changes via migrations |
| Assuming `CHECK (quantity >= 0)` alone prevents overselling | Business decisions can still fail under concurrent transactions | Conditional updates and transaction coordination |
| Adding constraints to large tables without auditing data | Migration may fail or disrupt operations | Audit first, roll out in phases when needed |
| Skipping boundary data tests | Misses edge bugs at 0, 100, `NULL`, equal dates | Test boundary values and update operations |

## 13. Practice Exercises

### Exercise 1. Outcome of CHECK with NULL

Given:

```sql
CREATE TABLE scores (
    student_id BIGINT PRIMARY KEY,
    score NUMERIC(4, 2),
    CHECK (score BETWEEN 0 AND 10)
);
```

Predict the outcome of three separate operations:

```sql
INSERT INTO scores VALUES (1, 8.5);
INSERT INTO scores VALUES (2, 15);
INSERT INTO scores VALUES (3, NULL);
```

**Answer:** 8.5 is accepted; 15 is rejected; `NULL` is accepted because the expression evaluates to `UNKNOWN`. If every student in the table must have a score, add `NOT NULL`. If "not yet graded" is a valid state, keep the column nullable.

### Exercise 2. Date Interval Condition

Table `events` has a mandatory `starts_at` and an optional `ends_at`. Rule: ongoing events are allowed to lack an end time; if present, end time must be **after** start time.

Write the `CHECK` constraint.

**Suggested answer:**

```sql
CONSTRAINT events_valid_interval
CHECK (ends_at IS NULL OR ends_at > starts_at)
```

Along with `starts_at TIMESTAMP NOT NULL`. If timezone-aware timestamps are needed, consider `TIMESTAMP WITH TIME ZONE` in PostgreSQL and application timezone conventions.

### Exercise 3. Choose the Right Constraint

Decide whether to use `CHECK`, `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, or transactional workflow:

1. User email must not duplicate within the same organization.
2. Score must be between 0 and 100.
3. Every invoice must belong to an existing customer.
4. Total redemptions of a voucher must not exceed 100 when many buyers purchase concurrently.
5. Order code is mandatory.

**Suggested answer:** (1) `UNIQUE (organization_id, email)` with required columns set to `NOT NULL` per business rules; (2) `CHECK` combined with `NOT NULL` if score is mandatory; (3) `FOREIGN KEY` with `NOT NULL`; (4) atomic write/transactional mechanism with usage limit, as per-redemption `CHECK` alone is insufficient; (5) `PRIMARY KEY` or `NOT NULL` combined with a uniqueness constraint per design.

### Exercise 4. Identifying Migration Issues

Schema:

```sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    total_amount NUMERIC(12, 2)
);
```

The table currently holds three values: `100`, `-50`, and `NULL`. The team wants to add `CHECK (total_amount >= 0)`.

**Questions:** (a) Which record blocks validating the CHECK? (b) How do you simultaneously guarantee `total_amount` cannot be missing?

**Suggested answer:** (a) `-50`, because the expression evaluates to `FALSE`. `NULL` evaluates to `UNKNOWN` and does not violate `CHECK` by itself. (b) Add `NOT NULL` after handling missing-value records and reviewing business rules; adding `CHECK` alone is insufficient.

### Exercise 5. Conceptual Multiple Choice

Which statement is true?

A. `CHECK` always rejects every `NULL` value.

B. `CHECK` can replace `UNIQUE` if the expression is long enough.

C. In SQL, `CHECK` typically rejects a row when the expression evaluates to `FALSE`; `UNKNOWN` is accepted.

D. `CHECK (expires_at > CURRENT_TIMESTAMP)` guarantees every stored row remains unexpired over time.

**Answer:** **C**. The other three statements are false because they contradict three-valued logic, check scope, or the write-time evaluation nature of `CHECK`.

## 14. Key Takeaways

`CHECK` is well suited for **enforcing validity conditions on columns within a single row**, such as non-negative numbers, percentages within range, or chronological ordering between two columns. It helps maintain part of data integrity even when write operations originate from multiple programs.

When designing `CHECK`, keep four primary limitations in mind:

1. **`NULL`:** `UNKNOWN` expressions are still accepted; use `NOT NULL` if the value is mandatory.
2. **Row scope:** rules involving duplicates, references, aggregates, or overlaps across multiple rows require other constraints/mechanisms.
3. **Time and external dependencies:** `CHECK` does not re-evaluate automatically as the clock advances or external row data changes.
4. **Contention and transactions:** `CHECK` does not replace atomic operations, concurrency control, and business rules.

Understanding the exact role of `CHECK` is foundational for combining **data types, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, transactions, and application logic** into a reliable database design.
