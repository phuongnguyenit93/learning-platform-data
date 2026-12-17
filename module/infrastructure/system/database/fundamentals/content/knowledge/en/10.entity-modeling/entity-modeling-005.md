# One-to-One, One-to-Many, and Many-to-Many Relationships

> **Chapter:** Entity Modeling · **Module:** `DATABASE_FUNDAMENTALS`  
> **Scope:** Identifying relationships between entities and mapping them to tables, primary keys, foreign keys, integrity constraints, SQL, transactions, and indexes.  
> **Running Example:** An online store managing customers, optional profiles, orders, products, and order lines. SQL snippets use **PostgreSQL**; principles of relationship cardinality apply broadly beyond any single DBMS.

A customer can place many orders, yet each order belongs to one customer. A customer can have at most one optional profile. An order can contain many products, and a product can appear in many orders. These three seemingly simple statements determine table structure, foreign key placement, constraint design, `JOIN` queries, and even data correctness when two transactions update concurrently.

The three fundamental relationship types are:

- **One-to-one (1:1):** one record on side A is linked to at most one record on side B, and vice versa.
- **One-to-many (1:N):** one record A can link to many records B; each B links to at most one A in that relationship.
- **Many-to-many (N:M):** many A can relate to many B; the relationship usually requires a **junction table** when implemented in the relational model.

However, merely saying "1:1" or "1:N" is still **not enough**: you must specify whether an entity **is allowed not to participate in the relationship**, known as **optionality / minimum participation**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **entities**, **attributes**, **relationships**, **primary keys**, **foreign keys**, and **cardinality**.
2. Read and specify both **minimum and maximum link counts**: `0..1`, `1..1`, `0..N`, `1..N`.
3. Draw ERDs (Entity–Relationship Diagrams) for 1:1, 1:N, and N:M relationships.
4. Map each relationship to suitable SQL tables and constraints, especially `FOREIGN KEY`, `UNIQUE`, and composite keys.
5. Design **junction tables with business attributes**, such as quantity and locked-in price on order lines.
6. Write `JOIN`, `LEFT JOIN`, `EXISTS`, and aggregations without dropping unlinked records or inflating totals.
7. Explain which rules are **not automatically enforced** by PK, FK, and UNIQUE alone.
8. Recognize risks of cascading deletes, concurrent writes, time-bounded relationships, and multi-tenant models.

## 2. Entities and Relationships Are Two Different Questions

An **entity** is a meaningful business object, such as `Customer`, `Order`, and `Product`. **Attributes** describe an entity: `Customer.full_name`, `Product.sku`, `Order.placed_at`.

A **relationship** is a meaningful association between entities:

| Business Statement | Two Sides | Expected Relationship Type |
|---|---|---|
| Customer has an optional profile | `Customer ↔ CustomerProfile` | 1:1 |
| Customer places orders | `Customer ↔ Order` | 1:N |
| Order contains products | `Order ↔ Product` | N:M |
| Order line belongs to exactly one order | `Order ↔ OrderItem` | 1:N |
| Order line references exactly one product | `Product ↔ OrderItem` | 1:N |

The same pair of entities can have **multiple distinct relationships**. For instance, `Customer` may **place an order** in one relationship and **receive a transferred order** in another model. Relationship names must describe the actual business event, not just a line connecting boxes.

### 2.1. Do Not Infer Relationship Type from One Sample Record

If a test dataset has only one customer and one order, you cannot conclude `Customer–Order` is 1:1. Ask:

- **In business terms, can a customer place another order?** Yes.
- **Can one order belong simultaneously to multiple customers in this model?** No.
- **Can a customer who has not placed any orders be stored?** Yes.
- **Can an order exist validly without a customer?** No, under this lesson's assumptions.

Only then can you determine that **each Order belongs to exactly one Customer**, while **each Customer has 0 to many Orders**.

### 2.2. A Relationship Can Carry Its Own Data

Within an order, the "order contains product" relationship also carries `quantity`, `unit_price_vnd`, and `line_no`. These values **do not belong solely to the product**, because the same product can be sold in different quantities and prices across orders.

That is a clear sign to use an associative entity such as `OrderItem` when translating an N:M model into relational tables.

## 3. Two Bounds to Read on Each Side: Minimum and Maximum

**Maximum cardinality** answers "at most one or many?" **Minimum participation** answers "is at least one link required?"

| Range Notation | Meaning |
|---|---|
| `0..1` | Zero or exactly one link |
| `1..1` | Mandatory, exactly one link |
| `0..N` | Zero or many links |
| `1..N` | At least one link; may be many |

Reading both directions is mandatory. For example:

**Customer – Order:**

- For **each Customer**: can have `0..N` Orders.
- For **each Order**: has exactly `1..1` Customer.

This is a **1:N** relationship when viewed from Customer to Order. Viewed in reverse from Order to Customer, it may be called **N:1**, though both names describe **the same relationship**.

### 3.1. Crow's Foot Notation

In common ERDs:

| Symbol at One End | Interpretation |
|---|---|
| Circle `o` | Optional, minimum 0 |
| Bar `|` | One, minimum or maximum depending on position |
| Crow's foot | Many, maximum N |

The Mermaid diagram below illustrates all three relationship groups in this lesson:

```mermaid
erDiagram
    CUSTOMERS ||--o| CUSTOMER_PROFILES : "has optional profile"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"

    CUSTOMERS {
        bigint customer_id PK
        text customer_code UK
        text full_name
    }
    CUSTOMER_PROFILES {
        bigint customer_id PK,FK
        text preferred_language
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text order_code UK
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
    }
```

How to read **per record**:

- Each `CustomerProfile` belongs to **exactly one Customer**; each `Customer` has **0 or 1 Profile**.
- Each `Order` belongs to **exactly one Customer**; each `Customer` has **0 or many Orders**.
- Each `OrderItem` belongs to **exactly one Order** and references **exactly one Product**.
- Each `Order` has **0 or many OrderItems** under the basic SQL constraints shown; the business may require at least one line before confirming an order.
- Each `Product` can be referenced by **0 or many OrderItems**.

**Note:** the symbols on the `ORDER_ITEMS` side say `o{` (0..N) and do not automatically promise "every confirmed order has at least one line." A minimum-1 requirement on the **parent-having-children** side is hard to enforce with a single FK on the child table alone; later sections explain this distinction clearly.

## 4. One-to-One (1:1): One Customer, at Most One Profile

Suppose basic customer details are always stored in `customers`, while an optional profile is created only when the customer sets language preferences.

Rules:

- A profile must belong to **exactly one customer**.
- A customer has **at most one profile**.
- A new customer may **not have a profile yet**.

### 4.1. Implementation via Shared Primary Key

A clean design uses `customer_id` in the profile table as **both primary key and foreign key**:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL
);

CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    preferred_language TEXT NOT NULL DEFAULT 'vi',
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    profile_updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Because `customer_profiles.customer_id` is `PRIMARY KEY`, **there cannot be two profiles for the same customer**. Because it is also a `FOREIGN KEY`, **a profile cannot reference a nonexistent customer**. Because the child table is not required to hold a row for every customer, a customer **may have no profile**.

Example:

```text
customers                  customer_profiles
customer_id | full_name    customer_id | preferred_language
------------+----------    ------------+-------------------
1           | Lan          1           | vi
2           | Minh         (no row for customer_id = 2)
```

**Crucially:** `PRIMARY KEY` on the child table plus `FOREIGN KEY` only guarantees **each profile attaches to one customer, and each customer has at most one profile**. It **does not automatically guarantee every customer must have a profile**. Requiring a profile before a business state requires transaction/workflow rules, advanced constraints, or merging the two structures into one.

### 4.2. Alternative: FK Plus UNIQUE on the Child Table

If profiles need their own ID, you can use:

```sql
CREATE TABLE customer_profiles_with_id (
    profile_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL UNIQUE
        REFERENCES customers(customer_id),
    preferred_language TEXT NOT NULL DEFAULT 'vi'
);
```

`UNIQUE(customer_id)` prevents two profiles for one customer; `NOT NULL` requires each profile to have a customer; `FOREIGN KEY` verifies the customer exists. This remains **Customer 0..1 Profile / Profile 1..1 Customer**.

If you drop `UNIQUE` from `customer_id`, the FK constraint only blocks dangling references and allows **multiple profiles per customer**, turning the relationship from 1:1 into 1:N in permitted data.

### 4.3. Does a 1:1 Relationship Always Require Two Tables?

No. If attributes are always created and updated together, share the same lifecycle, and share access policies, **a single table** often suffices.

Splitting a 1:1 can make sense when:

- A group of fields is genuinely **optional**, sparse, or has its own lifecycle.
- Certain fields belong to a different access-control tier requiring restricted reads.
- Large/rarely accessed payloads exist, or one part is administered independently.
- A 1:1 extension clarifies the model and supports authorization/deployment boundaries.

Do not add a 1:1 table just because a concept is called "profile." Splitting tables adds joins and write-synchronization complexity. Base the decision on **semantics, lifecycle, access control, and actual query patterns**.

## 5. One-to-Many (1:N): One Customer Has Many Orders

Suppose:

- A customer may have zero orders or many orders.
- Each order must belong to **one specific customer**.
- Historical orders must retain their link to the buyer.

In the relational model, the standard pattern puts the **foreign key on the N side** — the `orders` table.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);
```

Here:

- `orders.customer_id` is a `FOREIGN KEY` pointing to `customers.customer_id`.
- `NOT NULL` requires every order to have a customer.
- There is no `UNIQUE` on `orders.customer_id`, so multiple orders can reference the same customer.
- `ON DELETE RESTRICT` blocks deleting a customer who still has orders in this example. That choice protects order history; real deletion/anonymization policies should be designed explicitly.

### 5.1. Why Put the FK on the Many Side?

Each order only needs to store **one `customer_id`**, while one customer can be referenced by **many order rows**. You do not need to store a string list like `order_ids` in a single cell of `customers`.

Avoid this design:

```text
customers
customer_id | order_ids
1           | "101,102,103"
```

An ID list packed in a string makes it difficult to:

- Enforce **foreign keys** on each element.
- Add or remove a single relationship without rewriting the entire string.
- Look up orders by customer, aggregate, or join data.
- Control concurrent updates.
- Maintain normalization and consistency when order status changes.

In a relational table model, multiple `orders` rows sharing `customer_id` is direct and straightforward to constrain.

### 5.2. The Difference Between `0..N` and `1..N`

`NOT NULL` on `orders.customer_id` only ensures **each Order has a Customer**. It **does not force every Customer to have at least one Order**. Someone who just registered may not have bought anything yet — that is `Customer → Order = 0..N`.

If a business rule requires "every activated contract must have at least one addendum line," that is a **minimum constraint on the parent side**; it requires creation/finalization transaction workflows, checks on state transitions, or advanced DBMS mechanisms. Simply adding `NOT NULL` on the child FK **does not solve** this rule.

## 6. Many-to-Many (N:M): Orders and Products

Suppose `Order O101` contains both a keyboard and a mouse; the same mouse also appears in `Order O102`. Therefore:

- An order can contain **many products**.
- A product can appear in **many orders**.

This cannot be represented properly by adding `product_id` to `orders` if an order may contain multiple products. Similarly, adding `order_id` to `products` would restrict a product to a single order under the simple interpretation.

### 6.1. Decomposing N:M into Two 1:N Relationships

In a relational database, use a **junction table** `order_items`:

```mermaid
flowchart LR
    O["Order O101"] --> L1["OrderItem<br/>O101, line 1<br/>quantity=1"]
    O --> L2["OrderItem<br/>O101, line 2<br/>quantity=2"]
    L1 --> P1["Product P001<br/>Keyboard"]
    L2 --> P2["Product P002<br/>Mouse"]
    O2["Order O102"] --> L3["OrderItem<br/>O102, line 1<br/>quantity=1"]
    L3 --> P2
```

We obtain two relationships:

- `Order (1) → OrderItem (N)`.
- `Product (1) → OrderItem (N)`.

Combined, `Order ↔ Product` is conceptually **N:M**.

### 6.2. The Junction Table Holds Keys and Relationship Attributes

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Here:

- `PRIMARY KEY(order_id, line_no)` identifies **each line within an order**.
- `FOREIGN KEY order_id` and `product_id` ensure referenced objects exist.
- `quantity` and `unit_price_vnd` are **attributes of the product's appearance in that order**, not fixed attributes of the product.
- One product can have many lines across different orders.
- The same product can appear on **multiple lines of the same order** if the business allows splitting by promotion, configuration, batch, or other reasons.

If the business rule is **at most one line per order–product pair**, you can use primary key `(order_id, product_id)` or add:

```sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_items_order_product
UNIQUE (order_id, product_id);
```

**Do not add this constraint if the same product is allowed on multiple lines of one order.** Key selection must start from **"what does an order line mean?"**, not just from the N:M notation.

### 6.3. When a Junction Table Holds Only Two FKs

A course system has `students` and `courses`; enrollment can use:

```sql
CREATE TABLE course_enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    PRIMARY KEY (student_id, course_id)
);
```

**This is a structural DDL example** assuming `students` and `courses` already exist. The composite key prevents a student from enrolling twice in **the same course**. However, if a student can retake the course across terms, the key must consider adding `term_id` or an `enrollment_id`, depending on how enrollment events are defined.

A junction table can mature into an **associative entity** with its own status, timestamps, quantities, or workflows. That is why `OrderItem` deserves to be treated as a real entity, not just a "technical bridge table."

## 7. Decision Table for 1:1, 1:N, and N:M

| Criterion | 1:1 | 1:N | N:M |
|---|---|---|---|
| Example statement | A customer has at most one profile | A customer has many orders | Many orders contain many products |
| Common table design | Child uses PK that is also FK, or `UNIQUE` FK | FK sits on the N-side table | Junction table with two FKs |
| Enforcing max links | `PRIMARY KEY` or `UNIQUE` on child FK | Each child row holds one single-valued FK | Each junction row points to one entity per side |
| Enforcing target existence | `FOREIGN KEY` | `FOREIGN KEY` | Two or more `FOREIGN KEY`s |
| Optionality | Check 0 vs. 1 on each side | Parent may have 0 children; child may allow/disallow missing parent via `NULL` | Either side may have 0 links |
| Relationship attributes | Can sit in child table | Usually sit on the N-side table | Sit in the junction table |
| Typical SQL query | `LEFT JOIN` | `JOIN` / `LEFT JOIN` | `JOIN` through the junction table |

**Rule of thumb:** a side with **at most one** can be enforced with a corresponding key/unique constraint; a **many** side is normally represented by multiple rows carrying an FK; if **both sides are many**, a separate link relation is needed in the table model.

## 8. Complete PostgreSQL Schema for the Store Example

The DDL snippets above illustrated concepts piece by piece. **To practice end-to-end on an empty test database**, use the complete schema below rather than re-running the earlier `CREATE TABLE` snippets.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT
);

CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    preferred_language TEXT NOT NULL DEFAULT 'vi',
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Here:

- `customers → customer_profiles` is optional 1:1.
- `customers → orders` is 1:N.
- `orders → products` is N:M through `order_items`.
- `order_items` holds locked-in prices, independent of `products.current_price_vnd`.
- Order lines can be created only when corresponding orders and products exist.

### 8.1. Seeding Sample Data with Stable Codes

```sql
INSERT INTO customers (customer_code, full_name, email)
VALUES
    ('C001', 'Lan', 'lan@example.test'),
    ('C002', 'Minh', 'minh@example.test'),
    ('C003', 'Hoa', NULL);

INSERT INTO customer_profiles (customer_id, preferred_language)
SELECT customer_id, 'vi'
FROM customers
WHERE customer_code = 'C001';

INSERT INTO products (sku, product_name, current_price_vnd)
VALUES
    ('P001', 'Keyboard', 450000),
    ('P002', 'Mouse', 250000),
    ('P003', 'Mousepad', 150000),
    ('P004', 'Monitor', 3000000);

INSERT INTO orders (order_code, customer_id, status)
SELECT v.order_code, c.customer_id, v.status
FROM (
    VALUES
        ('O101', 'C001', 'confirmed'),
        ('O102', 'C001', 'confirmed'),
        ('O103', 'C002', 'created')
) AS v(order_code, customer_code, status)
JOIN customers AS c
    ON c.customer_code = v.customer_code;

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
SELECT
    o.order_id,
    v.line_no,
    p.product_id,
    v.quantity,
    v.unit_price_vnd
FROM (
    VALUES
        ('O101', 1, 'P001', 1, 450000::NUMERIC),
        ('O101', 2, 'P002', 2, 250000::NUMERIC),
        ('O102', 1, 'P003', 1, 150000::NUMERIC),
        ('O103', 1, 'P002', 1, 250000::NUMERIC)
) AS v(order_code, line_no, sku, quantity, unit_price_vnd)
JOIN orders AS o ON o.order_code = v.order_code
JOIN products AS p ON p.sku = v.sku;
```

The sample dataset creates:

- **3 customers**: Lan, Minh, and Hoa.
- **1 profile** for Lan; Minh and Hoa have no profile yet.
- **3 orders**: Lan has 2 orders, Minh has 1 order, Hoa has no orders.
- **4 products**, of which `P004` does not appear in any order yet.
- **4 order lines**: `O101` has 2 lines, `O102` and `O103` each have 1 line.

Concrete connection graph:

```text
Lan (C001) ---- Profile (present)
    |
    +-- Order O101 --+-- (line 1: 1) --> Keyboard P001
    |                +-- (line 2: 2) --> Mouse P002
    |
    +-- Order O102 ----- (line 1: 1) --> Mousepad P003

Minh (C002) -- Order O103 -- (line 1: 1) --> Mouse P002
Hoa  (C003) -- (no orders yet)
Monitor P004 -- (no referencing order lines yet)
```

The line `Lan – Profile` merely illustrates that Lan has a profile; it **does not mean every customer must have a profile**. By rule, this is **0..1 profile per customer**.

## 9. Querying 1:1 Relationships: Showing Customers Without a Profile

To list **every customer**, along with preferred language if present:

```sql
SELECT
    c.customer_code,
    c.full_name,
    cp.preferred_language
FROM customers AS c
LEFT JOIN customer_profiles AS cp
    ON cp.customer_id = c.customer_id
ORDER BY c.customer_code;
```

Result:

| customer_code | full_name | preferred_language |
|---|---|---|
| `C001` | Lan | `vi` |
| `C002` | Minh | `NULL` |
| `C003` | Hoa | `NULL` |

`LEFT JOIN` preserves every row from `customers`; when there is no matching `customer_profiles` row, right-side columns become `NULL`.

If changed to `INNER JOIN`, Minh and Hoa **disappear**. That is not a SQL bug, but **a difference in query intent**: "all customers" vs. "customers who have a profile."

### 9.1. Finding Customers Without a Profile

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM customer_profiles AS cp
    WHERE cp.customer_id = c.customer_id
)
ORDER BY c.customer_code;
```

Result: `C002` (Minh) and `C003` (Hoa). `NOT EXISTS` clearly expresses **absence of a relationship**; there is no need to insert dummy profiles for customers who have not completed setup.

## 10. Querying 1:N Relationships: Customers and Order Lists

### 10.1. Fetching a Customer's Orders

```sql
SELECT
    c.customer_code,
    o.order_code,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_code = 'C001'
ORDER BY o.order_code;
```

Result:

| customer_code | order_code | status |
|---|---|---|
| `C001` | `O101` | confirmed |
| `C001` | `O102` | confirmed |

There are **two result rows** because one customer has two orders. `JOIN` does not "duplicate the customer" in the sense of corrupting `customers`; it returns each **linked pair** matching the condition.

### 10.2. Counting Orders Without Losing Customers Who Haven't Purchased

```sql
SELECT
    c.customer_code,
    c.full_name,
    COUNT(o.order_id) AS number_of_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_code, c.full_name
ORDER BY c.customer_code;
```

Result:

| customer_code | full_name | number_of_orders |
|---|---|---:|
| `C001` | Lan | 2 |
| `C002` | Minh | 1 |
| `C003` | Hoa | 0 |

**Common pitfall:** Using `COUNT(*)` after `LEFT JOIN` returns **1** for Hoa because SQL still produces one result row with `NULL` on the right side. To count **real orders**, use `COUNT(o.order_id)` since the order's primary key is non-`NULL` only when a matching row exists.

### 10.3. Does Each Order Have Exactly One Customer?

`orders.customer_id BIGINT NOT NULL REFERENCES customers(customer_id)` ensures each order references an existing customer (assuming constraints are active and data is valid). Each `orders` row holds **one value** of `customer_id`, so an order cannot simultaneously point to two customers via that column.

If the system needs **co-owners**, **payer**, and **recipient**, those are distinct business roles. Never turn `orders.customer_id` into a comma-separated list of IDs; define separate relationships or use a role-bearing junction table when multiple customers truly participate in one order.

## 11. Querying N:M: Navigating from Orders to Products and Back

### 11.1. Products in an Order

```sql
SELECT
    o.order_code,
    oi.line_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE o.order_code = 'O101'
ORDER BY oi.line_no;
```

| order_code | line_no | sku | product_name | quantity | unit_price_vnd | line_total_vnd |
|---|---:|---|---|---:|---:|---:|
| `O101` | 1 | `P001` | Keyboard | 1 | 450000 | 450000 |
| `O101` | 2 | `P002` | Mouse | 2 | 250000 | 500000 |

The line sum for `O101` is `950000` VND. `products.current_price_vnd` should not be used to recompute historical orders when selling prices were locked in `order_items.unit_price_vnd`.

### 11.2. Orders That Contained Product P002

```sql
SELECT
    p.sku,
    o.order_code,
    oi.quantity
FROM products AS p
JOIN order_items AS oi ON oi.product_id = p.product_id
JOIN orders AS o ON o.order_id = oi.order_id
WHERE p.sku = 'P002'
ORDER BY o.order_code;
```

Results include `O101` (2 mice) and `O103` (1 mouse). That is the "many orders" side of a product in the N:M relationship.

### 11.3. Products Customer Lan Has Ever Purchased

```sql
SELECT DISTINCT
    p.sku,
    p.product_name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE c.customer_code = 'C001'
ORDER BY p.sku;
```

Result: `P001`, `P002`, `P003`. `DISTINCT` returns **each product once**, even if Lan later buys the same product again across multiple orders. If the question asks for **purchase frequency or total quantity**, do not accidentally use `DISTINCT` and drop transaction counts.

### 11.4. Summing Order Totals Without Row Multiplication on JOIN

```sql
SELECT
    o.order_code,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0) AS item_total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code
ORDER BY o.order_code;
```

Results on sample data: `O101 = 950000`, `O102 = 150000`, `O103 = 250000`.

**Critical pitfall:** When joining two 1:N relationships simultaneously (e.g., `orders → order_items` and `orders → payment_attempts`), each order line can get **multiplied** by the number of payment attempts. Then `SUM(quantity * unit_price)` becomes inflated. You must **aggregate separately by `order_id`** in each child table before joining back to `orders`, or use another query strategy that avoids multiplying aggregate input rows.

## 12. Optionality and Integrity: What Can Mechanisms Actually Enforce?

Read the table below asking "what does the database **actually** guarantee?"

| Business Rule | Typical Constraint | What Is Guaranteed |
|---|---|---|
| Each profile belongs to one customer | `customer_profiles.customer_id NOT NULL` + FK | No orphan profiles |
| Each customer has at most one profile | `PRIMARY KEY` or `UNIQUE` on `customer_profiles.customer_id` | Cannot create two profiles for the same customer |
| Each order belongs to one customer | `orders.customer_id NOT NULL REFERENCES customers` | No order without a valid customer |
| A customer can have many orders | **No** `UNIQUE` on `orders.customer_id` | Multiple orders can share a customer |
| Each line belongs to one order and one product | Two `NOT NULL` FKs | No line referencing nonexistent entities |
| No duplicate line numbers per order | `PRIMARY KEY(order_id, line_no)` | No two lines with the same `line_no` in one order |
| Every **confirmed** order has ≥1 line | **Insufficient** with simple FK/PK/UNIQUE alone | Requires workflow/additional constraints on state transition |

### 12.1. Why "At Least One Child" Is Harder Than "At Most One Child"

An FK constraint on the child table answers: "If an OrderItem **exists**, does it point to a real Order?" It does not force **every Order to have an OrderItem**. `orders` can hold a newly created order with 0 lines without violating any FK on `order_items`.

To enforce "a **confirmed** order has at least one line," a common workflow is:

1. Create the order in status `created`.
2. Add order lines within the same transaction or before confirmation, per design.
3. Upon confirmation, verify at least one valid line exists along with mandatory price/inventory rules.
4. Transition status to `confirmed` inside a transaction with locking/isolation appropriate to avoid concurrent conflicts.

Triggers, deferred constraints, or alternative schema designs can enforce this in the DB; the exact approach depends on the DBMS and transaction boundaries. **A standard row-level `CHECK` on `orders` cannot arbitrarily inspect row counts in `order_items`.**

### 12.2. Optionality on the Child Side Differs from Optionality on the Parent Side

If `orders.customer_id` allows `NULL`, that means **an Order may lack a Customer** (0..1 on the customer side per order). If a Customer has zero Orders, that is **the Customer side having 0 children**. These two situations are independent:

- `orders.customer_id NOT NULL` ensures no order lacks a customer.
- There is no trivial way to force a brand-new `Customer` row to already have an order at creation time, and in a store that usually **should not be required**.

## 13. Keys, Uniqueness, and Relationship Identity

### 13.1. Primary Keys Identify Records; Foreign Keys Express Links

`PRIMARY KEY` answers "which row is this?" `FOREIGN KEY` answers "which row does this link to?" `UNIQUE` adds the rule "no two rows may share this tuple of attributes," capping a relationship from N to at most 1 when placed on an appropriate FK.

For instance, `customer_profiles.customer_id` is both FK and `UNIQUE`, so each customer has at most one profile. `orders.customer_id` is an FK **without UNIQUE**, so each customer can have many orders.

### 13.2. Is a Composite Key Necessary for a Junction Table?

If a junction table **represents a single connection** between two objects, `PRIMARY KEY(left_id, right_id)` is usually clear.

If the relationship represents **multiple occurrences between the same two objects**, a pair of FKs alone is insufficient. For example, a customer can reorder the same product across multiple orders; `UNIQUE(customer_id, product_id)` on purchase history would be wrong. Even within one order, if multiple lines of the same product are valid, the key needs `line_no` or `order_item_id`.

A surrogate key (e.g., `order_item_id BIGINT`) can simplify referencing an order line from shipment/return tables. Even then, keep **explicit business uniqueness constraints**, such as `UNIQUE(order_id, line_no)`, to prevent duplicate line numbers within an order. Adding a surrogate ID **does not automatically create business invariants**.

### 13.3. Should FKs Store IDs or Business Codes?

A product has an immutable `product_id` and a `sku` that might change per policy. Using `product_id` as the FK is typically safer for order history. If FKs reference SKU and SKUs are reused or changed, mutations can ripple across historical records.

Business keys can still carry `UNIQUE` for lookups and deduplication, while long-lived links use stable IDs.

## 14. Deletion and Updates: `CASCADE`, `RESTRICT`, `SET NULL`

Relationships determine not only how you query, but also what happens when an object is deleted.

| FK Action | Meaning on Parent Delete | When to Consider |
|---|---|---|
| `ON DELETE RESTRICT` / `NO ACTION` | Prevent parent deletion if child references remain, with check timing differences per declaration | Orders and transactions where history must be retained |
| `ON DELETE CASCADE` | Automatically delete referencing child rows | Profiles wholly dependent on parent and permitted to be deleted alongside it |
| `ON DELETE SET NULL` | Set FK on child rows to `NULL` | Relationship is genuinely optional and the FK column allows `NULL` |
| `ON DELETE SET DEFAULT` | Set FK to default value | Only when default is meaningful and satisfies the FK |

In this lesson:

- `customer_profiles.customer_id ON DELETE CASCADE` because the optional profile has no independent lifecycle from the customer in the illustrative model.
- `orders.customer_id ON DELETE RESTRICT` to prevent losing order history by deleting a customer.
- `order_items.order_id ON DELETE RESTRICT` and `order_items.product_id ON DELETE RESTRICT` to preserve order-line integrity.

**There is no rule that "1:N always means CASCADE."** Deletion policies depend on whether data is transaction history, accounting records, personal data, or subject to retention limits. In real operations, many systems use inactive statuses or anonymization rather than arbitrary physical deletion.

`SET NULL` conflicts with `NOT NULL` unless the schema adjusts; chosen FK actions must align with the relationship's minimum cardinality.

## 15. How Transactions and Concurrency Can Break Relationships

### 15.1. Two Requests Simultaneously Creating a 1:1 Profile

Two requests both observe that Lan has no profile yet. If both run `SELECT` then `INSERT`, application-level pre-checks do not guarantee only one succeeds.

With `customer_profiles.customer_id PRIMARY KEY`, the database prevents two profiles for the same customer from committing. One request receives a duplicate-key error that the application must handle gracefully.

```sql
INSERT INTO customer_profiles
    (customer_id, preferred_language)
SELECT customer_id, 'vi'
FROM customers
WHERE customer_code = 'C001'
ON CONFLICT (customer_id) DO NOTHING;
```

Here, `DO NOTHING` is only appropriate if "create if missing" matches business semantics. If two requests submit **two different profiles**, explicitly define whether to report a conflict, conditionally update, or pick one — do not silently discard important user data.

### 15.2. Two Users Simultaneously Adding Lines with `line_no = MAX(line_no)+1`

If the application computes the next `line_no` via `SELECT MAX(line_no)+1`, two concurrent transactions can calculate the same line number. The composite primary key guarantees **no two duplicate lines commit**, yet one request may fail and require a retry.

Depending on design, you can:

- Lock the `orders` row inside the transaction when allocating `line_no`.
- Use a sequence/surrogate key for line identity plus a separately controlled display order.
- Apply bounded retries on contention errors.
- Make line-addition idempotent if clients may retry requests.

**Constraints protect data integrity; transactions and application logic coordinate workflows** so operations succeed or fail meaningfully.

### 15.3. Finalizing an Order with at Least One Line

If one transaction is confirming an order while another can delete its last line, a standalone `EXISTS` check prior to updating status is insufficient under every isolation level. Establish locking/isolation conventions and re-verify inside the transaction to preserve the invariant "a confirmed order has at least one line."

Confirmation sequences typically coordinate **pricing, inventory, payment, and order status** within suitable transactions; a 1:N definition alone cannot solve this.

## 16. Indexes and Relationship Query Performance

PK and `UNIQUE` in PostgreSQL create indexes to enforce uniqueness. A `FOREIGN KEY` on a child table **does not automatically create an index** on the referencing column in PostgreSQL. If the application frequently queries by FK, indexes may be needed:

```sql
CREATE INDEX idx_orders_customer_id
ON orders(customer_id);

CREATE INDEX idx_order_items_product_id
ON order_items(product_id);
```

For `order_items`, PK `(order_id, line_no)` already has an index with `order_id` as the leading column, so queries fetching lines by `order_id` can usually leverage that index. Adding a separate `INDEX(order_id)` may be redundant depending on query plans.

| Query Pattern | Access Path | Index to Consider |
|---|---|---|
| Fetch all orders for a customer | Customer → Orders | `orders(customer_id)` |
| Fetch lines for an order | Orders → OrderItems | PK `(order_id, line_no)` |
| Find orders containing a product | Product → OrderItems → Orders | `order_items(product_id)` |
| Fetch profile for a customer | Customer → Profile | PK of `customer_profiles(customer_id)` |
| Look up order by code | `orders.order_code` | `UNIQUE(order_code)` already backed by index |

Having an FK does not make the DBMS automatically optimize every access path. Use `EXPLAIN (ANALYZE, BUFFERS)` on realistic environments and datasets to evaluate query plans, intermediate rows, and index write overhead.

### 16.1. Why an Improper `JOIN` Can Multiply Rows

If an order has 3 lines and 2 payment attempts, joining both child tables directly to the order produces **3 × 2 = 6 rows** for that order. This is the natural result of two 1:N relationships, not a bug in `JOIN` itself.

To compute line totals and payment totals together, usually **aggregate each child table by `order_id` first**, then join the aggregated results to the parent table.

## 17. Special Cases: Self-Referencing, Multi-Tenant, and Temporal Relationships

### 17.1. Self-Referencing Relationships

An employee can have **one direct manager**, while a manager can manage **many employees**. This is a 1:N relationship where both sides are `employees`.

```sql
CREATE TABLE employees (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id),
    CHECK (manager_id IS DISTINCT FROM employee_id)
);
```

`manager_id` allows `NULL` for someone with no direct manager. The `CHECK` above prevents an employee from managing **themselves**, yet **does not prevent longer cycles** such as A manages B, B manages C, C manages A. If the organization requires an acyclic hierarchy, add algorithmic, transactional, or specialized enforcement.

### 17.2. Multi-Tenant Relationships

In a multi-company platform, a `product_id` might be system-wide unique, yet every order–product link must belong to **the same tenant**. A simple FK `order_items.product_id → products.product_id` does not guarantee product and order share a tenant.

Consider:

- A `tenant_id` column on related tables.
- `UNIQUE(tenant_id, product_id)` and `UNIQUE(tenant_id, order_id)` constraints to serve as composite reference targets when appropriate.
- Composite foreign keys `(tenant_id, product_id)` and `(tenant_id, order_id)` on the line-item table.
- Tenant-scoped authorization on read/write paths.

This is a **relationship-scope integrity and security** problem, not merely ID uniqueness.

### 17.3. Time-Bounded and Role-Based Relationships

A customer may have one **currently active default** shipping address, yet many addresses used in the past. Modeling simply "Customer 1:1 DefaultAddress" without time makes historical data hard to explain.

Ask:

- Does each customer have at most one **currently effective** default address?
- Or only one address **over the lifetime of the account**?
- Must an order preserve **the address at order placement** even if the customer updates their default address later?

For historical relationships, store **versions/snapshots**, validity intervals, and conditional unique indexes for active records. Rules like "non-overlapping validity intervals" require mechanisms beyond a plain `UNIQUE` constraint.

## 18. ERDs and Storage Technology Choices

1:1, 1:N, and N:M relationships are **business rules** that can be expressed across multiple storage models:

- **Relational databases:** tables, PK, FK, `UNIQUE`, junction tables; strong integrity enforcement and SQL `JOIN`s.
- **Document databases:** can embed a profile inside a customer document or embed order lines inside an order document; must consider document size, update lifecycles, and references to independent products.
- **Graph databases:** entities are nodes, relationships are edges; edges directly represent connections, yet rules like "at most one profile per customer" still must be enforced via engine features and application logic.
- **Analytical data warehouses:** can store foreign-key relationships in dimension/fact tables or star schemas; integrity and history depend on ETL/ELT pipelines and warehouse governance.

Representing N:M via a junction table in SQL **does not mean you must pick a graph database** whenever objects have many links. Choosing a DBMS depends on query patterns, volume, consistency model, constraint needs, indexing, and operational cost.

## 19. Common Modeling Mistakes

| Wrong Design or Assumption | Consequence | Fix |
|---|---|---|
| Declaring 1:1 only because existing sample data has one order per customer | Prevents customers from placing future orders | Determine cardinality from **business rules**, not sample rows |
| Placing `UNIQUE(orders.customer_id)` on customer–order | Each customer can create only one order | Remove `UNIQUE`; keep non-unique FK on the N side |
| 1:1 with only an FK and no PK/UNIQUE on the child FK | Allows multiple profiles for one customer | Shared PK or `UNIQUE` on the FK |
| Putting `product_id` directly on `orders` while assuming orders hold many products | Each order row holds only one product | Use `order_items` |
| Storing ID lists like `"1,2,3"` in a single column | Hard to enforce FKs, query, and update | Use a junction table with FKs and explicit keys |
| Using `UNIQUE(order_id, product_id)` when multiple lines of the same product are valid | Rejects valid business data | Choose keys matching actual line definition |
| Using `INNER JOIN` to list all customers | Drops customers with zero orders / no profile | Use `LEFT JOIN` or `NOT EXISTS` per goal |
| Using `COUNT(*)` after `LEFT JOIN` to count children | Parents with 0 children get counted as 1 | Use `COUNT(child.primary_key)` |
| Joining two 1:N child tables and running `SUM` directly | Totals are multiplied | Aggregate each side separately before joining |
| Assuming `NOT NULL` on child FK forces parent to have children | Parent records can still have 0 children | Add minimum-count checks / transaction rules when needed |
| Using `ON DELETE CASCADE` on every relationship | Loses order history or critical records | Align delete behavior with lifecycle and retention rules |
| Creating FKs while ignoring tenant boundaries | Cross-tenant references and data leaks | Composite FKs / scope validation / authorization |

## 20. Self-Study Exercises with Answers

### Exercise 1 — Distinguishing the Three Relationships

Given three requirements: (A) each customer has at most one optional profile; (B) each customer can place many orders; (C) many learners take many courses. Identify 1:1, 1:N, and N:M.

**Answer:** A is **1:1**; B is **1:N** from customer to order; C is **N:M**, typically implemented via an `enrollments` table.

### Exercise 2 — Determining Minimum Participation

An order must belong to one customer, whereas a customer may never have placed an order. Write `min..max` for both sides.

**Answer:** Each `Order` has `1..1 Customer`; each `Customer` has `0..N Order`.

### Exercise 3 — Choosing FK Placement

In `Customer 1:N Order`, which table holds `customer_id`? Should that column be `UNIQUE`?

**Answer:** Place `customer_id` in `orders`; use `NOT NULL` + `FOREIGN KEY` if every order requires a customer; do **not** use `UNIQUE` because one customer can place many orders.

### Exercise 4 — One-to-One and Missing Profiles

Table `customer_profiles` has `customer_id BIGINT PRIMARY KEY REFERENCES customers(customer_id)`. If customer `C003` has no profile, does that violate a constraint?

**Answer:** No. That represents `0..1` profile per customer. The constraint governs a profile **only when a profile exists**.

### Exercise 5 — Composite Key for Order Lines

Order `O101` has lines `1` and `2`. Order `O102` also has line `1`. Does primary key `(order_id, line_no)` allow this data?

**Answer:** Yes. Only repeating the **same pair** `(order_id, line_no)` is forbidden. `line_no` is reused across orders.

### Exercise 6 — N:M with Attributes

Product P002 is bought in quantity 2 on order O101 and quantity 1 on O103. Should `quantity` live in `products` or `order_items`?

**Answer:** `order_items`, because it is the quantity for **that product's appearance in a specific order**, not a fixed attribute of the product.

### Exercise 7 — Why Is `COUNT(*)` Wrong?

After a `LEFT JOIN` between customers and orders, Hoa has no orders, yet `COUNT(*)` can return 1. Why, and how do you fix it?

**Answer:** `LEFT JOIN` emits a null-padded row for Hoa so she is not dropped. Use `COUNT(o.order_id)` to count only real orders.

### Exercise 8 — Requiring Orders to Have Lines

If `order_items` has FK `order_id NOT NULL REFERENCES orders`, can a `created` order with zero lines still be saved? If empty orders must not be confirmed, where should that check happen?

**Answer:** Yes, it can still be saved; an FK on the child table does not force the parent to have children. When transitioning an order to `confirmed`, verify at least one valid line exists inside a consistent transaction or via additional constraints.

### Exercise 9 — Deleting a Product with Sales History

If `order_items.product_id` references `products.product_id` with `ON DELETE CASCADE`, what happens if a product is deleted?

**Answer:** Order lines referencing that product could be deleted along with it, destroying sales history. Use an appropriate policy such as `RESTRICT` and archive/deactivate products instead of deleting transaction records.

### Exercise 10 — Joining Two 1:N Relationships Together

An order has 4 lines and 3 payment attempts. If you join `order_items` and `payment_attempts` directly on `order_id`, how many rows relate to that order before filtering/grouping?

**Answer:** Typically **12 rows** (4 × 3) as every line pairs with every payment attempt. When summing amounts, aggregate each child table separately to avoid inflating numbers.

### Exercise 11 — Adding Time to a Relationship

A customer can have many historical addresses, yet only one **currently active** default shipping address. Is this a permanent lifetime 1:1?

**Answer:** No. The relationship must model **effective timing / active status**. Store multiple historical addresses and enforce at most one active default per customer; orders should preserve a snapshot of the committed address.

### Exercise 12 — Reading an N:M Query

Why does querying which products a customer bought require `customers JOIN orders JOIN order_items JOIN products` rather than just `customers JOIN products`?

**Answer:** The relational path passes through **orders and order lines**; that path carries the meaning "customer ordered product." Customers and products have no direct FK between them in this illustrative model.

## 21. Pre-Table Relationship Design Checklist

For every pair of entities, confirm:

1. **Is the relationship name business-meaningful?** E.g., "places", "contains", "assigned to", "tracks".
2. **Each A links to min/max how many B?** Lock down `0..1`, `1..1`, `0..N`, or `1..N`.
3. **Each B links to min/max how many A?** Never document only one direction.
4. **Does the relationship have its own attributes?** If so, consider an associative entity.
5. **Where does the FK sit?** For 1:N, usually on the N side; for N:M, a junction table is needed.
6. **Which PK/UNIQUE enforces the maximum bound?** At most one profile per customer, unique line numbers per order, etc.
7. **Is `NULL` allowed?** It determines whether a child record can exist without a parent.
8. **Must a parent have at least one child?** Requires extra enforcement beyond an FK alone.
9. **Do delete/update actions protect history?** Pick `RESTRICT`/`CASCADE`/`SET NULL` accordingly.
10. **Does the relationship depend on status, tenant, or time?** Avoid applying a single static rule to every lifecycle stage.
11. **Which side does the application query from most often?** Choose indexes for FKs and JOIN paths.
12. **Are there concurrent write scenarios?** Do PK/UNIQUE/FK and transactions cooperate to uphold invariants?
13. **If integrating with NoSQL or analytical warehouses, are semantics and keys preserved?**
14. **Do test fixtures include unlinked cases?** E.g., customers without purchases, unsold products, multi-line orders.

## 22. Core Takeaways

**1:1, 1:N, and N:M** describe **maximum link counts** between entities. Good design must also specify **minimum link counts**: optional (zero allowed) or mandatory (at least one).

In the relational model:

- **1:1:** typically uses a `UNIQUE` foreign key or a shared primary key that is also a foreign key; this enforces **at most one** on the related side.
- **1:N:** typically puts the foreign key on **the N side**, without `UNIQUE` on the FK when multiple children per parent are truly permitted.
- **N:M:** uses a **junction table** with two FKs; this table can carry attributes of the relationship itself, such as `quantity` and `unit_price_vnd` on an order line.

`NOT NULL`, `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` protect many vital invariants, yet **they do not automatically enforce every minimum-participation, historical, or cross-table transactional rule**. Before writing SQL, express each relationship in concrete business sentences and verify both sides.

That is the foundation for deeper study in **DATABASE_FUNDAMENTALS** covering relational and non-relational models, normalization, `JOIN`s, integrity constraints, concurrency, indexing, and database operations.
