# Functional Dependencies and How to Identify Them from Business Rules

A store sells the same book to many customers. When exporting an order report, the product name appears repeatedly across rows. If a staff member edits the product name on one row but forgets the others, the report can display **two names for the same product**. Why does that bug happen, and how should the data be organized to avoid it?

To answer that, we must first identify rules such as: **a product ID determines the product's current name**, **an order ID determines the customer who placed the order**, and **an (order ID, line number) pair determines the order line's contents**. These rules are expressed as **functional dependencies (FDs)** — the foundation for identifying keys and normalizing relational schemas.

This lesson belongs to the **Data Normalization** chapter of the **DATABASE_FUNDAMENTALS** module. Deriving functional dependencies accurately from business rules helps learners decompose tables properly, identify primary/candidate keys, apply foreign keys and integrity constraints, write reliable SQL, avoid insertion/update/deletion anomalies, and prepare consistent data for transactional systems and analytical warehouses.

## 1. What is a functional dependency?

Given a relational schema `R` and two attribute sets `X`, `Y` of `R`. The notation:

```text
X → Y
```

reads as "**X determines Y**" or "**Y is functionally dependent on X**". Meaning: **in every valid data state of the relation, if two rows have identical values across all attributes in X, they must have identical values across all attributes in Y**.

Written as a condition:

```text
For any two valid rows t1, t2 in R:
  if t1[X] = t2[X]
  then t1[Y] = t2[Y].
```

For example, if each `product_id` identifies exactly one product and the table describes the product's **current name**:

```text
product_id → product_name
```

There cannot be two valid rows with the same `product_id = 7` where one row says "Fundamental Databases" and the other says "Another Programming Book," **if both columns are meant to reflect the same current name**.

### 1.1. X and Y do not have to be a single column

A functional dependency can have **attribute sets** on each side:

```text
(order_id, line_no) → (product_id, quantity, unit_price)
```

This means the order ID and line number pair determines the product, quantity, and unit price **locked on that line**. `order_id` alone does not determine the product because an order can have many lines; `line_no` alone does not determine the product because many different orders all have line number 1.

### 1.2. "X determines Y" does not mean Y determines X

From:

```text
product_id → product_name
```

**you must not automatically infer**:

```text
product_name → product_id
```

Two different products can easily share the same display name. Functional dependencies are generally **not symmetric**.

### 1.3. X does not need to be a unique key of the entire table

An order has multiple lines, so `order_id` can repeat in the order-lines table. Even so, the rule:

```text
order_id → customer_id
```

still holds on the order-lines table if every line of an order carries the same placing customer's ID. **A left-hand side that is not a key can still determine another group of attributes.** It is precisely these "non-key-determined" dependencies that typically expose duplicated data needing normalization.

## 2. Sample dataset: one table holding too much information

Suppose before proper design, the system exports data into a flat table `order_line_flat`:

| order_id | line_no | ordered_at | customer_id | customer_name | product_id | product_name | quantity | unit_price (VND) |
| ---: | ---: | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1001 | 1 | 10/11/2026 09:00 | 42 | Lan | 7 | Fundamental DB | 2 | 120.000 |
| 1001 | 2 | 10/11/2026 09:00 | 42 | Lan | 8 | SQL Exercises | 1 | 95.000 |
| 1002 | 1 | 11/11/2026 14:00 | 77 | Minh | 7 | Fundamental DB | 1 | 110.000 |
| 1003 | 1 | 12/11/2026 08:30 | 42 | Lan | 7 | Fundamental DB | 1 | 105.000 |
| 1003 | 2 | 12/11/2026 08:30 | 42 | Lan | 7 | Fundamental DB | 1 | 105.000 |

Dates, names, and prices are illustrative only. Per the assumed business rules:

- Each order has **one** placing customer and **one** order timestamp.
- Each customer has **one current display name** in the customer catalog; names are not used as identifiers.
- Each product has **one current name** in the product catalog.
- Each order line has a line number unique **within the order**, along with a product, quantity, and unit price at the time of sale.
- A product **can appear multiple times in the same order** (for example, 1003 has two lines with `product_id = 7`); the system allows splitting lines for processing purposes.
- The actual selling price **can differ across orders** even for the same `product_id`, so unit price belongs to the transaction line.

From **the rules just stated**, we obtain:

| Functional dependency | Business rule behind it |
| --- | --- |
| `order_id → customer_id, ordered_at` | An order is created for one customer and has one definite order timestamp. |
| `customer_id → customer_name` | A customer ID determines the customer's current name within this data scope. |
| `product_id → product_name` | A product ID determines its current name in the catalog. |
| `(order_id, line_no) → product_id, quantity, unit_price` | Line numbers are unique only within an order; each line has determined contents. |

By transitivity, the pair `(order_id, line_no)` also indirectly determines `customer_id`, `ordered_at`, `customer_name`, and `product_name`. That is why the entire flat table can be identified by this pair, yet **it does not mean every attribute should be stored repeatedly on every line**.

### 2.1. Dependencies that MUST NOT be inferred

| Guess | Why it is wrong per business rules |
| --- | --- |
| `order_id → product_id` | One order can have multiple products/lines. |
| `customer_id → order_id` | One customer can place multiple orders. |
| `customer_name → customer_id` | Two customers can share a name; names can also change. |
| `product_id → unit_price` | The price of product 7 is 120,000, 110,000, or 105,000 across different transaction lines. |
| `(order_id, product_id) → line_no` | Order 1003 has the same product 7 on lines 1 and 2. |
| `line_no → order_id` | Line number 1 appears in multiple orders. |

Some incorrect relationships may **coincidentally hold in a small table** if there is only one order so far or each customer has ordered only once. When designing, however, you must consider **all data cases permitted by the business**, not just currently existing rows.

## 3. Functional dependencies must originate from business rules

The key point: **observing data can detect violations of a functional dependency, but cannot prove that the functional dependency always holds**.

For example, in an export of ten customers, every name happens to be distinct. A query may show `customer_name` has no duplicates yet. That is **not enough** to declare:

```text
customer_name → customer_id
```

If another customer named "Lan" is added tomorrow, that dependency breaks without the system violating any rule.

### 3.1. Interview questions to discover functional dependencies

| Question for domain experts | How to verify |
| --- | --- |
| Can two different orders share the same `order_id`? | Determine whether the ID is globally unique or unique only per branch. |
| Can an `order_id` belong to two different customers? | If order ownership transfer is allowed, clarify the meaning of "current customer" and effective time. |
| Can a product ID change its name? | Clarify whether this is the current name or the name recorded at sale time. |
| Can two different customers share an email? | Do not assume email is an identifier without an explicit uniqueness rule. |
| Can an order repeat the same `product_id` across multiple lines? | Check whether `(order_id, product_id)` is truly sufficient as the line key. |
| Is `line_no` generated globally or only within an order? | Determine whether the key is single-column or composite. |
| Does the selling price change by date, promotion, quantity, or customer? | Identify the true attribute set that determines price. |
| Does the data span multiple tenants, branches, or versions? | Include namespace and time in the left-hand side if needed. |

For instance, if product codes are only unique **within each store**, the appropriate dependency is:

```text
(store_id, product_code) → product_name
```

rather than assuming `product_code → product_name` across combined data from all stores.

### 3.2. Time scope can alter dependencies

Suppose the system stores **product name history**:

| product_id | valid_from | product_name |
| ---: | --- | --- |
| 7 | 2025-01-01 | Intro to DB |
| 7 | 2026-01-01 | Fundamental DB |

In this **history table**, `product_id → product_name` is false, because the same ID 7 has two names across two versions. If the design guarantees each product has multiple versions with distinct effective start timestamps, we can specify:

```text
(product_id, valid_from) → product_name
```

**Note:** knowing which name is active at any arbitrary timestamp also requires rules on validity intervals, end dates, and non-overlap. An FD on `(product_id, valid_from)` only helps identify **version records**, not automatically validate all temporal rules.

Similarly, `customer_id → customer_name` can hold in a **current profile table**, yet fail in a table recording all name changes. An FD must always state **which relation** and **which temporal context** is under consideration.

## 4. Identifying functional dependencies systematically

To build a set of functional dependencies `F`, follow this process:

1. **Define the schema and meaning of each attribute.** For example, `R(order_id, line_no, ..., unit_price)`.
2. **Clarify key and temporal scope.** Is order ID global? Is the name current or historical?
3. **Ask the rule "given X, is there at most one Y?"** Consider all valid states, not just sample data.
4. **Search for business counterexamples.** Could two rows share X with different Y and still be valid? If yes, reject the FD.
5. **Record base FDs confirmed by rules**, not only the obvious ones from the primary key.
6. **Derive implied FDs** using proven inference rules, avoiding documenting every combination.
7. **Check candidate keys and data duplication points.** Rely on attribute closures and confirmed dependencies.
8. **Translate into constraints/schema and test cases.** Check whether the DBMS can enforce the assumptions or needs supplemental mechanisms.

A useful FD documentation template in design specs:

| Field | Example content |
| --- | --- |
| Relation | `ProductsCurrent` |
| FD | `product_id → product_name` |
| Meaning | One product ID has exactly one current name at read time. |
| Basis | Rule of one current profile record per product ID. |
| Scope | Within the same catalog system, excluding historical versions. |
| Counterexample to exclude | Two rows with the same ID but different current names. |
| Supporting constraint | `PRIMARY KEY(product_id)` on the current catalog table. |
| Confirmed by | Product catalog management process owner. |

**Avoid relying on column names:** `customer_id` "looking like an ID" is not enough to prove uniqueness. An ID might be unique only **within a tenant**, or reused after deletion. All of these must be asked and verified.

## 5. Types of dependencies to distinguish

### 5.1. Trivial and non-trivial dependencies

An FD `X → Y` is **trivial** if `Y` is a subset of `X`:

```text
(order_id, line_no) → order_id
```

This FD always holds by definition: if two rows agree on the attribute pair, they certainly agree on `order_id`.

An FD is **non-trivial** when `Y` contains at least one attribute outside `X`:

```text
order_id → customer_id
```

Only this requires business justification.

### 5.2. Full and partial dependencies

Given FD `X → Y`, we say `Y` is **fully functionally dependent** on `X` if **no proper subset of X** still determines Y under the FD set being considered.

For example:

```text
(order_id, line_no) → quantity
```

is a full dependency if:

- `order_id` alone **does not** determine `quantity`;
- `line_no` alone **does not** determine `quantity`.

Conversely:

```text
(order_id, line_no) → ordered_at
```

is a **partial dependency**, because `order_id` alone already determines `ordered_at`. This dependency on **part of a composite key** is a key signal when evaluating 2NF.

### 5.3. Transitive dependencies

If:

```text
order_id → customer_id
customer_id → customer_name
```

then it follows that:

```text
order_id → customer_name
```

via the intermediary `customer_id`. This is a **transitive dependency**. Transitive dependency is not inherently wrong; the issue is that certain transitive chains between key and non-key attributes cause data repetition, related to 3NF.

### 5.4. Foundational terminology

| Term | Meaning |
| --- | --- |
| **Determinant** | The left-hand set X in `X → Y`. |
| **Non-prime attribute** | An attribute not contained in **any** candidate key. |
| **Superkey** | An attribute set capable of determining all attributes of the relation. |
| **Candidate key** | A **minimal** superkey: removing any attribute from it leaves a set that is no longer a superkey. |
| **Primary key** | A candidate key chosen to implement the table's primary identification constraint. |

**Minimal** in a candidate key does not mean "fewest characters" or "smallest numeric value," but **unable to drop any attribute** while still determining all remaining attributes.

## 6. Inferring functional dependencies: Armstrong's axioms

You do not need to ask the business separately for every derivable FD. From confirmed base FDs, we use **sound inference rules**.

Armstrong's three axioms:

1. **Reflexivity:** if `Y ⊆ X`, then `X → Y`.
2. **Augmentation:** if `X → Y`, then `XZ → YZ` for any attribute set `Z`; `XZ` is the union of sets X and Z.
3. **Transitivity:** if `X → Y` and `Y → Z`, then `X → Z`.

Example:

```text
F1: order_id → customer_id
F2: customer_id → customer_name

By transitivity:
order_id → customer_name
```

If we know `order_id → ordered_at`, by augmentation we also have:

```text
(order_id, line_no) → (ordered_at, line_no)
```

From these three axioms, commonly used rules can be derived:

| Derived rule | Statement |
| --- | --- |
| **Union** | If `X → Y` and `X → Z`, then `X → YZ`. |
| **Decomposition** | If `X → YZ`, then `X → Y` and `X → Z`. |
| **Pseudotransitivity** | If `X → Y` and `WY → Z`, then `WX → Z`. |

For example, from:

```text
order_id → customer_id
order_id → ordered_at
```

we can combine via union:

```text
order_id → (customer_id, ordered_at)
```

**Axioms allow logical deduction from known FDs; they never invent new business assumptions.** If the statement "a customer places only one order" is false, inference cannot be used to conclude `customer_id → order_id`.

## 7. Attribute closure and finding candidate keys

The **attribute closure** of an attribute set `X` under FD set `F`, denoted `X⁺`, is the set of **all attributes determinable from X** using FDs in `F`.

Closure is a concrete tool to check:

- Whether `X` determines an attribute `A`: check if `A ∈ X⁺`.
- Whether `X` is a **superkey**: if `X⁺` contains every attribute of the relation.
- Whether `X` is a **candidate key**: if it is a superkey and no proper subset of it is still a superkey.

### 7.1. Schema using shorthand notation

For the flat table above, let:

| Symbol | Attribute |
| --- | --- |
| `O` | `order_id` |
| `L` | `line_no` |
| `D` | `ordered_at` |
| `C` | `customer_id` |
| `N` | `customer_name` |
| `P` | `product_id` |
| `T` | `product_name` |
| `Q` | `quantity` |
| `U` | `unit_price` |

Schema:

```text
R(O, L, D, C, N, P, T, Q, U)

F = {
  O  → C, D,
  C  → N,
  P  → T,
  OL → P, Q, U
}
```

Here `OL` means the set `{O, L}`, not a concatenated column name in the table.

### 7.2. Step-by-step closure of `{O, L}`

| Step | Applied dependency | Resulting closure |
| --- | --- | --- |
| Init | Start with `{O, L}`. | `{O, L}` |
| 1 | `O → C, D` | `{O, L, C, D}` |
| 2 | `C → N` | `{O, L, C, D, N}` |
| 3 | `OL → P, Q, U` | `{O, L, C, D, N, P, Q, U}` |
| 4 | `P → T` | `{O, L, C, D, N, P, Q, U, T}` |

The closure contains **all nine attributes** of `R`, so `{O, L}` is a **superkey**.

### 7.3. Checking minimality

- `O⁺ = {O, C, D, N}`; it does not derive `L`, `P`, `Q`, `U`... so `O` is not a superkey.
- `L⁺ = {L}`; no FD uses L alone to derive other attributes, so `L` is not a superkey.

Because removing either `O` or `L` loses the superkey property, `{O, L}` is a **candidate key**.

In this assumed FD set, no FD derives `O` or `L` from other attributes; therefore **every superkey must contain both O and L**. Since `OL` is already a candidate key, it is the **sole candidate key** of schema `R` under the given `F`.

### 7.4. Closure algorithm

```text
function closure(X, F):
    result := set X
    repeat
        changed := false
        for each dependency (A → B) in F:
            if A is a subset of result:
                next := result union B
                if next differs from result:
                    result := next
                    changed := true
    until changed = false
    return result
```

The algorithm only adds attributes to a finite set and stops when no more can be added. When testing an FD `X → Y`, the condition is that **every attribute of Y lies in `X⁺`**, not just one attribute.

### 7.5. Superkey is not synonymous with candidate key

`{O, L, P}` is also a **superkey** because it contains `{O, L}`. However, it is **not a candidate key**: removing `P` leaves `{O, L}`, which still determines every attribute.

This is a common mistake when designers call any unique column combination a "minimal key." The **subset minimality** condition must be checked separately.

## 8. From functional dependencies to the need for normalization

Because customer, product, and order data repeat on every line, the flat table easily suffers **anomalies**.

### 8.1. Update anomaly

If product 7's name changes to "Practical Databases," every row for product 7 in the flat table must be updated. If any row is missed, the same `product_id` appears with multiple names, violating `product_id → product_name` (assuming the column must always reflect the current name).

### 8.2. Insertion anomaly

If the store just added product 9 but has not sold it yet, a table containing only order lines has no natural place to store `product_id = 9` and its product name without fabricating a dummy order row or allowing a batch of empty fields.

### 8.3. Deletion anomaly

If the only order line containing product 8 is deleted, the catalog information "product 8 is named SQL Exercises" can vanish, even though that product is still for sale.

**The issue is not just repeated text.** The issue is that **one business fact is stored in multiple places** or an entity's existence is unnecessarily tied to another transaction.

### 8.4. Connection to 1NF, 2NF, and 3NF

In the assumed model, `R` has candidate key `(O, L)`; all remaining attributes are **non-prime** because they belong to no candidate key.

| Normal form | Core idea related to FDs | Sign in the flat table |
| --- | --- | --- |
| **1NF** | Attributes are represented by values from appropriate domains in each row, without repeating groups like `product1, product2` as standard relational structure. | The flat table may already be in 1NF structurally, yet still repeats information. |
| **2NF** | In 1NF and every non-prime attribute must be **fully dependent** on every candidate key. | `O → C, D`: customer and order date attributes depend on **part** of the key `(O, L)`. |
| **3NF** | For every non-trivial FD `X → A` in the FD closure, either `X` is a superkey or `A` is a prime attribute (for the single-attribute RHS definition). | `C → N` and `P → T`: determinants `C`, `P` are not superkeys of the flat table; `N`, `T` are non-prime. |
| **BCNF** | For every non-trivial FD `X → A`, `X` must be a superkey. | The flat table also violates this; BCNF is stricter than 3NF in certain situations. |

A table with primary key `(order_id, line_no)` **does not automatically satisfy 2NF or 3NF**. A proper identifying key is an important requirement, yet you must still examine what the other attributes actually depend on.

### 8.5. Splitting tables by identified facts

A reasonable model under the rules above:

```text
Customers(
  customer_id PK,
  customer_name
)

Products(
  product_id PK,
  product_name
)

Orders(
  order_id PK,
  customer_id FK → Customers.customer_id,
  ordered_at
)

OrderItems(
  order_id FK → Orders.order_id,
  line_no,
  product_id FK → Products.product_id,
  quantity,
  unit_price,
  PK(order_id, line_no)
)
```

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : has
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        string customer_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
    }
    PRODUCTS {
        bigint product_id PK
        string product_name
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

Where:

- `customer_id → customer_name` lives in `Customers`.
- `product_id → product_name` lives in `Products`.
- `order_id → customer_id, ordered_at` lives in `Orders`.
- `(order_id, line_no) → product_id, quantity, unit_price` lives in `OrderItems`.

Thanks to foreign keys, multiple orders still point to the exact same customer; multiple lines can use the same product. **Transaction price** is kept in `OrderItems` rather than forced to depend on `Products`' current price.

Given the **specific FDs and assumption of one current catalog row per ID** stated above, this split allows reconstructing the flat table via appropriate joins without creating unintended spurious row combinations; base FDs are also checked directly within each corresponding table. When designing any schema, both **lossless join** and **dependency preservation** must still be formally evaluated, rather than just "splitting to reduce duplicates."

## 9. Implementing constraints in SQL

DDL example on an SQL DBMS supporting keys, `FOREIGN KEY`, and `CHECK`:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(160) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
```

What the DBMS protects in this schema:

1. `customers.customer_id` appears at most once, thus determining one current customer name in `customers`.
2. `products.product_id` appears at most once, thus determining one current product name.
3. `orders.order_id` determines the order's customer and timestamp.
4. The pair `(order_id, line_no)` determines **one order line**, while `product_id` need not be unique in `order_items`.
5. Foreign keys prevent lines from pointing to non-existent orders/products and orders from pointing to non-existent customers.

**Important limitation:** these constraints do not yet guarantee every business fact, such as "the price at order time must match the contract price sheet," "a confirmed order must have at least one line," or "the product is still permitted for sale." Those require additional rules and verification mechanisms.

### 9.1. Inserting illustrative data

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (42, 'Lan'), (77, 'Minh');

INSERT INTO products (product_id, product_name)
VALUES (7, 'Fundamental DB'), (8, 'SQL Exercises');

INSERT INTO orders (order_id, customer_id, ordered_at)
VALUES
    (1001, 42, '2026-11-10 09:00:00'),
    (1002, 77, '2026-11-11 14:00:00'),
    (1003, 42, '2026-11-12 08:30:00');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 7, 2, 120000.00),
    (1001, 2, 8, 1, 95000.00),
    (1002, 1, 7, 1, 110000.00),
    (1003, 1, 7, 1, 105000.00),
    (1003, 2, 7, 1, 105000.00);
```

Adding the same `product_id = 7` on two lines of order 1003 remains valid: the line key is **`(order_id, line_no)`**, not `(order_id, product_id)`.

### 9.2. Reconstructing the reporting view

```sql
SELECT
    o.order_id,
    oi.line_no,
    o.ordered_at,
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name,
    oi.quantity,
    oi.unit_price
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
ORDER BY o.order_id, oi.line_no;
```

The output has **five rows** matching the illustrative rows in the flat table, except customer name and product name are fetched from **separate authoritative sources**, rather than copied into each transaction.

**Temporal meaning note:** this query displays the **current name** from the catalog at query time. If historical documents must keep the **exact name at the time of sale**, the design must store a snapshot or reference a valid name version; never assume all names displayed in history should update along with the current catalog.

## 10. Checking data with SQL: finding counterexamples, not "proving" FDs

If you still receive the flat table `order_line_flat` from an external source, SQL queries can be used to **detect signs of FD violations**.

For example, finding product IDs that appear with **multiple distinct non-null names**:

```sql
SELECT
    product_id,
    COUNT(DISTINCT product_name) AS distinct_names
FROM order_line_flat
GROUP BY product_id
HAVING COUNT(DISTINCT product_name) > 1;
```

Or finding order IDs with **multiple distinct customer IDs**:

```sql
SELECT
    order_id,
    COUNT(DISTINCT customer_id) AS distinct_customers
FROM order_line_flat
GROUP BY order_id
HAVING COUNT(DISTINCT customer_id) > 1;
```

Here `order_line_flat` is an **assumed import/staging table** structured as in section 2; these two SQL queries are check templates and do not run directly against the four normalized tables unless the staging table is created.

If a query returns rows, it can signal:

- Incoming data violates the rule.
- The initial FD rule is missing scope information (e.g., `store_id`).
- The table contains multiple historical versions over time rather than one current state.
- Two columns thought to share semantics actually hold different types of names/codes.

If a query **returns no rows**, you can only conclude that **no counterexample was detected in the inspected dataset**; it does not prove the FD holds for all future valid states.

### 10.1. Watch out for NULL when checking with COUNT(DISTINCT)

In standard SQL, `COUNT(DISTINCT column)` **ignores `NULL`**. Therefore:

| product_id | product_name |
| ---: | --- |
| 7 | Fundamental DB |
| 7 | NULL |

can yield `COUNT(DISTINCT product_name) = 1`; the check query will **not** flag two different states.

When evaluating FDs in relational theory, we typically assume **attributes have concrete values in a domain**; SQL's `NULL` adds comparison semantics issues. If product names are mandatory, add `NOT NULL` to the constraint and check missing data separately:

```sql
SELECT product_id, COUNT(*) AS missing_names
FROM order_line_flat
WHERE product_name IS NULL
GROUP BY product_id;
```

Do not treat a single `COUNT(DISTINCT)` result as final proof that both the FD and data quality are guaranteed.

## 11. Situations requiring re-identifying the left-hand side of an FD

### 11.1. Codes unique only within a tenant/branch

Two stores A and B might both use `product_code = 'P001'` for two different products. When aggregating data:

```text
product_code → product_name               (may be FALSE)
(store_id, product_code) → product_name   (may be TRUE)
```

If multiple systems also have overlapping `store_id` values, the left-hand side may need to add `source_system`. The attribute set determining a fact must reflect the **actual identification scope**.

### 11.2. Prices depending on multiple factors

Do not conclude `product_id → selling_price` if prices vary by time, customer tier, quantity, sales channel, or campaign. A price table with **record/version identifiers and applicability conditions** may be needed, after which dependencies are precisely specified on the concrete schema.

For instance, an order line still has:

```text
(order_id, line_no) → unit_price
```

because the **locked unit price of an order line** is determined by the transaction line itself, even if there is no single global price per product.

### 11.3. Multilingual data

If a product has Vietnamese and English names in a translation table:

```text
ProductNames(product_id, locale, localized_name)
(product_id, locale) → localized_name
```

is usually more appropriate than `product_id → localized_name`, since the same product can have multiple translations. If the table keeps translation history, version/time identifiers are also needed.

### 11.4. Set-valued attributes are not functional dependencies

A customer can have multiple phone numbers; `customer_id` does not necessarily determine **a single unique phone_number value**. That is a one-to-many relationship; you cannot assert `customer_id → phone_number` on a table containing one row per phone number.

If data has multiple independent multi-valued attributes, additional constraints may belong to **multivalued dependencies** and 4NF. Do not use FDs to express every kind of one-to-many relationship.

## 12. Common reasoning mistakes

| Mistake | Why it is wrong? | Correct approach |
| --- | --- | --- |
| "In current data each name appears once, so name is a key." | Sample data does not cover all business cases. | Check uniqueness across all valid states. |
| "`X → Y` implies `Y → X`." | FDs are not symmetric. | Only infer the reverse direction if separately justified. |
| "The LHS of an FD must be a primary key." | The LHS can repeat; `order_id → customer_id` on order lines is an example. | Distinguish determinant from superkey. |
| "Adding an attribute to a superkey creates a new candidate key." | The superkey has redundant non-minimal attributes. | Check closure after removing each attribute. |
| "`product_id` always determines selling price." | Price can depend on transaction, time, or customer. | Distinguish current price, historical price, and line-level price. |
| "A code unique in a store is unique across the whole corporation." | Missing store/tenant scope. | Add namespace to identifiers and FDs if needed. |
| "Having a `PRIMARY KEY` means the table is normalized." | Other attributes may still have partial or transitive dependencies. | Review all relevant FDs. |
| "Simply splitting tables always joins back accurately." | A decomposition can lose information or create spurious combinations. | Verify lossless join and dependency preservation. |
| "`COUNT(DISTINCT)` returned no errors, so the FD is proven." | Only inspects existing data and may ignore `NULL`. | Confirm business rules, constraints, and boundary data. |
| "Renaming a product means all old documents must change." | Current name and historical snapshot have different semantics. | Define the FD's temporal scope and history storage mechanism. |

## 13. Practice exercises with solutions

### Exercise 1 — Stating an FD from a rule

The business confirms "each customer ID identifies exactly one current customer profile; each profile has one recorded birth date." Write the FD.

**Answer:**

```text
customer_id → birth_date
```

Do not infer `birth_date → customer_id` because multiple customers can share the same birth date.

### Exercise 2 — Counterexample for a false dependency

Rule: a customer can place many orders. Does `customer_id → order_id` hold?

**Answer:** No. Two rows with `customer_id = 42` can have `order_id = 1001` and `order_id = 1003`. This is a valid counterexample.

### Exercise 3 — Full or partial dependency?

Given candidate key `(order_id, line_no)` and FD `order_id → ordered_at`, evaluate whether:

```text
(order_id, line_no) → ordered_at
```

is a full or partial dependency.

**Answer:** **Partial**, because `order_id` alone (a proper subset of the composite key) suffices to determine `ordered_at`.

### Exercise 4 — Transitive inference

Given:

```text
order_id → customer_id
customer_id → customer_name
```

Can `order_id → customer_name` be inferred?

**Answer:** Yes, by the **transitivity** rule. This holds when both base FDs hold within the relation/state under consideration.

### Exercise 5 — Finding closure and candidate keys

Given `R(A, B, C, D, E)` and `F = {A → B, B → C, AD → E}`. Compute `(AD)⁺` and state whether `AD` is a candidate key.

**Solution:**

1. Start with `{A, D}`.
2. `A → B`: add B.
3. `B → C`: add C.
4. `AD → E`: add E.
5. Result `(AD)⁺ = {A, B, C, D, E}`, so `AD` is a superkey.
6. `A⁺ = {A, B, C}`; `D⁺ = {D}`, so removing either A or D ceases to be a superkey. **`AD` is a candidate key**.

### Exercise 6 — Superkey with redundant attributes

With `R` and `F` from exercise 5, is `ABD` a candidate key?

**Answer:** No. `ABD` is a superkey because it contains `AD`, but it is not minimal since removing B leaves `AD`, which is still a superkey.

### Exercise 7 — Verifying from data

An import table has only three product rows and every `product_name` is distinct. Can we conclude `product_name → product_id`?

**Answer:** No. That may hold coincidentally in a small sample. You must confirm business rules on whether two products are allowed to share names, the uniqueness scope, and whether names can change.

### Exercise 8 — Finding an FD violation

If you receive two rows:

```text
product_id | product_name
7          | Fundamental DB
7          | Intro to ML
```

and both are **current names** in the same catalog, which FD is violated?

**Answer:** `product_id → product_name`. Investigate data entry, sync, or identification scope; do not delete a row automatically if they actually belong to different stores/versions.

### Exercise 9 — Why doesn't price belong in the products table?

Product 7 sold for 120,000 in order 1001 and 110,000 in order 1002. Can we store one `Products.selling_price` column and use it to recalculate all past orders?

**Answer:** No, if the goal is to preserve the locked-in price per transaction. `product_id → unit_price` is false over order lines. Keep `unit_price` in `OrderItems` or reference an appropriate price/version record to preserve history.

### Exercise 10 — Proposing table splits

Table `R(order_id, line_no, customer_id, customer_name, product_id, product_name, quantity)` has FDs:

```text
order_id → customer_id
customer_id → customer_name
product_id → product_name
(order_id, line_no) → product_id, quantity
```

Propose tables to reduce information repetition.

**Suggested answer:** `Customers(customer_id, customer_name)`, `Products(product_id, product_name)`, `Orders(order_id, customer_id)`, and `OrderItems(order_id, line_no, product_id, quantity)`. Set appropriate PKs and FKs from orders to customers, and from lines to orders and products.

### Exercise 11 — Identifying key scope

A retail chain has `product_code = 'X5'` at stores 1 and 2 representing two different products. Which FD is more reasonable on combined data?

**Answer:** If the tuple `(store_id, product_code)` identifies exactly one product in the chain, use `(store_id, product_code) → product_name`. `product_code → product_name` is not guaranteed when store scope is missing.

### Exercise 12 — FD and product names by language

A table stores two rows for the same `product_id = 7`: a Vietnamese name and an English name. Propose a left-hand side to determine the translated name.

**Answer:** Add `locale` or language code, e.g., `(product_id, locale) → localized_name`, provided each product has at most one current name per locale.

### Exercise 13 — Identifying missing information

The prompt only states: "Each employee has one job title; job title can change upon promotion." Does `employee_id → job_title` hold?

**Answer:** **Need to know whether the table stores current or historical data.** In a current employees table storing only one current title per ID, the FD can hold. In a job title history table with multiple rows over time, `employee_id` alone does not determine `job_title`; version/effective-time identifiers must be added per actual rules.

## Key notes

**A functional dependency `X → Y` is a commitment over all valid data states: same X must imply same Y.** This commitment is established from **business rules, identification scope, and effective time**, not from coincidences in a sample dataset. A functional dependency does not automatically hold in reverse, and its left-hand side does not have to be a primary key.

Use **Armstrong's axioms** and **attribute closures** to infer FDs and find candidate keys; use partial and transitive dependencies to identify risks of information duplication and update anomalies. When normalizing into tables with appropriate PKs, FKs, and constraints, always check **historical data semantics, lossless join, and dependency preservation**. Good design starts with the question: **"According to the business, knowing exactly which attributes lets us determine which facts?"**
