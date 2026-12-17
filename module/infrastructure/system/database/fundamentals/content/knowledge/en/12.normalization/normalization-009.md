# Lossless Decomposition and Dependency Preservation

When a table holds order, customer, and product details together, the same customer name can repeat across many rows. To reduce redundancy and avoid inconsistencies, designers often **decompose** one large relation into multiple smaller relations. Yet splitting tables alone is not enough: if split improperly, a `JOIN` statement can generate records that never existed; or the system can no longer enforce an important business rule solely with single-table constraints.

The two properties to evaluate are **lossless-join decomposition** and **dependency preservation**. These are **distinct** criteria: a decomposition can satisfy one while failing the other.

This lesson belongs to the **Data Normalization** chapter of the **DATABASE_FUNDAMENTALS** module. This knowledge bridges the relational model, keys, integrity constraints, normalization, SQL, and transactions; it also helps assess operational costs when applications must `JOIN` multiple tables, create indexes, or validate data.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **functional dependencies**, **projection**, **join**, and the goal of relational decomposition.
2. Distinguish **lossless join** from **dependency preservation**.
3. Recognize **spurious tuples** produced when rejoining a lossy decomposition.
4. Apply the lossless criterion for **decomposition into two relations** based on attribute intersection and dependency closure.
5. Check whether original functional dependencies can be derived from **dependencies projected onto child tables**.
6. Explain why **3NF** synthesis achieves both properties, whereas **BCNF** decomposition can trade off dependency preservation.
7. Design and verify a PostgreSQL schema with tables, primary keys, foreign keys, and data recovery queries.

## 2. Background: relations and functional dependencies

### 2.1. Schema, instance, and keys

A **relational schema** `R(A, B, C)` lists the relation's attributes. A **relation instance** is the set of actual tuples present at a point in time.

Example:

| OrderID | CustomerID | CustomerName | ProductID | ProductName | Quantity |
|---|---|---|---|---|---:|
| O1 | C1 | Nguyễn An | P1 | Mouse | 2 |
| O1 | C1 | Nguyễn An | P2 | Keyboard | 1 |
| O2 | C2 | Trần Bình | P1 | Mouse | 3 |

Suppose business rules specify that **each product appears at most once per order**, so `(OrderID, ProductID)` identifies an order line. Repeating `CustomerName` and `ProductName` is a signal worth examining during normalization.

### 2.2. Functional dependency (FD)

A functional dependency **`X → Y`** means that for **every pair of valid rows** sharing identical values on attribute set `X`, they must share identical values on attribute set `Y`.

With assumed business rules:

```text
OrderID                 → CustomerID
CustomerID              → CustomerName
ProductID               → ProductName
(OrderID, ProductID)    → Quantity
```

For example, `CustomerID → CustomerName` expresses that within the dataset under consideration, one customer ID corresponds to one system-stored name. This is a **business assumption** of the lesson, not an eternal truth: if the system needs name-change history, time and corresponding rules must be modeled.

**Important:** An FD is never "proven" simply because rows in a small sample happen to differ. FDs must come from validity rules across all data and be confirmed by the business.

### 2.3. Dependency closure and attribute closure

Let `F` denote the known FD set; `F⁺` is the set of all FDs logically derivable from `F`. To check whether `X → Y` belongs to `F⁺`, compute **attribute closure** `X⁺`: start from `X` and keep adding right-hand sides of FDs whose left-hand sides are already in the closure, until nothing more can be added.

Example with `F = {A → B, B → C}`:

```text
A⁺ = {A}
     → {A, B}    because A → B
     → {A, B, C} because B → C
```

Thus `A → C` belongs to `F⁺`. A set `X` is a **superkey** of `R` if `X⁺` contains all attributes of `R`; a **candidate key** is a minimal superkey.

### 2.4. Projection and natural join

- **Projection** `π_AB(R)` extracts columns `A, B` of `R` and, under relational algebra's set semantics, removes duplicate tuples.
- **Natural join** `R₁ ⋈ R₂` pairs rows with equal values on columns sharing the **same name**; in SQL this is normally written `JOIN ... ON ...` with explicit join conditions.

**Lossless** is defined under set/relational semantics. SQL by default can retain duplicate rows (*bag semantics*), so simulating mathematical projection typically uses `SELECT DISTINCT`, and comparing sets uses `EXCEPT` or proper `DISTINCT` handling.

## 3. Why decompose, and which two criteria must be checked?

Keeping all attributes in one huge table can lead to:

- **Update anomalies:** changing a customer name requires updating many rows; missing one causes contradictions.
- **Insertion anomalies:** wanting to store a new customer/product before any order exists can be blocked by order-line key requirements.
- **Deletion anomalies:** deleting the last order line can wipe out product/customer info stored alongside it.

Decomposition moves facts with distinct determination rules into appropriate tables. Still, two properties must be checked separately:

| Criterion | Question to answer | Risk if failed |
|---|---|---|
| **Lossless join** | If a valid relation is projected onto child tables and joined back, is the **exact original tuple set recovered**? | `JOIN` generates spurious tuples, producing false business conclusions |
| **Dependency preservation** | Can original FDs be checked/derived from **constraints on individual child tables**, without joining tables? | Data valid inside each table violates cross-table rules when combined |

**The two criteria are not equivalent.** "Joining back cleanly" does not guarantee FDs are checkable locally. Conversely, "keeping FDs" does not guarantee rejoining produces no spurious records.

## 4. Exact definition of lossless decomposition

Let schema `R(U)` have attribute set `U` and FD set `F`. Decompose into schemas `R₁(U₁), …, Rₙ(Uₙ)`, where `U₁ ∪ … ∪ Uₙ = U`.

The decomposition is **lossless with respect to F** if **for every valid instance `r` of R satisfying F**, we have:

```text
r = π_U₁(r) ⋈ π_U₂(r) ⋈ ... ⋈ π_Uₙ(r)
```

where `⋈` is the natural join on common attributes. Getting the right `JOIN` on **one sample dataset** is insufficient proof: the property must hold for **all** valid instances under the dependency set examined.

### 4.1. "Lossless" does not mean child tables keep every row's full columns

Projection drops columns outside the child table; that is the point of decomposition. "Lossless" refers to the ability to **accurately recover the original associations via join**, not "every child table holds all columns" or "no `NULL`s exist."

A lossy decomposition typically generates **spurious tuples**, sometimes called *join anomalies*: value combinations allowed to join together that were never a valid tuple of the original relation.

### 4.2. When can spurious tuples arise?

Consider `R(A, B, C)` with the sole dependency `A → B` and two valid tuples:

| A | B | C |
|---|---|---|
| a1 | b1 | c1 |
| a2 | b1 | c2 |

The relation satisfies `A → B` since each A determines one B. B can repeat across multiple As; there is no rule `B → A` or `B → C`.

Suppose we decompose into:

**R₁(A, B)**

| A | B |
|---|---|
| a1 | b1 |
| a2 | b1 |

**R₂(B, C)**

| B | C |
|---|---|
| b1 | c1 |
| b1 | c2 |

When joined back on B:

| A | B | C | Classification |
|---|---|---|---|
| a1 | b1 | c1 | Original tuple |
| a1 | b1 | **c2** | **Spurious tuple** |
| a2 | b1 | **c1** | **Spurious tuple** |
| a2 | b1 | c2 | Original tuple |

From **2 original tuples**, **4 tuples emerge after JOIN**. Because B does not uniquely determine either A or C, the two child tables no longer know which `(A,C)` pairs originally belonged together.

```mermaid
flowchart TB
    R["R(A,B,C): 2 original tuples"] --> P1["Project R1(A,B)"]
    R --> P2["Project R2(B,C)"]
    P1 --> J["JOIN on B = b1"]
    P2 --> J
    J --> O["4 tuples: 2 valid + 2 spurious"]
```

This is a **lossy decomposition**. Even though each child table may be completely valid on its own, the ability to reconstruct the original relation is broken.

### 4.3. PostgreSQL SQL to observe spurious tuples

The query below uses CTEs to simulate projection and join without creating tables:

```sql
WITH source(a, b, c) AS (
    VALUES
        ('a1', 'b1', 'c1'),
        ('a2', 'b1', 'c2')
),
ab AS (
    SELECT DISTINCT a, b FROM source
),
bc AS (
    SELECT DISTINCT b, c FROM source
),
reconstructed AS (
    SELECT ab.a, ab.b, bc.c
    FROM ab
    JOIN bc ON bc.b = ab.b
)
SELECT a, b, c FROM reconstructed
EXCEPT
SELECT a, b, c FROM source;
```

**Expected result:** the two spurious tuples `(a1, b1, c2)` and `(a2, b1, c1)`; display order is not guaranteed without `ORDER BY`.

**Note:** We are checking projections from **the original R itself**. This differs from directly inserting independent data into two child tables without enforcing global rules.

## 5. Lossless criterion for decomposing into two tables

Consider a **binary** decomposition `R → R₁, R₂`, with `R₁ ∪ R₂ = R`. Let `K = R₁ ∩ R₂`, the common attributes of both tables.

Under functional dependency set `F`, this decomposition is **lossless** if and only if **at least one** of these two conditions holds:

```text
(R₁ ∩ R₂) → R₁  belongs to F⁺
          or
(R₁ ∩ R₂) → R₂  belongs to F⁺
```

In other words, **the intersection K must be a superkey of at least one of the two child relations**, considering FDs derivable from `F`.

### 5.1. Checking via attribute closure

Given `R(A,B,C)`, `F = {A → B, B → C}`, and decomposition:

```text
R₁(A, B)
R₂(B, C)
Intersection: K = {B}
```

We compute `B⁺ = {B,C}` since `B → C`. Thus `B → R₂(B,C)`, so the decomposition is **lossless**.

Business explanation: each B corresponds to **one C value**, so when matching an AB row with BC on B, you can never pick the wrong C for that B.

**The earlier counterexample** had only `F = {A → B}`. With the same split AB and BC, the intersection is still B yet `B⁺ = {B}`; B determines neither AB nor BC. The decomposition is therefore **not guaranteed lossless**, and the data in section 4 proves it can generate spurious tuples.

### 5.2. Quick practical steps

1. Write the full attribute sets of `R₁, R₂` and ensure their union equals the original schema.
2. Compute the intersection `K = R₁ ∩ R₂`.
3. From the original FD set `F`, compute `K⁺`.
4. If `K⁺` contains **all attributes of R₁ or of R₂**, conclude **lossless**.
5. If it covers neither table fully, the binary decomposition **fails the lossless test under F**.

This criterion applies to **two child relations**. You must not arbitrarily apply it pairwise to a multi-table decomposition and conclude the whole is lossless. For many tables, prove via a **sequence of lossless binary decompositions** or use general methods like the **chase algorithm**.

### 5.3. What if the intersection is empty?

If two child tables share no common attributes, natural join becomes a **Cartesian product**. Normally that cannot preserve correlations of original rows. Do not build a "lossless" design hoping row counts coincidentally match on current data; use the dependency criterion above or model relational semantics properly.

## 6. What is dependency preservation?

Given original FD set `F` on schema R. When decomposed into `R₁, …, Rₙ`, each child table directly contains only **a subset of attributes**. Let `π_Rᵢ(F)` denote the set of **all FDs in `F⁺` whose left-hand and right-hand attributes belong exclusively to Rᵢ** — the **projection of functional dependencies** onto that table.

Let:

```text
G = π_R₁(F) ∪ π_R₂(F) ∪ ... ∪ π_Rₙ(F)
```

The decomposition **preserves functional dependencies** if all original dependencies can be derived from the local dependencies:

```text
F ⊆ G⁺
```

Since every FD in G is already derived from F, an equivalent condition is **`F⁺ = G⁺`** over the combined attribute set of the original schema.

**Practical meaning:** the system can check necessary FDs using rules on individual child tables, instead of `JOIN`ing multiple tables to detect a violation. However, mathematical FD preservation **does not mean the DBMS creates constraints automatically**; the designer must still declare corresponding `PRIMARY KEY`/`UNIQUE` constraints or other mechanisms.

### 6.1. Example of dependency preservation

With `R(A,B,C)` and `F = {A → B, B → C}`, decomposition:

```text
R₁(A,B): keeps A → B
R₂(B,C): keeps B → C
```

Each original FD can be checked in one child table. Hence it is **dependency-preserving**. Moreover, as verified in section 5, intersection B determines R₂, so it is also **lossless**.

### 6.2. Each FD does not have to sit verbatim in a single table

For example, if `A → B` and `B → C` are preserved locally, then `A → C` is still implied by transitivity. Not having one table contain both A and C **does not automatically** indicate a lack of preservation. You must check the **closure G⁺**, rather than mechanically looking for each FD written verbatim inside a child table.

Conversely, if an original FD cannot be derived from the local FDs, the decomposition **does not preserve** that FD even if the tables join losslessly.

## 7. Lossless yet not dependency-preserving

This scenario is vital because it proves **the two properties are independent**.

Given `R(A,B,C)`, `F = {A → B, B → C}`, and decomposition:

```text
R₁(A,B)
R₂(A,C)
```

### 7.1. Why is the join lossless?

The intersection is `{A}`. Since `A → B`, we have `A → R₁(A,B)`. By the binary decomposition criterion, this decomposition is **lossless** for any original relation satisfying F.

### 7.2. Why is `B → C` not preserved?

Useful non-trivial FDs on the two tables are:

- On `R₁(A,B)`: `A → B`.
- On `R₂(A,C)`: `A → C`, derived from `A → B → C`.

From the local set `G = {A → B, A → C}`, we cannot derive `B → C`: computing `B⁺` under G yields only `{B}`. No table holds both B and C to check that rule directly.

To see the consequence, suppose the application is permitted to write to both child tables independently as follows:

**R₁(A,B)**

| A | B |
|---|---|
| a1 | b1 |
| a2 | b1 |

**R₂(A,C)**

| A | C |
|---|---|
| a1 | c1 |
| a2 | c2 |

Each table satisfies its local FD: one A has one B and one C. Yet when joined on A, we get:

| A | B | C |
|---|---|---|
| a1 | b1 | c1 |
| a2 | b1 | c2 |

Two rows with the same B = b1 have different Cs, **violating `B → C`**.

There is no contradiction with the lossless theorem: the lossless property concerns **projecting and rejoining an original relation that already satisfies F**. The two-table data above is an **independently entered state**, not guaranteed to originate from a valid instance of R obeying all of F.

If you still choose the AB and AC split, the system needs an **additional cross-table check** to maintain `B → C`. That check can add query overhead and require concurrency transaction control. Creating two FKs or two local keys alone will not enforce B → C.

## 8. Dependency-preserving yet potentially lossy

Revisit `R(A,B,C)` with **only** `F = {A → B}` and decomposition `R₁(A,B), R₂(B,C)`.

- **Preserves FDs:** `A → B` lies completely inside R₁, so the original dependency is kept.
- **Not guaranteed lossless:** the intersection is B, yet neither `B → A` nor `B → C` holds. The counterexample in section 4 shows JOIN produces two spurious tuples.

That is, **dependency preservation alone is not enough to guarantee lossless data recovery**.

| Property | Example | Outcome |
|---|---|---|
| **Both satisfied** | F = {A→B, B→C}; split AB and BC | Intersection B determines BC; both FDs lie in the two child tables |
| **Lossless but not preserving** | F = {A→B, B→C}; split AB and AC | Intersection A determines AB; B→C is lost from local FDs |
| **Preserving but lossy** | F = {A→B}; split AB and BC | Keeps A→B; intersection B determines neither side |

When evaluating a design option, **check each criterion column individually**, never inferring one property from the other.

## 9. Connection to 3NF and BCNF

### 9.1. Summary of normal forms' roles

| Normal form | Core idea under FDs | Point to note |
|---|---|---|
| **2NF** | No non-prime attribute partially depends on a candidate key | Relevant especially when candidate keys are composite |
| **3NF** | For every non-trivial FD X→A, X is a superkey **or** A is a *prime attribute* | Can preserve some FDs that BCNF decomposition would lose |
| **BCNF** | For every non-trivial FD X→Y, X must be a superkey | Stronger than 3NF for FDs, yet BCNF decomposition may **not preserve all FDs** |

The 3NF definition here uses a single-attribute RHS; a **prime** attribute belongs to **some candidate key**. Achieving BCNF does not imply multivalued constraints or complex join dependencies are resolved; those are more advanced topics.

### 9.2. Why is the 3NF synthesis algorithm favored?

A standard FD-based 3NF synthesis procedure typically:

1. Finds a **minimal/canonical cover** of F: reduces RHS to single attributes, removes extraneous LHS attributes, and drops redundant FDs.
2. Creates a table for each FD in the minimal cover, or merges FDs sharing the same LHS into one table, to **preserve determination rules**.
3. Removes any table whose attributes are a subset of another table if doing so breaks no synthesis requirements.
4. If no table yet contains **a candidate key of R**, adds one table containing that key.

Done properly, the result achieves **3NF**, **dependency preservation**, and **lossless join**. Adding a table containing a candidate key plays a critical role in ensuring lossless join in standard synthesis.

Do not misinterpret the algorithm as "split every column into its own table." Every created table must be grounded in **FDs and keys**, along with clear links between tables.

### 9.3. BCNF decomposition: lossless yet potentially losing FDs

Consider `R(A,B,C)` with:

```text
F = { (A,B) → C, C → B }
```

The two candidate keys are **`(A,B)`** and **`(A,C)`**. Dependency `C → B` violates BCNF because C is not a superkey of R.

Decompose on `C → B`:

```text
R₁(C,B)
R₂(A,C)
```

- **Lossless:** intersection is C; `C → (C,B)`, so the join is lossless.
- **BCNF:** R₁ has `C → B` with C as R₁'s key; R₂ has no non-trivial projected FD from F violating BCNF.
- **Does not preserve all FDs:** `(A,B) → C` cannot be derived from the local FD `C → B` (and trivial FDs) in the two child tables. Enforcing this rule may require combining data across R₁ and R₂.

For example, the two child tables could hold:

```text
R₁(C,B): (c1,b1), (c2,b1)       -- C → B still holds
R₂(A,C): (a1,c1), (a1,c2)
```

Rejoining yields `(a1,b1,c1)` and `(a1,b1,c2)`. They share `(A,B)` yet have different Cs, violating `(A,B) → C`.

In this example, the original relation **is in 3NF** because A, B, and C are all prime attributes across candidate keys AB and AC. Keeping the schema in 3NF can make more sense than BCNF decomposition if **dependency preservation** matters and cross-table check costs are high.

**Guiding rule:** BCNF decomposition along violating FDs normally produces a **lossless** sequence of steps, yet **has no general guarantee of preserving all FDs**. 3NF synthesis can achieve **both lossless join and dependency preservation** for a confirmed FD set.

## 10. Multi-table problems: how to check lossless join?

The superkey-intersection criterion in section 5 applies directly to **splitting into two tables**. With multiple tables, one practical proof method is decomposing **step by step** and checking lossless join at **each binary step**.

For example, `R(A,B,C,D)` with `F = {A → B, B → C}` can:

1. Split R into `R₁(A,B)` and `R'(A,C,D)` because intersection A determines R₁. This step is lossless.
2. Never assume splitting `R'(A,C,D)` further into any arbitrary two tables is also lossless. You must compute **FDs projected onto R'** and check the corresponding condition.

For general decompositions, the **chase algorithm** uses a symbolic tableau to test whether dependencies force one symbolic row to become a complete row matching the original relation. This procedure is usually taught in advanced database theory:

1. Create one symbolic row per child schema; mark present/absent attributes with symbols per tableau rules.
2. Repeatedly apply FDs to equate symbols of rows sharing the same left-hand side.
3. If a row ends up holding all distinguished symbols of the original relation, the decomposition is lossless under those FDs.

In foundational coursework, prefer **proving through binary steps** when the structure is simple enough. Do not turn the chase into a mechanical trick without understanding the goal of **accurately recovering original tuples**.

## 11. Complete business example: normalizing order lines

Return to the relation:

```text
OrderLine(
    OrderID, ProductID, Quantity,
    CustomerID, CustomerName,
    ProductName
)
```

Suppose four functional dependencies are confirmed by the business:

```text
OrderID              → CustomerID
CustomerID           → CustomerName
ProductID            → ProductName
(OrderID, ProductID) → Quantity
```

The candidate key for each line is `(OrderID, ProductID)` under the assumption that each product appears at most once in an order.

### 11.1. Decomposition result

| Child relation | Attributes | Key FD checkable locally |
|---|---|---|
| **Customers** | `CustomerID, CustomerName` | `CustomerID → CustomerName` |
| **Products** | `ProductID, ProductName` | `ProductID → ProductName` |
| **Orders** | `OrderID, CustomerID` | `OrderID → CustomerID` |
| **OrderItems** | `OrderID, ProductID, Quantity` | `(OrderID, ProductID) → Quantity` |

`Customers` and `Products` can store independent entity info; `Orders` records the ordering customer; `OrderItems` records products and quantities per order. Here every basic determination rule resides in a matching table.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered in"
    CUSTOMERS {
        bigint customer_id PK
        text customer_name
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
    }
```

### 11.2. Proving lossless join via a sequence of binary steps

Let `R` be the six-attribute OrderLine schema above.

**Step 1 — separate customer name:** split `Customers(CustomerID, CustomerName)` from the rest keeping `CustomerID`. The intersection is `CustomerID`; `CustomerID → CustomerName` makes the intersection determine all of Customers. **Lossless.**

**Step 2 — separate product name:** from the remainder, split `Products(ProductID, ProductName)`. Intersection is `ProductID`, with `ProductID → ProductName`. **Lossless.**

**Step 3 — separate order's customer:** the remainder is now `(OrderID, ProductID, Quantity, CustomerID)`. Split into `Orders(OrderID, CustomerID)` and `OrderItems(OrderID, ProductID, Quantity)`; intersection is `OrderID`, and `OrderID → CustomerID`. **Lossless.**

Because **every step is lossless**, the overall four-table decomposition is also lossless for instances of R satisfying the assumed FDs.

**Dependency preservation:** each listed FD lives inside exactly one of the four tables, where corresponding keys/constraints can enforce consistency. Thus the decomposition **preserves the stated functional dependencies**.

Note: in a real system, Customers can hold customers with no orders yet, Products can hold unpurchased products, and Orders may have no lines yet. A `JOIN` reconstructing the **OrderLine view** returns only actual existing order lines; it is not a way to list all independent customers or products. The lossless statement above evaluates projecting/restoring the original OrderLine relation under the FDs.

### 11.3. Illustrative PostgreSQL DDL

Example runnable in a learning database with schema creation privileges. Do not run on production. Tables use a dedicated schema to avoid colliding with real data:

```sql
CREATE SCHEMA training_normalization;

CREATE TABLE training_normalization.customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE training_normalization.products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL
);

CREATE TABLE training_normalization.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES training_normalization.customers(customer_id)
);

CREATE TABLE training_normalization.order_items (
    order_id BIGINT NOT NULL
        REFERENCES training_normalization.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES training_normalization.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);
```

Here:

- `PRIMARY KEY (customer_id)` enforces at most one row holding customer name per customer ID; similarly for products and orders.
- Composite `PRIMARY KEY (order_id, product_id)` enforces the assumption of at most one line per product per order, so quantity is determined by the code pair.
- `FOREIGN KEY` constraints protect **the existence of referenced targets**. They do not automatically create complex business FDs without matching keys/constraints.
- Adding `CHECK (quantity > 0)` expresses a domain rule, **distinct** from lossless join and dependency preservation.

### 11.4. Inserting and joining data

```sql
INSERT INTO training_normalization.customers
    (customer_id, customer_name)
VALUES (1, 'Nguyễn An'), (2, 'Trần Bình');

INSERT INTO training_normalization.products
    (product_id, product_name)
VALUES (11, 'Mouse'), (12, 'Keyboard');

INSERT INTO training_normalization.orders
    (order_id, customer_id)
VALUES (101, 1), (102, 2);

INSERT INTO training_normalization.order_items
    (order_id, product_id, quantity)
VALUES
    (101, 11, 2),
    (101, 12, 1),
    (102, 11, 3);
```

Query recovering the view containing the original order-line attributes:

```sql
SELECT
    o.order_id,
    oi.product_id,
    oi.quantity,
    c.customer_id,
    c.customer_name,
    p.product_name
FROM training_normalization.order_items AS oi
JOIN training_normalization.orders AS o
  ON o.order_id = oi.order_id
JOIN training_normalization.customers AS c
  ON c.customer_id = o.customer_id
JOIN training_normalization.products AS p
  ON p.product_id = oi.product_id
ORDER BY o.order_id, oi.product_id;
```

The output matches the three illustrative rows originally shown, using numeric IDs:

| order_id | product_id | quantity | customer_id | customer_name | product_name |
|---:|---:|---:|---:|---|---|
| 101 | 11 | 2 | 1 | Nguyễn An | Mouse |
| 101 | 12 | 1 | 1 | Nguyễn An | Keyboard |
| 102 | 11 | 3 | 2 | Trần Bình | Mouse |

Because links are determined via PK/FK and the stated FDs, each order line retrieves the exact right customer/product details; quantities are never accidentally multiplied onto another product or order.

### 11.5. Data independence and operational cost

Sound decomposition typically reduces duplicate data at the cost of extra `JOIN`s for user interfaces. The DBMS can leverage indexes on PKs/FKs, statistics, and the query optimizer to handle them. Never treat fewest tables as the sole optimization goal.

When a business operation writes across multiple tables (e.g., creating customer, order, and order lines), use appropriate **transactions** to manage commit/rollback. Constraints must also be declared and tested, because a mathematically sound model without software enforcement still lets real data break.

## 12. How to verify a decomposition plan in a project

A workflow applicable to a schema under design:

1. **List the original schema** and each attribute's meaning; define the unit of one row.
2. **Collect FDs from business rules**, not just a current data sample. Document temporal scope, tenant scope, and exceptions.
3. **Find candidate keys** using attribute closure; distinguish superkeys from minimal keys.
4. **Propose child tables** and ensure the union of attributes covers the original schema.
5. **Check lossless join**: for two tables use the intersection criterion; for many tables prove by binary sequence or chase. Search for spurious-tuple counterexamples if unproved.
6. **Check dependency preservation**: project FDs onto each table, take the union of local FDs, and check whether original FDs fall in the union's closure.
7. **Choose normal form and trade-offs**: prefer 3NF to preserve FDs when needed; consider BCNF if remaining anomalies are significant and cross-table FD checks are acceptable.
8. **Implement PK, UNIQUE, FK, CHECK, and NULLability** per business rules; identify which FDs cannot be enforced locally via standard constraints.
9. **Test edge cases**: repeated values, duplicate values in intersecting attributes, sequential inserts/deletes/updates, records without relationships.
10. **Benchmark real query workloads** with `EXPLAIN`, indexes, transactions, locks, and migration costs; do not sacrifice data correctness just to avoid `JOIN`s.

### 12.1. Comparing theory and SQL operations

| In theory | In PostgreSQL/SQL | Note |
|---|---|---|
| `π_X(R)` | `SELECT DISTINCT <columns X> FROM ...` | SQL uses multiset semantics by default, so consider `DISTINCT` |
| `R₁ ⋈ R₂` | `JOIN ... ON ...` | Write explicit key join conditions; do not rely casually on matching column names |
| `R' − R` | `SELECT ... EXCEPT SELECT ...` | Compare identical column sets with compatible types |
| `X → Y` | Often tied to `PRIMARY KEY`/`UNIQUE` or business validation | Not every FD maps directly to a simple single-table constraint |
| Lossless under F | Proved via FDs, keys, chase, or counterexamples | Testing on one sample does not prove the general property |
| Preserving FDs | Proved via closure of local FDs | Real constraints must be declared and handled safely under concurrency |

### 12.2. Notes on NULL

Classical FD theory and projection/join operations usually assume attributes hold **definite values**, without SQL-style `NULL` semantics. In SQL, `NULL`, `UNIQUE`, `CHECK`, and `JOIN` follow specific rules: for example, two `NULL`s never evaluate equal to `TRUE` in ordinary join conditions.

Therefore, when translating theoretical proofs into DDL, define **mandatory keys**, `NOT NULL`, the meaning of unknown values, and DBMS behavior. Never implicitly apply a proof on NULL-free relations to claim a heavily nullable SQL design behaves identically in all cases.

## 13. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Smaller tables always mean better normalization." | Must follow FDs, keys, and anomalies; arbitrary splitting can be lossy. |
| "JOINing back to match sample data proves it is lossless." | Lossless must hold **for all valid original relations under F**. |
| "Lossless means JOIN produces no duplicate records." | The term means **recovering exact original tuples**, not merely row count. |
| "Preserving FDs means every table holds all original FDs." | Original FDs only need to be **derivable from the union of FDs projected onto child tables**. |
| "Keeping FDs guarantees JOIN produces no spurious tuples." | The two properties are independent; e.g., F={A→B}, splitting AB and BC can still be lossy. |
| "Lossless is enough; no need to check FDs anymore." | Valid original relations rejoin cleanly, yet independent writes into child tables are not checked against global FDs. |
| "BCNF is always better than 3NF in every respect." | BCNF enforces stricter superkey rules, yet decomposition may **not preserve all FDs**. |
| "FKs automatically enforce all FDs across tables." | FKs protect reference existence; FDs govern uniquely determined values. |
| "A multi-table split only needs every pair's intersection to be a key." | Must prove the entire decomposition via a valid sequence or general method. |
| "Just adding indexes fixes a bad decomposition." | Indexes speed up access; they cannot restore lost info or fix FD logic. |

## 14. Practice exercises

### Exercise 1 — Checking lossless join

Given `R(A,B,C,D)` with `F = {A → B, B → C, C → D}`. Consider two options:

- **Option I:** `R₁(A,B)` and `R₂(A,C,D)`.
- **Option II:** `R₁(A,B)` and `R₂(B,C,D)`.

Compute intersections and closures to conclude whether each option is **lossless**. Do not judge FD preservation before computing projected dependencies.

### Exercise 2 — Two independent properties

Given `R(A,B,C)`, `F = {A → B, B → C}`. Consider:

- **D1:** `R₁(A,B)`, `R₂(B,C)`.
- **D2:** `R₁(A,B)`, `R₂(A,C)`.

For each option, determine **lossless** and **FD preservation**. If preservation fails, state which FD cannot be checked locally.

### Exercise 3 — Designing for course management

Suppose a large relation:

```text
Registration(StudentID, StudentName, CourseID, CourseTitle, TeacherID)
```

Assumed business rules:

```text
StudentID                 → StudentName
CourseID                  → CourseTitle, TeacherID
(StudentID, CourseID)     → all attributes in Registration
```

Design a decomposition with student, course, and registration tables. State **PK/FK**, argue why it is lossless, and check preservation of the given FDs. If a course has multiple teachers per class/term, which FD needs revisiting?

<details>
<summary>Suggested solution reference</summary>

**Exercise 1.**

- I: intersection is A. `A⁺ = {A,B,C,D}`, so A determines both R₁ and R₂; the decomposition is **lossless**.
- II: intersection is B. `B⁺ = {B,C,D}`, sufficient to determine R₂(B,C,D); the decomposition is **lossless**.

Do not infer FD preservation merely from both options being lossless; check local FDs if needed. For instance, I loses direct local preservation of `B → C` across AB and ACD (local FDs cannot derive B→C), whereas II preserves `A → B` in AB and `B → C`, `C → D` in BCD.

**Exercise 2.**

- D1 has intersection B, `B → BC` so **lossless**; `A → B` and `B → C` sit in separate tables, so **FD-preserving**.
- D2 has intersection A, `A → AB` so **lossless**; however local FDs `A → B` and `A → C` cannot derive `B → C`, so **not FD-preserving**.

**Exercise 3.** One option:

```text
Students(StudentID PK, StudentName)
Courses(CourseID PK, CourseTitle, TeacherID)
Registrations(StudentID FK, CourseID FK, PK(StudentID,CourseID))
```

Every registration row has StudentID pointing to one Students row and CourseID pointing to one Courses row. The decomposition can be proved lossless via the sequence splitting attributes of StudentID and CourseID; the FDs from StudentID and CourseID reside in their respective tables, preserving the assumed FDs. `Registrations` keeps the key pair identifying an enrollment under the model where a student enrolls in each course at most once.

If a course can have multiple teachers per class or term, `CourseID → TeacherID` may **no longer hold**. You must add a class-offering/term entity or an appropriate teacher-assignment identifier; never decompose using a false dependency.

</details>

## 15. Summary

- **Lossless decomposition** requires that joining the projections **recovers exactly** the original relation for all valid data under FDs, without generating spurious tuples.
- For a **two-table** decomposition, the intersection must determine all attributes of **at least one child table** under `F⁺`; attribute closure can verify this.
- **Dependency preservation** means original FDs are derivable from **the union of FDs projected onto each child table**; this underpins checking data via local constraints.
- The two properties are **independent**: a split can be lossless without preserving FDs, or keep FDs while still having a lossy join.
- Standard **3NF synthesis** can achieve both; **BCNF decomposition** stays lossless yet sometimes trades off dependency preservation.
- In PostgreSQL implementations, invariants must be realized with PK, UNIQUE, FK, CHECK, and proper transactions; indexes optimize access without replacing correctness proofs.

Design principle: **never ask only "does splitting tables reduce duplicates?"; always also ask "does JOIN recover the exact right data?" and "where are the determination rules still checked?"**. Those two questions allow normalizing without losing data meaning.
