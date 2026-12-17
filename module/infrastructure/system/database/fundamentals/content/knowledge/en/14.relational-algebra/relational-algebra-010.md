# From Verbal Requirements to a Sequence of Operations on Relations

> **Chapter:** Relational Algebra  
> **Module:** `DATABASE_FUNDAMENTALS` — foundations in database management systems, relational/non-relational models, tables, keys, integrity constraints, SQL, transactions, concurrency, indexes, and data operations.  
> **Running Context:** An online store with customers, products, orders, and order items. SQL examples use **PostgreSQL**. Relational algebra here is a **set-based** model; SQL in practice also involves duplicate records, `NULL`, presentation order, and extended operations.

Users rarely ask "please execute selection \(\sigma\), projection \(\pi\), and then join \(\bowtie\)". They say: **"Find customers in Hà Nội who bought a mouse in a confirmed order during October"**, **"Which products have never been sold in a confirmed order?"**, or **"Which customers bought all products in the accessory category?"**.

To translate those sentences into accurate queries, we must determine **the output dataset to return**, **conditions on each entity**, **join paths**, and **the semantics of words like "has", "has not", "both", and "all"**. Relational algebra provides a sufficiently rigorous mathematical language to describe the steps before picking SQL syntax.

The goal is not to write the longest possible expression, but to **build a clear sequence of operations that can be verified on sample data and translated into SQL without altering the requirement**.

## 1. Learning Objectives

After this lesson, you can:

1. Identify the **result grain**, participating entities, conditions, and quantifiers in a natural-language requirement.
2. Use basic relational algebra operators: **selection** \(\sigma\), **projection** \(\pi\), **rename** \(\rho\), **Cartesian product** \(\times\), **join** \(\bowtie\), **union** \(\cup\), **intersection** \(\cap\), and **difference** \(-\).
3. Express "has at least one" with join/semijoin or `EXISTS`; "has none" with set difference or `NOT EXISTS`.
4. Express **"for all"** requirements via relational division or the "no missing required element exists" method.
5. Break a complex question into **intermediate relations** and explain the purpose of each step.
6. Translate expressions into PostgreSQL with `JOIN`, `WHERE`, `SELECT DISTINCT`, `UNION`, `INTERSECT`, `EXCEPT`, and `CTE`s.
7. Distinguish **set semantics of relational algebra** from **bag semantics** and **three-valued logic** in SQL.
8. Recognize constructs outside classical relational algebra: `GROUP BY`, aggregation, sorting, `LIMIT`, pagination, and recursive queries.
9. Test against boundary cases: zero rows, duplicate data, multiple one-to-many relationships, empty required sets, and `NULL` values.

## 2. First Step: Understanding Relations and Result Grain

In the relational model, a **relation** is a set of tuples sharing the same attribute schema. From an application view, it usually corresponds to a **logical table**; one row is a tuple, and one column is an attribute.

For instance, denote:

- \(C(\text{customer\_id},\text{customer\_code},\text{full\_name},\text{city})\): customers relation.
- \(O(\text{order\_id},\text{customer\_id},\text{status},\text{ordered\_at})\): orders relation.
- \(I(\text{order\_id},\text{line\_no},\text{product\_id},\text{quantity},\text{unit\_price\_vnd})\): order items.
- \(P(\text{product\_id},\text{sku},\text{category},\text{current\_price\_vnd})\): products.

**Result grain** answers "what does one output row represent?":

| Verbal Requirement | Correct Result Grain |
|---|---|
| "List customers in Hà Nội" | One customer |
| "List Lan's confirmed orders" | One order |
| "List each line item of order O100" | One order item |
| "List products appearing in confirmed orders" | One **distinct product**, if occurrence counts are not needed |
| "Total quantity of mice sold per month" | One month (and optionally one SKU) |
| "Customers who bought all accessories" | One customer satisfying the "all" condition |

Without locking down the result grain upfront, a query can easily return **one row per order item** when the user only wants **one row per customer**. This is a query logic error, not necessarily a key or `JOIN` design bug.

### 2.1. Stating Conditions with Clear Scope

Consider "Customers who bought a mouse in October":

- **Output entity:** customer.
- **Intermediate entities:** order, order item, product.
- **Time condition:** October of which year? This lesson uses **October 2026** by order date.
- **What does "bought" mean?** Assume only orders with `status='confirmed'` count, excluding `pending` or `cancelled`.
- **How is "mouse" identified?** Assume product SKU `sku='P102'`, avoiding free-text name searches.
- **One customer buys a mouse in three orders:** return one customer or three rows? Here return **one customer**.

Clarifying these conditions before typing SQL prevents errors far better than endlessly appending `WHERE` clauses to an overgrown query.

## 3. Running Sample Dataset

So that all examples can be verified, run the schema and data below once in an **empty practice database**. IDs are supplied explicitly for easy alignment with notation and result tables; real systems may use `IDENTITY` or `UUID`.

### 3.1. PostgreSQL Schema

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL
        CHECK (category IN ('electronics', 'accessory', 'book')),
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('confirmed', 'pending', 'cancelled')),
    ordered_at DATE NOT NULL
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

`PRIMARY KEY` identifies rows; `FOREIGN KEY` defines valid join paths. `orders.customer_id` is not `UNIQUE` because one customer can place multiple orders. One order has multiple lines; each line points to one product. Thus the Order–Product relationship is N:M **via `order_items`**.

### 3.2. Load Illustrative Data

```sql
INSERT INTO customers
    (customer_id, customer_code, full_name, city)
VALUES
    (1, 'C001', 'Lan',  'Hà Nội'),
    (2, 'C002', 'Minh', 'Đà Nẵng'),
    (3, 'C003', 'Hoa',  'Hà Nội'),
    (4, 'C004', 'Bình', 'Hồ Chí Minh'),
    (5, 'C005', 'An',   'Huế');

INSERT INTO products
    (product_id, sku, product_name, category, current_price_vnd)
VALUES
    (10, 'P101', 'Laptop',   'electronics', 20000000),
    (11, 'P102', 'Chuột',    'accessory',     250000),
    (12, 'P103', 'Bàn phím', 'accessory',     650000),
    (13, 'P104', 'Sách SQL', 'book',          120000),
    (14, 'P105', 'SSD',      'electronics',  1800000),
    (15, 'P106', 'Màn hình', 'electronics',  3500000);

INSERT INTO orders
    (order_id, customer_id, status, ordered_at)
VALUES
    (100, 1, 'confirmed', DATE '2026-10-01'),
    (101, 1, 'cancelled', DATE '2026-10-12'),
    (102, 2, 'confirmed', DATE '2026-10-06'),
    (103, 3, 'pending',   DATE '2026-10-07'),
    (104, 2, 'confirmed', DATE '2026-11-03'),
    (105, 4, 'confirmed', DATE '2026-10-15');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES
    (100, 1, 10, 1, 20000000),
    (100, 2, 11, 2,   250000),
    (101, 1, 13, 1,   120000),
    (102, 1, 11, 1,   250000),
    (102, 2, 12, 1,   650000),
    (103, 1, 12, 1,   650000),
    (104, 1, 14, 1,  1800000),
    (105, 1, 13, 2,   120000);
```

Data summary table (not an extra real table):

| Order | Customer | Status | Date | Products in Lines |
|---|---|---|---|---|
| 100 | Lan | confirmed | 01/10/2026 | P101, P102 |
| 101 | Lan | cancelled | 12/10/2026 | P104 |
| 102 | Minh | confirmed | 06/10/2026 | P102, P103 |
| 103 | Hoa | pending | 07/10/2026 | P103 |
| 104 | Minh | confirmed | 03/11/2026 | P105 |
| 105 | Bình | confirmed | 15/10/2026 | P104 |

**An has no orders yet.** **Monitor P106 has not appeared in any order line yet.** Both cases were intentionally included to test "does not exist" queries.

### 3.3. Join Path Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"

    CUSTOMERS {
        bigint customer_id PK
        text customer_code UK
        text full_name
        text city
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
        date ordered_at
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        text category
    }
```

When working in relational algebra, keep this diagram nearby: it shows that getting from customer to product requires traversing two links: **Orders** and **OrderItems**.

## 4. Foundational Operators: Recognizing Natural-Language Clues

In the expressions, \(R\) and \(S\) are relations, \(\theta\) is a condition, and \(A,B\) are attribute names.

| Operator | Notation | Meaning | Verbal Clues |
|---|---|---|---|
| Selection | \(\sigma_{\theta}(R)\) | Keeps rows satisfying condition | "in Hà Nội", "confirmed", "price above…" |
| Projection | \(\pi_{A,B}(R)\) | Keeps only requested attributes under set semantics | "get code and name", "list distinct codes" |
| Rename | \(\rho_{X}(R)\) | Renames relation/attributes to distinguish | "two different roles of the same table" |
| Cartesian product | \(R \times S\) | Pairs every tuple of R with every tuple of S | Framework for building joins, usually filtered afterward |
| Conditional join | \(R\bowtie_{\theta} S\) | Keeps row pairs matching link condition | "customer's orders", "products in order" |
| Union | \(R \cup S\) | Elements belonging to at least one set | "A **or** B" |
| Intersection | \(R \cap S\) | Elements belonging to both sets | "A **and** B", when comparing two compatible sets |
| Difference | \(R - S\) | Elements in R but not in S | "in this list but not…" |
| Division | \(R \div S\) | Finds entities linked to **every** element of S | "bought **all** accessories" |

**Classical relational algebra uses sets**: a tuple appears at most once; row position carries no meaning. In SQL, ordinary `SELECT` **retains duplicate rows**, and results have no guaranteed order without `ORDER BY`. Account for this difference when translating expressions.

### 4.1. Selection \(\sigma\)

Example:

\[
C_{\mathrm{HN}}=\sigma_{\text{city}='Hà Nội'}(C)
\]

It returns **customer tuples** with `city='Hà Nội'`, keeping **all customer attributes**. On the sample data, these are Lan and Hoa.

SQL:

```sql
SELECT customer_id, customer_code, full_name, city
FROM customers
WHERE city = 'Hà Nội';
```

Selection **filters rows**, not columns.

### 4.2. Projection \(\pi\)

\[
C_{\mathrm{names}}=\pi_{\text{customer\_code},\text{full\_name}}(C)
\]

It keeps two customer attributes. If source rows share the same pair of values, **set-based relational algebra keeps only one tuple**.

SQL matching set semantics closely:

```sql
SELECT DISTINCT customer_code, full_name
FROM customers;
```

`SELECT` without `DISTINCT` can return duplicates, especially after joining across a 1:N relationship. When an SQL query retrieves a unique primary key column, `DISTINCT` is sometimes redundant, yet do not overlook the issue when the **result grain** is one customer while a join emits multiple rows for that customer.

### 4.3. Rename \(\rho\)

\(\rho_{X}(R)\) can assign a new name to an intermediate result or distinguish two copies of the same relation.

In SQL:

```sql
SELECT c.customer_code
FROM customers AS c;
```

`AS c` is a **relation alias**. For self-joins, renaming becomes expressively mandatory: two copies of a table must be distinguished by two different aliases.

### 4.4. Join \(\bowtie\)

To join orders with customers, the condition is `O.customer_id = C.customer_id`:

\[
C\bowtie_{C.customer\_id=O.customer\_id}O
\]

SQL:

```sql
SELECT
    c.customer_code,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

This join can generate **multiple tuples for one customer** if the customer has multiple orders. It does not duplicate the customer row in the source table; only the **intermediate result** has one tuple per matching pair.

Avoid `NATURAL JOIN` in academic or application examples when unintended matching column names exist: it may join on all identically named attributes and alter behavior when schemas add columns. Write explicit `ON` conditions.

## 5. Process for Turning Natural Language into a Sequence of Operations

A reusable process for most foundational requirements:

1. **Identify the output:** need one customer, one order, one product, or a grouped metric? Which columns to display?
2. **List the relations:** need \(C\), \(O\), \(I\), \(P\) or just one table?
3. **Separate local conditions:** city involves only \(C\); status/date involves only \(O\); SKU/category involves only \(P\).
4. **Identify join paths:** based on FKs, e.g., \(C\to O\to I\to P\).
5. **Identify quantifiers and set logic:** "has at least one" → exists; "has none" → difference/negated existence; "both A and B" → intersection; "all" → division or checking no missing element.
6. **Name intermediate relations:** e.g., \(C_{\mathrm{HN}}\), \(O_{\mathrm{confirmed}}\), \(P_{\mathrm{mouse}}\).
7. **Join/filter according to result grain**, then project required attributes; consider duplicate semantics.
8. **Translate to SQL** with clear conditions and aliases.
9. **Test on sample data and boundary cases**, not just data matching intuition.
10. **Optimize after correctness**, ensuring transformations preserve the result set or required multiset semantics.

### Template from Words to Expression

```text
REQUIREMENT:
"List code and name of customers in Hà Nội
 who have a confirmed order in Oct 2026 containing mouse P102."

Output       : Customer, code + name, no duplicates
Relations    : C, O, I, P
C condition  : city = 'Hà Nội'
O condition  : status = 'confirmed'
               ordered_at >= 2026-10-01
               ordered_at <  2026-11-01
P condition  : sku = 'P102'
Join path    : C.customer_id = O.customer_id
               O.order_id = I.order_id
               I.product_id = P.product_id
Quantifier   : exists at least one order line satisfying conditions
Result       : project customer_code, full_name
```

This is a "query blueprint". The same design can be implemented with `JOIN + DISTINCT` or `EXISTS` and still return the same **customer set** if conditions are written accurately.

## 6. Example A — One Table: "Customers in Hà Nội"

**Requirement:** "List code and name of customers in Hà Nội."

### Step 1: Select Rows

\[
R_1=\sigma_{\text{city}='Hà Nội'}(C)
\]

### Step 2: Project Attributes

\[
R_2=\pi_{\text{customer\_code},\text{full\_name}}(R_1)
\]

Combined:

\[
\pi_{\text{customer\_code},\text{full\_name}}
\left(\sigma_{\text{city}='Hà Nội'}(C)\right)
\]

SQL:

```sql
SELECT customer_code, full_name
FROM customers
WHERE city = 'Hà Nội'
ORDER BY customer_code;
```

Result: **C001 – Lan**, **C003 – Hoa**.

In the example, `customer_code` is `UNIQUE`, so projecting those two columns causes no duplicates on its own; `ORDER BY` is solely for display. **Sorting is not an operation of classical relational algebra.**

## 7. Example B — Two Tables: "Confirmed Orders of Customer Lan"

**Requirement:** "List order ID and order date for Lan, counting only confirmed orders."

### 7.1. Define Intermediate Relations

\[
C_{\mathrm{Lan}}=\sigma_{\text{customer\_code}='C001'}(C)
\]

\[
O_{\mathrm{ok}}=\sigma_{\text{status}='confirmed'}(O)
\]

\[
J=C_{\mathrm{Lan}}
  \bowtie_{C.customer\_id=O.customer\_id}
  O_{\mathrm{ok}}
\]

\[
R=\pi_{\text{order\_id},\text{ordered\_at}}(J)
\]

### 7.2. Translate to SQL

```sql
SELECT o.order_id, o.ordered_at
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_code = 'C001'
  AND o.status = 'confirmed'
ORDER BY o.order_id;
```

Result: **100 – 2026-10-01**. Order **101** also belongs to Lan, yet is `cancelled` and therefore excluded.

### 7.3. Where Do Conditions Go?

With an **inner join**, filtering a condition belonging solely to orders before joining is generally equivalent to filtering after joining, provided expression semantics remain unchanged:

\[
C\bowtie\sigma_{\text{status}='confirmed'}(O)
\]

and

\[
\sigma_{\text{status}='confirmed'}(C\bowtie O)
\]

can return equivalent results under the same join condition and compatible schema.

However, with an **outer join**, moving a condition from `ON` to `WHERE` can **exclude customers without orders**, turning a "keep all customers" goal into a different result. The optimization section explains this boundary clearly.

## 8. Example C — Four Tables: "Hà Nội Customers Buying a Mouse in October"

This example translates **one natural-language sentence** into **a multi-relation operation sequence**.

### 8.1. Filter Each Set by Local Conditions

\[
C_{\mathrm{HN}}=\sigma_{\text{city}='Hà Nội'}(C)
\]

\[
O_{\mathrm{Oct}}=
\sigma_{\text{status}='confirmed'
\land\text{ordered\_at}\geq '2026\text{-}10\text{-}01'
\land\text{ordered\_at}<'2026\text{-}11\text{-}01'}(O)
\]

\[
P_{\mathrm{mouse}}=\sigma_{\text{sku}='P102'}(P)
\]

### 8.2. Join Along the Foreign-Key Chain

\[
J_1=C_{\mathrm{HN}}
\bowtie_{C.customer\_id=O.customer\_id}O_{\mathrm{Oct}}
\]

\[
J_2=J_1
\bowtie_{O.order\_id=I.order\_id}I
\]

\[
J_3=J_2
\bowtie_{I.product\_id=P.product\_id}P_{\mathrm{mouse}}
\]

### 8.3. Project to Customer Grain

\[
R=\pi_{\text{customer\_code},\text{full\_name}}(J_3)
\]

If one customer has two confirmed orders containing mice, the join produces two intermediate tuples. **Projection under set semantics** removes duplicate code–name pairs and returns one customer.

### 8.4. Corresponding SQL

```sql
SELECT DISTINCT
    c.customer_code,
    c.full_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS i
    ON i.order_id = o.order_id
JOIN products AS p
    ON p.product_id = i.product_id
WHERE c.city = 'Hà Nội'
  AND o.status = 'confirmed'
  AND o.ordered_at >= DATE '2026-10-01'
  AND o.ordered_at < DATE '2026-11-01'
  AND p.sku = 'P102'
ORDER BY c.customer_code;
```

Result: **C001 – Lan**.

Hoa is also in Hà Nội and has a keyboard line, yet order `103` is `pending` and has no mouse. Minh bought a mouse in a confirmed October order, yet is not in Hà Nội. These **near-miss** cases make useful test data for catching missing filter conditions.

### 8.5. Why Use a Half-Open Date Interval?

The expression:

```sql
o.ordered_at >= DATE '2026-10-01'
AND o.ordered_at < DATE '2026-11-01'
```

covers all of October cleanly. For `TIMESTAMP` columns, writing "from start of period, strictly less than start of next period" also avoids guessing end-of-day precision like `23:59:59.999999`. In practice, determine the **business timezone** before calculating month boundaries on timestamps.

## 9. Using `EXISTS` When Output Is an Entity Set, Not Every Join Pair

When the user says "which customers **have at least one** confirmed order containing a mouse", an existential quantifier structure expresses this directly.

### 9.1. SQL with `EXISTS`

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    JOIN products AS p
        ON p.product_id = i.product_id
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
      AND p.sku = 'P102'
)
ORDER BY c.customer_code;
```

Result: **Lan** and **Minh**.

Key points:

- `EXISTS` asks only whether **at least one matching tuple exists**.
- A customer buying mice across multiple orders still appears **once** because the outer SQL scans one row per customer.
- `DISTINCT` is not needed in the outer query to fix `JOIN`-induced duplicates.
- Algebraically, this is close to a **left semijoin**: keeping \(C\) rows with a matching partner, without bringing right-table columns or multiplicity into the output.

### 9.2. Equivalent Set Representation

Set of customer IDs who bought a mouse:

\[
B=\pi_{\text{customer\_id}}
\left(
  \sigma_{\text{status}='confirmed'\land\text{sku}='P102'}
  (O\bowtie I\bowtie P)
\right)
\]

In the expression above, the \(\bowtie\) operators are understood as **joins on the stated FK keys**; when writing formally for an execution engine, include explicit conditions and aliases to avoid column ambiguity.

Then:

\[
R=\pi_{\text{customer\_code},\text{full\_name}}
(C\bowtie_{C.customer\_id=B.customer\_id}B)
\]

This expresses "**select customers whose ID belongs to the buyer set**" rather than retaining all purchase lines.

## 10. "Has None": Set Difference and `NOT EXISTS`

**Requirement:** "List customers **who have no confirmed orders at all**."

Those who should be returned:

- **Hoa:** has a `pending` order, yet no confirmed order.
- **An:** has no orders yet.

Do not read "has no confirmed orders" as "has placed zero orders", as those are two different statements.

### 10.1. Algebra: All Customers Minus Customers with Confirmed Orders

Set of all customer IDs:

\[
A=\pi_{\text{customer\_id}}(C)
\]

Set of customer IDs with confirmed orders:

\[
B=\pi_{\text{customer\_id}}
\left(\sigma_{\text{status}='confirmed'}(O)\right)
\]

Target customer IDs:

\[
M=A-B
\]

Finally join \(M\) back to \(C\) and project code/name:

\[
R=\pi_{\text{customer\_code},\text{full\_name}}
(C\bowtie_{C.customer\_id=M.customer\_id}M)
\]

**Compatibility note:** Both \(A\) and \(B\) are **single-column `customer_id` relations** sharing the same domain. One cannot apply set difference directly between full table \(C\) and full table \(O\), because their schemas differ.

### 10.2. SQL with `NOT EXISTS`

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_code;
```

Result: **C003 – Hoa**, **C005 – An**.

### 10.3. SQL with `EXCEPT`

```sql
WITH missing_ids AS (
    SELECT customer_id
    FROM customers

    EXCEPT

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
)
SELECT c.customer_code, c.full_name
FROM customers AS c
JOIN missing_ids AS m
    ON m.customer_id = c.customer_id
ORDER BY c.customer_code;
```

PostgreSQL's `EXCEPT` (without `ALL`) returns **distinct results**, close to set difference. The result remains Hoa and An.

### 10.4. Do Not Substitute a "Not Equal to Confirmed" Condition

The query below **does not** solve the requirement correctly:

```sql
-- Logic BUG: "having one unconfirmed order"
-- does not mean "having no confirmed orders at all".
SELECT DISTINCT c.customer_code
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status <> 'confirmed';
```

Lan has a `cancelled` order yet **also has a confirmed order**, so Lan **does not** belong to "customers who never had a confirmed order". The buggy SQL includes Lan. The phrase "**has none at all**" must be expressed as **negated existence**, not finding one row with a different status.

## 11. "Or", "Both", and "But Not": Union, Intersection, Difference

Set operations fit when **two query branches produce the same kind of object**, such as **two sets of `customer_id`**.

### 11.1. Union \(\cup\): "In Hà Nội or Has a Confirmed Order in October"

Let:

\[
A=\pi_{\text{customer\_id}}
\left(\sigma_{\text{city}='Hà Nội'}(C)\right)
\]

\[
B=\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'
\land\text{ordered\_at}\geq '2026\text{-}10\text{-}01'
\land\text{ordered\_at}<'2026\text{-}11\text{-}01'}(O)
\right)
\]

Resulting IDs are \(A\cup B\). SQL:

```sql
WITH chosen_ids AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'

    UNION

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
      AND ordered_at >= DATE '2026-10-01'
      AND ordered_at < DATE '2026-11-01'
)
SELECT c.customer_code, c.full_name
FROM chosen_ids AS ids
JOIN customers AS c
    ON c.customer_id = ids.customer_id
ORDER BY c.customer_code;
```

Result: **Lan, Minh, Hoa, Bình**. An is not in Hà Nội and has no confirmed order yet.

`UNION` deduplicates; `UNION ALL` preserves SQL multiplicity. When the goal is a set of **distinct** customers, `UNION` aligns better with set algebra.

### 11.2. Intersection \(\cap\): "Both in Hà Nội and Has a Confirmed Order in October"

```sql
WITH chosen_ids AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'

    INTERSECT

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
      AND ordered_at >= DATE '2026-10-01'
      AND ordered_at < DATE '2026-11-01'
)
SELECT c.customer_code, c.full_name
FROM chosen_ids AS ids
JOIN customers AS c
    ON c.customer_id = ids.customer_id;
```

Result: **Lan**. Hoa is in Hà Nội yet only has a pending order; Minh has a confirmed October order yet is in Đà Nẵng.

### 11.3. Difference \(-\): "In Hà Nội Yet Has No Confirmed Orders"

```sql
WITH chosen_ids AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'

    EXCEPT

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
)
SELECT c.customer_code, c.full_name
FROM chosen_ids AS ids
JOIN customers AS c
    ON c.customer_id = ids.customer_id;
```

Result: **Hoa**.

### 11.4. Two Meanings of the Word "And" Are Not Identical

- "Customers **in Hà Nội and** having confirmed orders": can use **intersection** over two customer sets.
- "Customers who bought **a mouse and a keyboard**": requires the **same customer to have two purchase events/links**, and must not be written `p.sku = 'P102' AND p.sku = 'P103'` on **one product row** (because a single row cannot hold two different SKUs simultaneously).

To express "bought both mouse and keyboard", build **two separate buyer sets** and take their intersection.

## 12. "Both Products": Two Buyer Sets and Intersection

**Requirement:** "Which customers bought both mouse P102 and keyboard P103 in confirmed orders?" The two products may be bought in **different orders**, not necessarily the same order.

### 12.1. Algebra

\[
B_{\mathrm{mouse}}=
\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'\land\text{sku}='P102'}
(O\bowtie I\bowtie P)
\right)
\]

\[
B_{\mathrm{keyboard}}=
\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'\land\text{sku}='P103'}
(O\bowtie I\bowtie P)
\right)
\]

\[
B_{\mathrm{both}}=
B_{\mathrm{mouse}}\cap B_{\mathrm{keyboard}}
\]

### 12.2. SQL with `INTERSECT`

```sql
WITH bought_both AS (
    SELECT o.customer_id
    FROM orders AS o
    JOIN order_items AS i ON i.order_id = o.order_id
    JOIN products AS p ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND p.sku = 'P102'

    INTERSECT

    SELECT o.customer_id
    FROM orders AS o
    JOIN order_items AS i ON i.order_id = o.order_id
    JOIN products AS p ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND p.sku = 'P103'
)
SELECT c.customer_code, c.full_name
FROM bought_both AS b
JOIN customers AS c ON c.customer_id = b.customer_id;
```

Result: **Minh**.

Lan only bought P102 in a confirmed order; Hoa has P103 in a pending order, which does not count. Because both branches return **one `customer_id` column**, `INTERSECT` is a valid operation.

### 12.3. What If the Requirement Is "in the Same Order"?

Then the **quantifier grain changes**: one must prove there exists **one Order** containing both P102 and P103, rather than merely proving **one Customer** has two separate orders.

One approach is finding `order_id`s containing both products, and then joining back to customers. Picking the exact grain for the intersection decides the result when the same customer buys the two products in different orders.

## 13. "Never Sold": Anti-Join and Unseen Products

**Requirement:** "Which products do not appear in **any confirmed order**?"

### 13.1. Algebra

Set of all product IDs:

\[
A=\pi_{\text{product\_id}}(P)
\]

Set of product IDs appearing in confirmed orders:

\[
B=\pi_{\text{product\_id}}
\left(\sigma_{\text{status}='confirmed'}(O\bowtie I)\right)
\]

Target product IDs: \(A-B\).

### 13.2. SQL Using `NOT EXISTS`

```sql
SELECT p.sku, p.product_name
FROM products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS i
    JOIN orders AS o ON o.order_id = i.order_id
    WHERE i.product_id = p.product_id
      AND o.status = 'confirmed'
)
ORDER BY p.sku;
```

Result: **P106 – Màn hình**.

**Explaining the negation:** Product P103 appears in pending order `103`, yet also appears in confirmed order `102`, so it does not belong to "never sold confirmed". A query checking only for a pending row would get it wrong.

### 13.3. Anti-Join Differs from Ordinary `JOIN`

An ordinary join finds **entities with partners**. Anti-join semantically finds **entities without any partner satisfying a condition**. In PostgreSQL, `NOT EXISTS` usually expresses this question clearly without assuming a dedicated anti-join SQL keyword.

`LEFT JOIN ... WHERE right_pk IS NULL` can be used if conditions are right and do not multiply rows, yet `NOT EXISTS` typically avoids mistakes when adding filters on the right table.

## 14. "All": From Words to Universal Quantification

**Requirement:** "Which customers bought **all products in the accessory category** in confirmed orders?"

This question is harder than "bought an accessory". It means:

\[
\forall p \in \text{Accessories},\quad
\text{PurchasedConfirmed}(c,p)
\]

That is, **for every accessory product**, the customer must have at least one line in a confirmed order containing that product.

In the sample data, the `accessory` category has:

- P102 — Chuột
- P103 — Bàn phím

Minh bought both in confirmed order `102`. Lan bought only a mouse; Hoa has a keyboard in a pending order; Bình bought only a book; An bought nothing.

Result: **Minh**.

### 14.1. Expressing with Division \(\div\)

Define the relations:

\[
\mathrm{Required} =
\pi_{\text{product\_id}}
\left(\sigma_{\text{category}='accessory'}(P)\right)
\]

\[
\mathrm{Purchased} =
\pi_{\text{customer\_id},\text{product\_id}}
\left(\sigma_{\text{status}='confirmed'}(O\bowtie I)\right)
\]

Since `Purchased` has two attributes `(customer_id, product_id)` and `Required` has `(product_id)`, we can write:

\[
\mathrm{Qualified} =
\mathrm{Purchased} \div \mathrm{Required}
\]

Reading: "Customer IDs in Purchased with which **every** product ID in Required appears".

**Candidate scope note:** If `Required` is empty, the standard operational definition of division usually returns customer IDs appearing in the projection of the remaining column of `Purchased`, rather than automatically returning **every customer in C**. If the business contract states "when the required set is empty, every customer qualifies", the **full candidate set C** must be brought into the expression explicitly, as in the next subsection.

### 14.2. General Approach: Finding "Missing Pairs"

This reasoning depends less on which division convention is used:

1. Build the set of **all customers**: \(\mathrm{AllC}=\pi_{\text{customer\_id}}(C)\).
2. Build the set of **required** products: \(\mathrm{Required}\).
3. Build the set of **confirmed customer–product pairs**: \(\mathrm{Purchased}\).
4. Build the set of **expected** pairs: \(\mathrm{Expected}=\mathrm{AllC}\times\mathrm{Required}\).
5. Find **missing** pairs: \(\mathrm{Missing}=\mathrm{Expected}-\mathrm{Purchased}\).
6. Exclude customers missing at least one pair:

\[
\mathrm{Qualified} =
\mathrm{AllC}
-
\pi_{\text{customer\_id}}(\mathrm{Missing})
\]

This is how **"all"** turns into **"there exists no missing required element"**. If `Required` is empty, `Expected` is empty, `Missing` is empty, and the result is **all customers**, aligning with universal logic over an empty set. If business rules reject that outcome, explicitly require "the accessory category must contain at least one product".

### 14.3. SQL with Double `NOT EXISTS`

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    -- There must be no missing accessory product...
    SELECT 1
    FROM products AS p
    WHERE p.category = 'accessory'
      AND NOT EXISTS (
          -- ... meaning no confirmed order by this customer
          -- can be found containing the product under check.
          SELECT 1
          FROM orders AS o
          JOIN order_items AS i
              ON i.order_id = o.order_id
          WHERE o.customer_id = c.customer_id
            AND o.status = 'confirmed'
            AND i.product_id = p.product_id
      )
)
ORDER BY c.customer_code;
```

Result: **C002 – Minh**.

Reading from the inside out:

- The inner `NOT EXISTS` is: **customer has not bought accessory product p**.
- The outer `NOT EXISTS` is: **there exists no accessory product that the customer has not bought**.
- Double negation captures the exact meaning of "bought every accessory product".

### 14.4. The `COUNT(DISTINCT)` Trap

Another approach is counting distinct accessory SKUs bought by the customer and comparing against the count of required accessory SKUs. That method is correct **provided the counted set is accurately filtered by category, confirmed status, product ID, and time scope**.

If merely using `COUNT(*)` of order lines and comparing against the number of accessories, a customer buying a mouse **twice** reaches a count of 2 without ever buying a keyboard. **Row count matching requirement count does not prove every item is covered**.

When teaching or verifying correctness, the **no missing item** formulation is usually more transparent.

## 15. Rename and Self-Join: A Relation with Itself

Sometimes a requirement involves two roles belonging to the same relation: "List employees and their direct managers". Suppose an employees table has a self-referencing `manager_id`.

### 15.1. Separate Schema for This Example

```sql
CREATE TEMP TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id)
);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES
    (1, 'Trưởng nhóm', NULL),
    (2, 'Nhân viên A', 1),
    (3, 'Nhân viên B', 1);
```

### 15.2. Rename

Name two copies:

\[
E_{\mathrm{staff}}=\rho_{\mathrm{staff}}(E)
\]

\[
E_{\mathrm{boss}}=\rho_{\mathrm{boss}}(E)
\]

Join on:

\[
E_{\mathrm{staff}}.manager\_id =
E_{\mathrm{boss}}.employee\_id
\]

Project:

\[
\pi_{\mathrm{staff.full\_name},
\mathrm{boss.full\_name}}
\left(
E_{\mathrm{staff}}\bowtie E_{\mathrm{boss}}
\right)
\]

SQL:

```sql
SELECT
    staff.full_name AS employee_name,
    boss.full_name AS manager_name
FROM employees AS staff
JOIN employees AS boss
    ON boss.employee_id = staff.manager_id
ORDER BY staff.employee_id;
```

Result: Nhân viên A → Trưởng nhóm; Nhân viên B → Trưởng nhóm. **Trưởng nhóm** has no manager and thus does not appear in `INNER JOIN`.

To keep employees without a manager too, use `LEFT JOIN` and recognize it as an **outer-join extension**, not a join in classical relational algebra.

## 16. Aggregation Queries: Extensions Outside Classical Relational Algebra

**Requirement:** "How many confirmed orders does each customer have, including customers with zero orders?"

Counts, `SUM`, `AVG`, `GROUP BY`, and window functions do not belong to the basic set operators of classical relational algebra. In **extended relational algebra**, the grouping operator \(\gamma\) is commonly used.

### 16.1. Idea with Grouping \(\gamma\)

First filter orders:

\[
O_{\mathrm{ok}}=\sigma_{\text{status}='confirmed'}(O)
\]

Then count orders per customer:

\[
G=
\gamma_{\text{customer\_id};\,
\operatorname{COUNT}(\text{order\_id})\to n}
(O_{\mathrm{ok}})
\]

However, \(G\) **contains only customers with at least one confirmed order**. To retain customers with 0 orders, combine with \(C\) in a left-preserving manner and replace missing counts with 0 in an appropriate evaluation model.

### 16.2. SQL Returning All Customers

```sql
SELECT
    c.customer_code,
    c.full_name,
    COUNT(o.order_id) FILTER (
        WHERE o.status = 'confirmed'
    ) AS confirmed_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_code, c.full_name
ORDER BY c.customer_code;
```

Result:

| Customer | Confirmed Orders |
|---|---:|
| Lan | 1 |
| Minh | 2 |
| Hoa | 0 |
| Bình | 1 |
| An | 0 |

**Do not use `COUNT(*)` to count orders** after `LEFT JOIN` if customer An should get 0: a customer row is preserved even when no order matches. `COUNT(o.order_id)` skips `NULL` order IDs.

### 16.3. Difference Between Counting Orders and Counting Order Lines

If joining `C → O → I` and then counting `o.order_id`, order 100 having two lines will increment `COUNT(o.order_id)` by **2** for a single order. You must:

- Count `COUNT(DISTINCT o.order_id)` when appropriate for the requirement;
- Or compute the set of confirmed order IDs first, then join into the customer report;
- Or avoid joining the order-items table when line details are not needed.

**Queries are designed around the result grain**, not simply the tables they join.

## 17. Breaking a Large Problem into Named Intermediate Relations

For long requirements, deeply nested algebraic expressions become hard to read. You can break them into intermediate relations and translate them into SQL `WITH ... AS` (CTEs).

**Requirement:** "Customers in Hà Nội who had at least one confirmed October order containing a mouse, yet never had a confirmed order containing a keyboard."

Decomposition:

1. `HanoiCustomers`: customers in Hà Nội.
2. `OctMouseBuyers`: customer IDs who bought a mouse in confirmed October orders.
3. `AnyKeyboardBuyers`: customer IDs who ever bought a keyboard in confirmed orders, unrestricted by month.
4. Result: \(\mathrm{HanoiCustomers}\cap\mathrm{OctMouseBuyers}-\mathrm{AnyKeyboardBuyers}\) over the same `customer_id` attribute.

### 17.1. Set Expression

\[
H=\pi_{\text{customer\_id}}
\left(\sigma_{\text{city}='Hà Nội'}(C)\right)
\]

\[
M=\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'
\land\text{sku}='P102'
\land\text{ordered\_at in Oct 2026}}
(O\bowtie I\bowtie P)
\right)
\]

\[
K=\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'
\land\text{sku}='P103'}
(O\bowtie I\bowtie P)
\right)
\]

\[
R_{\mathrm{id}}=(H\cap M)-K
\]

Result on sample data: **Lan**.

### 17.2. SQL Using Business-Named CTEs

```sql
WITH hanoi_customers AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'
),
oct_mouse_buyers AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    JOIN products AS p
        ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND o.ordered_at >= DATE '2026-10-01'
      AND o.ordered_at < DATE '2026-11-01'
      AND p.sku = 'P102'
),
keyboard_buyers AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    JOIN products AS p
        ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND p.sku = 'P103'
),
qualified_ids AS (
    (
        SELECT customer_id FROM hanoi_customers
        INTERSECT
        SELECT customer_id FROM oct_mouse_buyers
    )
    EXCEPT
    SELECT customer_id FROM keyboard_buyers
)
SELECT c.customer_code, c.full_name
FROM customers AS c
JOIN qualified_ids AS q
    ON q.customer_id = c.customer_id
ORDER BY c.customer_code;
```

CTEs serve here to **separate the problem into named sets**; do not assert that every CTE creates a temporary table or always makes a query faster. PostgreSQL can optimize/inline CTEs depending on version, reference count, and syntax. Read the actual plan if performance matters.

### 17.3. Benefit for Testing

Each branch can be run independently:

- `hanoi_customers` → customer IDs 1, 3.
- `oct_mouse_buyers` → customer IDs 1, 2.
- `keyboard_buyers` → customer ID 2.
- First intersection → 1; minus third set → still 1.

Inspecting each intermediate set catches missing filters or wrong units before examining the final SQL statement.

## 18. From Operation Sequence to Algebraic Tree

A sequence can be drawn as a **tree**: leaves are source relations; nodes are operators; results flow from leaves up to the root.

Example "Hà Nội customers buying a mouse in confirmed October orders":

```mermaid
flowchart TB
    OUT["π customer_code, full_name<br/>Set deduplication"]
    J3["⋈ I.product_id = P.product_id"]
    J2["⋈ O.order_id = I.order_id"]
    J1["⋈ C.customer_id = O.customer_id"]
    CF["σ city = Hà Nội"]
    OF["σ confirmed and Oct 2026"]
    PF["σ sku = P102"]
    C[("Customers")]
    O[("Orders")]
    I[("OrderItems")]
    P[("Products")]

    OUT --> J3
    J3 --> J2
    J3 --> PF
    J2 --> J1
    J2 --> I
    J1 --> CF
    J1 --> OF
    CF --> C
    OF --> O
    PF --> P
```

This tree expresses **logical reasoning order**. It does not guarantee the DBMS executes nodes in that exact physical order, because the **query optimizer** can choose another plan to minimize cost.

### 18.1. SQL Syntactic Order Is Not Physical Processing Order

Logically, an SQL query has clauses `FROM/JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, `DISTINCT`, `ORDER BY`, `LIMIT`, yet the database engine can restructure filtering/joining based on equivalences and statistics.

Thus, "putting `WHERE` at the bottom of the SQL statement" **does not mean** the machine must build a giant full Cartesian product first and filter afterward. PostgreSQL can choose indexes, push filters down, or reorder inner joins.

### 18.2. Pushing Selection Down Near Leaves

A classical equivalence:

\[
\sigma_{a\land b}(R)
=
\sigma_a(\sigma_b(R))
\]

With an inner join, if condition \(a\) references only columns of \(R\), that condition can usually be pushed down before the join:

\[
\sigma_a(R\bowtie S)
=
(\sigma_a R)\bowtie S
\]

That is why the tree filters Hà Nội customers, confirmed orders, and product P102 **before combining them**, making intermediate relations easier to understand and potentially reducing cost.

**This is a conditional equivalence rule, not a blank check to rewrite any SQL query.** Outer joins, `NULL`, aggregates, `LIMIT`, and impure expressions can prevent a transformation from preserving results.

## 19. Distinguishing Relational Algebra from SQL in Real Systems

### 19.1. Relations Are Sets; SQL Is Usually a Multiset

Suppose Lan has two order lines both buying P102. Projection:

\[
\pi_{\text{customer\_id}}(O\bowtie I\bowtie P_{\mathrm{mouse}})
\]

returns Lan's ID **once** under set semantics. SQL:

```sql
SELECT o.customer_id
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
JOIN products AS p ON p.product_id = i.product_id
WHERE p.sku = 'P102';
```

can return Lan **multiple times** if multiple purchase lines exist. `SELECT DISTINCT` or switching to `EXISTS` is needed if the question is "which customers".

`UNION`, `INTERSECT`, and `EXCEPT` in SQL usually **deduplicate by default**; `ALL` variants implement multiset semantics according to each operator's rules.

### 19.2. Classical Relational Algebra Has No `NULL` Like SQL

In two-valued mathematics, a predicate is either true or false. SQL has `NULL` and three-valued logic:

```sql
SELECT
    NULL::INTEGER = 1 AS eq_one,
    NULL::INTEGER IS NULL AS is_missing;
-- eq_one = NULL/UNKNOWN, is_missing = TRUE
```

`WHERE` keeps only rows where the expression evaluates to **TRUE**, dropping both FALSE and UNKNOWN. Consequently, a logical transformation that appears equivalent in two-valued logic may fail equivalence when **`NULL` and SQL operators** are involved.

In the main dataset of this lesson, join key columns are all `NOT NULL`, making examples clearer. With real-world data having optional columns, define a `NULL` policy before translating expressions.

### 19.3. `NOT IN` Has a Trap with `NULL`

```sql
SELECT 5 NOT IN (1, NULL::INTEGER) AS test;
-- Result is NULL/UNKNOWN, not TRUE.
```

If a subquery returns `NULL`, `NOT IN` can produce unexpected results. When expressing "no partner satisfies condition", `NOT EXISTS` is usually clearer, especially when the right-side column can be `NULL`.

### 19.4. Results Have No Natural Order

Relational algebra uses sets and therefore **stores no row order**. SQL may emit rows in an incidental plan/index order, yet nothing guarantees it. To get "the 10 newest orders", write `ORDER BY ordered_at DESC, order_id DESC LIMIT 10`; this is **ordering and top-k** semantics, outside classical relational algebra.

### 19.5. Outer Joins Are Extensions

`INNER JOIN` is close to classical join. `LEFT JOIN` preserves unmatched rows and supplies `NULL` for right-side attributes, making it a **query-language extension**. Thus pushing `WHERE right_col = ...` across a `LEFT JOIN` can cause unmatched rows to be dropped.

For instance, to get "all customers alongside confirmed order count", put the condition in `FILTER` on the count or inside `LEFT JOIN`'s `ON` clause (aligned with the goal), not `o.status='confirmed'` in `WHERE` expecting An to still show up with 0.

## 20. From Algebra to Efficient Queries Without Losing Meaning

Algebra helps identify logically valid transformations. The DBMS decides the **execution plan** based on statistics, indexes, and optimizer capabilities.

### 20.1. Three Important Tips

**Tip 1 — Filter early on a single table:** `category='accessory'` concerns only Products and can be evaluated early in an inner join. Do not carry all products if the query needs only accessories.

**Tip 2 — Keep join keys when projecting early:** if projecting fewer columns to shrink intermediate size, **never drop columns needed for subsequent joins**. For instance, projecting `Orders` down to just `status` before trying to join `OrderItems` on `order_id` loses the required key.

**Tip 3 — Choose existence over row multiplication when only existence matters:** for "customers with at least one order", `EXISTS` or semijoin matches semantics better than `JOIN` producing many rows followed by `DISTINCT`. Still, do not claim `EXISTS` is always faster in every case: inspect the plan.

### 20.2. Never "Optimize" Valid SQL Using Non-Equivalent Transformations

| "Optimization" Attempt | Risk |
|---|---|
| Moving a right-table condition from `ON` to `WHERE` during `LEFT JOIN` | Drops unmatched left rows |
| Removing `DISTINCT` when returning only customer ID after a 1:N JOIN | Returns duplicate records for the same customer |
| Using `LIMIT 20` before necessary filtering | Drops valid rows outside the 20 sampled rows |
| Replacing `NOT EXISTS` with `status <> 'confirmed'` | Changes "has no confirmed at all" into "has one non-confirmed" |
| Using `COUNT(*)` to prove all required SKUs were bought | Buying one SKU repeatedly can still miss another SKU |
| Replacing line-item price formula with current product price | Computes historical data incorrectly |
| Using `NATURAL JOIN` to save typing conditions | Schema changes can silently alter join keys |

### 20.3. Reading PostgreSQL Plans After Achieving Correctness

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT DISTINCT c.customer_id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS i ON i.order_id = o.order_id
JOIN products AS p ON p.product_id = i.product_id
WHERE o.status = 'confirmed'
  AND p.category = 'accessory';
```

`EXPLAIN ANALYZE` **executes** the query to gather actual measurements. On large datasets, consider the environment and cost. When reading output, inspect:

- Estimated rows versus actual rows.
- Whether `Seq Scan` or `Index Scan` suits table size/selectivity.
- Where `status/category` filters run, join nodes, and intermediate row volumes.
- `HashAggregate`/`Unique` cost if deduplication is needed.
- Buffer blocks read/hit and actual timing.

An algebraic plan can be **semantically** right yet still need proper indexes and plans to handle workload. Relational algebra teaches designing **for correctness first**; physical tuning comes next.

## 21. Method for Self-Testing an Operation Sequence

Before trusting a query's output, create test cases that commonly expose bugs:

| Test Case | Bug Easily Exposed |
|---|---|
| One customer has multiple confirmed orders | `JOIN` duplicates customer in output |
| One order has multiple lines for the same product | `COUNT(*)` fails to prove distinct products |
| Customer has only pending/cancelled orders | "No confirmed" differs from "no orders" |
| Customer has zero orders | `INNER JOIN` drops a customer who should appear |
| Product never appeared anywhere | Difference/`NOT EXISTS` must return that product |
| One customer buys mouse and keyboard **in two different orders** | Query wrongly forces "same order" even when requirement did not |
| Month condition spanning different years | Forgetting the year or using wrong date boundaries |
| Empty required product set | Must define "all" logic over the empty set |
| Nullable join key | `NULL`/three-valued logic alters results |
| Two 1:N child tables joined together | Intermediate rows multiply and sums break |

### 21.1. Testing at Each Level

1. **Check source sets:** how many Customers, Orders, Items, Products?
2. **Check local filters:** how many confirmed orders; how many accessory products?
3. **Check each join:** which orders match items, which items match products?
4. **Check result grain:** does one customer appear multiple times before projection?
5. **Check expected result set:** positive, negative, and boundary cases.
6. **Check equivalent SQL:** if both `JOIN + DISTINCT` and `EXISTS` exist, do both return the same **customer set**?
7. **Check performance** only after logic is verified on representative data.

### 21.2. Using `EXCEPT` to Compare Two Result Sets

When comparing two SQL queries returning the same schema, run a two-way set difference check. For instance, if `query_a` and `query_b` both output a single `customer_id` column:

```sql
WITH query_a AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o
    WHERE o.status = 'confirmed'
),
query_b AS (
    SELECT c.customer_id
    FROM customers AS c
    WHERE EXISTS (
        SELECT 1
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.status = 'confirmed'
    )
)
(
    SELECT customer_id FROM query_a
    EXCEPT
    SELECT customer_id FROM query_b
)
UNION ALL
(
    SELECT customer_id FROM query_b
    EXCEPT
    SELECT customer_id FROM query_a
);
```

If zero rows are returned, both queries yield **the same `customer_id` set** on the tested dataset. This **does not prove equivalence across every possible database state**: logical analysis and boundary-case testing remain essential. For queries with multiset significance, two-way `EXCEPT` ignores duplicate counts by default; use `EXCEPT ALL` or suitable multiplicity checks.

## 22. Worked Practice Exercises

### Exercise 1 — Selection or Projection?

"Retrieve code and name of customers with `city='Hà Nội'`." Identify which operation filters rows and which selects columns.

**Answer:** \(\sigma_{\text{city}='Hà Nội'}(C)\) filters rows; \(\pi_{\text{customer\_code},\text{full\_name}}\) selects columns. Full expression:

\[
\pi_{\text{customer\_code},\text{full\_name}}
(\sigma_{\text{city}='Hà Nội'}(C))
\]

### Exercise 2 — Why Is One Table Not Enough?

"List names of customers who bought P102 in a confirmed order." Which relations are needed?

**Answer:** `Customers`, `Orders`, `OrderItems`, and `Products` along path \(C\to O\to I\to P\). Apply `O.status='confirmed'`, `P.sku='P102'`, join via FKs, then project customers.

### Exercise 3 — Why Might `DISTINCT` Be Needed?

Lan bought a mouse in two different confirmed orders. How many times might `SELECT c.full_name` return Lan after JOINing purchase lines?

**Answer:** **Twice** or more depending on matching lines. If the question asks "which customers", `DISTINCT` or `EXISTS` is required to return one customer at the right grain.

### Exercise 4 — Customers Without Confirmed Orders

Write the algebraic expression for customer IDs who have never had a confirmed order.

**Answer:**

\[
\pi_{\text{customer\_id}}(C)
-
\pi_{\text{customer\_id}}
(\sigma_{\text{status}='confirmed'}(O))
\]

On the sample data: Hoa and An.

### Exercise 5 — Products Never Sold in Confirmed Orders

On the sample data, which product qualifies? State the set-difference idea.

**Answer:** P106 – Màn hình. Take the set of all `product_id`s in \(P\), subtract the set of `product_id`s from `OrderItems` joined with `Orders` having `status='confirmed'`.

### Exercise 6 — Union and Intersection

Set A is customers in Hà Nội: {Lan, Hoa}. Set B is customers with confirmed October orders: {Lan, Minh, Bình}. What are A ∪ B and A ∩ B?

**Answer:** \(A\cup B=\{\text{Lan, Hoa, Minh, Bình}\}\); \(A\cap B=\{\text{Lan}\}\). Element listing order does not matter in sets.

### Exercise 7 — "And" Across Two Purchase Clauses

Should "customers who bought P102 and P103" use `p.sku='P102' AND p.sku='P103'` on a single product row?

**Answer:** No. Build two sets of customer IDs for each SKU and take their **intersection**, or use two `EXISTS` clauses / a distinct-aware grouping query.

### Exercise 8 — Buying All Accessories

For accessories {P102, P103}, who bought all of them via confirmed orders? Why can `COUNT(*) = 2` be wrong?

**Answer:** Minh. `COUNT(*)=2` could mean buying P102 **twice** without ever buying P103; one must check every required SKU or use `COUNT(DISTINCT product_id)` after proper filtering.

### Exercise 9 — Time Conditions

On an `ordered_at TIMESTAMP` column, why is `>= '2026-10-01'` and `< '2026-11-01'` usually clearer than `BETWEEN '2026-10-01' AND '2026-10-31'`?

**Answer:** `BETWEEN` with an endpoint at **midnight on Oct 31** excludes almost all of the last day for timestamps. A half-open interval covers the entire month cleanly once the business timezone is chosen.

### Exercise 10 — `EXISTS` or `JOIN`?

When only needing customers with at least one confirmed order, what expressive advantage does `EXISTS` offer?

**Answer:** It directly expresses the existential quantifier **"there exists"**, avoiding multiple result rows per customer caused by multiple orders. Performance should be measured; never assume it is always faster.

### Exercise 11 — Counting Customers Without Orders

With `LEFT JOIN customers → orders`, why not use `COUNT(*)` to count customer An's orders?

**Answer:** `LEFT JOIN` still creates one row with `NULL` for `orders`. Use `COUNT(o.order_id)` or `COUNT(...) FILTER (...)` matching the condition.

### Exercise 12 — Self-Join

Table `employees(employee_id, manager_id)` self-references. Why use two aliases `staff` and `boss`?

**Answer:** Because the same relation plays two **roles** in one join. `staff.manager_id = boss.employee_id` identifies an employee's manager.

### Exercise 13 — Empty Required Set

If no accessory products exist, which customers does `NOT EXISTS (unbought required_product)` return under universal logic?

**Answer:** Under the mathematical convention "every element of the empty set", **all customers** qualify. If business rules want nobody returned, add a condition that the accessory set is **non-empty**. Pure relational division can have a different candidate scope if \(C\) is not explicitly included in the expression.

### Exercise 14 — Error of `status <> 'confirmed'`

Customer Lan has one confirmed order and one cancelled order. Does finding an order with `status <> 'confirmed'` prove Lan "never had a confirmed order"?

**Answer:** No. It only proves **there exists one unconfirmed order**. Negating the existence of confirmed orders requires `NOT EXISTS` or set difference over customer IDs.

### Exercise 15 — Set Equivalence

Two queries A and B return the same customer set, yet A returns one row per customer while B returns Lan three times. Are they equivalent under set semantics? What about under ordinary SQL `SELECT` results?

**Answer:** Under **sets**, they can be equivalent if identical tuples remain after deduplication. Under **SQL multisets**, they differ due to multiplicity; `DISTINCT`, `EXISTS`, or proper grain selection is needed.

### Exercise 16 — Distinguishing Logical Optimization and Physical Plans

Does an algebraic tree showing "filter first, join later" force PostgreSQL to scan/filter each table first before performing the JOIN strictly in node order?

**Answer:** No. The tree describes **logical equivalence**; the optimizer can pick another physical plan, use indexes, reorder inner joins, push predicates, and leverage statistics. Inspect `EXPLAIN ANALYZE` when evaluation is needed.

## 23. Checklist Before Writing and Reviewing a Query

1. **What entity does one result row represent?** Customer, order, line item, product, or summary group?
2. **Which words govern quantification?** "At least one", "none", "both", "only", "all"?
3. **Are all conditions clearly scoped?** Dates, timezones, order status, product category, ID source?
4. **Is the FK path right?** Did you skip an N:M bridge table?
5. **Should any conditions be filtered on a single relation before joining?**
6. **Are inputs to \(\cup,\cap,-\) compatible in attributes and domains?**
7. **When only existence is needed, can `EXISTS` replace row-multiplying JOINs?**
8. **When non-existence is needed, did you use difference/`NOT EXISTS` instead of checking for a "different" record?**
9. **When all elements are needed, did you check every required item and the empty-set case?**
10. **Did you accidentally apply conditions A and B to a single row when two events were required?**
11. **When projecting, does the output need `DISTINCT` for the business grain?**
12. **Could `NULL` alter three-valued logic or `NOT IN`?**
13. **With `LEFT JOIN`, does a `WHERE` condition accidentally drop left rows?**
14. **Did you use `COUNT(child_key)` properly when preserving childless parent rows?**
15. **Did joining two 1:N relations multiply totals?**
16. **Are `ORDER BY`, `LIMIT`, pagination, and aggregates separated from classical relational algebra?**
17. **Did you test against negative data, boundary cases, and expected outcomes?**
18. **Did you optimize only after proving correctness and measuring real cost?**

## 24. Core Takeaways

**Going from verbal requirements to relational algebra is a process of semantic translation**, not swapping nouns for table names. Lock down the **result grain**, trace **join paths**, isolate **local conditions**, recognize **quantifiers**, and build intermediate sets using selection \(\sigma\), projection \(\pi\), join \(\bowtie\), union \(\cup\), intersection \(\cap\), difference \(-\), or division \(\div\) when "all" is required.

With SQL, pay particular attention to:

- **Set-based relational algebra** keeps no duplicate tuples, whereas ordinary SQL `SELECT` can keep duplicates; `DISTINCT` and `EXISTS` must be chosen according to result grain.
- **"Has none"** is negated existence, not "has a row with another value".
- **"All"** can be transformed into "no required element is missing", remembering to handle empty required sets.
- **`NULL`, `OUTER JOIN`, aggregation, `ORDER BY`, and `LIMIT`** are differences or extensions relative to classical relational algebra.
- **Algebraic trees describe logic**, not a promise about the physical order in which the DBMS executes.

In **DATABASE_FUNDAMENTALS**, the ability to translate a business sentence into relational operations bridges **table design, keys and integrity constraints, SQL, normalization, indexes, and query optimization**. Understanding the question accurately is the prerequisite for writing right queries; algebraic transformations and execution metrics then keep queries efficient without distorting data semantics.
