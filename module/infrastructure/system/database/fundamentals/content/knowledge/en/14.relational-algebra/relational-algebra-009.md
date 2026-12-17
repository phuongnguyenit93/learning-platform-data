# Division and the Problem of Finding Entities Satisfying All Conditions

An e-commerce platform wants to find **customers who have purchased all products in a required list**. A school wants to find **students who have completed all courses in a curriculum**. An enterprise wants to find **suppliers able to serve all branches in a selected region**.

What these three questions have in common is the word **"all"**. This is not a single-condition filter: an entity qualifies only if it **misses none of the requirements**. In **relational algebra**, this query pattern is modeled by **relational division**, denoted `÷`.

This lesson belongs to the **Relational Algebra** chapter of the **DATABASE_FUNDAMENTALS** course. Division demonstrates how to turn a business requirement into set operations, connecting with the relational model, keys and integrity constraints, basic SQL, indexes, and query evaluation on a database management system.

## 1. Learning Objectives

After this lesson, learners can:

1. Recognize the **"entities satisfying all conditions"** pattern and distinguish it from "satisfying at least one condition".
2. Explain the semantics of `R(X,Y) ÷ S(Y)` using sets and the universal quantifier `∀`.
3. Compute division results on sample data, including cases with extra relationships and an empty required set.
4. Express division using **projection**, **Cartesian product**, and **set difference**.
5. Write equivalent SQL using **double `NOT EXISTS`**, `EXCEPT`, and `GROUP BY ... HAVING`.
6. Avoid mistakes with `COUNT(*)`, `COUNT(DISTINCT)`, duplicate records, `NULL`, and candidate entities with no relationships.
7. Distinguish candidate scope, requirement-set scope, and time-scoped relationship data.
8. Evaluate indexing, execution, and testing of queries containing the "every/all" quantifier.

## 2. From "Having One" to "Having All"

Suppose a required list has two products:

~~~text
S = {P1, P2}
~~~

Several customers made purchases:

| Customer | Purchased Products | Bought at least one required product? | Bought **all** required products? |
|---|---|---|---|
| K1 | P1, P2, P3 | Yes | **Yes** |
| K2 | P1 | Yes | No, missing P2 |
| K3 | P1, P2 | Yes | **Yes** |
| K4 | P3, P4 | No | No, missing P1 and P2 |
| K5 | Bought nothing | No | No, missing P1 and P2 |

The result of **"who bought at least one required product?"** is K1, K2, K3. The result of **"who bought all of them?"** is only K1 and K3.

Important points:

- **"All" does not mean "only the required products".** K1 still qualifies despite also buying P3.
- **Transaction count is ignored when the question asks only for presence of each product.** Buying P1 ten times does not substitute for buying P2 once.
- **"Every/all" is always evaluated against a defined required set.** Without specifying the required products, the query lacks complete meaning.

### 2.1. Expressing with Logical Quantifiers

Let:

- `C`: set of customers under consideration.
- `S`: set of required products.
- `Purchased(c, p)`: proposition "customer `c` bought product `p`" holds.

The requirement "customers who bought **every** required product" is:

\[
\{c \in C\mid \forall p\in S,\ Purchased(c,p)\}.
\]

The quantifier `∀` is read as **"for all"**. Changing quantifier order or replacing it with `∃` completely alters the meaning:

- `∀p∈S, Purchased(c,p)`: customer `c` bought **all** required products.
- `∃p∈S, Purchased(c,p)`: customer `c` bought **at least one** required product.
- `∀c∈C, ∃p∈S, Purchased(c,p)`: **every customer** bought **at least one** required product; this is a different question.

### 2.2. Turning "For All" into "No Missing Requirement Exists"

An especially useful logical equivalence:

\[
\forall p\in S,\ Purchased(c,p)
\ \Longleftrightarrow\
\neg\exists p\in S:\neg Purchased(c,p).
\]

In plain English:

> A customer has bought **all** required products when there **does not exist** any required product that the customer **has not bought**.

This is the exact idea behind **double `NOT EXISTS`** in SQL: no missing requirement exists.

## 3. Definition of Division in Relational Algebra

### 3.1. Two Input Relations

Consider two relations with schemas:

~~~text
R(X, Y)
S(Y)
~~~

Here:

- `X` represents **one or more attributes identifying the target entities** to find.
- `Y` represents **one or more attributes describing the condition/requirement**.
- `R` is the relation listing `(x, y)` pairs already satisfied.
- `S` is the relation containing **all required y values**.

**Division** `R ÷ S` returns those `x` values such that **for every** `y` in `S`, the pair `(x, y)` appears in `R`:

\[
R\div S
=\{x\in\pi_X(R)\mid \forall y\in S,\ (x,y)\in R\}.
\]

**The result has schema `X`**. It does not include `Y` because the query answers **"which entities?"**, rather than listing each entity–requirement pair.

### 3.2. Schema Conditions

For the standard division form above:

1. The attributes of `S` must correspond to group `Y` in `R` (compatible in names/value domains per presentation convention).
2. `R` needs an additional attribute group `X` so the result is not merely a truth value.
3. If the input table has extra columns like date or quantity, **project/select first** to build the pair relation `R(X,Y)` with the right semantics.
4. In classical relational algebra, data consists of **sets of tuples** without duplicate copies; unlike SQL's default `bag semantics`.

Example:

~~~text
R = DA_MUA(customer_id, product_id)
S = BAT_BUOC(product_id)
R ÷ S = customers who bought every product_id in BAT_BUOC
~~~

If `Y` consists of multiple attributes, e.g., `(chi_nhanh, loai_dich_vu)`, `S` must also carry that exact combination; one cannot count branches and service types separately and conclude every **pair** is covered.

### 3.3. Subset Perspective

For each entity `x`, define:

\[
R_x=\{y\mid (x,y)\in R\}.
\]

Then:

\[
x\in R\div S\quad\Longleftrightarrow\quad S\subseteq R_x
\]

with `x` belonging to candidate set `π_X(R)` of standard division.

That means **the required set `S` must be a subset of the conditions `x` satisfied**. The entity is allowed to satisfy **more** than `S`.

## 4. Computing Division by Hand on an Example

Suppose:

**Relation `R(KhachHang, SanPham)`**

| KhachHang | SanPham |
|---|---|
| K1 | P1 |
| K1 | P2 |
| K1 | P3 |
| K2 | P1 |
| K3 | P1 |
| K3 | P2 |
| K4 | P3 |
| K4 | P4 |

**Relation `S(SanPham)`**

| SanPham |
|---|
| P1 |
| P2 |

Compute step by step:

1. `π_KhachHang(R) = {K1, K2, K3, K4}`. This is the candidate set **appearing in R**.
2. K1 has `R_K1 = {P1,P2,P3}`. Since `{P1,P2} ⊆ R_K1`, K1 qualifies.
3. K2 has `R_K2 = {P1}`. Missing P2, so K2 does not qualify.
4. K3 has `R_K3 = {P1,P2}`. K3 qualifies.
5. K4 has `R_K4 = {P3,P4}`. Missing both P1 and P2, so K4 does not qualify.

Result:

~~~text
R ÷ S
-------
KhachHang
K1
K3
~~~

**K5 is absent from the standard division result**, because K5 does not appear in relation `R`. Section 10 explains why choosing the **candidate set** becomes especially important when `S` is empty.

## 5. Constructing Division from Basic Operations

Division can be expressed using **projection `π`**, **Cartesian product `×`**, and **difference `−`**.

Given `R(X,Y)` and `S(Y)`:

\[
R\div S
=\pi_X(R)
-\pi_X\big((\pi_X(R)\times S)-R\big).
\]

In the expression, the difference `(π_X(R) × S) − R` requires both relations to have the **same schema `(X,Y)`** according to attribute naming and ordering rules of set operations.

### 5.1. Reading the Expression via "Missing Pairs"

Break into four steps:

**Step 1 – list candidates**

\[
C=\pi_X(R).
\]

In the example, `C = {K1,K2,K3,K4}`.

**Step 2 – build every pair a candidate must have**

\[
Expected=C\times S.
\]

Since `S = {P1,P2}`, we get:

| KhachHang | SanPham |
|---|---|
| K1 | P1 |
| K1 | P2 |
| K2 | P1 |
| K2 | P2 |
| K3 | P1 |
| K3 | P2 |
| K4 | P1 |
| K4 | P2 |

**Step 3 – subtract pairs actually present**

\[
Missing=Expected-R.
\]

The result is:

| KhachHang | Missing SanPham |
|---|---|
| K2 | P2 |
| K4 | P1 |
| K4 | P2 |

**Step 4 – exclude candidates having at least one missing pair**

\[
Qualified=C-\pi_X(Missing).
\]

We have:

~~~text
C = {K1,K2,K3,K4}
π_X(Missing) = {K2,K4}
Qualified = {K1,K3}
~~~

This is the algebraic interpretation of "**not missing any requirement**".

### 5.2. Processing Diagram

~~~mermaid
flowchart TD
    R["Relation R(X,Y): satisfied pairs"] --> C["C = π_X(R): candidate set"]
    C --> E["Expected = C × S"]
    S["S(Y): required set"] --> E
    E --> M["Missing = Expected − R"]
    R --> M
    M --> B["π_X(Missing): candidates missing a requirement"]
    C --> Q["Qualified = C − π_X(Missing)"]
    B --> Q
    Q --> Z["R ÷ S"]
~~~

The diagram presents the operation **logically**. A DBMS can optimize the equivalent query using an *anti join* or other strategies, **without necessarily materializing the entire Cartesian product physically**.

### 5.3. Things to Remember About Division

- Division **is not arithmetic division**; `R ÷ S` has no quotient.
- It disqualifies a candidate upon finding **at least one missing requirement**.
- Pairs `(x,y)` outside the required set `S` **do not disqualify a candidate**.
- Standard division returns only `x` values in `π_X(R)`, without automatically knowing entities outside `R`.

## 6. Creating Practice Data with PostgreSQL

In SQL, there is no standard dedicated `DIVIDE` operator for relational division. We express the same semantics via `NOT EXISTS`, set difference, or aggregation.

Examples below use PostgreSQL. Statements from Section 6 through Section 10 assume running on the **same clean test schema**, creating tables and inserting data in order; commented blocks represent **alternative query approaches**, and data-modifying test statements need not all run at once.

### 6.1. Four Tables and Constraints

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL
);

-- Pair relation "customer has purchased product".
-- This represents a set of unique pairs, not a log
-- of every order or every transaction.
CREATE TABLE customer_products (
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    PRIMARY KEY (customer_id, product_id)
);

-- Required product list for evaluating the "all" condition.
CREATE TABLE required_products (
    product_id BIGINT PRIMARY KEY REFERENCES products(product_id)
);
~~~

In the schema:

- `customers` is the **independent candidate set**. A customer who has never purchased anything can still appear here.
- `customer_products` corresponds to relation `R(X,Y)`: satisfied `(customer_id,product_id)` pairs.
- `required_products` corresponds to `S(Y)`: products that **must be present**.
- `PRIMARY KEY (customer_id,product_id)` ensures pairs do not duplicate; both foreign keys protect existence of customers and products.
- `PRIMARY KEY(product_id)` on `required_products` keeps the required set unique and **not NULL**.

If a real system stores multiple orders, `customer_products` must be derived by **projecting valid transactions into distinct pairs**, e.g., `SELECT DISTINCT customer_id, product_id` from completed order lines. Do not use this pair table to store purchase counts or transaction prices.

### 6.2. Insert Sample Data

~~~sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng'),
    (5, 'Giang');

INSERT INTO products (product_id, product_name)
VALUES
    (101, 'Bàn phím'),
    (102, 'Chuột'),
    (103, 'Tai nghe'),
    (104, 'Webcam');

INSERT INTO required_products (product_id)
VALUES (101), (102);

INSERT INTO customer_products (customer_id, product_id)
VALUES
    (1, 101), (1, 102), (1, 103),
    (2, 101),
    (3, 101), (3, 102),
    (4, 103), (4, 104);
~~~

Customer 5 (**Giang**) is present in `customers` yet has no rows in `customer_products`. For required set `{101,102}`, **An and Chi** are the two qualifying customers.

### 6.3. Inspect Each Dataset

~~~sql
SELECT product_id
FROM required_products
ORDER BY product_id;

SELECT customer_id, product_id
FROM customer_products
ORDER BY customer_id, product_id;

SELECT customer_id, customer_name
FROM customers
ORDER BY customer_id;
~~~

When studying division, always clearly verify the **condition set**, **satisfied relationship set**, and **candidate set**. Failing to define these sets beforehand is a common cause of queries returning too few or too many entities.

## 7. SQL Approach 1: Double NOT EXISTS

### 7.1. Main Query

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS rp
    WHERE NOT EXISTS (
        SELECT 1
        FROM customer_products AS cp
        WHERE cp.customer_id = c.customer_id
          AND cp.product_id = rp.product_id
    )
)
ORDER BY c.customer_id;
~~~

Result:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 3 | Chi |

### 7.2. Reading Layer by Layer from the Inside Out

For a customer `c` and a required product `rp`:

~~~sql
SELECT 1
FROM customer_products AS cp
WHERE cp.customer_id = c.customer_id
  AND cp.product_id = rp.product_id
~~~

Checks whether pair `(c,rp)` **exists** in the purchased relation.

Middle layer:

~~~sql
SELECT 1
FROM required_products AS rp
WHERE NOT EXISTS (
    SELECT 1
    FROM customer_products AS cp
    WHERE cp.customer_id = c.customer_id
      AND cp.product_id = rp.product_id
)
~~~

Lists required products that **the customer is missing**.

The outer `NOT EXISTS (...)` keeps the customer if **that missing list is empty**. Logical reading:

~~~text
Keep customer c
IF THERE EXISTS NO required product rp
   for which THERE EXISTS NO purchased pair (c, rp).
~~~

### 7.3. Why Take Candidates from customers?

`FROM customers AS c` defines the **answer scope**: all registered customers, including those who have never bought anything.

If replaced by:

~~~sql
SELECT DISTINCT customer_id
FROM customer_products;
~~~

we are considering **only customers who bought at least one product**. When the required set is **non-empty**, both scopes usually return the same qualified entities, yet when the required set is **empty**, they **differ**. This is not an SQL bug: it is a difference in the chosen **candidate set**.

### 7.4. All Other Conditions Must Sit in the Right Place

If the business wants to examine **only active required products**, relation `S` must be filtered beforehand. If wanting **only completed transactions**, relation `R` must also be formed from valid transactions before applying division.

Never silently turn "bought every product **in 2026**" into "ever bought every product **of all time**". The right approach starts by defining `R` and `S` according to business rules, then applying the "all" quantifier.

## 8. SQL Approach 2: GROUP BY, HAVING, and COUNT(DISTINCT)

Another way to verify "satisfied every requirement" is **counting how many distinct required conditions were satisfied** and comparing with the **total number of required conditions**.

### 8.1. Correct Query for the Sample Dataset

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
LEFT JOIN customer_products AS cp
  ON cp.customer_id = c.customer_id
LEFT JOIN required_products AS rp
  ON rp.product_id = cp.product_id
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(DISTINCT rp.product_id) = (
    SELECT COUNT(*)
    FROM required_products
)
ORDER BY c.customer_id;
~~~

The result is still **An and Chi**.

Notice we count `rp.product_id`, **not `cp.product_id`**:

- `rp.product_id` has a value only when the product the customer bought **belongs to the required set**.
- Extra products bought by the customer such as P3 and P4 do not increment the matching counter.
- `COUNT(DISTINCT rp.product_id)` ignores NULL values from unmatched `LEFT JOIN`s and removes duplicate copies.
- `required_products.product_id` is a primary key, so `COUNT(*)` of the required table equals the number of **distinct required products**.

Verification table:

| Customer | Total Products Bought | **Required** Products Bought | Required Product Count | Verdict |
|---|---:|---:|---:|---|
| An | 3 | 2 | 2 | Qualifies |
| Bình | 1 | 1 | 2 | Does not qualify |
| Chi | 2 | 2 | 2 | Qualifies |
| Dũng | 2 | 0 | 2 | Does not qualify |
| Giang | 0 | 0 | 2 | Does not qualify |

### 8.2. Why Can COUNT(*) or COUNT(cp.product_id) Be Wrong?

Here is a **wrong** formulation if used to assert buying all required products:

~~~sql
-- SEMANTICALLY WRONG: counts all purchased products,
-- does not guarantee each required product was bought.
SELECT cp.customer_id
FROM customer_products AS cp
GROUP BY cp.customer_id
HAVING COUNT(*) = (
    SELECT COUNT(*) FROM required_products
);
~~~

With the sample data, **Dũng** bought two products `103` and `104`, so `COUNT(*) = 2` yet **bought neither required product 101 nor 102**. This buggy query accepts Dũng and can skip An, who bought **more** than the required product count.

Changing `=` to `>=` **does not fix the meaning**: one could buy many products outside the required list while still missing an essential one.

If source data is **transactions** rather than a unique pair set, `COUNT(*)` also counts **purchase occurrences**. Buying 101 twenty times still does not prove buying 102.

### 8.3. Why Candidates Must Be Preserved with LEFT JOIN

To consider **every registered customer** as in Section 7, starting `FROM customers` with `LEFT JOIN` keeps even customers **with no purchases yet** in the grouping.

Conversely, the query:

~~~sql
-- Usable when S is non-empty and only customers with matching
-- purchase pairs matter; wrong for empty S.
SELECT cp.customer_id
FROM customer_products AS cp
JOIN required_products AS rp
  ON rp.product_id = cp.product_id
GROUP BY cp.customer_id
HAVING COUNT(DISTINCT cp.product_id) = (
    SELECT COUNT(*) FROM required_products
);
~~~

produces no groups when `required_products` is empty. Under the logic "for every element of the empty set", **every customer in the candidate set** should qualify, so this JOIN form is unsuitable if that case must be supported.

### 8.4. When to Choose the Counting Approach?

`GROUP BY ... HAVING` can feel intuitive for queries phrased around count of met requirements. However:

1. **You must count the intersection** between satisfied items and the required set.
2. You must ensure **each requirement is counted once**, or use `DISTINCT`.
3. You must check whether **source data may contain NULLs, duplicates, or multiple versions**.
4. You must retain the **right candidate set** to handle an empty required set.
5. You need to compare actual execution plans; never assert counting is always faster or slower than `NOT EXISTS`.

## 9. SQL Approach 3: Set Difference EXCEPT

The idea "missing no requirement" can also be written directly via **set difference**. For a customer `c`:

\[
Missing(c)=S-R_c.
\]

Customer qualifies when `Missing(c)` is empty.

### 9.1. EXCEPT Placed Inside NOT EXISTS

PostgreSQL supports the `EXCEPT` set operator:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT rp.product_id
    FROM required_products AS rp

    EXCEPT

    SELECT cp.product_id
    FROM customer_products AS cp
    WHERE cp.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

For each customer, the query computes `S − R_c`. If the difference **has zero rows**, the customer bought every required product.

`EXCEPT` deduplicates set results by default; `EXCEPT ALL` has different **multiset** semantics and is unnecessary for checking "whether each product was bought or not".

In PostgreSQL, both sides of `EXCEPT` must have **the same column count and compatible types**. If the required set consists of pairs `(branch_id,service_id)`, both columns must be compared in the same order and meaning, not just one column.

### 9.2. Reproducing the Algebraic Formula from Cartesian Product and Difference

In Section 5, standard division takes candidates `π_X(R)`. When the business rule chooses **all customers in the customers table**, we can substitute candidate set `C = customers(customer_id)`:

\[
Qualified
=C-\pi_{customer\_id}\big((C\times S)-R\big).
\]

Illustrative SQL:

~~~sql
WITH expected_pairs AS (
    SELECT c.customer_id, rp.product_id
    FROM customers AS c
    CROSS JOIN required_products AS rp
),
missing_pairs AS (
    SELECT customer_id, product_id
    FROM expected_pairs

    EXCEPT

    SELECT customer_id, product_id
    FROM customer_products
)
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM missing_pairs AS m
    WHERE m.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

With required set `{101,102}`, `missing_pairs` contains:

| customer_id | Missing product_id |
|---:|---:|
| 2 | 102 |
| 4 | 101 |
| 4 | 102 |
| 5 | 101 |
| 5 | 102 |

Excluding customers with at least one missing pair leaves **1 and 3**.

Note: the product `C × S` in the example helps illustrate the definition yet can generate **enormous intermediate pairs** if customer and requirement counts are large. In real systems, prefer `NOT EXISTS` or other SQL patterns and inspect execution plans rather than building the full Cartesian product by default.

## 10. Boundary Cases That Determine Correctness

### 10.1. Empty Required Set S: "Every" Is Vacuously True

If `S = ∅`, no requirement exists that an entity could miss. Logically, the proposition:

\[
\forall y\in\varnothing,\ P(x,y)
\]

is **true** for every `x` in the **considered candidate set**. This phenomenon is commonly called **vacuous truth**.

For standard division:

\[
R\div\varnothing=\pi_X(R).
\]

If `R` contains only customers who bought something, the result in the Section 4 set example is **K1, K2, K3, K4**; K5 does not belong to `π_X(R)`.

Yet with the SQL query in Section 7:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS rp
    WHERE NOT EXISTS (
        SELECT 1
        FROM customer_products AS cp
        WHERE cp.customer_id = c.customer_id
          AND cp.product_id = rp.product_id
    )
)
ORDER BY c.customer_id;
~~~

if `required_products` is empty, **all five customers 1,2,3,4,5** are returned, because the candidate set here is **all of customers**, not `π_X(customer_products)`.

To test this yourself on the sample schema and restore data afterward:

~~~sql
BEGIN;

DELETE FROM required_products;

-- Re-run the NOT EXISTS query above here.
-- Expected result: all 5 customers.

ROLLBACK;
~~~

**If business rules do not want "no requirements at all" to return every customer**, add an explicit policy, such as requiring the required set to be non-empty:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (SELECT 1 FROM required_products)
  AND NOT EXISTS (
      SELECT 1
      FROM required_products AS rp
      WHERE NOT EXISTS (
          SELECT 1
          FROM customer_products AS cp
          WHERE cp.customer_id = c.customer_id
            AND cp.product_id = rp.product_id
      )
  )
ORDER BY c.customer_id;
~~~

When S is empty, this variant returns **no customers**. This is an **added business rule**, not the default semantics of universal quantification.

### 10.2. Empty Relation R

If no customer has ever made a purchase:

- With `S` **non-empty**, no customer qualifies.
- With `S` **empty**, standard division `R÷S` returns the empty set because `π_X(R) = ∅`.
- With SQL taking candidates from `customers`, empty `S` still returns **all existing customers**.

This discrepancy arises from **candidate scope**, not from the `NOT EXISTS` construct.

### 10.3. A Requirement Never Met by Anyone

If a new required product is added that **no customer has bought**, the result is empty when S is non-empty. A candidate qualifies only if it satisfies **all**, so missing the same requirement across every customer disqualifies everyone.

With Section 6 data, if `103` is added to the required set, only An has `101,102,103`:

~~~sql
-- Illustration in a test transaction:
BEGIN;
INSERT INTO required_products (product_id) VALUES (103);

-- Re-run Section 7 query: only customer 1 (An) remains.

ROLLBACK;
~~~

If `104` is also added afterward, **no customer** in the example has all of `101,102,103,104`. This is correct behavior, not a query bug.

### 10.4. Buying Extra Products Does Not Disqualify

An bought `101,102,103` while only `101,102` are required. An **still qualifies** because the condition is `S ⊆ R_An`, not `S = R_An`.

To ask "customers who **bought strictly** the required products, no more and no less", check **both directions**:

\[
S\subseteq R_c\quad\text{and}\quad R_c\subseteq S.
\]

This is the **set equality** problem, different from ordinary relational division. In the example, Chi bought strictly `101,102`, while An bought an extra `103`.

### 10.5. Duplicate Data and Set vs. Multiset Semantics

Classical relational algebra never stores two identical tuples. Yet an SQL transaction log table can hold many rows for the same customer–product pair.

For the question "has ever bought each product":

- `NOT EXISTS` checks **existence** and is not inflated simply because a pair appears multiple times.
- `COUNT(DISTINCT product_id)` mitigates duplicate purchases when writing counting queries.
- `COUNT(*)` or `COUNT(product_id)` on transactions can yield **wrong conclusions**, as it counts transaction lines rather than distinct products.
- `PRIMARY KEY(customer_id,product_id)` in the example represents a **set of pairs**, and should not be imposed on a transaction table if business rules permit repurchasing the same item.

### 10.6. NULL in Attributes Used for Division

In relational theory, set operations rely on consistently comparable values. In SQL, `NULL` means **unknown/missing**, and ordinary comparison:

~~~sql
cp.product_id = rp.product_id
~~~

does not evaluate to TRUE if either side is NULL. Hence, a NULL `product_id` in the requirements table can make `NOT EXISTS` behave as though every customer is missing an unmatchable requirement.

In Section 6, the `product_id` columns participating in division are keys and **NOT NULL**, avoiding this ambiguity. If real business logic wants NULL as a special condition category, redesign **meaning and comparison operators accordingly**; never assume NULL behaves like a normal product ID.

### 10.7. Every "Item" or Every "Combination of Items"?

Suppose a supplier must serve **every `(branch, service_type)` pair** in a requirement set. Checking "covers all branches" and "covers all service types" **separately** can still be wrong.

For example, a supplier covers:

~~~text
(CN1, DICH_VU_A)
(CN2, DICH_VU_B)
~~~

The supplier is present in both CN1/CN2 and offers both A/B, yet **fails** to cover:

~~~text
(CN1, DICH_VU_B)
(CN2, DICH_VU_A)
~~~

If required set `S` consists of **pairs**, `Y` in division must also be **pairs**. Results depend on the presence of **each exact combination**, not merely individual components separately.

## 11. Extending to Multiple Entities and Business Scopes

### 11.1. Students Completing Every Required Course in a Program

Suppose four relations (descriptive schemas, tables not physically created in this section):

~~~text
students(student_id)
student_programs(student_id, program_id)
program_requirements(program_id, course_id)
course_completions(student_id, course_id, passed)
~~~

Requirement: find **student–program pairs** where the student completed **every required course of that exact program**.

~~~sql
-- Assume tables above exist with appropriate keys.
SELECT sp.student_id, sp.program_id
FROM student_programs AS sp
WHERE NOT EXISTS (
    SELECT 1
    FROM program_requirements AS pr
    WHERE pr.program_id = sp.program_id
      AND NOT EXISTS (
          SELECT 1
          FROM course_completions AS cc
          WHERE cc.student_id = sp.student_id
            AND cc.course_id = pr.course_id
            AND cc.passed = TRUE
      )
)
ORDER BY sp.program_id, sp.student_id;
~~~

What is new compared to the customer example:

1. **Candidate set `X` has two attributes**: `(student_id,program_id)`.
2. **Required set depends on the candidate**: each program has its own `course_id` set.
3. `cc.passed = TRUE` is part of defining **"completed"**; enrolling without passing does not qualify.
4. If a program has declared no required courses yet, this query considers **every student in that program** qualified; add a rule if that case should be excluded.

This pattern is **parameterized division**: for each program, a different requirement set applies. Logically it remains "there exists no required course that the student has not completed".

If courses can be retaken multiple times, `course_completions` may have multiple records. Determine whether passing means **at least one passing attempt** or only the **most recent attempt**. Changing this rule alters the subquery predicate.

### 11.2. A Supplier–Product Pair Serving All Branches

Consider:

~~~text
SUPPLY(supplier_id, product_id, branch_id)
TARGET_BRANCHES(branch_id)
~~~

Requirement: "Find **supplier–product pairs** available across **all selected branches**". Then:

~~~text
X = (supplier_id, product_id)
Y = (branch_id)
S = TARGET_BRANCHES
R = SUPPLY
~~~

Skeleton SQL:

~~~sql
-- Assume tables supply and target_branches exist.
SELECT DISTINCT
    candidate.supplier_id,
    candidate.product_id
FROM supply AS candidate
WHERE NOT EXISTS (
    SELECT 1
    FROM target_branches AS b
    WHERE NOT EXISTS (
        SELECT 1
        FROM supply AS s
        WHERE s.supplier_id = candidate.supplier_id
          AND s.product_id = candidate.product_id
          AND s.branch_id = b.branch_id
    )
)
ORDER BY candidate.supplier_id, candidate.product_id;
~~~

`SELECT DISTINCT` ensures the output lists **unique X pairs**. Here the candidate set consists of `(supplier_id,product_id)` pairs appearing in `supply`, matching `π_X(R)` of standard division. To include pairs that never appeared when requirements are empty, supply a separate candidate relation.

### 11.3. Time and Status Conditions

In real business logic, "purchased" might mean:

- Had **at least one successfully paid order** before a cutoff timestamp.
- Purchased **within a specific quarter**, not over all time.
- Received goods, **excluding refunded/cancelled lines**.
- Purchased within **one tenant or one store**, excluding data from other tenants.

Then `R` must be the **set of valid pairs after filtering**. Logical sketch:

~~~text
R =
  DISTINCT (customer_id, product_id)
  from order lines
  WHERE status = 'PAID'
    AND paid_at within reporting period
    AND tenant_id = selected tenant

S =
  required product_ids
  WHERE catalog_id = target catalog
    AND is_required = TRUE
~~~

Then apply `R ÷ S` or equivalent SQL. Failing to filter data sources to the right scope can make a customer "qualify" via **unrelated** transactions.

If the requirement list changes over time, "completed all requirements" may need to reference the **requirement-set version** at enrollment or cutoff time rather than the current list. That is a **business definition and history** concern, not merely SQL syntax.

## 12. Performance and Correctness in SQL Implementation

### 12.1. Logical Query Does Not Dictate Physical Order

The three formulations:

- Double `NOT EXISTS`;
- `EXCEPT` followed by emptiness check;
- `GROUP BY ... HAVING COUNT(DISTINCT ...)`;

can yield **equivalent** results given the same candidate set, same required set, and properly handled NULLs and duplicates. Yet the DBMS can choose different plans: anti join, hash aggregate, nested loop, sorting, or index scans.

Never claim "`NOT EXISTS` is always fastest" or "`GROUP BY` is always slowest". Evaluate **table sizes, qualifying ratios, requirement counts, indexes, and actual query plans**.

### 12.2. Appropriate Indexes

In the sample data:

~~~sql
PRIMARY KEY (customer_id, product_id)
~~~

on `customer_products` creates a unique index, useful when checking whether **a given customer bought a specific product**. Both `customers(customer_id)` and `required_products(product_id)` already have indexes from their respective primary keys.

If queries also frequently traverse **from product to customer list**, consider adding:

~~~sql
-- Add only if workload shows benefit.
CREATE INDEX idx_customer_products_product_customer
    ON customer_products(product_id, customer_id);
~~~

This index increases write and storage costs, so it is not needed in every system. Creating an extra index with the same `(customer_id,product_id)` column order as the primary key is usually redundant.

### 12.3. Evaluating Plans

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS rp
    WHERE NOT EXISTS (
        SELECT 1
        FROM customer_products AS cp
        WHERE cp.customer_id = c.customer_id
          AND cp.product_id = rp.product_id
    )
);
~~~

In PostgreSQL, `ANALYZE` **actually executes** the query to collect runtime metrics, while `BUFFERS` provides buffer statistics when supported. For this sample `SELECT`, the query writes no data, yet it can consume resources on large tables. Test on representative data and follow safe operational practices.

Inspect **estimated vs. actual rows, JOIN types, loop counts, execution time, memory, and I/O**. If S is tiny while C is huge, the best strategy may differ from when S is large and R is sparse.

### 12.4. Constraints and Transactions Still Matter

The "satisfied all conditions" result reflects a **data snapshot seen by the query** under its transaction isolation level. If another concurrent transaction adds a requirement or revokes a "satisfied" event during execution, the conclusion can change.

For critical business decisions such as **issuing completion certificates** or **approving payouts**, define a clear cutoff point and protect the read–decide–write flow using transactions, requirement versions, isolation levels, or appropriate mechanisms. A logically sound `NOT EXISTS` query does not by itself guarantee the decision stays valid after source data changes.

## 13. Checklist for Translating "All Conditions" into a Query

Before writing SQL, answer:

1. **What entity are we finding?** A customer, employee, or `(supplier, product)` pair?
2. **Where does candidate set C come from?** An independent entity table or only `π_X(R)`?
3. **What is required set S?** Single or multi-column, current list or historical version?
4. **When does relation R say a requirement is satisfied?** Purchased, paid, passed, or merely registered?
5. **Are there unrelated pairs to filter out?** By tenant, time period, region, status, active product?
6. **Is satisfying extra items outside S allowed?** Standard division says **yes**.
7. **If S is empty, what should the app return?** Every candidate or nobody per added policy?
8. **Can data have duplicates or NULLs?** Use keys/`DISTINCT` and valid comparison conditions.
9. **Can you inspect "missing requirements" to test?** If no missing requirement is found, the candidate must qualify.
10. **Does the result depend on point-in-time or condition version?** Especially when granting permissions or recording completion.
11. **Does performance need measurement?** Analyze indexes, row counts, and plans on realistic data.

An easy rule of thumb is stating in plain language:

> **"There exists no required item that this entity is still missing."**

If you cannot state this sentence clearly, usually **the candidate set**, **the required set**, or **the meaning of satisfaction** is still under-specified.

## 14. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Using a single `EXISTS` to check "all". | `EXISTS` only ensures **at least one** matching pair. | Write **NOT EXISTS a missing requirement**. |
| Counting all purchase rows and comparing with requirement count. | Buying other products or repeating one product can hit the count while missing **a specific requirement**. | Count only the intersection with requirements, using `DISTINCT` when needed. |
| Using `INNER JOIN` and GROUP BY while forgetting empty S. | Forms zero groups when the requirement list is empty. | Define candidate set via separate table and use a pattern preserving all candidates. |
| Returning all customers in SQL and calling it standard `R ÷ S` when S is empty. | Standard division checks only `π_X(R)`. | Explicitly state the query uses an extended **candidate set C**. |
| Thinking customers who buy extra products are disqualified. | "All of S" means **superset of S**, not strictly equal to S. | Distinguish `S ⊆ R_x` from `S = R_x`. |
| Checking branch count and service-type count separately. | Specific branch–service **pairs** may still be missing. | Divide over the full attribute group `Y` containing complete pairs. |
| Allowing NULL in matching attributes without defined semantics. | `=` against NULL does not return TRUE. | Define mandatory values and use `NOT NULL` where appropriate. |
| Counting all orders regardless of paid/cancelled status. | A requirement might not truly be fulfilled. | Derive R from data with the exact **business status**. |
| Using current S to evaluate past-term achievements. | List changes corrupt historical conclusions. | Version S or filter by effective timestamps. |
| Physically materializing all `C × S` pairs without checking scale. | Intermediate pairs can be huge. | Use `NOT EXISTS`/`EXCEPT` appropriately and inspect plans. |
| Using a valid query to grant permissions without transaction protection. | Conditions may change between checking and granting. | Bind results to versions and design proper transactions. |

## 15. Self-Check and Practice Exercises

### Exercise 1. Computing Division by Hand

Given:

~~~text
R(A,B):
(x,1), (x,2), (x,3),
(y,1), (y,3),
(z,1), (z,2)

S(B): {1,2}
~~~

Find `R ÷ S`.

**Answer:** `{x,z}`. `x` has 1,2 plus 3; `z` has 1,2; `y` misses 2.

### Exercise 2. Expressing via Set Difference

From Exercise 1 data, find `(π_A(R) × S) − R` and deduce the division.

**Answer:** missing pair set is `{(y,2)}`. Therefore:

~~~text
π_A(R) = {x,y,z}
π_A(Missing) = {y}
R ÷ S = {x,z}
~~~

### Exercise 3. Distinguishing ∀ and ∃

With requirement `S = {P1,P2,P3}`, customer A bought `P1`, customer B bought `P1,P2`. Who satisfies "bought at least one" and who satisfies "bought all"?

**Answer:** both A and B bought **at least one** required product; **nobody** bought **all** because both miss P3.

### Exercise 4. Empty Required Set

Given `R = {(a,1),(b,2)}` and `S = ∅`. What does standard division return? If there is a candidate table `C = {a,b,c}` and SQL uses `FROM C WHERE NOT EXISTS (...)`, what happens?

**Answer:** `R ÷ ∅ = π_A(R) = {a,b}`. The query scanning `C` returns `{a,b,c}`. Both are reasonable because **candidate scopes differ**.

### Exercise 5. Why Is COUNT(*) Wrong?

The required list is `{P1,P2}`. Customer A bought `P3,P4`, customer B bought `P1,P2,P3`. How does a query counting total products with `COUNT(*) = 2` fail?

**Answer:** it picks A even though A **bought neither P1 nor P2**, and may skip B because B bought three products. You must count **distinct satisfied requirements**.

### Exercise 6. Rewriting in SQL

Write a query finding students who completed **all required courses** from `students(student_id)`, `required_courses(course_id)`, and `passed_courses(student_id, course_id)`.

**Suggested answer:**

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM required_courses AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM passed_courses AS p
        WHERE p.student_id = s.student_id
          AND p.course_id = r.course_id
    )
);
~~~

If `required_courses` is empty, the query returns **all students** in `students`.

### Exercise 7. Program-Dependent Required Set

Why can a query `WHERE NOT EXISTS (SELECT 1 FROM program_requirements ...)` fail if `program_id = sp.program_id` is omitted?

**Answer:** it would force a student to complete courses from **other programs** too, rather than only the required set of the program under evaluation. S must be scoped to the candidate.

### Exercise 8. Every Condition Pair

A provider serves CN1 and CN2 and offers both service A and B, yet provides only A at CN1 and B at CN2. Does the provider satisfy "each branch has both services A and B"?

**Answer:** **no**. Four pairs `(CN1,A), (CN1,B), (CN2,A), (CN2,B)` are needed; the two cross pairs are currently missing.

### Exercise 9. NULL and Duplicate Transaction Data

Why should `NOT NULL` ID pairs and `COUNT(DISTINCT)` be used when applying division to SQL transaction data?

**Answer:** comparisons with NULL may not yield TRUE, causing a satisfied requirement to go unrecognized; meanwhile multiple transactions for one product can **overcount** if using `COUNT(*)`. Derive suitable pair sets or use `DISTINCT`.

### Exercise 10. Choosing a Query Variant

A system has 5 million customers, a few dozen required products, and hundreds of millions of purchase events. Can we assert `GROUP BY` is always faster than `NOT EXISTS`? What must be evaluated?

**Answer:** no assertion can be made from syntax alone. Evaluate candidate set, selectivity, indexes such as `(customer_id, product_id)`, cost of building distinct pairs, anti-join/aggregate plans, I/O, and query latency on representative data.

### Exercise 11. Distinguishing "All" and "Only"

Customer A bought `{P1,P2,P3}`; `S = {P1,P2}`. Does A qualify under division? Does A satisfy "bought only products in S"?

**Answer:** A **qualifies under division** because `S ⊆ R_A`; A **does not satisfy "bought only in S"** because P3 is outside the required set. Checking equality with S requires checking both directions.

### Exercise 12. Checking Time Scope

A student completed all required courses **of the 2025 curriculum version**, yet in 2026 the curriculum added a new course. Should the 2026 list be used to conclude the student did not complete 2025?

**Answer:** never assume so by default. Recognition rules must follow the curriculum version and effective cutoff; the "all" quantifier is meaningful only when **set S is accurately defined over time**.

## 16. Key Takeaways

1. **Relational division `R(X,Y) ÷ S(Y)`** returns those `x` satisfying **all** required `y`, i.e., `S ⊆ R_x`.
2. Basic formula: `R ÷ S = π_X(R) − π_X((π_X(R) × S) − R)`. The core idea is **excluding entities that have at least one missing required pair**.
3. In SQL, the direct formulation is usually **double `NOT EXISTS`**, though `EXCEPT` or **`COUNT(DISTINCT)` over the intersection** between satisfied data and required items can also be used.
4. **High counts do not mean every item is satisfied**; a customer buying the same product repeatedly or buying many off-list products can still miss a required item.
5. **An empty required set is a special case:** standard division returns `π_X(R)`, whereas SQL drawing candidates from an independent table may return **every candidate**, including entities with zero relationships.
6. Clearly define the **candidate set, required set, satisfaction status, time scope, tenant, duplicates, and NULL handling** before writing the query.
7. A safe self-check question for verifying logic is: **"Does there exist any required item that this entity is still missing?"** If **no such item exists**, the entity satisfies "all conditions".
