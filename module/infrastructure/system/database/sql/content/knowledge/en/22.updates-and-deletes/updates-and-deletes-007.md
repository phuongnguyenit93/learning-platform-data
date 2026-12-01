# Deletion Across Dependent Relationships and Foreign Key Impact in SQL

In a relational database, a row rarely exists in isolation. A **customer** can have many **orders**; each order can have **line items**, **payments**, or **support tickets**. Consequently, deleting a customer is not merely `DELETE FROM customers WHERE customer_id = ...`. It raises a crucial question:

> How will rows **referencing that customer**, directly or indirectly, be handled when the customer row is deleted?

A **foreign key (FK)** defines the relationship between child and parent tables and can dictate what happens when the **referenced key** is deleted. Depending on the constraint, the DBMS may **reject the deletion**, **automatically delete dependent rows**, **set the foreign key to `NULL`**, or **set it to a valid default value**.

This lesson belongs to the **Updates and Deletes** chapter in the **Database SQL** module. Hands-on examples use **PostgreSQL**, emphasizing **previewing impact**, **deleting in the right order**, **safe transactions**, and **distinguishing policies across different foreign keys**. Differences across DBMSs are noted explicitly.

## 1. Looking from the Data Model: Parent Tables, Child Tables, and Foreign Keys

Suppose we have three tables:

```text
customers
  customer_id (PK)
       │
       │ orders.customer_id (FK)
       ▼
orders
  order_id (PK)
  customer_id (FK)
       │
       │ order_items.order_id (FK)
       ▼
order_items
  item_id (PK)
  order_id (FK)
```

- `customers` is the **parent table** for `orders`.
- `orders` is a **child table** of `customers`, and simultaneously a **parent table** for `order_items`.
- `order_items` is a child table of `orders`.
- `orders.customer_id` references `customers.customer_id`.
- `order_items.order_id` references `orders.order_id`.

An order row `(order_id = 101, customer_id = 1)` is valid only when customer `customer_id = 1` exists, aside from exceptions permitted by constraint configuration and transaction state. The DBMS uses foreign keys to prevent **orphan rows**.

### 1.1. Deleting a Parent Differs from Deleting a Child

Suppose:

```text
Customer An (customer_id = 1)
 ├─ Order 101
 │   ├─ Item 1001
 │   ├─ Item 1002
 │   └─ Payment 501
 └─ Order 102
     └─ Item 1003
```

Deleting **item 1001** does not necessarily affect order 101 or customer An: you are deleting a **child** row.

Deleting **order 101** affects the line items and payments whose FKs point to order 101. How they are handled depends on **each FK's `ON DELETE` policy**.

Deleting **customer An** runs into orders 101 and 102 referencing the customer; the operation may be blocked **before** deeper dependent rows are even reached.

### 1.2. The Policy Lives on the Child's Foreign Key

Example:

```sql
CREATE TABLE example_parent (
    id INTEGER PRIMARY KEY
);

CREATE TABLE example_child (
    id INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES example_parent(id)
        ON DELETE CASCADE
);
```

`ON DELETE CASCADE` is declared **on the child table's FK column/constraint**. Its meaning is:

> When deleting an `example_parent` row referenced by `parent_id`, the DBMS automatically deletes the corresponding `example_child` rows.

It does **not** mean deleting an `example_child` row deletes `example_parent`. The propagation direction is **from referenced entity (parent) to referencing entity (child)** when deleting the parent.

### 1.3. One Table Can Be Both Child and Parent

`orders` is a child of `customers`, yet a parent of `order_items`. Thus, deleting a customer who has orders can require handling a **multi-level dependency chain**.

There is no "check only one level" rule. Deleting one row can trigger effects across multiple edges of the relationship graph; conversely, **a single blocking FK** at any relevant level can cause the entire operation to be rejected.

## 2. Five Common ON DELETE Policies

Common choices:

| Policy | When Deleting a Referenced Parent Row | Primary Outcome |
|---|---|---|
| `NO ACTION` | Does not auto-modify child rows; checks constraint at check time | Usually **rejects** if still referenced; on DBMSs supporting deferrable constraints, checking can be deferred |
| `RESTRICT` | Blocks parent deletion while child rows reference it | **Immediate rejection** per restrictive semantics |
| `CASCADE` | Automatically deletes referencing child rows | **Cascading deletion** |
| `SET NULL` | Sets child FK column to `NULL` | **Keeps child row, removes link** |
| `SET DEFAULT` | Sets child FK column to its default value | **Keeps child row, reassigns link to default**, if default is valid |

These options are not inherently "good" or "bad": they reflect **data lifecycle semantics**.

For example:

- **Payments** may need retention for reconciliation, so they usually shouldn't auto-delete with an order without an explicit policy.
- **Order line items** may be modeled as strictly tied to the order lifecycle, making `CASCADE` appropriate in some systems.
- **Support tickets** may need to be preserved even after unlinking from a deleted customer, fitting `SET NULL` if business rules allow.
- **Customer tags** only have meaning while the customer exists, so `CASCADE` can fit.

**Note:** picking `CASCADE` does not automatically establish a lawful data retention or erasure policy. Consider auditing, archiving, data privacy, recovery, and business rules during schema design.

## 3. PostgreSQL Practice Model with Mixed Policies

We create six tables to observe real behavior:

```text
lesson278_customers
       │
       ├── RESTRICT ──► lesson278_orders
       │                       │
       │                       ├── CASCADE ──► lesson278_order_items
       │                       │
       │                       └── RESTRICT ─► lesson278_payments
       │
       ├── SET NULL ──► lesson278_support_tickets
       │
       └── CASCADE ───► lesson278_customer_tags
```

Labels on the arrows show the `ON DELETE` policy of the FK **on the right-hand table** when a parent row on the left is deleted.

### 3.1. Creating the Customers Table

```sql
CREATE TABLE lesson278_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

### 3.2. Orders: RESTRICT on Customer Delete

```sql
CREATE TABLE lesson278_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    ordered_on DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT lesson278_orders_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES lesson278_customers(customer_id)
        ON DELETE RESTRICT
);
```

If a customer has orders, deleting the customer is blocked by `lesson278_orders_customer_fk`.

Business meaning: **do not delete a customer while related orders exist**, unless orders are handled first.

### 3.3. Line Items: CASCADE on Order Delete

```sql
CREATE TABLE lesson278_order_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT lesson278_items_order_fk
        FOREIGN KEY (order_id)
        REFERENCES lesson278_orders(order_id)
        ON DELETE CASCADE
);
```

When an eligible order is deleted, its line items are automatically deleted.

`CASCADE` affects **strictly the child rows referencing the deleted parent row**; it does not wipe the entire `order_items` table.

### 3.4. Payments: RESTRICT on Order Delete

```sql
CREATE TABLE lesson278_payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    paid_amount NUMERIC(12, 2) NOT NULL CHECK (paid_amount > 0),
    CONSTRAINT lesson278_payments_order_fk
        FOREIGN KEY (order_id)
        REFERENCES lesson278_orders(order_id)
        ON DELETE RESTRICT
);
```

An order with payments cannot be deleted directly. You must first make a **business decision** regarding payments: keep records, refund, archive, transfer to an appropriate entity, or disallow deleting the order.

In the hands-on section, we will use **a test transaction with `ROLLBACK`** to demonstrate deletion order. That is not advice to delete payments in production.

### 3.5. Support Tickets: SET NULL on Customer Delete

```sql
CREATE TABLE lesson278_support_tickets (
    ticket_id INTEGER PRIMARY KEY,
    customer_id INTEGER,
    subject VARCHAR(200) NOT NULL,
    CONSTRAINT lesson278_tickets_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES lesson278_customers(customer_id)
        ON DELETE SET NULL
);
```

Column `customer_id` must **allow `NULL`** if `SET NULL` is intended.

Deleting the linked customer sets the ticket's `customer_id` to `NULL`, while keeping the ticket row and `subject`.

### 3.6. Customer Tags: CASCADE on Customer Delete

```sql
CREATE TABLE lesson278_customer_tags (
    tag_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    tag_name VARCHAR(50) NOT NULL,
    CONSTRAINT lesson278_tags_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES lesson278_customers(customer_id)
        ON DELETE CASCADE
);
```

When a customer is deleted, that customer's tag rows are automatically deleted.

### 3.7. Populating Data

```sql
INSERT INTO lesson278_customers (
    customer_id, customer_name, is_active
)
VALUES
    (1, 'An',   TRUE),
    (2, 'Bình', TRUE),
    (3, 'Chi',  TRUE),
    (4, 'Dũng', TRUE),
    (5, 'Hà',   TRUE);

INSERT INTO lesson278_orders (
    order_id, customer_id, ordered_on, amount
)
VALUES
    (101, 1, DATE '2026-11-01', 120000),
    (102, 1, DATE '2026-11-02', 200000),
    (103, 2, DATE '2026-11-03',  90000),
    (104, 3, DATE '2026-11-04',  80000),
    (105, 5, DATE '2026-11-05',  70000);

INSERT INTO lesson278_order_items (
    item_id, order_id, product_name, quantity
)
VALUES
    (1001, 101, 'Sách SQL', 2),
    (1002, 101, 'Bút', 1),
    (1003, 102, 'Bàn phím', 1),
    (1004, 103, 'Chuột', 1),
    (1005, 104, 'Vở', 4),
    (1006, 105, 'Sổ', 1);

INSERT INTO lesson278_payments (
    payment_id, order_id, paid_amount
)
VALUES
    (501, 101, 120000),
    (502, 103,  90000);

INSERT INTO lesson278_support_tickets (
    ticket_id, customer_id, subject
)
VALUES
    (901, 1, 'Order support'),
    (902, 2, 'Payment inquiry'),
    (903, 4, 'Update info');

INSERT INTO lesson278_customer_tags (
    tag_id, customer_id, tag_name
)
VALUES
    (701, 1, 'VIP'),
    (702, 1, 'ONLINE'),
    (703, 2, 'NEW'),
    (704, 4, 'TRIAL');
```

IDs are fixed for easy tracking. This is **synthetic data**, not real customer information.

### 3.8. Dataset Relationship Summary Table

| Customer | Orders | Order Items | Payments | Support Tickets | Tags |
|---|---|---|---|---|---|
| An (1) | 101, 102 | 1001, 1002, 1003 | 501 | 901 | 701, 702 |
| Bình (2) | 103 | 1004 | 502 | 902 | 703 |
| Chi (3) | 104 | 1005 | None | None | None |
| Dũng (4) | None | None | None | 903 | 704 |
| Hà (5) | 105 | 1006 | None | None | None |

Dataset design:

- An and Bình **have orders with payments**, creating multi-level blocking dependencies.
- Chi and Hà have orders **without payments**, letting us test order deletion with cascading line items.
- Dũng **has no orders**, yet has a `SET NULL` support ticket and a `CASCADE` tag.

## 4. Deleting a Parent with RESTRICT: Why Is It Rejected?

Consider:

```sql
-- DO NOT run as an actual delete step; this illustrates
-- a DELETE that will fail on the untouched sample data.
DELETE FROM lesson278_customers
WHERE customer_id = 1;
```

An has orders 101 and 102. FK `lesson278_orders.customer_id` specifies `ON DELETE RESTRICT`. PostgreSQL rejects deleting customer An because orders still reference `customer_id = 1`.

Meaning:

> The system cannot leave orders 101 and 102 holding `customer_id = 1` once customer 1 is gone, since the rule forbids auto-deleting or altering the link.

**`ON DELETE RESTRICT` never auto-deletes orders or sets `customer_id` to `NULL`.** It blocks invalid operations.

### 4.1. Why Might Testing Inside a Transaction Still Require ROLLBACK?

Running a constraint-violating `DELETE` **inside a PostgreSQL transaction** puts the transaction into an aborted state. Subsequent commands fail until `ROLLBACK` (or rolling back to a valid savepoint).

Example merely illustrating error sequence:

```sql
-- Do not run this block unless intentionally provoking an error.
BEGIN;
DELETE FROM lesson278_customers WHERE customer_id = 1;
-- FK error occurs: must ROLLBACK, do not proceed as if no error happened.
ROLLBACK;
```

To inspect SQL safely, use **`SELECT` to preview dependencies** before running a `DELETE` known to fail.

### 4.2. Never Disable FKs Just to "Make Deletion Work"

Disabling foreign key checks, disabling triggers, or swapping storage settings just to force deletion creates **orphan rows**, inconsistent data, and audit failures. Such measures may only be considered in tightly controlled migration/admin procedures with post-verification, never as a default fix for a blocked `DELETE`.

## 5. Deleting an Order: CASCADE and RESTRICT Can Coexist

Order 101 has:

- Two `order_items` rows: 1001 and 1002, FK `ON DELETE CASCADE`.
- One `payments` row: 501, FK `ON DELETE RESTRICT`.

If you run:

```sql
-- Will be blocked by payment 501 on untouched sample data.
DELETE FROM lesson278_orders
WHERE order_id = 101;
```

PostgreSQL must enforce **all related constraints** together. Having `CASCADE` from orders to line items is not enough to delete order 101; the payment FK still blocks it.

### 5.1. Order 102 Has No Payments

Order 102 has item 1003 and no payments. Under the schema:

- Deleting order 102 **is allowed**.
- The DBMS automatically deletes item 1003.
- Customer An remains.
- Order 101 and its items/payment remain.

Test in a transaction and roll back:

```sql
BEGIN;

DELETE FROM lesson278_orders
WHERE order_id = 102
RETURNING order_id, customer_id;

SELECT *
FROM lesson278_order_items
WHERE order_id = 102;

SELECT *
FROM lesson278_customers
WHERE customer_id = 1;

ROLLBACK;
```

Inside the transaction:

- `DELETE ... RETURNING` returns order 102.
- Querying line items for order 102 returns zero rows due to `CASCADE`.
- Customer An still exists.

After `ROLLBACK`, both order 102 and item 1003 return to their pre-test state.

**Note:** `DELETE ... RETURNING` on the orders table returns only rows directly deleted from `lesson278_orders`; it **does not automatically list cascaded child items**. To record full impact, preview beforehand or use proper audit mechanisms.

## 6. Deleting Bottom-Up: Dependency Order

When parent–child relationships use blocking policies like `RESTRICT` or immediate `NO ACTION`, a common strategy is **handling dependent child rows first, then deleting the parent**.

For customer An:

```text
lesson278_payments (501)
          │ delete first, if business rules permit
          ▼
lesson278_orders (101, 102)
          │ deleting orders auto-CASCADEs items
          ▼
lesson278_customers (1)
          │ deleting customer auto-CASCADEs tags
          │                   SET NULLs tickets
          ▼
         Done
```

Not every relationship requires manual child deletion. Specifically:

- `payments → orders`: **blocks**; in the practice example, payments must be handled first.
- `order_items → orders`: **CASCADE**; handled automatically when orders are deleted.
- `orders → customers`: **RESTRICT**; orders must be handled before the customer.
- `customer_tags → customers`: **CASCADE**; tags auto-delete when customer is deleted.
- `support_tickets → customers`: **SET NULL**; tickets kept, reference cleared.

### 6.1. Delete by Specific Key, Never Forget WHERE

Dangerous statement:

```sql
-- WARNING: deletes all payment rows; do not run.
DELETE FROM lesson278_payments;
```

To keep scope accurate, restrict to the specific customer. PostgreSQL `DELETE ... USING` example:

```sql
DELETE FROM lesson278_payments AS p
USING lesson278_orders AS o
WHERE p.order_id = o.order_id
  AND o.customer_id = 1;
```

Here, the query targets only payments of **orders belonging to customer 1**, not all payments.

Alternative using `EXISTS`:

```sql
DELETE FROM lesson278_payments AS p
WHERE EXISTS (
    SELECT 1
    FROM lesson278_orders AS o
    WHERE o.order_id = p.order_id
      AND o.customer_id = 1
);
```

Both produce the same result for this relationship. `DELETE ... USING` is PostgreSQL syntax; other DBMSs use different syntax for joined deletes.

### 6.2. Never Delete Real Payment Data Just to "Clear" an FK

Deleting payments above is **strictly for the practice dataset**. In production systems, transactions and payments are governed by strict retention, reconciliation, and audit rules. If payments must be kept, the right policy may be **forbidding customer/order deletion**, **archiving data**, or **redesigning references per requirements**, rather than simply deleting payments first.

## 7. Previewing the Full Impact Scope of a Delete Request

Before deleting customer An, inspect **which rows will disappear or change**.

### 7.1. Counting per Table

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM lesson278_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS orders_count,
    (
        SELECT COUNT(*)
        FROM lesson278_order_items AS i
        JOIN lesson278_orders AS o
            ON o.order_id = i.order_id
        WHERE o.customer_id = c.customer_id
    ) AS items_count,
    (
        SELECT COUNT(*)
        FROM lesson278_payments AS p
        JOIN lesson278_orders AS o
            ON o.order_id = p.order_id
        WHERE o.customer_id = c.customer_id
    ) AS payments_count,
    (
        SELECT COUNT(*)
        FROM lesson278_support_tickets AS t
        WHERE t.customer_id = c.customer_id
    ) AS tickets_count,
    (
        SELECT COUNT(*)
        FROM lesson278_customer_tags AS g
        WHERE g.customer_id = c.customer_id
    ) AS tags_count
FROM lesson278_customers AS c
WHERE c.customer_id = 1;
```

For customer An:

| orders_count | items_count | payments_count | tickets_count | tags_count |
|---:|---:|---:|---:|---:|
| 2 | 3 | 1 | 1 | 2 |

These are **related row counts**, not a "delete everything" plan. Check each FK's policy:

| Table Related to An | Row Count | Expected Model Impact If Customer Is Deleted After Resolving Blockers |
|---|---:|---|
| `lesson278_orders` | 2 | Must be handled/deleted first due to `RESTRICT` |
| `lesson278_order_items` | 3 | Auto-deleted when related orders are deleted |
| `lesson278_payments` | 1 | Blocks order deletion; needs explicit decision |
| `lesson278_support_tickets` | 1 | Ticket kept, `customer_id` changed to `NULL` |
| `lesson278_customer_tags` | 2 | Auto-deleted when customer is deleted |

### 7.2. Listing Specific Keys Before Operating

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.amount
FROM lesson278_orders AS o
WHERE o.customer_id = 1
ORDER BY o.order_id;
```

Result: orders 101 and 102.

```sql
SELECT
    p.payment_id,
    p.order_id,
    p.paid_amount
FROM lesson278_payments AS p
JOIN lesson278_orders AS o
    ON o.order_id = p.order_id
WHERE o.customer_id = 1
ORDER BY p.payment_id;
```

Result: payment 501.

```sql
SELECT
    i.item_id,
    i.order_id,
    i.product_name
FROM lesson278_order_items AS i
JOIN lesson278_orders AS o
    ON o.order_id = i.order_id
WHERE o.customer_id = 1
ORDER BY i.item_id;
```

Result: 1001, 1002, 1003.

Always verify **both keys and row counts** before running `DELETE` on valuable data. `WHERE customer_id = 1` fits practice data, while in production `customer_id` must come from an authenticated and authorized request.

### 7.3. One Table Can Be Referenced Along Multiple Paths

In large schemas, the same entity can be referenced from many tables; counting only direct children is insufficient. For example, an order may also have **shipments**, **receipts**, **payment logs**, **ledger entries**, and **loyalty points**. Each FK has its own policy.

When planning a deletion, inspect the **full dependency graph**, not just the tables your current query joins. A blocking FK on an overlooked branch will still fail the delete.

## 8. Practicing Multi-Level Deletion in One Transaction with ROLLBACK

We test deleting customer An and related rows following the **schema's policies**, using `ROLLBACK` to preserve the sample data.

**Warning:** this performs real deletions **inside a practice transaction**. Run only on a test database. Although `ROLLBACK` reverts transactional table edits, triggers with external side effects or integrated services may behave differently. Never run trial transactions like this on production data without understanding all side effects.

```sql
BEGIN;

-- Step 1: handle payments for customer An's orders.
-- On the sample data, this deletes payment_id = 501.
DELETE FROM lesson278_payments AS p
USING lesson278_orders AS o
WHERE p.order_id = o.order_id
  AND o.customer_id = 1
RETURNING p.payment_id, p.order_id;

-- Step 2: delete An's two orders.
-- Items of orders 101/102 auto-delete via ON DELETE CASCADE.
DELETE FROM lesson278_orders
WHERE customer_id = 1
RETURNING order_id, customer_id;

-- Step 3: no orders reference An anymore, so customer can be deleted.
-- Tags 701/702 auto-CASCADE; ticket 901 gets SET NULL.
DELETE FROM lesson278_customers
WHERE customer_id = 1
RETURNING customer_id, customer_name;

-- Observe effects before rolling back.
SELECT
    ticket_id,
    customer_id,
    subject
FROM lesson278_support_tickets
WHERE ticket_id = 901;

SELECT COUNT(*) AS remaining_items_of_deleted_orders
FROM lesson278_order_items
WHERE order_id IN (101, 102);

SELECT COUNT(*) AS remaining_tags_of_an
FROM lesson278_customer_tags
WHERE customer_id = 1;

ROLLBACK;
```

### 8.1. Expected Results Inside the Transaction

After the three deletes, **before `ROLLBACK`**:

- Customer An `customer_id = 1` is gone from `lesson278_customers`.
- Orders 101 and 102 are gone.
- Items 1001, 1002, 1003 were deleted via `CASCADE` from orders.
- Payment 501 was manually deleted.
- Tags 701, 702 were deleted via `CASCADE` from customer.
- Ticket 901 **still exists**, with `customer_id = NULL` due to `SET NULL`.
- Bình, Chi, Dũng, Hà and all unrelated rows remain intact.

### 8.2. After ROLLBACK

`ROLLBACK` undoes all transactional changes of the three `DELETE` statements and all FK actions triggered inside the transaction:

- Customer An is back.
- Orders 101, 102 and their items are back.
- Payment 501 is back.
- Tags 701, 702 are back.
- Ticket 901 again has `customer_id = 1`.

In PostgreSQL, FK cascade/set-null actions are part of the transaction's execution and roll back together with it.

### 8.3. Why Not Delete the Customer First?

`orders.customer_id` uses `RESTRICT`, so deleting the customer first is blocked by existing orders. `payments.order_id` also uses `RESTRICT`, so deleting order 101 before handling payment 501 is also blocked.

The order inside the test transaction mirrors **the dependency direction of blocking FKs**. `CASCADE`/`SET NULL` relationships are handled automatically by the DBMS per declared constraints.

## 9. Example Deleting a Customer Without Orders: Direct CASCADE and SET NULL

Dũng (customer 4) has no orders, yet has:

- Support ticket 903: `ON DELETE SET NULL`.
- Tag 704: `ON DELETE CASCADE`.

No orders block deleting this customer.

```sql
BEGIN;

DELETE FROM lesson278_customers
WHERE customer_id = 4
RETURNING customer_id, customer_name;

SELECT ticket_id, customer_id
FROM lesson278_support_tickets
WHERE ticket_id = 903;

SELECT *
FROM lesson278_customer_tags
WHERE tag_id = 704;

ROLLBACK;
```

Results inside the transaction:

- `DELETE ... RETURNING` returns Dũng.
- Ticket 903 still exists with `customer_id NULL`.
- Tag 704 is gone.
- No orders or payments are deleted by this request.

After `ROLLBACK`, the sample dataset returns to its initial state.

**Attention:** "customer has no orders" does not mean "deleting the customer has no side effects." Tickets and tags are still impacted per FK policies.

## 10. ON DELETE CASCADE: Multi-Level Propagation

Given a chain:

```text
A (parent)
  └── B (child of A, ON DELETE CASCADE)
        └── C (child of B, ON DELETE CASCADE)
```

Deleting row A causes the DBMS to auto-delete related B rows; deleting B then auto-deletes related C rows. This is **multi-level cascading deletion**.

However, if:

```text
A --CASCADE--> B --RESTRICT--> C
```

and B has referencing C rows, deleting A will be rejected because deleting B must satisfy C's FK. Never assume a top-level `CASCADE` overrides downstream blocking FKs.

### 10.1. CASCADE Follows Reference Keys, Not Matching Names

Suppose `order_items.order_id` references `orders.order_id`. Deleting order 102 cascades only to items with `order_id = 102`. An item with the same `product_name` on order 103 **is not deleted just because the product name matches**.

FKs operate on **referenced key values**, never guessing from descriptive columns.

### 10.2. CASCADE Is Not Appropriate for All Data Types

Examples requiring caution before enabling cascade:

- Financial transactions / ledger entries required for auditing.
- Delivery proofs, issued invoices, or legal records.
- Events referenced by multiple external systems via business IDs.
- Activity history needed for incident investigation.
- Data subject to mandatory retention periods.

In such systems, `RESTRICT` FKs or an archive model are usually safer. **Design data lifecycles first, then choose `ON DELETE` behaviors.**

## 11. ON DELETE SET NULL: Keep Child, Sever Link

With `lesson278_support_tickets`, a support ticket can outlive a deleted customer.

```sql
CONSTRAINT lesson278_tickets_customer_fk
    FOREIGN KEY (customer_id)
    REFERENCES lesson278_customers(customer_id)
    ON DELETE SET NULL
```

When the customer is deleted:

```text
Before:
ticket_id = 903
customer_id = 4
subject = 'Update info'

After:
ticket_id = 903
customer_id = NULL
subject = 'Update info'
```

### 11.1. The FK Column Must Allow NULL

If the child table defines:

```sql
customer_id INTEGER NOT NULL
```

while its FK specifies `ON DELETE SET NULL`, setting `customer_id = NULL` conflicts with `NOT NULL` when executed on a linked child row. A DBMS might allow creating certain schema combinations, only for deletion to fail at runtime. Proper design makes column nullability **match the "unlinked" state**.

### 11.2. NULL Does Not Mean Complete Erasure of Personal Data

A ticket may still contain identifying details in `subject`, descriptions, or attachments. `SET NULL` removes only the **FK link**; it does not guarantee full anonymization or compliance with privacy erasure requests.

When business rules require keeping tickets while removing personal identifiers, identify **every relevant field and system** that must be scrubbed.

### 11.3. Querying After SET NULL

```sql
SELECT ticket_id, subject
FROM lesson278_support_tickets
WHERE customer_id IS NULL;
```

After successfully deleting a customer with tickets (before rolling back), this finds tickets currently **unlinked from any customer**. Still, never assume every ticket with `customer_id IS NULL` came from a deletion; ticket creation itself might allow `NULL` initially.

## 12. ON DELETE SET DEFAULT: Reassigning to a Valid Default Value

`SET DEFAULT` is not simply "parking unparented rows." The resulting default value must still satisfy the FK.

To illustrate, consider a **classification group** model where fallback group `group_id = 0` always exists.

```sql
CREATE TABLE lesson278_groups (
    group_id INTEGER PRIMARY KEY,
    group_name VARCHAR(100) NOT NULL
);

CREATE TABLE lesson278_group_members (
    member_id INTEGER PRIMARY KEY,
    group_id INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT lesson278_members_group_fk
        FOREIGN KEY (group_id)
        REFERENCES lesson278_groups(group_id)
        ON DELETE SET DEFAULT
);

INSERT INTO lesson278_groups (group_id, group_name)
VALUES
    (0, 'Uncategorized'),
    (10, 'Group A');

INSERT INTO lesson278_group_members (member_id, group_id)
VALUES
    (2001, 10),
    (2002, 10);
```

Try deleting group 10:

```sql
BEGIN;

DELETE FROM lesson278_groups
WHERE group_id = 10
RETURNING group_id, group_name;

SELECT member_id, group_id
FROM lesson278_group_members
ORDER BY member_id;

ROLLBACK;
```

Inside the transaction, members 2001 and 2002 move from `group_id = 10` to `group_id = 0`, because `0` is the default and **exists** in the parent table.

### 12.1. What Happens If the Default Has No Parent Row?

If `DEFAULT 0` is set, yet `lesson278_groups` **has no row with `group_id = 0`**, resetting child rows to 0 violates the FK. `SET DEFAULT` **does not bypass** referential integrity.

Even when the default row exists initially, operational rules must protect the fallback parent row from accidental deletion.

### 12.2. Do Not Use a "Default Group" When Business Logic Forbids It

If deleting a project should never silently reassign all tasks to "Other Project," `SET DEFAULT` will distort ownership. Choose a default representing a **defined, valid state**, never just a trick to dodge foreign key errors.

## 13. RESTRICT and NO ACTION Are Not Completely Identical in PostgreSQL

Many systems default to `NO ACTION` when `ON DELETE` is omitted. In PostgreSQL, the key difference between `NO ACTION` and `RESTRICT` is **whether constraint checking can be deferred**.

### 13.1. Default NO ACTION Is Still Checked Immediately

Example:

```sql
FOREIGN KEY (parent_id)
REFERENCES parent_table(id)
ON DELETE NO ACTION
```

If the FK **is not declared `DEFERRABLE`**, deleting a parent while children reference it is still rejected. For a single delete statement, it looks identical to `RESTRICT`.

### 13.2. NO ACTION Can Be Combined with DEFERRABLE

In PostgreSQL, you can allow **temporary FK violations within a transaction**, as long as relationships are valid again by the time constraints are checked at transaction end or when explicitly checked.

Standalone example:

```sql
CREATE TABLE lesson278_deferred_parents (
    parent_id INTEGER PRIMARY KEY
);

CREATE TABLE lesson278_deferred_children (
    child_id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL,
    CONSTRAINT lesson278_deferred_child_fk
        FOREIGN KEY (parent_id)
        REFERENCES lesson278_deferred_parents(parent_id)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO lesson278_deferred_parents (parent_id)
VALUES (10);

INSERT INTO lesson278_deferred_children (child_id, parent_id)
VALUES (100, 10);
```

Now test "delete parent first, delete child second" **within the same transaction**:

```sql
BEGIN;

SET CONSTRAINTS lesson278_deferred_child_fk DEFERRED;

-- Temporarily child 100 still references parent 10.
DELETE FROM lesson278_deferred_parents
WHERE parent_id = 10;

-- Resolve the reference before transaction ends.
DELETE FROM lesson278_deferred_children
WHERE child_id = 100;

COMMIT;
```

By transaction end, no child row references the deleted parent, so the relationship is valid. `DEFERRABLE` plus `SET CONSTRAINTS ... DEFERRED` enables such intermediate states.

**Note:** this example **actually commits deletions on the two newly created test tables**. Run it only in a learning environment. To observe without saving, replace `COMMIT` with `ROLLBACK`.

### 13.3. RESTRICT Cannot Be Deferred This Way

`ON DELETE RESTRICT` in PostgreSQL **cannot defer the RESTRICT check like `NO ACTION`**. Even if a constraint carries deferrable attributes, the `RESTRICT` deletion action retains immediate-blocking semantics.

Comparison:

| Scenario | `NO ACTION` | `RESTRICT` |
|---|---|---|
| Non-deferred FK, child references parent | Parent delete blocked | Parent delete blocked |
| Deferrable FK currently deferred | Can temporarily delete parent, then fix/delete child before check | Cannot temporarily bypass RESTRICT action this way |
| Leaving orphan references after COMMIT | **Forbidden** | **Forbidden** |

**Deferrable does not allow invalid committed data.** It only shifts **check timing**, under DBMS-supported conditions.

### 13.4. Watch DDL and Behaviors Across Other DBMSs

SQL Server and MySQL/InnoDB have different foreign-key checking rules from PostgreSQL; never assume `NO ACTION DEFERRABLE` works with identical syntax and behavior everywhere. Later sections compare key differences.

## 14. Conditional Deletion via Subqueries or JOIN

Instead of deleting a single specific ID, a requirement might say "delete all unpaid orders created before date X" or "delete child rows belonging to selected parents."

**First define the scope with `SELECT`.**

### 14.1. Previewing Orders by Customer

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.ordered_on,
    o.amount
FROM lesson278_orders AS o
WHERE o.customer_id IN (1, 3)
ORDER BY o.customer_id, o.order_id;
```

On the sample data, this returns orders 101, 102, and 104.

To delete those orders, **you cannot look only at the orders set**: order 101 has payment 501 blocking deletion. Having the right filter condition does not guarantee deletion is permitted.

### 14.2. DELETE with EXISTS

```sql
-- Syntax illustration: resolve blocking FKs before running.
DELETE FROM lesson278_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM lesson278_customers AS c
    WHERE c.customer_id = o.customer_id
      AND c.customer_name = 'Chi'
);
```

`EXISTS` checks each order to see if its customer is named Chi. In the sample data, customer Chi has ID 3 and order 104, which has no payments so it can be deleted; item 1005 cascades.

However, `customer_name` **is not unique** in the schema. In a system with two customers sharing a name, this query hits a wider scope than intended. For risky deletes, filter by **verified stable keys** rather than display names.

### 14.3. DELETE USING in PostgreSQL

```sql
BEGIN;

DELETE FROM lesson278_orders AS o
USING lesson278_customers AS c
WHERE o.customer_id = c.customer_id
  AND c.customer_id = 3
RETURNING o.order_id;

ROLLBACK;
```

This illustrates **joined deletion** in PostgreSQL. Order 104 is test-deleted, item 1005 cascades, and customer Chi remains. `ROLLBACK` undoes the operation.

### 14.4. Avoiding Broad Deletion from Missing Join Predicates

Wrong:

```sql
-- WARNING: dangerous example; do not run.
DELETE FROM lesson278_orders AS o
USING lesson278_customers AS c
WHERE c.customer_id = 3;
```

`o.customer_id = c.customer_id` is missing. If customer 3 exists, `c.customer_id = 3` is true for one row in `c` and pulls **every order in the target table** into deletion scope, depending on related structures. Even if another FK blocks it afterward, the query's scope is severely broken.

**Every DELETE using JOIN/USING must be double-checked for join predicates.**

## 15. Multi-Level Deletion: General Order and Sample Schema Order

With multiple blocking FKs, picture tables as a **directed graph**:

```text
parent ──(referenced by)──► child
```

For blocking relationships, child rows must stop referencing parent rows by check time. In an acyclic dependency model with immediate checks, manual deletion typically proceeds **from deepest child tables up to parent tables**.

Example:

```text
Customer
  └─ Order
       └─ Payment
            └─ PaymentAllocation
```

If all FKs are `RESTRICT`, deleting a Customer requires handling in order:

1. `PaymentAllocation`.
2. `Payment`.
3. `Order`.
4. `Customer`.

With `CASCADE` on some edges, the DBMS handles those levels automatically; with `SET NULL`, certain child rows are preserved with cleared keys.

### 15.1. Not Every FK-Linked Table Should Be Deleted

If policy says keep `support_tickets` and unlink the customer, `SET NULL` accomplishes that. Deleting all tickets just because they have an FK to customers would be a **business-wrong deletion**.

A deletion plan should state clearly:

| Relationship | Policy | Planned Manual Action |
|---|---|---|
| Payments → Orders | RESTRICT | Decide whether to keep/transfer/archive/delete payments per separate process |
| OrderItems → Orders | CASCADE | No manual delete needed when deleting orders, but preview row counts |
| Orders → Customers | RESTRICT | Handle orders before deleting customer |
| SupportTickets → Customers | SET NULL | Do not delete tickets; watch for personal info in ticket content |
| CustomerTags → Customers | CASCADE | Auto-deleted when customer is deleted |

### 15.2. Dependency Cycles Complicate the Plan

Two tables can reference each other, or a table can have a self-referencing FK. With cycles, a simple "delete all children before parents" order may not exist.

Depending on the model, solutions include:

- Redesigning unnecessary constraints.
- Allowing certain FKs to temporarily become `NULL` and updating links before deletion.
- Using `NO ACTION DEFERRABLE` on supporting DBMSs and resolving references before commit.
- Using controlled cascades when data lifecycles align.
- Executing multi-step transactions with explicit verification rules.

**Never treat disabling FKs as the default answer to dependency cycles.** Schema changes and deferred checks must be evaluated for operational impact.

## 16. Self-Referencing Foreign Keys: Deleting Parent–Child Trees in One Table

A classic example is an `employees` table whose `manager_id` points back to `employees.employee_id`:

```sql
CREATE TABLE lesson278_employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    manager_id INTEGER,
    CONSTRAINT lesson278_employee_manager_fk
        FOREIGN KEY (manager_id)
        REFERENCES lesson278_employees(employee_id)
        ON DELETE SET NULL
);
```

Sample data:

```sql
INSERT INTO lesson278_employees (
    employee_id, employee_name, manager_id
)
VALUES
    (1, 'Director', NULL),
    (2, 'Manager A', 1),
    (3, 'Manager B', 1),
    (4, 'Staff C', 2);
```

Delete the director `employee_id = 1` in a test transaction:

```sql
BEGIN;

DELETE FROM lesson278_employees
WHERE employee_id = 1
RETURNING employee_id, employee_name;

SELECT
    employee_id,
    employee_name,
    manager_id
FROM lesson278_employees
ORDER BY employee_id;

ROLLBACK;
```

Inside the transaction, the director row is gone; employees 2 and 3 remain with `manager_id = NULL`. Employee 4 still has `manager_id = 2` because manager 2 was not deleted.

If the self-referencing FK used `ON DELETE CASCADE` instead of `SET NULL`, deleting the director could cascade-delete subordinates down the management tree—even across multiple levels. That is usually **wrong for HR data**, though it can fit certain temporary component trees.

**In tree structures, clarify whether "deleting a parent node" means removing the node, promoting children upward, splitting the tree, or deleting the entire subtree.** The FK policy must match that intent.

## 17. When Not to Physically Delete: Soft Delete

Many systems choose **logical deletion** (*soft delete*) instead of `DELETE`:

```sql
UPDATE lesson278_customers
SET is_active = FALSE
WHERE customer_id = 1;
```

This does not delete the `customers` row, so:

- Orders can still reference `customer_id = 1`.
- FKs do not trigger `ON DELETE` actions.
- Support tickets and tags retain their links.
- Applications can **hide** the customer from active lists using `WHERE is_active = TRUE`.

### 17.1. Soft Delete Is Not Complete Data Erasure

Data remains in tables and backups/archives. Soft delete works well for preserving transaction history, yet **does not replace data erasure or anonymization workflows** when business or legal regulations mandate actual removal.

### 17.2. Drawbacks of Soft Delete

- Every "active list" query must consistently filter `is_active` or deletion timestamp.
- `UNIQUE` constraints may still block creating a new record with matching fields even after the old one is marked deleted.
- Dependent data needs clear rules: should orders of inactive customers still display?
- Aggregate reports and permissions must stay consistent with logical deletion state.
- When physical purging is eventually needed after retention expires, the FK graph must still be handled properly.

PostgreSQL offers **partial unique indexes** to enforce uniqueness only on non-deleted rows; still, that is a separate schema choice and does not solve every lifecycle issue on its own.

### 17.3. Soft Delete Example in a Transaction

```sql
BEGIN;

UPDATE lesson278_customers
SET is_active = FALSE
WHERE customer_id = 1
RETURNING customer_id, customer_name, is_active;

-- An's orders still exist because no DELETE ran.
SELECT COUNT(*) AS remaining_orders
FROM lesson278_orders
WHERE customer_id = 1;

ROLLBACK;
```

Inside the transaction, customer An is marked inactive; orders 101 and 102 remain. After `ROLLBACK`, `is_active` returns to TRUE.

## 18. TRUNCATE Is Not Conditional DELETE

`DELETE FROM table WHERE ...` removes **rows matching the condition**.

`TRUNCATE TABLE` empties **an entire table** and has different FK checking and behavior. In PostgreSQL, if a table is referenced by FKs from other tables, `TRUNCATE` is rejected unless all referencing tables are included or appropriate options are used.

Dangerous example:

```sql
-- WARNING: DO NOT run on important data.
TRUNCATE TABLE lesson278_customers CASCADE;
```

In PostgreSQL, `TRUNCATE ... CASCADE` expands to **all tables referencing the truncated table**, not merely "child rows belonging to one specific customer." This differs drastically from `DELETE ... WHERE customer_id = 1`.

Distinguish:

| Property | `DELETE ... WHERE` | `TRUNCATE ... CASCADE` (PostgreSQL) |
|---|---|---|
| Select specific rows by condition | Yes | No |
| Follows `ON DELETE` FK actions | Yes | Truncate uses its own rules; not equivalent to row-level DELETE |
| Risk of emptying entire other tables | Bound by delete policy and row scope | **Yes**, when cascading to referencing tables |
| Suitable for deleting one customer and related data | Yes, when designed properly | **No** |
| Requires checking triggers and specific behavior | Yes | Yes; differs from DELETE |

Never use `TRUNCATE CASCADE` to "fix a customer FK delete error" when the intent is deleting one specific customer. The blast radius can be catastrophic.

## 19. Safe Queries: With WHERE, Parameters, and Authorization

### 19.1. Never Forget WHERE

```sql
-- WARNING: deletes entire table; do not run.
DELETE FROM lesson278_customers;
```

This targets all customers. FKs may block part or all of the statement, yet **never treat FKs as a safety net against missing WHERE clauses**: customers without orders will still be deleted, and tags/tickets will be affected.

Good habits:

1. Write `SELECT` with the exact same `WHERE` condition.
2. Inspect row counts and keys.
3. Only then switch to `DELETE`.
4. Check `RETURNING` or affected row counts.

### 19.2. Use Parameters Instead of String Concatenation

In Java/JDBC applications, use `PreparedStatement`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

String sql = """
    DELETE FROM lesson278_customers
    WHERE customer_id = ?
    RETURNING customer_id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println("Deleted customer: " + rs.getInt(1));
        }
    }
}
```

This Java snippet is a PostgreSQL JDBC example because it uses `RETURNING`. In real systems, **execute only after resolving blocking FKs**, verifying user permissions, and confirming the target customer. `PreparedStatement` safely binds parameters, yet **does not enforce deletion policy on its own**.

### 19.3. Checking Affected Row Counts

When deleting by primary key:

```sql
DELETE FROM lesson278_customers
WHERE customer_id = 999999
RETURNING customer_id;
```

if no such customer exists, PostgreSQL returns **0 `RETURNING` rows**. That is not necessarily a SQL error; the application must decide how to handle "not found."

When deleting one exact customer, distinguish:

- Exactly **1 customer** deleted.
- No matching customer.
- Rejected by FK.
- Rejected by access permissions.
- Other transaction error.

Never equate "the command ran without error" with business success.

### 19.4. Delete Permissions

An application may have `SELECT` privilege without `DELETE` privilege. Beyond SQL privileges, business logic must verify the requester **is authorized to delete that specific customer**. Never skip authentication/authorization checks simply because the SQL `DELETE` has the right predicates.

## 20. Concurrency: Previewing Does Not Lock the World

A workflow might:

1. `SELECT` to count a customer's orders.
2. See zero orders.
3. Prepare `DELETE` to remove the customer.

Between step 1 and step 3, however, another transaction can **insert a new order** referencing that customer.

Thus, preview `SELECT` is necessary to understand impact, yet **does not guarantee data stays unchanged** until deletion. FKs and DBMS locking/transaction mechanisms must still guard consistency.

### 20.1. Why Foreign Keys Matter Under Concurrent Transactions

FKs do more than check static values. The DBMS coordinates concurrent operations such as:

- One transaction deleting a parent row.
- Another transaction inserting a child row referencing that parent.
- Another transaction updating a child row's FK value.

Depending on the DBMS, operations may wait, fail, or serialize to preserve final integrity. Never design applications assuming two consecutive `SELECT`s observe an immutable world.

### 20.2. Transactions and SELECT ... FOR UPDATE

In PostgreSQL, you can lock the customer row before processing:

```sql
BEGIN;

SELECT customer_id, customer_name
FROM lesson278_customers
WHERE customer_id = 1
FOR UPDATE;

-- Then identify and handle dependencies inside the same transaction.
-- For example, proceed with planned DELETEs, or ROLLBACK.

ROLLBACK;
```

Locking the parent row helps coordinate related concurrent edits, yet **is not a magic shield stopping all changes across all child tables in every configuration**. Analyze isolation levels, lock types, lock ordering, and actual deletion plans.

### 20.3. Deadlocks Can Happen

Two transactions deleting/updating related tables while acquiring locks in opposite orders can cause a **deadlock**. The DBMS typically detects it and aborts one transaction. A consistent **locking and operation ordering** strategy lowers risk, though it cannot promise zero deadlocks.

In real applications, implement **retry logic for retriable transaction failures** where appropriate while avoiding duplicating external side effects.

## 21. Foreign Key Indexes and Checking/Deletion Cost

When deleting a parent row, the DBMS must check whether child rows reference it, or locate them to run `CASCADE`/`SET NULL`.

In PostgreSQL, declaring an FK **does not automatically create an index on the child-side FK column** in general. The parent-side PK/unique column usually already has an index, while the child side may need one explicitly.

For the lesson model:

```sql
CREATE INDEX lesson278_orders_customer_idx
    ON lesson278_orders (customer_id);

CREATE INDEX lesson278_items_order_idx
    ON lesson278_order_items (order_id);

CREATE INDEX lesson278_payments_order_idx
    ON lesson278_payments (order_id);

CREATE INDEX lesson278_tickets_customer_idx
    ON lesson278_support_tickets (customer_id);

CREATE INDEX lesson278_tags_customer_idx
    ON lesson278_customer_tags (customer_id);
```

These indexes can help:

- Look up orders by `customer_id` to check `RESTRICT` on customer delete.
- Look up items by `order_id` to execute cascades on order delete.
- Look up payments by `order_id` to check blocking FKs on order delete.
- Look up tickets/tags by `customer_id` to unlink or cascade per policy.

**However:** indexes consume disk space and add write overhead. On tiny practice tables of a few rows, they show no noticeable speedup. In production, choose indexes based on **table sizes, delete frequency, query patterns, and execution plans**.

### 21.1. FKs Ensure Integrity, Not Automatically Fast Deletes

An FK can keep data completely valid while making parent deletes slow if the DBMS has to scan huge child tables lacking proper indexes.

For high-volume deletes, monitor:

- Number of related child rows.
- Number of tables and cascade levels.
- Indexes on child keys.
- Triggers fired on delete/update.
- WAL/redo/transaction log volume and lock hold times.
- Impact on concurrent queries and transactions.

### 21.2. Never Assume Cascade Is "One Cheap Command"

A single statement:

```sql
DELETE FROM lesson278_customers
WHERE customer_id = 4;
```

can trigger work across many tables even though it deletes one customer row. In real databases, if one customer owns millions of child rows, the impact and cost can be massive.

**The row count of the top-level `DELETE` does not reflect all impacted child rows.**

## 22. Triggers, Auditing, and RETURNING

Systems may have **triggers** on parent or child tables. FK actions like `CASCADE` or `SET NULL` can trigger extra processing depending on DBMS and trigger type.

For example, when deleting an order:

- A trigger on `orders` may write an audit log.
- Cascading deletes on `order_items` may fire triggers defined on item rows.
- A `SET NULL` on tickets may fire ticket update triggers if defined.

**You cannot deduce full impact merely by reading `DELETE FROM parent`.**

### 22.1. RETURNING Does Not Automatically Return the "Cascaded Tree"

```sql
DELETE FROM lesson278_orders
WHERE order_id = 102
RETURNING order_id;
```

`RETURNING` here returns columns from **deleted target `orders` rows**, without automatically including cascaded `order_items` rows in the same result.

If you need complete logs of all affected entities, you can:

- Query and save key lists prior to deletion within the same transaction.
- Use well-designed audit tables and triggers.
- Emit business events at the application layer.
- Reconcile counts and constraints afterward.

Audit mechanisms must be designed properly for consistency, security, and retention; never assume arbitrary triggers can roll back effects outside the DBMS.

### 22.2. Controlling Out-of-Transaction Side Effects

A PostgreSQL transaction reverts in-DBMS data changes on `ROLLBACK`, yet if a trigger or application sends emails, calls APIs, or writes to external systems via non-transactional channels, those side effects **will not roll back automatically**.

Therefore, "test-delete then rollback" is safe only when you understand the entire stack. In complex systems, use staging environments, test clones, or formal dry-run workflows.

## 23. Finding and Explaining Orphan Data

An **orphan row** is a child row holding a key referencing a parent row that no longer exists (in a relationship where business rules require a parent).

When FKs are enforced and data is valid, orphans normally cannot exist in committed states. However, legacy imports, older systems, or periods when FKs were disabled/unvalidated can leave data needing diagnostics.

Example checking `orders.customer_id` without a matching customer:

```sql
SELECT
    o.order_id,
    o.customer_id
FROM lesson278_orders AS o
LEFT JOIN lesson278_customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL
ORDER BY o.order_id;
```

With the sample data and active FKs, the result is **0 rows**.

Or using `NOT EXISTS`:

```sql
SELECT
    o.order_id,
    o.customer_id
FROM lesson278_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson278_customers AS c
    WHERE c.customer_id = o.customer_id
);
```

### 23.1. Do Not Confuse Valid NULLs with Orphans

With nullable `support_tickets.customer_id`, a ticket having `customer_id = NULL` **does not violate the FK**; it is a schema-permitted "unassigned to any customer" state.

If you check with `LEFT JOIN ... WHERE c.customer_id IS NULL`, results mix:

- Child rows with a **valid `NULL`** FK.
- Child rows with a **non-`NULL` FK whose parent is missing**.

To find genuinely broken references only, add:

```sql
WHERE t.customer_id IS NOT NULL
  AND c.customer_id IS NULL
```

Example:

```sql
SELECT
    t.ticket_id,
    t.customer_id
FROM lesson278_support_tickets AS t
LEFT JOIN lesson278_customers AS c
    ON c.customer_id = t.customer_id
WHERE t.customer_id IS NOT NULL
  AND c.customer_id IS NULL;
```

In the sample table, this returns 0 rows.

## 24. Composite Foreign Keys: More Than One ID

An FK can span **multiple columns**, for example:

```sql
FOREIGN KEY (store_id, order_no)
REFERENCES orders(store_id, order_no)
```

When deleting a parent row, `CASCADE`, `RESTRICT`, or other actions apply to the **referenced value tuple**, not just `order_no`.

If order number `A101` exists at both store 1 and store 2, filtering only by `order_no = 'A101'` targets both. Deletion predicates must match the true business and referential key.

### 24.1. SET NULL on Composite FKs

When a composite FK uses `ON DELETE SET NULL`, which columns become `NULL` and whether a column subset can be specified depends on DBMS and constraint syntax. PostgreSQL supports column-specific `SET NULL` forms in certain composite FK cases; other systems may not.

Most importantly, ensure the post-operation state remains valid regarding:

- Individual column `NOT NULL` constraints.
- Composite FK `MATCH` semantics.
- Business rules around partially null composite keys.

Never assume "deleting parent sets one FK column to NULL" describes every multi-column FK accurately.

## 25. Designing ON DELETE Policies Around Data Lifecycles

Before choosing a constraint, ask:

1. **Can child rows live independently of the parent?**
2. **If the parent disappears, do child rows still have business or audit value?**
3. **Is there a valid fallback entity to reassign links to?**
4. **Must parent deletion be blocked until children are manually handled?**
5. **Will multi-level cascades destroy hard-to-recover information?**
6. **Do retention, privacy, or legal rules govern the data lifecycle?**

Illustrative decision table:

| Relationship | Potentially Appropriate Policy | Reason |
|---|---|---|
| Order → order items | `CASCADE` in systems permitting full order deletion | Items depend strictly on the order |
| Order → payments | `RESTRICT` or `NO ACTION` | Payments require separate handling/retention |
| Customer → orders | `RESTRICT` | Avoid losing order history via customer delete |
| Customer → temp tags | `CASCADE` | Tags lose meaning once customer is gone |
| Customer → support tickets | `SET NULL` if unlinked tickets are allowed | Preserves tickets, drops link |
| Group → members | `SET DEFAULT` if a truly valid fallback group exists | Moves to default group |
| Manager → employees | `SET NULL` in some models | Do not delete staff when a manager leaves |
| Category → temp subtree items | `CASCADE` if entire branch should be removed | Child items are wholly dependent |

These are **not rigid rules** for every product. For instance, support tickets might **require** a customer link by record-keeping regulations, or need reassignment before deletion. Data models must serve real system requirements.

## 26. Differences Across DBMSs

### 26.1. PostgreSQL

PostgreSQL supports:

- `ON DELETE NO ACTION` (common default).
- `ON DELETE RESTRICT`.
- `ON DELETE CASCADE`.
- `ON DELETE SET NULL`.
- `ON DELETE SET DEFAULT`.
- `DEFERRABLE` FKs under appropriate conditions.
- `DELETE ... USING`, `DELETE ... RETURNING`.
- `BEGIN`, `COMMIT`, `ROLLBACK` transactions.
- `TRUNCATE ... CASCADE` with semantics distinct from row-level `DELETE`.

Most hands-on examples in this lesson use PostgreSQL.

### 26.2. MySQL/InnoDB and MariaDB

InnoDB supports policies such as `RESTRICT`, `CASCADE`, `SET NULL`. In MySQL/InnoDB, `NO ACTION` effectively behaves like immediate `RESTRICT`, without PostgreSQL-style deferred FKs. MySQL/InnoDB **does not support `ON DELETE SET DEFAULT` as a standard working FK action**.

Do not rely on configurations from engines that do not enforce FKs like InnoDB. For MySQL/MariaDB, verify exact version, storage engine, and FK policies before deploying.

### 26.3. SQL Server

SQL Server supports FK actions including `NO ACTION`, `CASCADE`, `SET NULL`, `SET DEFAULT`, with specific DDL restrictions regarding **multiple cascade paths** or relationship cycles.

Do not assume SQL Server supports PostgreSQL's `DEFERRABLE` mechanism. Joined deletes and returning deleted rows use T-SQL syntax such as `DELETE ... FROM ... JOIN ...` and `OUTPUT deleted...`, never copying PostgreSQL `DELETE USING RETURNING` verbatim.

### 26.4. SQLite

SQLite supports FKs, but remember to **enable FK enforcement on each connection** and verify version/configuration:

```sql
PRAGMA foreign_keys = ON;
```

In SQLite environments where enforcement is off, writes/deletes proceed without the FK checks you expect. Actions like `CASCADE`, `SET NULL`, `SET DEFAULT`, `RESTRICT`, and `NO ACTION` follow SQLite mechanics; `NO ACTION` and `RESTRICT` differ in error-check timing in certain cases.

**Never use test results from SQLite with FKs disabled to predict PostgreSQL behavior with active FKs.**

### 26.5. Oracle Database

Oracle supports FKs with options like `ON DELETE CASCADE` and `ON DELETE SET NULL`, while syntax and supported action sets differ from PostgreSQL. Oracle supports `DEFERRABLE` constraints under its own rules. Never copy PostgreSQL `ON DELETE RESTRICT`/`SET DEFAULT` clauses directly to Oracle without checking Oracle DDL.

### 26.6. High-Level Comparison Table

| Topic | PostgreSQL | MySQL/InnoDB | SQL Server | SQLite |
|---|---|---|---|---|
| `CASCADE` | Yes | Yes | Yes | Yes when FK enforced |
| `SET NULL` | Yes | Yes | Yes | Yes when FK enforced |
| `SET DEFAULT` | Yes | Not widely supported in InnoDB | Yes | Yes when FK enforced |
| `RESTRICT` vs `NO ACTION` | Differ in deferrability | Generally both immediate checks | Follows SQL Server rules | Differ in check timing |
| Deferrable FKs | Yes, with `DEFERRABLE` constraints | Not like PostgreSQL | Not like PostgreSQL | Supports deferred FKs |
| `DELETE ... RETURNING` syntax | Yes | DBMS/version dependent; not PostgreSQL default | Uses `OUTPUT` | Supports `RETURNING` in newer versions |

This table summarizes **common tendencies/mechanisms** and does not replace official documentation for your exact version and engine.

## 27. Common Mistakes and How to Fix Them

### Mistake 1. Assuming Deleting a Parent Always Auto-Deletes Children

False. If the FK is `RESTRICT` or immediate `NO ACTION`, the delete is rejected. Read the **constraint DDL**, not just the two table names.

### Mistake 2. Assuming CASCADE Always Deletes the Whole Tree

Another FK deeper down can block deletion, or triggers/constraints can error. Inspect every dependency branch before deleting.

### Mistake 3. Deleting a Parent Before Handling RESTRICT Children

Deleting customer An before handling orders 101 and 102 is blocked. In manual deletion plans with blocking FKs, resolve child references before the parent per business rules.

### Mistake 4. Manually Deleting Children Despite SET NULL

Support tickets may need to be kept. With `SET NULL`, deleting tickets just to allow customer deletion is unnecessary and destroys data.

### Mistake 5. Using SET NULL on a NOT NULL Column

If the action tries to set FK to `NULL` while the column forbids `NULL`, deletion cannot complete validly. Align column nullability with the "unlinked" state in the schema.

### Mistake 6. Using SET DEFAULT with a Missing Parent Value

`DEFAULT 0` must still reference an existing parent row when an FK applies. If group 0 doesn't exist, deleting another group fails when moving members to 0.

### Mistake 7. Using DELETE Without WHERE

`DELETE FROM customers;` targets every customer. FKs do not replace proper filters and will not shield all data from unintended cascades.

### Mistake 8. Missing Join Conditions in DELETE USING/JOIN

A `DELETE ... USING customers` statement can wipe too broadly if it filters customers while forgetting `orders.customer_id = customers.customer_id`. Write a `SELECT` with the same JOIN to preview keys before converting to `DELETE`.

### Mistake 9. Assuming RETURNING Lists All Cascaded Rows

`DELETE FROM orders ... RETURNING order_id` does not return cascaded `order_items`. Use separate observation/auditing mechanisms when full impact visibility is needed.

### Mistake 10. Assuming Transactions Undo All External Side Effects

`ROLLBACK` reverts transactional DB edits, yet does not automatically undo sent emails, API calls, external files, or dispatched notifications. Test in an appropriate environment.

### Mistake 11. Disabling FKs to Force a Delete Through

Disabling enforcement creates orphan data. Fix the deletion plan or schema per business logic instead of removing safeguards.

### Mistake 12. Previewing Once and Assuming Data Won't Change

Another transaction can insert new children before you delete the parent. Keep FKs enabled and design appropriate transactions/concurrency controls.

### Mistake 13. Confusing TRUNCATE CASCADE with DELETE CASCADE

In PostgreSQL, `TRUNCATE ... CASCADE` can empty entire referencing tables, not just rows belonging to one customer. Never use it to replace a conditional `DELETE` with `WHERE`.

### Mistake 14. Treating Soft Delete as Complete Deletion

`UPDATE is_active = FALSE` does not delete data, does not trigger `ON DELETE`, and does not automatically satisfy retention or privacy requirements.

### Mistake 15. Skipping Child-Side FK Indexes

FKs guarantee integrity, not fast parent checks/deletes on huge child tables. Evaluate child FK indexes against workload.

### Mistake 16. Looking Only One Level Deep

Customer → Order → Payment/Items have mixed policies. A single `RESTRICT` branch can block the entire customer deletion. Map the full dependency graph.

### Mistake 17. Using Display Names Instead of Stable Keys

`DELETE ... WHERE customer_name = 'Chi'` can hit multiple customers sharing a name. Use verified primary keys along with access checks.

## 28. Practice Exercises with Solutions

Exercises below use the data from section 3. Effective `DELETE` commands are wrapped in transactions with `ROLLBACK` so the practice dataset stays unchanged. If you ran exercises earlier without rolling back as instructed, subsequent outputs may differ.

### Exercise 1. Identify Parent–Child Relationships

**Question:** In `lesson278_orders`, what kind of key is `customer_id`, and which table does it reference?

**Answer:** `customer_id` is an FK on child table `orders`, referencing PK `lesson278_customers.customer_id`. `orders` is a child of `customers`, yet a parent of `order_items` and `payments`.

### Exercise 2. Why Can't Customer An Be Deleted Directly?

```sql
-- Predict; no need to run and provoke an error.
DELETE FROM lesson278_customers
WHERE customer_id = 1;
```

**Answer:** An has orders 101 and 102. FK `lesson278_orders.customer_id` uses `ON DELETE RESTRICT`, so deleting An directly is blocked.

### Exercise 3. Predict Impact of Deleting Order 102

```sql
BEGIN;

DELETE FROM lesson278_orders
WHERE order_id = 102
RETURNING order_id;

SELECT COUNT(*) AS item_count
FROM lesson278_order_items
WHERE order_id = 102;

ROLLBACK;
```

**Answer:** Deleting order 102 succeeds because it has no payments. Item 1003 auto-deletes via `ON DELETE CASCADE`; `item_count = 0` inside the transaction. Customer An still exists. `ROLLBACK` undoes everything.

### Exercise 4. Why Can't Order 101 Be Deleted Immediately?

**Answer:** Order 101 has payment 501; FK `lesson278_payments.order_id` uses `RESTRICT`. Even though `order_items` uses `CASCADE`, payments still block it. You must resolve payments per business policy first.

### Exercise 5. Count All Dependencies of Customer An

```sql
SELECT
    (SELECT COUNT(*)
     FROM lesson278_orders WHERE customer_id = 1) AS orders_n,
    (SELECT COUNT(*)
     FROM lesson278_order_items AS i
     JOIN lesson278_orders AS o ON o.order_id = i.order_id
     WHERE o.customer_id = 1) AS items_n,
    (SELECT COUNT(*)
     FROM lesson278_payments AS p
     JOIN lesson278_orders AS o ON o.order_id = p.order_id
     WHERE o.customer_id = 1) AS payments_n,
    (SELECT COUNT(*)
     FROM lesson278_support_tickets WHERE customer_id = 1) AS tickets_n,
    (SELECT COUNT(*)
     FROM lesson278_customer_tags WHERE customer_id = 1) AS tags_n;
```

**Answer:** `orders_n = 2`, `items_n = 3`, `payments_n = 1`, `tickets_n = 1`, `tags_n = 2`.

### Exercise 6. Choose Manual Deletion Order for Customer An

**Requirement:** Assuming a test policy permits deleting payments and orders, write the three deletes in proper order, then roll back.

```sql
BEGIN;

DELETE FROM lesson278_payments
WHERE order_id IN (
    SELECT order_id
    FROM lesson278_orders
    WHERE customer_id = 1
);

DELETE FROM lesson278_orders
WHERE customer_id = 1;

DELETE FROM lesson278_customers
WHERE customer_id = 1;

ROLLBACK;
```

**Answer:** order is **payments → orders → customer**. Items cascade with orders; tags cascade with customer; tickets are set to null. After rollback, nothing is persisted. This is an illustration only, not encouragement to delete real payments.

### Exercise 7. Deleting Dũng Affects Which Two Child Tables?

```sql
BEGIN;

DELETE FROM lesson278_customers
WHERE customer_id = 4;

SELECT ticket_id, customer_id
FROM lesson278_support_tickets
WHERE ticket_id = 903;

SELECT *
FROM lesson278_customer_tags
WHERE tag_id = 704;

ROLLBACK;
```

**Answer:** ticket 903 remains with `customer_id = NULL`, and tag 704 is deleted. No orders of Dũng are affected. After rollback, ticket and tag return as before.

### Exercise 8. Distinguish NO ACTION and RESTRICT in PostgreSQL

**Question:** Are these two policies always synonymous?

**Answer:** Not completely. When checks are not deferred, both block deleting a referenced parent. `NO ACTION` can pair with a `DEFERRABLE` constraint to postpone checking until transaction end or an explicit check point; `RESTRICT` does not allow deferring its blocking check that way.

### Exercise 9. What Condition Must SET DEFAULT Satisfy?

**Question:** If `group_id DEFAULT 0` is set, yet group 0 does not exist in the parent table, what happens when deleting a group referenced by children?

**Answer:** The DBMS cannot set `group_id = 0` on children while keeping the FK valid, so deletion is rejected/rolled back per transaction rules. `SET DEFAULT` never bypasses referential checks.

### Exercise 10. Why Can SET NULL Fail?

```sql
customer_id INTEGER NOT NULL
    REFERENCES customers(customer_id)
    ON DELETE SET NULL
```

**Answer:** When deleting a referenced parent, the action tries to set `customer_id = NULL`, which `NOT NULL` forbids. The schema and FK policy conflict with the intended state.

### Exercise 11. Write a Query Finding Bình's Payments

```sql
SELECT
    p.payment_id,
    p.order_id
FROM lesson278_payments AS p
JOIN lesson278_orders AS o
    ON o.order_id = p.order_id
WHERE o.customer_id = 2;
```

**Answer:** payment `payment_id = 502`, belonging to order 103. Without handling this payment first, order 103 cannot be deleted directly due to `RESTRICT`.

### Exercise 12. Check for Orphan Rows in Orders

```sql
SELECT o.order_id, o.customer_id
FROM lesson278_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson278_customers AS c
    WHERE c.customer_id = o.customer_id
);
```

**Answer:** 0 rows in the sample data. The FK protects referential integrity in committed states.

### Exercise 13. Is an Unlinked Support Ticket an Orphan?

**Question:** If `lesson278_support_tickets.customer_id` holds `NULL` due to `SET NULL`, is that an FK violation?

**Answer:** No. For a single-column nullable FK like the sample table, `NULL` represents **no link** and is a valid state. Orphan data must be distinguished from permitted `NULL` FKs.

### Exercise 14. Fix DELETE USING Missing a Join Condition

Dangerous statement:

```sql
-- DO NOT RUN.
DELETE FROM lesson278_orders AS o
USING lesson278_customers AS c
WHERE c.customer_id = 3;
```

**Answer:** missing `o.customer_id = c.customer_id`. Fix:

```sql
BEGIN;

DELETE FROM lesson278_orders AS o
USING lesson278_customers AS c
WHERE o.customer_id = c.customer_id
  AND c.customer_id = 3
RETURNING o.order_id;

ROLLBACK;
```

Test-deletes order 104, cascading item 1005, without touching other customers' orders.

### Exercise 15. Why Doesn't TRUNCATE CASCADE Replace DELETE with WHERE?

**Answer:** `TRUNCATE ... CASCADE` in PostgreSQL can empty **all referencing tables completely**, not merely child rows of one specific customer. `DELETE FROM customers WHERE customer_id = 4` targets one parent row, applying FK actions only to its linked rows. Never use TRUNCATE to delete a single customer.

### Exercise 16. Does Soft Delete Trigger ON DELETE?

```sql
BEGIN;

UPDATE lesson278_customers
SET is_active = FALSE
WHERE customer_id = 1;

SELECT COUNT(*)
FROM lesson278_orders
WHERE customer_id = 1;

ROLLBACK;
```

**Answer:** `ON DELETE` does not fire because no parent row is deleted. Orders 101 and 102 remain; `SELECT COUNT(*)` returns 2 inside the transaction.

### Exercise 17. Why Index Child-Side FK Columns?

**Answer:** When deleting a parent, the DBMS must locate referencing child rows to enforce `RESTRICT` or run `CASCADE`/`SET NULL`. On large child tables lacking proper indexes, that requires costly scans. In PostgreSQL, creating an FK does not automatically create child-side indexes; evaluate indexes on `customer_id` and `order_id` against real workloads.

### Exercise 18. Pre-Check Workflow Before Deleting a Customer

**Requirement:** outline technical and business safety steps.

**Suggested Answer:**

1. Identify the exact customer by key and verify delete permissions.
2. Map all direct/indirect FKs and classify `RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, and `SET DEFAULT`.
3. Preview keys and related row counts with `SELECT`.
4. Decide for each data type whether to retain, archive, anonymize, soft-delete, or hard-delete.
5. Design operation order, transactions, concurrency conflict handling, and recovery options.
6. Test in an appropriate environment; never rely solely on rollback if external side effects exist.
7. Execute with exact, parameterized `WHERE` predicates.
8. Verify deleted target counts, set-null/cascade links, integrity, and logs.
9. Record business outcome, handle errors, and rollback/retry per policy.

This is a controlled process; no single `DELETE` statement fits every dependency graph.

## 29. Quick Reference Table

| Question | Key Takeaway |
|---|---|
| Where is the foreign key defined? | Usually on the **child table**, referencing the **parent table's** key |
| Does deleting a child auto-delete its parent? | **No**, not from `ON DELETE CASCADE` |
| `ON DELETE RESTRICT` | Blocks deleting a parent still referenced by children |
| `ON DELETE NO ACTION` | Does not auto-modify children; check can be deferred if FK is deferrable and DBMS supports it |
| `ON DELETE CASCADE` | Deletes linked child rows; can propagate multi-level |
| `ON DELETE SET NULL` | Keeps child rows, sets referencing key to `NULL`; column must be nullable |
| `ON DELETE SET DEFAULT` | Keeps child rows, sets key to a **valid FK-satisfying** default |
| Deleting a parent with RESTRICT children | Handle children per policy before deleting parent |
| Deleting an order with both CASCADE and RESTRICT | One blocking FK can fail the entire delete |
| Deleting a customer with SET NULL tickets | Tickets are kept, but lose customer link |
| Previewing scope | `SELECT` keys, count rows per table, inspect FK definitions |
| Relational delete | `DELETE ... USING`/`EXISTS` with exact JOIN and WHERE predicates |
| Keeping transactions safe | `BEGIN`, inspect impact, `COMMIT` or `ROLLBACK` per workflow |
| Does `RETURNING` return all cascaded rows? | **No**, only rows directly in the DELETE target |
| Do FKs protect under concurrency? | Crucial role; previews do not replace constraints/locks |
| Child-side FK indexes | Vital for checking and deleting on large tables |
| Soft delete | `UPDATE` status; **does not** fire `ON DELETE` |
| `TRUNCATE CASCADE` | Not equivalent to conditional DELETE; can empty entire related tables |
| Orphan rows | Child referencing a nonexistent key; distinguish from valid `NULL` FKs |
| Payment/audit data | Usually needs dedicated lifecycle handling, never delete just to bypass an FK |
| Reliable deletion plan | Right keys, right permissions, right FK impacts, right transactions, and verification |

## 30. Conclusion

**Deleting relational data is not just picking rows in a target table.** It is navigating **dependency paths defined by foreign keys**. Deleting a parent can be blocked, cascade downward, clear links, or reset child references to defaults. The exact result depends on **each individual `ON DELETE` constraint**.

In this lesson's model:

```text
Customers
   ├─ RESTRICT → Orders
   │                ├─ CASCADE → OrderItems
   │                └─ RESTRICT → Payments
   ├─ SET NULL → SupportTickets
   └─ CASCADE  → CustomerTags
```

To delete An in a practice environment, you must handle **payments before orders, and orders before the customer** due to `RESTRICT` FKs, while the DBMS handles `CASCADE` and `SET NULL` across the remaining links. Running inside a transaction with `ROLLBACK` lets you observe the mechanics without mutating sample data.

Before any significant deletion, answer five questions: **Who is being deleted? Which rows depend on them? Which data must be preserved? Which policy will each FK apply? Can we preview and recover?** Only once those five answers are crystal clear can you build a `DELETE` workflow that is relationally sound, business-compliant, and impact-controlled.

## References

- [PostgreSQL — Foreign Keys](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-FK): `NO ACTION`, `RESTRICT`, `CASCADE`, `SET NULL`, `SET DEFAULT`, and referential integrity.
- [PostgreSQL — DELETE](https://www.postgresql.org/docs/current/sql-delete.html): `DELETE ... USING`, `WHERE`, and `RETURNING` syntax.
- [PostgreSQL — SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html): changing check timing for `DEFERRABLE` constraints.
- [PostgreSQL — TRUNCATE](https://www.postgresql.org/docs/current/sql-truncate.html): impact of `TRUNCATE ... CASCADE`.
- [MySQL Reference Manual — FOREIGN KEY Constraints](https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html): delete actions and InnoDB notes.
- [Microsoft Learn — Primary and Foreign Key Constraints](https://learn.microsoft.com/en-us/sql/relational-databases/tables/primary-and-foreign-key-constraints): referential policies and SQL Server restrictions.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): FK enforcement, `ON DELETE` actions, and deferred constraints.
