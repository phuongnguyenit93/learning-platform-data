# JOIN, Join Conditions, and Optional Relationship Types

In SQL, data is commonly split across multiple tables so that each table describes one kind of entity or event. When answering a question that spans multiple tables, we use **JOIN** to combine rows according to a relationship condition. The query describes the result to obtain; the database management system decides how to find and pair those rows.

Understanding JOIN is not just memorizing `INNER JOIN` or `LEFT JOIN` syntax. Before writing a query, you need to understand which keys link the two tables, whether the relationship is one-to-one, one-to-many, or many-to-many, whether a row can lack a matching row, and what happens when join values are NULL.

This article progresses from the relational model between tables to the `ON` condition, join types, filter placement, common query patterns, reading results, and verifying query correctness.

## 1. Why Do We Need JOIN?

Suppose a sales system stores customers and orders in two separate tables:

**Customer**

| customer_id | full_name |
|---:|---|
| 101 | Nguyen An |
| 102 | Tran Binh |
| 103 | Le Chi |

**Orders**

| order_id | customer_id | total_amount | status |
|---:|---:|---:|---|
| 5001 | 101 | 250000 | PAID |
| 5002 | 101 | 400000 | PENDING |
| 5003 | 102 | 800000 | PAID |
| 5004 | 999 | 120000 | PAID |

If we need to view the customer name alongside the order ID and amount, we must combine the two tables. `Orders.customer_id` acts as a foreign key referencing `Customer.customer_id`.

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.total_amount
FROM Customer AS c
JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

Result:

| customer_id | full_name | order_id | total_amount |
|---:|---|---:|---:|
| 101 | Nguyen An | 5001 | 250000 |
| 101 | Nguyen An | 5002 | 400000 |
| 102 | Tran Binh | 5003 | 800000 |

Order 5004 does not appear because there is no customer 999 in `Customer` and the query uses `INNER JOIN`. Customer 103 also does not appear because they have no matching orders. Row 5004 is intentionally included in the example to illustrate orphan data; if a foreign key is declared and enforced in the database, this row would be rejected on write.

~~~mermaid
flowchart LR
    C["Customer"] -->|"customer_id"| J["JOIN by condition"]
    O["Orders"] -->|"customer_id"| J
    J --> R["Matching row pairs"]
~~~

`JOIN` is an operation that combines data according to a condition. That condition typically compares a primary key with a foreign key, though it can also be a condition across multiple columns, a value range, or another expression.

## 2. Relational Model Before Writing JOIN

Correct joins depend on understanding the data structure and cardinality between tables.

### 2.1. One-to-One

A row in table A relates to at most one row in table B and vice versa. For example, each user account has at most one extended profile. This relationship is typically guaranteed by placing a `UNIQUE` constraint on the foreign key or sharing the primary key.

~~~sql
SELECT u.user_id, u.username, p.display_name
FROM Users AS u
JOIN UserProfile AS p
    ON p.user_id = u.user_id;
~~~

If the relationship is truly one-to-one, each user matches at most one profile. However, `JOIN` syntax does not enforce that itself; data constraints are what enforce uniqueness.

### 2.2. One-to-Many

A row in a parent table can relate to multiple rows in a child table. For example, one customer has many orders:

~~~mermaid
flowchart TD
    C["Customer 101"] --> O1["Order 5001"]
    C --> O2["Order 5002"]
    C --> O3["Order 5005"]
~~~

When joining, customer information is repeated on each matching order row. This is the natural result of a one-to-many relationship, not a duplicate-data bug.

### 2.3. Many-to-Many

A row in A can relate to multiple rows in B, while a row in B can also relate to multiple rows in A. For example, students enroll in many courses and each course has many students.

This relationship is usually represented using a junction table:

**Student**

| student_id | student_name |
|---:|---|
| 1 | An |
| 2 | Binh |

**Course**

| course_id | course_name |
|---:|---|
| 10 | Databases |
| 20 | Programming |

**Enrollment**

| student_id | course_id | enrolled_at |
|---:|---:|---|
| 1 | 10 | 2026-09-01 |
| 1 | 20 | 2026-09-02 |
| 2 | 10 | 2026-09-01 |

We join through `Enrollment`:

~~~sql
SELECT
    s.student_name,
    c.course_name,
    e.enrolled_at
FROM Student AS s
JOIN Enrollment AS e
    ON e.student_id = s.student_id
JOIN Course AS c
    ON c.course_id = e.course_id;
~~~

A junction table can store additional attributes of the relationship itself, such as enrollment time, grade, or status. Typically, the pair `(student_id, course_id)` is defined as a primary key or unique key if each student enrolls at most once per course.

### 2.4. Cardinality Determines Result Shape

Before joining, determine how many right-side rows each left-side row can match:

| Relationship | Typical Matching Row Count | Impact on Result |
|---|---|---|
| One-to-one | 0 or 1 | Each left row produces at most one pair |
| One-to-many | 0 to many | Left row can repeat according to the number of right rows |
| Many-to-many | 0 to many on both sides | Can produce many combined pairings |

Without understanding cardinality, a query can multiply row counts unexpectedly, distorting total amounts, quantities, or reports.

## 3. Join Condition: ON

`ON` describes the condition for two rows to be considered matching. The most common condition compares a foreign key with the referenced key:

~~~sql
SELECT ...
FROM Orders AS o
JOIN Customer AS c
    ON o.customer_id = c.customer_id;
~~~

### 3.1. Joining on a Single Attribute

When two tables relate via a single key, the condition usually contains just one equality comparison. Check that both sides have the same meaning and compatible data types. Do not join columns just because they share the same name; confirm they represent the same identifier.

### 3.2. Joining on Multiple Attributes

Some relationships use composite keys. For example, a price table by product and region might have key `(product_id, region_id)`:

~~~sql
SELECT p.product_id, p.name, pr.price
FROM Product AS p
JOIN ProductRegionPrice AS pr
    ON pr.product_id = p.product_id
   AND pr.region_id = 'VN-SOUTH';
~~~

When a relationship truly depends on two attributes, include all required conditions in `ON`. Omitting part of the key can mismatch rows and create a large combinatorial product.

### 3.3. Joining with Non-Equality Conditions

`JOIN` can also use range or inequality conditions. For example, matching transactions with a fee-band table:

~~~sql
SELECT t.transaction_id, f.fee_rate
FROM Transactions AS t
JOIN FeeBand AS f
    ON t.amount >= f.min_amount
   AND t.amount < f.max_amount;
~~~

This pattern is only safe if the fee bands are designed to be non-overlapping and properly cover the transaction domain. If a transaction matches multiple bands, `JOIN` produces multiple rows and can corrupt subsequent calculations.

### 3.4. Avoiding Missing Join Conditions

Listing multiple tables in `FROM` without a relationship condition can result in a Cartesian product. For two tables with 100 and 200 rows respectively, a Cartesian product can generate 20,000 row pairs.

In modern SQL, write `CROSS JOIN` explicitly when you genuinely want a Cartesian product, and use `JOIN ... ON` for relational joins. Explicit writing helps readers recognize intent and makes missing conditions easy to spot.

## 4. INNER JOIN

`INNER JOIN` keeps only row pairs that satisfy the `ON` condition. The `INNER` keyword can be omitted; `JOIN` defaults to an inner join.

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
INNER JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

Customers without orders do not appear. Orders with a `customer_id` that has no matching customer also do not appear.

Use `INNER JOIN` when business requirements care only about entities with matching relationships on both sides, such as a list of orders accompanied by valid customer details.

## 5. OUTER JOIN and Optional Relationships

In a data model, a relationship can be mandatory or optional. A customer may not have orders yet; an employee may not be assigned to a department yet; an order may not have a tracking code yet. When you need to keep rows on one side even without a matching row on the other side, use `OUTER JOIN`.

### 5.1. LEFT JOIN (LEFT OUTER JOIN)

`LEFT JOIN` keeps all rows of the left table. If no matching row is found on the right, columns from the right table are filled with `NULL`.

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.total_amount
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

The result includes customer 103 even though they have no orders. The `order_id` and `total_amount` columns of that row are `NULL`.

~~~mermaid
flowchart LR
    A["LEFT: all left-side rows"] --> B["Pair right-side rows if matched"]
    B --> C["Unmatched: right-side columns = NULL"]
    C --> D["Result still retains left-side rows"]
~~~

`LEFT JOIN` is suitable when reporting on all primary entities, including entities that do not yet have related data.

### 5.2. RIGHT JOIN (RIGHT OUTER JOIN)

`RIGHT JOIN` keeps all rows of the right table, supplying `NULL` for left-side columns when there is no matching row.

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
RIGHT JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

This query keeps every order, including order 5004 whose `customer_id` has no match. In practice, it can be rewritten by swapping the table order and using `LEFT JOIN` to maintain a consistent reading direction.

### 5.3. FULL OUTER JOIN

`FULL OUTER JOIN` keeps all rows from both sides:

- Matched rows are paired into a single result row.
- Rows existing only on the left are still kept, with right-side columns as `NULL`.
- Rows existing only on the right are still kept, with left-side columns as `NULL`.

~~~sql
SELECT c.customer_id, c.full_name, o.order_id, o.customer_id AS order_customer_id
FROM Customer AS c
FULL OUTER JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

`FULL OUTER JOIN` is useful when reconciling two data sources, finding records missing on either side, or comparing two datasets. Some DBMSs do not directly support this syntax; in such cases, use an appropriate alternative and carefully verify deduplication rules.

### 5.4. Comparing the Main JOIN Types

| JOIN Type | Matched Rows | Unmatched Left Rows | Unmatched Right Rows |
|---|---|---|---|
| INNER JOIN | Kept | Excluded | Excluded |
| LEFT JOIN | Kept | Kept, right columns NULL | Excluded |
| RIGHT JOIN | Kept | Excluded | Kept, left columns NULL |
| FULL OUTER JOIN | Kept | Kept, right columns NULL | Kept, left columns NULL |

The key choice is which side must be fully preserved when there is no corresponding relationship.

## 6. CROSS JOIN and SELF JOIN

### 6.1. CROSS JOIN

`CROSS JOIN` produces every combination between left-side rows and right-side rows. If table A has m rows and table B has n rows, the result has m × n rows.

~~~sql
SELECT s.size_name, c.color_name
FROM Size AS s
CROSS JOIN Color AS c;
~~~

For example, combining every size with every color to generate a list of product variants. `CROSS JOIN` is useful when intentionally generating combinations. If that is not intended, check for a missing `JOIN` condition.

### 6.2. SELF JOIN

`SELF JOIN` joins a table with itself using two different aliases. For example, an `Employee` table has `manager_id` referencing `employee_id` in the same table:

| employee_id | employee_name | manager_id |
|---:|---|---:|
| 1 | Lan | NULL |
| 2 | Minh | 1 |
| 3 | Huy | 1 |
| 4 | Mai | 2 |

Query to retrieve employees and their direct managers:

~~~sql
SELECT
    e.employee_name AS employee,
    m.employee_name AS manager
FROM Employee AS e
LEFT JOIN Employee AS m
    ON e.manager_id = m.employee_id;
~~~

`LEFT JOIN` preserves even the top-level employee who has no manager. Aliases `e` and `m` distinguish the two roles of the same table.

`SELF JOIN` is commonly used for hierarchies, parent-child relationships, managers, categories with parent categories, or related records within the same set.

## 7. ON vs. WHERE: Condition Placement Changes Results

This is one of the most error-prone aspects when using `OUTER JOIN`.

Suppose we want to list all customers and their paid orders if any.

**Approach 1: filter status in ON**

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
~~~

All customers still appear. Only paid orders are paired; if there are no paid orders, `Orders` columns are `NULL`.

**Approach 2: filter status in WHERE**

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

In Approach 2, `WHERE` is applied after constructing the `JOIN` result according to query semantics. Customers with no orders receive an extended row with `o.status` as `NULL`; the expression `o.status = 'PAID'` is not `TRUE`, so the row is excluded. Customers with only `PENDING` orders are also excluded because the order row matched on `customer_id` but failed the `WHERE` condition. This query therefore keeps only customers with at least one `PAID` order row and behaves similarly to an `INNER JOIN` in this case.

| Condition Placement | Meaning |
|---|---|
| ON | Determines which rows are paired together |
| WHERE | Filters the rows of the query result |

Practical rule: if you want to keep all rows of the side preserved by `OUTER JOIN` and only restrict which rows are paired from the other side, place the appropriate condition in `ON`. If you want to exclude unmatched rows as well, placing the condition in `WHERE` may be what you intend. Determine the business result before choosing the placement.

Not every condition in `WHERE` turns an `OUTER JOIN` into an `INNER JOIN`. For example, `WHERE o.order_id IS NULL` is often used intentionally to find customers who have no orders.

## 8. NULL in Join Conditions

In SQL, comparing `NULL = NULL` does not return `TRUE`—it returns `UNKNOWN`. Therefore, two rows with `NULL` in the join column do not normally match when using ordinary equality.

~~~sql
SELECT *
FROM A
JOIN B
    ON A.external_code = B.external_code;
~~~

If both `A.external_code` and `B.external_code` are `NULL`, those two rows do not match under the condition above.

If business logic requires treating two missing values as matching, express it explicitly with NULL-safe comparison syntax supported by the DBMS, or write an explicit condition. For instance, standard SQL has the `IS NOT DISTINCT FROM` operator in DBMSs that support it:

~~~sql
SELECT *
FROM A
JOIN B
    ON A.external_code IS NOT DISTINCT FROM B.external_code;
~~~

Consider this carefully: treating two missing values as equal can pair many `NULL` rows with each other and produce a massive result. In many data models, join keys should be `NOT NULL` to avoid this ambiguity.

## 9. EXISTS and NOT EXISTS: Checking for a Relationship Without Fetching Paired Rows

Sometimes the question is simply "does the customer have at least one paid order?". We do not need to retrieve each individual order. Use `EXISTS`:

~~~sql
SELECT c.customer_id, c.full_name
FROM Customer AS c
WHERE EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

`EXISTS` returns `TRUE` if the subquery finds at least one matching row. The result has at most one row per input `Customer` row, because it only checks existence rather than multiplying rows by order count.

To find customers who have never had a paid order:

~~~sql
SELECT c.customer_id, c.full_name
FROM Customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

`NOT EXISTS` is usually a clear way to express an anti-join. It can be written using `LEFT JOIN` and checking that a right-side key `IS NULL`, but you must pick a column guaranteed to be non-NULL on matched rows, typically the primary key.

~~~sql
SELECT c.customer_id, c.full_name
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
WHERE o.order_id IS NULL;
~~~

Do not mechanically replace `NOT EXISTS` with `NOT IN`. If the subquery's result set contains `NULL`, `NOT IN` can evaluate to `UNKNOWN` and exclude rows unexpectedly. Understand `NULL` semantics before choosing a form.

## 10. JOIN, Grouping, and the Risk of Data Multiplication

A common mistake is joining multiple one-to-many tables before computing sums. For example, each order has multiple order lines and multiple payments. If you join both `OrderLine` and `Payment`, each order line can pair with every payment of the same order, multiplying the row count.

Suppose order 5001 has two order lines and two payments. Directly joining the three tables `Order`, `OrderLine`, and `Payment` can produce four rows for this order. When computing `SUM(OrderLine.quantity * OrderLine.unit_price)`, the line-item total can be doubled.

One way to handle this is to aggregate each child relationship before joining:

~~~sql
WITH line_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS items_total
    FROM OrderLine
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS paid_total
    FROM Payment
    GROUP BY order_id
)
SELECT
    o.order_id,
    lt.items_total,
    pt.paid_total
FROM Orders AS o
LEFT JOIN line_totals AS lt
    ON lt.order_id = o.order_id
LEFT JOIN payment_totals AS pt
    ON pt.order_id = o.order_id;
~~~

Each CTE produces at most one row per `order_id`, so the subsequent `JOIN` does not multiply orders by the number of order lines and payments. This approach is only valid if aggregating at the `order_id` level matches the question. If you need to analyze individual items or individual payments, preserve the corresponding level of detail and compute at the proper grain.

Before writing aggregations, determine the **grain** (level of detail) of each table and of the desired result: does one row represent a customer, an order, an order line, or a payment?

## 11. NATURAL JOIN and USING

Besides `ON`, SQL also offers `USING` when two tables share the same join column name:

~~~sql
SELECT customer_id, full_name, order_id
FROM Customer
JOIN Orders USING (customer_id);
~~~

`USING (customer_id)` is equivalent to joining on the shared `customer_id` column, and in the result the join column is displayed once according to this syntax's rules.

`NATURAL JOIN` automatically uses all columns with the same name on both sides as join conditions. This notation is short but prone to bugs when the schema changes: a newly added column with a matching name can accidentally become a join condition. In application code and long-lived queries, prefer `ON` or `USING` with an explicit column list.

## 12. Reading Execution Plans and JOIN Performance

SQL describes the relationships to combine; the query optimizer chooses the algorithm and execution order. Some common JOIN strategies:

| Algorithm | Idea | Typically Suitable Situation |
|---|---|---|
| Nested-loop join | For each outer row, look up matching rows on the inner side | One side is small, and the other has a suitable index |
| Hash join | Build a hash table from one side and probe by key from the other | Equality joins on relatively large datasets |
| Merge join | Read two inputs already sorted by key and merge sequentially | Both inputs already have suitable ordering or sort cost is acceptable |

These are common algorithms; a DBMS may use variants or other strategies. Do not force an algorithm solely based on the JOIN name. Inspect the execution plan and actual metrics.

When a JOIN is slow, check:

- Do the join columns have compatible types, or is there a type conversion preventing index usage?
- Do the foreign key and referenced key have suitable indexes?
- Does the condition have low selectivity or generate too many intermediate rows?
- Are cardinality estimates far off from actual row counts?
- Is a missing JOIN condition causing a Cartesian product?
- Can data be filtered or aggregated at the proper level before joining?

Adding an index does not always make a JOIN faster. Indexes increase write overhead and consume storage/memory; the optimizer weighs scans versus index access based on data size and distribution.

## 13. Process for Designing and Testing a JOIN Query

Before writing the query, answer in sequence:

1. **What grain does the result need?** One row per customer, per order, or per detail line?
2. **Which relations participate?** What are the primary and related tables?
3. **Which join key is correct?** Primary key, foreign key, or composite key?
4. **What is the cardinality?** One-to-one, one-to-many, or many-to-many?
5. **Should unmatched rows be kept?** Choose `INNER`, `LEFT`, `RIGHT`, or `FULL OUTER JOIN`.
6. **Does the condition belong in ON or WHERE?** Especially with `OUTER JOIN`.
7. **What does NULL mean?** No relationship, missing data, or a business state?
8. **Is EXISTS/NOT EXISTS needed?** If only checking existence, avoid unnecessary row multiplication.
9. **Is there a risk of duplication before GROUP BY?** Check grain and row counts after each JOIN.
10. **Is the execution plan reasonable?** Inspect the execution plan and measure on realistic data.

### Small Test Suite

When testing JOINs, create data covering at least these cases:

- A row with one matching row.
- A row with multiple matching rows.
- A row with no matching row on the other side.
- Invalid foreign keys if the system permits such data in the test environment.
- Join keys containing `NULL` if the schema allows it.
- Two tables with multiple rows that have identical values after projection.
- Data involving multiple one-to-many relationships together to detect row multiplication.

Count rows and reconcile totals before and after the JOIN. For monetary or quantity reports, compute the answer independently on a small sample dataset to spot duplication.

## 14. Self-Check Exercises

### Exercise 1: Choosing the JOIN Type

`Customer` includes customers who have never placed an order. Write a query listing all customers and their order IDs if any. Explain why `INNER JOIN` does not meet this requirement.

### Exercise 2: Finding Customers Without Paid Orders

Write two approaches: using `NOT EXISTS` and using `LEFT JOIN ... IS NULL`. Compare which approach is easier to read in your case.

### Exercise 3: ON or WHERE?

Write a query keeping all customers while pairing only orders with status `PAID`. Then move the status condition to `WHERE` and describe which rows are excluded.

### Exercise 4: Many-to-Many

Given `Student`, `Course`, and `Enrollment`, write a query retrieving student names and course names. Identify the primary key of `Enrollment` and what happens if the `Course` join condition is omitted.

### Exercise 5: Duplication During Aggregation

An order has multiple `OrderLine` items and multiple `Payment` records. Write a query calculating total item value and total payment amount. Compare the result of joining directly versus aggregating each child table by `order_id` first.

## 15. Takeaways

`JOIN` is how relationships between sets of rows are described. The `ON` condition states which rows match; the `JOIN` type determines whether unmatched rows are kept; `WHERE` filters results after joins are applied according to SQL semantics.

Always start from the data model and the business question. Once you know the keys, cardinality, grain, optionality of relationships, and `NULL` handling, you will pick the right `JOIN`, avoid unintended row multiplication, and be able to explain why the engine returns that result.
