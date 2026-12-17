# Naming Tables, Columns, Keys, and Constraints Consistently

A sales system might be designed with tables `Customer`, `tblProduct`, `ORDER_DATA`, and `orderDetail`, where the customer ID is named `id`, `CustomerID`, `cust_no`, or `customer_code` respectively. Although the SQL may still run, inconsistency makes the structure hard for developers to understand, makes incorrect JOINs easy, forces extra mapping code, and increases maintenance effort.

A **naming convention** is a unified set of principles for expressing the meaning of **tables, columns, keys, constraints, and indexes** with readable, predictable, unambiguous names. This is not merely aesthetic: good names help learners recognize relationships between entities, the rationale behind constraints, and proper SQL usage.

This lesson belongs to the **Relational Design** chapter of **DATABASE_FUNDAMENTALS**. Consistent naming directly supports table design, keys and integrity constraints, normalization, SQL authoring, application data access, DBMS operations, and data integration across systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Establish a naming convention applicable consistently to **tables, columns, primary keys, foreign keys, constraints, and indexes**.
2. Distinguish names expressing **entities**, **attributes**, **business codes**, **technical identifiers**, and **referential relationships**.
3. Read and understand common conventions such as `snake_case` and prefixes `pk_`, `fk_`, `uq_`, `ck_`, and `idx_`.
4. Explain why a single system must stay consistent on singular/plural usage, letter casing, data-type suffixes, and abbreviations.
5. Design a consistently named PostgreSQL schema covering 1:N relationships, detail tables, composite keys, and integrity constraints.
6. Recognize risks when renaming database objects, integrating ORMs/APIs, migrating, and working across multiple DBMSs.
7. Build a checklist and review process for object names before deployment.

## 2. Core Principle: A Name Must Express Exactly One Meaning

A good object name typically satisfies these criteria:

| Criterion | Meaning | Example |
|---|---|---|
| **Clear** | Readers understand what the object represents without guessing. | `sales_orders` instead of `data2`. |
| **Consistent** | Objects in the same role follow the same convention. | `customer_id` in the customers table and every FK to customers. |
| **Specific enough** | Avoid overly broad or ambiguous words. | `paid_at` instead of `date`. |
| **Concise enough** | Not needlessly long while keeping meaning intact. | `order_number` instead of `unique_external_human_readable_order_number_value`. |
| **Stable** | Name describes a durable concept, not temporary traits. | `customers` instead of `new_customers_2026` for the main table. |
| **Portable** | Minimizes rules tied to syntax quirks of one DBMS. | `created_at` needs no special identifier quoting. |
| **Verifiable** | Teams can check rules via review or linting tools. | Every FK follows `fk_<child_table>_<referencing_column>`. |

**There is no single naming standard that is uniquely right for every product.** Using `customers` or `customer` can both be reasonable. What matters more is choosing one convention, documenting it, and applying it consistently—even as new team members or systems join.

### 2.1. Distinguishing Consistency from Identicality

Consistency does **not** mean every table must have columns named `name` and `id`, or every relationship must use a single-column key.

For example:

- `customers.customer_id` and `products.product_id` follow the same `<entity>_id` rule.
- `sales_order_items.sales_order_id` clearly shows it references the sales orders table.
- `sales_order_items.line_no` is the line sequence number **within an order**, not a global identifier.
- `products.sku` is a product business code; do not rename it to `product_id` merely because both locate a product.

Names must preserve distinctions between **different business concepts**, rather than forcing distinct concepts into a single generic name for brevity.

## 3. Choosing Technical Conventions for SQL Names

A practical convention set in PostgreSQL and many SQL systems is:

- Use **lowercase** and **`snake_case`**: `sales_order_items`, `unit_price`, `created_at`.
- Use English names, ASCII characters, letters, digits, and underscores; avoid spaces, hyphens, and characters requiring quoting.
- Name tables with business-meaningful **nouns or noun phrases**.
- Name columns after **single attributes**, including unit or role clearly when needed.
- Do not add meaningless prefixes like `tbl_` or `col_` unless the system has a genuine need.
- Avoid SQL keywords as object names—such as `order`, `group`, or `user`—when a clearer name exists.

This is **the lesson's sample convention**, not a mandatory rule of SQL. If an existing database uses `PascalCase` or another deliberate standard, do not rename everything arbitrarily; first understand integration dependencies and migration plans.

### 3.1. Why Avoid Names Requiring Quoting?

In PostgreSQL, **unquoted** identifiers are folded to lowercase. Quoted identifiers preserve uppercase/lowercase and must be referenced with exact casing.

~~~sql
-- PostgreSQL example: standard lowercase table name.
CREATE TABLE demo_customers (
    customer_id BIGINT PRIMARY KEY
);

-- Another table: uppercase letters preserved via double quotes.
CREATE TABLE "DemoCustomers" (
    "CustomerID" BIGINT PRIMARY KEY
);

-- Those two table names refer to two distinct objects.
SELECT customer_id FROM demo_customers;
SELECT "CustomerID" FROM "DemoCustomers";
~~~

In the `"DemoCustomers"` example, writing `SELECT CustomerID FROM DemoCustomers` is **not** equivalent to the quoted query because PostgreSQL folds unquoted identifiers to lowercase.

Other DBMSs have different case-sensitivity and quoting rules. A **lowercase + underscore** convention eliminates a whole class of errors when switching environments, using ORMs, or writing manual queries.

### 3.2. Underscores Are Not Hyphens

The name `order_item` normally needs no quoting. Conversely, `-` in `order-item` can be parsed as subtraction in SQL; insisting on using it requires quoting and causes inconvenience.

Names with spaces such as `"Order Item"` also add special-case handling across SQL, data access libraries, migrations, and reporting tools.

### 3.3. Watch Out for Identifier Length Limits

PostgreSQL defaults to a **63-byte** limit for identifiers; longer names may be truncated when processed. This is **bytes**, not necessarily character count, especially with Unicode. Other DBMSs have their own limits and rules.

Constraint names can quickly grow long from combining table and column names:

~~~text
fk_very_long_sales_order_items_name_very_long_product_identifier
~~~

Do not rely on the DBMS silently truncating very long names. Pick clear yet concise names, check the target DBMS's limit, and avoid creating two names differing only in the truncated suffix.

## 4. Naming Tables: Consistent by Entity Concept

### 4.1. Singular or Plural?

Two common styles:

| Style | Examples | Reading |
|---|---|---|
| **Singular** | `customer`, `product`, `sales_order` | Each row represents one entity. |
| **Plural** | `customers`, `products`, `sales_orders` | A table holds a collection of entities. |

In the following examples, this lesson uses **plural**:

~~~text
customers
products
sales_orders
sales_order_items
~~~

Do not randomly mix `customer`, `products`, and `sales_order` out of individual habit. Even so, existing tables with different names are not automatically "wrong"; renaming in a live system must be treated as a **data interface change**, not just fixing spelling.

### 4.2. Table Names Should Reflect Objects or Events

| Unclear Name | Suggested Name | Reason |
|---|---|---|
| `data` | `sales_orders` | Specifies the table holds sales orders. |
| `list1` | `product_categories` | Represents the set of product categories, not a generic list. |
| `detail` | `sales_order_items` | Clarifies detail lines of which document type. |
| `info_customer` | `customers` | No `info` suffix needed on a primary entity table. |
| `user2` | `customer_accounts` if semantically right | States this is customer accounts, not an arbitrary second users table. |
| `temp_orders` for a long-lived business table | `order_drafts` if truly drafts | Distinguishes business status from a vague "temp" label. |

Avoid naming after UI screens, temporary features, or dev teams, such as `screen_01_table`, when the object is actually a durable data concept.

### 4.3. Naming M:N Junction Tables

For an M:N relationship between students and class offerings, use a name expressing the **linking event**:

~~~text
students
course_offerings
enrollments
~~~

`enrollments` fits better than generic `student_course_map` when the relationship carries attributes such as **enrollment date, status, grade**. For a pure junction table carrying no extra data, combining the two entities like `product_tags` is also reasonable.

Relationship names should reflect **actual meaning**. Do not assume every table with two foreign keys is a pure mapping table: it may represent an event with its own lifecycle.

### 4.4. When to Use Schema Names?

In a database spanning multiple business domains, tables can be grouped using **schemas**:

~~~sql
-- Illustrative example of grouping names by domain.
CREATE SCHEMA sales;
CREATE SCHEMA inventory;

-- When needed, tables can be fully qualified:
-- sales.sales_orders
-- inventory.stock_movements
~~~

Do not put tables in schema `sales` and also repeat a `sales_` prefix on every table **merely out of habit** if that yields needlessly long names. However, qualified names like `sales.sales_orders` can still be reasonable to keep business terminology consistent across multiple systems. Maintain a consistent rule across schemas.

## 5. Naming Columns: Expressing Attributes, Units, and Roles

### 5.1. Column Names Should Be Specific When Read Standalone

In `sales_orders`:

| Vague Name | Suggested Name | Meaning |
|---|---|---|
| `date` | `ordered_at` | Timestamp when the order was placed. |
| `date2` | `paid_at` | Timestamp when payment occurred. |
| `amount` | `subtotal_amount` or `total_amount` | Distinguishes monetary totals before and after adjustments. |
| `code` | `order_number` | Business-facing order number for display/lookup. |
| `state` | `status` or `payment_status` | Specifies which status is stored. |
| `desc` | `description` | Avoids cryptic abbreviations or confusion with SQL sort keyword `DESC`. |

A `status` column can be clear in an order table holding one workflow status. However, if the table holds both order fulfillment and payment statuses, split into `order_status` and `payment_status` rather than using one generic name.

### 5.2. Identifier Columns: Business Codes vs. Technical Keys

Suppose a product has:

~~~text
product_id = 501
sku        = 'KB-001'
name       = 'Mechanical Keyboard'
~~~

`product_id` is the **internal identifier**, while `sku` is the **business code** used in the catalog. They are not the same concept even though both can look up a product.

An easy-to-verify convention:

- Surrogate primary keys: `customer_id`, `product_id`, `sales_order_id`.
- Business codes: `customer_code`, `sku`, `order_number`.
- Foreign keys: match the referenced key name, e.g., `sales_orders.customer_id` pointing to `customers.customer_id`.
- If a table has **multiple roles referencing the same table**, FK names must describe the role, e.g., `created_by_user_id` and `approved_by_user_id`.

Another organization might use `id` as the primary key on every table, and `customer_id` in child tables. That can also be consistent if documented clearly in convention docs. This lesson chooses **entity-named primary keys** so keys are easy to spot across multi-table SQL and exported datasets.

### 5.3. Suffixes by Data Semantics

Useful suffixes:

| Suffix | Suggested Usage | Examples |
|---|---|---|
| `_id` | Identifier, usually primary/foreign key. | `customer_id`. |
| `_code` | Business code or catalog code. | `customer_code`. |
| `_number` | Document number, sequence, or convention-based identifier string. | `order_number`. |
| `_at` | Timestamp including hours/minutes/seconds. | `created_at`, `paid_at`. |
| `_on` | Calendar date without time-of-day detail. | `due_on`, `birth_on` if agreed by team. |
| `is_` or `has_` | Boolean attribute. | `is_active`, `has_attachment`. |
| `_amount` | Monetary amount under unit conventions. | `discount_amount`. |
| `_rate` | Rate/ratio; document representation basis. | `tax_rate`. |
| `_count` | Integer count. | `retry_count`. |

Do not apply suffixes mechanically. `quantity` may be `NUMERIC(12,3)`, not an integer count; `price` and `weight_kg` need explicit units in the data contract. For `tax_rate`, agree on whether **0.08 means 8%** or **8 means 8%**.

### 5.4. Never Use Names as a Substitute for Types and Constraints

The name `positive_quantity` does not make the DBMS reject negative numbers. Columns need proper types and `CHECK` constraints:

~~~sql
quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0)
~~~

Similarly, `unique_email` does not guarantee uniqueness. Enforcing that requires `UNIQUE` or a mechanism aligned with email normalization and scope.

### 5.5. Limit Abbreviations and Use One Term per Concept

`cust_id`, `client_no`, and `customer_id` might be interpreted as the same or different concepts. If **customer** and **client** are genuinely two roles in the business, express that distinction. If they are the same, pick one standard term.

Use only **widely understood, agreed abbreviations**, such as `id`, `sku`, `url`, when no meaning is lost. Internal shorthand like `prc_dt`, `cstnm`, or `flg` shortens characters at the cost of reading time and misinterpretation risk.

## 6. Naming Primary Keys, Candidate Keys, and Foreign Keys

The SQL snippets in Section 6 **individually illustrate how to name keys and constraints**. They reuse several table names from Section 8, so **do not execute Section 6 examples back-to-back with the complete Section 8 DDL in the same schema**. To practice end-to-end from scratch, run Section 8's statements in a clean test schema.

### 6.1. Primary Keys

A template rule:

~~~text
Single PK column name: <singular_entity_name>_id
PK constraint name: pk_<table_name>
~~~

Example:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code VARCHAR(32) NOT NULL,
    customer_name TEXT NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id)
);
~~~

In PostgreSQL, `PRIMARY KEY` automatically ensures the column value is **non-NULL and unique**. A primary key can span multiple columns: the constraint name can still be `pk_<table_name>`, while the column list in the definition specifies the key structure.

The `customer_id` column does not have to be an auto-incrementing integer or UUID; type and ID generation depend on design. Only use the `_id` suffix when the column actually represents an identifier.

### 6.2. Other Candidate Keys and Uniqueness

If `customer_code` must be unique across all customers in a system:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_customer_code
UNIQUE (customer_code);
~~~

The name `uq_customers_customer_code` tells you **constraint type**, **table**, and **attribute scope**. It also helps locate the exact constraint in error messages and migrations.

If customer codes are unique only within each tenant, the rule must reflect **the combination**:

~~~text
UNIQUE (tenant_id, customer_code)
Suggested name: uq_customers_tenant_customer_code
~~~

Do not shorten it to `UNIQUE(customer_code)` just for a shorter name when that rejects valid data from another tenant.

**Note on NULL:** in default PostgreSQL, `UNIQUE` can allow multiple `NULL` values. If the column must act as a mandatory candidate key, enforce `NOT NULL`. `UNIQUE` handling of `NULL` can vary across DBMSs.

### 6.3. Foreign Keys

A template rule for **column names** and **constraint names**:

~~~text
FK column name: referenced key name, or a role-clarified name
FK constraint name: fk_<child_table>_<fk_col_or_role>
~~~

Example:

~~~sql
CREATE TABLE sales_orders (
    sales_order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    CONSTRAINT pk_sales_orders PRIMARY KEY (sales_order_id),
    CONSTRAINT uq_sales_orders_order_number UNIQUE (order_number),
    CONSTRAINT fk_sales_orders_customer_id
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
~~~

How to read it:

- `sales_orders.customer_id` is a foreign key to `customers.customer_id`.
- `fk_sales_orders_customer_id` identifies the referential constraint on the child table.
- `order_number` is the order's business code, not synonymous with `sales_order_id`.

In a self-referencing relationship:

~~~text
employees.employee_id           (PK)
employees.manager_employee_id   (FK to employees.employee_id)
~~~

The name `manager_employee_id` expresses the **manager role**. With two foreign keys referencing `users`, use `created_by_user_id` and `approved_by_user_id` to prevent ambiguity.

### 6.4. Composite Keys

Suppose each order has many lines, and `line_no` is unique only **within one order**. The primary key can be:

~~~text
PRIMARY KEY (sales_order_id, line_no)
Constraint name: pk_sales_order_items
~~~

You do not strictly need an extra `sales_order_item_id` if lines need no independent identity outside `(sales_order_id, line_no)`. If the business needs to reference individual lines from multiple places or allow renumbering lines, a dedicated surrogate key can help, while keeping appropriate business uniqueness rules.

## 7. Naming CHECK, DEFAULT, NOT NULL Constraints, and Indexes

### 7.1. Object Naming Conventions

| Object | Suggested Pattern | Example |
|---|---|---|
| **PRIMARY KEY** | `pk_<table>` | `pk_sales_orders` |
| **FOREIGN KEY** | `fk_<table>_<role_or_column>` | `fk_sales_orders_customer_id` |
| **UNIQUE** | `uq_<table>_<column_or_rule>` | `uq_products_sku` |
| **CHECK** | `ck_<table>_<business_rule>` | `ck_sales_orders_status` |
| **Non-constraint index** | `idx_<table>_<columns_or_purpose>` | `idx_sales_orders_customer_id` |
| **NOT NULL** | Usually declared inline on the column | `status TEXT NOT NULL` |
| **DEFAULT** | Usually declared inline on the column | `status TEXT DEFAULT 'new'` |

In the PostgreSQL examples, `NOT NULL` and `DEFAULT` usually do not need standalone constraint names like `nn_` or `df_`. Other DBMSs may support or require different default/constraint management syntax. **Do not force nonexistent syntax patterns merely for formal uniformity.**

### 7.2. CHECK Names Should Express the Actual Rule

Example:

~~~sql
CONSTRAINT ck_sales_order_items_quantity_positive
    CHECK (quantity > 0)
~~~

The name `quantity_positive` states the exact condition. If rules allow zero quantity, use another name like `quantity_nonnegative` with `CHECK (quantity >= 0)`.

Do not name it `ck_quantity` when it is unclear whether it checks **upper bound, lower bound, length, or relationship with another column**. At the same time, do not turn an entire SQL expression into a name exceeding length limits.

### 7.3. Avoid Redundant Indexes Alongside Constraints

In PostgreSQL, declaring `PRIMARY KEY` or `UNIQUE` creates the unique index required to enforce the constraint. Thus, given:

~~~sql
CONSTRAINT uq_products_sku UNIQUE (sku)
~~~

you usually **do not need** another single-column B-tree index serving the exact same purpose:

~~~sql
-- Usually redundant when UNIQUE(sku) already exists:
-- CREATE INDEX idx_products_sku ON products(sku);
~~~

Conversely, PostgreSQL **does not automatically create an index on child-side foreign key columns** merely because `FOREIGN KEY` is declared. If querying orders by customer or deleting/updating customers frequently scans referencing orders, consider:

~~~sql
CREATE INDEX idx_sales_orders_customer_id
    ON sales_orders(customer_id);
~~~

Indexing is an **access and performance decision**, not just a naming decision. Evaluate real queries, record counts, selectivity, and write costs; do not automatically index every column.

### 7.4. Constraint Names Should Be Stable Without Temporary Details

`ck_sales_orders_status` remains appropriate if the CHECK governs valid statuses. If the status set later expands from `new/paid/cancelled` to include `refunded`, the constraint name still fits its purpose. A name like `ck_sales_orders_status_three_values` would become outdated.

Similarly, avoid names like `fk_sales_orders_temp` or `uq_orders_new_2026` unless the constraint is genuinely temporary or scoped specifically to a 2026 version.

## 8. Complete Example: Consistent Convention for a Sales System

This section uses **PostgreSQL**. The convention is **plural table names in lowercase `snake_case`; primary keys suffixed `_id`; meaningful foreign key column names; constraints prefixed `pk_`, `fk_`, `uq_`, `ck_`**.

### 8.1. Relationship Diagram

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ SALES_ORDERS : "places"
    SALES_ORDERS ||--|{ SALES_ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ SALES_ORDER_ITEMS : "ordered_in"
    CUSTOMERS {
        bigint customer_id PK
        varchar customer_code UK
        text customer_name
    }
    PRODUCTS {
        bigint product_id PK
        varchar sku UK
        text product_name
        numeric list_price_amount
    }
    SALES_ORDERS {
        bigint sales_order_id PK
        bigint customer_id FK
        varchar order_number UK
        text order_status
        timestamptz ordered_at
    }
    SALES_ORDER_ITEMS {
        bigint sales_order_id PK, FK
        integer line_no PK
        bigint product_id FK
        numeric quantity
        numeric unit_price_amount
    }
~~~

The diagram expresses the expected business rule that **an order has at least one item** upon completion. However, the SQL schema below allows **temporarily creating an order without items**, because the foreign key from order items to orders **does not automatically ensure every order has at least one item**. If that must hold when finalizing orders, additional transaction logic/business rules are needed.

### 8.2. Defining Four Tables

~~~sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code VARCHAR(32) NOT NULL,
    customer_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers
        PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_customer_code
        UNIQUE (customer_code),
    CONSTRAINT ck_customers_customer_code_not_blank
        CHECK (BTRIM(customer_code) <> ''),
    CONSTRAINT ck_customers_customer_name_not_blank
        CHECK (BTRIM(customer_name) <> '')
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku VARCHAR(40) NOT NULL,
    product_name TEXT NOT NULL,
    list_price_amount NUMERIC(14, 2) NOT NULL,

    CONSTRAINT pk_products
        PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku
        UNIQUE (sku),
    CONSTRAINT ck_products_sku_not_blank
        CHECK (BTRIM(sku) <> ''),
    CONSTRAINT ck_products_product_name_not_blank
        CHECK (BTRIM(product_name) <> ''),
    CONSTRAINT ck_products_list_price_nonnegative
        CHECK (list_price_amount >= 0)
);

CREATE TABLE sales_orders (
    sales_order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    order_status VARCHAR(16) NOT NULL DEFAULT 'new',
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_sales_orders
        PRIMARY KEY (sales_order_id),
    CONSTRAINT fk_sales_orders_customer_id
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT uq_sales_orders_order_number
        UNIQUE (order_number),
    CONSTRAINT ck_sales_orders_order_number_not_blank
        CHECK (BTRIM(order_number) <> ''),
    CONSTRAINT ck_sales_orders_order_status
        CHECK (order_status IN ('new', 'paid', 'cancelled'))
);

CREATE TABLE sales_order_items (
    sales_order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity NUMERIC(12, 3) NOT NULL,
    unit_price_amount NUMERIC(14, 2) NOT NULL,

    CONSTRAINT pk_sales_order_items
        PRIMARY KEY (sales_order_id, line_no),
    CONSTRAINT fk_sales_order_items_sales_order_id
        FOREIGN KEY (sales_order_id)
        REFERENCES sales_orders(sales_order_id),
    CONSTRAINT fk_sales_order_items_product_id
        FOREIGN KEY (product_id)
        REFERENCES products(product_id),
    CONSTRAINT ck_sales_order_items_line_no_positive
        CHECK (line_no > 0),
    CONSTRAINT ck_sales_order_items_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_sales_order_items_unit_price_nonnegative
        CHECK (unit_price_amount >= 0)
);
~~~

Intentional names:

- **`customers`, `products`:** entity tables.
- **`sales_orders`:** sales orders, avoiding the overly generic name `orders` in systems with many kinds of requests.
- **`sales_order_items`:** detail lines tied to an order.
- **`sales_order_id`:** order primary key and item foreign key share **the same name**.
- **`order_number`:** business code usable by customers or partners, protected by `UNIQUE`.
- **`line_no`:** sequence number meaningful **within one order**; not to be mistaken for a system-wide ID.
- **`list_price_amount` and `unit_price_amount`:** distinguishes current catalog price from price applied on a transaction line.
- **`order_status`:** distinguishes order status from future statuses such as `payment_status`.

This example assumes **`customer_code`, `sku`, and `order_number` are unique across their respective tables**. If the system operates across multiple tenants/stores where codes are unique only per scope, adjust the `UNIQUE` constraints to fit business rules rather than just renaming constraints.

### 8.3. Adding Indexes for Access Patterns

~~~sql
CREATE INDEX idx_sales_orders_customer_id
    ON sales_orders(customer_id);

CREATE INDEX idx_sales_order_items_product_id
    ON sales_order_items(product_id);
~~~

These two indexes support common access paths from customer to orders and from product to order lines. They do **not** replace the corresponding foreign keys. Whether both are needed must be evaluated against real data, query plans, and write volume.

Lookups by `sales_order_items.sales_order_id` can already be served by the composite primary key index `(sales_order_id, line_no)` in PostgreSQL, because `sales_order_id` is the leading key column. Do not add a redundant index without analysis.

### 8.4. Inserting Data and Running JOIN Queries

~~~sql
INSERT INTO customers (customer_code, customer_name)
VALUES ('C-001', 'Nguyễn An');

INSERT INTO products (sku, product_name, list_price_amount)
VALUES ('KB-001', 'Bàn phím', 150000.00);

-- Select customer_id via unique business code.
INSERT INTO sales_orders (customer_id, order_number)
SELECT c.customer_id, 'SO-2026-0001'
FROM customers AS c
WHERE c.customer_code = 'C-001';

-- Select order and product IDs via business codes.
INSERT INTO sales_order_items
    (sales_order_id, line_no, product_id, quantity, unit_price_amount)
SELECT o.sales_order_id, 1, p.product_id, 2, 150000.00
FROM sales_orders AS o
CROSS JOIN products AS p
WHERE o.order_number = 'SO-2026-0001'
  AND p.sku = 'KB-001';

SELECT
    o.order_number,
    c.customer_name,
    i.line_no,
    p.sku,
    i.quantity,
    i.unit_price_amount,
    i.quantity * i.unit_price_amount AS line_total_amount
FROM sales_orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN sales_order_items AS i
  ON i.sales_order_id = o.sales_order_id
JOIN products AS p
  ON p.product_id = i.product_id
ORDER BY o.order_number, i.line_no;
~~~

The JOIN conditions practically read straight from the column names because the foreign key side and primary key side share identical names. The illustrative query returns one row with `quantity = 2`, `unit_price_amount = 150000.00`, and `line_total_amount = 300000.00`.

**Transaction note:** in a real application, creating an order and its line items must be coordinated within an appropriate transaction to avoid creating an order header when line insertion fails. The SQL snippet illustrates individual statements; it does not cover all business invariants such as totals, statuses, and reconciliation.

## 9. Consistent Naming Prevents SQL Confusion, Not Design Work

### 9.1. Identical Names Do Not Guarantee Valid References

If `sales_orders` has a `customer_id` column matching `customers.customer_id` in name, yet lacks a `FOREIGN KEY`, the DBMS can still accept an order referencing a nonexistent customer.

Likewise, having an `order_number` column does not forbid duplicate order numbers without `UNIQUE`. **Naming conventions are the expression layer; constraints are the integrity enforcement layer.**

### 9.2. Avoid Naming by Guessing the Data Type

Do not name every integer column `*_id`. Examples:

| Column | Illustrative Type | Role |
|---|---|---|
| `product_id` | `BIGINT` | Product identifier. |
| `retry_count` | `INTEGER` | Attempt counter. |
| `line_no` | `INTEGER` | Line order within a document. |
| `quantity` | `NUMERIC(12,3)` | Quantity, possibly fractional. |
| `unit_price_amount` | `NUMERIC(14,2)` | Monetary value per unit and rounding policy. |

Names reflect **semantics**, whereas types reflect **representation and value domain**. The two decisions complement each other.

### 9.3. Should Table Names Be Repeated in Every Column?

One system may write `customers.customer_name` instead of `customers.name` so columns stay unambiguous when exported to CSV or queried across multiple tables. Another system may use `name` in the table and alias in SELECT:

~~~sql
SELECT c.customer_name AS customer_name,
       p.product_name AS product_name
FROM customers AS c
CROSS JOIN products AS p;
~~~

There is no absolute rule requiring every attribute to carry a table-name prefix. For easily confused concepts like `status`, `code`, `date`, or `name`, prefer names clear enough in context. At the same time, avoid redundant long names like `sales_orders.sales_orders_order_status`.

### 9.4. Columns with the Same Name Must Share the Same Meaning

If `created_at` means record insertion time in one table yet actual business transaction time in another table, identical names cause confusion. You can use:

~~~text
created_at   -- timestamp when the system recorded the row
occurred_at  -- timestamp when the business event actually occurred
paid_at      -- timestamp of payment
~~~

Especially for data warehouses and integrations, document **time zone, units, precision, NULL rules, and exact semantics of each timestamp**. Good names are a starting point, not a replacement for a data contract.

## 10. Renaming Objects in an Already Populated System

Renaming a table or column is not as simple as renaming a variable in source code. SQL names may already be referenced by:

- Hand-written queries in the application or other services.
- ORMs and migration scripts.
- Views, stored procedures, triggers, scheduled jobs.
- Dashboards, ETL/ELT pipelines, reports, and BI tools.
- APIs or export formats if column names are exposed externally.
- Test suites, access permissions, and operational runbooks.

### 10.1. Example Renaming a Column in PostgreSQL

Suppose a legacy table has a column `cust_no` that **actually stores a foreign key** to `customers.customer_id`. To standardize it to `customer_id`:

~~~sql
-- Illustrates migration only when the legacy table truly has column cust_no.
ALTER TABLE legacy_orders
RENAME COLUMN cust_no TO customer_id;
~~~

This statement renames the column in PostgreSQL, **without proving** the existing data truly holds customer IDs. If `cust_no` stores **string business codes**, renaming it to `customer_id` is **semantically wrong**; map business codes to real IDs and migrate data properly.

In PostgreSQL, renaming a column may be reflected by the DBMS in managed dependent objects, yet **does not automatically update application code, external queries, or API contracts**. Test all dependents.

### 10.2. Renaming Constraints and Indexes

PostgreSQL supports renaming operations, such as:

~~~sql
-- Example runnable after creating sales_orders in Section 8.
ALTER TABLE sales_orders
RENAME CONSTRAINT uq_sales_orders_order_number
TO uq_sales_orders_public_order_number;

-- Rename back if continuing with the original convention.
ALTER TABLE sales_orders
RENAME CONSTRAINT uq_sales_orders_public_order_number
TO uq_sales_orders_order_number;
~~~

This **renames the constraint**, without altering columns or uniqueness expressions. For constraint-owned indexes, PostgreSQL handles the corresponding object link; still verify documentation and behavior on your DBMS version.

Do not mass-rename existing objects purely to satisfy a new convention if the benefits do not outweigh integration costs and regression risk. For legacy systems, you can **keep published names intact**, apply the new standard to new objects, and schedule controlled upgrades.

### 10.3. A Safe Migration Workflow

1. **Determine whether the change is a rename or a semantic change.** Is `cust_no` actually `customer_id`, or a business code?
2. **Inventory dependencies:** SQL, ORMs, views, ETL, APIs, dashboards, user queries.
3. **Define target names:** check length, collisions, reserved keywords, and constraint names.
4. **Prepare backwards-compatible changes:** consider temporary views or mappings if consumers cannot upgrade simultaneously.
5. **Test data and constraints:** row counts, primary/foreign keys, uniqueness, JOIN outputs, and key queries.
6. **Deploy with rollback plan:** evaluate schema lock duration, blast radius, and phased cutover.
7. **Update documentation and monitor:** avoid having new names in SQL while old names persist in APIs, reports, or docs.

**Never confuse renaming with fixing data.** If the new name reflects different semantics, you may need new columns, mapping, data migration, and verification rather than just `RENAME COLUMN`.

## 11. Naming Conventions in Teams and Multi-Tool Environments

### 11.1. A Convention Should Be Written as a Short Document

A useful convention document should answer:

| Question | Lesson's Sample Convention |
|---|---|
| Tables singular or plural? | **Plural**: `customers`, `sales_orders`. |
| Uppercase or lowercase? | **Lowercase** `snake_case`. |
| How are technical identifiers named? | `<entity>_id`, e.g., `product_id`. |
| How are FKs named? | Match referenced key name, adding role when needed. |
| How are business codes named? | `customer_code`, `order_number`, `sku` by semantics. |
| How are keys and constraints named? | `pk_`, `fk_`, `uq_`, `ck_` + clear descriptive name. |
| How are indexes named? | `idx_` + table + columns/purpose. |
| Are quoted identifiers used? | Avoid unless necessary. |
| Who approves new names? | Design review with domain and operations stakeholders. |
| When can legacy names change? | After dependency assessment and an appropriate migration plan. |

Keep the convention as part of project design standards so code reviews and schema changes use shared criteria rather than personal taste.

### 11.2. ORMs and APIs Do Not Have to Mirror SQL Names Identically

An application may use programming-language property `customerId` mapped to SQL column `customer_id`. Language-style differences are normal as long as the mapping is **explicit and stable**.

Example three-layer convention:

~~~text
SQL column:    customer_id
Application:   customerId
API field:     customerId
~~~

Or a public API may use different names per its versioned contract. The goal is not forcing every layer into `snake_case`, but ensuring **the same concept maps accurately** and DBMS changes do not silently break other layers.

For columns such as `is_active` or `created_at`, watch out for ORM auto-inflection, pluralization, or mapping overrides. Inspect actual generated SQL and migration configs instead of guessing from code property names.

### 11.3. When Systems Span Multiple Natural Languages

Technical names inside the DBMS can use English while UI labels and learning materials use Vietnamese. Example:

| Vietnamese Business Term | Technical Name |
|---|---|
| Khách hàng | `customers` |
| Mã khách hàng | `customer_code` |
| Đơn hàng | `sales_orders` |
| Dòng đơn hàng | `sales_order_items` |
| Thời điểm đặt hàng | `ordered_at` |
| Tiền đơn giá khi đặt mua | `unit_price_amount` |

Maintain a glossary so the same "customer" is not alternately called `customers`, `clients`, and `buyers` without a business reason. However, if "buyer" and "contract customer" are genuinely distinct roles, distinguish them in the model.

## 12. Common Naming Mistakes

| Mistake | Problem Caused | Improvement |
|---|---|---|
| Mixing `CamelCase`, `UPPER_CASE`, and `snake_case` inconsistently | Hard to remember, easy quoting mistakes. | Standardize identifier casing/style. |
| Arbitrarily mixing singular and plural tables | Unpredictable table names. | Pick one style for new tables. |
| Naming every FK `id` without noting source | Hard-to-read JOINs, role confusion. | Use `customer_id`, `product_id`, or role prefixes. |
| Naming a string business code `customer_id` | Readers mistake it for a technical key. | Use `customer_code` if it is truly a business code. |
| Using `date`, `amount`, `status` for multiple meanings in one table | Easy calculation and filter bugs. | Pick contextual names: `paid_at`, `total_amount`, `payment_status`. |
| Using `tbl_`/`col_` prefixes where they add no value | Longer names with no extra meaning. | Only use if justified and consistent. |
| Naming a CHECK `ck_1` | Cannot tell which rule failed in error logs. | `ck_sales_order_items_quantity_positive`. |
| Creating indexes named `idx1`, `idx2` | Hard to manage migrations and operations. | `idx_sales_orders_customer_id`. |
| Adding an index duplicating a UNIQUE key just for a custom name | Unnecessary write and storage cost. | Inspect indexes already created by the DBMS. |
| Renaming columns without checking apps, APIs, BI | Breaks queries outside the DBMS. | Inventory dependents and run tested migrations. |
| Putting temporary info like year or sprint in base table names | Names quickly go stale as business evolves. | Use stable entity names; version snapshots only if genuinely needed. |
| Using one abbreviation with multiple meanings | Hurts readability and causes integration bugs. | Spell out words or maintain a consistent glossary. |

## 13. Checklist for Reviewing Table, Column, and Constraint Names

Before approving a migration or new schema, check:

1. Does the **table name accurately describe the entity or event**? Could it collide or be confused with another entity?
2. Does the table follow the project's chosen **singular/plural style and character formatting**?
3. Do column names clearly express **one attribute and role**? Are units for money, weight, rates, and time specified?
4. Are technical identifiers and **business codes** named differently matching their nature?
5. Do foreign keys match referenced tables' names, or clearly express **roles** when multiple FKs target one table?
6. Does every table have an appropriate **PRIMARY KEY**; do unique business codes have **UNIQUE** in the right scope?
7. Are **NOT NULL, CHECK, and FOREIGN KEY** declared to enforce what column names imply?
8. Are constraint and index names **clear, unique**, within DBMS length limits, and easy to locate in error logs?
9. Were any indexes created **duplicating indexes already backing PK/UNIQUE**?
10. Do new names conflict with reserved keywords, case sensitivity, quoting rules, or target DBMSs?
11. If renaming existing objects: have queries, ORMs, APIs, views, dashboards, and sync jobs been inventoried?
12. Do documentation and the data dictionary describe **meaning, units, NULLs, defaults, and uniqueness rules** of key columns?

A naming convention is valuable when **automatically enforceable where possible** and reviewed by humans **for business semantics**. Linters can catch style violations, yet struggle to know whether `customer_no` is a business code or technical ID without context.

## 14. Self-Assessment Exercises

### Exercise 1. Standardizing Table Names

A system has four tables: `Customer`, `tblProduct`, `ORDER_DATA`, `orderDetail`. Under this lesson's convention, propose new names.

**Suggested answer:** `customers`, `products`, `sales_orders`, `sales_order_items` if matching business semantics. Verify `orderDetail` is actually order lines rather than a status log or attachments table.

### Exercise 2. Distinguishing ID and Business Code

A `products` table has two columns: an auto-generated integer and a string `KB-001` entered by warehouse staff. Name them and propose constraints.

**Answer:** `product_id` for the technical integer with `PRIMARY KEY`; `sku` (if truly an SKU) for the business code with `UNIQUE` and `NOT NULL` matching issuance scope. Check for blank strings if forbidden by business rules.

### Exercise 3. Choosing Foreign Key Names

Table `approval_requests` has two references to `users.user_id`: the requester and the approver. How should the two columns be named?

**Suggested answer:** `created_by_user_id` and `approved_by_user_id`. Whether the approver column can be NULL prior to approval is a business decision to document explicitly; column names alone do not enforce constraints.

### Exercise 4. Naming a Constraint

For `sales_order_items`, write the name and expression for a constraint requiring quantity to be greater than 0.

**Answer:**

~~~sql
CONSTRAINT ck_sales_order_items_quantity_positive
    CHECK (quantity > 0)
~~~

If quantity is mandatory, also add `NOT NULL`.

### Exercise 5. Scoped UNIQUE

In a multi-branch system, two branches can use the same SKU, yet SKU cannot repeat **within a single branch**. What constraint should be placed?

**Hint:** if the table has `branch_id` and `sku`, use `UNIQUE (branch_id, sku)`, named e.g., `uq_products_branch_sku`. Include mandatory rules and an appropriate foreign key for `branch_id`. A table-wide `UNIQUE(sku)` would be too restrictive.

### Exercise 6. Do Good Names Guarantee Correct Data?

A table has `customer_id BIGINT NOT NULL` and `order_number TEXT NOT NULL`, without an FK or UNIQUE. What errors can still occur?

**Answer:** `customer_id` can point to a nonexistent customer; `order_number` can duplicate if business requires uniqueness. `FOREIGN KEY` and `UNIQUE` are needed. Column names only communicate intent to readers.

### Exercise 7. Migrating a Column Name

A legacy table has `customer_no TEXT` storing business codes like `C-001`. Should you run `ALTER TABLE ... RENAME COLUMN customer_no TO customer_id`?

**Answer:** do not merely rename it like that. The data is still a business code, not yet a technical key. Use `customer_code` or run a workflow mapping codes to `customers.customer_id` if the design requires a foreign key.

### Exercise 8. Redundant Index

Why can `CREATE INDEX idx_products_sku ON products(sku)` be redundant when the table already has `UNIQUE(sku)` in PostgreSQL?

**Answer:** PostgreSQL creates a unique index to enforce UNIQUE. Another single-column B-tree index with the exact same target usually adds write/storage cost without commensurate benefit. Inspect existing indexes and query plans.

### Exercise 9. Choosing Timestamp Names

A payment record has the timestamp when the system received the event and the timestamp when the provider actually recorded the transaction. Should both be called `created_at`?

**Hint:** distinguish the concepts, e.g., `received_at` and `occurred_at` or more specific names, while specifying time zone, clock source, and how missing or skewed timestamps are handled.

### Exercise 10. Evaluating a Team's Convention

A team uses singular tables, `PascalCase`, and primary key `Id` across the entire project, backed by mapping docs and linters. Can you conclude the team designed poorly just because it differs from this lesson's sample?

**Answer:** no. That can be a consistent convention. Evaluate readability, DBMS compatibility, identifier quoting, tooling, migrations, and team-wide adherence; do not equate one preferred style with relational model requirements.

## 15. Key Takeaways

1. **Table and column names must reflect data semantics**, not merely technical types or SQL habits.
2. Pick a consistent style for **singular/plural, letter casing, abbreviations, and name structure**; for instance, this lesson uses lowercase `snake_case` and plural tables.
3. Clearly separate **technical keys** `product_id` from **business codes** `sku`, `order_number`; foreign keys should identify the referenced object or role.
4. Give constraints and indexes informative names: **`pk_`, `fk_`, `uq_`, `ck_`, `idx_`** are suggested prefixes, not mandatory SQL keywords.
5. **Good names do not automatically enforce integrity.** You still need proper data types, `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and transaction mechanisms.
6. **Renaming inside a DBMS is a data-contract change:** check all dependencies from SQL, applications, ORMs, and APIs to reports and integrated systems.
