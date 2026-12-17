# Domain Integrity, Entity Integrity, and Referential Integrity

## 1. Why Does a Database Need Integrity Constraints?

Suppose a store stores orders in a database. Three errors can occur:

1. An order line has `quantity = -5` or `status = 'DA_THANH_TOAN_NHAM'`.
2. Two customers have the same identifier, or an order has no identifier.
3. An order points to `customer_id = 999`, but customer 999 does not exist.

All three make the data untrustworthy, but they **differ in the type of rule violated**. In the relational model, we distinguish:

- **Domain integrity:** the value of an attribute must belong to a valid type, domain, and condition.
- **Entity integrity:** each record must have a unique way of being identified and must not lack a primary key value.
- **Referential integrity:** links between records must point to valid target records, according to the declared rules.

These are the three foundations of the **Integrity Constraints** chapter in the **DATABASE_FUNDAMENTALS** module. They connect table design, keys, the relational model, SQL, transactions, and concurrent access. Understanding all three helps catch errors right where data is written, rather than only discovering them when queries or reports are already wrong.

**Learning objectives:** learners can distinguish the three types of integrity; choose among `DATA TYPE`, `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY`; explain `ON DELETE`/`ON UPDATE` options; read violation errors; and identify which business rules require additional mechanisms.

The practical examples use **PostgreSQL**. Similar principles exist in many relational database management systems, but data type names, `NULL` handling, syntax, and some constraint options vary by DBMS.

## 2. How Do the Three Types of Integrity Differ?

| Integrity Type | Question to Answer | Common SQL Tools | Example Error |
| --- | --- | --- | --- |
| **Domain** | What values is a field allowed to hold? | Data types, `NOT NULL`, `CHECK`, `DEFAULT`, sometimes `DOMAIN` | Negative quantity; status outside the allowed list |
| **Entity** | How is each row distinguished? | `PRIMARY KEY`, composite keys; `UNIQUE` and `NOT NULL` for alternate keys | Two orders with the same `order_id`; NULL primary key |
| **Referential** | Which records is a record allowed to link to? | `FOREIGN KEY`, update/delete options on the target record | Order pointing to a nonexistent customer |

An **integrity constraint** is a rule that the DBMS can check when performing a write operation. For example, an application sends an `INSERT` statement creating an order line with a negative quantity: if the table has `CHECK (quantity > 0)`, the DBMS rejects the statement, whether the data comes from a web UI, an internal API, or a data import script.

Constraints should not be treated as the entirety of business logic. Rules involving **multiple rows, multiple tables, state over time, or sources outside the DBMS** may require transactions, conditional statements, triggers, or carefully designed business logic.

```mermaid
flowchart TB
    A["INSERT / UPDATE / DELETE statement"] --> B["Check data types and domain"]
    B --> C["Check keys and identifiers"]
    C --> D["Check referential links"]
    D --> E["Additional business rules"]
    E --> F["Commit changes in transaction"]
    B -. "Invalid" .-> X["Reject operation"]
    C -. "Invalid" .-> X
    D -. "Invalid" .-> X
    E -. "Invalid" .-> X
```

The diagram presents **check groups by meaning**, not claiming that the DBMS always checks in this exact execution order. `DEFERRABLE` constraints may be checked at the end of a transaction in supported cases.

## 3. Domain Integrity: Data Types Are the First Line of Defense

A *domain* is the set of values considered valid for an attribute. A domain can be restricted by **data type**, whether `NULL` is allowed, and business-defined conditions.

For example, a sales system has:

| Attribute | Recommended Data Type | Valid Condition |
| --- | --- | --- |
| `quantity` | `INTEGER` | Greater than 0 |
| `unit_price_vnd` | `BIGINT` | Non-negative |
| `status` | `TEXT` | Only `PENDING`, `PAID`, or `CANCELLED` |
| `placed_at` | `TIMESTAMPTZ` | Must have placement timestamp |
| `paid_at` | `TIMESTAMPTZ` | May be missing when order is unpaid |
| `email` | `TEXT` | Required; actual format rules are defined by the application |

### 3.1. Data Types Eliminate Wrong-Type Values

```sql
CREATE TABLE demo_type_rules (
    quantity INTEGER NOT NULL,
    price_vnd BIGINT NOT NULL
);
```

If you try to insert text that cannot be converted into a number into the `quantity` column, PostgreSQL reports an error. However, **`INTEGER` still allows negative numbers and zero**; declaring a type alone is not enough for all business rules.

For VND currency without decimal parts in this example, `BIGINT` is a simple choice to avoid representation inaccuracies of floating-point types. For currencies with fractional units, `NUMERIC(p, s)` is commonly used according to an agreed rounding rule. Type selection must be based on **the meaning and limits of the data**.

### 3.2. NOT NULL: Requiring a Value to Be Present

```sql
CREATE TABLE demo_required_values (
    record_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    note TEXT
);
```

`display_name` must be non-`NULL`; `note` may be `NULL`. However:

- `NULL` means missing/unknown/not applicable depending on context.
- `''` is an empty string. In PostgreSQL, an empty string **is distinct from NULL**.
- `0` is the number zero; it is not synonymous with `NULL`.

Therefore, `NOT NULL` **does not automatically block** `display_name = ''` or whitespace-only strings. If that violates business rules, additional checks are needed, such as `CHECK (length(btrim(display_name)) > 0)` in PostgreSQL. Appropriate Unicode and whitespace rules should be considered if name data has complex requirements.

### 3.3. CHECK: Conditional Constraints

```sql
CREATE TABLE demo_domain_rules (
    item_id        BIGINT PRIMARY KEY,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    status         TEXT NOT NULL
                   CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

`CHECK` evaluates a condition against the data of the row being inserted or updated. If the expression evaluates to **FALSE**, the operation is rejected.

Example:

```sql
-- Valid:
INSERT INTO demo_domain_rules
    (item_id, quantity, unit_price_vnd, status)
VALUES (1, 2, 120000, 'PENDING');

-- Invalid: quantity must be > 0.
INSERT INTO demo_domain_rules
    (item_id, quantity, unit_price_vnd, status)
VALUES (2, 0, 120000, 'PENDING');

-- Invalid: status outside allowed domain.
INSERT INTO demo_domain_rules
    (item_id, quantity, unit_price_vnd, status)
VALUES (3, 1, 45000, 'UNKNOWN_STATUS');
```

The two invalid statements are **examples to test separately**, not to be run consecutively inside an already-failed transaction expecting subsequent statements to succeed.

### 3.4. Important Pitfall: CHECK and NULL

According to SQL/PostgreSQL `CHECK` semantics, a constraint **is not violated when the expression evaluates to UNKNOWN** (commonly produced by `NULL`). For example:

```sql
CREATE TABLE demo_check_null (
    quantity INTEGER CHECK (quantity > 0)
);

-- PostgreSQL accepts this: quantity > 0 evaluates to UNKNOWN.
INSERT INTO demo_check_null (quantity) VALUES (NULL);
```

Therefore, if a value must be both **present** and **greater than 0**, you need:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

This is one reason to view `NOT NULL` and `CHECK` as two complementary tools. You should not assume `CHECK (quantity > 0)` automatically means "quantity is required".

### 3.5. DEFAULT Does Not Replace Constraints

```sql
status TEXT NOT NULL DEFAULT 'PENDING'
       CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
```

`DEFAULT` provides a value when an `INSERT` statement **omits** the column or explicitly specifies `DEFAULT`. It does not automatically fix every invalid value.

- If the `status` column is omitted, the statement can receive `'PENDING'`.
- If `status = 'NOPE'` is sent, `CHECK` rejects it.
- If `status = NULL` is sent, `NOT NULL` rejects it. A default value does not automatically replace every explicit `NULL`.

### 3.6. When to Use DOMAIN or Enum?

PostgreSQL supports `CREATE DOMAIN` to name a reusable value domain:

```sql
CREATE DOMAIN positive_quantity AS INTEGER
    CHECK (VALUE > 0);

-- When using a domain, still consider specifying NOT NULL on the column.
CREATE TABLE demo_domain_usage (
    item_id BIGINT PRIMARY KEY,
    quantity positive_quantity NOT NULL
);
```

`DOMAIN` helps reuse certain rules consistently across multiple tables. PostgreSQL also has enum types for finite sets of states. However, choosing `CHECK`, domain, enum, or a lookup table with an FK depends on value change requirements, deployment, and governance. For a list of statuses that changes frequently and carries its own metadata, a **reference table** can be more convenient than a long `CHECK` clause.

## 4. Entity Integrity: Every Row Must Have Its Own Identity

**Entity integrity** requires that the primary key value of a relation uniquely identifies each row and **cannot be NULL**. Without a stable identifier, the DBMS and applications cannot reliably update, delete, or reference the exact record to manipulate.

Example:

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |

`customer_id` is the primary key. If two rows both had `customer_id = 1`, the system could not use this code to identify a unique customer.

### 4.1. PRIMARY KEY: Unique and Non-NULL

```sql
CREATE TABLE demo_entity_rules (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

Two situations must be rejected:

```sql
INSERT INTO demo_entity_rules VALUES (1, 'An');

-- Violates PRIMARY KEY because ID 1 already exists:
INSERT INTO demo_entity_rules VALUES (1, 'Bình');

-- Violates PRIMARY KEY because ID is NULL:
INSERT INTO demo_entity_rules VALUES (NULL, 'Chi');
```

Note that `PRIMARY KEY` does not simply mean "having a numeric column"; a table can use a **natural key** or a **composite key**. The core requirement is an identifier that is **unique, non-NULL, and appropriate for the business domain**.

### 4.2. Single-Column Keys and Composite Keys

A customer has many orders, and each order has many lines. An order line can be identified by the pair `(order_id, line_no)`:

```sql
CREATE TABLE demo_order_line_key (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

| order_id | line_no | Valid when coexisting? |
| ---: | ---: | --- |
| 1001 | 1 | Yes |
| 1001 | 2 | Yes |
| 1002 | 1 | Yes |
| 1001 | 1 (second time) | No, duplicate key pair |

A composite key does not mean each column in the key must be individually unique. `order_id` can repeat across multiple lines, and `line_no` can repeat across different orders; **the combination of the two columns** must differ.

### 4.3. How Does PRIMARY KEY Differ from UNIQUE?

| Property | PRIMARY KEY | UNIQUE |
| --- | --- | --- |
| Purpose | Primary identifier of the row | Prevent duplicates according to a candidate key / uniqueness rule |
| Automatically requires columns non-NULL? | **Yes** | **Not necessarily**; depends on `NOT NULL` declaration and DBMS semantics |
| Number per table | One PK constraint (may span multiple columns) | Multiple `UNIQUE` constraints allowed |
| Can be an FK target? | Yes | Yes, when the column/column group satisfies unique key requirements supported by the DBMS |

For example, `customers.customer_id` is the PK, while `email` can be a unique business key:

```sql
CREATE TABLE demo_customer_unique (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

In PostgreSQL, a standard `UNIQUE` constraint allows multiple `NULL`s because each NULL value is not considered equal to another by default. Therefore, **`UNIQUE` does not replace `NOT NULL`** when email is required. Some other DBMSs or modes handle NULL in unique keys differently; newer PostgreSQL versions also support `NULLS NOT DISTINCT` in corresponding contexts.

### 4.4. Natural Keys and Surrogate Keys

- **Natural key:** originates from the business domain, such as a product `sku` guaranteed to be unique and stable.
- **Surrogate key:** a system-generated technical ID, such as `customer_id BIGINT GENERATED ALWAYS AS IDENTITY`.

A natural key can change due to business realities. If many tables reference it, changing the key becomes complex. Therefore, a common pattern is using a **technical ID as the PK** and adding `UNIQUE` to business codes that must be unique.

However, **an auto-generated ID does not prevent business-duplicate records**. If a user submits the same order creation request twice and the DBMS assigns two different IDs, there are still two orders. To prevent duplicate writes, you need a business key/idempotency key or an appropriate uniqueness condition.

## 5. Referential Integrity: Links Between Tables Must Be Valid

**Referential integrity** requires that a foreign key value in a child record be valid according to the referenced key in the parent table, subject to the declared `NULL` rules and update/delete actions.

Example:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "has"
    PRODUCTS ||--o{ ORDER_ITEMS : "is purchased in"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
    }
```

Each order has a `customer_id` pointing to a valid customer. Each order line points to an order and a product. A one-to-many relationship is represented by an **FK on the many-side table**; many-to-many relationships typically use a **junction table**.

### 5.1. What Does FOREIGN KEY Check?

```sql
CREATE TABLE demo_parent (
    parent_id BIGINT PRIMARY KEY
);

CREATE TABLE demo_child (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL REFERENCES demo_parent(parent_id)
);
```

If `parent_id = 7` does not yet exist:

```sql
INSERT INTO demo_child (child_id, parent_id)
VALUES (1, 7);
-- FK error: parent_id 7 does not exist in demo_parent.
```

After creating the parent record:

```sql
INSERT INTO demo_parent(parent_id) VALUES (7);
INSERT INTO demo_child(child_id, parent_id) VALUES (1, 7);
-- Now valid.
```

When a parent record is deleted or its key is changed, the DBMS must consider the referencing child records. The specific handling depends on the `ON DELETE`/`ON UPDATE` policy.

### 5.2. Can a Foreign Key Be NULL?

If the FK column **allows NULL**, a NULL value can represent "not yet linked" or "link not applicable", depending on business rules.

```sql
CREATE TABLE demo_optional_child (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT REFERENCES demo_parent(parent_id)
);

-- Valid because parent_id allows NULL.
INSERT INTO demo_optional_child (child_id, parent_id)
VALUES (2, NULL);
```

If every order must have a customer, you need to declare `customer_id NOT NULL REFERENCES customers(customer_id)`. A standalone foreign key **does not automatically forbid NULL** without `NOT NULL`.

For **composite FKs**, many DBMSs have matching modes such as `MATCH SIMPLE` and `MATCH FULL`. In PostgreSQL, `MATCH SIMPLE` is the default: as long as **at least one FK component is NULL**, the row is not required to match a corresponding parent record. `MATCH FULL` requires either **all components NULL**, or **all components non-NULL and matching**. When a composite relationship is mandatory, the clearest approach is usually to place `NOT NULL` on the required columns and declare the full FK.

### 5.3. FK Does Not Equate to All Multiplicity Rules

An FK from `order_items.order_id` to `orders.order_id` guarantees that:

> Every order line must belong to an existing order.

It **does not automatically guarantee** that:

> Every order must have at least one order line.

A row in `orders` can still exist when there are no rows in `order_items` yet. If business rules require at least one line, the application must validate and create the order together with its lines in a single transaction, or design an appropriate cross-table constraint mechanism. **An FK ensures target existence for an existing reference; it does not ensure the parent side has at least one child.**

## 6. Complete Example: Three Types of Integrity in an Order System

We build a small PostgreSQL schema that can run in a fresh test database. This example uses **auto-generated IDs for parent tables** while allowing explicit ID insertion via `GENERATED BY DEFAULT AS IDENTITY` for easier sample tracking.

### 6.1. Create Tables in Dependency Order

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
              CHECK (length(btrim(full_name)) > 0),
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd BIGINT NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
                REFERENCES customers(customer_id),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status TEXT NOT NULL DEFAULT 'PENDING'
           CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    paid_at TIMESTAMPTZ,
    CONSTRAINT paid_order_has_timestamp
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
             REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
               REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL
                   CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Applied constraints:

| Table/Column | Constraint | Primary Integrity Group |
| --- | --- | --- |
| `customers.customer_id` | `PRIMARY KEY` | Entity |
| `customers.email` | `NOT NULL UNIQUE` | Domain + business uniqueness |
| `products.current_price_vnd` | `BIGINT NOT NULL CHECK >= 0` | Domain |
| `orders.order_id` | `PRIMARY KEY` | Entity |
| `orders.customer_id` | `NOT NULL FOREIGN KEY` | Referential + mandatory link |
| `orders.status` | `CHECK` status set | Domain |
| `orders.status/paid_at` | `CHECK` paid status must have timestamp | Multi-column domain rule within a row |
| `order_items.(order_id, line_no)` | Composite `PRIMARY KEY` | Entity |
| `order_items.order_id`, `product_id` | `FOREIGN KEY` | Referential |
| `order_items.quantity` | `INTEGER NOT NULL CHECK > 0` | Domain |

**Note:** a single constraint can serve multiple purposes. For instance, `PRIMARY KEY` enforces both uniqueness and non-NULL; `NOT NULL` on `customer_id` is both a domain rule and makes the relationship to a customer mandatory.

### 6.2. Insert Valid Data

```sql
INSERT INTO customers(customer_id, full_name, email) VALUES
    (1, 'An', 'an@example.com'),
    (2, 'Bình', 'binh@example.com');

INSERT INTO products(
    product_id, sku, product_name, current_price_vnd
) VALUES
    (10, 'BINH-01', 'Bình giữ nhiệt', 120000),
    (20, 'SO-01', 'Sổ tay', 45000);

INSERT INTO orders(
    order_id, customer_id, placed_at, status
) VALUES (
    1001, 1, TIMESTAMPTZ '2026-12-01 09:00:00+07', 'PENDING'
);

INSERT INTO order_items(
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1001, 1, 10, 2, 120000),
    (1001, 2, 20, 1, 45000);
```

Result: customer An has order 1001 with two lines, with total goods value `2 × 120,000 + 1 × 45,000 = 285,000 VND`. The same product can appear in multiple orders; `unit_price_vnd` is the **locked-in price at order placement**, distinct from the current price in `products`.

### 6.3. Test Errors by Integrity Type

Each of the following statements is **an isolated test case** on the prepared dataset; the DBMS is expected to reject them.

```sql
-- Error 1: domain integrity, quantity cannot be 0.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES (1001, 3, 10, 0, 120000);

-- Error 2: entity integrity, order_id 1001 already exists.
INSERT INTO orders (order_id, customer_id)
VALUES (1001, 2);

-- Error 3: referential integrity, customer 999 does not exist.
INSERT INTO orders (order_id, customer_id)
VALUES (1002, 999);

-- Error 4: NOT NULL/CHECK combination, PAID order missing paid_at.
INSERT INTO orders (order_id, customer_id, status, paid_at)
VALUES (1003, 1, 'PAID', NULL);

-- Error 5: order line references nonexistent product 999.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES (1001, 4, 999, 1, 100000);
```

These statements are grouped together to observe errors, **not as a script to run sequentially inside a single transaction**. In PostgreSQL, a failed statement inside a regular transaction puts the transaction into an aborted state until `ROLLBACK` or rolling back to a `SAVEPOINT`; test each statement separately or use appropriate savepoints.

### 6.4. Verify Data Remains Valid

```sql
SELECT
    o.order_id,
    c.full_name,
    COUNT(oi.line_no) AS item_lines,
    SUM(oi.quantity * oi.unit_price_vnd) AS goods_value_vnd
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, c.full_name;
```

Expected result:

| order_id | full_name | item_lines | goods_value_vnd |
| ---: | --- | ---: | ---: |
| 1001 | An | 2 | 285000 |

Constraints keep linked data consistent so queries are accurate. However, **satisfying constraints does not equate to satisfying all business rules**; if a user deliberately records a wrong but non-negative price, the `CHECK` in the example still accepts it because it does not know the actual pricing policy.

## 7. When a Parent Record Changes: ON DELETE and ON UPDATE

The schema already has `orders.customer_id REFERENCES customers(customer_id)`. If you try to delete a customer who has orders, the DBMS must handle the referencing orders.

### 7.1. Common Policies

| FK Policy | When Parent Key Is Deleted/Changed | When Appropriate |
| --- | --- | --- |
| `NO ACTION` | If invalid references remain at constraint check time, reject the operation | Want to preserve child data and handle relationships explicitly first |
| `RESTRICT` | Prevents operations that remove a referenced target key; in PostgreSQL cannot be deferred in the way `NO ACTION` can | Want to directly block key deletion/modification |
| `CASCADE` | Deletes child rows when parent is deleted, or updates FK value when parent key changes (depending on `ON DELETE`/`ON UPDATE`) | Child objects truly live/die with the parent |
| `SET NULL` | Sets child FK to NULL | Relationship can be cleared and the column accepts NULL |
| `SET DEFAULT` | Sets child FK to default value | Default value must be appropriate, especially referencable if non-NULL |

In PostgreSQL, `NO ACTION` is the default choice if no action is specified. An important difference between `NO ACTION` and `RESTRICT` appears when using *deferrable* constraints.

### 7.2. Why You Should Not CASCADE Everywhere

For order data, deleting a customer and automatically deleting all orders and order lines can destroy purchase history, payment reconciliation, and data required for retention obligations.

In many systems, a better approach is:

- Disallow physical deletion of a customer while orders that must be retained still exist.
- Deactivate the account or **anonymize** personal information according to an appropriate policy.
- Retain order identifiers and transaction details required by business, legal, or audit policies.
- Only use cascade for auxiliary data that is genuinely meant to be lost with the parent object, such as temporary configuration.

This is a **data lifecycle** decision, not merely a SQL syntax choice.

### 7.3. CASCADE Example in Another Relationship

The following snippet uses **two independent illustrative tables** to avoid altering the sales schema:

```sql
CREATE TABLE demo_drafts (
    draft_id BIGINT PRIMARY KEY
);

CREATE TABLE demo_draft_notes (
    note_id BIGINT PRIMARY KEY,
    draft_id BIGINT NOT NULL
             REFERENCES demo_drafts(draft_id)
             ON DELETE CASCADE
);

INSERT INTO demo_drafts VALUES (1);
INSERT INTO demo_draft_notes VALUES (10, 1), (11, 1);

DELETE FROM demo_drafts WHERE draft_id = 1;
-- Notes 10 and 11 are also deleted via FK CASCADE.
```

This behavior is reasonable **if** notes have no independent value after the draft is deleted. The same mechanism can be dangerous if attached to paid orders.

### 7.4. Be Careful with SET NULL

For example, an `assigned_staff_id` column may allow NULL to represent "unassigned", so `ON DELETE SET NULL` can be appropriate if the business accepts it. Conversely, if the column is declared `NOT NULL`, the action of setting NULL will cause an error when deleting the parent record. The deletion policy and value domain must be **compatible**.

## 8. Transactions Protect Multi-Step Changes Together

Constraints apply at the DBMS level, but many business actions require changing **multiple tables**. Suppose creating a new order requires at least one order line. We write both within the same transaction:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status)
VALUES (1002, 1, 'PENDING');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES
    (1002, 1, 10, 1, 120000);

COMMIT;
```

If inserting the order line fails, the application must `ROLLBACK` instead of committing an order without details. If using auto-generated IDs, the application retrieves the actual ID via `RETURNING` and passes it along; the hardcoded 1002 example is just for readability.

**Limitation:** the FK from `order_items` to `orders` guarantees an order line has an order, but **does not automatically prevent `COMMIT`ting an order with no lines** if the application skips the check. If absolute enforcement at the DBMS level is required, an additional design must be used, such as a validated write protocol, an appropriate constraint trigger, or a model representing the minimum condition differently.

### 8.1. ACID Consistency and Rule Correctness

The **C — Consistency** in ACID refers to a transaction taking the database from one valid state to another valid state according to **the defined constraints**. If you forget to declare `CHECK (quantity > 0)`, the DBMS cannot infer "negative quantity is wrong" solely from the designer's intent.

Furthermore, atomicity and isolation do not automatically fix flawed logic. For example, two processes simultaneously refund an order and both calculate "remaining refundable amount" from stale data; sufficiently strong concurrency control must be designed so total refunds do not exceed the amount collected.

### 8.2. DEFERRABLE: Checking at the End of a Transaction When Appropriate

PostgreSQL supports certain constraints like FK, `UNIQUE`, and `PRIMARY KEY` with a deferrable check option. Standalone example:

```sql
CREATE TABLE demo_deferred_parent (
    parent_id BIGINT PRIMARY KEY
);

CREATE TABLE demo_deferred_child (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT fk_deferred_parent
        FOREIGN KEY (parent_id)
        REFERENCES demo_deferred_parent(parent_id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;
INSERT INTO demo_deferred_child VALUES (1, 7);
INSERT INTO demo_deferred_parent VALUES (7);
COMMIT;
-- Valid: when checked at transaction end, parent 7 already exists.
```

If parent 7 still does not exist at the end of the transaction, `COMMIT` fails. **DEFERRABLE is not a way to bypass integrity**; it allows a temporarily different order of operations when the final result is still valid.

In PostgreSQL, `CHECK` and `NOT NULL` cannot be deferred in this manner. Features and syntax may vary across DBMSs.

## 9. Rules That the Three Integrity Types Do Not Solve Alone

The three integrity types are powerful, but many business rules need to inspect **multiple records or multiple points in time**.

| Business Rule | Why Simple Constraints Are Not Enough | Solutions to Consider |
| --- | --- | --- |
| Every order has at least one line | Child-side FK does not force parent to have children | Transactions, pre-commit checks, triggers/additional constraints |
| Total ordered quantity does not exceed stock | Involves multiple orders, concurrency, and stock data | Transactions, conditional updates, appropriate locks/isolation levels |
| Total refund does not exceed collected payment | Requires aggregating multiple events and preventing concurrent races | Transaction-controlled ledger/balance, refund rules |
| Only the owner can view an order | FK verifies existence, not reader permissions | Application authorization or appropriate Row-Level Security |
| Email must be deliverable | `TEXT`/regex does not prove the mailbox exists | Email verification workflow |
| Each user gets only one order for a retried request | Auto-generated PK still assigns a new ID each time | Idempotency key / unique business key |
| Paid price matches contract/promotion | `CHECK >= 0` does not know pricing policy | Business verification, recording locked price and source data |
| Attachment stored in external storage must exist | FK only checks referenced objects inside the DBMS | Object verification workflow, status tracking, and reconciliation |
| Statistics do not undercount data | DBMS does not inherently know metric definitions | Data checks, correct queries, and reporting policies |

**Triggers** can be used to implement complex logic in the DBMS, but triggers must also be designed to avoid concurrency bugs, recursion loops, performance impact, and maintainability difficulties. Do not assume a simple row-counting trigger safely handles all parallel transactions.

## 10. SQL NULL and the Three Types of Integrity

`NULL` is often a major source of confusion.

### 10.1. NULL in Domain Integrity

`NOT NULL` prevents missing values; `CHECK (x > 0)` **does not prevent NULL** when the condition evaluates to UNKNOWN.

```sql
-- From the demo_check_null table in section 3:
INSERT INTO demo_check_null(quantity) VALUES (NULL);
-- Valid because NOT NULL is not present.
```

### 10.2. NULL in Entity Integrity

Every component of a `PRIMARY KEY` must be non-NULL. With a composite key `PRIMARY KEY(order_id, line_no)`, both columns are required.

### 10.3. NULL in Referential Integrity

A foreign key can be NULL when the column allows it and the FK matching rule permits it. If the relationship is mandatory, `NOT NULL` is needed alongside the FK. This is the difference between:

- "**If a reference ID is present, it must be valid**."
- "**The record must have a reference ID**."

To achieve both, you usually need to combine `FOREIGN KEY` and `NOT NULL`.

## 11. Adding Constraints to Systems with Existing Data

For new tables, defining constraints right in `CREATE TABLE` is most convenient. For tables that already have data, **historical data** must be examined before adding rules.

### 11.1. Check Invalid Data Before Adding

Suppose an old `products` table did not yet have a non-negative price condition:

```sql
SELECT product_id, current_price_vnd
FROM products
WHERE current_price_vnd < 0
   OR current_price_vnd IS NULL;
```

If invalid rows exist, the command to add the corresponding `NOT NULL` or `CHECK` will fail. Remediation should be based on data sources and business rules—do not blindly overwrite all negative prices to 0 without knowing their meaning.

To find orphaned reference records before applying an FK:

```sql
SELECT o.order_id, o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

With the proper schema created in section 6, the FK already prevents this condition; this query is useful for **data imported from legacy systems or tables without an FK yet**.

### 11.2. Adding CHECK Safely in PostgreSQL

On a legacy table without a corresponding constraint, PostgreSQL supports this example:

```sql
ALTER TABLE products
ADD CONSTRAINT products_price_nonnegative_new
CHECK (current_price_vnd >= 0) NOT VALID;

ALTER TABLE products
VALIDATE CONSTRAINT products_price_nonnegative_new;
```

**This is a standalone example for the migration process**; the `products` table in section 6 already has a similar `CHECK`, so there is no need to add a redundant constraint. In PostgreSQL, `NOT VALID` allows deferring validation of **all existing rows**, while the new constraint still applies to new or updated rows according to DBMS rules. `VALIDATE CONSTRAINT` checks existing data to mark the constraint as valid.

For `FOREIGN KEY`, PostgreSQL also supports adding with `NOT VALID` followed by `VALIDATE CONSTRAINT` in appropriate scenarios. Locks, runtime, data volume, and maintenance windows must be considered.

**Do not use `NOT VALID` as a way to permanently legitimize invalid data.** The goal is phased rollout, verification, and controlled remediation of legacy data.

### 11.3. Multi-Layer Error Control

Validation at the application layer improves user experience and can return clear messages. However, if multiple applications or import jobs write to the DBMS, **database-level constraints** remain the shared line of defense.

An appropriate workflow:

1. **API/UI:** validate input data early and return user-friendly errors.
2. **DBMS:** enforce type, domain, PK/UNIQUE, FK constraints, and transactions.
3. **Application:** handle DBMS error codes contextually, not assuming every error is caused by user input.
4. **Monitoring:** detect abnormal constraint errors, legacy import issues, and unmodeled business rules.
5. **Migration:** evaluate data and table locking impact before changing the schema.

## 12. Indexes and Constraint Performance

Constraints bring data benefits, but also carry write and validation costs:

- In PostgreSQL, PK and `UNIQUE` are typically backed by unique indexes to prevent duplicates.
- The target column(s) of an FK must be guaranteed unique via a mechanism supported by the DBMS (usually a PK or a valid unique key).
- **PostgreSQL does not automatically create an index on the child-side FK column** just because you declare `REFERENCES`.
- When deleting or updating a key in the parent table, the DBMS may need to locate referencing child rows; if the child table is large and lacks an appropriate index, the check can be slow.

Example for querying orders by customer:

```sql
CREATE INDEX idx_orders_customer_id
    ON orders(customer_id);
```

This index can help `WHERE customer_id = ?` queries and some referential integrity checks, but increases storage and write overhead. Decisions should be based on query patterns, update frequency, data volume, and `EXPLAIN`/`EXPLAIN ANALYZE` in an appropriate environment.

**Do not arbitrarily disable FKs/CHECKs to speed up writes.** Losing integrity can cause data remediation costs, operational overhead, and business risks far outweighing unmeasured optimizations.

## 13. Distinguishing Constraint Types Through Scenarios

| Scenario | Primary Integrity Type | Typical Protection |
| --- | --- | --- |
| Quantity is `-3` | Domain | `CHECK(quantity > 0)` + `NOT NULL` |
| Order has `status = 'UNKNOWN'` | Domain | `CHECK/ENUM` or FK to a status table |
| Two customers share `customer_id` | Entity | `PRIMARY KEY(customer_id)` |
| An order line lacks `line_no` | Entity if `line_no` is part of composite key | `PRIMARY KEY(order_id, line_no)` |
| Two customers share an email when business requires unique email | Business uniqueness | `UNIQUE(email)` and `NOT NULL` if required |
| Order points to nonexistent customer | Referential | `FOREIGN KEY(customer_id)` |
| Deleting customer with orders while wanting to keep orders | Referential + lifecycle | `NO ACTION/RESTRICT` and appropriate deletion policy |
| An order must have at least one line | Minimum child count rule, beyond simple FK | Transaction + additional check |
| Total refunds exceed total collected | Cross-row and concurrency rule | Transaction with concurrency control |
| Non-owner can still read an order | Access permissions | Authorization and security, not just FK |

Make a clear distinction: **"Is the data structurally and relationally valid?"** is the question of integrity constraints; **"Is the business logic valid across all states and concurrent operations?"** requires broader design.

## 14. Practice Exercises

### Exercise 1 — Classify Errors

An `employees` table has `employee_id` as PK, `department_id` as FK to `departments`, and `salary` must be positive. Identify which type of integrity is violated when:

1. Two employees have the same `employee_id`.
2. `salary = -1000`.
3. `department_id` references a department not yet created.
4. `employee_id IS NULL`.

**Hint:** (1) and (4) are **entity**; (2) is **domain**; (3) is **referential**.

### Exercise 2 — Find the Gap in CHECK

Table:

```sql
CREATE TABLE scores (
    student_id BIGINT PRIMARY KEY,
    score INTEGER CHECK (score BETWEEN 0 AND 100)
);
```

**Question:** Does the DBMS accept `score = NULL`? If every exam must have a score, how do you fix it?

**Hint:** `NULL` may be accepted because `CHECK` does not reject `UNKNOWN`. Update to `score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)`.

### Exercise 3 — Composite Keys

A class registration system uses `enrollments(student_id, course_id, enrolled_at)`. Each student can enroll in a course **at most once**.

**Requirement:** Choose the PK and FK. If a student is allowed to **retake the course across semesters**, is the initial key still suitable?

**Hint:** `PRIMARY KEY(student_id, course_id)` can be used if each pair appears only once. When retakes are allowed, you need to add `term_id`/enrollment attempt or a separate enrollment ID with a uniqueness constraint matching the new rule.

### Exercise 4 — Deleting Parent Data

The `orders` table has an FK to `customers`. There are 50 paid orders belonging to customer An.

**Question:** If `ON DELETE CASCADE` is placed on this FK and An is deleted, what can happen? Should that policy be used?

**Hint:** It could delete the 50 orders and related lines depending on other constraints; this could break financial history. Retention obligations and business policy must be consulted before deciding to delete or anonymize.

### Exercise 5 — UNIQUE and NULL

A table has `email TEXT UNIQUE` without `NOT NULL`. The application wants every customer to have an email and no duplicate emails.

**Question:** Is the constraint sufficient?

**Hint:** No. You need `NOT NULL`, normalization/case sensitivity handling per business requirements, and an appropriate `UNIQUE`. In PostgreSQL, standard `UNIQUE` does not exclude multiple NULLs.

### Exercise 6 — Is FK Enough to Guarantee Non-Empty Orders?

The system has `orders` and `order_items`, where `order_items.order_id` is an FK to `orders.order_id`.

**Question:** Is it possible to create a new order with no order lines and commit it? If you want to prevent this, what needs to be done?

**Hint:** Yes, because the FK only checks from order lines to orders. You need to validate line count in the transaction or use an appropriate additional constraint mechanism.

### Exercise 7 — Multi-Row Rules

An order collected 500,000 VND. Two refund requests of 300,000 VND each are processed concurrently. The refund events table has `CHECK(amount_vnd > 0)` and an FK to orders.

**Question:** Do these two constraints prevent a total refund of 600,000 VND?

**Hint:** No. You need a total refund rule and transaction-scoped concurrency control; a conditionally updated balance/limit can be used according to design.

### Exercise 8 — Designing Tables from Requirements

A library needs to store `books` and `loans` with these rules:

- Each book has a unique ID.
- Each loan references an existing book and an existing borrower.
- The due date cannot be earlier than the borrow date.
- One person can have multiple loans at different times.

**Requirement:** Sketch the tables, PK, FK, `NOT NULL`, and `CHECK`. Indicate which rules ensure domain, entity, and referential integrity.

**Hint:** Create `books(book_id PK, ...)`, `borrowers(borrower_id PK, ...)`, `loans(loan_id PK, book_id FK NOT NULL, borrower_id FK NOT NULL, borrowed_at NOT NULL, due_at NOT NULL CHECK(due_at >= borrowed_at))`. If you want to block two people from borrowing the same unreturned physical copy simultaneously, you need a book-copy model and appropriate cross-row/conditional uniqueness rules.

## 15. Takeaways

Three integrity principles answer three core questions:

1. **Domain:** what is this field **allowed to contain**?
2. **Entity:** **who is** this row, and does it have a **unique identifier**?
3. **Referential:** which records does this row **validly link to**?

In SQL, start with **data types and `NOT NULL`**, add `CHECK` for attribute/row conditions, use `PRIMARY KEY` for identification, `UNIQUE` for business keys needing uniqueness, and `FOREIGN KEY` to protect links between tables. When rules span multiple rows, steps, or concurrent transactions, add appropriate control mechanisms.

A reliable data system cannot rely solely on UI input forms. **Constraints in the DBMS, transactions, business validation, and operations** work together to keep data consistent from write time through querying, analytics, and recovery. This is the foundation for continuing to learn normalization, SQL, locking, concurrency, and DBMS choices.
