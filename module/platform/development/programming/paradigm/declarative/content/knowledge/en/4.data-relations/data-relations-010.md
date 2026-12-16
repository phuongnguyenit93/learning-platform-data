# Relational Algebra and Its Foundational Role in Query Optimization

SQL lets us describe the target dataset using clauses such as `SELECT`, `FROM`, `WHERE`, `JOIN`, and `GROUP BY`. The author states the desired data and conditions, while the database management system decides how to read tables, combine data, and produce results. To do that, the DBMS needs a mathematical model describing operations over relations. That foundational model is **relational algebra**.

Relational algebra provides a set of operations that compose into expressions. Each expression takes one or more relations as inputs and produces a relation as output. Because the operations have well-defined semantics, the DBMS can transform an expression into equivalent expressions and pick an execution plan with suitable cost. This is a key foundation of declarative query optimization.

## 1. What Is a Relation?

In the relational model, data is organized into *relations*. You can picture a relation as a table with named columns and *tuples*:

**CUSTOMER**

| customer_id | name | city |
|---|---|---|
| C01 | An | Hà Nội |
| C02 | Bình | Đà Nẵng |
| C03 | Chi | Hà Nội |

**ORDERS**

| order_id | customer_id | status | total |
|---|---|---|---:|
| O10 | C01 | PAID | 500000 |
| O11 | C02 | PENDING | 300000 |
| O12 | C01 | PAID | 250000 |
| O13 | C03 | PAID | 700000 |

A relation has two key parts:

- **Relation schema** describes the relation name, attributes, and each attribute's domain. For example, `ORDERS(order_id, customer_id, status, total)`.
- **Relation instance** is the set of tuples present at a given point in time.

In the classical relational model, a relation is a set of tuples, so no two tuples are identical and tuple order has no meaning. Column order is defined by the schema, whereas row order is not a property of a relation.

Practical SQL typically uses *bag* (or *multiset*) semantics: a query can return multiple identical rows. `SELECT` without `DISTINCT` generally keeps duplicates. SQL also includes `NULL` to represent unknown or inapplicable information, whereas classical relational algebra usually assumes values are defined within their domains. Consequently, relational algebra is a highly useful theoretical foundation, though not every rule of the classical set model can be applied verbatim to every SQL query.

## 2. Basic Operations of Relational Algebra

Operations can be divided into unary operations, taking one relation, and binary operations, combining two relations. The notation below is standard in textbooks; some sources use minor variants.

### 2.1. Selection

Selection, denoted σ (*sigma*), filters tuples satisfying a condition:

\[
\sigma_{status='PAID'}(ORDERS)
\]

The result contains only orders with status `PAID`. In SQL:

```sql
SELECT order_id, customer_id, status, total
FROM orders
WHERE status = 'PAID';
```

Selection does not change the relation's attributes; it reduces the number of tuples. Conditions can combine predicates with `AND`, `OR`, and `NOT` within defined semantics.

### 2.2. Projection

Projection, denoted π (*pi*), extracts a subset of attributes:

\[
\pi_{customer\_id,total}(ORDERS)
\]

The result retains only the two attributes `customer_id` and `total`. In classical set-based relational algebra, projection eliminates duplicate tuples because the output is a set.

```sql
SELECT DISTINCT customer_id, total
FROM orders;
```

`DISTINCT` explicitly expresses duplicate removal. Without `DISTINCT`, SQL may keep multiple rows with the same pair of values. Remember this difference when translating or proving equivalence between relational algebra expressions and SQL.

### 2.3. Rename

Rename, usually denoted ρ (*rho*), renames a relation or attributes to remove ambiguity and support nested expressions:

\[
\rho_{C(customer\_id, customer\_name, city)}(CUSTOMER)
\]

In SQL, aliases (`AS`) perform an analogous role:

```sql
SELECT c.customer_id, c.name AS customer_name, c.city
FROM customers AS c;
```

Renaming does not change data values; it changes how relations or attributes are referenced in an expression.

### 2.4. Union

Union, denoted ∪, takes tuples appearing in the first relation or the second relation:

\[
R \cup S
\]

Both relations must be *union-compatible*: having the same number of attributes and compatible domains at corresponding positions.

```sql
SELECT customer_id FROM online_customers
UNION
SELECT customer_id FROM store_customers;
```

`UNION` in SQL eliminates duplicates. `UNION ALL` preserves duplicates and thus has bag semantics.

### 2.5. Set Difference

Difference, denoted `−`, takes tuples belonging to the first relation but not the second:

\[
R - S
\]

For example, finding customers without orders:

```sql
SELECT customer_id FROM customers
EXCEPT
SELECT customer_id FROM orders;
```

The equivalent SQL operator name may differ by DBMS, such as `MINUS` in some systems. In SQL, set difference normally removes duplicates; verify syntax and semantics for your DBMS.

### 2.6. Intersection

Intersection, denoted ∩, takes tuples appearing in both relations:

\[
R \cap S
\]

For example, finding customers who shopped both online and in-store:

```sql
SELECT customer_id FROM online_customers
INTERSECT
SELECT customer_id FROM store_customers;
```

`INTERSECT` exists in many modern DBMSs, though support levels and variants differ. You can express the same intent with `EXISTS` or joins when broader portability is needed.

### 2.7. Cartesian Product

Cartesian product, denoted ×, pairs every tuple of the first relation with every tuple of the second relation:

\[
CUSTOMER \times ORDERS
\]

If `CUSTOMER` has 3 tuples and `ORDERS` has 4 tuples, the product has 12 paired tuples. In SQL, Cartesian products appear when listing multiple tables without join conditions:

```sql
SELECT *
FROM customers c
CROSS JOIN orders o;
```

Cartesian products can be huge. A conditional join can be understood conceptually as a Cartesian product followed by selecting pairs matching the condition, though the DBMS need not materialize the full product first.

### 2.8. Join

A join combines tuples from two relations when a link condition holds. A theta join has the form:

\[
R \bowtie_{R.a=S.b} S
\]

For example, pairing orders with customers:

```sql
SELECT o.order_id, c.name, o.total
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id;
```

An equi-join is a theta join using an equality condition. Natural join automatically pairs on identically named attributes and drops one copy of the joined attribute from the output; this can be harder to read and shifts meaning easily when schemas evolve. In practice, `JOIN ... ON` is usually clearer.

### 2.9. Division

Division, denoted ÷, answers questions of the form "which entities are linked to every element in a set?" Given `ENROLL(student_id, course_id)` and `REQUIRED(course_id)`, the expression:

\[
ENROLL \div REQUIRED
\]

returns students enrolled in every course in `REQUIRED`. Division rarely appears directly as an operator in SQL, yet can be expressed via nested `NOT EXISTS`:

```sql
SELECT s.student_id
FROM students s
WHERE NOT EXISTS (
    SELECT 1
    FROM required r
    WHERE NOT EXISTS (
        SELECT 1
        FROM enroll e
        WHERE e.student_id = s.student_id
          AND e.course_id = r.course_id
    )
);
```

This means there exists no required course in which the student is not enrolled. This phrasing illustrates the expressive power of relational algebra and relational logic for universal ("for all") conditions.

### 2.10. Grouping and Aggregation

Basic relational algebra is commonly extended with grouping and aggregation, denoted γ (*gamma*) in many texts. For example:

\[
\gamma_{customer\_id;\ SUM(total)\rightarrow revenue}(ORDERS)
\]

This expression groups orders by customer and computes total revenue per group:

```sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
GROUP BY customer_id;
```

This is a standard extension used in query processing. Aggregates such as `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX` follow specific SQL rules on empty sets, `NULL`, and duplicates.

## 3. From SQL to Relational Algebra Expressions

Consider the requirement: find customer names and order IDs for paid orders totaling 400,000 or more.

```sql
SELECT c.name, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.total >= 400000;
```

The query's logic can be written as a relational algebra expression:

\[
\pi_{name,order\_id}\Big(
  \sigma_{status='PAID' \land total\geq 400000}
  (CUSTOMER \bowtie_{CUSTOMER.customer\_id=ORDERS.customer\_id} ORDERS)
\Big)
\]

Reading inside out:

1. Join customers with orders on `customer_id`.
2. Select rows with status `PAID` and total at least 400,000.
3. Project the two attributes `name` and `order_id`.

This is a logical representation of the requirement. It specifies neither a concrete join algorithm, how disk reads happen, nor which storage structures are used.

Another arrangement of the same intent filters orders before joining:

\[
\pi_{name,order\_id}\Big(
  CUSTOMER \bowtie_{customer\_id}
  \sigma_{status='PAID' \land total\geq 400000}(ORDERS)
\Big)
\]

When semantics are preserved, the second expression can reduce the number of orders entering the join. This is the idea of **selection pushdown**.

## 4. Equivalence Rules That Enable Optimization

Two relational algebra expressions are equivalent if they produce the same result under the relevant semantics for every valid input. Equivalence allows the optimizer to rewrite the logical plan without changing query meaning.

### 4.1. Combining Selections

Two consecutive selections can be merged into one condition:

\[
\sigma_{p}(\sigma_{q}(R)) = \sigma_{p\land q}(R)
\]

For example:

```sql
WHERE status = 'PAID'
  AND total >= 400000
```

expresses two filter conditions on the same relation. The optimizer can evaluate them together or leverage a suitable index.

### 4.2. Commuting Selections

In classical relational semantics:

\[
\sigma_p(\sigma_q(R)) = \sigma_q(\sigma_p(R))
\]

Filtering by status first then by total yields the same result as the reverse order. The optimizer can prioritize the condition likely to eliminate more tuples or the condition able to use an index.

### 4.3. Pushing Selection Through Join

If a predicate references attributes from only one side, selection can be pushed to that side:

\[
\sigma_{p(R)}(R \bowtie S)
=
(\sigma_{p(R)}(R)) \bowtie S
\]

For instance, filtering `ORDERS.status = 'PAID'` before joining with `CUSTOMER`. If only a small fraction of orders are paid, the tuples entering the join drop dramatically.

For conditions referencing attributes from both sides, the entire condition cannot simply be pushed to one side. The optimizer must split predicates or keep them at an appropriate operator.

### 4.4. Pushing Projection Down

If a query needs only certain columns, the system can discard unneeded columns as early as possible. For instance, when the final query needs only `customer_id`, `name`, and `order_id`, columns like address, phone number, or notes need not be read or passed through intermediate operators.

This is **projection pushdown** or **column pruning**. It is especially effective with wide tables, columnar storage formats, and distributed pipelines because it reduces data read, transferred, and held in memory.

However, attributes needed for filter predicates, join conditions, sorting, grouping, and output expressions must be retained. Columns are pruned only when proven unneeded in all remaining steps.

### 4.5. Associativity and Commutativity of Joins

Under appropriate conditions for inner joins:

\[
R \bowtie S = S \bowtie R
\]

and:

\[
(R \bowtie S) \bowtie T = R \bowtie (S \bowtie T)
\]

These rules give the optimizer many possible table combination orders. When a query joins five tables, many logical join trees yield equivalent results with vastly different execution costs.

These rules cannot be applied blindly to every join kind. Outer joins, side-effecting predicates, or impure expressions can cause reordering to change outputs. The optimizer must rely on exact operator semantics, not merely syntactic shape.

### 4.6. Other Rules

Other common transformations include:

- **Constant folding:** pre-evaluating constant-only expressions, such as simplifying `2 * 60` to `120`.
- **Predicate simplification:** simplifying Boolean predicates and dropping provably redundant conditions.
- **Common subexpression elimination:** detecting and reusing identical subexpressions when semantics allow.
- **Subquery unnesting:** rewriting certain subqueries as joins or semi-joins to unlock more plan options.
- **Join elimination:** removing a join when primary and foreign key constraints prove it cannot affect the output.

Every transformation must preserve query semantics. For instance, if expressions can yield `NULL`, produce duplicates, or invoke nondeterministic functions, simplification rules must account for those factors.

## 5. Why Must SQL Semantics Be Examined Carefully?

Classical relational algebra is set-based, whereas SQL includes many extensions. Hence, two queries that look equivalent may still produce different results.

### 5.1. Duplicates and DISTINCT

Suppose two orders from the same customer share the same `status`. Classical set projection keeps only one tuple `('C01', 'PAID')`. SQL:

```sql
SELECT customer_id, status
FROM orders;
```

can return multiple identical rows. Only `DISTINCT` removes duplicates:

```sql
SELECT DISTINCT customer_id, status
FROM orders;
```

Transformation rules must therefore be proven under the corresponding set or bag semantics. For example, dropping a `DISTINCT` can change results; adding `DISTINCT` can incur extra sorting or hashing cost.

### 5.2. NULL and Three-Valued Logic

SQL uses three-valued logic in predicates: `TRUE`, `FALSE`, and `UNKNOWN`. `NULL = NULL` does not return `TRUE`, but `UNKNOWN`. A `WHERE` clause retains only rows whose condition evaluates to `TRUE`; `FALSE` and `UNKNOWN` rows are both discarded.

For example:

```sql
SELECT *
FROM orders
WHERE status <> 'CANCELLED';
```

Rows with `status IS NULL` are not retained by this predicate because the comparison yields `UNKNOWN`. If the business wants to keep unknown values too, write the condition explicitly:

```sql
WHERE status <> 'CANCELLED'
   OR status IS NULL
```

Logical transformations in the optimizer must respect three-valued logic, especially when pushing predicates through joins, negations, or subqueries.

### 5.3. Outer Joins and Filter Placement

Filter predicates placed in `ON` versus `WHERE` can yield different results in outer joins. For example:

```sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

The query preserves all customers; orders are paired only if paid. Customers without matching orders still appear with `NULL` order columns.

Moving the predicate to `WHERE o.status = 'PAID'` eliminates the `NULL`-padded rows, making the result behave closer to an inner join. Therefore, predicates cannot move freely across every join without checking join type and predicate placement.

### 5.4. Ordering, LIMIT, and Impure Functions

Relations have no order. When an application requires a specific order, SQL must use `ORDER BY`. Two queries lacking `ORDER BY` may return rows in different orders depending on plans, indexes, or storage layout.

Likewise, `LIMIT`, `OFFSET`, random generators, current timestamps, or side-effecting functions can make reordering alter observable outputs. Optimizers may reorder only when preserving the query's semantic contract.

## 6. From Logical Expression to Physical Plan

Relational algebra describes **what result to compute**. To execute it, the DBMS must select **how to compute it**. A query typically moves through generalized stages:

```mermaid
flowchart TD
    A[Declarative SQL written by author] --> B[Syntax parsing and semantic checking]
    B --> C[Relational algebra expression / logical plan]
    C --> D[Logical transformations and optimization]
    D --> E[Physical operator selection]
    E --> F[Execution plan]
    F --> G[Read data and compute result]
```

For example, the same logical join can be executed using multiple algorithms:

| Join Algorithm | High-Level Behavior | Typically Suitable When |
|---|---|---|
| Nested-loop join | For each outer row, find matching inner rows | One side is small, or the inner side has a suitable index |
| Hash join | Hash join keys of one side, then probe rows from the other | Equi-join on large datasets with sufficient memory for a hash table |
| Sort-merge join | Sort both sides by join key, then merge-scan matches | Data is already ordered or sorting cost is reasonable |

Similarly, selection may use a full *table scan*, an *index scan*, or partition pruning. These choices are physical operators; they do not change the logical meaning of the query.

## 7. How Does the Optimizer Choose a Plan?

An optimizer typically considers multiple equivalent plans and estimates their costs. Costs may account for I/O, CPU, memory, network, intermediate row counts, and latency. In distributed systems, data transfer across nodes can outweigh CPU cost.

### 7.1. Cardinality and Selectivity

**Cardinality** is the estimated number of tuples at a plan step. **Selectivity** describes the fraction of tuples retained after a filter predicate. If a table has 1,000,000 rows and a predicate has selectivity 0.01, the optimizer may estimate roughly 10,000 surviving rows.

These estimates shape plan selection. If a filter sharply reduces data, filtering before joining usually pays off. If a predicate barely filters anything, a sequential scan can be cheaper than index lookups reading scattered pages.

### 7.2. Data Statistics

Optimizers use statistics such as:

- Row counts and page counts of tables.
- Number of distinct values per attribute.
- Value distributions, histograms, and `NULL` fractions.
- Multi-column correlation statistics if supported by the DBMS.
- Index sizes and partitioning metadata.

Stale or missing statistics can lead to inaccurate cardinality estimates. The optimizer may then choose a poor join order or join algorithm. Refreshing statistics and inspecting execution plans are critical steps when a query runs unexpectedly slowly.

### 7.3. Cost-Based Optimization

In *cost-based optimization*, the optimizer generates or explores alternatives, estimates costs, and selects a low-cost plan according to the DBMS's cost model. Estimated cost is not guaranteed runtime; it is a predictive model built on statistics, settings, resources, and data assumptions.

Not every optimizer exhaustively explores all possible plans. The number of join combinations grows rapidly with table count, so systems rely on dynamic programming, search rules, heuristics, or search-space pruning.

### 7.4. Static vs. Adaptive Plans

Some DBMSs finalize the plan before execution. Others adjust during runtime if actual row counts diverge sharply from estimates—for example, switching join strategies or redistributing work. Capabilities depend on the DBMS and configuration.

Hence, two runs of the same SQL statement can choose different plans when statistics, parameters, data, or system load change. So long as results obey the same semantics, plan differences are not bugs. What must be controlled are correctness and actual cost.

## 8. Keys, Dependencies, and Constraints Help the Optimizer Reason

A data schema does more than specify column types. Keys and constraints also encode relationships among tuples, aiding data validation and optimization.

- **Primary key:** uniquely identifies a tuple in a relation.
- **Unique constraint:** requires values or combinations of values not to duplicate per DBMS rules.
- **Foreign key:** ensures referencing values point to valid keys, within the scope of enabled and enforced constraints.
- **Functional dependency:** expresses a deterministic relationship between attributes, e.g., `customer_id → name` when each customer ID determines one name in the schema.
- **Check constraint:** bounds valid values, e.g., `total >= 0`.

If the optimizer knows `orders.customer_id` references the unique key `customers.customer_id`, it can deduce that each order pairs with at most one customer. In certain cases, if the query uses no attributes from the customers table and constraints guarantee the relationship, the optimizer can eliminate the join without changing results. Actual capability depends on the DBMS, constraint validity, and query semantics.

Wrong, unenforced, or unrepresentative constraints can invalidate optimization assumptions. Never declare foreign keys or uniqueness solely to "help the optimizer" if business data does not actually guarantee those conditions.

## 9. Reading and Evaluating Query Plans

When a query is slow, inspect the execution plan rather than merely shortening the SQL text. Tools like `EXPLAIN` or `EXPLAIN ANALYZE` (exact names and behavior vary by DBMS) reveal operators, join order, estimated row counts, and sometimes actual metrics.

Common syntax example:

```sql
EXPLAIN
SELECT c.name, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.total >= 400000;
```

When reading a plan, check:

1. Which table is read first and why?
2. Are filter conditions applied early?
3. Is there a full table scan where an appropriate index could help?
4. Do estimated row counts diverge sharply from actual row counts?
5. Do joins use nested-loop, hash, or sort-merge; does that fit data sizes?
6. Are there expensive sort, hash, or materialization steps consuming memory or spilling to disk?
7. Is excessive data transferred over the network or repartitioned?

In some DBMSs, `EXPLAIN ANALYZE` actually executes the statement. For statements with side effects or large datasets, understand its behavior and environment first. Never test-run an `UPDATE` or `DELETE` on production data just to inspect a plan without safeguards.

## 10. A Structured Thinking Process for Query Optimization

When improving a query, follow this sequence:

1. **Define the exact target result:** specify rows, columns, conditions, duplicates, and order actually needed by the application.
2. **Understand the schema:** inspect keys, foreign keys, data types, `NULL`s, partitions, and existing indexes.
3. **Read the current plan:** examine operators, estimated cardinality, costs, and actual metrics if available.
4. **Locate bottlenecks:** late filtering, joins producing large intermediate row counts, wide scans, large sorts, or heavy data movement.
5. **Consider valid logical transformations:** selection pushdown, projection pruning, predicate simplification, alternative join phrasing, or eliminating redundant work.
6. **Verify the new plan:** compare operators, estimates, and timings on representative data.
7. **Verify equivalence:** compare outputs across normal, empty, duplicate, `NULL`, and boundary cases.

Do not optimize by rewriting SQL merely to look shorter. A clear query usually helps both human readers and the optimizer grasp intent. Change queries only when backed by cost evidence, and verify semantics remain unchanged.

## 11. Checklist on Relational Algebra and Optimization

1. What are the input relations, attributes, and domains?
2. Does the query need selection, projection, join, union, difference, or grouping?
3. Should duplicates be retained or removed?
4. Do conditions involve `NULL`, outer joins, ordering, or `LIMIT`?
5. Can selection or projection be pushed down earlier?
6. Are there multiple equivalent join orders, and which plan reduces intermediate data?
7. Which statistics and constraints is the optimizer using to estimate cardinality?
8. Does the physical plan use scans, indexes, nested-loop, hash, or sort-merge?
9. Do actual row counts differ substantially from estimates?
10. Have post-optimization results been verified on boundary cases?

Relational algebra provides a mathematical language to express data operations and prove equivalent rewrites. Through it, a DBMS separates query intent from execution mechanics, transforms logical plans, and selects appropriate physical algorithms. Understanding these operations and their semantic boundaries helps developers write clear queries, evaluate plans rigorously, and avoid optimizations that alter results.
