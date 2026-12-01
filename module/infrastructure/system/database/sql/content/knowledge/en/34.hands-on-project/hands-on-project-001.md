# Building a Sales Schema with Keys and Constraints

A sales system needs to store customers, shipping addresses, categories, products, orders, order items, and payments. These tables are related to one another: one customer has multiple addresses; one customer places multiple orders; one order has multiple order items; each item references a product; an order can have multiple payments.

If you merely create tables with a few columns and start running INSERTs, data easily falls into invalid states: orders referencing nonexistent customers, negative quantities, duplicate SKUs, shipping addresses belonging to another customer, or historical selling prices changing whenever the current product price changes. A good schema must enforce these rules directly inside the database using **keys and constraints**.

The lesson **“Building a Sales Schema with Keys and Constraints”** belongs to the **Hands-on Project** chapter of the **Database SQL** module. We will design a practical, right-sized sales schema, implement it using PostgreSQL as the primary example, and then compare the key differences across MySQL, SQL Server, Oracle, and SQLite.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate sales business requirements into entities, relationships, and tables.
2. Choose appropriate natural keys, surrogate keys, and composite keys.
3. Use PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, CHECK, and DEFAULT.
4. Select ON DELETE behaviors suitable for transactional data.
5. Distinguish current catalog data from historical snapshots that must be preserved in orders.
6. Design composite keys to guarantee that a shipping address belongs to the right customer.
7. Choose data types for monetary amounts, quantities, statuses, and timestamps.
8. Create indexes supporting foreign keys and common sales queries.
9. Test both valid data and INSERT/UPDATE statements that must be rejected.
10. Understand the limits of CHECK when expressions involve NULL, as well as differences in UNIQUE/identity behavior across engines.
11. Calculate order totals and payment totals without introducing fan-out duplication from JOINs.
12. Plan migrations when keys or constraints need to be changed.

## 2. From Business Requirements to Data Model

An online store has the following requirements:

- Each customer has a unique customer code and contact information.
- A customer can save multiple addresses.
- Each product belongs to a category; the product SKU is unique.
- Current list prices can change over time.
- An order belongs to one customer and has a unique order number.
- An order can contain multiple products, with each line recording the quantity, selling price, and discount at the time of purchase.
- An order can be paid across multiple transactions, such as partial payments or payment retries.
- The address and prices on an existing order must reflect the time the order was placed, and must not automatically change when the customer profile or product price is updated.
- Customers, products, or orders referenced by other transactions must not be arbitrarily deleted.

From this, we identify the entities:

| Entity | Role |
| --- | --- |
| customers | Customer profiles |
| customer_addresses | Addresses belonging to a customer |
| categories | Product categories |
| products | Products and current prices |
| orders | Order headers |
| order_items | Product line items within an order |
| payments | Payment records |

### 2.1. Relationship Diagram

~~~text
customers
   | 1
   +----------------------< customer_addresses
   |
   | 1
   +----------------------< orders
                                  | 1
                                  +------< order_items >------1 products
                                  |
                                  | 1
                                  +------< payments

categories
   | 1
   +----------------------< products
~~~

The 1:N notation means one row on the 1 side can be linked to many rows on the N side. For example, one order has many order_items rows, while each line item belongs to only one order.

### 2.2. Grain of Each Table

Before choosing keys, state clearly what a single row represents:

- customers: one customer.
- customer_addresses: one address belonging to one customer.
- products: one product code with its current list price.
- orders: one order.
- order_items: one line item within one order.
- payments: one payment record or payment attempt.

Without defining the grain, it is very easy to end up with tables mixing multiple events or producing incorrect aggregations later.

## 3. Primary Keys, Natural Keys, and Surrogate Keys

A **primary key (PRIMARY KEY)** uniquely identifies every row. A table can have only one primary key definition, though that key may consist of one or more columns.

### 3.1. Natural Keys

A natural key is a value with business meaning, for example:

- Product SKU.
- Order number.
- System-managed customer code.

Its advantage is that users and external systems can identify records by meaningful codes. Its drawback is that business rules can change, codes can be reassigned, or uniqueness scopes may differ.

### 3.2. Surrogate Keys

A surrogate key is a system-generated ID, typically an identity integer or a UUID:

~~~sql
customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
~~~

Advantages:

- Compact and stable when names, emails, or business codes change.
- Convenient to use as foreign keys.
- Independent of how users enter data.

Drawbacks:

- Does not replace the uniqueness rule of business codes.
- Auto-increment IDs are not secrets and must not be used as an authorization mechanism.
- Gaps can occur; never assume IDs are contiguous.

### 3.3. Using Both a Surrogate Key and a UNIQUE Business Key

A common design pattern:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);
~~~

customer_id is the technical primary key; customer_code is a business-meaningful alternate key protected by UNIQUE.

**Do not choose email as a primary key** merely because emails are currently unique. An email can change, might not be provided yet, and case-sensitivity comparison rules depend on the database engine.

## 4. Composite Keys and Uniqueness Scope

A composite key consists of multiple columns. It is useful when an identifier only has meaning within a specific scope.

For example, each customer can have addresses numbered starting from 1:

~~~sql
PRIMARY KEY (customer_id, address_id)
~~~

Address number 1 of customer A and address number 1 of customer B do not collide because the full key includes customer_id.

Similarly, line items in an order can be numbered starting from 1:

~~~sql
PRIMARY KEY (order_id, line_no)
~~~

Line 1 of order SO-100 and line 1 of order SO-101 are two distinct rows.

### 4.1. Composite Keys Protect Ownership Relationships

If orders stores customer_id and shipping_address_id, creating two separate foreign keys is not enough to guarantee the address belongs to the right customer. We need a composite foreign key:

~~~sql
FOREIGN KEY (customer_id, shipping_address_id)
REFERENCES customer_addresses(customer_id, address_id)
~~~

This checks the **pair of values**. An order for customer A cannot reference address number 2 of customer B just because address number 2 exists somewhere.

## 5. Essential Constraints

| Constraint | Purpose | Example |
| --- | --- | --- |
| PRIMARY KEY | Unique identifier, non-NULL | customer_id |
| FOREIGN KEY | Ensures referenced row exists | orders.customer_id |
| UNIQUE | Prevents duplicate values or value pairs | product.sku |
| NOT NULL | Requires a value to be present | order_no |
| CHECK | Enforces a row-level condition | quantity > 0 |
| DEFAULT | Supplies a value when INSERT omits the column | created_at |

Constraints are part of the data contract. Application-level validation provides early, user-friendly feedback, but database constraints remain necessary because data can be written by multiple applications, batch jobs, or ad-hoc SQL statements.

### 5.1. PRIMARY KEY

~~~sql
PRIMARY KEY (customer_id)
~~~

PRIMARY KEY is equivalent to requiring uniqueness and non-NULL across that column set. The database creates an appropriate index structure to enforce it.

### 5.2. FOREIGN KEY

~~~sql
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
~~~

The customer_id value in the child table must reference a valid row in the parent table, unless the FK column is allowed to be NULL according to MATCH rules.

### 5.3. UNIQUE

~~~sql
CONSTRAINT uq_products_sku UNIQUE (sku)
~~~

UNIQUE generally allows NULLs according to each engine's rules. If an SKU is required, combine it with **NOT NULL**.

### 5.4. NOT NULL

~~~sql
sku VARCHAR(40) NOT NULL
~~~

NOT NULL prevents missing values in the SQL NULL sense. Empty strings or whitespace-only strings can still be stored in many systems; if unacceptable, add an appropriate CHECK and be aware of Oracle's behavior regarding empty strings.

### 5.5. CHECK

~~~sql
quantity INTEGER NOT NULL
    CHECK (quantity > 0)
~~~

CHECK evaluates an expression for each row. One critical detail: in many engines, CHECK only rejects a row when the condition evaluates to FALSE; if the expression evaluates to UNKNOWN because of NULL, the row may still be accepted. Therefore, if quantity is required, NOT NULL must also be specified.

### 5.6. DEFAULT

~~~sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
~~~

DEFAULT is only used when an INSERT omits the column or explicitly specifies DEFAULT. It does not automatically overwrite an explicitly passed NULL value if the column allows NULL.

## 6. Choosing Data Types for a Sales System

| Attribute | Recommended PostgreSQL Type | Reason |
| --- | --- | --- |
| ID | BIGINT identity | Large range, technical key |
| SKU code | VARCHAR(40) | Bounded length, needs UNIQUE |
| Product name | VARCHAR(200) | Unicode string |
| Price | NUMERIC(12,2) | Money requires exact decimals |
| Quantity | INTEGER | Counting whole-unit items |
| Status | VARCHAR + CHECK | Explicit value domain |
| Creation time | TIMESTAMPTZ | Anchored to an instant |
| Currency | CHAR(3) | Three-letter currency code |
| Notes | TEXT | Flexible length |

### 6.1. Never Use FLOAT for Money

FLOAT/REAL store approximate numbers in binary representation. Many decimal fractions such as 0.1 cannot be represented exactly in finite binary.

For prices and payment amounts, use **NUMERIC/DECIMAL** or integers representing the smallest defined currency unit. If using integers for money, you must know whether the unit is VND, cents, or the minor unit of each currency.

### 6.2. Can Quantities Be Fractional?

If selling products by kg or liter, quantity may need NUMERIC instead of INTEGER. Constraints must follow the business domain:

~~~sql
quantity NUMERIC(12,3) NOT NULL
    CHECK (quantity > 0)
~~~

Do not pick INTEGER solely because the sample product is a keyboard; choose types based on the actual goods sold.

### 6.3. Statuses and CHECK

CHECK is suitable for a small, stable set of statuses:

~~~sql
order_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
    CHECK (
        order_status IN (
            'DRAFT', 'PLACED', 'PAID',
            'CANCELLED', 'FULFILLED'
        )
    )
~~~

If statuses require dynamic configuration, translations, metadata, or complex workflows, you can use a dedicated status table and FK. CHECK does not enforce valid state transitions from DRAFT to PAID or forbid CANCELLED after FULFILLED; state transition rules must be handled via transactions, triggers, or application business logic.

## 7. Choosing ON DELETE and ON UPDATE Behaviors

When a parent row is deleted, an FK can perform:

| Behavior | Meaning | Example |
| --- | --- | --- |
| RESTRICT | Rejects deletion if child rows still reference it | Do not delete sold products |
| NO ACTION | Checks FK at the engine-defined check time | Common default |
| CASCADE | Deletes child rows along with the parent | Purely dependent data |
| SET NULL | Sets the child FK to NULL | Category deleted, product remains |
| SET DEFAULT | Sets the FK to DEFAULT | Only if the default is a valid reference |

### 7.1. Do Not Blindly CASCADE on Transactional Data

If deleting a customer cascades down to orders, order_items, and payments, the system could wipe out sales history. For transactional data, it is usually better to:

- Prevent deleting customers who already have orders (RESTRICT/NO ACTION).
- Mark customers as inactive/archived.
- Preserve orders and historical snapshots.

CASCADE is more appropriate for child data whose lifecycle is strictly bound to the parent, such as temporary records or regenerable dependent data. For order_items, choosing CASCADE or RESTRICT depends on the policy for deleting draft orders; in this example, we choose RESTRICT to protect history.

### 7.2. ON UPDATE CASCADE

With surrogate IDs, best practice is **never updating primary keys**. If a business code changes, update the UNIQUE code column without changing the technical ID. ON UPDATE CASCADE can be useful for natural keys, but it modifies many related rows and increases complexity.

### 7.3. Soft Delete

Instead of DELETE:

~~~sql
UPDATE products
SET is_active = FALSE
WHERE product_id = 10;
~~~

The product is discontinued from sale while still being referenced by historical orders. Soft delete does not replace FKs, but it generally fits data that requires preserving history.

## 8. Historical Snapshots: Price and Address at Purchase Time

The list price in products is the **current price**. When creating an order_item, we must capture the actual selling price onto the order line:

~~~text
products.unit_price             = current price
order_items.unit_price          = price at purchase time
order_items.product_name_snapshot = name at purchase time
order_items.sku_snapshot        = SKU at purchase time
~~~

If the product is renamed or its price increases later, older orders still display the exact information from the time of purchase.

Similarly, orders can store snapshots of the recipient and shipping address. The foreign key to customer_addresses verifies that the address belonged to the right customer when the order was created; the snapshot columns preserve historical contents if the address profile is later edited under permitted workflows.

**A snapshot is intentional denormalization**, not a normalization flaw. It records the transactional event as it occurred at that point in time.

## 9. Building the Complete PostgreSQL Schema

This section creates the `sales_demo` schema. Run it on a learning database using an account with CREATE SCHEMA/TABLE privileges. If the schema already exists, use a new test database or proactively rename the schema; do not drop an existing schema just to re-run the example.

### 9.1. Creating the Schema and customers Table

~~~sql
CREATE SCHEMA sales_demo;

CREATE TABLE sales_demo.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code VARCHAR(30) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(254),
    phone VARCHAR(30),
    customer_status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers
        PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_code
        UNIQUE (customer_code),
    CONSTRAINT ck_customers_status
        CHECK (customer_status IN ('ACTIVE', 'INACTIVE', 'BLOCKED'))
);
~~~

Explanation:

- customer_id is the surrogate primary key.
- customer_code is the business key, required and unique.
- full_name is required.
- email and phone might be unknown initially, so NULL is allowed.
- status has DEFAULT ACTIVE and a CHECK restricting allowed values.
- created_at is assigned by the database if INSERT omits the column.

We do not place UNIQUE on email in this example because duplicate/case-sensitivity rules for email must be determined by business requirements and collation. If email serves as a login identifier, you should design a normalized email column and explicit uniqueness.

### 9.2. Creating customer_addresses with a Composite Key

~~~sql
CREATE TABLE sales_demo.customer_addresses (
    customer_id BIGINT NOT NULL,
    address_id SMALLINT NOT NULL,
    address_label VARCHAR(30) NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    address_line VARCHAR(300) NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100),
    postal_code VARCHAR(20),
    is_default BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT pk_customer_addresses
        PRIMARY KEY (customer_id, address_id),
    CONSTRAINT uq_customer_address_label
        UNIQUE (customer_id, address_label),
    CONSTRAINT fk_addresses_customer
        FOREIGN KEY (customer_id)
        REFERENCES sales_demo.customers(customer_id)
        ON DELETE RESTRICT
);
~~~

address_id is unique only within the scope of a single customer. UNIQUE(customer_id,address_label) prevents the same customer from creating two addresses with the same label, such as HOME.

The constraints above do not yet guarantee that each customer has at most one default address. If that invariant is needed, PostgreSQL can use a partial unique index:

~~~sql
CREATE UNIQUE INDEX uq_one_default_address_per_customer
ON sales_demo.customer_addresses(customer_id)
WHERE is_default;
~~~

Partial indexes are an engine-specific feature; an equivalent mechanism is needed when porting to another RDBMS.

### 9.3. Creating categories

~~~sql
CREATE TABLE sales_demo.categories (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY,
    category_code VARCHAR(30) NOT NULL,
    category_name VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT pk_categories
        PRIMARY KEY (category_id),
    CONSTRAINT uq_categories_code
        UNIQUE (category_code),
    CONSTRAINT uq_categories_name
        UNIQUE (category_name)
);
~~~

category_code and category_name are currently required to be unique across the whole table. If category names are only unique within a language or a hierarchy level, the UNIQUE key must be adjusted to the proper scope.

### 9.4. Creating products

~~~sql
CREATE TABLE sales_demo.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku VARCHAR(40) NOT NULL,
    category_id BIGINT,
    product_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_products
        PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku
        UNIQUE (sku),
    CONSTRAINT ck_products_price
        CHECK (unit_price >= 0),
    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id)
        REFERENCES sales_demo.categories(category_id)
        ON DELETE SET NULL
);
~~~

category_id is nullable so products can exist while uncategorized. If a category is deleted, FK SET NULL preserves the product. In historical sales systems, products are typically discontinued using is_active = FALSE rather than DELETE.

### 9.5. Creating orders

~~~sql
CREATE TABLE sales_demo.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_no VARCHAR(30) NOT NULL,
    customer_id BIGINT NOT NULL,
    shipping_address_id SMALLINT,
    shipping_recipient_snapshot VARCHAR(150),
    shipping_address_snapshot VARCHAR(500),
    order_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    currency_code CHAR(3) NOT NULL DEFAULT 'VND',
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_orders
        PRIMARY KEY (order_id),
    CONSTRAINT uq_orders_order_no
        UNIQUE (order_no),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES sales_demo.customers(customer_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_orders_shipping_address
        FOREIGN KEY (customer_id, shipping_address_id)
        REFERENCES sales_demo.customer_addresses(customer_id, address_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_orders_status
        CHECK (
            order_status IN (
                'DRAFT', 'PLACED', 'PAID',
                'CANCELLED', 'FULFILLED'
            )
        ),
    CONSTRAINT ck_orders_shipping_snapshot
        CHECK (
            (shipping_recipient_snapshot IS NULL
             AND shipping_address_snapshot IS NULL)
            OR
            (shipping_recipient_snapshot IS NOT NULL
             AND shipping_address_snapshot IS NOT NULL)
        )
);
~~~

Key points:

- order_no is the unique business order number.
- customer_id NOT NULL and FK guarantee the customer exists.
- The pair (customer_id, shipping_address_id) references the right address of the right customer.
- A NULL shipping_address_id can represent an order that does not require delivery to an address, such as pickup; a composite FK defaults to MATCH SIMPLE, which skips checking the relationship if any referenced column is NULL. customer_id is still enforced by its dedicated FK.
- Recipient and address snapshots must both be NULL or both be non-NULL.
- currency_code is stored on the order so we know which currency the order is denominated in.
- Statuses must belong to the allowed domain; valid state transitions are an additional business rule.

### 9.6. Creating order_items

~~~sql
CREATE TABLE sales_demo.order_items (
    order_id BIGINT NOT NULL,
    line_no SMALLINT NOT NULL,
    product_id BIGINT NOT NULL,
    sku_snapshot VARCHAR(40) NOT NULL,
    product_name_snapshot VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,

    CONSTRAINT pk_order_items
        PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id)
        REFERENCES sales_demo.orders(order_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id)
        REFERENCES sales_demo.products(product_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_order_items_line_no
        CHECK (line_no > 0),
    CONSTRAINT ck_order_items_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_order_items_unit_price
        CHECK (unit_price >= 0),
    CONSTRAINT ck_order_items_discount
        CHECK (
            discount_amount >= 0
            AND discount_amount <= quantity * unit_price
        )
);
~~~

The composite primary key (order_id,line_no) ensures each line has a distinct sequence number within an order. product_id references an existing product; sku_snapshot, product_name_snapshot, and unit_price store the information at the time of sale.

discount_amount is the **total discount for the entire line**, not per unit. Therefore, the upper bound is quantity * unit_price.

We do not place UNIQUE(order_id, product_id) in this example: the same product might appear on multiple lines if they differ by batch, price tier, promotional gift, or discount reason. Only add UNIQUE when the business genuinely forbids repeating a product within one order.

### 9.7. Creating payments

~~~sql
CREATE TABLE sales_demo.payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_id BIGINT NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    payment_method VARCHAR(20) NOT NULL,
    payment_status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    provider_reference VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_payments
        PRIMARY KEY (payment_id),
    CONSTRAINT fk_payments_order
        FOREIGN KEY (order_id)
        REFERENCES sales_demo.orders(order_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_payments_amount
        CHECK (amount > 0),
    CONSTRAINT ck_payments_method
        CHECK (
            payment_method IN (
                'CARD', 'BANK_TRANSFER', 'CASH', 'WALLET'
            )
        ),
    CONSTRAINT ck_payments_status
        CHECK (
            payment_status IN (
                'PENDING', 'SUCCEEDED', 'FAILED', 'REFUNDED'
            )
        )
);
~~~

One order can have multiple payment attempts, so payment_id is its own key and order_id is not UNIQUE. This table models payment attempts; if the business supports partial refunds, refunds should be modeled as separate events/tables rather than merely flipping payment status to REFUNDED.

In this example, payment currency is assumed to match the order's currency. If a payment gateway can charge in a different currency, you need to store payment_currency, exchange rate, original amount, and explicit rounding rules.

## 10. Creating Indexes for Foreign Keys and Common Queries

Primary keys and UNIQUE constraints typically create corresponding indexes. However, many engines **do not automatically create indexes on the referencing columns of foreign keys**. PostgreSQL does not auto-create indexes on child FK columns; SQL Server and Oracle also require separate consideration. MySQL InnoDB typically creates the necessary index for an FK if no suitable index already exists. SQLite does not automatically create every index needed for join queries.

PostgreSQL example:

~~~sql
CREATE INDEX ix_products_category
ON sales_demo.products(category_id);

CREATE INDEX ix_orders_customer_placed
ON sales_demo.orders(customer_id, placed_at DESC);

CREATE INDEX ix_orders_shipping_address
ON sales_demo.orders(customer_id, shipping_address_id);

CREATE INDEX ix_order_items_product
ON sales_demo.order_items(product_id);

CREATE INDEX ix_payments_order
ON sales_demo.payments(order_id);
~~~

Notes:

- PK(customer_id,address_id) already has an index with customer_id as the leading column, so there is no need to create an extra single-column index on customer_id unless a concrete workload proves it necessary.
- PK(order_id,line_no) supports querying order_items by order_id; it does not efficiently support querying by product_id, so ix_order_items_product is useful for that access path.
- The FK from orders to customer_addresses uses the pair customer_id,shipping_address_id; an appropriate index supports related checks, deletes, and updates.
- Do not index every column solely because it appears in an FK or WHERE clause. Indexes consume storage and add write overhead.

Inspect execution plans using EXPLAIN on representative data. For small tables, the planner may choose a sequential table scan even when an index exists.

## 11. Loading Sample Data by Business Keys

The tables use auto-generated identity columns, so we look up IDs by querying business keys rather than assuming IDENTITY always starts at 1.

### 11.1. Customers

~~~sql
INSERT INTO sales_demo.customers
    (customer_code, full_name, email, phone)
VALUES
    ('CUST-001', 'An Nguyen', 'an@example.test', '0900000001'),
    ('CUST-002', 'Binh Tran', 'binh@example.test', '0900000002');
~~~

### 11.2. Addresses

~~~sql
INSERT INTO sales_demo.customer_addresses
    (customer_id, address_id, address_label,
     recipient_name, address_line, city, province, is_default)
SELECT
    customer_id, 1, 'HOME',
    full_name, '12 Nguyen Trai', 'Ho Chi Minh City',
    'Ho Chi Minh City', TRUE
FROM sales_demo.customers
WHERE customer_code = 'CUST-001';

INSERT INTO sales_demo.customer_addresses
    (customer_id, address_id, address_label,
     recipient_name, address_line, city, province, is_default)
SELECT
    customer_id, 2, 'HOME',
    full_name, '25 Le Loi', 'Da Nang',
    'Da Nang', TRUE
FROM sales_demo.customers
WHERE customer_code = 'CUST-002';
~~~

The second customer's address_id is set to 2 only to illustrate that address_id is scoped per customer; it does not have to be contiguous within each customer.

### 11.3. Categories and Products

~~~sql
INSERT INTO sales_demo.categories(category_code, category_name)
VALUES
    ('ACCESSORY', 'Accessories'),
    ('OFFICE', 'Office equipment');

INSERT INTO sales_demo.products
    (sku, category_id, product_name, unit_price)
SELECT
    'KB-001', category_id, 'Mechanical Keyboard', 850000
FROM sales_demo.categories
WHERE category_code = 'ACCESSORY';

INSERT INTO sales_demo.products
    (sku, category_id, product_name, unit_price)
SELECT
    'MS-001', category_id, 'Wireless Mouse', 350000
FROM sales_demo.categories
WHERE category_code = 'ACCESSORY';

INSERT INTO sales_demo.products
    (sku, category_id, product_name, unit_price)
SELECT
    'DSK-001', category_id, 'Office Desk', 2500000
FROM sales_demo.categories
WHERE category_code = 'OFFICE';
~~~

### 11.4. Orders

~~~sql
INSERT INTO sales_demo.orders
    (order_no, customer_id, shipping_address_id,
     shipping_recipient_snapshot, shipping_address_snapshot,
     order_status, currency_code)
SELECT
    'SO-2026-001',
    c.customer_id,
    a.address_id,
    a.recipient_name,
    a.address_line || ', ' || a.city,
    'PAID',
    'VND'
FROM sales_demo.customers AS c
JOIN sales_demo.customer_addresses AS a
    ON a.customer_id = c.customer_id
WHERE c.customer_code = 'CUST-001'
  AND a.address_label = 'HOME';

INSERT INTO sales_demo.orders
    (order_no, customer_id, order_status, currency_code)
SELECT
    'SO-2026-002',
    customer_id,
    'PLACED',
    'VND'
FROM sales_demo.customers
WHERE customer_code = 'CUST-002';
~~~

The second order omits a shipping address in this example; both shipping snapshots remain NULL. If the system requires every delivery order to have an address, add a fulfillment_method column and a corresponding CHECK constraint.

### 11.5. Order Items

~~~sql
INSERT INTO sales_demo.order_items
    (order_id, line_no, product_id,
     sku_snapshot, product_name_snapshot,
     quantity, unit_price, discount_amount)
SELECT
    o.order_id, 1, p.product_id,
    p.sku, p.product_name,
    1, p.unit_price, 0
FROM sales_demo.orders AS o
CROSS JOIN sales_demo.products AS p
WHERE o.order_no = 'SO-2026-001'
  AND p.sku = 'KB-001';

INSERT INTO sales_demo.order_items
    (order_id, line_no, product_id,
     sku_snapshot, product_name_snapshot,
     quantity, unit_price, discount_amount)
SELECT
    o.order_id, 2, p.product_id,
    p.sku, p.product_name,
    2, p.unit_price, 50000
FROM sales_demo.orders AS o
CROSS JOIN sales_demo.products AS p
WHERE o.order_no = 'SO-2026-001'
  AND p.sku = 'MS-001';

INSERT INTO sales_demo.order_items
    (order_id, line_no, product_id,
     sku_snapshot, product_name_snapshot,
     quantity, unit_price, discount_amount)
SELECT
    o.order_id, 1, p.product_id,
    p.sku, p.product_name,
    1, p.unit_price, 0
FROM sales_demo.orders AS o
CROSS JOIN sales_demo.products AS p
WHERE o.order_no = 'SO-2026-002'
  AND p.sku = 'DSK-001';
~~~

Snapshot prices are copied from products at INSERT time. In a real application, reading the price and creating the order should execute inside a transaction with appropriate locking/pricing rules so the price does not change between the two steps.

### 11.6. Payments

~~~sql
INSERT INTO sales_demo.payments
    (order_id, amount, payment_method, payment_status)
SELECT order_id, 1500000, 'CARD', 'SUCCEEDED'
FROM sales_demo.orders
WHERE order_no = 'SO-2026-001';

INSERT INTO sales_demo.payments
    (order_id, amount, payment_method, payment_status)
SELECT order_id, 1000000, 'BANK_TRANSFER', 'PENDING'
FROM sales_demo.orders
WHERE order_no = 'SO-2026-002';
~~~

Order 001 has two line items: a keyboard for 850,000 and two mice for 700,000 minus a 50,000 discount, totaling 1,500,000. The succeeded payment is 1,500,000. Order 002 has one desk for 2,500,000 and one pending payment of 1,000,000.

## 12. Calculating Order and Payment Totals at the Right Grain

Line total:

~~~sql
quantity * unit_price - discount_amount
~~~

The order total is the SUM of the line items. The paid total is the SUM of the payments. Do not directly JOIN order_items with payments and sum both if an order can have multiple line items and multiple payments, because joining two 1:N relationships multiplies the rows.

### 12.1. Safe Aggregation Query

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price - discount_amount) AS order_total
    FROM sales_demo.order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM sales_demo.payments
    GROUP BY order_id
)
SELECT
    o.order_no,
    o.order_status,
    COALESCE(it.order_total, 0) AS order_total,
    COALESCE(pt.paid_total, 0) AS paid_total
FROM sales_demo.orders AS o
LEFT JOIN item_totals AS it
    ON it.order_id = o.order_id
LEFT JOIN payment_totals AS pt
    ON pt.order_id = o.order_id
ORDER BY o.order_no;
~~~

FILTER is PostgreSQL syntax. On engines that do not support aggregate FILTER, use SUM(CASE WHEN payment_status = 'SUCCEEDED' THEN amount ELSE 0 END).

### 12.2. Expected Result

| order_no | order_status | order_total | paid_total |
| --- | --- | ---: | ---: |
| SO-2026-001 | PAID | 1,500,000 | 1,500,000 |
| SO-2026-002 | PLACED | 2,500,000 | 0 |

The 1,000,000 PENDING payment is not counted in paid_total. If items and payments were joined directly, order 001 has 2 items and 1 payment; once multiple payment attempts exist, totals would be duplicated.

### 12.3. Why Not Store order_total Immediately?

You can store total amounts on orders to speed up reads or freeze a confirmed total, but doing so requires synchronization rules:

- Recalculate whenever an order_item is added, updated, or deleted.
- Handle concurrent transactions.
- Distinguish subtotal before tax, tax, shipping fees, discounts, and amount due.
- Store currency and rounding policy.
- Run reconciliation processes to detect stored totals diverging from line-item details.

In this foundational schema, totals are computed from order_items to avoid two conflicting sources of truth. Once an order is finalized, the system can persist confirmed total snapshots under a controlled design.

## 13. Testing Constraints: Valid and Invalid Data

A schema is truly useful only when tested in both directions:

- Valid data must succeed on INSERT.
- Invalid data must be rejected by the database.

### 13.1. Test Duplicate SKU

~~~sql
INSERT INTO sales_demo.products
    (sku, product_name, unit_price)
VALUES
    ('KB-001', 'Another Keyboard', 700000);
~~~

Expected: UNIQUE violation on uq_products_sku.

### 13.2. Test Negative Price

~~~sql
INSERT INTO sales_demo.products
    (sku, product_name, unit_price)
VALUES
    ('BAD-PRICE', 'Invalid Product', -1);
~~~

Expected: CHECK violation on ck_products_price.

### 13.3. Test Zero Quantity

~~~sql
INSERT INTO sales_demo.order_items
    (order_id, line_no, product_id,
     sku_snapshot, product_name_snapshot,
     quantity, unit_price, discount_amount)
SELECT
    o.order_id, 9, p.product_id,
    p.sku, p.product_name,
    0, p.unit_price, 0
FROM sales_demo.orders AS o
CROSS JOIN sales_demo.products AS p
WHERE o.order_no = 'SO-2026-001'
  AND p.sku = 'KB-001';
~~~

Expected: CHECK violation on quantity > 0.

### 13.4. Test Discount Greater Than Line Value

~~~sql
INSERT INTO sales_demo.order_items
    (order_id, line_no, product_id,
     sku_snapshot, product_name_snapshot,
     quantity, unit_price, discount_amount)
SELECT
    o.order_id, 10, p.product_id,
    p.sku, p.product_name,
    1, p.unit_price, p.unit_price + 1
FROM sales_demo.orders AS o
CROSS JOIN sales_demo.products AS p
WHERE o.order_no = 'SO-2026-001'
  AND p.sku = 'KB-001';
~~~

Expected: violation on ck_order_items_discount.

### 13.5. Test FK Referencing Nonexistent Customer

~~~sql
INSERT INTO sales_demo.orders(order_no, customer_id)
VALUES ('SO-INVALID-CUSTOMER', 999999);
~~~

Expected: foreign key violation on fk_orders_customer.

### 13.6. Test Address Belonging to Another Customer

Suppose CUST-001 has address_id = 1 and CUST-002 has address_id = 2:

~~~sql
INSERT INTO sales_demo.orders
    (order_no, customer_id, shipping_address_id)
SELECT
    'SO-INVALID-ADDRESS',
    c1.customer_id,
    a2.address_id
FROM sales_demo.customers AS c1
CROSS JOIN sales_demo.customer_addresses AS a2
JOIN sales_demo.customers AS c2
    ON c2.customer_id = a2.customer_id
WHERE c1.customer_code = 'CUST-001'
  AND c2.customer_code = 'CUST-002';
~~~

Expected: violation on fk_orders_shipping_address because the pair (customer CUST-001, address 2) does not exist, even though address 2 exists for CUST-002.

### 13.7. Test Duplicate line_no in the Same Order

Insert another row with the same order_id and line_no = 1 for order SO-2026-001. Expect a PRIMARY KEY error on pk_order_items. Having the same line_no = 1 in order SO-2026-002 is valid because order_id differs.

## 14. NULL, UNIQUE, and CHECK: Pitfalls to Understand

### 14.1. CHECK Does Not Replace NOT NULL

~~~sql
quantity INTEGER CHECK (quantity > 0)
~~~

If quantity is NULL, the expression quantity > 0 evaluates to UNKNOWN. In many RDBMSs, CHECK does not reject UNKNOWN. Therefore, required columns must declare:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

### 14.2. UNIQUE and NULL Behavior Differs Across Engines

Do not assume UNIQUE(email) handles NULL identically across all engines:

- PostgreSQL allows multiple NULLs in a unique constraint by default; supported versions provide the NULLS NOT DISTINCT option.
- MySQL generally allows multiple NULLs in a UNIQUE index.
- SQL Server standard unique constraints/indexes allow only one NULL value in a single column; a filtered unique index can be used when NULLs should be ignored.
- Oracle allows multiple NULL rows in a unique key according to Oracle rules; composite keys have specific nuances.
- SQLite allows multiple NULLs in UNIQUE.

If email is optional yet provided emails must be unique, the design must check the specific engine behavior. On SQL Server, you can use:

~~~sql
CREATE UNIQUE INDEX uq_customers_email_not_null
ON dbo.Customers(email)
WHERE email IS NOT NULL;
~~~

This is a filtered index, not portable syntax.

### 14.3. Empty Strings

PostgreSQL, MySQL, SQL Server, and SQLite distinguish NULL from empty strings in the standard way. Oracle treats empty character strings as NULL in many SQL contexts. If a required code field must not be blank, NOT NULL alone may not suffice on engines that treat whitespace-only or empty strings as valid values; appropriate CHECKs/validation are needed.

## 15. Multi-Column Constraints and Business Rules

CHECK can evaluate multiple columns within the same row:

~~~sql
CHECK (discount_amount <= quantity * unit_price)
~~~

Another example:

~~~sql
CHECK (
    (shipping_recipient_snapshot IS NULL
     AND shipping_address_snapshot IS NULL)
    OR
    (shipping_recipient_snapshot IS NOT NULL
     AND shipping_address_snapshot IS NOT NULL)
)
~~~

This ensures the recipient and address snapshots are either both present or both absent.

### 15.1. CHECK Is Not a Cross-Table Query

Do not write CHECK constraints intended to read another table—for example, “total payments must not exceed order_total”—if the engine does not support it or does not guarantee cross-table consistency. PostgreSQL CHECK constraints are designed for conditions on the current row and do not track changes in other rows.

Cross-table rules typically require:

- Appropriate transactions and locking.
- Triggers when truly necessary in the database.
- Stored procedures as the single write path.
- A ledger/aggregate model with explicit invariants.

### 15.2. Some Rules Cannot Be Expressed with FKs Alone

For example:

- A PAID order must have at least one SUCCEEDED payment.
- Cannot refund more than the paid amount.
- Cannot transition from CANCELLED to FULFILLED.
- Each customer has only one default address.
- Total stock quantity stays non-negative under concurrent transactions.

Some rules can use partial unique indexes, triggers, or deferred constraints; others require transactions and locking. Do not try to cram every business rule into a simple CHECK constraint.

## 16. DEFERRABLE Constraints and Write Ordering

Some systems allow deferring constraint checks until the end of a transaction:

~~~sql
CONSTRAINT fk_example
FOREIGN KEY (parent_id)
REFERENCES parent_table(parent_id)
DEFERRABLE INITIALLY DEFERRED
~~~

In PostgreSQL, SET CONSTRAINTS can change when DEFERRABLE constraints are checked within a transaction.

This is useful when creating/updating a group of mutually referencing records where only the end-of-transaction state is valid. Avoid enabling deferred checking for every FK, as it changes when errors surface and complicates testing.

Deferrability varies by RDBMS:

- PostgreSQL supports deferrable for several constraint types.
- Oracle supports DEFERRABLE/INITIALLY DEFERRED for certain constraints.
- SQLite supports deferred foreign keys.
- MySQL InnoDB does not support deferred FKs in an equivalent way.
- SQL Server lacks an equivalent general DEFERRABLE constraint syntax.

## 17. Deletion Rules in the Sales Schema

Build a decision matrix before choosing ON DELETE behaviors:

| Relationship | Behavior in Example | Reason |
| --- | --- | --- |
| customers → customer_addresses | RESTRICT | Do not delete a customer with dependent addresses |
| customers → orders | RESTRICT | Preserve order history |
| customer_addresses → orders | RESTRICT | Preserve referenced address and snapshot |
| categories → products | SET NULL | Products remain when category is deleted |
| orders → order_items | RESTRICT | Prevent accidental deletion of historical order lines |
| products → order_items | RESTRICT | Do not delete products that have been sold |
| orders → payments | RESTRICT | Protect transaction history |

In practice, CASCADE may be chosen for order_items if deletion is allowed only for DRAFT orders under a well-defined deletion workflow. Once payments or invoices exist, however, cascading deletes are generally inappropriate.

### 17.1. Do Not Delete History to “Clean Up the Catalog”

To discontinue a product:

~~~sql
UPDATE sales_demo.products
SET is_active = FALSE
WHERE sku = 'KB-001';
~~~

To deactivate a customer:

~~~sql
UPDATE sales_demo.customers
SET customer_status = 'INACTIVE'
WHERE customer_code = 'CUST-001';
~~~

Transactional data keeps valid foreign keys intact.

## 18. Normalization and Intentional Snapshots

The schema above separates:

- Customer details from orders.
- Categories from products.
- Order headers from line items.
- Payments from order headers.

This avoids repeating current master data across every order. However, order_items stores name/SKU/price snapshots, and orders stores address snapshots. This is intentional duplication to preserve history.

### 18.1. Why Not Just JOIN products to Display Names?

If a product is renamed from “Mechanical Keyboard” to “Keyboard Pro”, joining products would show the new name on past orders. The snapshot retains the name sold at the time of purchase.

### 18.2. Why Not Just JOIN customer_addresses?

If a customer edits an address or moves, older orders must still show the delivery address at the time of ordering. The snapshot in orders preserves business evidence; the address FK identifies the source address when needed.

### 18.3. When Should Snapshots Be Immutable?

After an order is finalized, critical snapshots should generally not be arbitrarily modified. This can be enforced via UPDATE permissions, stored procedures, or triggers. A basic schema does not guarantee historical immutability using FKs and CHECKs alone.

## 19. Safe Schema Changes via Migrations

Suppose the orders table is live in production and needs a NOT NULL order_status column added.

You cannot always add a NOT NULL column immediately once a table already contains data. A typical migration path is:

1. Add the column allowing NULL or with a suitable DEFAULT.
2. Backfill existing data according to business rules.
3. Verify no NULLs or invalid values remain.
4. Add CHECK/NOT NULL/UNIQUE/FK using a low-locking strategy.
5. Update the application to read/write the new column.
6. Monitor for errors and confirm constraints are validated.

PostgreSQL offers options such as ADD CONSTRAINT NOT VALID followed by VALIDATE CONSTRAINT for certain FKs/CHECKs, separating constraint creation from validating all existing data. Unique constraints often require a dedicated index strategy, such as CREATE UNIQUE INDEX CONCURRENTLY followed by attaching the constraint when appropriate.

### 19.1. Migrations Must Audit Existing Data

Before adding UNIQUE:

~~~sql
SELECT sku, COUNT(*)
FROM products
GROUP BY sku
HAVING COUNT(*) > 1;
~~~

Before adding an FK:

~~~sql
SELECT o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

Before adding CHECK quantity > 0:

~~~sql
SELECT *
FROM order_items
WHERE quantity <= 0
   OR quantity IS NULL;
~~~

Violating rows must be resolved before validating the constraint. Never delete or alter production data without an approved business rule.

## 20. Differences Across Database Management Systems

The schema in Section 9 targets PostgreSQL. When porting to another engine, you must adapt both syntax and semantics.

### 20.1. Identity / Auto-Generated Keys

| System | Common Approach |
| --- | --- |
| PostgreSQL | GENERATED ALWAYS AS IDENTITY |
| MySQL | AUTO_INCREMENT |
| SQL Server | IDENTITY(1,1) |
| Oracle | GENERATED BY DEFAULT AS IDENTITY |
| SQLite | INTEGER PRIMARY KEY; use AUTOINCREMENT only when strictly needing the no-rowid-reuse rule |

Identity/auto-increment does not guarantee contiguous numbers. Rollbacks, caching, insert failures, or concurrent transactions can create gaps. Do not use IDs as invoice numbers that must be gapless by law or business rules without a dedicated numbering generator.

### 20.2. Boolean Type

| System | Common Type |
| --- | --- |
| PostgreSQL | BOOLEAN |
| MySQL | BOOLEAN/BOOL as an alias for TINYINT(1) |
| SQL Server | BIT |
| Oracle | No standard SQL BOOLEAN for table columns across common usage; typically NUMBER(1) or CHAR with CHECK |
| SQLite | Commonly INTEGER 0/1 by convention or an appropriate STRICT table |

### 20.3. Date and Time Types

PostgreSQL has TIMESTAMP WITH TIME ZONE/TIMESTAMPTZ; MySQL has TIMESTAMP/DATETIME with different semantics; SQL Server has datetime2/datetimeoffset; Oracle has TIMESTAMP WITH TIME ZONE; SQLite has no dedicated datetime storage class and stores TEXT/REAL/INTEGER by convention.

For events occurring at a specific instant, store an instant with timezone/UTC under an explicit policy. For business dates without times, use DATE. Do not arbitrarily store birthdates or invoice dates as timestamps.

### 20.4. CHECK

MySQL enforces CHECK constraints only in modern versions starting from 8.0.16; older versions parse but ignore the constraint. SQL Server, Oracle, PostgreSQL, and SQLite support CHECK with varying details.

### 20.5. ON DELETE

PostgreSQL/MySQL/SQLite support RESTRICT/NO ACTION with their own rules. SQL Server and Oracle typically use NO ACTION or default behavior instead of ON DELETE RESTRICT syntax. MySQL InnoDB supports CASCADE, SET NULL, and RESTRICT/NO ACTION depending on the engine. Always verify the actual version and storage engine.

### 20.6. Deferred Constraints

Do not copy DEFERRABLE INITIALLY DEFERRED verbatim across every RDBMS. PostgreSQL, Oracle, and SQLite support it within defined limits; MySQL InnoDB and SQL Server do not offer equivalent deferred FK semantics.

## 21. Skeleton DDL Examples by Engine

The following examples only illustrate declaring identity, keys, and selected data types; they are not the full sales schema to copy verbatim across engines.

### 21.1. MySQL 8.0+

~~~sql
CREATE TABLE customers (
    customer_id BIGINT NOT NULL AUTO_INCREMENT,
    customer_code VARCHAR(30) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    customer_status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customers_code (customer_code),
    CONSTRAINT ck_customers_status
        CHECK (customer_status IN ('ACTIVE', 'INACTIVE', 'BLOCKED'))
) ENGINE = InnoDB;
~~~

Choose InnoDB for transactions and FKs. Verify the MySQL version to ensure CHECK constraints are enforced.

### 21.2. SQL Server

~~~sql
CREATE TABLE dbo.Customers (
    CustomerId BIGINT IDENTITY(1,1) NOT NULL,
    CustomerCode VARCHAR(30) NOT NULL,
    FullName NVARCHAR(150) NOT NULL,
    CustomerStatus VARCHAR(16) NOT NULL
        CONSTRAINT df_customers_status DEFAULT 'ACTIVE',
    CONSTRAINT pk_customers PRIMARY KEY (CustomerId),
    CONSTRAINT uq_customers_code UNIQUE (CustomerCode),
    CONSTRAINT ck_customers_status
        CHECK (CustomerStatus IN ('ACTIVE', 'INACTIVE', 'BLOCKED'))
);
~~~

SQL Server uses NVARCHAR for Unicode under the traditional UTF-16 model; varchar can store UTF-8 when paired with a supporting collation.

### 21.3. Oracle

~~~sql
CREATE TABLE customers (
    customer_id NUMBER GENERATED BY DEFAULT AS IDENTITY,
    customer_code VARCHAR2(30 CHAR) NOT NULL,
    full_name VARCHAR2(150 CHAR) NOT NULL,
    customer_status VARCHAR2(16 CHAR) DEFAULT 'ACTIVE' NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_code UNIQUE (customer_code),
    CONSTRAINT ck_customers_status
        CHECK (customer_status IN ('ACTIVE', 'INACTIVE', 'BLOCKED'))
);
~~~

Oracle uses VARCHAR2 and NUMBER; choose CHAR or BYTE semantics appropriately for multi-byte character limits.

### 21.4. SQLite

~~~sql
PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    customer_status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (customer_status IN ('ACTIVE', 'INACTIVE', 'BLOCKED'))
);
~~~

In SQLite, INTEGER PRIMARY KEY aliases rowid under special rules. Enable PRAGMA foreign_keys = ON per connection when FK enforcement is needed; never assume every connection turns it on automatically.

## 22. Verifying Schema and Data

After creating tables and seeding data, verify:

### 22.1. Row Counts

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM sales_demo.customers
UNION ALL
SELECT 'orders', COUNT(*)
FROM sales_demo.orders
UNION ALL
SELECT 'order_items', COUNT(*)
FROM sales_demo.order_items
UNION ALL
SELECT 'payments', COUNT(*)
FROM sales_demo.payments;
~~~

Expected:

| table_name | row_count |
| --- | ---: |
| customers | 2 |
| orders | 2 |
| order_items | 3 |
| payments | 2 |

### 22.2. Checking for Orders Without Line Items

~~~sql
SELECT o.order_no
FROM sales_demo.orders AS o
LEFT JOIN sales_demo.order_items AS i
    ON i.order_id = o.order_id
WHERE i.order_id IS NULL;
~~~

With the sample fixture, no rows are returned because both orders have at least one line item.

### 22.3. Checking for Shipping Addresses Not Belonging to the Customer

The FK already prevents invalid data, but an audit query is useful when migrating legacy data:

~~~sql
SELECT
    o.order_no,
    o.customer_id,
    o.shipping_address_id
FROM sales_demo.orders AS o
LEFT JOIN sales_demo.customer_addresses AS a
    ON a.customer_id = o.customer_id
   AND a.address_id = o.shipping_address_id
WHERE o.shipping_address_id IS NOT NULL
  AND a.address_id IS NULL;
~~~

An empty result is the desired state.

### 22.4. Checking for Products with Duplicate SKUs

~~~sql
SELECT sku, COUNT(*)
FROM sales_demo.products
GROUP BY sku
HAVING COUNT(*) > 1;
~~~

Empty result. The UNIQUE constraint protects new data; audit queries are valuable when preparing migrations or validating imported data.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using email as PK | Changing email alters relationships | Use surrogate key and business UNIQUE |
| No UNIQUE on SKU/order_no | Duplicate business codes | Add alternate key |
| Allowing unintentional NULL on FK | Orphaned child rows without relation | Use NOT NULL when relationship is mandatory |
| CHECK without NOT NULL | NULLs can bypass CHECK | Pair with NOT NULL |
| Using FLOAT for money | Rounding errors | Use NUMERIC/DECIMAL |
| Storing only current price and joining for old orders | Order history mutates with catalog | Store unit_price snapshot |
| Separate FKs for customer_id and address_id | Address can belong to a different customer | Composite FK (customer_id,address_id) |
| Using CASCADE on orders/payments | Wipes out transaction history | Use RESTRICT/soft delete |
| UNIQUE on optional email without checking NULL semantics | Behavior differs across RDBMSs | Test NULLs and collation per engine |
| Not indexing child FK columns | Joins/parent deletes can be costly | Inspect existing indexes, add as needed |
| Unwarranted UNIQUE(order_id,product_id) | Prevents same product on multiple lines | Add only if genuinely forbidden |
| Joining items and payments then summing together | Fan-out inflates totals | Aggregate each branch first |
| Trying to read other tables in CHECK | Does not guarantee cross-table invariants | Use transactions/triggers/procedures |
| Using IDENTITY as sequential invoice numbers | Gaps occur and fail business rules | Dedicated business sequence generator |
| Deleting sold products | Breaks historical links | Discontinue using is_active |
| Mixing order header and lines in one table | Repeats customer/order details | Split orders and order_items |
| Choosing VARCHAR(n) without knowing units | Unicode length errors | Clarify byte vs. character semantics |
| Adding constraints on dirty legacy data | Migration fails | Audit and backfill first |

## 24. Hands-on Exercises

Implement the schema on a learning database. Before each change, predict which constraint will accept or reject it.

1. Draw an ERD for customers, customer_addresses, categories, products, orders, order_items, and payments.
2. State the grain of each table.
3. Explain why customers has both customer_id and customer_code.
4. Create PK and UNIQUE for customers.
5. Create the composite key (customer_id,address_id) for customer_addresses.
6. Create UNIQUE(customer_id,address_label).
7. Create the FK from addresses to customers with ON DELETE RESTRICT.
8. Create products with a unique SKU and NUMERIC price.
9. Create the category_id FK with ON DELETE SET NULL.
10. Create orders with a unique order_no and customer_id FK.
11. Create the composite FK ensuring shipping_address belongs to the right customer.
12. Try assigning customer B's address to customer A's order and verify the error.
13. Create order_items with composite PK (order_id,line_no).
14. Test line_no <= 0 and quantity = 0.
15. Test discount_amount greater than the line value.
16. Store product_name_snapshot, sku_snapshot, and unit_price snapshot.
17. Rename a product or change its price after placing an order; verify the snapshot stays unchanged.
18. Create payments for one order with two payment attempts.
19. Test payment amount equal to 0 and negative values.
20. Write a query to compute order_total from order_items.
21. Write a query to compute paid_total using only SUCCEEDED payments.
22. Intentionally JOIN order_items and payments directly; explain the fan-out.
23. Fix the query using two separate aggregate CTEs.
24. Build an ON DELETE matrix for every relationship and explain each choice.
25. Try deleting a customer who has orders; verify RESTRICT.
26. Try deleting a category referenced by a product; verify category_id becomes NULL.
27. Create a partial unique index ensuring each customer has at most one default address in PostgreSQL.
28. Test the difference between UNIQUE and UNIQUE + NOT NULL.
29. Test CHECK on a nullable column and explain UNKNOWN.
30. Write a migration adding NOT NULL to a table that already contains data.
31. Create an index for the product_id FK in order_items and inspect EXPLAIN.
32. Compare identity syntax across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
33. Write equivalent customers DDL on MySQL InnoDB.
34. Write equivalent customers DDL on SQL Server.
35. Write equivalent customers DDL on Oracle.
36. Write equivalent customers DDL on SQLite and enable foreign_keys.
37. Test UNIQUE with multiple NULLs on each engine.
38. Design a refunds table for partial refunds.
39. Propose a way to protect order snapshots after an order transitions to PAID.
40. Write a negative test suite covering PK, FK, UNIQUE, NOT NULL, CHECK, and DEFAULT.

### Self-Check Questions

**Question 1.** Are PRIMARY KEY and UNIQUE completely identical?

**Answer:** No. A table has only one primary key definition; a table can have multiple UNIQUE constraints and NULL semantics vary by engine. A primary key is always non-NULL.

**Question 2.** If a surrogate key exists, do we still need UNIQUE on SKU?

**Answer:** Yes, if SKU must be unique according to business rules. A technical ID does not replace an alternate key.

**Question 3.** Does CHECK(quantity > 0) automatically reject NULL?

**Answer:** Not in many systems; combine with NOT NULL if required.

**Question 4.** Why does orders need a composite FK to customer_addresses?

**Answer:** To guarantee the referenced address belongs to the order's customer, not just any arbitrary customer.

**Question 5.** Why store unit_price in order_items?

**Answer:** To preserve the selling price at purchase time when catalog prices change.

**Question 6.** Should deleting customers CASCADE to orders and payments?

**Answer:** Usually not for historical transactional data; use RESTRICT/soft delete according to policy.

**Question 7.** Should FLOAT be used for money?

**Answer:** No; use DECIMAL/NUMERIC or integers in a defined currency unit.

**Question 8.** Does PostgreSQL automatically create an index on the referencing column side of every FK?

**Answer:** No. You must check and create appropriate indexes when queries or maintenance require them.

**Question 9.** Does SUM(DISTINCT amount) fix the fan-out bug when joining multiple line items?

**Answer:** No. Two distinct orders or payments with the same amount would be collapsed; aggregate at the proper grain.

**Question 10.** Can CHECK guarantee that total payments do not exceed order_total when the data spans two tables?

**Answer:** Not with a simple single-row CHECK; it requires transactions/triggers/procedures and concurrency control.

## 25. Key Takeaways

A solid sales schema starts with **grain and relationships**, and only then selects keys:

- Use stable **surrogate primary keys** for core entities.
- Protect business codes with **UNIQUE + NOT NULL**.
- Use **foreign keys** to keep relationships valid.
- Use **composite keys** when uniqueness is scoped, such as customer addresses or order lines.
- Use **CHECK** for row-level conditions, **NOT NULL** for mandatory values, and **DEFAULT** for default values.
- Choose **ON DELETE** based on data lifecycle; protect transaction history rather than blindly cascading deletes.
- Store **snapshots of price, product name, and address** when events must be preserved as of purchase time.
- Use **NUMERIC/DECIMAL** for money and index based on real queries.

In the hands-on schema, customers, customer_addresses, categories, products, orders, order_items, and payments are separated according to their proper grain. The composite key (customer_id,shipping_address_id) prevents an order from referencing another customer's address; PK (order_id,line_no) identifies lines within an order; snapshots preserve historical prices and names; and FK/UNIQUE/CHECK constraints protect data even when multiple applications write concurrently.

Finally, **keys and constraints do not replace all business logic**. CHECK does not automatically inspect sums in other tables, FKs do not enforce valid order state transitions, identity columns do not issue gapless invoice numbers, and parent-side indexes do not automatically optimize every child-side query. Combine schema design, transactions, write permissions, negative testing, and planned migrations. When moving between PostgreSQL, MySQL, SQL Server, Oracle, and SQLite, verify semantics rather than merely renaming data types.
