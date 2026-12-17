# First Normal Form (1NF) and Eliminating Repeating Groups

> **Chapter:** Data Normalization  
> **Module:** `DATABASE_FUNDAMENTALS` — covers database management systems, relational and non-relational models, tables, keys, integrity constraints, SQL, transactions, concurrency, indexes, and data operations.  
> **Running problem:** Designing order data for an online store. Examples use **PostgreSQL**; the modeling principles apply across relational DBMSs.

In an order management table, someone proposes columns `product_1`, `product_2`, `product_3` because "orders rarely buy more than three items." Someone else proposes stuffing product codes into one cell: `'P001,P002,P003'`. Both options seem convenient when building an initial form, yet cause trouble when a customer buys four items, when inventory must be counted per product, or when each product code must reference an existing catalog record.

**First Normal Form (1NF)** is the starting point for designing consistently structured tables: relation attributes must not be used to hold *repeating groups / nested relations* that the business needs to manipulate as multiple independent elements; each row represents one clearly defined unit of data. In practical teaching, this is often summarized as **"one value per cell, no repeating groups."** That phrasing is useful, provided *"one value"* is understood by **data domain and operational needs**, rather than merely looking at commas or SQL types.

This lesson focuses on how to **detect repeating groups, identify child entities, and split tables with proper keys, constraints, and queries**. Normalization is not just tidying up data: it ensures the model reflects true cardinalities and relationships between objects.

## 1. Learning objectives

After this lesson, you can:

1. Explain the idea of 1NF in relational theory and its practical interpretation in SQL.
2. Recognize **numbered-suffix repeating columns**, **lists inside a single cell**, and **repeating attribute groups** that should be modeled as multiple rows.
3. Distinguish **single-valued**, **multi-valued**, and **decomposable structured** attributes based on business meaning.
4. Transform an order table containing multiple product groups into `orders`, `products`, and `order_items` tables with `PRIMARY KEY`, `FOREIGN KEY`, and `CHECK`.
5. Choose primary keys, composite keys, or surrogate keys for child tables; explain when the same product may appear multiple times in one order.
6. Write `JOIN`, `LEFT JOIN`, `EXISTS`, and aggregations on the decomposed schema.
7. Recognize the problem when one table has **two independent multi-valued groups** such as phone numbers and addresses, causing a Cartesian product if joined improperly.
8. Plan a migration from legacy data without losing quantities, ordering, or historical prices.
9. Distinguish the scope of 1NF from higher normal forms like 2NF and 3NF; understand why arrays/JSON and denormalization are not questions answered by a single slogan.

## 2. Starting scenario: an order table with three sets of product columns

Suppose initial data resides in one table:

| order_code | customer_code | product_1 | qty_1 | price_1_vnd | product_2 | qty_2 | price_2_vnd | product_3 | qty_3 | price_3_vnd |
|---|---|---|---:|---:|---|---:|---:|---|---:|---:|
| O1001 | C001 | P001 | 1 | 450000 | P002 | 2 | 250000 | `NULL` | `NULL` | `NULL` |
| O1002 | C002 | P003 | 1 | 150000 | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` |
| O1003 | C001 | P002 | 1 | 250000 | P003 | 1 | 150000 | P001 | 1 | 450000 |

This table repeats the attribute group **(product code, quantity, unit price)** three times. Each group expresses the exact same kind of fact: **one order line item**.

### Questions that expose the flaws

- If order `O1004` has **four products**, what happens? Add `product_4`, `qty_4`, `price_4_vnd` via `ALTER TABLE`? And what about a 10-product order?
- If there is only one product, most remaining columns are left `NULL`. Can you distinguish "an order with no lines yet" from "a customer ordered one line"?
- To compute total units sold of `P002`, you must inspect `product_1`, `product_2`, `product_3`; adding a fourth slot forces rewriting every report.
- To enforce "product code exists in `products`", you must attach an FK to every `product_n` and manage quantities/prices accompanying each group.
- If the second line is deleted, do you set the second group to `NULL` or shift the third line up into position two? Do other programs rely on column positions?
- When the application updates one order line, SQL needs separate branches per `n` instead of operating on an identified child row.

**The root cause is not having many `NULL`s**, but that the column structure depends on how many elements exist in a subset. The table fails to model `OrderItem` as an entity/relationship that can occur multiple times.

## 3. What does 1NF mean precisely?

In relational theory, First Normal Form relates to each attribute of a relation taking values from a **domain considered atomic for the model**, rather than holding a **nested relation or set of repeating attribute groups** needing access as independent tuples.

In introductory SQL practice, signs a design fails to meet 1NF goals commonly include:

1. A row has columns `phone_1`, `phone_2`, `phone_3` sharing the same role and structure.
2. A column `product_codes` holds multiple product codes joined by commas or delimiters.
3. A cell holds multiple uniform tuples such as `(sku, quantity, price)` that must be filtered, joined, updated, and constrained individually.
4. Growing business item counts force **adding new columns**, instead of simply adding rows.

Distinguish this practical interpretation from the academic definition of **domain-dependent atomicity**. For example:

- `birth_date DATE` is a valid single date value even though apps occasionally extract year, month, or day.
- `full_name TEXT` can be a valid display name value if the system only stores/displays it verbatim; if first and last names need separate lookup, splitting attributes is a **business decision**, not just because the string has spaces.
- `money NUMERIC(14,0)` is one monetary value, even though mathematically it contains multiple digits.
- `address TEXT` can fit when stored verbatim, whereas filtering by province/city requires more structured attributes.
- `JSONB` or `ARRAY` are value types supported by many DBMSs. Using them does **not automatically** prove "the schema violates 1NF" under every reading; however, if the content is **a set of product lines needing FKs/UNIQUE/independent queries**, nested arrays/JSON weaken standard relational constraints and operations.

**The focus is the business unit of data.** When a cell holds a collection of objects that the application must process individually, check whether it is a child relation not yet modeled properly.

### 3.1. 1NF is not just "having a primary key"

In SQL, you can create a table with a `PRIMARY KEY` while still repeating `product_1`, `product_2` column groups. A primary key **identifies rows**, yet **does not fix a repeating-group structure**.

Conversely, a table with single-valued uniform columns lacking a declared key can suffer duplicates in operation. So in practical design you should have a **clear PK or candidate key**, without confusing 1NF criteria with the entire normalization and integrity constraint system.

### 3.2. 1NF does not automatically remove all redundancy

A table can store one value per cell yet still repeat `customer_name` across 100 order rows, or repeat `product_name` on every purchase line. It may satisfy 1NF's goal regarding repeating groups while still having **functional, partial, or transitive dependencies** addressed in higher normal forms.

Hence **reaching 1NF is the first step, not a certificate of optimal design**.

## 4. Common repeating-group patterns

| Initial data | Signal | Typically suitable model |
|---|---|---|
| `product_1`, `product_2`, `product_3` | Same meaning, differing column index | `orders` and `order_items` |
| `phone_1`, `phone_2`, `phone_3` | One person has multiple phone numbers | `customers` and `customer_phones` |
| `course_1`, `course_2` | One student enrolls in many courses | `students`, `courses`, `enrollments` |
| `tag_codes='sql,db,backend'` | Multiple codes in one string | `tags` and `post_tags` if independent relation needed |
| `member_ids='1|3|9'` | Multiple IDs in one cell | `project_memberships` with FKs and constraints |
| `work_day_1`, `work_day_2`... | Schedule set of variable length | `work_schedules` table with date/hours/employee |
| `billing_address` and `shipping_address` | Two **different roles** despite same data type | Not automatically a repeating group; evaluate requirements to split or keep |
| `latitude`, `longitude` | Two components jointly describing one coordinate | Not two repeated records |
| `first_name`, `last_name` | Two attributes with distinct meanings | Not a repeating group just because both are text |

**Never assume two columns of the same type or prefix always form a repeating group.** The question to ask is: **"How many values with the exact same role can occur for one object?"** If that count can grow arbitrarily, **multiple rows** are usually required.

## 5. Business error analysis of a repeating-group table

### 5.1. Insertion anomaly

Adding a fourth line to an order that already has three products requires **changing the schema** or switching to a concatenated string column. A routine business event should never force `ALTER TABLE`.

If the form accepts a fourth product without a column available, the system may **reject a valid order** or silently drop data.

### 5.2. Update anomaly

Each column slot needs separate logic:

```sql
-- Example operation on an unsuitable schema:
UPDATE orders_repeating
SET quantity_2 = 3
WHERE order_code = 'O1001';
```

If there are 20 slots, application logic must locate the product's slot. If the same product appears twice in two slots, logic must clarify **which line** is being edited.

### 5.3. Deletion anomaly

Deleting `product_1` by setting it to `NULL` can leave `product_2` after an awkward blank gap, while earlier software assumed line 1 always exists. Shifting positions changes line identities and causes discrepancies if another table references "line number 2."

### 5.4. Query anomalies

To sum total units sold of P002:

```sql
-- Illustrates complexity on a table with exactly 3 fixed slots:
SELECT
    SUM(
        CASE WHEN product_1 = 'P002' THEN COALESCE(quantity_1, 0) ELSE 0 END
      + CASE WHEN product_2 = 'P002' THEN COALESCE(quantity_2, 0) ELSE 0 END
      + CASE WHEN product_3 = 'P002' THEN COALESCE(quantity_3, 0) ELSE 0 END
    ) AS total_p002
FROM orders_repeating;
```

Every time a new slot is added, this query can become **silently wrong** by ignoring products in the new slot. Once tables are split, total sales needs only a simple query with `WHERE product_code = 'P002'`.

## 6. Decomposing into two levels: orders and order lines

An order is the **parent entity**; an order line is the **child entity**.

- `orders`: order code, placing customer, timestamp, order status.
- `order_items`: referencing order ID, line number, product code, quantity, price at purchase time.
- `products`: product catalog, product code, name, current price.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "referenced by"

    CUSTOMERS {
        text customer_code PK
        text full_name
    }

    ORDERS {
        bigint order_id PK
        text order_code UK
        text customer_code FK
        timestamptz placed_at
        text order_status
    }

    PRODUCTS {
        text product_code PK
        text product_name
        numeric current_price_vnd
    }

    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        text product_code FK
        int quantity
        numeric unit_price_vnd
    }
```

Relationships:

- One customer can have many orders; each order belongs to one customer.
- One order can have many lines; each line belongs to one order.
- One product can appear in many lines across many orders; each line references one product.

**The number of order lines never changes the table's column count.** When an order has four or four hundred lines, we add four or four hundred **`order_items` rows** (within business limits and system capacity), not columns `product_4` through `product_400`.

### 6.1. Before and after splitting

**Before:** One row of `orders_repeating`:

```text
O1001 | C001 | P001 | 1 | 450000 | P002 | 2 | 250000 | ...
```

**After:**

```text
orders
order_id | order_code | customer_code
---------+------------+--------------
101      | O1001      | C001

order_items
order_id | line_no | product_code | quantity | unit_price_vnd
---------+---------+--------------+----------+---------------
101      | 1       | P001         | 1        | 450000
101      | 2       | P002         | 2        | 250000
```

Selling price and quantity belong to **that appearance of the product in the order**, not fixed attributes of `Product`. Thus they move per line into `order_items`.

### 6.2. Do not duplicate all parent info on every child row

If every `order_items` row also held `customer_name`, `customer_address`, and `placed_at`, parent info would repeat and risk inconsistency on change. 1NF mainly addresses **repeating groups**, while splitting along functional dependencies and removing redundancy belong to subsequent design/normalization steps.

In the example, `customer_code` stays in `orders`. When customer name is needed, query `JOIN customers`. If a shipping address **locked at order time** is needed, a separate snapshot can be stored per business rules; never assume all repeated data must be erased since historical data differs semantically from current data.

## 7. PostgreSQL schema with keys and constraints

This is a complete SQL set for practicing in an **empty test database**. It focuses on illustrating the design after removing repeating groups, not all features of an e-commerce platform.

```sql
CREATE TABLE customers (
    customer_code TEXT PRIMARY KEY,
    full_name TEXT NOT NULL
        CHECK (char_length(btrim(full_name)) > 0)
);

CREATE TABLE products (
    product_code TEXT PRIMARY KEY,
    product_name TEXT NOT NULL
        CHECK (char_length(btrim(product_name)) > 0),
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_code TEXT NOT NULL
        REFERENCES customers(customer_code) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    order_status TEXT NOT NULL DEFAULT 'created'
        CHECK (order_status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_code TEXT NOT NULL
        REFERENCES products(product_code) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),

    PRIMARY KEY (order_id, line_no)
);
```

### Why use `PRIMARY KEY (order_id, line_no)`?

Because **each line within an order** must be distinguished. Line 1 of order O1001 and line 1 of order O1002 are two different records, so `line_no` alone is not unique across the table.

The composite key:

- Prevents two rows from having the same `line_no` in the same order.
- Allows two different orders to both have `line_no = 1`.
- Allows the same product to appear on multiple lines in **the same order** if promotions, batches, or different configurations require it.

If the problem requires each product to appear on **at most one line per order**, you can add:

```sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_item_product_per_order
UNIQUE (order_id, product_code);
```

**Add this only when the rule genuinely exists.** Turning repeating elements into rows does not mean merging every occurrence of the same product; some repeated occurrences carry distinct business meaning.

### Historical price vs. current price

`products.current_price_vnd` can change, while `order_items.unit_price_vnd` is the price at purchase time. When calculating historical order totals, use **`unit_price_vnd` on the order line**, never current price from the products table. This is an example of keeping values that look similar yet have **different temporal semantics**.

### Role of FKs

`order_items.product_code` is protected by `FOREIGN KEY`, so it cannot reference a product absent from `products`. If product codes were stuffed into `'P001,P002'`, standard FKs could not be applied to **each code element** in the same straightforward way.

`orders.order_id` has a primary key index, and `order_items` has a composite key starting with `order_id`; querying lines by order can generally leverage that index. Finding orders by `product_code` may require a dedicated index.

## 8. Creating sample data after normalization

```sql
INSERT INTO customers (customer_code, full_name)
VALUES
    ('C001', 'Lan'),
    ('C002', 'Minh');

INSERT INTO products
    (product_code, product_name, current_price_vnd)
VALUES
    ('P001', 'Keyboard', 450000),
    ('P002', 'Mouse', 250000),
    ('P003', 'Mouse Pad', 150000);

INSERT INTO orders (order_code, customer_code, order_status)
VALUES
    ('O1001', 'C001', 'confirmed'),
    ('O1002', 'C002', 'confirmed'),
    ('O1003', 'C001', 'created');

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT
    o.order_id,
    v.line_no,
    v.product_code,
    v.quantity,
    v.unit_price_vnd
FROM (
    VALUES
        ('O1001', 1, 'P001', 1, 450000::NUMERIC),
        ('O1001', 2, 'P002', 2, 250000::NUMERIC),
        ('O1002', 1, 'P003', 1, 150000::NUMERIC),
        ('O1003', 1, 'P002', 1, 250000::NUMERIC),
        ('O1003', 2, 'P003', 1, 150000::NUMERIC),
        ('O1003', 3, 'P001', 1, 450000::NUMERIC)
) AS v(order_code, line_no, product_code, quantity, unit_price_vnd)
JOIN orders AS o ON o.order_code = v.order_code;
```

Do not guess the database-generated `order_id`. Use `order_code` to look up the exact ID when loading illustrative lines.

The total number of order lines is **6**: O1001 has 2, O1002 has 1, O1003 has 3. From this point, adding a fourth line to O1003 **requires no schema change**:

```sql
-- In practice, execute only if business rules allow and quantity is valid.
INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT order_id, 4, 'P002', 1, 250000
FROM orders
WHERE order_code = 'O1003';
```

After this extra statement, O1003 has **4 lines**. The result tables below use **the original 6-line dataset before the extra insert**; if you run the statement above, aggregated totals will change.

## 9. Queries become simpler after splitting tables

### 9.1. Listing each line of an order

```sql
SELECT
    o.order_code,
    oi.line_no,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_code = oi.product_code
WHERE o.order_code = 'O1001'
ORDER BY oi.line_no;
```

| order_code | line_no | product_name | quantity | unit_price_vnd | line_total_vnd |
|---|---:|---|---:|---:|---:|
| O1001 | 1 | Keyboard | 1 | 450000 | 450000 |
| O1001 | 2 | Mouse | 2 | 250000 | 500000 |

The line total of O1001 is **950000 VND**. Each row in the result corresponds to **one real order line**, not a fixed column slot.

### 9.2. Total sales volume by product

```sql
SELECT
    p.product_code,
    p.product_name,
    COALESCE(SUM(oi.quantity), 0) AS units_in_all_rows
FROM products AS p
LEFT JOIN order_items AS oi
    ON oi.product_code = p.product_code
GROUP BY p.product_code, p.product_name
ORDER BY p.product_code;
```

With the original data:

| product_code | product_name | units_in_all_rows |
|---|---|---:|
| P001 | Keyboard | 2 |
| P002 | Mouse | 3 |
| P003 | Mouse Pad | 2 |

Because the example includes order `O1003` still in `created` status, this query counts **all order lines**, not "successfully sold." If reports should count only `confirmed` orders, join `orders` and filter status per accounting policy:

```sql
SELECT
    oi.product_code,
    SUM(oi.quantity) AS confirmed_units
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id
WHERE o.order_status = 'confirmed'
GROUP BY oi.product_code
ORDER BY oi.product_code;
```

Result on original data: P001 = 1, P002 = 2, P003 = 1. **Normalizing structure simplifies queries, yet queries must still select the right business semantics.**

### 9.3. Total amount per order

```sql
SELECT
    o.order_code,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd),
        0
    ) AS order_item_total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code
ORDER BY o.order_code;
```

| order_code | order_item_total_vnd |
|---|---:|
| O1001 | 950000 |
| O1002 | 150000 |
| O1003 | 850000 |

Note: O1003 is 250000 + 150000 + 450000 = **850000 VND**, excluding taxes/fees and without asserting payment.

`COALESCE(SUM(...), 0)` here handles display/summing of **existing lines**. Whether an order with zero lines is permitted and up to which status is a **separate rule** (see section 13).

### 9.4. Counting lines and distinct products

```sql
SELECT
    o.order_code,
    COUNT(oi.line_no) AS line_count,
    COUNT(DISTINCT oi.product_code) AS distinct_product_count
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code
ORDER BY o.order_code;
```

These two counts **do not have to match**. If the same product appears on two lines due to a promotion, `line_count = 2` while `distinct_product_count = 1`.

Do not use `COUNT(*)` after `LEFT JOIN` to count child rows when keeping zero-line orders: an order with no lines still produces one joined row with `NULL` child columns. Use `COUNT(oi.line_no)` or a non-nullable child key.

## 10. A cell containing a list: why not just split by commas?

Another common approach:

| order_code | product_codes |
|---|---|
| O1001 | `'P001,P002'` |
| O1002 | `'P003'` |
| O1003 | `'P002,P003,P001'` |

It removes `product_1`, `product_2` columns yet **fails to clarify the relationship**.

Problems:

1. `'P001,P002'` is **one string**, not two foreign key values.
2. `WHERE product_codes LIKE '%P00%'` can falsely match substrings or partial codes; comma-separated strings cannot enforce DBMS FKs per code element.
3. If codes are allowed to contain commas, unambiguous splitting is impossible without escaping rules.
4. Where are quantities and unit prices stored for each product, and how are corresponding positional elements matched?
5. When one element is edited/deleted, the entire string usually has to be read and rewritten, risking lost updates under concurrent writes.

**Turning `product_1, product_2` into a `TEXT` list does not solve the modeling problem**; it merely hides the repeating group inside one cell.

### 10.1. A list can be harmless in other cases

For example, `notes = 'Deliver to Gate B, call 15 mins ahead'` contains a comma yet is **one note** on the order; it is not a list of keys/relations needing independent checks. Do not split notes into a child table just because a comma appears.

If a field is a **single structure** such as geographic coordinates, a parameter map, or a JSON document processed as a whole, storing a composite type may have valid reasons. The criterion is **whether individual elements are entities/relationships requiring separate updates, constraints, and queries**.

## 11. Two independent repeating groups: phones and addresses

Suppose a customer has **two phone numbers** and **three addresses**, each group with its own lifecycle.

Unsuitable design:

```text
customers
customer_code | phone_1    | phone_2    | address_1 | address_2 | address_3
--------------+------------+------------+-----------+-----------+----------
C001          | 0901...    | 0902...    | A         | B         | C
```

Do not create a single child table `customer_contacts` with all phone–address combinations unless the business **confirms each phone belongs to a specific address**. Two **independent** multi-valued groups produce 2 × 3 = 6 combinations; storing six rows from that multiplication fabricates non-existent relational facts.

Split into **two independent one-to-many relationships**:

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_PHONES : "has phones"
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : "has addresses"

    CUSTOMERS {
        text customer_code PK
        text full_name
    }
    CUSTOMER_PHONES {
        bigint phone_id PK
        text customer_code FK
        text phone_e164
        boolean is_primary
    }
    CUSTOMER_ADDRESSES {
        bigint address_id PK
        text customer_code FK
        text address_text
        text address_role
    }
```

Illustrative SQL:

```sql
CREATE TABLE customer_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL
        REFERENCES customers(customer_code) ON DELETE RESTRICT,
    phone_e164 TEXT NOT NULL
        CHECK (char_length(phone_e164) > 0),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (customer_code, phone_e164)
);

CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL
        REFERENCES customers(customer_code) ON DELETE RESTRICT,
    address_text TEXT NOT NULL
        CHECK (char_length(btrim(address_text)) > 0),
    address_role TEXT NOT NULL
        CHECK (address_role IN ('shipping', 'billing', 'other'))
);
```

Each table has **one record type** and its own existence rules. Each customer can have 0..N phones and 0..N addresses.

If the business requires **at most one primary phone per customer**, a PostgreSQL unique partial index can help:

```sql
CREATE UNIQUE INDEX uq_primary_phone_per_customer
ON customer_phones(customer_code)
WHERE is_primary = TRUE;
```

This blocks **two primary phones**, yet **does not force every customer to have a primary phone**. Requiring at least one primary phone, if needed, must be enforced in application workflows/transactions or advanced mechanisms.

### 11.1. Watch out when JOINing two child tables

If customer C001 has 2 phones and 3 addresses:

```sql
SELECT c.customer_code, p.phone_e164, a.address_text
FROM customers AS c
LEFT JOIN customer_phones AS p
    ON p.customer_code = c.customer_code
LEFT JOIN customer_addresses AS a
    ON a.customer_code = c.customer_code
WHERE c.customer_code = 'C001';
```

The result set can have **6 rows** as each phone pairs with each address, even though there are not "6 real contacts." This is the **JOIN result of two 1:N relationships**, not a flaw in the split schema.

When you only need phone and address counts, aggregate **each child table separately** before joining:

```sql
WITH phone_counts AS (
    SELECT customer_code, COUNT(*) AS phone_count
    FROM customer_phones
    GROUP BY customer_code
),
address_counts AS (
    SELECT customer_code, COUNT(*) AS address_count
    FROM customer_addresses
    GROUP BY customer_code
)
SELECT
    c.customer_code,
    COALESCE(p.phone_count, 0) AS phone_count,
    COALESCE(a.address_count, 0) AS address_count
FROM customers AS c
LEFT JOIN phone_counts AS p
    ON p.customer_code = c.customer_code
LEFT JOIN address_counts AS a
    ON a.customer_code = c.customer_code
ORDER BY c.customer_code;
```

That is a major benefit of properly separating **independent repeating groups**: data is recorded as meaningful relations, while queries preserve the right grain when aggregating.

## 12. From multi-valued attributes to many-to-many relationships

Not every multi-valued attribute becomes a child table with a single FK. Consider a student who can enroll in many courses, while each course has many students.

Storing `student.course_1`, `course_2`... creates a repeating group. Yet when decomposing into `enrollments`, we have **two ends of the relationship**, each an independent entity:

```sql
-- Assumes students and courses already exist with declared PKs.
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, course_id)
);
```

If a student can re-enroll in the same course in **different terms**, key `(student_id, course_id)` is too restrictive; `term_id` or a per-enrollment identifier and appropriate constraints are needed.

**Lesson:** Eliminating repeating groups leads to properly identifying **entities and relationships**, not just "shoving everything into a table ending in `_items`."

## 13. Protecting constraints that 1NF does not handle automatically

Reaching 1NF provides clean places to attach PK/FK/CHECK constraints, yet **does not write the constraints for you**.

### 13.1. No orphan order lines

With `order_items.order_id REFERENCES orders(order_id)`, you cannot create a line with a non-existent order ID. With `product_code REFERENCES products(product_code)`, you cannot assign a product code missing from the catalog.

### 13.2. Valid quantities and prices

`quantity INTEGER NOT NULL CHECK (quantity > 0)` rejects negative, zero, or `NULL` quantities. `unit_price_vnd NUMERIC(14,0) NOT NULL CHECK (unit_price_vnd >= 0)` ensures a non-negative price domain **after the number is cast to the column type**.

If the app forbids fractional currency input upfront, validate **before casting** to `NUMERIC(14,0)`, because PostgreSQL can round fractional values when assigning to scale 0.

### 13.3. Must an order have at least one line?

A `FOREIGN KEY` from `order_items` to `orders` only says: **"if a line exists, an order must exist."** It **does not force an order to have at least one line**.

Many systems must allow `created` orders to have 0 lines while customers edit carts. Transitioning to `confirmed` may require ≥1 line, valid prices, and inventory. This is a **cross-table or cross-transaction invariant**, requiring confirmation logic inside a transaction and suitable locking/isolation strategies, or advanced DBMS mechanisms. Do not assume `PRIMARY KEY` + `FOREIGN KEY` solves everything.

### 13.4. Inventory and transactions

Splitting `order_items` ensures each line has a quantity, yet does not automatically prevent total ordered quantities from exceeding stock. Two users can order the same product simultaneously. You must design **transactions, atomic stock updates, and reservation policies** to protect consistency.

Normalization is the modeling foundation; **concurrency control** is a separate layer.

## 14. Migrating legacy data with `product_1`, `product_2` columns

A practical example illustrates the workflow of **turning repeating column groups into child rows**. To test it yourself, run from scratch on the learning database already containing the four tables from section 7; the snippet below creates a standalone legacy data table.

### 14.1. Fixed two-slot source table

```sql
CREATE TABLE legacy_orders_two_slots (
    order_code TEXT PRIMARY KEY,
    customer_code TEXT NOT NULL,
    product_1 TEXT,
    quantity_1 INTEGER,
    price_1_vnd NUMERIC(14,0),
    product_2 TEXT,
    quantity_2 INTEGER,
    price_2_vnd NUMERIC(14,0)
);

INSERT INTO legacy_orders_two_slots
    (order_code, customer_code,
     product_1, quantity_1, price_1_vnd,
     product_2, quantity_2, price_2_vnd)
VALUES
    ('L2001', 'C001', 'P001', 1, 450000, 'P002', 2, 250000),
    ('L2002', 'C002', 'P003', 1, 150000, NULL, NULL, NULL);
```

To **minimize data-loss risk**, verify source invariants before splitting:

- In each slot, **either code, quantity, and unit price are all present, or all three are missing**.
- Quantities are positive and prices are non-negative.
- Product codes exist in the catalog.
- `order_code` is valid and does not collide with target order data.
- What does slot order mean? If display order must be preserved, store `line_no`.

### 14.2. Finding out-of-sync missing groups

```sql
SELECT order_code
FROM legacy_orders_two_slots
WHERE
    (
        (product_1 IS NULL OR quantity_1 IS NULL OR price_1_vnd IS NULL)
        AND
        (product_1 IS NOT NULL OR quantity_1 IS NOT NULL OR price_1_vnd IS NOT NULL)
    )
    OR
    (
        (product_2 IS NULL OR quantity_2 IS NULL OR price_2_vnd IS NULL)
        AND
        (product_2 IS NOT NULL OR quantity_2 IS NOT NULL OR price_2_vnd IS NOT NULL)
    );
```

This query checks for **partially missing triples**. On the two sample rows, it returns nothing. If code columns contain empty or whitespace-only strings, add checks per your code contract. Each slot also needs checks for `quantity > 0`, non-negative price, and catalog references.

Because the expression repeats identically, real systems should build a clear **import validation rule set** and automated tests, rather than manually fixing rows when errors appear.

### 14.3. Load parent data, then turn slots into rows

**Do not run blindly if `orders` already contains these `order_code` values.** In this example, `L2001` and `L2002` do not exist yet.

```sql
BEGIN;

INSERT INTO orders (order_code, customer_code, order_status)
SELECT order_code, customer_code, 'created'
FROM legacy_orders_two_slots;

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT
    o.order_id,
    slot.line_no,
    slot.product_code,
    slot.quantity,
    slot.price_vnd
FROM legacy_orders_two_slots AS l
JOIN orders AS o ON o.order_code = l.order_code
CROSS JOIN LATERAL (
    VALUES
        (1, l.product_1, l.quantity_1, l.price_1_vnd),
        (2, l.product_2, l.quantity_2, l.price_2_vnd)
) AS slot(line_no, product_code, quantity, price_vnd)
WHERE slot.product_code IS NOT NULL;

COMMIT;
```

`CROSS JOIN LATERAL` generates **two candidate rows** from the two column groups of each order, and `WHERE slot.product_code IS NOT NULL` keeps only populated slots. On a source validated to be synchronized, matching prices and quantities follow each slot.

**Do not run the load before validating source data.** If the source has `product_2` with `quantity_2 IS NULL`, the target `INSERT` fails on `NOT NULL`; inside the transaction above, the whole operation rolls back. If the source has wrong yet type-valid prices, FKs/CHECKs cannot tell whether original prices were right. Reconcile against the source system.

### 14.4. Comparing row counts before and after

Count slots having a product code:

```sql
SELECT
    SUM(
        (CASE WHEN product_1 IS NOT NULL THEN 1 ELSE 0 END)
      + (CASE WHEN product_2 IS NOT NULL THEN 1 ELSE 0 END)
    ) AS source_line_count
FROM legacy_orders_two_slots;
```

The sample source count is **3** order lines (L2001 has 2, L2002 has 1).

Check loaded line count:

```sql
SELECT COUNT(*) AS imported_line_count
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id
WHERE o.order_code IN ('L2001', 'L2002');
```

Expected result is also **3**.

You must also reconcile **per-product quantities, per-order totals, product codes, line ordering**, and error records. Two sets with 3 rows **are not guaranteed to be data-equivalent**.

### 14.5. When NOT to use `LATERAL VALUES`?

This technique suits a **fixed slot count in a legacy source**. It is a **one-time migration** tool, not advice to keep repeating source schemas long-term. If the source is delimited CSV, a JSON array, event payloads, or XML, choose a parser matching the source's **format and escaping rules**.

Do not carelessly use `string_to_array` if product codes or free text can contain delimiters; never "zip" separate lists of codes and quantities by position when their lengths may differ. If a JSON array holds full objects `{product_code, quantity, unit_price}`, parse each object with schema/type validation before loading rows.

## 15. Practical reality with JSON, ARRAY, and non-relational documents

Many interpret 1NF as "banning all arrays/JSON in databases." That interpretation is **too rigid** without stating the model and intent.

### 15.1. When should relational child tables be preferred?

If individual elements:

- Need to be referenced by **FKs** or other records;
- Have their own identity, quantity, status, or lifecycle;
- Are updated/deleted independently in transactions;
- Are frequently filtered, grouped, aggregated, or joined;
- Need `UNIQUE`, `CHECK`, or scoped uniqueness rules;

then **a child table with one row per element** is usually the clearest choice and easiest to protect for integrity.

### 15.2. When can JSON/ARRAY be reasonable?

- **Semi-structured** attributes whose shape varies by product category, not independently referenced across tables.
- Small metadata lists **read/written as a single unit** with no separate FK rules.
- **Raw event payloads** saved in staging/audit areas to preserve evidence.
- In a document database, an order can **embed order lines** when lifecycle and queries bind tightly to the order document; consistency, indexing, and updates must then be designed within that engine's capabilities.

PostgreSQL example:

```sql
-- Can fit flexible product specs
-- as long as JSON is not used to hide important relational keys.
ALTER TABLE products
ADD COLUMN specifications JSONB NOT NULL DEFAULT '{}'::JSONB
CHECK (jsonb_typeof(specifications) = 'object');
```

Do not conclude from this example that "all JSONB is always good" or "all JSONB always violates 1NF." Distinguish **a document value** from **a collection of business elements requiring independent relational structure**.

### 15.3. Logical relational design and physical storage need not match

A system can keep its normalized source of truth in PostgreSQL while building a denormalized **read model** in a cache or search index for fast reads. Key rules: maintain one authoritative data source, a synchronization mechanism, and never let convenience copies alter the business semantics of the data.

Normalization in the transactional model and intentional denormalization in the read layer can **coexist**.

## 16. How does 1NF differ from 2NF and 3NF?

This lesson focuses deeply on **1NF**, yet learners must avoid equating all of normalization with eliminating repeating groups.

| Normal form | Core focus at introductory level | Illustrative example |
|---|---|---|
| **1NF** | Eliminate repeating groups/nested relations; model each element as a row with clear domains and relations | `product_1, product_2` → `order_items` |
| **2NF** | In a 1NF schema, non-key attributes do not depend on a **proper subset** of a composite candidate key | In a table with key `(order_id, line_no)`, `order_date` depends only on `order_id` so it belongs in `orders` |
| **3NF** | Restrict inappropriate transitive dependencies among attributes, per key/FD definitions | `customer_code → customer_name` lives in customers; do not repeat customer name in every order as source of truth |

Strict definitions of 2NF/3NF rely on **functional dependencies, prime attributes, and candidate keys**; the table above is a quick memory aid, not a full replacement for formal definitions.

**Illustrative example:** A table `order_items(order_id, line_no, product_code, quantity, order_date)` has no repeating groups in a cell. However, `order_date` depends on `order_id`, not on the full `(order_id, line_no)`. That is a 2NF issue (assuming the sole candidate key as chosen), even though the table looks like "one value per cell."

1NF addresses how **sets of elements** are represented, whereas higher normal forms analyze **dependencies and redundancy**.

## 17. Performance, indexes, and trade-offs when splitting tables

Splitting tables often increases `JOIN`s when fetching an entire order with its lines, yet in exchange:

- Line counts grow by **inserting rows**, without schema changes.
- Each row is narrower and holds only columns meaningful to that record type.
- Indexes can be built on `order_items.product_code` to search by product.
- FK/UNIQUE/CHECK constraints apply at the single-line level, improving data quality.
- `SUM(quantity)`, `COUNT(*)`, `GROUP BY product_code` run directly over line rows.
- A **single order line** can be updated without touching multiple slots.

Example:

```sql
CREATE INDEX idx_order_items_product
ON order_items(product_code);
```

PostgreSQL automatically creates indexes for PK/UNIQUE, whereas **child-side FKs do not automatically create a dedicated index** on the referencing column. An index on `order_items(product_code)` helps queries asking "which orders contain product P002?", though execution plans still need measuring on real data.

### 17.1. Fewer JOINs does not automatically make a better design

A "super-wide" table may reduce JOINs on one screen while complicating every update, extension, and constraint. Conversely, splitting into excessive tables just to "maximize normalization" can make queries needlessly complex.

A sensible workflow:

1. Design a **semantically sound logical model** and constraints.
2. Identify **query patterns, read/write volume, and consistency needs**.
3. Benchmark performance and choose indexes.
4. If needed, create views, materialized views, caches, or dedicated read models.
5. Keep authoritative sources and synchronization rules clear.

### 17.2. Do not multiply rows when joining multiple child tables

An order with 3 line items and 2 payment records produces **6 rows** if both 1:N relations are joined directly without pre-aggregating. When both item totals and payment totals are needed, aggregate each table by `order_id` separately before joining. That is a query bug arising **after** proper schema splitting, not a reason to revert to repeating column groups.

## 18. A repeatable 1NF design workflow

When receiving tables from spreadsheets, APIs, or legacy systems, follow these steps:

1. **Identify the data grain:** does a current row represent **a customer, an order, an order line, or an event**?
2. **List all repeating groups:** numbered-suffix columns, delimited lists, uniform item arrays, repeating attribute tuples.
3. **Name the inner unit:** an `OrderItem`, `CustomerPhone`, `Enrollment`, `Assignment`, or `PaymentAttempt`?
4. **Determine cardinalities:** 1:1, 1:N, M:N; is each side mandatory?
5. **Allocate attributes:** which fields belong to parent, child, or link events; stop misassigning historical unit prices to current products.
6. **Choose PKs and FKs:** what identifies the child table; is sequence order meaningful; can the same product repeat in one order?
7. **Add constraints:** `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and proper data type domains.
8. **Migrate under control:** preserve source, detect partially missing tuples, convert each group into a child row, reconcile counts and totals.
9. **Test queries:** zero, one, and many children; duplicate values; FK error cases; aggregates and JOINs.
10. **Check transactions:** creating an order with lines must commit atomically per requirements; guard order confirmation, stock, and contention.
11. **Assess operations:** FK indexes, read latency, downstream sync, and future schema evolution plans.

```mermaid
flowchart TD
    A["Does one row have multiple values with the same role?"] -->|No| B["Verify domains, keys, and other rules"]
    A -->|Yes| C["Identify the repeating business element"]
    C --> D{"Is the element an independent entity / link?"}
    D -->|Yes| E["Create a child or junction table"]
    D -->|Unclear| F["Clarify read, edit, constraint, and lifecycle needs"]
    F --> D
    E --> G["Define PK, FK, domains, CHECK, UNIQUE"]
    G --> H["Migrate data: one element → one row"]
    H --> I["Reconcile data and test SQL"]
    I --> J["Evaluate indexes, transactions, and operations"]
```

## 19. Common mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Using `product_1, product_2, product_3` as final schema | Line count capped; constant column additions | `order_items` table: each item is a row |
| Putting multiple IDs into one comma-delimited `TEXT` | Hard to FK, search, edit single items, or block duplicates | Junction table with FKs and keys |
| Splitting a string into multiple fixed columns without a child table | Still a repeating group with fixed slots | Split into multiple **rows** sharing one schema |
| Moving order line `quantity` to `products` | Conflates quantities across different purchases | `quantity` belongs in `order_items` |
| Using `current_price` to calculate historical orders | Corrupts locked purchase-time prices | Store `unit_price_vnd` on the order line |
| Adding `UNIQUE(order_id, product_code)` without checking business rules | Blocks valid multi-line appearances of the same product | Choose keys matching actual line definition |
| Creating `order_items` without FK to products | Orphan lines or invalid product codes | `FOREIGN KEY` and source validation |
| Using `COUNT(*)` after `LEFT JOIN` to count children | Orders with zero lines get counted as 1 | `COUNT(child_pk)` |
| Joining two multi-valued child tables and summing directly | Multiplies amounts across row combinations | Aggregate each child table before JOIN |
| Automatically splitting every string containing a comma | Corrupts notes or monolithic names | Check domain and business meaning |
| Asserting every JSON/ARRAY "violates 1NF" | Confuses document structures with nested relations | Assess unit of manipulation and required constraints |
| Assuming 1NF implies 2NF/3NF | Partial/transitive dependencies and redundancy remain | Analyze functional dependencies for higher normal forms |
| Migrating without checking slots missing quantity/price | Data loss, invalid rows, or rollbacks | Validate first, migrate in transactions, reconcile |
| Keeping repeating groups in prod because "JOIN is slow" without measuring | Long-term tech debt and data bugs | Benchmark queries/indexes; intentionally denormalize read layer if needed |

## 20. Practice exercises with answers

### Exercise 1 — Detecting repeating groups

A `customers` table has `phone_1`, `phone_2`, `phone_3`, all meaning "contact phone number." What is the design flaw?

**Answer:** That is a fixed-slot repeating attribute group. Model it as a `customer_phones` table with one row per number, a foreign key to `customers`, and labels/constraints like `phone_type` or `is_primary` if needed.

### Exercise 2 — Are two same-typed columns a repeating group?

`billing_address` and `shipping_address` are both `TEXT`. Must they be split into a child table solely because both hold addresses?

**Answer:** No. They have **different business roles**, so they are not automatically a repeating group. Whether to split depends on whether one customer has multiple addresses, their lifecycles, queries, permissions, and historical snapshot needs.

### Exercise 3 — Order with four products

A legacy table only has `product_1` through `product_3`. When an order has four products, what is the right model fix?

**Answer:** Create an `order_items` table with one row per line; item count grows by **inserting rows**, not adding `product_4`.

### Exercise 4 — One string value or multiple relations?

Field `note = 'Call ahead, deliver after 6pm'` contains a comma. Must it be split for violating 1NF?

**Answer:** No, if `note` means **a single text note**. Splitting on punctuation is not a sufficient criterion for detecting repeating groups.

### Exercise 5 — Order line key

Why does `PRIMARY KEY(order_id, line_no)` fit if each order has lines `1`, `2`, while other orders also have line `1`?

**Answer:** `line_no` is unique only **within an order**, so the pair `(order_id, line_no)` identifies one line. Never use `PRIMARY KEY(line_no)` globally.

### Exercise 6 — M:N relationship

Students take many courses; each course has many students. After removing `course_1`, `course_2`, what table is needed?

**Answer:** Junction table `enrollments(student_id, course_id, ...)` with two FKs; a composite key fits if there is at most one enrollment per pair. For multiple terms, add a term dimension or per-enrollment ID.

### Exercise 7 — Querying after splitting

Write SQL to calculate units sold per `product_code` from `order_items`.

**Answer:**

```sql
SELECT product_code, SUM(quantity) AS units
FROM order_items
GROUP BY product_code
ORDER BY product_code;
```

If counting only `confirmed` orders, JOIN `orders` and filter by status.

### Exercise 8 — Order total for O1001

O1001 has P001 × 1 at 450000 and P002 × 2 at 250000. What is the order's merchandise total?

**Answer:** `1 × 450000 + 2 × 250000 = 950000` VND, excluding tax/shipping. Use prices from `order_items`.

### Exercise 9 — Two independent multi-valued groups

A customer has 3 phone numbers and 2 unrelated addresses. Should 6 rows combining every phone with every address be stored?

**Answer:** No. Without a "each phone belongs to an address" relationship, those six combinations are artificial data. Split `customer_phones` and `customer_addresses` into two independent 1:N relationships; watch out for row multiplication when JOINing both.

### Exercise 10 — Order with 0 lines

Does `order_items.order_id REFERENCES orders(order_id)` guarantee every order has ≥1 line?

**Answer:** No. An FK only ensures **existing lines** reference a valid order. When confirming an order, check at least one line in a transaction or via advanced constraint mechanisms per business rules.

### Exercise 11 — A JSON cell holding product lines

Is storing all order lines in `items JSONB` automatically right or wrong under 1NF?

**Answer:** You cannot decide from the type name alone. Evaluate **the model and invariants**. If you need per-product FKs, per-line updates, independent quantity/status control, and frequent SQL reporting, an `order_items` table is clearer and stronger. JSONB can make sense for document/metadata payloads or intentional read models.

### Exercise 12 — 1NF or 2NF?

A table already has one row per order line with key `(order_id, line_no)`, yet repeats `order_date` on every line while `order_date` depends only on `order_id`. Which normal form does this primarily belong to?

**Answer:** This is a classic case of **partial dependency of a non-key attribute** and belongs to **2NF** analysis, not a 1NF repeating-group error.

### Exercise 13 — Migration missing data

The second slot of an order has `product_2 = 'P003'` while `quantity_2 IS NULL`. Should that slot be skipped when loading only rows with complete fields?

**Answer:** No. This is **inconsistent source data** requiring error reporting/reconciliation, not silent omission of a product line. Validate the code–quantity–price triple before migrating, loading only when the contract is satisfied or an explicit resolution decision is made.

### Exercise 14 — Miscounting after JOIN

An order has 3 line items and 2 payment attempts. If both child tables are JOINed by order, at most how many row pairs appear for that order if every row matches?

**Answer:** **6 rows (3 × 2)**. Do not sum order line amounts directly over the multiplied result; aggregate `order_items` separately before joining the payments table.

### Exercise 15 — Distinguishing schema errors from query errors

`order_items` is designed properly with PK/FK, yet the revenue query includes `created` orders as if paid. Is this a 1NF error?

**Answer:** No. The schema can satisfy 1NF while the report uses **wrong business filter conditions**. Define revenue (confirmed, paid, completed, refund handling...) and filter/query per the proper policy.

## 21. 1NF evaluation checklist for a table

Check each table with these questions:

1. **What exact unit does one row represent?** Customer, order, order line, phone number, attendance term, or event?
2. **Are there column groups with the same role numbered `_1, _2, _3`?**
3. **Does any cell hold a list of codes/IDs needing independent lookup or constraints?**
4. **When item count grows, must columns be added or application SQL rewritten?**
5. **Does each repeating element have its own attributes?** E.g., quantity/price, phone type, timestamp, status.
6. **Are parent–child or M:N relationships identified?** Are min/max link cardinalities described?
7. **Does the child table have a clear identifying key?** FK pair, sequence number, or surrogate key?
8. **Do FKs and CHECKs protect each individual element?** If codes stay in strings/arrays, is relational constraint enforcement lost?
9. **Are two independent multi-valued groups separated?** Avoid artificial pairing between phone numbers and addresses.
10. **Is ordering or history preserved when needed?** If slot sequence matters, store `line_no`; never rely on physical row order.
11. **Is migration data validated and reconciled?** Never drop broken slots or round currency silently without confirmation.
12. **Do queries respect data grain and business status?** Avoid wrong `COUNT(*)` after LEFT JOIN or double-counting when joining two child tables.
13. **Is 1NF distinguished from functional dependencies of 2NF/3NF?**
14. **Was performance measured before denormalizing?** If building a read model, are sync mechanisms and authoritative sources defined?
15. **Were zero, one, and many-item cases tested?** Especially cases exceeding legacy slot limits.

## 22. Core takeaways

**1NF aims to represent attributes as values with clear domains and avoid using repeating groups in place of relations.** Common signs are columns `product_1`, `product_2`... or strings holding lists of product codes. Whenever each element has its own meaning and needs independent handling, model **one element as one child row** with appropriate primary and foreign keys.

In the sales example, `orders` holds order-level info, `order_items` holds each line item, and `products` holds the product catalog. This split allows adding lines without schema changes, enforcing `CHECK/FK` per line, computing totals with `SUM`, and cleanly querying 1:N / M:N relationships.

However, 1NF **does not automatically** prevent partial/transitive dependencies, guarantee minimum lines on order confirmation, replace transactions preventing overselling, or inherently ban composite value types like JSON. Always understand **business semantics, data grain, and table responsibilities** before choosing storage layout.

In **DATABASE_FUNDAMENTALS**, mastering 1NF is the foundation for studying **2NF/3NF, keys and constraints, relational design, SQL JOINs, concurrency, indexes, and data warehouse operations**. A good model does not merely look tidy: it preserves the exact facts the system must store, update, and verify.
