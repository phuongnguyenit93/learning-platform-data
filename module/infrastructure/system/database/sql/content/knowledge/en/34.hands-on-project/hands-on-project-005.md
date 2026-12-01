# Analyzing Customers Who Have Not Purchased and Unsold Products

A sales system does not only need to know who bought and which products sell best. Business teams also need to answer the inverse questions:

- Which customers have registered but never placed a valid purchase order?
- Which customers bought previously but have not purchased in the last 90 days?
- Which products are listed for sale yet have never appeared in a successful order?
- Which products have sold in the past, yet had zero transactions this quarter?
- Within a city or customer segment, how many people have not made a purchase?
- Which customers have not bought a specific product, even though they bought other products?

This belongs to the **anti-join** problem class: finding rows in one dataset that have no matching row in another dataset. In SQL, the most important way to express this is `NOT EXISTS`. You can also use `LEFT JOIN ... IS NULL`, `NOT IN`, or set difference in certain scenarios, though each approach carries its own conditions and pitfalls.

This lesson is part of the **Hands-on Project** chapter of the Database SQL module. We will build a small sales model, write queries for each business definition, analyze bugs caused by NULLs, order statuses, and date ranges, and then cover optimization and result verification.

**Core principle:** “Have not purchased” and “unsold” must be defined upfront. Whether a draft order, cancelled order, returned line item, or unpaid order counts as a purchase/sale is a business decision. Without locking down the definition, a syntactically valid query will still return the wrong report.

## 1. Understanding the Anti-Join Problem

Suppose there are two sets:

- Set A: all tracked customers.
- Set B: customers with at least one valid purchase transaction.

We want to find elements in A that do not appear in B.

```text
All customers
┌────────────────────────────────────────┐
│  Purchased          │  Never purchased │
│  (has valid order)  │  (no valid order)│
└────────────────────────────────────────┘
                                ↑
                     Anti-join result
```

An anti-join is not a join to find matching rows. It finds rows on the left side that **have no qualifying match** on the right side.

### 1.1. Common Ways to Write It

| Approach | Meaning | Notes |
| --- | --- | --- |
| `NOT EXISTS` | No child row satisfies the condition | Usually the clearest and safest choice with NULLs |
| `LEFT JOIN ... IS NULL` | Left join then keep unmatched rows | Must check a right-side column guaranteed NOT NULL on match |
| `NOT IN` | Value is not in subquery set | Very error-prone when the subquery contains NULL |
| `EXCEPT` / `MINUS` | Set difference of two result sets | Syntax and support vary across DBMSs |

### 1.2. Distinguishing “Never” from “Not in Period”

The following two questions are different:

- **Never purchased:** no valid purchase transaction across the entire history.
- **Not purchased in period:** no valid purchase transaction within the target time window, even if the customer bought earlier.

Example:

| Customer | History | “Never purchased” result | “Not purchased this quarter” result |
| --- | --- | --- | --- |
| An | No orders | Yes | Yes |
| Binh | Bought last month | No | Yes if last month is outside this quarter |
| Chi | Bought this quarter | No | No |
| Dung | Only cancelled orders | Yes | Yes |

This is the biggest business distinction in this lesson. Never place a date filter in the wrong scope and accidentally turn a “never” question into a “not in period” question.

## 2. Hands-on Data Model

We use four tables:

- `customers`: customer directory.
- `products`: product catalog.
- `orders`: order headers, storing customer, timestamp, and status.
- `order_items`: product line items within an order.

Relationships:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        varchar full_name
        varchar email
        varchar city
        boolean is_active
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamp placed_at
        varchar status
    }
    ORDER_ITEMS {
        bigint order_item_id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        numeric unit_price
    }
    PRODUCTS {
        bigint product_id PK
        varchar product_name
        varchar category
        boolean is_active
    }
```

One customer can have many orders. One order has many order items. One product can appear in many order line items.

### 2.1. Creating the Schema and Tables

SQL examples use PostgreSQL syntax:

```sql
CREATE SCHEMA sales_lab_432;

CREATE TABLE sales_lab_432.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    email       VARCHAR(200),
    city        VARCHAR(80),
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sales_lab_432.products (
    product_id   BIGINT PRIMARY KEY,
    product_name VARCHAR(160) NOT NULL,
    category     VARCHAR(80),
    is_active    BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE sales_lab_432.orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES sales_lab_432.customers(customer_id),
    placed_at   TIMESTAMPTZ NOT NULL,
    status      VARCHAR(20) NOT NULL
        CHECK (status IN (
            'draft', 'pending', 'paid',
            'shipped', 'completed', 'cancelled'
        ))
);

CREATE TABLE sales_lab_432.order_items (
    order_item_id BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL
        REFERENCES sales_lab_432.orders(order_id),
    product_id    BIGINT NOT NULL
        REFERENCES sales_lab_432.products(product_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);
```

Types such as `BOOLEAN`, `TIMESTAMPTZ`, `BIGINT`, and schema creation syntax may require adjustment on other DBMSs. A later section details how to adapt them.

### 2.2. Defining What Counts as a Valid Purchase Order

In this lab, we agree on:

```sql
status IN ('paid', 'shipped', 'completed')
```

An order in `draft`, `pending`, or `cancelled` status does not count as a successful purchase.

This is a convention for this lab, not a universal rule for every business. If a company recognizes revenue as soon as status is `paid`, or only when `completed`, update the status list to match the agreed financial definition.

### 2.3. Sample Customer Data

```sql
INSERT INTO sales_lab_432.customers
    (customer_id, full_name, email, city, is_active, created_at)
VALUES
    (1, 'An',    'an@example.test',    'Ho Chi Minh City', TRUE, '2026-01-05'),
    (2, 'Binh',  'binh@example.test',  'Ha Noi',           TRUE, '2026-01-10'),
    (3, 'Chi',   'chi@example.test',   'Da Nang',          TRUE, '2026-02-01'),
    (4, 'Dung',  'dung@example.test',  'Ho Chi Minh City', TRUE, '2026-02-15'),
    (5, 'Giang', 'giang@example.test', 'Can Tho',          TRUE, '2026-03-01'),
    (6, 'Hanh',  'hanh@example.test',  'Ha Noi',           FALSE,'2026-03-05'),
    (7, 'Khoa',  'khoa@example.test',  'Da Nang',          TRUE, '2026-04-01'),
    (8, 'Lan',   'lan@example.test',   'Ho Chi Minh City', TRUE, '2026-04-10');
```

### 2.4. Sample Product Data

```sql
INSERT INTO sales_lab_432.products
    (product_id, product_name, category, is_active)
VALUES
    (101, 'Mechanical Keyboard', 'Accessories', TRUE),
    (102, 'Wireless Mouse',      'Accessories', TRUE),
    (103, '27-inch Monitor',     'Monitors',    TRUE),
    (104, 'HD Webcam',           'Accessories', TRUE),
    (105, 'Headphones',          'Audio',       TRUE),
    (106, 'Bluetooth Speaker',   'Audio',       FALSE),
    (107, 'Laptop Stand',        'Accessories', TRUE),
    (108, 'USB Microphone',      'Audio',       TRUE);
```

### 2.5. Sample Order Data

```sql
INSERT INTO sales_lab_432.orders
    (order_id, customer_id, placed_at, status)
VALUES
    (1001, 1, '2026-01-12 09:00:00+07', 'completed'),
    (1002, 2, '2026-01-15 10:00:00+07', 'cancelled'),
    (1003, 2, '2026-03-10 11:00:00+07', 'completed'),
    (1004, 3, '2026-04-05 12:00:00+07', 'paid'),
    (1005, 4, '2026-04-12 13:00:00+07', 'pending'),
    (1006, 5, '2026-05-01 14:00:00+07', 'shipped'),
    (1007, 1, '2026-05-15 15:00:00+07', 'completed'),
    (1008, 7, '2026-06-01 16:00:00+07', 'draft'),
    (1009, 3, '2026-06-15 17:00:00+07', 'completed');
```

### 2.6. Sample Order Item Data

```sql
INSERT INTO sales_lab_432.order_items
    (order_item_id, order_id, product_id, quantity, unit_price)
VALUES
    (1, 1001, 101, 1, 1500000),
    (2, 1001, 102, 2,  350000),
    (3, 1002, 103, 1, 5000000),
    (4, 1003, 104, 1,  800000),
    (5, 1004, 102, 1,  350000),
    (6, 1004, 105, 1, 1200000),
    (7, 1005, 103, 1, 5000000),
    (8, 1006, 101, 1, 1500000),
    (9, 1006, 107, 1,  250000),
    (10,1007, 105, 2, 1200000),
    (11,1008, 108, 1,  450000),
    (12,1009, 102, 1,  350000);
```

Cancelled, pending, and draft orders still have line items. This intentionally creates test cases for our queries: looking only at `order_items` would falsely conclude a product was sold or a customer purchased.

### 2.7. Quick Summary of the Sample Data

| Customer | Valid Orders | Invalid Orders | Full-History Conclusion |
| --- | --- | --- | --- |
| An | 1001, 1007 | — | Purchased |
| Binh | 1003 | 1002 | Purchased |
| Chi | 1004, 1009 | — | Purchased |
| Dung | — | 1005 | No valid purchase |
| Giang | 1006 | — | Purchased |
| Hanh | — | — | No valid purchase |
| Khoa | — | 1008 | No valid purchase |
| Lan | — | — | No valid purchase |

Customer Hanh is inactive (`is_active = FALSE`) yet still appears in the table. If a report targets only active customers, add `c.is_active = TRUE`. Never confuse filtering the customer population with the condition defining whether a purchase occurred.

## 3. Standard Approach: NOT EXISTS

`NOT EXISTS` checks whether a subquery returns any rows. It does not need to fetch data from the subquery; it only checks whether at least one matching row exists.

### 3.1. Finding Customers Who Have Never Purchased

```sql
SELECT
    c.customer_id,
    c.full_name,
    c.email,
    c.city
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND o.status IN ('paid', 'shipped', 'completed')
)
ORDER BY c.customer_id;
```

Expected result:

| customer_id | full_name | city |
| ---: | --- | --- |
| 4 | Dung | Ho Chi Minh City |
| 6 | Hanh | Ha Noi |
| 7 | Khoa | Da Nang |
| 8 | Lan | Ho Chi Minh City |

Explanation:

1. The outer query scans each customer.
2. The subquery searches for valid orders belonging to that customer.
3. Joining `order_items` requires the order to contain at least one line item.
4. If no row exists, `NOT EXISTS` evaluates to TRUE and the customer is kept.
5. If at least one valid order line exists, the customer is excluded from the result.

### 3.2. Why Use SELECT 1?

Inside `EXISTS`, the expressions in the `SELECT` list do not matter. All of the following have identical existence semantics:

```sql
WHERE EXISTS (SELECT 1 FROM orders ...)
WHERE EXISTS (SELECT * FROM orders ...)
WHERE EXISTS (SELECT o.order_id FROM orders AS o ...)
```

`SELECT 1` communicates intent clearly: only testing existence, not fetching columns.

### 3.3. Check Only orders or Also JOIN order_items?

If the business definition of “purchased” is having an order in `paid`/`shipped`/`completed` status, and the system guarantees every such order always has at least one line item, checking `orders` directly may suffice:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

If an order can be marked `completed` without any line items (due to import bugs, legacy data, or a model permitting empty orders), the two queries produce different answers.

**Pick the table that accurately reflects the business event.** If “purchase” means at least one product line sold, check `order_items` as well. If a `completed` order is always deemed a purchase under the data contract, `orders` alone may be enough.

### 3.4. EXISTS Short-Circuits on the First Match

The database can generally stop scanning as soon as one qualifying row is found. It does not need to count all of a customer's orders to answer the yes/no existence question.

The optimizer may transform `NOT EXISTS` into an anti semi-join or equivalent plan. Do not assume the subquery literally loops sequentially row by row for every customer; the actual execution plan depends on the DBMS, indexes, statistics, and row counts.

## 4. Finding Products That Have Never Sold

Analogous question: products present in the catalog that have no line items in any valid order.

```sql
SELECT
    p.product_id,
    p.product_name,
    p.category
FROM sales_lab_432.products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.order_items AS oi
    JOIN sales_lab_432.orders AS o
      ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status IN ('paid', 'shipped', 'completed')
)
ORDER BY p.product_id;
```

Expected result:

| product_id | product_name | category | Reason |
| ---: | --- | --- | --- |
| 103 | 27-inch Monitor | Monitors | Appeared only in cancelled/pending orders |
| 106 | Bluetooth Speaker | Audio | No order line items |
| 108 | USB Microphone | Audio | Appeared only in a draft order |

Product 103 appeared in `order_items`, but those orders were invalid. Therefore, by our definition, it has never sold.

### 4.1. Do Not Confuse “Present in order_items” with “Sold”

The following query is insufficient:

```sql
SELECT p.product_id, p.product_name
FROM sales_lab_432.products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.order_items AS oi
    WHERE oi.product_id = p.product_id
);
```

It finds products that have never appeared in any order line at all—even draft, pending, or cancelled orders. That is a different question from “no valid sales transactions”.

If you need an audit report of every line ever ordered, including cancelled orders, the query above may be right. If business teams need products with no successful sales, you must join `orders` and filter statuses.

## 5. LEFT JOIN ... IS NULL: Another Way to Write Anti-Joins

Another common pattern left-joins the customer list with valid orders and keeps rows with no match.

### 5.1. Customers Who Have Never Purchased

```sql
SELECT
    c.customer_id,
    c.full_name,
    c.city
FROM sales_lab_432.customers AS c
LEFT JOIN (
    SELECT DISTINCT o.customer_id
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status IN ('paid', 'shipped', 'completed')
) AS buyers
  ON buyers.customer_id = c.customer_id
WHERE buyers.customer_id IS NULL
ORDER BY c.customer_id;
```

The `buyers` subquery builds the set of customers with valid purchases. `LEFT JOIN` retains every customer; when no match exists, the `buyers` columns are NULL.

### 5.2. Filter Conditions Must Stay in ON When Retaining Unmatched Rows

Here is a common mistake:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
LEFT JOIN sales_lab_432.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status IN ('paid', 'shipped', 'completed')
  AND o.order_id IS NULL;
```

The `WHERE` clause requires `o.status` to be in the status list. For unmatched rows, `o.status` is NULL, so the expression is not TRUE. The query accidentally discards unmatched rows before checking `IS NULL`.

When using `LEFT JOIN` to find missing counterparts, predicates defining a valid counterpart generally belong in `ON`:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
LEFT JOIN sales_lab_432.orders AS o
  ON o.customer_id = c.customer_id
 AND o.status IN ('paid', 'shipped', 'completed')
WHERE o.order_id IS NULL;
```

### 5.3. Which Column Should You Check for IS NULL?

Check a right-side column guaranteed to be NOT NULL whenever a match exists, usually the primary key:

```sql
WHERE o.order_id IS NULL
```

Do not check a nullable column like email, notes, or description. If a valid order exists whose nullable column happens to be NULL, the query would falsely conclude no order exists.

## 6. NOT IN and the NULL Trap

`NOT IN` looks natural at first glance:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM sales_lab_432.orders AS o
);
```

If the subquery returns an ID list with no NULLs, it can produce the expected result under a basic definition. Yet if even one NULL appears in that subquery set, the result will surprise you.

### 6.1. Why Does NULL Break NOT IN?

Suppose the subquery returns:

```text
(1, 2, NULL)
```

For `customer_id = 4`, the check is equivalent to:

```sql
4 <> 1
AND 4 <> 2
AND 4 <> NULL
```

The first two conditions are TRUE, but `4 <> NULL` is UNKNOWN. In SQL, `TRUE AND TRUE AND UNKNOWN` evaluates to `UNKNOWN`; `WHERE` keeps rows only when the condition is `TRUE`. Thus customer 4 is not returned.

If the subquery yields at least one NULL, `NOT IN` can return zero rows (aside from special degenerate expressions). This is a subtle bug that hides whenever test data lacks NULLs.

### 6.2. Fixing by Filtering NULLs

If you are certain the semantics fit:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM sales_lab_432.orders AS o
    WHERE o.customer_id IS NOT NULL
);
```

Even so, this still checks only `orders` without applying valid purchase statuses or line items. Business filters must still be added.

### 6.3. Prefer NOT EXISTS

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

`NOT EXISTS` avoids the NULL trap on the compared column in the subquery: if `o.customer_id` is NULL, equality with the customer ID does not become TRUE. Still, a `NOT NULL` foreign key in the schema remains good design to prevent orders without customers.

### 6.4. Comparing the Three Approaches

| Criterion | NOT EXISTS | LEFT JOIN IS NULL | NOT IN |
| --- | --- | --- | --- |
| Readability for “no related row” | Very clear | Fairly clear | Can be harder to read |
| Safe when subquery has NULLs | Yes | Yes if checking a NOT NULL column | Not inherently safe |
| Easy to add multiple correlated conditions | Yes | Yes, but easy to misplace ON/WHERE | Yes, but must filter NULLs |
| Risk of duplicate rows | None from subquery | Possible if joining multiple rows | None |
| Default recommendation | Preferred | Use when structure is clear | Use only when NULL semantics are controlled |

This does not mean the optimizer always executes `NOT EXISTS` faster. Many DBMSs rewrite equivalent forms into the same execution plan. Prioritize semantic correctness first, then check execution plans when performance matters.

## 7. EXCEPT and MINUS: Set Difference

Another perspective: take all customers and subtract those who have purchased.

### 7.1. PostgreSQL and SQL Server: EXCEPT

```sql
SELECT customer_id
FROM sales_lab_432.customers

EXCEPT

SELECT o.customer_id
FROM sales_lab_432.orders AS o
JOIN sales_lab_432.order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status IN ('paid', 'shipped', 'completed');
```

`EXCEPT` returns rows present in the left set that are absent from the right set. In its standard form, it deduplicates results (set semantics).

### 7.2. Oracle: MINUS

Oracle uses `MINUS` for set difference:

```sql
SELECT customer_id
FROM customers

MINUS

SELECT o.customer_id
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status IN ('paid', 'shipped', 'completed');
```

### 7.3. When You Need Additional Customer Columns

You can compute the ID difference first and join back to `customers`:

```sql
SELECT c.customer_id, c.full_name, c.city
FROM sales_lab_432.customers AS c
JOIN (
    SELECT customer_id
    FROM sales_lab_432.customers

    EXCEPT

    SELECT o.customer_id
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status IN ('paid', 'shipped', 'completed')
) AS never_bought
  ON never_bought.customer_id = c.customer_id
ORDER BY c.customer_id;
```

This syntax does not run verbatim on Oracle because Oracle uses `MINUS`; MySQL also requires checking version support for set difference. `NOT EXISTS` is generally more portable.

### 7.4. EXCEPT Handles Duplicates Differently from JOIN

Set difference defaults to set semantics, removing duplicates. If using `EXCEPT ALL` where supported, multiplicities also participate in the operation. For customer key lists, duplicates usually do not matter because `customer_id` is a primary key.

## 8. Customers Who Have Not Purchased Within a Time Window

This is a common CRM report: customers with no purchases in the last 30/60/90 days, or none in the current month/quarter.

### 8.1. Pinning Down the Time Window

For example, analyzing Q2/2026 in Vietnam time:

```text
From: 2026-04-01 00:00:00+07
To:   2026-07-01 00:00:00+07 (exclusive)
```

Use a half-open interval:

```sql
placed_at >= :period_start
AND placed_at < :period_end
```

This avoids end-of-day precision pitfalls like `23:59:59.999999` and plays well with timestamp indexes.

### 8.2. Customers Without Purchases in Q2

```sql
SELECT c.customer_id, c.full_name, c.city
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND o.status IN ('paid', 'shipped', 'completed')
      AND o.placed_at >= TIMESTAMPTZ '2026-04-01 00:00:00+07'
      AND o.placed_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
)
ORDER BY c.customer_id;
```

Expected results include customers with no valid purchases during this window, including someone who bought prior to April.

In our sample dataset, Binh bought before Q2 but had no valid Q2 orders; Dung, Hanh, Khoa, and Lan also had no valid orders in this period. Chi had paid/completed orders in Q2; Giang had a shipped order on May 1.

### 8.3. Distinguishing “Never Purchased” from “No Purchase in Q2”

Simply removing the date condition inside `NOT EXISTS` changes the question to “never made a valid purchase”.

Do not write:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
)
AND o.placed_at >= :period_start;
```

Variable `o` is out of scope in the outer query, and time filters belong inside the subquery defining which transactions count as purchases in the period.

### 8.4. Customers Who Purchased Previously but Not in the Current Period

If a report specifically targets “previous buyers who went inactive during the period”, two conditions are needed:

- At least one valid purchase before the period start date.
- Zero valid purchases during the period.

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS old_o
    JOIN sales_lab_432.order_items AS old_oi
      ON old_oi.order_id = old_o.order_id
    WHERE old_o.customer_id = c.customer_id
      AND old_o.status IN ('paid', 'shipped', 'completed')
      AND old_o.placed_at < TIMESTAMPTZ '2026-04-01 00:00:00+07'
)
AND NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS new_o
    JOIN sales_lab_432.order_items AS new_oi
      ON new_oi.order_id = new_o.order_id
    WHERE new_o.customer_id = c.customer_id
      AND new_o.status IN ('paid', 'shipped', 'completed')
      AND new_o.placed_at >= TIMESTAMPTZ '2026-04-01 00:00:00+07'
      AND new_o.placed_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
)
ORDER BY c.customer_id;
```

This corresponds closely to **dormant/churned customers**. Businesses may define 30/60/90-day windows, but exact cutoffs and transaction statuses must be stated explicitly.

## 9. Unsold Products Within a Time Window

The same logic applies to the product catalog.

### 9.1. Products with No Sales in Q2

```sql
SELECT p.product_id, p.product_name, p.category
FROM sales_lab_432.products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.order_items AS oi
    JOIN sales_lab_432.orders AS o
      ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status IN ('paid', 'shipped', 'completed')
      AND o.placed_at >= TIMESTAMPTZ '2026-04-01 00:00:00+07'
      AND o.placed_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
)
ORDER BY p.product_id;
```

Results may include products sold prior to Q2 that had no sales in Q2. This is “unsold in period”, not “never sold”.

### 9.2. Products with Zero Valid Sales Ever

Remove the date predicates:

```sql
SELECT p.product_id, p.product_name
FROM sales_lab_432.products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.order_items AS oi
    JOIN sales_lab_432.orders AS o
      ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

### 9.3. Products Previously Sold but Unsold in the Period

Just like dormant customers, combine historical `EXISTS` with in-period `NOT EXISTS`:

```sql
SELECT p.product_id, p.product_name
FROM sales_lab_432.products AS p
WHERE EXISTS (
    SELECT 1
    FROM sales_lab_432.order_items AS old_oi
    JOIN sales_lab_432.orders AS old_o
      ON old_o.order_id = old_oi.order_id
    WHERE old_oi.product_id = p.product_id
      AND old_o.status IN ('paid', 'shipped', 'completed')
      AND old_o.placed_at < TIMESTAMPTZ '2026-04-01 00:00:00+07'
)
AND NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.order_items AS new_oi
    JOIN sales_lab_432.orders AS new_o
      ON new_o.order_id = new_oi.order_id
    WHERE new_oi.product_id = p.product_id
      AND new_o.status IN ('paid', 'shipped', 'completed')
      AND new_o.placed_at >= TIMESTAMPTZ '2026-04-01 00:00:00+07'
      AND new_o.placed_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
)
ORDER BY p.product_id;
```

### 9.4. Do Not Confuse “Unsold” with “Out of Stock”

An unsold product is a statement about transaction history. Out of stock is a statement about inventory.

| Situation | Can Be Unsold? | Can Be In Stock? |
| --- | --- | --- |
| Never sold, 50 units on hand | Yes | Yes |
| Sold out | No | No |
| Sold before, stock remaining | No | Yes |
| Never sold, never stocked | Yes | No |

If a report needs products that are unsold **and still in stock**, join the inventory/stock table and filter available quantities. You cannot infer inventory from `order_items`.

## 10. Finding Customers Who Have Not Bought a Specific Product

This differs from “customers who have never bought anything”. Here we want customers who have not purchased product 102 (Wireless Mouse), even if they bought other products.

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND oi.product_id = 102
      AND o.status IN ('paid', 'shipped', 'completed')
)
ORDER BY c.customer_id;
```

To pass the product dynamically, bind `product_id` via your API/driver.

### 10.1. Customers Who Have Not Bought from a Category

For example, customers who have not bought any product in the `Audio` category:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    JOIN sales_lab_432.products AS p
      ON p.product_id = oi.product_id
    WHERE o.customer_id = c.customer_id
      AND p.category = 'Audio'
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

Because the category predicate sits inside the subquery, `NOT EXISTS` inspects only transactions in that product category.

### 10.2. Customers Who Bought A but Not B

For example, customers who bought the Mechanical Keyboard (101) but have not bought the Wireless Mouse (102):

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND oi.product_id = 101
      AND o.status IN ('paid', 'shipped', 'completed')
)
AND NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND oi.product_id = 102
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

This is a classic cross-sell pattern: customers who purchased one item yet have not bought its companion item.

## 11. Customers Who Have Not Bought Any Product in a List

An extension is finding customers who have not bought **any product in a chosen category**. Use `NOT EXISTS` with a join inside the subquery.

If you need customers who have not bought *every* product in a target set, use relational division or count comparisons. Distinguish carefully between:

- Bought **none** of the products in the set.
- Did not buy **all** products in the set.
- Bought a subset, missing some items.

### 11.1. Bought Nothing in a Group

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    JOIN products p ON p.product_id = oi.product_id
    WHERE o.customer_id = c.customer_id
      AND p.category = :category
      AND o.status IN ('paid', 'shipped', 'completed')
)
```

A single transaction in that category excludes the customer.

### 11.2. Has Not Bought One Specific Product

Place `oi.product_id = :product_id` in the same subquery. The customer may still have bought other products.

### 11.3. Has Not Bought Every Product in a Set

This is a distinct problem. Suppose the target set has IDs 101, 102, 105; a customer has not bought all three if the distinct count of target products they purchased is less than the target set size.

An illustrative pattern:

```sql
WITH target_products AS (
    SELECT product_id
    FROM sales_lab_432.products
    WHERE product_id IN (101, 102, 105)
),
customer_purchases AS (
    SELECT DISTINCT
        o.customer_id,
        oi.product_id
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    JOIN target_products AS tp
      ON tp.product_id = oi.product_id
    WHERE o.status IN ('paid', 'shipped', 'completed')
)
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
LEFT JOIN customer_purchases AS cp
  ON cp.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(DISTINCT cp.product_id) < (
    SELECT COUNT(*) FROM target_products
)
ORDER BY c.customer_id;
```

If the target set is empty, the comparison could return zero rows or behave unexpectedly because target count is 0. Business logic should validate that the target list is non-empty before running.

## 12. Breakdowns by City, Customer Segment, and Time

Once non-purchasing customers are identified, you can aggregate by city, registration date, marketing channel, or customer segment.

### 12.1. Counting Never-Purchased Customers by City

```sql
SELECT
    c.city,
    COUNT(*) AS never_bought_customers
FROM sales_lab_432.customers AS c
WHERE c.is_active = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM sales_lab_432.orders AS o
      JOIN sales_lab_432.order_items AS oi
        ON oi.order_id = o.order_id
      WHERE o.customer_id = c.customer_id
        AND o.status IN ('paid', 'shipped', 'completed')
  )
GROUP BY c.city
ORDER BY never_bought_customers DESC, c.city;
```

Because each customer appears once in the outer query, `COUNT(*)` accurately counts customers per city.

### 12.2. Share of Non-Purchasing Customers Among Active Customers

```sql
WITH active_customers AS (
    SELECT customer_id, city
    FROM sales_lab_432.customers
    WHERE is_active = TRUE
),
never_bought AS (
    SELECT c.customer_id, c.city
    FROM active_customers AS c
    WHERE NOT EXISTS (
        SELECT 1
        FROM sales_lab_432.orders AS o
        JOIN sales_lab_432.order_items AS oi
          ON oi.order_id = o.order_id
        WHERE o.customer_id = c.customer_id
          AND o.status IN ('paid', 'shipped', 'completed')
    )
)
SELECT
    (SELECT COUNT(*) FROM active_customers) AS active_total,
    (SELECT COUNT(*) FROM never_bought) AS never_bought_total,
    100.0 * (SELECT COUNT(*) FROM never_bought)
      / NULLIF((SELECT COUNT(*) FROM active_customers), 0)
      AS never_bought_percent;
```

`NULLIF(x, 0)` avoids division by zero. When there are zero active customers, the percentage becomes NULL instead of raising a divide-by-zero error.

### 12.3. Customers Without Purchases in the Last 90 Days

Pass the time boundaries from the application:

```sql
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND o.status IN ('paid', 'shipped', 'completed')
      AND o.placed_at >= :from_timestamp
      AND o.placed_at <  :to_timestamp
);
```

For “90 days up to now”, let the application compute the bounds in the business timezone. Avoid scattering `CURRENT_DATE - 90` across queries when multiple systems must agree on the same reporting cutoff.

### 12.4. Time Since Last Purchase

Sometimes a report needs both never-purchased customers and lapsed buyers together. Use `LEFT JOIN` with an aggregate:

```sql
WITH last_purchase AS (
    SELECT
        o.customer_id,
        MAX(o.placed_at) AS last_purchased_at
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status IN ('paid', 'shipped', 'completed')
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    lp.last_purchased_at,
    CASE
        WHEN lp.last_purchased_at IS NULL THEN 'NEVER_BOUGHT'
        WHEN lp.last_purchased_at < :inactive_before THEN 'INACTIVE'
        ELSE 'RECENT'
    END AS purchase_segment
FROM sales_lab_432.customers AS c
LEFT JOIN last_purchase AS lp
  ON lp.customer_id = c.customer_id
ORDER BY c.customer_id;
```

`MAX(placed_at)` gives the most recent purchase timestamp. Customers with no qualifying transactions get NULL and are classified as `NEVER_BOUGHT`.

## 13. Analyzing Unsold Products and Inventory

Catalog reports frequently include inventory levels, list prices, active flags, and product creation dates. These attributes often live in separate tables.

Suppose an `inventory` table exists:

```sql
CREATE TABLE sales_lab_432.inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES sales_lab_432.products(product_id),
    on_hand INTEGER NOT NULL CHECK (on_hand >= 0),
    reserved  INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0)
);
```

### 13.1. Products Never Sold That Still Have Stock

```sql
SELECT
    p.product_id,
    p.product_name,
    i.on_hand,
    i.reserved,
    i.on_hand - i.reserved AS available_quantity
FROM sales_lab_432.products AS p
JOIN sales_lab_432.inventory AS i
  ON i.product_id = p.product_id
WHERE i.on_hand > i.reserved
  AND NOT EXISTS (
      SELECT 1
      FROM sales_lab_432.order_items AS oi
      JOIN sales_lab_432.orders AS o
        ON o.order_id = oi.order_id
      WHERE oi.product_id = p.product_id
        AND o.status IN ('paid', 'shipped', 'completed')
  )
ORDER BY available_quantity DESC, p.product_id;
```

The inventory condition sits in the outer query; `NOT EXISTS` checks valid sales history. If `on_hand` includes damaged or quarantined stock, align the definition of available quantity with actual warehouse rules.

### 13.2. Products Unsold in Period and Still in Stock

Add the time predicates inside the subquery. This identifies stocked products with no valid orders in the period, including products that had sold earlier.

### 13.3. Separating Discontinued Products

If only the active catalog matters, add:

```sql
AND p.is_active = TRUE
```

If auditing the entire catalog including archived products, omit this filter. Filtering `is_active` is a report scope decision, not an inherent part of the anti-join.

## 14. Counting Unsold Products by Category

```sql
SELECT
    p.category,
    COUNT(*) AS unsold_product_count
FROM sales_lab_432.products AS p
WHERE p.is_active = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM sales_lab_432.order_items AS oi
      JOIN sales_lab_432.orders AS o
        ON o.order_id = oi.order_id
      WHERE oi.product_id = p.product_id
        AND o.status IN ('paid', 'shipped', 'completed')
  )
GROUP BY p.category
ORDER BY unsold_product_count DESC, p.category;
```

If `category` can be NULL, `GROUP BY` groups NULLs together. You can use `COALESCE(category, 'Uncategorized')` for display, while ensuring grouping does not merge distinct meanings if NULL carries special semantics.

## 15. Finding Customer–Product Pairs with No Transactions

If you truly need every customer–product pair that has never been transacted, generate the `customers × products` pairs and exclude transacted pairs:

```sql
SELECT
    c.customer_id,
    c.full_name,
    p.product_id,
    p.product_name
FROM sales_lab_432.customers AS c
CROSS JOIN sales_lab_432.products AS p
WHERE c.is_active = TRUE
  AND p.is_active = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM sales_lab_432.orders AS o
      JOIN sales_lab_432.order_items AS oi
        ON oi.order_id = o.order_id
      WHERE o.customer_id = c.customer_id
        AND oi.product_id = p.product_id
        AND o.status IN ('paid', 'shipped', 'completed')
  )
ORDER BY c.customer_id, p.product_id;
```

With 100,000 customers and 50,000 products, the theoretical cross join produces 5 billion pairs before filtering. This can be an enormous query. Use it only when the business question genuinely demands an all-pairs matrix, or narrow both sets first.

### 15.1. Targeted Cross-Sell Matrix

In practice, rather than emitting all pairs, pick a campaign target product group and eligible customer segment. Use CTEs to restrict both sets before `CROSS JOIN`:

```sql
WITH target_customers AS (
    SELECT customer_id, full_name
    FROM sales_lab_432.customers
    WHERE is_active = TRUE
),
target_products AS (
    SELECT product_id, product_name
    FROM sales_lab_432.products
    WHERE is_active = TRUE
      AND category = 'Audio'
)
SELECT
    c.customer_id,
    c.full_name,
    p.product_id,
    p.product_name
FROM target_customers AS c
CROSS JOIN target_products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND oi.product_id = p.product_id
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

This yields a targeted cross-sell opportunity list for the Audio category.

## 16. Common Business Logic Mistakes

### 16.1. Forgetting to Filter Order Status

Joining `orders` to `order_items` without filtering `status` counts draft and cancelled orders. Agree explicitly on which statuses count as purchases/sales.

### 16.2. Placing Date Filters in the Wrong Scope

To find customers who did not purchase in a period, date predicates must sit inside `NOT EXISTS`. Placing them in the outer query or in `WHERE` after a `LEFT JOIN` turns an outer join into an inner join or alters semantics.

### 16.3. Using NOT IN on Nullable Subqueries

A single NULL in the subquery makes `NOT IN` yield UNKNOWN. Prefer `NOT EXISTS`, or verify the column is NOT NULL and filter NULLs explicitly.

### 16.4. Counting Joined Rows Instead of Customers or Products

A customer with multiple orders and `order_items` produces multiple joined rows. To count customers, use `NOT EXISTS` on the outer customer table or `COUNT(DISTINCT customer_id)` when aggregating a joined list.

### 16.5. Using DISTINCT to Hide Join Bugs

`DISTINCT` can make results appear deduplicated without fixing faulty logic. Understand one-to-many relationships and use `EXISTS` when only testing presence.

### 16.6. Forgetting Products in Cancelled Orders

A product can exist in `order_items` even though the order was cancelled. If reporting successful sales, filter `status`.

### 16.7. Defining Purchases Using Only Order Headers and Ignoring Line Items

If orders can be empty or imports incomplete, checking only `orders` may count an order with zero items as a purchase. Identify the meaningful event source.

### 16.8. Forgetting Soft Deletes and Active Flags

Inactive customers and archived products may still belong in historical audit reports. Do not blindly filter `is_active` when auditing full history.

### 16.9. Timezone or Date Boundary Errors

Using `BETWEEN` with timestamps and an end date can miss end-of-day rows. Use half-open `[start, end)` intervals and pass timestamps in the business timezone.

### 16.10. Unbounded CROSS JOIN

Generating all `customer × product` pairs scales as the product of both set sizes. Narrow target cohorts and materialize pairs only when genuinely necessary.

### 16.11. Type Mismatches in Join/Filter Columns

Comparing a text ID to a `bigint` or casting columns inside predicates can prevent index usage. Keep types consistent and bind parameters with matching types.

### 16.12. Returns and Refunds

A `completed` order may later be returned or refunded. “Ever purchased” might still be TRUE historically, whereas “net sales” must deduct refunds/returns. Do not overload a single status column when reality requires tracking order status and return status separately.

## 17. Optimizing Anti-Join Queries

Do not optimize merely by rewriting `NOT EXISTS` into `LEFT JOIN` or vice versa. Start with exact semantics, then inspect the execution plan.

### 17.1. Indexes for Finding Orders by Customer

Queries for non-purchasing customers typically evaluate:

- `orders.customer_id = customers.customer_id`
- Order status in the valid list.
- Order timestamp within the period for time-windowed reports.
- `order_items.order_id = orders.order_id`.

Candidate indexes to consider:

```sql
CREATE INDEX idx_orders_customer_status_date
ON sales_lab_432.orders
    (customer_id, status, placed_at, order_id);

CREATE INDEX idx_order_items_order_product
ON sales_lab_432.order_items
    (order_id, product_id);
```

These are starting points for measurement, not mandatory indexes for every system. If product queries usually start from `product_id`, a different index order helps.

### 17.2. Indexes for Finding Products by Order Line

```sql
CREATE INDEX idx_order_items_product_order
ON sales_lab_432.order_items
    (product_id, order_id);
```

This index helps locate order lines by `product_id` and join to orders. Both index orders may be warranted if workloads run both query directions; avoid redundant indexes without measuring benefit.

### 17.3. Partial Indexes in PostgreSQL

If most queries target only valid orders, PostgreSQL can use a partial index:

```sql
CREATE INDEX idx_orders_valid_customer_date
ON sales_lab_432.orders
    (customer_id, placed_at, order_id)
WHERE status IN ('paid', 'shipped', 'completed');
```

Query predicates must match the partial index predicate for the planner to use it. Partial indexes store fewer entries than full indexes, though they still add write overhead and maintenance complexity.

### 17.4. Indexes on Foreign Key Columns

Some DBMSs do not automatically create indexes on child-table foreign key columns. Inspect your schema and workload; indexes on `order_items.order_id`, `order_items.product_id`, and `orders.customer_id` are frequently helpful for joins and anti-joins.

### 17.5. Using EXPLAIN to Inspect Plans

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id, c.full_name
FROM sales_lab_432.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_lab_432.orders AS o
    JOIN sales_lab_432.order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND o.status IN ('paid', 'shipped', 'completed')
);
```

You may see plan nodes such as Nested Loop Anti Join, Hash Anti Join, or equivalents. No single node is mandatory; the optimizer chooses based on row counts, statistics, indexes, and cost.

`EXPLAIN ANALYZE` executes the query for real. Use it carefully on large tables or production, and avoid accidental DML side effects.

### 17.6. Do Not Index Every Filter Column

Indexes carry costs:

- Storage space.
- Slower `INSERT`/`UPDATE`/`DELETE`.
- Maintenance overhead.
- Ignored by the planner when selectivity is low.

Create indexes driven by workload and execution plans, not merely because a column appears in `WHERE`.

## 18. Optimizing Time Ranges and Reporting Queries

### 18.1. Use Sargable Predicates

Good:

```sql
o.placed_at >= :start_time
AND o.placed_at < :end_time
```

Usually less favorable for standard indexes:

```sql
DATE(o.placed_at) = :report_date
```

Applying a function to the column can prevent normal B-tree index range scans. To filter by day, compute timestamp bounds in the application or create an appropriate DBMS expression index.

### 18.2. Do Not Cast Key Columns in Join Conditions

Avoid:

```sql
CAST(o.customer_id AS VARCHAR(30)) = c.customer_code
```

whenever types can be aligned and joined directly. Casting columns can block index usage and cause formatting mismatches.

### 18.3. Use CTEs for Clarity, Without Assuming They Are Always Faster

CTEs help structure queries into clear steps such as active customers, valid purchases, and never-buyers. The DBMS optimizer may inline or materialize CTEs depending on engine, version, and syntax. Use CTEs for readability and verification, then inspect the plan.

### 18.4. Precompute When Reports Become Too Heavy

If a “customers with no purchase in 90 days” report runs frequently over tens of millions of orders, you can maintain a summary table with `last_purchase_at` or a materialized view. However, you must handle order updates, cancellations, refunds, and deletes so the summary never drifts.

Precomputation shifts cost from read time to write/update time; use it only when synchronization and consistency checks are in place.

## 19. Differences Across DBMSs

Anti-join logic is universal, but data types, booleans, date/time handling, and set difference operators vary.

### 19.1. PostgreSQL

- Supports `NOT EXISTS`, `LEFT JOIN ... IS NULL`, `EXCEPT`.
- `BOOLEAN`, `TIMESTAMPTZ`, and partial indexes.
- `EXPLAIN (ANALYZE, BUFFERS)` for profiling.
- Planner includes dedicated anti-join strategies.

### 19.2. MySQL

- Supports `NOT EXISTS` and `LEFT JOIN` anti-joins.
- Booleans are typically represented via `TINYINT`/`BOOLEAN` aliases.
- Choose `DATETIME` or `TIMESTAMP` depending on timezone and semantics requirements.
- `EXPLAIN ANALYZE` is available in supporting versions; check your exact release.
- `EXCEPT` availability depends on version; do not rely on it for broad MySQL compatibility.

### 19.3. SQL Server

- Supports `NOT EXISTS`, `LEFT JOIN` anti-joins, and `EXCEPT`.
- Booleans are typically represented by `BIT`.
- Temporal types include `datetime2`/`datetimeoffset` as needed.
- Provides Actual Execution Plans and IO/time statistics tools.
- Offers filtered indexes conceptually similar to partial indexes, using SQL Server syntax.

### 19.4. Oracle

- Supports `NOT EXISTS`, `LEFT JOIN` anti-joins, and `MINUS`.
- Lacks a native table-column `BOOLEAN` type in the PostgreSQL style; commonly uses `NUMBER`/`CHAR` conventions.
- Uses `DATE`/`TIMESTAMP`/`TIMESTAMP WITH TIME ZONE` as required.
- Execution plans and runtime statistics support cost analysis.
- Pay attention to three-valued SQL NULL semantics.

### 19.5. SQLite

- Supports `NOT EXISTS`, `LEFT JOIN`, and `EXCEPT`.
- No dedicated boolean type; `0`/`1` integers are commonly used.
- Date/time values may be stored as `TEXT`, `REAL`, or `INTEGER` by application convention.
- Verify type affinity to avoid inconsistent timestamp comparisons.

### 19.6. Summary Table

| DBMS | Recommended Anti-Join | Set Difference | Notes |
| --- | --- | --- | --- |
| PostgreSQL | NOT EXISTS | EXCEPT | BOOLEAN, TIMESTAMPTZ, partial index |
| MySQL | NOT EXISTS | Version-dependent | Boolean alias, temporal types, engine-specific indexes |
| SQL Server | NOT EXISTS | EXCEPT | BIT, datetime2/datetimeoffset, filtered index |
| Oracle | NOT EXISTS | MINUS | DATE/TIMESTAMP, Boolean conventions |
| SQLite | NOT EXISTS | EXCEPT | Convention-based date/time storage, Boolean 0/1 |

`NOT EXISTS` is generally the easiest pattern to port across engines. Even so, adapt schema names, timestamp types, booleans, and driver parameter markers.

## 20. JDBC: Safely Passing Predicates and Time Ranges

Applications must never concatenate dates, customer IDs, or product IDs from requests into SQL strings.

### 20.1. PreparedStatement with NOT EXISTS

Java example:

```java
String sql = """
    SELECT c.customer_id, c.full_name
    FROM sales_lab_432.customers AS c
    WHERE NOT EXISTS (
        SELECT 1
        FROM sales_lab_432.orders AS o
        JOIN sales_lab_432.order_items AS oi
          ON oi.order_id = o.order_id
        WHERE o.customer_id = c.customer_id
          AND o.status IN ('paid', 'shipped', 'completed')
          AND o.placed_at >= ?
          AND o.placed_at < ?
    )
    ORDER BY c.customer_id
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setObject(1, periodStart);
    ps.setObject(2, periodEnd);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long customerId = rs.getLong("customer_id");
            String fullName = rs.getString("full_name");
            // Map results.
        }
    }
}
```

Text blocks require Java 15+; on Java 8–14, use string concatenation. Timestamp binding depends on the driver: `OffsetDateTime`, `Timestamp`, or the appropriate `setObject`/`setTimestamp` method.

### 20.2. Binding a Status List

A single `?` placeholder represents **one value**, and does not expand into a list:

```sql
WHERE status IN (?)
```

Binding the string `'paid','shipped','completed'` to one placeholder makes the database treat it as a single literal string rather than three values.

Generate placeholders matching the size of a validated list:

```java
String placeholders = String.join(
    ",",
    Collections.nCopies(statuses.size(), "?")
);

String sql = "SELECT ... WHERE status IN (" + placeholders + ")";
```

Then bind each status via `PreparedStatement`. Never concatenate raw client status values into SQL. If the list is empty, define explicitly whether to return empty or skip the filter; never emit invalid `IN ()`.

### 20.3. Binding Customer/Product IDs

```java
String sql =
    "SELECT p.product_id, p.product_name " +
    "FROM sales_lab_432.products p " +
    "WHERE NOT EXISTS (" +
    "  SELECT 1 FROM sales_lab_432.order_items oi " +
    "  JOIN sales_lab_432.orders o ON o.order_id = oi.order_id " +
    "  WHERE oi.product_id = p.product_id " +
    "    AND o.customer_id = ?" +
    "    AND o.status IN ('paid','shipped','completed')" +
    ")";

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setLong(1, customerId);
}
```

This example finds products a customer has not bought. In production, verify the customer belongs to the current tenant before returning data.

## 21. Security and Access Control in Anti-Join Reports

An anti-join query can accidentally leak sensitive data if it runs across tenants or bypasses access checks.

### 21.1. Always Scope by Tenant

In multi-tenant systems, both the outer query and the subquery must be scoped to the proper tenant per data model. For instance, if `customers` and `orders` both carry `tenant_id`:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.tenant_id = :tenant_id
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      JOIN order_items AS oi ON oi.order_id = o.order_id
      WHERE o.customer_id = c.customer_id
        AND o.tenant_id = c.tenant_id
        AND o.status IN ('paid', 'shipped', 'completed')
  );
```

Foreign key / composite key constraints should ensure orders belong to the customer's tenant. Never trust a client-supplied `tenant_id` alone; obtain tenant from the authenticated identity and enforce server-side authorization.

### 21.2. Do Not Rely on Anti-Join as Authorization

Knowing a customer has not bought a product does not mean the current user is permitted to view that customer's profile or internal pricing. Queries must include proper authorization filters and select only approved columns.

### 21.3. Least-Privilege Table Permissions

Reporting roles need `SELECT` only on approved tables or views. You can expose views containing only columns needed for reporting and grant access on those views. Do not grant broad schema-wide access just to get a dashboard running.

### 21.4. Query Logging and Personal Data

Customer reports may contain emails, cities, and purchase histories. Logs should record masked parameters, execution duration, row counts, and request IDs—not unrestricted personal data.

## 22. Verifying Query Results

An anti-join query must be verified with both positive and negative test cases.

### 22.1. Testing a Purchasing Customer

Customer An (ID 1) has completed orders. The “never purchased” query must not return An.

### 22.2. Testing a Customer with Cancelled Orders

Customer Binh has cancelled order 1002 as well as completed order 1003. The query must classify Binh as having purchased due to the valid order.

If completed order 1003 is removed from the test fixture, Binh must appear as having no valid purchase even though `orders` and `order_items` rows exist for the cancelled order.

### 22.3. Testing a Customer with Only Draft Orders

Khoa has a draft order. The query must classify Khoa as not having purchased under the lab's definition.

### 22.4. Testing Products Appearing Only in Cancelled/Draft Orders

Product 103 appears in cancelled and pending orders; product 108 appears in a draft order. Both must still appear in the list of products with no valid sales.

### 22.5. Testing Products with No Order Lines at All

Product 106 does not appear in `order_items`. It must appear in the unsold list.

### 22.6. Testing Time Boundaries

Create one order right at `start` and another right at `end`:

- The order at `start` belongs to the period.
- The order at `end` does not belong to the period when using `placed_at < end`.

This is a critical check to prevent off-by-one day or month errors.

### 22.7. Reconciling Counts

The count of never-purchased customers plus the count of purchasing customers must equal the total customer count in the filtered scope (e.g., active customers only). If they do not match, re-check joins, statuses, tenant filters, and outer predicates.

## 23. Practice Exercises with Answers

Exercises use the `sales_lab_432` schema and the `paid`/`shipped`/`completed` valid-purchase definition from Section 2.

### Exercise 1 — What Is an Anti-Join?

**Answer:** Finding rows from a left dataset that have no qualifying matching row in a right dataset—for example, customers without valid purchase orders.

### Exercise 2 — Customers Who Never Purchased

**Answer:** Use `NOT EXISTS` on `orders` matching `customer_id`, filtering valid statuses and joining `order_items` if purchasing requires at least one line item.

### Exercise 3 — Products That Never Sold

**Answer:** Scan `products` with `NOT EXISTS` over `order_items` for that product joined to `orders` in valid purchase statuses.

### Exercise 4 — Do Cancelled Orders Count as Purchases?

**Answer:** Not under this lab's convention. `cancelled` is excluded from the valid status list.

### Exercise 5 — Customers with Only Draft Orders

**Answer:** Considered as having no valid purchase because `draft` is not in `paid`/`shipped`/`completed`.

### Exercise 6 — Products in Cancelled Orders

A product appears in `order_items`, yet every associated order is cancelled. Is it considered sold?

**Answer:** No, under the lab's definition; you must join `orders` and filter valid statuses.

### Exercise 7 — What Should NOT EXISTS Select?

**Answer:** Typically `SELECT 1`, because the select list values do not matter; `EXISTS` only tests whether any row exists.

### Exercise 8 — NOT IN and NULL

A `NOT IN` subquery returns `(1, 2, NULL)`. Will customer ID 4 definitely be kept?

**Answer:** No. Comparing against NULL yields UNKNOWN, making the `NOT IN` condition non-TRUE. Prefer `NOT EXISTS` or filter NULLs properly.

### Exercise 9 — LEFT JOIN IS NULL

Which column on the right side should be checked for NULL?

**Answer:** A column guaranteed NOT NULL when matched—ideally the primary key like `order_id` or `order_item_id`; avoid nullable columns like `email`.

### Exercise 10 — ON or WHERE?

In a `LEFT JOIN` anti-join, where should the order status condition go to preserve unmatched customers?

**Answer:** Place it in `ON` when defining which orders count as valid matches; then put `WHERE right_pk IS NULL`. Putting the status filter in `WHERE` discards NULL-extended rows.

### Exercise 11 — Never Purchased vs. Not Purchased in Period

A customer bought last year but not this quarter. Which category do they belong to?

**Answer:** Not “never purchased”; yes to “not purchased this quarter”.

### Exercise 12 — Dormant Customers

What conditions find customers who bought before the period yet not during the period?

**Answer:** `EXISTS` a valid transaction before `start` `AND NOT EXISTS` a valid transaction in `[start, end)`.

### Exercise 13 — Half-Open Date Intervals

Why use `placed_at >= start AND placed_at < end`?

**Answer:** Avoids guessing end-of-day timestamps or missing fractional precision; `end` belongs to the next period, not the current one.

### Exercise 14 — Empty Orders

If a completed order can have zero `order_items`, is checking `orders` alone enough to conclude a purchase occurred?

**Answer:** No, if purchasing requires buying a product; you must check for at least one line item.

### Exercise 15 — Unsold vs. Out of Stock

Can you infer that an unsold product is out of stock?

**Answer:** No. Sales history and inventory are distinct datasets; an `inventory` table is needed.

### Exercise 16 — Has Not Bought a Specific Product

To find customers who have not bought `product_id=102`, what predicate must be added inside `NOT EXISTS`?

**Answer:** `oi.product_id = 102`, alongside `customer_id` correlation and valid order statuses.

### Exercise 17 — Cross-Sell

To find customers who bought product 101 but have not bought 102, which construct do you use?

**Answer:** `EXISTS` for product 101 `AND NOT EXISTS` for product 102.

### Exercise 18 — Has Not Bought Any Product in a Category

**Answer:** `NOT EXISTS` with a subquery joining `orders`, `order_items`, and `products`, filtering both category and valid statuses.

### Exercise 19 — Has Not Bought All Products in a Set

**Answer:** Compare the count of distinct target `product_id`s bought against the size of the target set, or use an equivalent relational division query. Handle the empty target set edge case.

### Exercise 20 — Counting Customers

A customer has 5 orders and 12 `order_items`. If you join directly and run `COUNT(*)`, will they count as 1 customer?

**Answer:** No; joining produces multiple rows. Use `NOT EXISTS` on the outer customer query or `COUNT(DISTINCT customer_id)` if aggregating a joined list.

### Exercise 21 — Active Customers

The report must cover active customers only. Where do you put the filter?

**Answer:** `c.is_active = TRUE` in the outer query. This filters the customer cohort separately from the purchase condition.

### Exercise 22 — Soft-Deleted Products

Should a full-catalog audit automatically filter `is_active=TRUE`?

**Answer:** Not necessarily. If the audit requires archived products as well, keep them; filter active only if the report targets the live storefront catalog.

### Exercise 23 — Customer Indexes

An anti-join looks up orders by `customer_id`, `status`, and `placed_at`. What is a good starting index?

**Answer:** For example `orders(customer_id, status, placed_at, order_id)`, though you must verify against execution plans and workloads.

### Exercise 24 — Product Indexes

Queries frequently look up `order_items` by `product_id` and join to `orders`. Which index can help?

**Answer:** For example `order_items(product_id, order_id)`. If other queries start from `order_id`, an index in the reverse order may also be needed.

### Exercise 25 — Partial Indexes

Can PostgreSQL index only valid orders?

**Answer:** Yes, using a partial index with `WHERE status IN ('paid','shipped','completed')` when the workload fits and the planner can match the predicate.

### Exercise 26 — EXCEPT and MINUS

Which keyword does Oracle use for set difference?

**Answer:** `MINUS`. PostgreSQL and SQL Server use `EXCEPT`; verify version support on other engines.

### Exercise 27 — Nullable Columns

If you use `LEFT JOIN IS NULL` on `email`, how will a customer with a NULL email who has an order be misinterpreted?

**Answer:** They could be misclassified as having no orders because `email` in the joined result is NULL even though a match exists. Check the right-side primary key.

### Exercise 28 — Tenant Scoping

Why must anti-join queries be scoped by tenant?

**Answer:** To avoid inspecting transactions outside the tenant or leaking another tenant's data. Derive tenant from the authenticated identity and apply it consistently to both sides.

### Exercise 29 — Returns and Refunds

A completed order is later refunded. Does it still count as “ever purchased”?

**Answer:** Depends on definition. Transaction history might still count it as purchased; net sales require a separate return/refund model.

### Exercise 30 — Testing Time Boundaries

With `[start, end)`, which period do orders at exact `start` and exact `end` timestamps fall into?

**Answer:** The order at `start` is included; the order at `end` is excluded.

### Exercise 31 — Customer × Product CROSS JOIN

There are 100,000 customers and 50,000 products. What is the theoretical pair count?

**Answer:** 5 billion pairs. Narrow both sets first or avoid materializing a full matrix unless genuinely needed.

### Exercise 32 — NOT EXISTS or LEFT JOIN?

Can you claim `NOT EXISTS` is always faster than `LEFT JOIN IS NULL` on every DBMS?

**Answer:** No. Optimizers can compile both into the same anti-join strategy. Pick the clearest form and inspect the execution plan.

### Exercise 33 — COUNT Ratios

Why use `NULLIF(total_customers, 0)` in ratio calculations?

**Answer:** Prevents divide-by-zero errors when zero customers fall in scope; the ratio evaluates to NULL instead.

### Exercise 34 — Dates and Indexes

Why can `DATE(placed_at) = :day` be less favorable than a range predicate?

**Answer:** Wrapping the column in a function often prevents standard B-tree index range scans. Use half-open start/end timestamps or a matching expression index.

### Exercise 35 — Picking the Right Event Source

If the business considers only paid orders as purchases, how do you adjust the status filter?

**Answer:** Use `o.status = 'paid'` across all queries defining purchases/sales, keeping customer and product queries consistent.

## 24. Pre-Release Report Checklist

1. Have you defined “valid purchase” by exact order statuses?
2. Must an order have at least one order item to count as a purchase?
3. Does the report ask “never” or “not in period”?
4. If time-windowed, do `start`/`end` use the right timezone and a half-open interval?
5. Are cancelled/draft/pending orders properly excluded?
6. Are refund/return rules defined?
7. Are inactive customers and archived products included or excluded per scope?
8. Are you using `NOT EXISTS` or an anti-join with accurate predicates?
9. If using `NOT IN`, are NULLs filtered and semantics verified?
10. If using `LEFT JOIN IS NULL`, are you checking the right-side primary key?
11. Are status and time filters placed correctly inside `ON` or `NOT EXISTS`?
12. Have you avoided duplicate row counting from one-to-many joins?
13. Did you distinguish unsold from out of stock?
14. Are tenant scoping and authorization enforced?
15. Are indexes in place for join keys and frequent filters?
16. Have you inspected `EXPLAIN`/actual plans on representative data?
17. Do tests cover date boundaries and order statuses?
18. Have results been verified using known customers and products?
19. Is personal data protected in outputs and logs?
20. Have DBMS versions and data types been verified when porting dialects?

## 25. Summary

Analyzing customers who have not purchased and unsold products is an **anti-join** problem: take a target population and exclude subjects with qualifying transactions.

`NOT EXISTS` is usually the clearest and safest pattern, especially when the subquery might encounter NULLs. `LEFT JOIN ... IS NULL` works well too when matching conditions stay in `ON` and you test a `NOT NULL` key column. `NOT IN` requires extreme care around NULLs; `EXCEPT`/`MINUS` fits when expressing set differences on supporting DBMSs.

More important than syntax is the business definition: which orders count as purchases, whether line items are required, which time period applies, whether inactive customers or archived products are in scope, and how refunds are treated. “Never purchased” is completely different from “not purchased this quarter”, and “unsold” does not mean “out of stock”.

Once the query logic is right, verify counts on fixture data, check execution plans, and add indexes matching real access patterns. For large CRM or catalog reports, always enforce tenant/authorization boundaries so no out-of-scope customer data is exposed.
