# Theta Join and Equijoin

> **Chapter:** Relational Algebra  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexes, as well as principles of selection, joining, and data warehouse operations.

## 1. Why Are Joins Needed?

In a sales database, customer names are stored in the `customers` table, while individual order details reside in the `sales_orders` table. Organizing data this way avoids repeating customer names and details across every order. However, when displaying a list of orders alongside the buyer's name, we need to **combine tuples from two relations based on a condition**.

The question is not just "put two tables side by side". We must determine:

- Which pairs of rows are actually related?
- Does the matching condition necessarily have to be **equality**?
- Can one row on the left match multiple rows on the right?
- If there is no matching row, what does the result look like?
- With `NULL` values, how is the comparison condition evaluated?
- Do the relational algebra result and the SQL query have the same semantics regarding duplicate records?

Two important joins in this chapter are:

1. **Conditional join**, commonly called **theta join** or **θ-join**, denoted \(R\bowtie_{\theta}S\): keeps only pairs of tuples from both relations satisfying condition \(\theta\).
2. **Equijoin**: a special case of conditional join where the matching condition is **equality**, or a conjunction of multiple equalities between attributes.

In SQL, both join styles are commonly written using `INNER JOIN ... ON ...`; what determines which case they fall into is the **expression inside `ON`**.

### Learning Objectives

After completing this lesson, you can:

1. State the definitions of theta join and equijoin accurately in relational algebra.
2. Express a join expression as **Cartesian product plus selection** and reason about resulting tuple counts.
3. Read and write the notation \(R\bowtie_{\theta}S\), explaining conditions using `=`, `<`, `>`, and other comparisons.
4. Write `INNER JOIN ... ON ...` for equijoins, non-equi joins, and compound-condition joins.
5. Distinguish equijoin, natural join, `JOIN ... USING`, Cartesian product, and outer join.
6. Predict results when there are multiple matching tuples, no matching tuples, or `NULL` values.
7. Understand the relationship between primary keys, foreign keys, join conditions, cardinality, and query performance.
8. Identify common errors, test queries, and complete exercises using runnable PostgreSQL datasets.

## 2. Review of Relations, Tuples, and Foundational Operations

In the relational model:

- A **relation** is a set of *tuples* sharing the same attribute structure.
- A **tuple** roughly corresponds to a row in the tabular view.
- An **attribute** roughly corresponds to a column.
- A **relation schema** defines the names and domains of attributes.
- **Degree/arity** is the number of attributes of a relation.
- **Cardinality** of a relation is the number of tuples in the relation.

Relational algebra applies operators over relations to produce a resulting relation. Three operations are especially helpful for understanding JOIN:

| Operation | Notation | Effect |
|---|---|---|
| Cartesian product | \(R\times S\) | Pairs **every** tuple of \(R\) with **every** tuple of \(S\) |
| Selection | \(\sigma_{\theta}(R)\) | Keeps tuples of \(R\) satisfying condition \(\theta\) |
| Projection | \(\pi_{A,B}(R)\) | Keeps only required attributes; under set algebra, removes duplicate tuples |

For example, with \(3\) customers and \(4\) orders, \(R\times S\) has \(3\times4=12\) tuple pairs before filtering. Most pairs **have no business relationship** because the order does not belong to the corresponding customer.

Conditional join **combines** the pairing step and the filtering step into a single expression:

\[
R\bowtie_{\theta}S
\;=\;\sigma_{\theta}(R\times S).
\]

This identity is the conceptual definition of theta join in classical relational algebra. It **does not mean** the SQL engine must physically construct all of \(R\times S\) and then filter it. The query optimizer usually selects a more efficient execution algorithm.

### 2.1. Duplicate Attribute Names Must Be Clearly Distinguished

If both relations share an attribute `customer_id`, when combining them one must specify which side's attribute is referenced. In relational algebra, the rename operator \(\rho\) can be used; in SQL, **table aliases** like `c` and `o` are commonly used:

```sql
SELECT c.customer_id, o.customer_id
FROM customers AS c
CROSS JOIN sales_orders AS o;
```

Those two columns have the same logical name yet belong to **two different sources**. When writing join expressions, we write \(\text{c.customer\_id}=\text{o.customer\_id}\), not an ambiguous equals sign between undistinguished columns.

## 3. Running Sample Dataset

Statements in this lesson use **PostgreSQL**. Basic JOIN syntax exists across many DBMSs, though table creation syntax, types, `RETURNING`, functions, and optimization strategies may vary.

### 3.1. Customers Table

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi');
```

Data:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

### 3.2. Orders Table

```sql
CREATE TABLE sales_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELED'))
);

INSERT INTO sales_orders
    (order_id, customer_id, total_amount, status)
VALUES
    (101, 1, 120000.00, 'PAID'),
    (102, 1, 220000.00, 'DRAFT'),
    (103, 2,  60000.00, 'PAID'),
    (104, 2, 150000.00, 'PAID');
```

Data:

| order_id | customer_id | total_amount | status |
|---:|---:|---:|---|
| 101 | 1 | 120.000 | PAID |
| 102 | 1 | 220.000 | DRAFT |
| 103 | 2 | 60.000 | PAID |
| 104 | 2 | 150.000 | PAID |

Here **An has two orders**, **Bình has two orders**, and **Chi has no orders**. Column `sales_orders.customer_id` is a foreign key pointing to `customers.customer_id` and is `NOT NULL`, so every existing order must belong to a valid customer.

### 3.3. Discount Tiers Table

We add a relation to illustrate **non-equi** join conditions. Each tier applies to a half-open monetary interval \([\text{min\_amount},\text{max\_amount})\):

```sql
CREATE TABLE discount_tiers (
    tier_id INTEGER PRIMARY KEY,
    min_amount NUMERIC(12, 2) NOT NULL,
    max_amount NUMERIC(12, 2) NOT NULL,
    discount_pct NUMERIC(5, 2) NOT NULL,
    CHECK (min_amount >= 0),
    CHECK (max_amount > min_amount),
    CHECK (discount_pct BETWEEN 0 AND 100)
);

INSERT INTO discount_tiers
    (tier_id, min_amount, max_amount, discount_pct)
VALUES
    (1,      0.00, 100000.00,  0.00),
    (2, 100000.00, 200000.00,  5.00),
    (3, 200000.00, 500000.00, 10.00);
```

| tier_id | min_amount | max_amount (exclusive upper bound) | discount_pct |
|---:|---:|---:|---:|
| 1 | 0 | 100.000 | 0 |
| 2 | 100.000 | 200.000 | 5 |
| 3 | 200.000 | 500.000 | 10 |

**Assumption:** the three intervals above do not overlap. `CHECK (max_amount > min_amount)` checks only **a single row**, without preventing intervals across **different rows** from overlapping or leaving gaps. This lesson only uses valid sample data; a later section explains the risk when a join condition matches multiple tiers.

## 4. What Is a Conditional Join (Theta Join)?

Given two relations \(R\) and \(S\) and a condition \(\theta\) defined over their attributes, the **conditional join** (theta join) is:

\[
R\bowtie_{\theta}S
=\{\,r\mathbin{\|}s\mid r\in R,\;s\in S,\;\theta(r,s)\text{ holds}\,\}.
\]

Here \(r\mathbin{\|}s\) denotes concatenating the attribute components of the two tuples, renaming as needed to avoid column ambiguity. Condition \(\theta\) can be:

- An equality: \(R.a=S.b\).
- An inequality: \(R.a<S.b\), \(R.a>S.b\), \(R.a\ne S.b\).
- A compound condition combined with `AND`/`OR` in extended notation.
- A multi-attribute condition, e.g., \(R.a=S.b\land R.c<S.d\).

In the basic definition of theta join, \(\theta\) is typically a **comparison operator** from \(\{=,\ne,<,\le,>,\ge\}\). In practical SQL, the `ON` condition can be a **complex boolean expression**, provided it is supported by the DBMS.

### 4.1. The Term "Theta" Does Not Mean Always Using Inequality

"Conditional join" (theta join) is a **broad family of joins**. **Equijoin is a special case of conditional join**, not a completely separate operation.

Classification:

```text
Conditional join (theta join)
├── Equijoin: c.customer_id = o.customer_id
├── Non-equi join: o.amount >= t.min_amount ...
└── Mixed join: a.id = b.id AND a.time < b.time
```

Do not interpret "theta join is only a join using `<` or `>`". If the expression uses `=`, it still belongs to theta join while being called more specifically an **equijoin**.

### 4.2. The Result Is Pairs Satisfying the Condition

With the sample data, consider:

\[
\text{CUSTOMERS}
\bowtie_{\text{c.customer\_id}=\text{o.customer\_id}}
\text{SALES\_ORDERS}.
\]

There are 12 tuple pairs possible from the Cartesian product, yet only four pairs satisfy equality:

| customer_id in customers | customer_name | order_id | customer_id in sales_orders |
|---:|---|---:|---:|
| 1 | An | 101 | 1 |
| 1 | An | 102 | 1 |
| 2 | Bình | 103 | 2 |
| 2 | Bình | 104 | 2 |

No pair contains Chi because there is currently no order with `customer_id = 3`.

### 4.3. A Theta Join Can Yield 0, 1, or Many Matches for One Tuple

For a tuple \(r\in R\), condition \(\theta\) may match:

- Zero tuples of \(S\).
- Exactly one tuple of \(S\).
- Multiple tuples of \(S\).

Looking at the table data, An matches two orders; Bình matches two orders; Chi matches none. The join rule **does not force every customer to appear only once**.

## 5. Equijoin

An **equijoin** is a theta join whose condition matches attributes of two relations using **equality**:

\[
R\bowtie_{R.a=S.b}S.
\]

It can also use a conjunction of multiple equality conditions:

\[
R\bowtie_{R.a=S.b\;\land\;R.c=S.d}S.
\]

Equijoins are very common because relational databases typically model links using **primary keys/foreign keys** or attributes sharing a business domain.

### 5.1. Writing Equijoin in SQL

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.total_amount
FROM customers AS c
INNER JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | customer_name | order_id | total_amount |
|---:|---|---:|---:|
| 1 | An | 101 | 120.000 |
| 1 | An | 102 | 220.000 |
| 2 | Bình | 103 | 60.000 |
| 2 | Bình | 104 | 150.000 |

**Note:** `INNER JOIN` keeps only pairs where the `ON` condition is **true**. Chi has no matching order and therefore does not appear. To keep customers who have not placed orders, one must consider `LEFT JOIN`—an outer join mechanism, not a pure equijoin in terms of inner-join output.

### 5.2. Equijoin Does Not Automatically Drop Duplicate Key Columns

In the logical result of \(R\bowtie_{R.a=S.b}S\), **both attributes \(R.a\) and \(S.b\)** can be retained, even though their values are equal in every selected pair.

Illustrative SQL:

```sql
SELECT
    c.customer_id AS customer_id_from_customers,
    o.customer_id AS customer_id_from_orders,
    o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

The result has **two customer ID columns**, equal in value on every row yet originating from two source tables. **Do not confuse equijoin with natural join**: natural join has semantics that automatically identify identically named columns and present join columns differently in the result.

In practice, explicitly select the columns to return via `SELECT ...` rather than defaulting to `SELECT *` across multiple tables with overlapping column names.

### 5.3. Equality Conditions Do Not Necessarily Use PK/FK

For example, joining two tables on `country_code`, `department_code`, or a version code is still an equijoin if `=` is used. However, **equality does not guarantee one-to-one matching**: if each side has many rows with the same code, one row on the left can match many rows on the right.

Only `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` constraints, and data distribution allow reasoning reliably about matched row counts.

## 6. From Cartesian Product and Selection to Equijoin

The equijoin expression:

\[
C\bowtie_{\text{C.customer\_id}=\text{O.customer\_id}}O
\]

can be written as:

\[
\sigma_{\text{C.customer\_id}=\text{O.customer\_id}}(C\times O),
\]

where \(C\) and \(O\) are two relations with clearly named/renamed attributes.

### 6.1. Cartesian Product Creates 12 Pairs

```sql
SELECT
    c.customer_id AS c_id,
    o.order_id,
    o.customer_id AS o_customer_id
FROM customers AS c
CROSS JOIN sales_orders AS o
ORDER BY c.customer_id, o.order_id;
```

Three customers times four orders yields **12 rows**, regardless of which customer owns which order. That is the Cartesian product result.

### 6.2. Selection Keeps Only Valid Pairs

```sql
SELECT
    c.customer_id AS c_id,
    o.order_id,
    o.customer_id AS o_customer_id
FROM customers AS c
CROSS JOIN sales_orders AS o
WHERE c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has **4 rows**, identical to the equijoin in Section 5. Writing directly with `JOIN ... ON ...` usually **states intent more clearly**:

```sql
SELECT
    c.customer_id AS c_id,
    o.order_id,
    o.customer_id AS o_customer_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

With **INNER JOIN**, an `ON` condition and an equivalent `WHERE` filter condition can generally be transformed symmetrically in semantics. However, **never apply this unconditionally to OUTER JOIN**, where condition placement can change which rows are preserved.

### 6.3. Projection Selects Needed Attributes

If only customer name and order number are needed:

\[
\pi_{\text{customer\_name},\text{order\_id}}
\left(
C\bowtie_{\text{C.customer\_id}=\text{O.customer\_id}}O
\right).
\]

SQL:

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

The result is `(An,101)`, `(An,102)`, `(Bình,103)`, `(Bình,104)`. We have separated three functions: **combining sources, filtering matching pairs, and selecting output attributes**.

## 7. Non-Equi Theta Join: Matching Orders to Discount Tiers

Not every relation is joined on a key. We want to assign a **discount tier** based on order total amount.

Each tier is defined by a half-open interval:

\[
\text{min\_amount}\le\text{total\_amount}<\text{max\_amount}.
\]

We perform a theta join with **two inequality conditions**:

```sql
SELECT
    o.order_id,
    o.total_amount,
    t.tier_id,
    t.discount_pct
FROM sales_orders AS o
JOIN discount_tiers AS t
    ON o.total_amount >= t.min_amount
   AND o.total_amount <  t.max_amount
ORDER BY o.order_id;
```

Result:

| order_id | total_amount | tier_id | discount_pct |
|---:|---:|---:|---:|
| 101 | 120.000 | 2 | 5 |
| 102 | 220.000 | 3 | 10 |
| 103 | 60.000 | 1 | 0 |
| 104 | 150.000 | 2 | 5 |

This is a conditional join because each order matches a row in `discount_tiers` when **its value falls inside the range**. No pair of equal keys exists between the two tables in this join condition.

### 7.1. Why Use Half-Open Intervals?

Suppose two tiers meet at 100.000:

- Tier 1 applies for \(0\le x<100000\).
- Tier 2 applies for \(100000\le x<200000\).

When an order has total **exactly 100.000**, it matches **only Tier 2**.

If written as:

```sql
ON o.total_amount BETWEEN t.min_amount AND t.max_amount
```

then `BETWEEN` includes **both endpoints** in SQL. With contiguous segments `[0,100000]` and `[100000,200000]`, an order of 100.000 will match **two tiers**. This is a **boundary condition bug**, not an SQL optimizer bug.

### 7.2. Controlling Overlapping Intervals and Gaps

If `discount_tiers` has two overlapping intervals, **one order can match multiple tiers**. If there is an uncovered gap, an order can **match no tier** and disappear from an `INNER JOIN`.

A data rule such as "every valid amount must match exactly one tier" must be protected through interval structure design, appropriate constraints/governance, and testing. `CHECK (max_amount > min_amount)` only protects endpoint ordering **within a single row**, without preventing overlaps across rows.

This is a practical example showing that **theta join can match based on value domains**, not only keys.

### 7.3. Distinguishing Tier Lookup from Pricing Policy Application

A real discount program may also depend on customer ID, order status, time, product type, or priority among promotions. A simple theta join only finds **rows satisfying the condition**, without resolving policies such as "if two promotions apply, pick the highest priority". Precedence rules must be documented and implemented explicitly.

## 8. Theta Join with Less-Than, Greater-Than, and Not-Equal Conditions

We can join a relation with **itself** when comparing tuples within the same dataset. Two aliases must be used to represent the two roles.

### 8.1. Finding Pairs of Orders Ordered by Total Amount

```sql
SELECT
    a.order_id AS lower_order_id,
    a.total_amount AS lower_amount,
    b.order_id AS higher_order_id,
    b.total_amount AS higher_amount
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.total_amount < b.total_amount
ORDER BY a.total_amount, b.total_amount;
```

Because the four orders have four distinct totals (60.000, 120.000, 150.000, 220.000), every pair of distinct orders appears **once in the low → high direction**. There are \(4\times 3/2=6\) pairs:

| lower_order_id | higher_order_id |
|---:|---:|
| 103 | 101 |
| 103 | 104 |
| 103 | 102 |
| 101 | 104 |
| 101 | 102 |
| 104 | 102 |

There is no pair `(101,101)` because a value is not strictly less than itself; nor is there a reversed pair like `(101,103)` if 101's amount exceeds 103's.

This is a **self theta join** with condition `<`.

### 8.2. Adding an Equality Condition

To compare only **two orders belonging to the same customer**, add equality on customer ID:

```sql
SELECT
    a.customer_id,
    a.order_id AS cheaper_order_id,
    b.order_id AS more_expensive_order_id
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.customer_id = b.customer_id
   AND a.total_amount < b.total_amount
ORDER BY a.customer_id, a.order_id;
```

Result:

| customer_id | cheaper_order_id | more_expensive_order_id |
|---:|---:|---:|
| 1 | 101 | 102 |
| 2 | 103 | 104 |

The condition contains **one equality** and **one less-than**; it can be called a **theta join with a compound condition**, rather than a pure equijoin.

### 8.3. Not-Equal `<>` Can Generate Very Many Pairs

```sql
SELECT a.order_id, b.order_id
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.order_id <> b.order_id;
```

With four distinct IDs, the query creates \(4\times3=12\) **ordered** pairs: both A–B and B–A appear, excluding only A–A. When the goal is each **unordered** pair, `a.order_id < b.order_id` can be used if IDs have a suitable ordering.

In non-equi joins, one must proactively reason about **potential pair explosion**. A syntactically valid condition can still produce far more rows than originally intended.

## 9. Multi-Attribute Equijoin

Not every link is based on **one column**. With a composite key, one must join on **all meaningful components**.

Suppose table `course_offerings` identifies each class offering by `(course_code, semester_code)` and table `registrations` records students enrolling in that exact offering. The join condition needs:

\[
O\bowtie_{
    O.course\_code=R.course\_code\;\land\;
    O.semester\_code=R.semester\_code
}R.
\]

Illustrative SQL independent of the sales data:

```sql
-- Assume two tables exist:
-- course_offerings(course_code, semester_code, title)
-- registrations(learner_id, course_code, semester_code)

SELECT
    r.learner_id,
    o.title,
    o.semester_code
FROM registrations AS r
JOIN course_offerings AS o
    ON r.course_code = o.course_code
   AND r.semester_code = o.semester_code;
```

Both conditions are equalities, so this is a **multi-attribute equijoin**.

If joining only on `course_code` while omitting `semester_code`, a registration from semester A could match an offering in semester B and produce wrong results. **The business key must be fully understood** before writing a JOIN condition.

### 9.1. Rules for Identifying Columns to Join

Check the ERD, schema, or data dictionary for:

- Primary/candidate keys of the referenced table.
- Foreign keys on the child table, including composite FKs.
- Identifier scope: system-wide, per organization, per term, or per batch.
- Are any codes merely display labels that could be changed or reused?

**Do not join solely because two columns share the same name.** Two `code` columns can carry completely different domains and meanings. Conversely, two differently named columns can still participate in the same equijoin if they represent the same logical key.

## 10. Equijoin, Natural Join, and `JOIN ... USING`

Three ways of writing a query may yield the same matching rows in a specific scenario, yet **column selection rules and result structures are not identical**.

### 10.1. Explicit Equijoin with `ON`

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN sales_orders AS o
  ON c.customer_id = o.customer_id;
```

The SQL author **explicitly chooses** the equality condition and output columns. If `SELECT *` is used, both `customer_id` columns from the two tables can appear together.

### 10.2. `JOIN ... USING`

When two tables share a join column **with the same name**, SQL supports:

```sql
SELECT customer_id, customer_name, order_id
FROM customers
JOIN sales_orders USING (customer_id);
```

`USING (customer_id)` corresponds to joining on both `customer_id` columns. In the column list of `SELECT *`, the column used in `USING` appears **once**, unlike `SELECT *` with explicit `JOIN ... ON`.

`USING` is handy when column names match consistently, but cannot express conditions like `o.total_amount >= t.min_amount` from a single column name.

### 10.3. `NATURAL JOIN` Automatically Selects All Columns with Matching Names

```sql
SELECT customer_id, customer_name, order_id
FROM customers
NATURAL JOIN sales_orders;
```

With the sample schema, `customer_id` is the shared column name between the two tables, so matching behaves similarly to `JOIN ... USING (customer_id)`.

However, if a `status` column with the same name is later added to **both tables**, natural join can automatically join on `status` as well, changing results without the query author's intent. If no columns share a name, natural join can become a pairing without an equality condition, potentially producing a Cartesian product depending on product semantics.

**Recommendation for exercises and critical applications:** use `JOIN ... ON ...` with explicit conditions when full control is desired, especially when schemas are still evolving. `NATURAL JOIN` is a concept to understand, not something to use merely because the SQL is shorter.

### 10.4. Comparison Table

| Join / Syntax | How Match Condition Is Chosen | Handling Duplicate Columns |
|---|---|---|
| Theta join \(R\bowtie_\theta S\) | Any allowed condition \(\theta\) | Can retain both sets of attributes |
| Equijoin \(R\bowtie_{R.a=S.b}S\) | Explicit equality condition | Does not automatically drop repeated join attributes |
| `INNER JOIN ... ON ...` | Explicitly specified by developer; equality or non-equi | Determined by `SELECT` list |
| `JOIN ... USING (col)` | Equality on named shared columns | `USING` column appears once in `SELECT *` |
| `NATURAL JOIN` | Equality on **all identically named columns** | Each shared column appears once in `SELECT *` result |

## 11. Distinguishing INNER JOIN and OUTER JOIN

**Classical theta join/equijoin** as shown in previous sections produces only tuple pairs satisfying the condition—corresponding to the idea of an **inner join**.

SQL also provides **outer joins** to preserve rows that find no matching partner:

- `LEFT JOIN`: keeps all rows from the left side.
- `RIGHT JOIN`: keeps all rows from the right side.
- `FULL OUTER JOIN`: keeps unmatched rows on both sides (if supported by DBMS).

Unmatched rows are padded with `NULL` for the opposite side's columns according to outer join rules.

### 11.1. INNER JOIN: Chi Disappears

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
INNER JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has **4 rows for An and Bình**, without Chi.

### 11.2. LEFT JOIN: Chi Still Appears

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id NULLS LAST;
```

Result:

| customer_id | customer_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Bình | 103 |
| 2 | Bình | 104 |
| 3 | Chi | `NULL` |

Chi's row is kept even though the condition matches no order. `NULL` in `order_id` is a **padding value from the outer join**, not meaning a real order with ID NULL exists.

### 11.3. Same Equality Condition, Different JOIN Type

`INNER JOIN ... ON c.customer_id = o.customer_id` and `LEFT JOIN ... ON c.customer_id = o.customer_id` both use **equality comparison** to determine matching pairs, yet **result semantics differ**. When studying equijoins, distinguish:

1. **Matching expression** — equality or non-equality.
2. **Join type** — keep only matching pairs (inner) or also preserve unmatched rows (outer).

## 12. Placement of `ON` vs. `WHERE` Affects OUTER JOIN Results

This is one of the most common SQL mistakes when translating relational algebra conditions into real queries.

### 12.1. Filtering Paid Orders in `WHERE`

```sql
SELECT c.customer_name, o.order_id, o.status
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_name | order_id | status |
|---|---:|---|
| An | 101 | PAID |
| Bình | 103 | PAID |
| Bình | 104 | PAID |

Chi has a row produced by LEFT JOIN with `o.status = NULL`, yet `WHERE o.status = 'PAID'` evaluates to **UNKNOWN** and eliminates that row. Order 102 (DRAFT) is also dropped because the condition is false.

### 12.2. Putting the Status Condition in `ON`

```sql
SELECT c.customer_name, o.order_id, o.status
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
   AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id NULLS LAST;
```

Result:

| customer_name | order_id | status |
|---|---:|---|
| An | 101 | PAID |
| Bình | 103 | PAID |
| Bình | 104 | PAID |
| Chi | `NULL` | `NULL` |

Here `ON` decides which orders qualify to match, while `LEFT JOIN` **still preserves unmatched customers**. If there were a customer with only DRAFT orders, that customer would also appear as one row with NULL order columns.

**Rule of thumb:** with `INNER JOIN`, moving an appropriate condition between `ON` and `WHERE` usually preserves result tuples; with `OUTER JOIN`, it can substantially alter row counts and query meaning.

## 13. `NULL` and Three-Valued Logic in Join Conditions

In SQL, ordinary comparison with `NULL` does not yield a clean TRUE or FALSE, but rather **UNKNOWN**:

| Expression | Truth Value |
|---|---|
| `1 = 1` | TRUE |
| `1 = 2` | FALSE |
| `NULL = 1` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> 1` | UNKNOWN |
| `NULL < 100` | UNKNOWN |

With `INNER JOIN ... ON ...`, only pairs where the `ON` expression evaluates to **TRUE** match. Both `FALSE` and `UNKNOWN` fail to match.

### 13.1. Two Missing Values Do Not Automatically Match as Equal

Suppose two relations have a nullable group code column. With condition:

```sql
ON a.group_code = b.group_code
```

two rows both having `group_code = NULL` **are not considered equal matches**. `NULL = NULL` yields UNKNOWN, not TRUE.

Do not fix this by turning every `NULL` into a dummy code like `'UNKNOWN'` if that causes rows with missing values to falsely match each other in business terms.

### 13.2. NULL-Aware Comparison When Business Rules Truly Require It

PostgreSQL supports:

```sql
SELECT
    (NULL::INTEGER = NULL::INTEGER) AS ordinary_equality,
    (NULL::INTEGER IS NOT DISTINCT FROM NULL::INTEGER)
        AS null_safe_equality;
```

The logical outcomes are `NULL/UNKNOWN` for the first expression and `TRUE` for the second.

In a join query, one can write:

```sql
-- Illustrative only when business rules treat two NULL values as equivalent.
SELECT a.id, b.id
FROM sample_a AS a
JOIN sample_b AS b
    ON a.optional_code IS NOT DISTINCT FROM b.optional_code;
```

This is a **hypothetical** example assuming tables `sample_a` and `sample_b` exist, not a command run on the customer–order dataset. A NULL-aware condition can cause **every row missing a code on one side to pair with every row missing a code on the other side**. Use it only when that is truly the intended semantics.

Syntax support for NULL-safe comparisons varies across DBMSs (for instance, MySQL has the `<=>` operator); verify against the version in use.

### 13.3. Do Not Use `= NULL` to Find Missing Values

```sql
-- Wrong meaning if the goal is finding orders without a customer:
WHERE customer_id = NULL

-- Correct for checking missing values:
WHERE customer_id IS NULL
```

In the sample `sales_orders` table, `customer_id` is also declared `NOT NULL`, so no row can lack a customer ID via valid inserts. However, in other relations with nullable foreign keys, this principle is critical.

## 14. Keys, 1:N Relationships, and Tuple Counts After JOIN

Joins do not automatically guarantee one-to-one or one-to-many cardinality. We must rely on **keys and data constraints**.

With our sample:

- `customers.customer_id` is `PRIMARY KEY`: each customer ID appears once in customers.
- `sales_orders.customer_id` is `FOREIGN KEY NOT NULL`: each order references an existing customer.
- One customer can be referenced by multiple orders: this is a **1:N** relationship.

When joining:

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id;
```

each order matches **exactly one customer** because the valid FK references a unique PK and the FK column is not NULL. Without extra filters, the result has **4 tuples**, equal to the number of existing orders.

However, the reverse direction has no guarantee that "each customer has one order": Chi has 0, An has 2, Bình has 2.

### 14.1. Rough Upper Bound of Theta Join

For two finite relations with \(m\) and \(n\) tuples:

\[
0\le\left|R\bowtie_{\theta}S\right|\le m\cdot n
\]

under set semantics and full distinction of source attributes. If \(\theta\) is never true, the result is 0; if every pair satisfies it, the result can be \(m\cdot n\).

In the example, \(m=3\), \(n=4\), the upper bound is 12, and equijoin on customer key yields 4.

### 14.2. Conditions Without Uniqueness Guarantees Can Explode Row Counts

Suppose a promotional campaigns table has multiple records sharing `country_code`, and customers also have many people in the same country. If a JOIN relies solely on country code, one customer can match many campaigns.

If table A has 100 people with code `VN` and table B has 10 campaigns with code `VN`, the `VN` group alone can create **100 × 10 = 1,000 pairs**. That is not an SQL bug, but a consequence of the join condition.

Verify whether business rules expect **all matching campaigns** or **one campaign by time/priority**, and write complete conditions accordingly.

### 14.3. Multi-Table Joins Can Amplify Aggregations

Suppose:

- A customer has 2 orders.
- Each order has 3 order lines.
- Each order also has 2 payment/log records.

If joining `customers` → `sales_orders` → `order_items` → `payment_events` simultaneously, each order line can be multiplied by the number of payment events. `SUM(order_items.amount)` then risks **double counting**.

If the goal is total amount per customer, aggregate at the proper **per-order** or **per-customer** grain before joining another 1:N relation.

## 15. Set Algebra and SQL with Duplicate Rows

Classical relational algebra usually uses **sets**: a tuple never appears twice in the same relation. Practical SQL usually operates under **bag/multiset semantics** unless deduplication is requested with `DISTINCT` or enforced by constraints.

### 15.1. A Customer Can Appear Multiple Times After JOIN

```sql
SELECT c.customer_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id;
```

SQL result:

```text
customer_id
-----------
1
1
2
2
```

Because An and Bình each have two orders, selecting only `customer_id` does not automatically eliminate rows with identical values.

### 15.2. Use DISTINCT If Each Customer Should Appear Once

```sql
SELECT DISTINCT c.customer_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id;
```

Result:

```text
customer_id
-----------
1
2
```

Projection \(\pi_{\text{customer\_id}}\) in relational algebra under set semantics is closer to `SELECT DISTINCT` than plain `SELECT`.

However, **do not hastily add DISTINCT to hide a bad JOIN**. If a query meant to return one row per order produces multiple rows due to a missing join condition, DISTINCT can mask the root cause while still computing wrong monetary totals and wasting resources.

### 15.3. Counting Customers Who Placed Orders

One can use `COUNT(DISTINCT c.customer_id)` after JOIN, or select customers with at least one order using `EXISTS`:

```sql
SELECT COUNT(*) AS customers_with_orders
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

The result is **2**. `EXISTS` expresses the question "is there at least one matching row" and does not multiply customer rows for someone with multiple orders. Conceptually this is a **semi-join**; `EXISTS` itself is not an equijoin producing columns from the right table.

## 16. Join Forms Often Confused with Theta Join

### 16.1. CROSS JOIN

`CROSS JOIN` creates a Cartesian product **without a join condition**. With 3 × 4 data, it returns 12 rows. It differs from an inner theta join with a filtering condition, though it serves as the conceptual step defining theta join.

### 16.2. SELF JOIN

Self join simply means joining **a table with itself**, using two different aliases. The condition can still be an equijoin, a non-equi theta join, or an outer join.

```sql
SELECT a.order_id, b.order_id
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.total_amount < b.total_amount;
```

This is both a **self join** and a **non-equi theta join**. The two terms describe **two different classification dimensions**.

### 16.3. SEMI-JOIN and ANTI-JOIN

When only existence needs to be checked, `EXISTS` can be used:

```sql
-- Customers with at least one order.
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

When wanting customers **without** orders, use `NOT EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

The second query returns only **Chi (ID 3)**. This pattern is conceptually called an anti-join. It differs from inner join because the goal is retrieving tuples **having no matching pair**.

### 16.4. Relational Division

When the requirement is "customers who bought **all** products in a required set", that is no longer a simple join question. Relational algebra has **division** for "for all" questions, while SQL usually uses nested `NOT EXISTS` or grouping with appropriate rules.

Seeing two related tables does not mean every problem is solved by a single equijoin.

## 17. Performance and JOIN Execution Strategies

Writing \(R\bowtie_\theta S=\sigma_\theta(R\times S)\) is a **semantic formula**, not a mandatory execution plan. The DBMS can:

- Read the smaller input first.
- Push `WHERE` filters down near source tables.
- Use indexes to locate matching rows.
- Choose join order among multiple tables.
- Use different join algorithms.
- Never physically materialize the full Cartesian product.

### 17.1. Three Common Algorithm Families

| Algorithm Family | Idea | Common Suitable Scenarios |
|---|---|---|
| **Nested-loop join** | For each input tuple, search for matching tuples on the other side | Small sets, index lookups, or non-equi conditions |
| **Hash join** | Build a hash table on one side, probe keys from the other side | Equijoin on sufficiently large datasets with suitable conditions/types |
| **Merge join** | Scan two streams already sorted by join key | Equijoin on sorted data, sometimes beneficial for large relations |

These algorithms are high-level descriptions. A DBMS may support multiple variants, comparison-type restrictions, or exploit additional conditions. **Never assert "equijoin is always hash join" or "theta join is always nested-loop".** The optimizer relies on statistics, predicates, data distribution, indexes, configuration, and cost.

### 17.2. Indexes for Foreign-Key Equijoins

Example:

```sql
CREATE INDEX idx_sales_orders_customer_id
    ON sales_orders (customer_id);
```

In PostgreSQL, primary key `customers.customer_id` is typically backed by a unique index; however, **declaring an FK does not automatically create an index on the child table**. An index on `sales_orders.customer_id` can help look up orders by customer and assist some join strategies, especially when the orders table is large. That does not mean the DBMS always uses that index in every query.

### 17.3. Range Join Conditions Have Different Characteristics from Equality Joins

A range theta join:

```sql
ON o.total_amount >= t.min_amount
AND o.total_amount < t.max_amount
```

has no single equality key to probe a hash table like an equijoin on `customer_id`. If the discount tiers table is tiny, the DBMS can scan tiers very cheaply; if there are millions of time ranges/intervals, specialized range data types, specialized indexes, query strategies, and non-overlapping constraints are needed.

**Key takeaway:** optimization depends on size, data distribution, and condition type—not just rewriting `JOIN` into a shorter syntax.

### 17.4. Using EXPLAIN to Inspect Plans

```sql
EXPLAIN
SELECT
    c.customer_name,
    o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

`EXPLAIN` shows the plan PostgreSQL estimates, displaying table scan nodes, filter nodes, and join nodes; specific plans vary with data, statistics, and configuration.

When actual execution measurement is needed, PostgreSQL provides `EXPLAIN ANALYZE`, yet **it runs the query**. For sample `SELECT`s this is usually safe in a test environment; for write-effect DML statements, extreme caution and proper procedures are required.

### 17.5. Signs of a Problematic JOIN

- Row counts after JOIN **multiply unexpectedly**.
- The result set contains unrelated record pairs.
- `SUM` calculations inflate after adding a new JOIN.
- A join condition uses type casts or functions on columns in a way that hinders index usage.
- Statistics on distinct values/NULLs are stale.
- The query accidentally uses `CROSS JOIN` or misses `ON`.
- Many `OR` conditions hinder estimation and execution.

Fix these by reviewing **JOIN semantics, keys, cardinality, index choices, and actual plans**, not merely trying to force an algorithm.

## 18. Process for Writing the Right JOIN from Business Requirements

When given the request "list orders along with customer name and discount tier", proceed as follows:

### Step 1. Identify the **Result Grain**

Should each row represent **one order** or one customer? Here we want each row to represent one order.

### Step 2. Identify the Base Table and Participating Relations

- `sales_orders` contains orders.
- `customers` contains customer names.
- `discount_tiers` contains monetary range policy.

### Step 3. Write Join Conditions from Data Rules

- Equijoin: `o.customer_id = c.customer_id`.
- Range join: `o.total_amount >= t.min_amount AND o.total_amount < t.max_amount`.

### Step 4. Check How Many Rows Each Order Matches

- `customers.customer_id` is PK, so each order has **exactly one** valid customer.
- `discount_tiers` must ensure intervals do not overlap and cover the intended range; otherwise an order may match **0 or multiple tiers**.

### Step 5. Choose Join Type Based on Row-Preservation Needs

If out-of-range orders must still appear, use `LEFT JOIN discount_tiers` instead of `INNER JOIN`; then decide how to handle missing tiers. If every order must have a valid tier by policy, investigate data errors or entry rules rather than silently dropping them.

### Step 6. Write SQL and Verify Results

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.total_amount,
    t.tier_id,
    t.discount_pct
FROM sales_orders AS o
JOIN customers AS c
    ON o.customer_id = c.customer_id
JOIN discount_tiers AS t
    ON o.total_amount >= t.min_amount
   AND o.total_amount <  t.max_amount
ORDER BY o.order_id;
```

Result on the sample dataset:

| order_id | customer_name | total_amount | tier_id | discount_pct |
|---:|---|---:|---:|---:|
| 101 | An | 120.000 | 2 | 5 |
| 102 | An | 220.000 | 3 | 10 |
| 103 | Bình | 60.000 | 1 | 0 |
| 104 | Bình | 150.000 | 2 | 5 |

### Step 7. Test Edge Cases and Invalid Data

Test exact amounts like `100000`, `200000`, amounts outside all intervals, overlapping tiers, customers with no orders, and nullable values if the model allows them.

If a query is expected to return **one row per order** yet returns two rows for one order, check **uniqueness of matched pairs** before reaching for `DISTINCT`.

## 19. Common Mistakes

**"Theta join and equijoin are two completely unrelated types."** No. Equijoin is a **special case of theta join** when the condition uses equality.

**"Conditional join means necessarily using `<` or `>`."** No. Equality is also a theta condition; moreover `ON` can use multiple combined conditions.

**"JOIN means pairing all rows and returning everything."** No. `CROSS JOIN` performs a Cartesian product; `INNER JOIN ... ON` keeps only pairs satisfying the condition.

**"Seeing a 1:N crow's foot means after JOIN there will be a fixed N rows."** No. N means "potentially many", not a fixed number; actual row count depends on data.

**"If two tables both have a `code` column, just join on code."** Identical names do not guarantee identical meanings. Check domains, keys, and business relationships.

**"Equijoin automatically merges the two equal key columns."** Explicit equijoin can keep both columns; natural join/`USING` has different semantics for join columns in output.

**"`NATURAL JOIN` is always safe because it finds keys automatically."** It picks **all identically named columns**, without understanding business keys; when schemas change, results can change silently.

**"Every INNER JOIN returns at most as many rows as the left table."** False. One left row can match many right rows, or vice versa. Cardinality depends on conditions and constraints.

**"`NULL = NULL` is TRUE so two rows with unknown codes still match."** False. Ordinary comparison produces UNKNOWN; inner join does not keep that pair.

**"Moving a `WHERE` condition into `ON` never changes results."** This is false for outer joins. Filter placement determines whether unmatched rows are still kept.

**"Use `BETWEEN` for all monetary intervals."** `BETWEEN` includes both upper and lower bounds, which can cause two tiers to match at boundaries of contiguous intervals.

**"Adding `DISTINCT` fixes a duplicate-producing JOIN."** No. DISTINCT can hide wrong JOIN conditions, lose information, and fail to fix multiplied aggregations.

**"Hash join is always faster than nested loop."** No. The optimizer picks plans based on data, indexes, conditions, and cost; use `EXPLAIN`/actual measurement.

## 20. Practice Exercises

Use the three sample tables from Section 3 and do not modify data unless the prompt asks. Predict results **before** running SQL.

### Exercise 1. Classify Joins

Which conditions are equijoin, non-equi theta join, or mixed theta join?

1. `a.customer_id = b.customer_id`.
2. `a.score >= b.threshold`.
3. `a.customer_id = b.customer_id AND a.created_at < b.deadline`.
4. `a.term = b.term AND a.course_id = b.course_id`.

*Answer:* (1) equijoin; (2) non-equi theta join; (3) mixed-condition theta join; (4) multi-attribute equijoin. All fall under the broad concept of conditional join.

### Exercise 2. How Many Pairs in the Cartesian Product?

There are 3 customers and 4 orders. How many rows does `CROSS JOIN` return before filtering?

*Answer:* \(3\times4=12\) rows.

### Exercise 3. How Many Rows Does Equijoin on customer_id Return?

Joining `customers` with `sales_orders` on `customer_id`, list the `(customer_name, order_id)` pairs.

*Answer:* **4 pairs**: `(An,101)`, `(An,102)`, `(Bình,103)`, `(Bình,104)`. Chi has no matching order.

### Exercise 4. Does Chi Appear in INNER JOIN?

A customer has `customer_id = 3` and no orders. Should we expect them to appear in an `INNER JOIN` query?

*Answer:* No. To retain customers without orders, use `LEFT JOIN` with `customers` on the left, or write a separate query matching the goal.

### Exercise 5. Why Do Range Conditions Use an Exclusive Upper Bound?

With tiers `[0,100000)` and `[100000,200000)`, which tier does an order with `total_amount = 100000` match?

*Answer:* Only the second tier if the condition is `amount >= min_amount AND amount < max_amount`. Using `BETWEEN` on contiguous min/max columns can match two tiers.

### Exercise 6. Less-Than Self Join

There are four orders with totals 60, 120, 150, and 220 thousand, all distinct. How many pairs does a self join with `a.total_amount < b.total_amount` produce?

*Answer:* \(\binom{4}{2}=6\) pairs in the lower-price → higher-price direction.

### Exercise 7. Adding Same-Customer Condition

What `order_id` pairs does a self join with `a.customer_id = b.customer_id AND a.total_amount < b.total_amount` produce?

*Answer:* `(101,102)` for customer 1 and `(103,104)` for customer 2.

### Exercise 8. Filtering PAID in LEFT JOIN

Predict the difference between:

```sql
-- Query A:
SELECT c.customer_name, o.order_id
FROM customers c
LEFT JOIN sales_orders o
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';

-- Query B:
SELECT c.customer_name, o.order_id
FROM customers c
LEFT JOIN sales_orders o
  ON c.customer_id = o.customer_id AND o.status = 'PAID';
```

*Answer:* A returns 3 rows for An (101) and Bình (103,104), without Chi. B returns those PAID rows **plus one row for Chi with NULL order_id**, because LEFT JOIN keeps customers who have no matching PAID order.

### Exercise 9. Does Equijoin Merge Key Columns?

How many `customer_id` columns can `SELECT * FROM customers c JOIN sales_orders o ON c.customer_id = o.customer_id` contain in the result?

*Answer:* Both columns from the two tables can appear. Use an explicit `SELECT` list, or `JOIN ... USING (customer_id)` when suitable so the join column appears once in `SELECT *`.

### Exercise 10. Both Tables Have `status`

If a `status` column is added to `customers` while still using `NATURAL JOIN sales_orders`, what is the risk?

*Answer:* Natural join automatically adds an equality condition on the identically named `status` column; it may unexpectedly drop valid customer–order pairs. Explicit `JOIN ... ON c.customer_id = o.customer_id` should be used.

### Exercise 11. NULL in Equality Condition

Given `a.ref_code = NULL` and `b.ref_code = NULL`. Does `a.ref_code = b.ref_code` match the two rows in an INNER JOIN?

*Answer:* No. The result is UNKNOWN, not TRUE.

### Exercise 12. Joining on a Composite Key

`enrollments` has `(course_code, semester_code)` referencing `course_offerings`. Why can a JOIN solely on `course_code` be wrong?

*Answer:* A course may be offered across multiple semesters. Omitting `semester_code` causes one enrollment to match multiple unrelated class offerings, multiplying rows and corrupting data.

### Exercise 13. Counting Customers with Orders

`SELECT c.customer_id FROM customers c JOIN sales_orders o ...` returns 4 rows with `1,1,2,2`. How many **distinct** customers placed orders?

*Answer:* **2**. `DISTINCT`, `COUNT(DISTINCT c.customer_id)`, or `EXISTS` can be used depending on the required output shape.

### Exercise 14. Choosing Join Type to View Customers Without Orders

Write SQL to retrieve names of customers **with no orders** on the sample dataset.

*Reference answer:*

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Result: **Chi (ID 3)**. `LEFT JOIN` followed by `WHERE o.order_id IS NULL` can also be used, as `order_id` is a non-NULL PK.

### Exercise 15. When Join Produces Multiple Discount Tiers

An order totals 150.000. In the tiers table, tier A is `[100000,200000)` and tier B is `[140000,250000)`. How many rows does a range theta join return for that order?

*Answer:* **2 rows**, because 150.000 falls in both intervals. Non-overlapping constraints or a tier-selection policy must be addressed, not merely adding `DISTINCT`.

### Exercise 16. Reading Plans and Indexes

On a large `sales_orders` table, many queries join from customers to orders using `customer_id`. Which index could be useful and is the DBMS forced to use it always?

*Answer:* An index `sales_orders(customer_id)` can help queries looking up orders by customer, yet does not force the DBMS to use it in every plan. Check `EXPLAIN`, statistics, and workload; primary key `customers.customer_id` is backed by an appropriate index per PostgreSQL implementation.

## 21. Checklist When Reading or Writing a Join

- [ ] Identified **what one result row represents** (customer, order, line item, object pair).
- [ ] Identified **both relations and the role** of each side.
- [ ] Join condition has clear business meaning, not just matching column names.
- [ ] Classified condition as **equality**, **non-equality**, or mixed.
- [ ] For composite keys, used **all required components**.
- [ ] Decided **INNER** vs. **OUTER** depending on whether unmatched rows must be kept.
- [ ] Accounted for `NULL` and UNKNOWN in columns participating in the condition.
- [ ] For value intervals, defined open/closed bounds and avoided overlapping intervals.
- [ ] Predicted whether **each left row matches 0, 1, or multiple right rows**.
- [ ] Predicted output row counts and tested when duplicates exist.
- [ ] Did not use `DISTINCT` to mask missing JOIN conditions.
- [ ] `COUNT` and `SUM` after JOIN are not multiplied by another one-to-many relationship.
- [ ] `SELECT` column list is explicit and duplicate column names are distinguished.
- [ ] Distinguished `ON` from `WHERE`, especially in `LEFT JOIN`.
- [ ] Evaluated indexes, plans, resources, and performance if datasets are large.

## 22. Key Takeaways

- **Theta join (conditional join)** is defined by \(R\bowtie_{\theta}S=\sigma_{\theta}(R\times S)\): pairing tuples satisfying \(\theta\).
- **Equijoin** is a special case of theta join where the condition is one or more **equalities**.
- **Non-equi joins** use `<`, `<=`, `>`, `>=`, `<>`, or domain/range conditions; they can be combined with equality conditions.
- **Equijoin does not automatically remove duplicate join attributes**; `JOIN ... USING` and `NATURAL JOIN` have different shared-column output semantics.
- **INNER JOIN** keeps only pairs where `ON` is TRUE; **OUTER JOIN** also keeps unmatched rows on the preserved side.
- **NULL does not equal NULL** under the ordinary `=` operator in SQL; understand three-valued logic and use NULL-aware comparisons only if business rules truly require it.
- **Row count after JOIN** depends on conditions, keys, uniqueness, and data; it can be 0, fewer than, equal to, or greater than input row counts.
- **Classical relational algebra uses sets**, whereas SQL is typically a multiset; `SELECT DISTINCT` removes duplicate rows when appropriate.
- **Syntactically valid JOIN does not guarantee business correctness**: check grain, key scope, boundary values, chronological order, and extra conditions.
- **The optimizer does not necessarily build a physical Cartesian product**; algorithms and indexes should be evaluated using data, statistics, and actual execution plans.

Understanding conditional joins and equijoins lets you turn linking rules between relations into clear algebraic expressions, write accurate SQL, and anticipate cases where one row matches many rows, matches none, or is affected by `NULL`. This is an important foundation for learning other joins, multi-table queries, SQL optimization, and protecting data semantics in a database management system.
