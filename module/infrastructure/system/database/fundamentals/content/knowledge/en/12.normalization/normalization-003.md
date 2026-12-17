# Full, Partial, and Transitive Functional Dependencies

## 1. Why is understanding functional dependencies essential for proper normalization?

A store saves all sales information in a table `order_lines_wide`. Each row contains order ID, line sequence number, customer ID, customer name, product ID, product name, quantity, and sold unit price. Each order can have multiple lines; a customer can place multiple orders.

At first, a wide table looks convenient: viewing an order only requires reading one place. However, when customer **An changes their display name**, the system must update a huge number of old line rows. If one row is missed, the same customer ID can carry two different names. If no order has purchased a new product yet, the system also struggles to store that product in the order-details table.

The problem is not merely "a table with too many columns." The core issue is **which attributes are actually determined by which attributes**.

In the **Data Normalization** chapter of the **DATABASE_FUNDAMENTALS** course, this lesson focuses on three kinds of **functional dependencies**:

1. **Full functional dependency**.
2. **Partial functional dependency**.
3. **Transitive functional dependency**.

These are the tools for identifying keys, finding why data repeats, understanding **Second Normal Form (2NF)** and **Third Normal Form (3NF)**, and designing tables, foreign keys, and integrity constraints on a solid basis.

**After this lesson, learners can:**

- Read and explain the notation `X → Y` from business rules.
- Find candidate keys and distinguish prime/non-prime attributes using attribute closure.
- Distinguish a dependency requiring the **entire composite key** from one needing only **part of the key**.
- Detect dependency paths **key → intermediate attribute → descriptive attribute**.
- Decompose schemas to achieve 2NF/3NF and express them in PostgreSQL SQL.
- Recognize where historical data must be stored intentionally rather than split mechanically.
- Check limits: functional dependencies are grounded in **business rules**, not inferred from a few rows that happen to match.

Examples and SQL statements use **PostgreSQL**. Normalization principles belong to the relational model and do not depend on a specific DBMS.

## 2. What is a functional dependency?

Given a relation/table with a set of attributes. The notation:

\[
X \rightarrow Y
\]

reads **"X functionally determines Y"**: if two rows have the same values across all attributes in `X`, they must have the same values across all attributes in `Y`, in every valid data state under the chosen rules.

More strictly, for every pair of tuples `t1`, `t2` in a valid relation state:

\[
t_1[X] = t_2[X]\ \Longrightarrow\ t_1[Y] = t_2[Y].
\]

In theoretical definitions, we typically consider ordinary values of the relational model; in SQL implementations, `NULL` and three-valued logic require extra attention, so you should not mechanically reason from `=` comparisons involving `NULL`.

### 2.1. Easy-to-follow example

If each customer ID always identifies **one** customer, and `customer_name` is that customer's current name, we have:

\[
\text{customer\_id} \rightarrow \text{customer\_name}.
\]

This means: in a valid data state, there cannot be two rows carrying the same `customer_id = 7` where one says "An" and the other says "An Nguyễn" **if both are declared as the current name**.

Conversely, one name can belong to multiple people. We **must not** infer:

\[
\text{customer\_name} \rightarrow \text{customer\_id}.
\]

The name "An" does not guarantee there is only one customer named An.

### 2.2. "Determines" does not mean "computes by formula"

`order_id → ordered_at` does not mean the order timestamp is **calculated from the digits of the order ID**. It means once the order ID is known, valid data has only one corresponding order timestamp.

A functional dependency describes a **unique determination relationship in data**, not necessarily a calculation, cause-and-effect, or data-flow direction.

Other examples:

- `product_id → product_name` if each product ID has only one **current catalog name**.
- `order_id → customer_id` if each order belongs to only one customer.
- `(order_id, line_no) → quantity` if a line is uniquely identified by order ID and line number.

**Get naming and timestamps right:** If the same `product_id` can carry different **historical names across orders at different times**, then `product_id → product_name_at_purchase` does **not** hold. To reason accurately about FDs, "current name" and "name at purchase" must be distinguished.

### 2.3. Functional dependencies must be established from business rules

Consider three rows:

| product_id | product_name |
| ---: | --- |
| 10 | Thermos Bottle |
| 20 | Notebook |
| 30 | Jacket |

In this sample, both `product_id` and `product_name` have no duplicates. Yet from three rows alone, we **cannot prove** product names are always unique for all time. Tomorrow two product IDs might both be named "Jacket."

Therefore:

- Sample data can **refute** an FD if two rows share X with different Y.
- Sample data without counterexamples **does not prove** an FD always holds.
- FDs must be established from **business semantics, keys, and committed constraints**.
- If business rules change, the FD set must be revisited.

## 3. From functional dependencies to candidate keys

### 3.1. Superkey and candidate key

A **superkey** is an attribute set capable of uniquely identifying each row. A **candidate key** is a **minimal** superkey: removing any attribute from it leaves a set that is no longer a superkey.

For example, in an order-lines table, an order has multiple lines, and line numbers restart from 1 per order:

| order_id | line_no | product_id | quantity |
| ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 |
| 1001 | 2 | 20 | 1 |
| 1002 | 1 | 20 | 3 |

- `order_id` is **not** a key: order 1001 has two lines.
- `line_no` is **not** a key: line 1 appears in two orders.
- `(order_id, line_no)` is a candidate key **under the rule** that each order has at most one line with a given sequence number.
- `(order_id, line_no, product_id)` is a superkey but not minimal, because removing `product_id` still suffices for identification.

In SQL design, we can choose candidate key `(order_id, line_no)` as `PRIMARY KEY`.

### 3.2. Prime and non-prime attributes

A **prime attribute** is an attribute belonging to **at least one candidate key**. A **non-prime attribute** does not belong to any candidate key.

For the example with a single candidate key `(order_id, line_no)`:

- `order_id` and `line_no` are **prime attributes**.
- `quantity`, `product_id`, `customer_name`, and `unit_price_vnd` are **non-prime attributes**, assuming no other candidate keys exist per business rules.

Distinguishing **prime** from **non-prime** is critical for stating 2NF and 3NF accurately. It is **not synonymous** with calling something a "foreign key column" or "ordinary column": an FK can very well be part of a PK, or be a non-prime attribute.

### 3.3. Attribute closure `X⁺`

The **closure of X**, denoted `X⁺`, is the set of all attributes derivable from X based on the FD set under consideration.

How to find it:

1. Start with the attributes of X itself.
2. Whenever all left-hand attributes of an FD are known, add its right-hand attributes to the closure.
3. Repeat until no new attributes can be added.
4. If the closure contains **all attributes of the relation**, X is a **superkey**; to be a candidate key, X must also be **minimal**.

We will practice this in detail using an orders table in section 5.

## 4. Three types of dependencies: how to identify them

### 4.1. Full functional dependency

A dependency `X → Y` is **full** if **no proper subset** of X still determines Y.

With composite key `(order_id, line_no)`, suppose each line has its own quantity:

\[
(\text{order\_id},\text{line\_no})
\rightarrow \text{quantity}.
\]

This is a **full** dependency when:

- Knowing only `order_id` is insufficient: an order has multiple lines with different quantities.
- Knowing only `line_no` is insufficient: line 1 in different orders can have different quantities.
- **Both attributes** are needed to determine `quantity`.

"Full" here means **the entire determinant X is required**, not that the row is "fully populated" or the column is always `NOT NULL`.

### 4.2. Partial functional dependency

A dependency `X → Y` is **partial** when a **proper subset of X** also determines Y.

For example:

\[
(\text{order\_id},\text{line\_no})
\rightarrow \text{ordered\_at}
\]

holds, yet `order_id → ordered_at` also holds because every line of the same order shares the same order timestamp. Thus `ordered_at`'s dependency on the **composite key** is **partial**: `order_id` alone suffices.

In 2NF analysis, we pay special attention to this situation:

> A **non-prime attribute** depends on a **proper subset of a composite candidate key**.

If `ordered_at` is repeated on each line, changing an order's timestamp requires updating every line of that order. That is a sign that order-level information should be separated from line-level information.

**Important:** Considered on its own as an FD with a single-column LHS, `order_id → ordered_at` is **full relative to `{order_id}` itself**. It becomes an example of a **partial dependency on the composite key `(order_id,line_no)`** when analyzing the order-lines table. Always state **which attribute set the dependency is evaluated relative to**.

### 4.3. Transitive functional dependency

Suppose:

\[
\text{order\_id}\rightarrow\text{customer\_id}
\]
\[
\text{customer\_id}\rightarrow\text{customer\_name}.
\]

Then it follows that:

\[
\text{order\_id}\rightarrow\text{customer\_name}.
\]

The customer name is determined **through** the customer ID: `order_id → customer_id → customer_name`. That is a **transitive dependency** path.

In the context of 3NF normalization, the noteworthy situation is:

- X is a candidate key (or superkey) of the table under review;
- X determines an intermediate attribute/set Y;
- Y is **not a superkey** yet determines a non-prime attribute Z.

For example, after separating order lines from orders:

```text
Orders_2NF(order_id, customer_id, customer_name, ordered_at)

order_id    -> customer_id
customer_id -> customer_name
--------------------------------
order_id    -> customer_name (transitive)
```

Even though `Orders_2NF` has a **single-column** PK, the customer name still repeats across different orders from the same customer. **2NF does not automatically eliminate transitive dependencies**; this step must be addressed further when moving to 3NF.

### 4.4. Direct comparison table

| Dependency type | Question to ask | Example in order model | Design signal |
| --- | --- | --- | --- |
| **Full** | Are **all** LHS attributes required? | `(order_id,line_no) → quantity` | Line-level attribute belongs in the order-lines table |
| **Partial on composite key** | Does **part** of the composite key suffice to determine the column? | `order_id → ordered_at` in table with key `(order_id,line_no)` | Order-level info repeats across lines |
| **Transitive** | Is there a **key → intermediate → column** path? | `order_id → customer_id → customer_name` | Customer name needs its authoritative source in the customers table |

These concepts do not necessarily form three mutually exclusive "boxes" for **every column**. For example, `customer_name` in the wide table can be derived from **part of the composite key** via `order_id`, while also having a **transitive path** through `customer_id`. To design properly, inspect **the entire FD set**, rather than slapping one label on each column and stopping.

## 5. Running example: an improperly normalized order-details table

Suppose a store has the wide table:

```text
order_lines_wide(
    order_id,
    line_no,
    ordered_at,
    customer_id,
    customer_name,
    product_id,
    product_name,
    quantity,
    unit_price_vnd
)
```

Each row is **one line item belonging to an order**.

| order_id | line_no | ordered_at | customer_id | customer_name | product_id | product_name | quantity | unit_price_vnd |
| ---: | ---: | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1001 | 1 | 01/12/2026 | 7 | An | 10 | Thermos Bottle | 2 | 120000 |
| 1001 | 2 | 01/12/2026 | 7 | An | 20 | Notebook | 1 | 45000 |
| 1002 | 1 | 02/12/2026 | 7 | An | 20 | Notebook | 3 | 45000 |
| 1003 | 1 | 03/12/2026 | 8 | Bình | 10 | Thermos Bottle | 1 | 130000 |

**Business assumptions to state explicitly:**

1. An `order_id` belongs to only one customer and has one order timestamp.
2. A `customer_id` determines the customer's **current** name.
3. A `product_id` determines the product's **current** name.
4. A line is identified by `(order_id,line_no)`; line numbers are unique only **within an order**.
5. Each line has a quantity and a **unit price locked at purchase time**. This price may differ across orders for the same product.
6. Shipping fees, taxes, discounts, and multiple currencies are excluded from this example.

From these we have the FDs:

| Label | Functional dependency | Explanation |
| --- | --- | --- |
| F1 | `order_id → customer_id, ordered_at` | Order-level info |
| F2 | `customer_id → customer_name` | Current name belongs to customer info |
| F3 | `product_id → product_name` | Current name belongs to product catalog |
| F4 | `(order_id,line_no) → product_id, quantity, unit_price_vnd` | Line-level info |

We do **not** have:

\[
\text{product\_id} \not\rightarrow \text{unit\_price\_vnd}.
\]

Because product 10 sold for **120,000 VND** in order 1001 yet **130,000 VND** in order 1003. This is a **transaction price**, not a fixed list price.

### 5.1. Determining the wide table's key

Let:

\[
K=\{\text{order\_id},\text{line\_no}\}.
\]

Start computing closure `K⁺`:

1. Known: `order_id` and `line_no`.
2. By **F1**, derive `customer_id` and `ordered_at`.
3. By **F2**, having `customer_id` derives `customer_name`.
4. By **F4**, from both `order_id,line_no` derive `product_id`, `quantity`, `unit_price_vnd`.
5. By **F3**, having `product_id` derives `product_name`.

Result:

```text
(order_id, line_no)+
  = {order_id, line_no,
     customer_id, ordered_at, customer_name,
     product_id, quantity, unit_price_vnd, product_name}
```

The closure contains **all nine attributes**, so K is a **superkey**. Moreover:

- `order_id⁺` does not contain `line_no` and does not identify a specific line.
- `line_no⁺` does not contain `order_id` and does not identify a specific line.

Thus `(order_id,line_no)` is a **minimal candidate key** under the given FDs. In this FD set, `order_id` and `line_no` never appear on the right-hand side, so they must appear in every candidate key; under the assumptions, they form the unique candidate key.

### 5.2. Identifying full dependencies

In the wide table:

\[
(\text{order\_id},\text{line\_no})\rightarrow\text{quantity}
\]

is a **full** dependency by F4 and business assumptions. The same `line_no = 1` can have different quantities in different orders; knowing `order_id` alone does not tell which line's quantity is meant.

`product_id` and `unit_price_vnd` of the **identified line** also depend fully on the composite key in the example. That is why these fields belong in the **order lines** table, not the orders table.

### 5.3. Identifying partial dependencies

From F1:

```text
(order_id, line_no) -> ordered_at
but
order_id -> ordered_at
```

Thus `ordered_at` **does not need** `line_no`, and its dependency on the composite key is **partial**.

Similarly, `customer_id` is order-level info; all lines of the same order must carry the same customer. Repeating `customer_id` and `ordered_at` on each line creates a dependency of non-prime attributes on **part of a candidate key**.

### 5.4. Identifying transitive dependency paths

There are two clear paths:

```text
(order_id, line_no) -> product_id -> product_name

order_id -> customer_id -> customer_name
```

The first path shows `product_name` belongs to the product, not an intrinsic attribute of **each purchase line** (under the current catalog name assumption). The second path shows `customer_name` should be managed on the customer entity instead of repeated across every order.

**Do not confuse with unit price:** `unit_price_vnd` belongs to the transaction; it is **not** derived from `product_id`. Moving `unit_price_vnd` to `products` and reading only the current price would corrupt reports on old orders.

### 5.5. Dependency diagram

```mermaid
flowchart LR
    K["Line key<br/>(order_id, line_no)"]
    O["order_id"]
    LN["line_no"]
    C["customer_id"]
    CN["customer_name"]
    T["ordered_at"]
    P["product_id"]
    PN["product_name"]
    Q["quantity"]
    U["unit_price_vnd"]
    K -->|"full"| P
    K -->|"full"| Q
    K -->|"full"| U
    O -->|"partial vs line key"| T
    O --> C
    C -->|"transitive to customer name"| CN
    P -->|"transitive to product name"| PN
    O -. "part of key" .- K
    LN -. "part of key" .- K
```

This diagram illustrates **determination relationships**, not a foreign-key schema or SQL execution flow.

## 6. Consequences of placing attributes in the wrong table

### 6.1. Update anomaly

If An changes their display name to "An Nguyễn", `customer_name` must be updated on **every row** where `customer_id = 7`.

- If all are updated: the same fact is written repeatedly, wasting effort.
- If any are missed: the same customer ID appears with multiple "current" names, violating `customer_id → customer_name`.

Similarly, changing the catalog name of product 10 requires editing every row that stored the current catalog name. In a normalized design, only one row in `customers` or `products` is updated.

### 6.2. Insertion anomaly

The store wants to create product 30 "Fountain Pen", yet no customer has ordered it. If the only table is `order_lines_wide` with primary key `order_id,line_no`, we **cannot represent the product independently** without fabricating a dummy order line or invalid fields.

Similarly, storing a new customer **who has not placed an order yet** requires a `customers` table instead of depending on order-line rows.

### 6.3. Deletion anomaly

If the last purchase line of a product is deleted, and product info exists only in the wide table, that product's catalog info vanishes unintentionally.

Deleting an **order line** should not mean deleting a **product** or **customer**. Entities with different lifecycles need appropriate separate storage.

### 6.4. Symptom summary table

| Symptom | Typically related FD | Consequence |
| --- | --- | --- |
| Order timestamp repeats per line | `order_id → ordered_at` (partial on composite key) | Multi-row updates, drift-prone |
| Customer name repeats across orders | `customer_id → customer_name` (transitive from order) | One customer has multiple current names |
| Product name repeats across lines | `product_id → product_name` (transitive from line) | Renaming requires updating many rows |
| Quantity per line | `(order_id,line_no) → quantity` (full) | Should stay on the line, not moved to order attributes |
| Selling price at order time | `(order_id,line_no) → unit_price_vnd` (full) | Must be kept historically, not read from current price |

## 7. From partial dependencies to Second Normal Form (2NF)

### 7.1. 1NF as the premise

To discuss normal forms in standard fashion, we start with **First Normal Form (1NF)**: each attribute position holds a valid value from a defined domain, and the table does not rely on repeating column groups like `product_1`, `product_2`, `product_3` to represent multiple occurrences of the same kind of data.

For example, `order_lines_wide` has one row per order line and does not contain comma-separated product lists; we assume it satisfies 1NF under the defined domains.

**Note:** explaining 1NF does not mean a DBMS "cannot store JSON/arrays"; modern databases have structured data types. The issue here is the relational model and atomicity **by attribute semantics**, not banning all composite values in every context.

### 7.2. Definition of 2NF

A relation is in **2NF** when:

1. It is in **1NF**; and
2. **Every non-prime attribute** is **fully functionally dependent on every candidate key** (i.e., no non-prime attribute depends on a proper subset of any candidate key).

In `order_lines_wide`, `ordered_at` and `customer_id` depend on `order_id`, a **part** of candidate key `(order_id,line_no)`. Therefore the table is **not in 2NF**.

For a table with only **single-column candidate keys**, there cannot be a partial dependency on a non-empty subset of such a key, so the basic 2NF check is normally satisfied. However, that does **not** mean the table is in 3NF: transitive dependencies may still exist.

### 7.3. Separating order-level and line-level information

Conceptual split:

```text
Orders_2NF(
    order_id, customer_id, customer_name, ordered_at
)

OrderItems_2NF(
    order_id, line_no, product_id, product_name,
    quantity, unit_price_vnd
)
```

- `Orders_2NF` has PK `order_id`; an order has one customer and order timestamp.
- `OrderItems_2NF` has PK `(order_id,line_no)`; each line keeps product, quantity, and locked price.
- `order_id` in the order-lines table is an FK to the orders table.

This step eliminates **order-level information** repeating across lines. However, **customer name** still repeats across orders, and **product name** still repeats across lines buying the same product. We must continue checking transitive FDs.

### 7.4. Should every field that merely "looks like" a name be split?

No. For example, `unit_price_vnd` is the **sold** price on the line; it may differ from the product's current price. There is no FD `product_id → unit_price_vnd` in a transaction history table.

Therefore, moving `unit_price_vnd` to `products` does not improve normalization. It destroys a business fact about **each transaction line**.

To design properly, FDs must be found **matching the true meaning of each field**, not just column names.

## 8. From transitive dependencies to Third Normal Form (3NF)

### 8.1. Transitive path in Orders_2NF

Consider:

```text
Orders_2NF(order_id, customer_id, customer_name, ordered_at)

order_id    -> customer_id, ordered_at
customer_id -> customer_name
```

The candidate key is `order_id`. Customer name depends on customer ID, while customer ID does not uniquely identify an **order** (one customer can have many orders). Thus `customer_id` is **not a superkey** of `Orders_2NF`, while `customer_name` is a non-prime attribute.

This is a classic transitive dependency:

```mermaid
flowchart LR
    O["order_id<br/>key of Orders_2NF"]
    C["customer_id<br/>not a key of Orders_2NF"]
    N["customer_name<br/>non-prime attribute"]
    O --> C --> N
```

Fix it by moving customer info to a separate `Customers` table. Then `Orders` stores `customer_id` as an **FK**, without copying the current name.

### 8.2. Transitive path in OrderItems_2NF

Consider:

```text
OrderItems_2NF(
    order_id, line_no, product_id, product_name,
    quantity, unit_price_vnd
)

(order_id, line_no) -> product_id
product_id          -> product_name
```

A product can appear in multiple lines; `product_id` is not a superkey of the order-lines table. If `product_name` is the current catalog name, this is a transitive FD from the line key through product ID to product name.

Fix it by moving `product_name` to `Products`, while `OrderItems` keeps `product_id` as an FK.

### 8.3. A more accurate definition of 3NF than the slogan

A common slogan is: **"No transitive dependencies of non-prime attributes on the key."** It is helpful in simple examples, but **not a complete general definition** if a table has multiple candidate keys.

A relation is in **3NF** when for **every non-trivial FD** `X → A` in the dependency set implied by business rules (with a single attribute on the RHS), **at least one** of the following holds:

1. **X is a superkey**; or
2. **A is a prime attribute**, meaning it participates in at least one candidate key.

A **non-trivial** FD means A is not already in X. This condition prevents common anomaly-causing dependencies of non-prime attributes, while permitting certain special cases that the stronger BCNF forbids.

In `Orders_2NF`, `customer_id → customer_name` violates 3NF because:

- `customer_id` is **not** a superkey of the orders table.
- `customer_name` is a **non-prime** attribute.

In `OrderItems_2NF`, `product_id → product_name` violates 3NF for the same reason.

### 8.4. Schema after normalization

Split into four tables:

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
    customer_id FK -> Customers.customer_id,
    ordered_at
)

OrderItems(
    order_id FK -> Orders.order_id,
    line_no,
    product_id FK -> Products.product_id,
    quantity,
    unit_price_vnd,
    PK(order_id, line_no)
)
```

Diagram:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"
    CUSTOMERS {
        bigint customer_id PK
        text customer_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        bigint unit_price_vnd
    }
```

Within each table, under the declared FD set:

- `Customers`: `customer_id → customer_name`, LHS is PK.
- `Products`: `product_id → product_name`, LHS is PK.
- `Orders`: `order_id → customer_id, ordered_at`, LHS is PK.
- `OrderItems`: `(order_id,line_no) → product_id, quantity, unit_price_vnd`, LHS is PK.

Under these business assumptions, the tables **no longer have partial or transitive dependencies that violate 3NF**. Appropriate PK/FK placement gives customer and product data dedicated sources of management.

## 9. PostgreSQL SQL: implementing the normalized model

### 9.1. Creating the schema

The statements below are self-contained in a fresh test database. For easy inspection, IDs are entered explicitly; a real application may use IDENTITY columns and `INSERT ... RETURNING`.

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
                  CHECK (length(btrim(customer_name)) > 0)
);

CREATE TABLE products (
    product_id    BIGINT PRIMARY KEY,
    product_name  TEXT NOT NULL
                  CHECK (length(btrim(product_name)) > 0)
);

CREATE TABLE orders (
    order_id   BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
                REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL
                   REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL
                   REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Constraints protect three layers:

- **Entity:** `PRIMARY KEY` identifies customers, products, orders, and order lines.
- **Referential:** FKs prevent orders from pointing to non-existent customers, or lines from pointing to non-existent orders/products.
- **Domain:** `NOT NULL` and `CHECK` prevent missing required fields, non-positive quantities, and negative prices.

This illustrates how **functional dependency and normalization** thinking connects with **keys, integrity constraints, and SQL** in DATABASE_FUNDAMENTALS.

### 9.2. Inserting data corresponding to the wide table

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (7, 'An'), (8, 'Bình');

INSERT INTO products (product_id, product_name)
VALUES (10, 'Thermos Bottle'), (20, 'Notebook');

INSERT INTO orders (order_id, customer_id, ordered_at)
VALUES
    (1001, 7, TIMESTAMPTZ '2026-12-01 09:00:00+07'),
    (1002, 7, TIMESTAMPTZ '2026-12-02 10:00:00+07'),
    (1003, 8, TIMESTAMPTZ '2026-12-03 11:00:00+07');

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
)
VALUES
    (1001, 1, 10, 2, 120000),
    (1001, 2, 20, 1, 45000),
    (1002, 1, 20, 3, 45000),
    (1003, 1, 10, 1, 130000);
```

The four order lines still preserve full quantities and unit prices. The difference is that **the current names of customers and products are stored in only one place**.

### 9.3. Joining tables to reconstruct the report

```sql
SELECT
    oi.order_id,
    oi.line_no,
    DATE(o.ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS order_date,
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM order_items AS oi
JOIN orders AS o
  ON o.order_id = oi.order_id
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN products AS p
  ON p.product_id = oi.product_id
ORDER BY oi.order_id, oi.line_no;
```

In content, the output matches the **four order lines** in the wide table; descriptive attributes are **JOINed** from authoritative tables.

**Note:** `customer_name` and `product_name` here are **current values**. If historical invoices must be printed with exact purchase-time names, snapshot fields or a versioning system must be defined per requirements. SQL `JOIN` does not automatically restore a past name once the catalog changes.

### 9.4. Updating a customer name in one place

```sql
UPDATE customers
SET customer_name = 'An Nguyễn'
WHERE customer_id = 7;
```

Customer 7's orders remain linked to the same customer record via `customer_id`. When querying the current name, we consistently get "An Nguyễn" **without** updating multiple order-line rows.

Similarly, changing the catalog name of product 10 requires updating only one row in `products` if it represents the current name.

### 9.5. Total merchandise value per order

```sql
SELECT
    oi.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS goods_total_vnd
FROM order_items AS oi
GROUP BY oi.order_id
ORDER BY oi.order_id;
```

| order_id | goods_total_vnd |
| ---: | ---: |
| 1001 | 285000 |
| 1002 | 135000 |
| 1003 | 130000 |

Calculations rely on **the locked-in unit price on the line**, not on a catalog price that can change. This is a crucial principle when normalizing a transactional system.

## 10. Does decomposition lose information?

If tables are split carelessly, we might be unable to rejoin the original data, or generate **spurious tuples**. Therefore a decomposition should be evaluated against at least two criteria:

1. **Lossless join:** Can the child tables be joined to recover the exact original tuples under the declared FDs without generating spurious combinations?
2. **Dependency preservation:** Can necessary dependencies be enforced via constraints on the child tables without continuously joining multiple tables to check them?

### 10.1. Why is the example lossless?

In this model:

- `customer_id` is the PK of `Customers`. Each `Orders.customer_id` references **one** customer row.
- `product_id` is the PK of `Products`. Each `OrderItems.product_id` references **one** product row.
- `order_id` is the PK of `Orders` and an FK in `OrderItems`.
- `(order_id,line_no)` still identifies exactly one order line.

Consequently, `JOIN` operations over proper keys do not multiply a row into multiple rows simply because a customer or product ID has duplicate records. Under the assumptions and constraints of the example, we preserve equivalent information when moving from the wide table to four tables.

**This does not mean every table split is lossless.** If split and joined only on an attribute that lacks sufficient determination, two tables can combine to produce pairs that never existed.

### 10.2. Short example of a flawed decomposition

An original table:

| student | course | instructor |
| --- | --- | --- |
| An | SQL | Mai |
| Bình | SQL | Long |

If split into:

- `StudentCourse(student, course)`.
- `CourseInstructor(course, instructor)`.

Then joined **only on `course`**, we get four pairs, including "An–Long" and "Bình–Mai," even though they did not exist in the original data. This shows a decomposition **can be lossy in the sense of false reconstruction** if `course → instructor` does not actually hold: the SQL course in the example had two instructors across different students.

If the business guarantees each course has a single unique instructor during a period, the scope must be modeled properly—e.g., `(course_id, term_id) → instructor_id` for a term-based class offering. Never assume an FD just because column names suggest one.

### 10.3. Dependency preservation in the example

Core FDs are placed in natural locations:

| Original FD | Table holding the rule | Basic enforcement mechanism |
| --- | --- | --- |
| `customer_id → customer_name` | `Customers` | PK `customer_id` |
| `product_id → product_name` | `Products` | PK `product_id` |
| `order_id → customer_id, ordered_at` | `Orders` | PK `order_id` |
| `(order_id,line_no) → product_id,quantity,unit_price_vnd` | `OrderItems` | Composite PK |

Note that PK/FK constraints **ensure key uniqueness and reference validity**, while business change rules and name quality still require application logic or other constraints. In complex problems, a decomposition reaching a higher normal form may **fail to preserve every dependency** locally within individual tables; checkability and enforcement cost must be weighed.

## 11. Distinguishing 3NF and BCNF

### 11.1. Where is BCNF stronger than 3NF?

**Boyce–Codd Normal Form (BCNF)** requires that for **every non-trivial FD** `X → Y`, **X must be a superkey**.

Meanwhile, 3NF additionally permits cases where the RHS is a **prime attribute**. Therefore:

\[
\text{BCNF} \Rightarrow \text{3NF},
\]

but the converse **does not always hold**.

Theoretical example `R(A,B,C)` with FD set:

```text
AB -> C
C  -> B
```

The candidate keys are **AB** and **AC**:

- `AB⁺ = {A,B,C}` by `AB → C`.
- `AC⁺ = {A,C,B}` by `C → B`.
- `C⁺ = {C,B}`, missing A; C is not a superkey.

The FD `C → B` **violates BCNF** because C is not a superkey. Yet it is **permitted under 3NF**, because B is a prime attribute (it belongs to candidate key AB). This example illustrates why the slogan "3NF means no transitive paths" is imprecise in all multi-candidate-key scenarios.

### 11.2. Should we always push to BCNF?

Do not pursue formal goals while forgetting practical use:

- 3NF strongly reduces data anomalies and has decomposition/synthesis methods that preserve dependencies.
- BCNF eliminates additional types of redundancy, yet in some cases makes enforcing FDs across separate tables difficult.
- **Lossless join**, **dependency preservation**, query needs, business rules, and operational costs all need consideration.
- Normalization does not replace designing **keys, transactions, access control, and indexes**.

In the decomposed order example, every core FD has a table's PK as its LHS; these tables satisfy **BCNF under the stated assumed FDs**. That does not mean every e-commerce schema must adopt these exact four tables.

## 12. Cases that "look like FDs" but are not

### 12.1. Current product price vs. sold price

If a catalog table has `product_id → current_price_vnd` (each product has one current price), that does not mean the selling price on every order equals the current price.

```text
Products(product_id, current_price_vnd)
OrderItems(order_id, line_no, product_id, unit_price_vnd)
```

- `current_price_vnd` describes the catalog at the **present moment**.
- `unit_price_vnd` describes the **agreement at sale time**.
- The same `product_id` can have many `unit_price_vnd` values across different orders.

Keeping `unit_price_vnd` in `OrderItems` is **intentional historical snapshot storage**, not a normalization bug to eliminate.

### 12.2. Name at purchase time vs. current catalog name

If invoices must preserve the **product name at purchase time**, `product_name_at_purchase` can be stored in `OrderItems` as a snapshot rule. In that case, `product_id → product_name_at_purchase` must not be declared if names can change over time.

Two columns:

- `Products.product_name`: current name.
- `OrderItems.product_name_at_purchase`: name locked for the transaction.

can validly coexist because they describe **two different facts**.

### 12.3. Temporal dependency: does the key need a term?

If a course's instructor changes by academic term, the FD:

\[
\text{course\_id} \rightarrow \text{instructor\_id}
\]

no longer holds on a multi-term history table. More appropriate may be:

\[
(\text{course\_id},\text{term\_id})
\rightarrow \text{instructor\_id}.
\]

This leads to a `CourseOfferings` entity or term-level assignment table. To normalize properly, choose a **natural key with the right scope** instead of splitting "instructor" just because a person's name repeats.

### 12.4. One person can have multiple emails

If a learner has multiple emails, `learner_id → email` is false in a model where **each email is a row**. Then:

```text
Learners(learner_id PK, full_name)

LearnerEmails(
    learner_id FK,
    email,
    ...rules for verified/primary email...
)
```

A composite key or a dedicated ID per email address can be used. "A learner has one current primary email" and "a learner has multiple contact emails" are two different rules leading to different FDs and structures.

### 12.5. NULL makes verifying FDs in SQL harder

If `customer_name` contains `NULL`, PostgreSQL's `COUNT(DISTINCT customer_name)` **does not count NULL**, so it is not a complete check for all "customer name" conflicts.

Clarify explicitly:

- Must the field be `NOT NULL`?
- Does NULL mean unknown, not applicable, or invalid data?
- When two records share the determinant value, what is the NULL policy on the dependent side?

FD theory idealizes values over well-defined domains; in real SQL implementation, design `NOT NULL`, keys, and missing-data handling accordingly. Never use a naive duplicate-detection query to conclude all dependencies hold.

## 13. Detecting functional dependency issues in existing data

In a migration project, before splitting tables, helper queries can find **signs** of violations of expected rules.

Suppose there is a legacy `order_lines_wide` table with columns as in section 5. The statements below **illustrate legacy data checks**; the legacy table is not created in the section 9 script.

### 13.1. Does one order have multiple customer IDs?

```sql
SELECT order_id, COUNT(DISTINCT customer_id) AS customer_count
FROM order_lines_wide
GROUP BY order_id
HAVING COUNT(DISTINCT customer_id) > 1;
```

If rows are returned, `order_id → customer_id` is violated in the data (for non-NULL values). If no rows are returned, it only means **no counterexample was observed by this check**; NULL data, ingestion sources, and business commitments must still be examined.

### 13.2. Does one customer ID have multiple current names?

```sql
SELECT
    customer_id,
    COUNT(DISTINCT customer_name) AS distinct_names
FROM order_lines_wide
WHERE customer_id IS NOT NULL
GROUP BY customer_id
HAVING COUNT(DISTINCT customer_name) > 1;
```

If results appear, clarify which name is considered current, or whether the names are actually **snapshots at different times**. Do not arbitrarily pick the "latest" name without understanding the data source.

### 13.3. Does one line key have multiple records?

```sql
SELECT order_id, line_no, COUNT(*) AS row_count
FROM order_lines_wide
GROUP BY order_id, line_no
HAVING COUNT(*) > 1;
```

Any result warrants investigation when the model requires `(order_id,line_no)` to be unique. However, some duplicate rows may result from a `JOIN` during report export rather than duplicated source data. Check **the right source table and data grain**.

### 13.4. Interpreting check results

`GROUP BY`/`COUNT` queries are **diagnostic** tools, not substitutes for defining FDs from business rules. A 100-row dataset might happen to have no two people with the same name; that does not make `name → customer_id` a reliable rule.

A data audit should combine **business interviews, API analysis, real data, existing constraints, and edge-case testing**.

## 14. Designing new schemas and migrating: avoiding data drift

### 14.1. Creating new tables with proper keys and constraints

For new applications, set up authoritative parent tables and FKs from the start as in section 9. `customer_id` in `Orders` and `product_id` in `OrderItems` should reference valid PKs.

Additionally, indexes can be created for common queries:

```sql
CREATE INDEX idx_orders_customer
    ON orders(customer_id);

CREATE INDEX idx_order_items_product
    ON order_items(product_id);
```

In PostgreSQL, PKs already have supporting indexes. FKs **do not automatically create indexes on the child side**, so consider indexing `orders.customer_id` or `order_items.product_id` when related queries, deletes, or updates need them. Indexes do not replace FDs or integrity constraints.

### 14.2. Phased migration

If an application uses a wide table, normalization can follow these steps:

1. **Survey FDs from business rules:** confirm "an order has one customer," "a product ID has one current name," "selling price is locked per line."
2. **Audit and clean legacy data:** find duplicate `(order_id,line_no)`, conflicting data, missing customer/product IDs, and NULL values.
3. **Create new tables with PK/FK and CHECK:** determine proper creation and loading order.
4. **Load parent tables:** `Customers` and `Products` with one row per ID after resolving conflicting data.
5. **Load `Orders` and `OrderItems`:** preserve line keys and locked prices; verify total order/line counts and sample order totals.
6. **Switch write paths:** have the application write to the new tables transactionally, avoiding partial writes only to the legacy table.
7. **Switch read paths:** replace wide-table queries with `JOIN`s or appropriate views.
8. **Reconcile before retiring the legacy table:** verify record counts, total amounts, FKs, permissions, and rollback capability.

Do not blindly run `SELECT DISTINCT` to pick customer/product names when conflicting data is found. `DISTINCT` only removes identical tuples; it **does not know which record holds the correct business value**.

### 14.3. Writing an order in a single transaction

When creating a new order with two line items:

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, ordered_at)
VALUES (
    1004, 7, TIMESTAMPTZ '2026-12-04 15:00:00+07'
);

INSERT INTO order_items(
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1004, 1, 10, 1, 125000),
    (1004, 2, 20, 2, 45000);

COMMIT;
```

If inserting line items fails, the application must `ROLLBACK` rather than leaving a new order unexpectedly without details. FKs prevent lines from pointing to non-existent orders/products; `CHECK` blocks negative quantities. However, **a line-side FK does not automatically guarantee each order has at least one line**, so the business still needs transactional workflows and additional checks if that rule is mandatory.

### 14.4. Normalization and performance

Decomposition stores many facts once, in exchange for needing `JOIN`s in some queries. That does not mean normalization is "always slow" or denormalization is "always fast."

Performance depends on:

- Row counts, data distribution, and the number of tables involved.
- Indexes on PKs/FKs and actual filter predicates.
- `JOIN` plans and the volume of data the application needs to fetch.
- Update frequency, concurrency, and the cost of maintaining multiple copies.
- OLTP/OLAP reporting needs and whether dedicated summary tables/materialized views exist.

**Controlled denormalization** is viable once workloads are measured and a synchronization strategy is in place, but FDs and authoritative data sources should be understood before copying data for optimization. For financial data, historical locked-in values are not "arbitrary caches" that can be discarded.

## 15. Common mistakes

| Mistake | Why it is wrong | Correct mindset |
| --- | --- | --- |
| Seeing two columns without duplicates in a sample and concluding an FD exists | Sample data does not prove a rule for all valid states | Establish FDs from business rules; use data to find counterexamples |
| Treating `X → Y` as ID X "calculates" Y | FDs express unique determination, not mathematical formulas | Distinguish data determination from computation |
| Thinking a full FD means every column is `NOT NULL` | "Full" examines LHS subsets, not missing values | Check proper subsets of the determinant |
| Calling `order_id → ordered_at` "partial" without stating the composite key | A single-column LHS has no non-empty subset to drop | State "partial **with respect to key `(order_id,line_no)`**" |
| Assuming 2NF eliminates all data repetition | 2NF only blocks partial dependencies of non-prime attributes on candidate keys | After 2NF, still check transitive dependencies / 3NF |
| Describing 3NF solely as "no transitivity" in all cases | Misses prime-attribute exceptions and multiple candidate keys | Use the criterion: X is a superkey or A is prime |
| Moving `unit_price_vnd` into the products table | A line's locked price does not depend solely on product ID | Keep transaction price on the order line |
| Assuming every product name stored in orders depends on `product_id` | Name **at purchase time** can change over time | Distinguish historical snapshots from current catalog names |
| Splitting tables on a joining attribute that lacks determination | `JOIN` can produce spurious rows | Verify lossless join |
| Forgetting PK/FK constraints after splitting tables | Orphan data, duplicate keys, and incorrect queries | Create keys/constraints and run verified migrations |
| Thinking normalization solves all business logic | Cross-row rules, permissions, and concurrency are not automatically enforced | Use transactions, access controls, and supplemental mechanisms |
| Using `COUNT(DISTINCT col)` to prove FDs regardless of NULLs | NULLs may be ignored and missing data unexamined | Define NULL rules and perform thorough checks |
| Merging all historical versions into one "current" FD | Ignores effective timestamps | Scope keys and dependencies temporally |

## 16. Practice exercises

### Exercise 1 — Classifying dependencies

Suppose `EnrollmentWide(student_id, course_id, term_id, student_name, course_title, final_grade)` has candidate key `(student_id, course_id, term_id)`. Rules:

```text
student_id -> student_name
course_id  -> course_title
(student_id, course_id, term_id) -> final_grade
```

**Question:** Which attributes depend **fully** on the composite key, and which depend **partially**? Is the table in 2NF?

**Hint:** `final_grade` fully depends on all three key components assuming each student has a separate grade per course per term. `student_name` needs only `student_id`; `course_title` needs only `course_id` — these are partial dependencies of non-prime attributes. The table is not in 2NF.

### Exercise 2 — Finding transitive paths

Table `Employees(employee_id, department_id, department_name)` has key `employee_id` and FDs:

```text
employee_id   -> department_id
department_id -> department_name
```

**Question:** What is the transitive path? How should the schema be split to avoid repeating department names on every employee?

**Hint:** `employee_id → department_id → department_name`. Create `Departments(department_id PK, department_name)` and `Employees(employee_id PK, department_id FK)`. Each employee still belongs to one department as assumed, while the department name is managed in one table.

### Exercise 3 — Computing closure

Given:

```text
R(A, B, C, D, E)
A  -> B
BC -> D
D  -> E
```

**Question:** Compute `(A,C)⁺`. Is `(A,C)` a superkey? Can either A or C be dropped while still deriving all attributes?

**Hint:** Start `{A,C}`; by `A → B` add B; with B,C add D; with D add E. Closure is `{A,B,C,D,E}`. `(A,C)` is a superkey and minimal under the given FDs, since `A⁺` only has A,B and `C⁺` only has C.

### Exercise 4 — Current price vs. transaction price

Product `product_id = 10` sold on two different days at unit prices of 120,000 and 130,000 VND.

**Question:** Does `product_id → unit_price_vnd` hold? If the product has `current_price_vnd` in the catalog, which price field is allowed to move to `Products`?

**Hint:** No FD exists for **the unit price at sale time**. `current_price_vnd` is a catalog attribute at the current time and can live in `Products`; keep `unit_price_vnd` in `OrderItems`.

### Exercise 5 — Full or partial dependency?

Suppose `OrderLines(order_id, line_no, product_id, quantity, ordered_at)` has key `(order_id,line_no)`, and all lines of an order share the same order timestamp.

**Question:** Evaluate the dependencies of `quantity` and `ordered_at` on the composite key.

**Hint:** `quantity` is fully dependent if both order ID and line number are needed; `ordered_at` is partially dependent because `order_id → ordered_at`.

### Exercise 6 — Lossless decomposition?

Given two original rows:

```text
(student, course, instructor)
(An,   SQL,    Mai)
(Bình, SQL,    Long)
```

A designer splits into `StudentCourse(student,course)` and `CourseInstructor(course,instructor)`.

**Question:** Which extra rows does joining on `course` produce? Why is such a split only valid when FDs support it?

**Hint:** Spurious pairs `(An, SQL, Long)` and `(Bình, SQL, Mai)` appear. In the original data, one SQL course had two instructors, so `course → instructor` is false. Joining on course fails to preserve the exact original relation.

### Exercise 7 — Multi-component keys and 3NF

In schema `R(A,B,C)` with FDs `AB → C` and `C → B`, find the candidate keys and state whether the relation can be in 3NF yet not in BCNF.

**Hint:** Candidate keys are **AB** and **AC**. In `C → B`, C is not a superkey, yet B is a prime attribute, so it satisfies 3NF; it violates BCNF.

### Exercise 8 — Redesigning library data

Table `LoansWide(loan_id, borrower_id, borrower_name, book_copy_id, book_title, borrowed_at, due_at)` has key `loan_id`. Suppose:

```text
loan_id      -> borrower_id, book_copy_id, borrowed_at, due_at
borrower_id  -> borrower_name
book_copy_id -> book_title
```

**Question:** Does the table have a **partial dependency on PK**? What transitive paths exist? Propose tables after normalization.

**Hint:** The PK has a single column, so there is no partial dependency on a composite key here. Paths `loan_id → borrower_id → borrower_name` and `loan_id → book_copy_id → book_title` exist. Split into `Borrowers`, `BookCopies`, and `Loans` with PKs/FKs. If multiple physical copies belong to one book title, also distinguish `BookTitles` and `BookCopies` per business rules.

### Exercise 9 — Choosing semantically accurate column names

An invoice sent to a customer must preserve the recipient's name at invoice issuance time, even if the customer later changes their display name.

**Question:** Should `customers.customer_name` always be fetched via `JOIN` when reprinting an invoice? Does storing `recipient_name_at_issue` on the invoice necessarily violate 3NF?

**Hint:** Do not use the current name to replace published historical info. `recipient_name_at_issue` is a **locked value for the invoice**; it does not follow `customer_id → recipient_name_at_issue` across invoices issued at different times. Storing a well-defined snapshot can be valid.

## 17. Checklist when analyzing functional dependencies

Before splitting a table, verify:

| Question | Why does it matter? |
| --- | --- |
| Which **entity/event** does one row represent? | Determines proper grain and key |
| What are all the **candidate keys**, not just the chosen PK? | 2NF/3NF examine all candidate keys |
| Which FDs are **business-guaranteed**, and which are only observed in sample data? | Avoids normalizing based on guesses |
| Does the LHS of an FD require **all** its components? | Identifies full dependencies |
| Does any non-prime attribute depend on **part of a composite key**? | Detects 2NF violations |
| Is there **X → Y → Z** with Y not a superkey and Z non-prime? | Detects typical 3NF violations |
| Are **current prices** distinguished from **locked historical values**? | Prevents corrupting transaction accuracy |
| After decomposition, can `JOIN` create spurious tuples? | Ensures lossless join |
| Can FDs and business rules still be enforced with constraints? | Evaluates dependency preservation |
| Do new tables have appropriate **PK/FK/NOT NULL/CHECK**? | Ensures enforced integrity |
| Can migration keep data consistent while the app writes? | Prevents introducing bugs during cutover |
| Should performance be measured and indexes added for real queries? | Balances normalization with operations |

## 18. Key notes

**A full functional dependency** occurs when **the entire determinant attribute set** is required. **A partial functional dependency** occurs when **part of the determinant** already suffices; in 2NF checks, this is problematic when a non-prime attribute depends on part of a composite candidate key. **A transitive functional dependency** occurs when an attribute is derived through an intermediate attribute; for 3NF, the concern is FDs whose left-hand side is not a superkey and whose right-hand side is not a prime attribute.

The normalization workflow can be pictured as:

```text
Analyze business rules and FDs
        |
        v
Find all candidate keys
        |
        v
1NF: model attributes and rows cleanly
        |
        v
2NF: remove partial dependencies of non-prime attributes
        |
        v
3NF: remove FDs violating superkey / prime-attribute criteria
        |
        v
Verify lossless join, dependency preservation,
PK/FK, transactions, queries, and performance
```

Not every repeated value is an error: **selling unit prices and names locked at document issuance** may need to be preserved historically, even if the current catalog changes. What matters is naming and defining **the exact semantics of each attribute**, then analyzing FDs on those semantics.

This is the foundation for moving from understanding tables/keys to **designing reliable relational schemas** in DATABASE_FUNDAMENTALS: data is stored in the right place, constraints can be enforced, reports do not drift unexpectedly, and the system has a sound basis for scaling, tuning, and maintenance.
