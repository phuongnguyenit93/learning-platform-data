# Joining Relations and Representing Links Between Datasets

In an information system, data is typically partitioned into multiple sets by entity or domain: customers, orders, products, employees, departments, transactions, and events. Each set describes a slice of reality. To answer a business question, we often must connect those sets along established relationships.

In declarative programming, we describe **which records are related and what result should be obtained from those relationships**. SQL expresses this through joins (`JOIN`), keys, and referential constraints. An engine may choose different execution strategies, yet the result must obey the semantics of the relations and join conditions.

## 1. Datasets and Relationships Between Them

A dataset can be viewed as a relation consisting of:

- **Relation schema:** the relation name and its attributes with their data types.
- **Relation instance:** the tuples currently present at a given point in time.
- **Constraints:** conditions every valid instance must obey.

For example, a sales system might have the relations:

~~~text
CUSTOMERS(customer_id, name, email)
ORDERS(order_id, customer_id, created_at, status)
ORDER_ITEMS(order_id, line_no, product_id, quantity, unit_price)
PRODUCTS(product_id, product_name, category_id)
CATEGORIES(category_id, category_name)
~~~

Each relation plays a distinct role. **CUSTOMERS** describes customers, **ORDERS** describes orders, **ORDER_ITEMS** describes line items in an order, and **PRODUCTS** describes products. Relations link via shared meaningful attributes.

For example, the **customer_id** attribute in **ORDERS** indicates which customer placed the order. **order_id** in **ORDER_ITEMS** indicates which order a line item belongs to. **product_id** in **ORDER_ITEMS** identifies the ordered product.

Do not join two datasets merely because they share a column name or data type. A join condition must reflect a meaningful business relationship. Two columns both holding strings do not necessarily represent the same kind of identifier.

## 2. Identifying Keys and Link Constraints

### 2.1. Primary Keys and Candidate Keys

A **candidate key** is a minimal set of attributes that uniquely identifies a tuple in a relation. Removing any attribute from that set loses the uniqueness guarantee. The **primary key** is the candidate key chosen as the primary identifier.

For instance, in **CUSTOMERS**, if each customer has a unique ID, **customer_id** can be the primary key. In **ORDER_ITEMS**, an order can contain multiple lines; if line numbers are unique only within each order, the primary key can be a composite key:

~~~text
(order_id, line_no)
~~~

A composite key uses multiple attributes together to identify a record. When joining **ORDER_ITEMS** with another relation also identified by **(order_id, line_no)**, both components must be used. Joining solely on **order_id** can pair each order line with every line of the same order in the other relation, creating mismatched pairs.

### 2.2. Foreign Keys and Referential Integrity

A **foreign key** is an attribute or group of attributes in one relation referencing a key guaranteed unique in another relation.

~~~sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at  TIMESTAMP NOT NULL,
    status      VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
~~~

The foreign key constraint expresses that every **customer_id** value in **orders** must reference an existing customer, per the DBMS's rules. If a foreign key column permits **NULL**, a row with **NULL** may not reference a parent row; this policy should align with business requirements.

Referential constraints keep data consistent at the storage layer. However, in data warehouses, multi-source ingestion, or legacy systems, foreign keys may be undeclared or unenforced. In such cases, join queries must still account for orphan records: records on the referencing side with no corresponding record on the referenced side.

### 2.3. Relationship Cardinality

Cardinality describes how many entities exist on each side of a relationship:

| Relationship Type | Meaning | Example |
|---|---|---|
| One-to-one (1:1) | Each side relates to at most one entity on the other side | User and extended profile |
| One-to-many (1:N) | One parent entity can relate to many child entities | Customer and orders |
| Many-to-many (N:M) | Many entities on each side can relate to many entities on the other | Students and courses |

Cardinality directly affects post-join row counts. If a customer has five orders, joining customers with orders on the customer key yields up to five rows for that customer. This is not a duplication bug; it is the natural outcome of a one-to-many relationship.

To interpret a `JOIN` result correctly, first understand the cardinality on both sides and determine what a single result row represents.

## 3. Joins in Relational Algebra

In relational algebra, a join combines tuples from two relations when they satisfy a condition. Given two relations **R** and **S**, a theta join can be described as:

\[
R \bowtie_{\theta} S
= \sigma_{\theta}(R \times S)
\]

Where:

- **R × S** is the Cartesian product: pairing every tuple of R with every tuple of S.
- **σθ** selects the paired tuples satisfying condition θ.
- **R ⋈θ S** is the join result under condition θ.

A Cartesian product can be huge. If R has 100 tuples and S has 200 tuples, the product has 20,000 pairs before applying the condition. The join condition retains only pairs connected as required.

For example, joining **CUSTOMERS** with **ORDERS** using:

\[
CUSTOMERS.customer\_id = ORDERS.customer\_id
\]

pairs orders only with the customer sharing the same ID. This is a conditional join (theta join). When the condition is equality between corresponding attributes, it is commonly called an equi-join.

SQL is the common practical notation:

~~~sql
SELECT
    c.customer_id,
    c.name,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

The query states which relations to join and which columns to observe. The DBMS decides how to locate matching row pairs.

### 3.1. Explicit Joins vs. Column-Name Automatic Joins

Join conditions are typically written explicitly with **ON**. Some DBMSs also support **USING** when both sides share a join attribute name:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
JOIN orders AS o USING (customer_id);
~~~

**NATURAL JOIN** automatically joins on all identically named attributes in both relations. This syntax is concise, yet its meaning changes easily whenever a schema adds another shared column name. For example, if both tables later gain a **status** column, `NATURAL JOIN` can silently include it in the join condition. In critical business code, declare keys and join conditions explicitly so readers know exactly which relationship is used.

## 4. Common Types of JOIN

### 4.1. INNER JOIN

**INNER JOIN** retains only row pairs satisfying the join condition. If a customer has no orders, that customer does not appear in the result:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

This join type fits questions focused only on entities with matching relationships on both sides, such as a list of orders alongside corresponding customer details.

In the mathematical model, relations are usually defined with set semantics: an identical tuple appears only once. Practical SQL usually uses bag (multiset) semantics, meaning identical rows can appear multiple times. `JOIN` also preserves occurrence counts from pairing. Thus, two identical-looking output rows are not necessarily a bug; they can originate from two distinct events or links.

Do not assume `JOIN` automatically removes duplicates. If the contract requires a unique set of values, specify the key clearly or apply **DISTINCT** at the appropriate level. Before deduplicating, understand why rows repeat and whether multiple occurrences carry business meaning.

### 4.2. LEFT OUTER JOIN

**LEFT JOIN** retains all rows from the left side. When no matching row exists on the right side, right-side columns are filled with **NULL**:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

This query keeps customers who have never placed an order. For them, **order_id** in the result is **NULL**. This expresses the question "list all customers and their orders, if any."

### 4.3. RIGHT and FULL OUTER JOIN

**RIGHT JOIN** keeps all rows of the right relation and fills unmatched left-side columns with **NULL**. You can swap the two relations and use `LEFT JOIN` to express the same meaning.

**FULL OUTER JOIN** keeps matching rows as well as unmatched rows from both sides. Columns from the side without a matching row are filled with **NULL**. This join type is helpful when reconciling two data sources to find records present only in the first source as well as records present only in the second. Syntax support may vary across DBMSs.

### 4.4. CROSS JOIN

**CROSS JOIN** produces the Cartesian product of two relations, with no join condition:

~~~sql
SELECT s.size_name, c.color_name
FROM sizes AS s
CROSS JOIN colors AS c;
~~~

This example generates every combination of size and color. If one table has 4 rows and the other has 6 rows, the result has 24 rows. `CROSS JOIN` is useful when generating all combinations, though it can expand row counts rapidly.

### 4.5. SELF JOIN

**SELF JOIN** joins a relation with itself using two distinct aliases. For example, an employees table has a **manager_id** column referencing **employee_id**:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id;
~~~

The two aliases **e** and **m** represent two distinct roles of the same relation: employee and manager. `LEFT JOIN` retains employees not yet assigned a manager, such as the head of the organization.

## 5. Representing Many-to-Many Relationships

A many-to-many relationship generally cannot be represented fully by a single foreign key column on one side. We use an **associative (junction) table** to store each link.

For example, a student can take many courses and a course can have many students. The model includes:

~~~text
STUDENTS(student_id, student_name)
COURSES(course_id, course_name)
ENROLLMENTS(student_id, course_id, enrolled_at, grade)
~~~

Here **ENROLLMENTS** is the associative relation. The primary key can be **(student_id, course_id)** if each student may enroll only once per course. Two foreign keys reference **STUDENTS** and **COURSES**.

~~~sql
CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL REFERENCES students(student_id),
    course_id   BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMP NOT NULL,
    grade       DECIMAL(5, 2),
    PRIMARY KEY (student_id, course_id)
);
~~~

Attributes **enrolled_at** and **grade** belong to the enrollment link itself, not exclusively to the student or the course. This is why associative relations often carry their own data.

To retrieve students alongside their courses:

~~~sql
SELECT
    s.student_id,
    s.student_name,
    c.course_id,
    c.course_name,
    e.enrolled_at,
    e.grade
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id;
~~~

If a student has three enrollments in three different courses, the result has three rows for that student. If the business permits retaking the same course multiple times, the composite key above is no longer sufficient; **attempt_no** or **enrollment_id** must be added to the key to distinguish attempts.

## 6. Semi-Join and Anti-Join: Checking Presence or Absence of Links

We do not always need columns from both sides. Sometimes we only need to check whether a record has at least one link or none at all.

### 6.1. EXISTS and Semi-Join

The requirement "find customers who have placed at least one order" needs only to retain customers with a matching order:

~~~sql
SELECT c.customer_id, c.name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

This expresses a semi-join. Each customer appears only once, regardless of having one or many orders, because the query checks existence rather than attaching all orders to the output.

### 6.2. NOT EXISTS and Anti-Join

The requirement "find customers who have not placed any orders" can be expressed with:

~~~sql
SELECT c.customer_id, c.name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

This is an anti-join: selecting left-side rows that have no corresponding row on the right side.

You can use `LEFT JOIN` and filter where the right-side key column is **NULL**, though `NOT EXISTS` often states the intent more clearly:

~~~sql
SELECT c.customer_id, c.name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
~~~

Do not mechanically replace `NOT EXISTS` with `NOT IN` if the subquery set may contain **NULL**. SQL's three-valued logic can cause `NOT IN` to evaluate to `UNKNOWN` and discard rows unexpectedly. Whenever data may contain `NULL`, understand the semantics carefully or use `NOT EXISTS`.

## 7. Join Conditions, NULL, and Filter Placement

### 7.1. ON and WHERE Play Different Roles in Outer Joins

With `INNER JOIN`, many conditions can be placed in `ON` or `WHERE` and still yield the same row set if there is no expression difference. With `OUTER JOIN`, predicate placement can alter the result.

Suppose we want to list all customers along with their paid orders, if any. The following retains customers without paid orders:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
~~~

The status condition is in `ON`, so only paid orders count as matching rows; customers without matching orders are still retained.

If instead we write:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

then rows without a matching order receive **NULL** for **o.status**, and the `WHERE` predicate does not evaluate to `TRUE`. Customers with no paid orders are discarded. The result then behaves much like an `INNER JOIN` with respect to the status condition.

The reading rule is: **ON defines the matching condition; WHERE filters rows after the join has produced results per the JOIN type's semantics**. With outer joins, think about the `NULL`-padded rows before placing filters.

### 7.2. NULL Does Not Equal NULL

In SQL, comparing **NULL = NULL** does not return `TRUE`; it returns `UNKNOWN`. Therefore, two rows with **NULL** in the join column do not automatically match on equality.

If the business treats two missing values as the same state, express that policy explicitly using a `NULL`-safe comparison operator supported by the DBMS, or a separate condition. Do not assume all engines share the same syntax or extended behavior.

### 7.3. Joining on Multiple Attributes

If an identifier is unique only within an organization, join on both organization ID and entity identifier:

~~~sql
SELECT *
FROM source_a AS a
JOIN source_b AS b
    ON a.tenant_id = b.tenant_id
   AND a.external_id = b.external_id;
~~~

Joining solely on **external_id** can mismatch records belonging to different organizations. The join condition must include all attributes that identify the relationship.

## 8. Controlling Row Counts and Avoiding Unintended Data Multiplication

`JOIN` can increase row counts. This is a consequence of relationship cardinality, yet also a common source of aggregation errors.

Suppose an order has three line items and two payments. Joining **ORDERS**, **ORDER_ITEMS**, and **PAYMENTS** directly on **order_id** pairs each line item with each payment. The result has six rows for one order. Summing line-item amounts afterward doubles the total; summing payment amounts triples it.

Example model:

~~~text
ORDERS(order_id, customer_id)
ORDER_ITEMS(order_id, line_no, line_amount)
PAYMENTS(payment_id, order_id, payment_amount)
~~~

If both total item amount and total paid amount per order are needed, aggregate each child relation first before joining:

~~~sql
WITH item_totals AS (
    SELECT order_id, SUM(line_amount) AS items_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id, SUM(payment_amount) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.items_total, 0) AS items_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id;
~~~

Each CTE produces at most one row per order, preventing the two sums from multiplying each other. **COALESCE** here expresses the display rule of showing 0 when no line items or payments exist; if the business needs to distinguish "no data" from "total equals 0," do not replace **NULL** with 0.

Questions to ask before aggregating after a `JOIN`:

- Which entity does a result row represent: customer, order, line item, or payment?
- What is the key at the result's grain?
- How many rows can each side have for a single key?
- Can the join produce multiple rows for the same entity?
- At which level is the aggregation counting or summing values?

Without answers to these questions, `SUM` or `COUNT` results risk being wrong even when the query syntax is valid.

## 9. Reconciling Two Datasets and Detecting Missing Links

When integrating data from multiple systems, you may encounter:

- Records in source A with no corresponding entity in source B.
- Multiple records in source A unexpectedly matching a single record in source B.
- A business key formatted differently across sources.
- An entity deleted or re-keyed in a source system.
- Two sources using different identification rules or update timings.

`FULL OUTER JOIN` can help reconcile two key lists:

~~~sql
SELECT
    a.external_id AS id_in_a,
    b.external_id AS id_in_b
FROM source_a AS a
FULL OUTER JOIN source_b AS b
    ON a.external_id = b.external_id
WHERE a.external_id IS NULL
   OR b.external_id IS NULL;
~~~

The result shows keys present on only one side under the chosen join condition. In systems that do not support `FULL OUTER JOIN`, this can be expressed with two anti-join branches combined via `UNION ALL`.

Before concluding two records do not match, normalize keys according to agreed rules: whitespace, casing, prefixes, region codes, or numeric formatting. However, normalization can also cause two distinct identifiers to become identical. Normalization rules must have a business owner and be tested with collision cases.

## 10. From Data Relationships to Engine Execution

A declarative query states which relations to combine and which conditions identify matching row pairs. The DBMS optimizer can choose from multiple execution strategies:

- **Nested loop join:** for each row on one side, find matching rows on the other side. Can be efficient when one side is small or the other has a suitable index.
- **Hash join:** build a hash structure from one side, then probe rows from the other side. Often suitable for equi-joins on sufficiently large datasets when appropriate memory is available.
- **Sort-merge join:** sort both sides on the join key, then merge-scan matching key regions. Can be useful when data is already ordered or when streaming large datasets.

These are common strategies, not a promise that every engine chooses the same one. The execution plan also depends on statistics, indexes, partitioning, data sizes, filters, and resource limits.

Query authors should describe relationships and conditions accurately first. Afterward, inspect the execution plan to evaluate cost. If a query is slow, check whether join keys have compatible types, whether conditions can use indexes, whether statistics are up to date, and whether the join produces unexpectedly large row counts.

Do not add `DISTINCT` merely to hide multiplied rows caused by a faulty join condition. `DISTINCT` may remove exact duplicate rows in the output, but it cannot repair a wrong join or a `SUM` that was already multiplied earlier.

## 11. Representing Relationships Outside Relational Tables

Relationships between datasets do not appear only in SQL. Other models and tools must represent links as well:

- **Objects in applications:** an order object may reference a customer via an ID or an object reference. When loading data, decide between lazy loading, eager loading, or separate queries to avoid repeated per-row queries.
- **JSON and APIs:** a document can embed child objects or contain only identifiers referencing other resources. Embedding suits tightly coupled child data usually read together; referencing suits shared or independently updated entities.
- **Graphs:** nodes represent entities, and edges represent directed or undirected relationships. Edges can carry attributes such as timestamp, role, or weight.
- **DSLs and data models:** a declaration can describe entities, keys, relationships, and cardinalities; tooling generates schemas, queries, or constraint checks from that model.

For example, in a social graph, the relationship "person A follows person B" is directed. When stored as an edge, edge `A → B` must be distinguished from `B → A`. In a relational table, this can be represented as **FOLLOWS(follower_id, followee_id, created_at)**. The two representations differ, yet can describe the exact same business relationship.

When choosing a model, weigh common query patterns, data lifecycle, consistency, updatability, and link scale. No single representation fits every relationship.

## 12. Testing and Verifying Relationships

Relational constraints should be checked both structurally and on query outputs.

**Checking unique keys:** no two rows share a candidate key. Use `PRIMARY KEY` or `UNIQUE` in the database, or a `GROUP BY`/`HAVING` query to detect badly ingested data.

~~~sql
SELECT customer_id, COUNT(*) AS occurrences
FROM customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

**Checking orphan references:** find foreign keys without a matching parent record:

~~~sql
SELECT o.order_id, o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

**Checking relationship cardinality:** if every order must belong to exactly one customer, check that the customer key is non-missing and references a valid record. If each profile may attach to at most one user, verify `UNIQUE` on the referencing key.

**Checking post-JOIN row counts:** compare distinct key counts before and after the join, or count rows per key of the entity the result represents. Row-count growth is not automatically a bug; compare it against the specified relationship cardinality.

**Checking completeness:** if a query must retain all customers, reconcile the input customer key list against the result key list. An `INNER JOIN` can accidentally drop customers with no orders.

**Checking aggregations:** compare pre-join and post-join totals on a small dataset containing one-to-many and many-to-many links. Test data should include an order with multiple line items and multiple payments to catch multiplication.

Helpful invariants:

- Every non-null foreign key references an existing key.
- Every primary key appears exactly once.
- Row counts in an associative relation do not exceed established business limits.
- Each entity appears the exact number of times matching the result's grain.
- Totals do not shift unexpectedly when joining an unrelated relation.

## 13. Common Bugs When Joining Data

**Joining on columns with the same name instead of the same meaning.** Two **code** columns may be internal codes from two different systems. Verify identifier domains and mapping rules.

**Omitting part of a composite key.** Joining on only one component can cross-match records from different scopes.

**Confusing INNER JOIN with LEFT JOIN.** `INNER JOIN` drops unmatched rows; `LEFT JOIN` retains left-side rows and fills right-side columns with `NULL`. Picking the wrong join type alters completeness.

**Placing filters in the wrong clause in OUTER JOIN.** A condition in `WHERE` can eliminate `NULL`-padded rows, preventing the outer side from being preserved as intended.

**Summing or counting after a join that multiplies rows.** When multiple child relations each have multiple rows for one parent entity, consider aggregating each side separately before joining.

**Using DISTINCT to mask bugs.** `DISTINCT` does not fix wrong join conditions and can erase legitimate duplicate records.

**Ignoring NULLs and orphan records.** Missing matches may stem from absent relationships, missing keys, format mismatches, or unsynchronized data. Determine the root cause rather than silently discarding them.

**Assuming result ordering.** `JOIN` does not guarantee order. If the output must be sorted, include `ORDER BY` with sufficient criteria.

## 14. Conclusion

Joining data is about accurately expressing the relationships among record sets. Start from schemas, keys, referential constraints, and cardinalities; then pick the `JOIN` type matching the question on matching and completeness. Use an associative relation for many-to-many relationships; when checking only presence or absence of links, consider `EXISTS` or `NOT EXISTS`.

A sound join specification clarifies matching conditions, `NULL` handling, expected row counts, result grain, and aggregation rules. When these points are clear, SQL or other declarative tools can express relationships accurately, while the engine can optimize execution strategies without altering the data's meaning.
