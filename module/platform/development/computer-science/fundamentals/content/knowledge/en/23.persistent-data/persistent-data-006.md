# Schemas, Data Redundancy, and Update Anomalies

A store tracks orders in a single table. Every time a customer buys a product, the table records the customer's name, email, address, product name, and price. At first this looks handy: reading one row tells you both the buyer and the item. Yet one day a customer changes their email, forcing an admin to edit dozens of rows. Miss a single row, and the same customer ends up with two emails. Delete the last order, and the customer's record vanishes. Try adding a new customer who has not bought anything yet, and there is no order row to attach them to.

The root issue is not one bad SQL query. It starts with the **schema**: which facts we organize into which tables, which keys identify entities, which attributes depend on which entities, and which relationships must hold across inserts, updates, and deletes.

~~~text
An "all-in-one" table:

OrderLinesFlat
┌──────────┬─────────────┬──────────────────┬────────────┬──────────────┐
│ order_id │ customer_id │ customer_email   │ product_id │ product_name │
├──────────┼─────────────┼──────────────────┼────────────┼──────────────┤
│ O100     │ C01         │ an@example.test  │ P01        │ Bút xanh     │
│ O100     │ C01         │ an@example.test  │ P02        │ Sổ A5       │
│ O101     │ C01         │ an@example.test  │ P01        │ Bút xanh     │
│ O102     │ C02         │ binh@example.test│ P02        │ Sổ A5       │
└──────────┴─────────────┴──────────────────┴────────────┴──────────────┘

    One fact: C01's current email = an@example.test
              is repeated three times.

    One fact: P01's current name = Bút xanh
              is repeated twice.
~~~

Email addresses ending in `example.test` in this lesson are fictitious instructional data. Table names, column names, and codes are illustrative; no live database is queried or altered.

This lesson, **"Schemas, Data Redundancy, and Update Anomalies,"** belongs to the **Persistent Data** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. It connects core computer science ideas—information representation, modeling, logic, data structures, and correctness—with how database management systems store and maintain data over time. Whenever evaluating normalization or denormalization, we identify the **facts to represent, dependency rules, constraints, and transactions** instead of mechanically applying a table-splitting formula.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **schemas**, tables, rows, columns, value domains, records, keys, and data constraints in a relational database.
2. Distinguish **redundancy caused by repeating the same current fact** from intentional copies storing **history, snapshots, or query-serving read models**.
3. Spot **update anomalies**, **insertion anomalies**, and **deletion anomalies** in a concrete schema.
4. Describe **functional dependencies (FDs)**, candidate keys, primary keys, foreign keys, and composite keys.
5. Check **full key dependency**, partial dependency, and transitive dependency.
6. State the intuition behind **1NF, 2NF, 3NF, and BCNF**, understanding why they rest on dependencies and business assumptions.
7. Perform a sound decomposition from a flat order-lines table into customers, products, orders, and order lines.
8. Explain **lossless decomposition** and **dependency preservation** pragmatically.
9. Choose and specify SQL constraints such as `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, and `CHECK`.
10. Distinguish **schema correctness** from **transaction atomicity and isolation**, even when concurrent tasks modify data.
11. Recognize the difference between **current state** and **historical events**, avoiding "normalizing away" unit prices at purchase time, shipping addresses, or transaction evidence.
12. Reason about when **denormalization**, summary tables, caches, replicas, and matching update/sync mechanisms are needed.
13. Analyze the impact of **migrations**, adding/modifying constraints, and backfilling existing data.
14. Test insert/update/delete scenarios and verify data invariants via SQL queries.
15. Choose a data model driven by **real problems and queries** rather than equating normalization with absolute performance.

## 2. What Is a Data Schema?

A **database schema** specifies structure and enforceable rules for stored data: which tables/relations exist, column data types, keys identifying records, relationships across tables, and invariants that must hold.

### 2.1. From Scattered Data to a Model

Consider a domain with customers, products, and orders:

- **Customer:** customer code, current email, display name.
- **Product:** product code, current name, current list price.
- **Order:** order code, placing customer, creation timestamp, status.
- **Order line:** one product, quantity, locked unit price at purchase time, attached to a specific order.

At least four distinct kinds of facts appear immediately. Packing all of them into one row can represent values, yet keeping updates consistent quickly breaks down.

### 2.2. Simple Table Definition Example

Conceptual relational SQL syntax:

~~~sql
CREATE TABLE customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    current_name VARCHAR(100) NOT NULL,
    current_email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id VARCHAR(20) PRIMARY KEY,
    current_name VARCHAR(150) NOT NULL,
    list_price DECIMAL(12, 2) NOT NULL,
    CHECK (list_price >= 0)
);
~~~

- `VARCHAR(n)` represents strings up to maximum length per DBMS/collation rules.
- `DECIMAL(12, 2)` stores exact base-10 monetary figures in supporting DBMSs rather than uncontrolled binary floats.
- `PRIMARY KEY` identifies rows in the table per DB rules.
- `UNIQUE` expresses uniqueness **only if the business genuinely requires it**. In reality, emails may change or be shared under certain policies, so never impose `UNIQUE` before verifying domain rules.
- `CHECK` and `NOT NULL` prevent nonsensical values, though supported expressions and `NULL` semantics vary by DBMS.

This snippet is not a complete production schema: real tables also add indexes, timestamps, collations, edit/delete policies, security, and more.

### 2.3. A Schema Is Not Just Today's Sample Rows

Two tables can hold identical rows today yet differ in **constraints**. Table A forbids duplicate customer codes via a primary key; Table B does not. Seeing zero duplicates today **does not prove** Table B prevents duplicates tomorrow.

Schema design specifies **what data is allowed to exist** and which relationships must hold. Inspecting a few sample rows reveals current state, not all business rules.

### 2.4. Keys and Identifiers

A **superkey** is an attribute set uniquely identifying each row under the active dependency rules. A **candidate key** is a minimal superkey: dropping any attribute loses uniqueness. A **primary key** is one candidate key chosen as the table's main identifier.

Keys may be:

- **Natural keys:** country codes or business codes, if genuinely unique and stable within scope.
- **Surrogate keys:** generated identifiers like `customer_id` carrying little intrinsic business meaning.
- **Composite keys:** combinations of columns, e.g., `(order_id, line_no)` identifying one line within an order.

Generated IDs simplify foreign-key references yet **do not replace uniqueness constraints on business keys**. If each verified user may hold at most one account, express and enforce that rule explicitly.

### 2.5. Logical Schema vs. Physical Schema

The **logical model** defines Customer, Order, and their relationships. The **physical model** governs table layouts, indexes, partitions, storage, clustering, and execution paths. Related, yet distinct.

You can keep a normalized logical model and add indexes for speed **without duplicating business facts**. Creating a materialized summary table or cache column, by contrast, adds **derived data requiring synchronization**, not merely an index.

## 3. Data Redundancy: Repeating One Fact in Multiple Places

**Data redundancy** in relational design typically means recording the same business fact in multiple rows or locations so a single logical change forces updating multiple places to stay consistent.

### 3.1. Example of a Flat Order-Lines Table

Consider table `order_lines_flat`:

| order_id | order_date | customer_id | customer_name | current_email | product_id | current_product_name | quantity |
|---|---|---|---|---|---|---|---:|
| O100 | 2026-01-05 | C01 | An | an@example.test | P01 | Bút xanh | 2 |
| O100 | 2026-01-05 | C01 | An | an@example.test | P02 | Sổ A5 | 1 |
| O101 | 2026-01-06 | C01 | An | an@example.test | P01 | Bút xanh | 3 |
| O102 | 2026-01-07 | C02 | Bình | binh@example.test | P02 | Sổ A5 | 1 |

Each row records a product appearing in an order. Assuming each product appears at most once per order here, `(order_id, product_id)` acts as a temporary composite key. In real stores, one product can appear on multiple promo/lot lines; then `line_no` or `order_line_id` is needed as the identifier.

Assumed rules:

- One `customer_id` determines a customer's **current name and email**.
- One `product_id` determines a product's **current name**.
- One `order_id` determines an order's **creation date and customer**.
- Each `(order_id, product_id)` pair determines **quantity** in this example.

Facts about customers and products repeat across every order line. If C01 places 50 orders averaging 4 lines each, the same current email repeats roughly 200 times.

### 3.2. Redundancy Costs More Than Bytes

Beyond extra disk bytes, repeating facts creates:

1. **Multiple update targets:** changing one current email touches many rows.
2. **Contradictory states:** one row retains the old email while another shows the new one.
3. **Inability to store independent entities:** a new customer with zero orders has nowhere to live.
4. **Accidental data loss:** deleting the last order erases the customer profile too.
5. **Hard-to-enforce invariants:** the DB cannot automatically force scattered copies of one fact to agree without extra tooling.

Wasting a few bytes rarely hurts as much as losing **invariant enforcement**.

### 3.3. Not Every Duplicate Value Is Harmful Redundancy

Two customers both named "An" do not duplicate one fact: each has their own record. Two order lines both having quantity 2 do not belong in a separate "quantities" table.

A value is a **redundant copy needing synchronization** only when multiple places represent the exact same logical fact. Ask:

> If one business value changes, which locations *must* change together for the system to tell one consistent truth?

If the answer is "many rows unrelated to the change event itself," the schema has redundancy worth addressing.

### 3.4. Current State Differs from Historical Snapshots

Suppose a product's current name is "Deluxe Blue Pen," while last year's invoice must still read "Blue Pen" as issued. Those two strings are **not conflicting copies of the same fact at the same instant**.

Similarly:

- `products.list_price`: **current** catalog list price.
- `order_lines.unit_price_at_purchase`: unit price **locked at purchase**.
- `customers.current_address`: current contact address.
- `orders.shipping_address_snapshot`: shipping address **locked for that order**.

"Normalizing" away historical prices to join against current catalog prices corrupts old invoices. Good design is not minimizing text repetition everywhere—it is **giving every fact a clear owner and validity time**.

## 4. Update Anomalies

### 4.1. Editing One Fact Forces Updating Many Rows

C01 changes email from `an@example.test` to `an.new@example.test`. Because C01's current email repeats across three lines, all three must update.

~~~sql
UPDATE order_lines_flat
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01';
~~~

This looks fine on tiny sample data, yet real risks persist:

- An import job misses rows or inserts new rows with the old email.
- Concurrent tasks overwrite different subsets.
- An app bug updates only one order instead of all rows for that customer.
- When copies disagree, there is no single source of truth.

### 4.2. Partial Updates Create Contradictory State

~~~sql
-- Buggy statement: updates email on only one order.
UPDATE order_lines_flat
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01'
  AND order_id = 'O100';
~~~

Resulting state:

~~~text
O100 / C01 → an.new@example.test
O101 / C01 → an@example.test
~~~

Under the rule "each `customer_id` has one current email," data now **violates the invariant** even though every individual row looks valid.

### 4.3. Extracting Customer Profiles Centralizes Updates

If current email lives strictly in `customers`:

~~~sql
UPDATE customers
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01';
~~~

Orders reference `customer_id` without copying current email onto every line. Reading current email from an order line needs a join, yet **updates target one clearly owned row**.

### 4.4. A Transaction Does Not Turn a Redundant Schema Into a Clean One

Wrapping bulk `UPDATE`s in a transaction prevents mid-query crashes from updating only half the rows, depending on DBMS guarantees. That reduces execution risk without **eliminating multi-copy storage**: every write path must still remember to update all copies consistently.

**Transactions keep multi-step mutations atomic; normalization reduces how many places hold the same fact.** They complement rather than replace each other.

## 5. Insertion Anomalies

### 5.1. Cannot Store a New Customer Without an Order

`order_lines_flat` requires `order_id` and `product_id` for its composite key. When customer C03 signs up without buying anything yet:

- There is no real `order_id`.
- There is no real `product_id`.
- Filling fake values invents a nonexistent order or order line.
- Allowing `NULL` in key columns or empty placeholder rows breaks "every row is a real order line."

This is an **insertion anomaly**: storing an independent fact forces fabricating another event.

### 5.2. Cannot Store an Unsold Product

New product P03 joins the catalog before any order exists. If product details live only inside order lines, there is no valid place to record P03. Workaround dummy values make data progressively harder to interpret.

### 5.3. Separating Entities Gives Independent Lifecycles

~~~sql
INSERT INTO customers (customer_id, current_name, current_email)
VALUES ('C03', 'Chi', 'chi@example.test');

INSERT INTO products (product_id, current_name, list_price)
VALUES ('P03', 'Thước 20 cm', 12000.00);
~~~

Adding customers and products no longer waits for an order. The schema mirrors each entity's **own lifecycle**.

### 5.4. Separating Tables Does Not Allow Arbitrary Rows Everywhere

Post-normalization, inserting into `order_lines` still requires valid existing `order_id` and `product_id` via foreign keys. That is not an anomaly: **an order line inherently belongs to an order and a product**.

The difference is we no longer force **independent customers or products** to depend on fake order lines to exist.

## 6. Deletion Anomalies

### 6.1. Deleting One Event Erases an Unrelated Fact

Customer C02 has only one order O102 with one line for P02. If `order_lines_flat` is the only place recording C02:

~~~sql
DELETE FROM order_lines_flat
WHERE order_id = 'O102';
~~~

Afterward, C02's name and current email are gone. **Deleting an order** accidentally wiped **the customer profile**, even though the business never requested deleting the customer.

Likewise, if P03 appeared on only one line, deleting that line erases the product name from the system.

### 6.2. Deleting Child Events Does Not Erase Parent Entities

With separate tables:

~~~sql
DELETE FROM order_lines
WHERE order_id = 'O102';

DELETE FROM orders
WHERE order_id = 'O102';
~~~

Rows in `customers` and `products` survive intact, provided reverse cascades were not mistakenly configured.

### 6.3. Intentional Entity Deletion Policies

When deleting a customer intentionally, specify clearly:

- Can a customer with existing orders be deleted?
- Must orders remain for auditing/accounting?
- Should personal fields be anonymized, soft-deleted, or minimized?
- Should foreign keys use `RESTRICT`, `SET NULL`, or `CASCADE`?
- Who is authorized, and what legal/retention rules apply?

An **anomaly** is *unintended data loss caused by bundling unrelated facts into one row*. Deliberate deletion under a retention policy is not an anomaly.

### 6.4. All Three Anomalies Summarized

| Anomaly | Valid business action | Bad consequence in flat table |
|---|---|---|
| **Update** | Customer changes current email | Must edit many rows; copies can diverge |
| **Insert** | Add new customer/product with no orders | No valid order line exists to store the fact |
| **Delete** | Delete an order or line | Erases the last record of customer or product |

These three failures form the classic motivation for designing schemas around **entities, dependencies, and lifecycles**.

## 7. Functional Dependencies: Deciding Which Entity Owns Each Fact

A **functional dependency** (FD) \(X\to Y\) means: across every valid state permitted by business rules, any two rows sharing the same attribute values \(X\) must also share the same attribute values \(Y\).

### 7.1. Dependencies in the Sales Domain

Suppose:

\[
\begin{aligned}
\text{customer\_id}&\to\text{current\_name,current\_email}\\
\text{product\_id}&\to\text{current\_product\_name,list\_price}\\
\text{order\_id}&\to\text{customer\_id,order\_date}\\
(\text{order\_id},\text{product\_id})&\to\text{quantity}.
\end{aligned}
\]

The last FD assumes **each product appears at most once per order**. If one product can appear on two lines with different promos, use key `(order_id, line_no)` or `order_line_id` instead of applying an outdated FD blindly.

### 7.2. FDs Are Domain Rules, Not Sample-Data Coincidences

Seeing a product in only one order today does not prove `product_id → order_id`. Seeing three customers living in the same city does not prove `city → customer_id`.

Ask: *"Given X, across **every valid business scenario**, is Y uniquely determined?"* If unsure, never embed an assumed FD into the schema.

### 7.3. Current Values and Historical Snapshots Follow Different FDs

In Catalog: `product_id → current_list_price`. In OrderLines: `order_line_id → unit_price_at_purchase`.

The two prices need not match: changing current catalog prices **must not alter locked invoice prices**. Carrying historical snapshots on order lines is not harmful redundancy when timestamps and ownership are explicit.

### 7.4. Candidate Keys, Composite Keys, and Full Dependency

A **superkey** uniquely identifies every tuple across all valid states. A **candidate key** is a minimal superkey: dropping any attribute destroys uniqueness. A **primary key** is the chosen main SQL identifier.

In `OrderLinesFlat`, `(order_id, product_id)` is a candidate key under our assumption; `order_id` alone fails because an order holds multiple products.

An attribute **fully depends** on key set \(K\) if \(K\to A\) and no proper subset of \(K\) determines \(A\). `quantity` fully depends on the pair, whereas `order_date` depends solely on `order_id`—a **partial dependency**.

### 7.5. Transitive Dependencies

From `order_id → customer_id` and `customer_id → current_email`, we derive:

\[
\text{order\_id}\to\text{current\_email}.
\]

Storing current email on every order places a Customer attribute inside Orders. Every new order creates yet another copy to update whenever an email changes.

### 7.6. Armstrong's Three Inference Axioms

1. **Reflexivity:** if \(Y\subseteq X\), then \(X\to Y\).
2. **Augmentation:** if \(X\to Y\), then \(XZ\to YZ\).
3. **Transitivity:** if \(X\to Y\) and \(Y\to Z\), then \(X\to Z\).

These rules derive implied FDs and **attribute closures**, though they do not guarantee the DBMS enforces corresponding constraints. For instance, given \(A\to B\), \(B\to C\), and \((A,D)\to E\), we have \(A^+=\{A,B,C\}\) and \((A,D)^+=\{A,D,B,C,E\}\).

## 8. 1NF: Avoiding Repeating Groups Packed into Fixed Columns

**First Normal Form (1NF)** is the relational baseline where attributes take values from defined domains without positional repeating groups masquerading as awkward inline sub-tables.

### 8.1. Flawed Repeating-Column Design

~~~text
orders(
  order_id,
  product_1, qty_1,
  product_2, qty_2,
  product_3, qty_3
)
~~~

This hard-caps orders at three products. Adding a fourth requires altering the schema; SQL queries must duplicate logic across columns.

Standard relational design:

~~~text
orders(order_id, ...)
order_lines(order_id, line_no, product_id, quantity, ...)
~~~

Each line item gets its own row; adding items is an `INSERT`, never a DDL column addition.

### 8.2. Comma-Separated Strings and JSON

A column `product_ids='P01,P02,P03'` frustrates foreign keys per product, row-level queries, and safe item updates. Junction tables fit better whenever elements carry **independent identities, constraints, and lifecycles**.

However, **never claim every JSON or array column violates 1NF under every model**. Modern DBMSs provide native JSON/array types and operators. Saving an opaque snapshot or signed payload as one unit value can be completely sound; examine *which nested elements require independent FDs and constraints*.

### 8.3. 1NF Does Not Fix All Anomalies

`order_lines_flat` in section 3 holds single values per cell with no `product_1, product_2`, yet customer emails still repeat across orders. 1NF falls short because **partial and transitive key dependencies** remain.

## 9. 2NF: Eliminating Partial Dependencies on Candidate Keys

A relation is in **2NF** when it is in 1NF and every **non-prime attribute** (not belonging to any candidate key) is fully functionally dependent on every candidate key—never on a proper subset of a composite key.

### 9.1. Order-Lines Table Violating 2NF

~~~text
OrderItemFlat(order_id, product_id, order_date, product_name, quantity)
Candidate key: (order_id, product_id)

order_id               → order_date
product_id             → product_name
(order_id, product_id) → quantity
~~~

- `order_date` depends solely on `order_id`.
- `product_name` depends solely on `product_id`.
- `quantity` depends on the full pair under our assumption.

The first two are **partial dependencies**, repeating order dates and product names across lines.

### 9.2. Splitting by Fact Owner

~~~text
Orders(order_id, order_date)
Products(product_id, product_name)
OrderLines(order_id, product_id, quantity)
~~~

Now renaming a product touches only `Products`; changing an order date touches only `Orders`; `quantity` stays attached to the line item.

### 9.3. Surrogate Keys Do Not Automatically Cure Anomalies

Replacing `(order_id, product_id)` with an auto-generated `order_line_id` while keeping `customer_email`, `order_date`, and `product_name` in the table leaves redundancy intact. A single-column primary key may formally meet 2NF under that key yet still fail 3NF via transitive dependencies.

**Adding an ID column is not normalization.** Examine candidate keys and business FDs, not merely which column carries `PRIMARY KEY`.

## 10. 3NF: Resolving Transitive Dependencies

### 10.1. Intuition

Suppose:

~~~text
Orders(order_id, order_date, customer_id, current_email)
order_id    → customer_id
customer_id → current_email
~~~

An order determines a customer, and the customer determines their current email—so current email **does not belong on each order**. Split into:

~~~text
Customers(customer_id, current_email)
Orders(order_id, order_date, customer_id)
~~~

When email changes, update one row in `Customers`. Orders retain only FK `customer_id`.

### 10.2. Formal Definition of 3NF

A relation is in **3NF** if for every non-trivial FD \(X\to A\) implied by the FDs, at least one holds:

1. \(X\) is a **superkey**; or
2. \(A\) is a **prime attribute** (part of some candidate key).

The folk slogan "every attribute depends on the key, the whole key, and nothing but the key" helps intuition yet **cannot replace the precise definition**, especially when multiple overlapping candidate keys exist.

### 10.3. Resulting Normalized Schema

~~~text
Customers(customer_id, current_name, current_email)
Products(product_id, current_name, list_price)
Orders(order_id, customer_id, order_date, status)
OrderLines(order_id, line_no, product_id, quantity, unit_price_at_purchase)
~~~

Core FDs:

\[
\begin{aligned}
\text{customer\_id}&\to\text{current\_name,current\_email}\\
\text{product\_id}&\to\text{current\_name,list\_price}\\
\text{order\_id}&\to\text{customer\_id,order\_date,status}\\
(\text{order\_id},\text{line\_no})&\to\text{product\_id,quantity,unit\_price\_at\_purchase}.
\end{aligned}
\]

Order lines store **purchase-time price** deliberately; historical invoice lines must never mutate when catalog list prices change.

### 10.4. `JOIN` Is Not a Design Defect

Fetching current product names for an order:

~~~sql
SELECT o.order_id, o.order_date,
       p.current_name AS current_product_name,
       ol.quantity, ol.unit_price_at_purchase
FROM orders AS o
JOIN order_lines AS ol ON ol.order_id = o.order_id
JOIN products AS p ON p.product_id = ol.product_id
WHERE o.order_id = 'O100'
ORDER BY ol.line_no;
~~~

Query optimizers and indexes execute joins efficiently. Never keep redundant copies just to dodge `JOIN`s if doing so jeopardizes correctness.

Conversely, historical invoices needing the **name at purchase time** must store `product_name_at_purchase` rather than joining current catalog names; accurate queries reflect **data semantics**, not join count alone.

## 11. BCNF: Determinants Must Be Superkeys

**Boyce–Codd Normal Form (BCNF)** requires every non-trivial FD \(X\to Y\) in a relation to have \(X\) be a **superkey**. BCNF is stricter than 3NF because it removes the prime-attribute exception on the right-hand side.

### 11.1. A Relation in 3NF That Violates BCNF

Assumptions:

- Students enroll in multiple courses.
- Each course has **exactly one instructor**.
- Within this problem's scope, each instructor teaches **exactly one course**.
- A student has at most one enrollment per course.

~~~text
Enrollments(student_id, course_id, instructor_id)

course_id     → instructor_id
instructor_id → course_id

Candidate keys:
  (student_id, course_id)
  (student_id, instructor_id)
~~~

All three attributes are **prime** because each belongs to a candidate key, satisfying 3NF. Yet `course_id` is not a superkey of `Enrollments` (many students take the same course), so `course_id → instructor_id` violates BCNF.

### 11.2. Splitting into Two Relations

~~~text
Courses(course_id, instructor_id)
Enrollments(student_id, course_id)
~~~

Instructor assignments live once in `Courses` rather than repeating per student. This split fits those **assumed FDs**. If in reality one instructor teaches multiple courses, `instructor_id → course_id` no longer holds and the model changes.

### 11.3. Why Not Always Push to the Highest Normal Form?

Some BCNF decompositions are **not dependency-preserving** over the original FD set, forcing cross-table checks to enforce constraints. Designers sometimes choose 3NF when preserving both lossless joins and local FD enforcement matters more.

Never normalize blindly by slogan "more tables is purer." Verify **losslessness, dependency preservation, and business goals**.

## 12. Lossless Decomposition and Dependency Preservation

### 12.1. Lossless Decomposition

Splitting relation \(R\) into \(R_1, R_2\) is a **lossless-join decomposition** if joining the projections reconstructs the exact original tuples without generating spurious rows.

For binary decompositions under FDs, a classic sufficient condition is that the shared attributes \(R_1\cap R_2\) functionally determine all of \(R_1\) or all of \(R_2\).

For example, `OrdersFlat(order_id, customer_id, customer_email)` with `customer_id → customer_email` splits losslessly into `Orders(order_id, customer_id)` and `Customers(customer_id, customer_email)` because intersection `customer_id` determines `Customers`.

### 12.2. A Bad Split Generates Spurious Rows

Original data:

| student_id | course_id | room_id |
|---|---|---|
| S01 | C01 | R01 |
| S01 | C02 | R02 |

Splitting arbitrarily into:

~~~text
StudentCourses(student_id, course_id)
StudentRooms(student_id, room_id)
~~~

and joining on `student_id` yields four combinations, including two **spurious rows absent from the original relation**: `(S01, C01, R02)` and `(S01, C02, R01)`. The split lost which course met in which room.

### 12.3. Dependency Preservation

A decomposition is **dependency-preserving** when all original FDs can be derived from FDs enforceable locally on individual decomposed tables without joining across tables on every write.

**Lossless join** and **dependency preservation** are distinct properties. A split can preserve all tuples losslessly while forcing a constraint to span tables, raising validation cost.

### 12.4. Set Theory vs. Practical SQL

Relational theory uses **sets of tuples**, whereas real SQL permits **bag semantics**, `NULL`s, and outer joins. If an SQL table lets `customer_id` duplicate, joining multiplies order rows; `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` turn logical assumptions into database-enforced invariants.

### 12.5. Principled Decomposition Workflow

1. Identify entities, relationships, and lifecycles.
2. Gather FDs and candidate keys from business rules.
3. Spot update, insertion, and deletion anomalies.
4. Separate attributes around determinants and owning entities.
5. Check lossless join and dependency preservation.
6. Specify PKs, FKs, uniqueness, nullability, and delete rules.
7. Test with **one-to-many and many-to-many data**, not one row per entity.
8. Align with query/ops needs, adding indexes or controlled denormalization if justified.

## 13. From Logical Model to SQL with Constraints

A strong schema is more than a box diagram. Core rules must execute at **write boundaries**, especially when multiple apps or processes share the DB.

### 13.1. Four-Table DDL

Illustrative portable SQL style; adapt exact type names, `CHECK` expressions, FK options, and datetime handling to your DBMS.

~~~sql
CREATE TABLE customers (
    customer_id       VARCHAR(20) PRIMARY KEY,
    current_name      VARCHAR(100) NOT NULL,
    current_email     VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id        VARCHAR(20) PRIMARY KEY,
    current_name      VARCHAR(150) NOT NULL,
    list_price        DECIMAL(12, 2) NOT NULL,
    CHECK (list_price >= 0)
);

CREATE TABLE orders (
    order_id          VARCHAR(20) PRIMARY KEY,
    customer_id       VARCHAR(20) NOT NULL,
    order_date        DATE NOT NULL,
    status            VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON DELETE RESTRICT,
    CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED'))
);

CREATE TABLE order_lines (
    order_id              VARCHAR(20) NOT NULL,
    line_no               INTEGER NOT NULL,
    product_id            VARCHAR(20) NOT NULL,
    quantity              INTEGER NOT NULL,
    unit_price_at_purchase DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE RESTRICT,
    FOREIGN KEY (product_id)
        REFERENCES products(product_id)
        ON DELETE RESTRICT,
    CHECK (line_no > 0),
    CHECK (quantity > 0),
    CHECK (unit_price_at_purchase >= 0)
);
~~~

`ON DELETE RESTRICT` models a policy of **blocking deletes of customers, products, or orders with dependent rows**. Real businesses may adopt archiving, anonymization, or controlled cascades; never copy one example policy as universal law.

### 13.2. Why `line_no` Instead of `(order_id, product_id)`?

One order may contain two lines for the same `product_id` under different promos, batches, free gifts, or fulfillment splits. Keying by `(order_id, product_id)` accidentally forbids that.

`PRIMARY KEY (order_id, line_no)` identifies **line position within an order**. If lines also need a global identifier, add a surrogate `order_line_id` alongside a unique constraint on `(order_id, line_no)`.

### 13.3. What Do Foreign Keys Guarantee?

`orders.customer_id → customers.customer_id` ensures every order references an existing customer. `order_lines.product_id → products.product_id` blocks lines pointing to nonexistent products.

They **do not verify** whether the customer is authorized to purchase an item, whether the shipping address is valid, or whether inventory suffices. Conditional multi-table invariants require business logic, transactions, other constraints, or DB triggers.

### 13.4. Inserting in Referential Dependency Order

~~~sql
INSERT INTO customers
    (customer_id, current_name, current_email)
VALUES
    ('C01', 'An', 'an@example.test'),
    ('C02', 'Bình', 'binh@example.test');

INSERT INTO products
    (product_id, current_name, list_price)
VALUES
    ('P01', 'Bút xanh', 15000.00),
    ('P02', 'Sổ A5', 35000.00);

INSERT INTO orders
    (order_id, customer_id, order_date, status)
VALUES
    ('O100', 'C01', '2026-01-05', 'CONFIRMED'),
    ('O101', 'C01', '2026-01-06', 'CONFIRMED'),
    ('O102', 'C02', '2026-01-07', 'CONFIRMED');

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price_at_purchase)
VALUES
    ('O100', 1, 'P01', 2, 15000.00),
    ('O100', 2, 'P02', 1, 35000.00),
    ('O101', 1, 'P01', 3, 15000.00),
    ('O102', 1, 'P02', 1, 35000.00);
~~~

These inserts show fixed prices and quantities without taxes, shipping, or discounts. Production checkouts should lock prices once inside an appropriate confirmation transaction.

### 13.5. Updating Current Data Leaves Historical Values Untouched

~~~sql
UPDATE customers
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01';

UPDATE products
SET list_price = 17000.00
WHERE product_id = 'P01';
~~~

Now `products.list_price` for P01 is 17,000, while `unit_price_at_purchase` on O100/O101 remains 15,000. That is **desired historical preservation**, not an update anomaly.

### 13.6. `JOIN` Combines Distinct Facts at Read Time

~~~sql
SELECT
    o.order_id,
    c.current_name AS customer_current_name,
    p.current_name AS product_current_name,
    ol.quantity,
    ol.unit_price_at_purchase,
    ol.quantity * ol.unit_price_at_purchase AS line_amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_lines AS ol
    ON ol.order_id = o.order_id
JOIN products AS p
    ON p.product_id = ol.product_id
WHERE o.order_id = 'O100'
ORDER BY ol.line_no;
~~~

`JOIN` stitches normalized facts on **reads**, avoiding write-time duplication. Note it returns **current** customer and product names; invoices needing purchase-time names must read snapshots instead.

### 13.7. Order Totals Computed from Order Lines

~~~sql
SELECT
    order_id,
    SUM(quantity * unit_price_at_purchase) AS merchandise_total
FROM order_lines
GROUP BY order_id;
~~~

This computes a **simplified merchandise subtotal**, omitting taxes, shipping, discounts, refunds, currencies, and timestamps. Finalized invoice totals are often snapshotted for legal/audit reasons or because pricing formulas evolve.

### 13.8. Indexes Do Not Alter Logical Relationships

Adding indexes on `orders.customer_id` or `order_lines.product_id` helps frequent lookups where supported:

~~~sql
CREATE INDEX idx_orders_customer
ON orders(customer_id);

CREATE INDEX idx_order_lines_product
ON order_lines(product_id);
~~~

An index is a **physical access structure** speeding reads while adding storage and write cost. It is **not a duplicate business record** that application code syncs manually; the DBMS maintains index consistency internally.

### 13.9. Inspect Query Plans Before Denormalizing

A slow `JOIN` may stem from missing indexes, stale statistics, weak predicates, mismatched types, or returning huge row sets. Before copying emails or product names onto order lines to "dodge joins," inspect query plans, data skew, latency, and write overhead.

Normalization and **query tuning** work hand in hand.

## 14. Integrity Constraints and `NULL`

Schemas must guard against missing, invalid, or contradictory values rather than relying solely on pre-insert app checks.

### 14.1. Primary Key

`PRIMARY KEY` enforces non-NULL uniqueness per DBMS rules. For composite keys, the **full tuple** is unique—individual columns need not be unique on their own.

With `(order_id, line_no)`, both rows are valid:

~~~text
O100 / 1 / P01
O100 / 2 / P01
~~~

representing two distinct line items for the same product on the same order when permitted.

### 14.2. `UNIQUE` Is Not Always Identical to `PRIMARY KEY`

`UNIQUE` expresses alternate keys or business uniqueness rules. However, **how `UNIQUE` handles multiple `NULL`s** varies across DBMSs and options like `NULLS NOT DISTINCT`.

If emails are mandatory, write `NOT NULL UNIQUE`. If optional, define missing-value handling explicitly.

### 14.3. `CHECK` and Three-Valued Logic

In SQL, `NULL` represents missing/inapplicable values, and comparisons against `NULL` produce `UNKNOWN` rather than ordinary `TRUE`/`FALSE`.

Standard `CHECK` constraints **accept `UNKNOWN`**, so:

~~~sql
quantity INTEGER CHECK (quantity > 0)
~~~

may still permit `NULL` unless paired with `NOT NULL`:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

whenever a positive integer is mandatory.

### 14.4. Missing Fields, `NULL`, Empty Strings, and Zero

Four distinct states:

- **Omitted field** in an API payload: caller supplied nothing.
- **`NULL`** in a column: missing/unknown per DB model.
- **Empty string** `''`: a string exists with zero characters.
- **Zero `0`**: a concrete numeric value.

For `quantity`, zero may be forbidden. For `discount_amount`, zero is valid. For `email`, `''` usually should not count as "not provided" unless explicitly specified.

### 14.5. Foreign Keys and `NULL`

A nullable foreign key models an optional link. Yet if every order **must belong to a customer**, add `NOT NULL` to `orders.customer_id`. If customers can delete accounts while historical orders remain, use anonymization or snapshots rather than nullifying `customer_id` and breaking invariants.

### 14.6. Referential Actions on Parent Delete/Update

| Policy | General meaning | Risks / checks |
|---|---|---|
| `RESTRICT` / `NO ACTION` | Rejects breaking references at check time | Check-timing differences across DBMSs and deferred constraints |
| `CASCADE` | Propagates action automatically to child rows | Can wipe critical historical data if misapplied |
| `SET NULL` | Sets child FK column to `NULL` | Column must be nullable and domain must permit it |
| `SET DEFAULT` | Sets child FK to column default | Default must remain valid and be supported by DBMS |

Never put `ON DELETE CASCADE` on `Orders` just for cleanup without checking invoicing and auditing rules. **Delete behavior is a business lifecycle and legal decision**, not syntax sugar.

### 14.7. Cross-Row and Cross-Table Invariants

Many invariants cannot fit in a simple local `CHECK`—such as order totals matching line sums plus fees minus discounts, or shared warehouse stock remaining non-negative across concurrent orders. Use:

- Specialized DB constraints, generated columns, or triggers where fitting.
- Multi-statement transactions.
- Atomic conditional `UPDATE`s at the source of truth.
- App validation paired with DB final enforcement.
- Periodic reconciliation for external feeds.

**Never confuse "we wrote `CHECK`" with "all invariants are enforced."**

## 15. Historical Data, Snapshots, and Time-Varying Versions

Some "duplication" is **deliberate** to capture facts over time.

### 15.1. Current Price vs. Purchase Price

If P01 rises from 15,000 to 17,000, order O100 locked at 15,000 must retain its historical amount:

~~~text
Products.list_price                        → 17000 (current)
OrderLines[O100,1].unit_price_at_purchase  → 15000 (at purchase)
~~~

These are not conflicting copies of one fact—they answer **two different questions**.

### 15.2. Shipping Address vs. Account Address

Customer C01 moves after an order ships. The order's shipping address must preserve **where the order shipped**. Joining `customers.current_address` would falsely rewrite old delivery records whenever profiles change.

Clean model:

~~~text
Customers(customer_id, current_address, ...)
Orders(order_id, customer_id, shipping_address_snapshot, ...)
~~~

The snapshot belongs to the **order**, not a cached copy of the customer's current address.

### 15.3. Snapshots vs. History Tables

- **Snapshot:** freezes values at an event instant for invoice/order evidence.
- **Temporal / versioned table:** stores multiple time-bounded entity versions with valid-time or system-time ranges.
- **Audit log:** records actions/changes with actor, timestamp, and outcome.
- **Event log / event sourcing:** stores an ordered sequence of business events used to reconstruct state under defined contracts.

They overlap slightly yet do not automatically replace one another. An invoice snapshot cannot tell you "what was C01's email every day last year"; an audit log might omit inputs needed to replay exact state if formulas evolved.

### 15.4. Slowly Changing Dimensions (SCD)

In analytical warehouses, **SCD Type 2** records versioned attribute intervals for point-in-time historical queries.

Logical sketch:

~~~text
customer_version_id | customer_id | city      | valid_from | valid_to
V1                  | C01         | Hà Nội    | 2025-01-01 | 2026-02-01
V2                  | C01         | Đà Nẵng   | 2026-02-01 | NULL
~~~

To know C01's city on order O100's date, join the version whose validity interval covers that date. This is **temporal modeling**, not blindly repeating current state everywhere.

### 15.5. Defining Timestamps and Validity Intervals

Specify explicitly:

- When does a value take effect?
- Are intervals half-open \([from, to)\) or closed on both ends?
- Which timezone—UTC or offsets?
- Are retroactive history edits allowed?
- How does the DB detect overlapping validity ranges?

A table with `valid_from` and `valid_to` does not prevent overlapping intervals automatically; use exclusion constraints, transactions, or engine-specific guards.

## 16. Transactions and Concurrency Anomalies

Normalization reduces **duplicate logical copies**, yet does not eliminate race conditions when concurrent tasks update a single source of truth.

### 16.1. Lost Updates on a Normalized Row

Suppose stock for P01 is 1. Two requests arrive concurrently:

~~~text
Task A                         Task B
----------------------------   ----------------------------
SELECT stock = 1               SELECT stock = 1
Check stock >= 1               Check stock >= 1
UPDATE stock = 0               UPDATE stock = 0
Report sale succeeded          Report sale succeeded
~~~

Even though `stock` sits in **one non-redundant `Products` row**, two tasks both sell the single unit. This is a **race / transaction isolation anomaly**, distinct from update anomalies caused by **repeating facts across rows**.

### 16.2. Atomic Conditional `UPDATE`

A simple pattern in relational engines with atomic row updates:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 'P01'
  AND stock >= 1;
~~~

Check **rows affected**: 1 row means the condition held atomically and succeeded; 0 rows means insufficient stock. Enforce `stock NOT NULL CHECK (stock >= 0)` on `inventory`.

When placing orders and reserving stock together, wrap all steps in an **appropriate transaction**, handling rollbacks, locks, and isolation per DBMS.

### 16.3. Transactions Do Not Fix Every Schema Flaw

ACID describes transaction guarantees within a suitable engine:

- **Atomicity:** operations commit or roll back together.
- **Consistency:** enforced invariants transition valid state to valid state; DBs do not enforce unwritten rules.
- **Isolation:** concurrent interactions obey the configured isolation level.
- **Durability:** committed changes survive promised failure modes per DB config.

A transaction can update a hundred redundant email copies atomically yet still leave the schema fragile if another code path forgets one copy. Conversely, a normalized schema still needs transactions to guard cross-table invariants.

### 16.4. Transaction Example for Placing an Order

~~~sql
BEGIN;

-- Assume customer, product, and pricing have been validated appropriately.
INSERT INTO orders
    (order_id, customer_id, order_date, status)
VALUES
    ('O103', 'C01', '2026-01-08', 'DRAFT');

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price_at_purchase)
VALUES
    ('O103', 1, 'P01', 2, 17000.00);

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 'O103'
  AND status = 'DRAFT';

COMMIT;
~~~

This is a **minimal** sketch omitting inventory reservation, taxes, and payment calls. Production systems check every step's outcome and stock. Never call external payment gateways while holding long DB locks without designing timeouts, idempotency, and recovery.

### 16.5. Consistency Across Retries

If the client loses connectivity right after the server commits and retries with a fresh ID, the app risks creating **two orders** for one click. Combine idempotency keys, unique constraints, and completed-state lookups.

A normalized schema alone cannot prevent duplicate external retries; that requires **transactional, distributed, and business contracts**.

### 16.6. Isolation Levels Have Different Limits

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` differ in exact semantics across DBMSs. Too weak an isolation level permits non-repeatable reads, phantoms, or write skew.

Never assume `BEGIN/COMMIT` makes arbitrary read–check–write sequences safe; understand **locks, conditional `UPDATE`s, constraints, and your DBMS's isolation semantics**.

### 16.7. Never Enforce Foreign Keys in Only One Service

If two independent apps share a DB, checking `customer_id` existence **only inside API A** fails to stop bad rows from API B. Enforce core invariants inside the DB wherever possible; app checks add friendly error messages without replacing storage-level protection.

## 17. Denormalization: When Is Intentional Redundancy Justified?

**Denormalization** intentionally stores derived summaries, projections, or selected copies to improve read speed, independence, or analytics. It **does not erase update-anomaly risks**; instead, it demands explicit sync mechanisms and consistency contracts.

### 17.1. Normalization Is a Starting Point, Not a Ban on All Copies

A storefront frequently displays each product's name alongside total purchase count. Scanning millions of `OrderLines` rows on every page load is slow, so a derived summary helps.

Example:

~~~text
Products(product_id, current_name, list_price, ...)
ProductStatistics(product_id, purchase_count, updated_at)
~~~

`ProductStatistics.purchase_count` is **not an independent fact** if defined as the count of purchases recorded elsewhere. It is **derived state** that drifts unless updated properly.

### 17.2. Every Copy Must Answer to a Source of Truth

Before adding a denormalized column or table, answer:

1. Which table/system is the **canonical source of truth**?
2. What exact formula computes the derived value?
3. Which source events invalidate or alter it?
4. Must it update atomically inside the source transaction, or may it lag?
5. If corrupted or missing events, how do we rebuild it from source?
6. Is there a version/timestamp telling readers how fresh it is?
7. How do source deletes and edits propagate?

Without this contract, denormalization recreates the exact update anomalies normalization eliminated.

### 17.3. Synchronous Updates Inside One Transaction

When summaries and detail lines share one DB, both can update inside **one transaction**, provided every write path uses identical logic, lock ordering, and rollback handling.

Conceptual structure, not a complete production script:

~~~text
BEGIN TRANSACTION
  update OrderLines for order O100
  recompute/update Orders.merchandise_total per rule
  verify business constraints
COMMIT
~~~

Under concurrent transactions, recomputing totals from unlocked stale reads still races. **Sharing a transaction** is not enough without appropriate locking or isolation.

### 17.4. Asynchronous Projections and Eventual Consistency

Alternative architecture:

~~~text
Transactional source tables
        │ committed changes / events
        v
Event stream / outbox
        │
        v
Projection worker
        │
        v
Read model / materialized summary
~~~

Once the source commits, the worker updates the read model **after a delay**. That fits dashboards, view counters, or reports well, yet rarely fits **available balances before authorizing money transfers**.

Specify:

- Expected max lag or freshness SLO.
- How stale results are indicated.
- Idempotency/deduplication on redelivered events.
- Version ordering so old events never overwrite newer state.
- Reconciliation and full rebuild procedures.
- Handling missing events or halted workers.

### 17.5. Materialized Views, Caches, and Copies Are Distinct

| Mechanism | Managed by / characteristics | Risks to weigh |
|---|---|---|
| **Database index** | DBMS maintains from source table | Write/storage overhead; not a new business field |
| **Materialized view** | Stored query output refreshed per DBMS/policy | Staleness, refresh cost |
| **Application cache** | App/cache server holds read values | TTL, invalidation, cache stampedes |
| **Read replica** | DB copy serving read traffic | Replication lag, stale reads |
| **Denormalized column** | Derived column inside same or another table | Drift invariant on source edits |
| **Search index** | Read model for full-text queries | Sync lag, deletes, access permissions |
| **Data warehouse fact/dim** | Optimized for analytical/historical queries | ETL complexity, snapshots, lineage, freshness |

Not all copies fall under "relational redundancy." The common thread is tracking **ownership, consistency guarantees, and copy lifecycles**.

### 17.6. Denormalization Speeds Reads Yet Raises Write Cost

Pre-joined tables cut read-time joins, yet:

- Renaming one product triggers multi-row updates or refreshes.
- Wide tables consume more storage and I/O.
- Wide-table indexes bloat faster.
- Small source edits trigger write amplification.
- Sync bugs put reports out of sync with authoritative orders.

Weigh **read latency, write cost, consistency, storage, and ops overhead** on actual workloads rather than assuming "`JOIN` is always slow."

### 17.7. Separating Write Models and Read Models

Architectures can keep a normalized **write model** protecting invariants alongside denormalized **read models** tuned for screens or analytics—an idea related to CQRS in larger systems, though you do not need complex distributed infrastructure just to add a materialized view.

Match complexity to scale. Small apps should start with normalized tables, good indexes, and clean queries, introducing async projections only when measurements warrant them.

### 17.8. Historical Snapshots Differ from Cached Current Values

Look at:

~~~text
order_lines.unit_price_at_purchase = 15000
products.list_price = 17000
~~~

They must **not** sync together—they express **two distinct facts**. By contrast, `orders.cached_customer_current_email` mirroring `customers.current_email` **requires invalidation/refresh contracts** whenever email changes.

**Both look like "repeated fields," yet one is a frozen historical snapshot and the other is a live current-value cache with totally different update rules.**

## 18. Schema Migrations on Live Systems

A clean diagram on paper does not solve live rows sitting in legacy tables while multiple app versions run concurrently. **Migrations** must preserve data, correctness, and continuous uptime.

### 18.1. Separate Schema Changes from Data Meaning Shifts

- **Structural changes:** adding columns, tables, indexes, or foreign keys.
- **Data movement:** backfilling customers from flat tables into `Customers`.
- **Read/write code changes:** switching app code to read emails from `Customers` instead of `OrderLinesFlat`.
- **Semantic shifts:** deciding whether `customer_email` meant current email or email at order time.
- **Constraint tightening:** enabling `UNIQUE`/`NOT NULL`/`CHECK`/FK once data is clean.

Without clarifying semantics first, a migration can "succeed" in SQL while **corrupting history**.

### 18.2. Expand → Migrate → Contract

Common rollout steps:

1. **Expand:** add new structures compatibly alongside old code.
2. **Backfill:** copy/transform legacy rows under approved conflict rules.
3. **Forward sync:** keep new writes mirrored during coexistence.
4. **Read switch:** move reads to the new model while comparing differences.
5. **Write switch:** move authoritative writes cleanly to one owner.
6. **Contract:** drop legacy columns/tables only after dependencies vanish and recovery safety holds.

Exact details vary by DBMS, deploy tooling, and zero-downtime constraints. Never assume `ALTER TABLE ... SET NOT NULL` runs instantaneously on billion-row tables without locking, memory, or replication impact.

### 18.3. Backfilling Customers from a Flat Table

Preliminary discovery query:

~~~sql
SELECT customer_id, current_name, current_email
FROM order_lines_flat
GROUP BY customer_id, current_name, current_email;
~~~

**Warning:** this only enumerates distinct combinations; it **does not resolve** conflicting emails for the same `customer_id`. When conflicts arise, resolve via authoritative sources, update timestamps, audit logs, or business verification—never arbitrarily pick `MIN(email)` or "latest `order_date`" since order dates are not profile-edit timestamps.

Only insert into `Customers` under strict constraints after resolving conflicts.

### 18.4. Detecting Conflicts Before Migrating

Find customers with conflicting emails:

~~~sql
SELECT customer_id,
       COUNT(DISTINCT current_email) AS distinct_emails
FROM order_lines_flat
GROUP BY customer_id
HAVING COUNT(DISTINCT current_email) > 1;
~~~

**Note:** `COUNT(DISTINCT ...)` ignores `NULL` by default. If treating `NULL` vs. non-`NULL` as a conflict, add explicit checks. Case sensitivity and whitespace normalization also need policy rules rather than mutating raw data unthinkingly.

### 18.5. Dual Writes Without Clear Ownership Are Hazardous

During transitions, having API A write the old table and API B write the new table splits truth. Even one API writing **two tables in separate transactions** leaves skew if a crash hits in between.

If dual writing is unavoidable:

- Designate one **source of truth**.
- Share one transaction if in the same DB and compatible.
- Otherwise use an outbox/idempotent event pipeline across systems.
- Run reconciliation and replay tooling.
- Ensure rollback/forward-fix compatibility across mixed app versions.

### 18.6. Adding Constraints to Dirty Existing Data

Adding `UNIQUE(current_email)` fails if duplicates exist; adding `NOT NULL` fails if `NULL`s exist; adding FKs fails on orphan rows.

Practical steps:

1. Audit existing rows.
2. Detect and classify violations.
3. Clean data using approved rules.
4. Add constraints using DBMS-supported modes.
5. Verify constraints are genuinely validated and enforced.
6. Measure effects on write latency, locks, and deployments.

Some DBMSs support online/concurrent index creation and deferred constraint validation (`NOT VALID` followed by `VALIDATE`); consult your engine docs.

### 18.7. Schema Rollbacks Differ from Code Rollbacks

Dropping a column destroys its data; deploying an older app binary **does not bring dropped data back**. Incompatible schema shifts also break old app code on rollback.

Maintain overlap windows of backward/forward compatibility, tested backups, and **roll-forward** recovery plans when safe rollback is impossible.

### 18.8. Schema Changes Are Contract Changes

APIs, BI reports, ETL jobs, and downstream services may depend on legacy columns. Inventory readers/writers, version contracts, and coordinate consumers. Tools like **schema registries, data contracts, and lineage** map dependencies without replacing semantic testing.

## 19. Detecting Redundancy and Drift with SQL

Before altering a schema, gather concrete evidence of anomalies in live data.

### 19.1. Duplicate Business Keys

If business rules allow at most one line per `(order_id, product_id)`:

~~~sql
SELECT order_id, product_id, COUNT(*) AS n
FROM order_lines_flat
GROUP BY order_id, product_id
HAVING COUNT(*) > 1;
~~~

If multiple lines per product are legitimately allowed, this query **does not indicate a bug**—it tests a key assumption that needs revision.

### 19.2. One Product Code Carrying Multiple Current Names

~~~sql
SELECT product_id,
       COUNT(DISTINCT current_product_name) AS different_names
FROM order_lines_flat
GROUP BY product_id
HAVING COUNT(DISTINCT current_product_name) > 1;
~~~

Non-empty results flag an FD violation of `product_id → current_product_name` **assuming current names are unique**. If the column actually captured purchase-time snapshots, variations across orders may be **completely valid**—verify semantics before calling it dirty data.

### 19.3. Finding Orders Missing Customers in Legacy Schemas

Before enabling foreign keys, check for orphans:

~~~sql
SELECT o.order_id
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

With `NOT NULL` and enforced FKs, valid rows yield zero matches. If FKs were disabled or bulk loads bypassed them, this audit catches broken links.

### 19.4. Finding Order Lines Referencing Missing Products

~~~sql
SELECT ol.order_id, ol.line_no, ol.product_id
FROM order_lines AS ol
LEFT JOIN products AS p
  ON p.product_id = ol.product_id
WHERE p.product_id IS NULL;
~~~

If business rules allow discontinuing products while keeping historical order lines, use **soft-delete/tombstones/archived catalog rows** or snapshots rather than breaking FKs. Never "clean up" historical order lines by deleting transaction evidence.

### 19.5. Checking Out-of-Range Values

~~~sql
SELECT order_id, line_no, quantity, unit_price_at_purchase
FROM order_lines
WHERE quantity <= 0
   OR unit_price_at_purchase < 0
   OR quantity IS NULL
   OR unit_price_at_purchase IS NULL;
~~~

Finds legacy bad rows created before constraints existed. Enforcing `NOT NULL CHECK` guards future writes; adding a constraint alone will not retroactively fix dirty existing rows.

### 19.6. Keep Explicit Verification Expectations

Seeing `SELECT COUNT(*)` match pre/post migration is not enough. Verify:

- Independent **customer** counts after splitting.
- **Order** and **order-line** counts.
- Every order line links to a valid order and product.
- Historical unit prices remain untouched.
- Order totals match business definitions.
- Zero duplicate order IDs or business keys.
- Adding childless customers and deleting orders never drops unrelated entities.
- Critical reports match pre-migration numbers under aligned semantics.

### 19.7. Use Messy Edge Cases When Testing Migrations

Test data with one customer and one order makes almost every bad split look "clean." Include:

- One customer with multiple orders and multiple lines each.
- Two distinct customers sharing the same name.
- One product bought across multiple orders at different historical prices.
- A customer who never placed an order.
- A product never sold yet.
- Two lines for the same product in one order (if permitted).
- A legacy conflict row with contradictory emails needing resolution rules.
- A simulated orphan FK to prove detection fires.

**Testing failure cases belongs to schema design**, not merely seeing `CREATE TABLE` succeed.

## 20. Real-World Schema Design Scenarios

### 20.1. Current Profile Info vs. Transaction Snapshots

Customer C01 changes email, name, or address. Profile screens want **current values**, whereas invoices/deliveries want **locked checkout values**.

~~~text
Customers(customer_id, current_name, current_email, current_address)
Orders(order_id, customer_id, shipping_name_snapshot,
       shipping_address_snapshot, placed_at)
~~~

Profile edits leave order snapshots untouched. Seeing "An" in both tables is not bad redundancy because **time and ownership differ**.

### 20.2. Catalog Price vs. Order Price

`Products` stores current `list_price`; `OrderLines` stores `unit_price_at_purchase`. When catalog prices rise later, old order totals **stay frozen**. Never recompute old invoices by joining current catalog prices.

### 20.3. Multiple Tags per Product

One product has many tags; one tag applies to many products:

~~~text
Products(product_id, ...)
Tags(tag_id, tag_name)
ProductTags(product_id, tag_id)
~~~

Use composite PK `(product_id, tag_id)` and foreign keys. Model **many-to-many** cleanly instead of `tag_1, tag_2, tag_3` or comma-separated strings whenever tags require independent querying or constraints.

### 20.4. One Customer with Multiple Saved Addresses

~~~text
Customers(customer_id, ...)
CustomerAddresses(address_id, customer_id, label, address_fields, ...)
Orders(order_id, customer_id, shipping_address_snapshot, ...)
~~~

Saved address book entries follow one lifecycle; order shipping snapshots follow another. If each customer may have **at most one default address**, enforce per-customer uniqueness (such as a filtered unique index) and concurrency handling rather than an unguarded boolean flag.

### 20.5. Multi-Warehouse Inventory

~~~text
Products(product_id, ...)
Warehouses(warehouse_id, ...)
Inventory(product_id, warehouse_id, stock)
~~~

Composite key `(product_id, warehouse_id)` binds stock to each **product–warehouse pair**. Adding `Products.total_stock` introduces **derived aggregate state** needing sync or recomputation.

Also distinguish available stock from physical stock (reserved, in transit, returns, cycle counts); schemas must define exactly what `stock` measures.

### 20.6. Employees and Departments

~~~text
Departments(department_id, department_name, manager_employee_id)
Employees(employee_id, employee_name, department_id)
~~~

If department name depends on `department_id`, do not repeat it on every employee row solely to avoid joins. If departments track past managers over time, add a tenure/assignment table with validity dates instead of overwriting history.

### 20.7. Students Enrolling in Multiple Classes

~~~text
Students(student_id, ...)
Classes(class_id, ...)
Enrollments(student_id, class_id, enrolled_at, grade)
~~~

Grades belong to **each enrollment**, neither solely student nor solely class. If retaking the same class is allowed, add `attempt_no` or `enrollment_id`; `(student_id, class_id)` no longer suffices.

### 20.8. Order Status and Status History

~~~text
Orders(order_id, current_status, ...)
OrderStatusEvents(event_id, order_id, from_status, to_status,
                  changed_at, actor_id)
~~~

Either treat `current_status` as a projection of events or treat events as an audit trail alongside authoritative `Orders`. **Define the owner and transactional/sync rules** instead of updating both ad hoc hoping they match.

### 20.9. Daily Revenue Reports

A dashboard shows daily revenue by category over millions of orders:

~~~text
DailyCategoryRevenue(date, category_id, gross_amount,
                     refunds_amount, refreshed_at)
~~~

This is **derived aggregate state** that may lag. Account for late refunds, tax/currency adjustments, and redelivered events with idempotency and rebuild/reconciliation jobs.

### 20.10. Raw Signed JSON Payloads

An app receives digitally signed JSON payloads needing exact verification later. Saving the raw bytes makes total sense, optionally extracting indexed columns alongside. "Normalizing" away the raw payload destroys **exact byte signatures**.

Conversely, if individual fields inside JSON need foreign keys, independent updates, and frequent joins, combine or move to relational tables.

### 20.11. Tenant Boundaries and Uniqueness

Two organizations both use internal code `C001`:

~~~text
Customers(tenant_id, customer_code, name, ...)
UNIQUE (tenant_id, customer_code)
~~~

fits far better than global `UNIQUE(customer_code)`. Every query, FK, and authorization check must preserve **tenant boundaries**, since normalization never secures multi-tenant isolation by itself.

### 20.12. Mutable Natural Keys

Phone numbers and emails change or get reassigned. Making them primary keys across every child FK forces cascading updates or muddies history.

Stable surrogate `customer_id` keeps FKs clean, while **separate `UNIQUE` constraints** still enforce business uniqueness where needed. Not all natural keys are bad—judge stability and uniqueness honestly within scope.

## 21. Common Misconceptions and Schema Pitfalls

| Misconception | Accurate understanding |
|---|---|
| "More columns means a bad design." | Check FDs and lifecycles; many attributes on one entity is fine |
| "More tables means 3NF is achieved." | Normal forms depend on FDs and keys, not table counts |
| "Auto-generated PKs eliminate all update anomalies." | Transitive/partial FDs among other columns still repeat facts |
| "Zero duplicates today proves the schema prevents duplicates." | Keys/constraints are needed to protect future rows |
| "Every textually identical value is a bad copy." | Values may belong to distinct entities or distinct instants |
| "Email is a globally stable unique key for every customer." | Emails change and follow product-specific uniqueness rules |
| "1NF fixes update anomalies." | Partial and transitive dependencies still remain |
| "2NF solves transitive dependencies too." | Transitive dependencies require checking 3NF |
| "3NF is just a catchy rhyme." | Formal 3NF checks superkeys and prime attributes |
| "BCNF always preserves every FD." | Some BCNF splits are not dependency-preserving |
| "Any table split reconstructs identically on `JOIN`." | Requires lossless-join condition to prevent spurious rows |
| "`JOIN` is always slow, so use flat tables." | Speed depends on indexes, plans, data distribution, and load |
| "Indexes and denormalized caches are the same thing." | Indexes are DBMS-managed; caches need explicit ownership/sync |
| "Materialized views are always instantly fresh." | Refresh timing and staleness follow DBMS/policy rules |
| "Transactions turn flat schemas into normalized ones." | Transactions give atomicity without removing logical redundancy |
| "Normalization prevents race conditions." | Concurrency still needs atomic updates, locks, and isolation |
| "Schemas automatically know unwritten business invariants." | DBs enforce only declared constraints and logic |
| "`CHECK quantity > 0` forbids `NULL`." | SQL `CHECK` accepts `UNKNOWN`; add `NOT NULL` |
| "Nullable `UNIQUE` behaves identically in every DBMS." | `NULL` uniqueness varies across engines |
| "Current price must match purchase price." | Historical snapshots must not follow catalog changes blindly |
| "Deleting the last order should delete the customer." | Unintended loss is a deletion anomaly unless explicitly wanted |
| "Unsold products need no record until bought." | Catalog entities and order lines carry separate lifecycles |
| "Foreign keys prove a user is authorized to buy." | FKs enforce links; authorization checks caller permissions |
| "Put `CASCADE` on every FK for convenience." | Cascades can wipe legal/audit history |
| "JSON is always wrong." | Depends on mutability, queries, constraints, and raw-evidence needs |
| "Denormalized schemas are always faster." | Can increase write amplification, bloat, and drift bugs |
| "BCNF is always the mandatory end goal." | Balance dependency preservation, speed, and ops |
| "A Python lock protects DB state across multiple servers." | Process-local locks do not replace DB transactions/constraints |
| "Adding `NOT NULL` cleans dirty historical rows." | Existing rows must be backfilled/cleaned before enabling constraints |
| "Rolling back app code rolls back schemas." | Data migrations require separate recovery plans |
| "Running two writes back-to-back guarantees sync." | Mid-crash splits stores; use transactions/outbox/reconciliation |
| "Event retries are automatically safe." | Projections need idempotency and deduplication |
| "Clean sample data proves a migration is safe." | Test messy data, concurrent writes, and mixed app versions |
| "Order total always equals `SUM(quantity × unit_price)`." | Account for discounts, taxes, fees, refunds, currencies, and snapshots |
| "A single timestamp models full history." | Specify valid-from/to, timezones, and closed/half-open bounds |
| "Normalization automatically secures data." | Access control, retention, and PII protection remain essential |

## 22. Guided Practice Exercises

Every exercise begins from **business rules and dependencies** before proposing SQL. For SQL verification queries, trace expected outcomes under the model—no live DB connection needed.

### Exercise 1 — Spot the Repeated Fact

A flat table holds three rows sharing `customer_id=C01` and `current_email=an@example.test` because C01 bought three items.

**Task:** Which value is redundant per business rules, and how do you fix it?

**Solution:** Since `current_email` represents C01's **current email**, one fact repeats three times. Move it to `Customers` keyed by `customer_id`, keeping order/line facts in `OrderLines`, and join on reads.

### Exercise 2 — Update Anomaly

Customer C01 has 20 orders averaging 5 lines each, repeating current email on every line.

**Task:** How many rows must update when changing email in the flat table?

**Solution:** Roughly \(20\times 5 = 100\) rows. In `Customers`, one row changes. The bigger hazard isn't just 100 writes—it is **100 copies drifting out of sync**.

### Exercise 3 — Insertion Anomaly

New product P99 has zero purchases yet. The sole table is `OrderLinesFlat(order_id, product_id, product_name, quantity)` keyed by `(order_id, product_id)`.

**Task:** Why can't you store P99 properly without inventing a fake order?

**Solution:** The table models **order lines**, not **independent products**. P99 belongs in `Products` keyed by `product_id`, needing neither an `order_id` nor a quantity.

### Exercise 4 — Deletion Anomaly

Customer C02 has only order O102. Under an allowed cancellation/delete flow, O102's rows are removed from `OrderLinesFlat`, where C02's profile also lives.

**Task:** What is the risk?

**Solution:** Removing O102's last line accidentally wipes C02's name and email. Separating `Customers` from `Orders`/`OrderLines` lets you delete orders cleanly while managing customer retention explicitly.

### Exercise 5 — Inferring FDs from Sample Data?

Three sample rows all show `city='Huế'`, each with a distinct `customer_id`.

**Task:** Can we conclude `city → customer_id`?

**Solution:** No. Many customers can live in one city. An FD is a **universal invariant across all valid states**, never derived from coincidences in sample rows.

### Exercise 6 — Transitive Dependency

Rules: `order_id → customer_id`, `customer_id → current_email`.

**Task:** Which dependency follows, and why keep email in `Customers`?

**Solution:** `order_id → current_email` follows by transitivity. Current email belongs to the **customer**, not the order; keeping it in `Customers` avoids multi-order updates on email changes.

### Exercise 7 — Composite Keys

`OrderLines` allows multiple products per order, each product appearing at most once per order.

**Task:** Is `order_id` a key? Can `(order_id, product_id)` be a key?

**Solution:** `order_id` fails because one order spans multiple rows. `(order_id, product_id)` can be a candidate key under that assumption (check minimality). If the same product may repeat across lines, this pair fails uniqueness.

### Exercise 8 — Same Product Repeated in One Order

One order contains two lines for P01 at two promo prices.

**Task:** Pick a key for `OrderLines`.

**Solution:** Use `(order_id, line_no)` or surrogate `order_line_id`—not `(order_id, product_id)` when repeats are valid. Each line identifies its own price and quantity.

### Exercise 9 — Partial Dependencies and 2NF

~~~text
OrderItems(order_id, product_id, order_date, product_name, qty)
Key: (order_id, product_id)
order_id → order_date
product_id → product_name
~~~

**Task:** Which columns violate 2NF, and how do you decompose?

**Solution:** `order_date` and `product_name` depend on only parts of the key. Split into `Orders(order_id, order_date)`, `Products(product_id, product_name)`, and `OrderLines(order_id, product_id, qty)`.

### Exercise 10 — Does a Surrogate Key Cure FDs?

An order-lines table adds an auto-generated `line_id` PK while still storing `customer_email` alongside `customer_id`.

**Task:** Are anomalies gone?

**Solution:** No. `line_id → customer_id → current_email` creates a transitive FD; email updates still touch many rows. Adding a surrogate ID does not alter data dependencies.

### Exercise 11 — 1NF and Repeating Groups

A schema defines `phone_1, phone_2, phone_3` per customer, though customers can add unlimited phone numbers.

**Task:** Propose an alternative design.

**Solution:** Create `CustomerPhones(phone_id or composite key, customer_id, phone_number, type, ...)` with an FK to `Customers` plus domain uniqueness/validation rules. No schema DDL changes are needed for more numbers.

### Exercise 12 — Is JSON Always Wrong?

An app receives signed JSON payloads that must remain verbatim for audits without per-attribute editing.

**Task:** Must you shred it into dozens of tables?

**Solution:** No. Preserving raw signed payloads serves legal/audit integrity and pairs nicely with extracted indexed columns for lookups. The test is whether nested attributes need independent FKs, updates, or joins—not JSON's mere presence.

### Exercise 13 — 3NF: Current Email in Orders

~~~text
Orders(order_id, customer_id, order_date, current_email)
order_id → customer_id
customer_id → current_email
~~~

**Task:** Propose a split and explain why.

**Solution:** `Customers(customer_id, current_email)` and `Orders(order_id, customer_id, order_date)`. Current email depends on the customer; splitting removes the transitive FD and update anomalies.

### Exercise 14 — 3NF Yet Not BCNF

Assume each course has one instructor, each instructor teaches only one course, and students take multiple courses: `Enrollments(student_id, course_id, instructor_id)` with `course_id → instructor_id` and `instructor_id → course_id`.

**Task:** Why is it 3NF yet not BCNF?

**Solution:** Candidate keys are `(student_id, course_id)` and `(student_id, instructor_id)`, so every attribute is prime; FDs targeting prime attributes pass 3NF. Yet `course_id` is not a superkey of `Enrollments`, violating BCNF on `course_id → instructor_id`.

### Exercise 15 — BCNF Decomposition

Continuing Exercise 14.

**Task:** Split tables so instructor ID does not repeat per student enrollment.

**Solution:** `Courses(course_id, instructor_id)` and `Enrollments(student_id, course_id)` with appropriate keys/FKs. Never impose `instructor_id → course_id` in real schools if instructors teach multiple courses.

### Exercise 16 — Lossless Join

~~~text
R(order_id, customer_id, current_email)
customer_id → current_email
~~~

**Task:** Why is splitting into `Orders(order_id, customer_id)` and `Customers(customer_id, current_email)` lossless?

**Solution:** Shared column `customer_id` functionally determines `Customers` via the FD. Joining on `customer_id` reconstructs every order's customer email faithfully when constraints hold.

### Exercise 17 — A Lossy Split Creating Spurious Tuples

`R` has `(S01, C01, R01)` and `(S01, C02, R02)`, split into `StudentCourses(student_id, course_id)` and `StudentRooms(student_id, room_id)`.

**Task:** Which spurious tuples appear on joining by `student_id`?

**Solution:** `(S01, C01, R02)` and `(S01, C02, R01)`, neither present originally. The course–room association was lost, so the split is lossy.

### Exercise 18 — Foreign Keys

An order references a `customer_id` absent from `Customers`.

**Task:** What does an FK handle and what doesn't it handle?

**Solution:** `orders.customer_id REFERENCES customers(customer_id)` blocks orphan links when enforced. It does not check whether the caller is authorized to place orders for that customer, nor validate prices or inventory.

### Exercise 19 — `CHECK` and `NULL`

Column `quantity INTEGER CHECK (quantity > 0)` omits `NOT NULL`.

**Task:** Can `quantity` be `NULL`?

**Solution:** Under standard SQL `CHECK`, `UNKNOWN` from `NULL` does not fail the check like `FALSE`. Pair `NOT NULL CHECK (quantity > 0)` when positive integers are mandatory; verify your specific DBMS.

### Exercise 20 — `ON DELETE CASCADE`

A developer puts `CASCADE` from `Customers` to `Orders` to simplify customer deletion.

**Task:** What is the risk?

**Solution:** Deleting a customer silently wipes historical orders and invoices needed for accounting/audits. Use retention rules, anonymization, or `RESTRICT`; reserve `CASCADE` for strictly subordinate lifecycle data.

### Exercise 21 — List Price vs. Purchase Price

On Jan 5, P01 costs 15,000; on Jan 8, P01 rises to 17,000. Order O100 confirmed on Jan 5.

**Task:** Which price appears in O100's report? Should O100's line update?

**Solution:** Report the locked `unit_price_at_purchase = 15000`. Never overwrite historical line prices when `Products.list_price` changes; both store facts at distinct times.

### Exercise 22 — Concurrent Update Races Differ from Redundancy

Inventory is normalized to one row with `stock=1`. Two concurrent requests read `stock=1` and both confirm a sale.

**Task:** Was this caused by duplicate emails/product names? How do you fix it?

**Solution:** No. This is a concurrency/isolation anomaly on one authoritative row; fix via atomic conditional `UPDATE`, transactions, proper isolation/locks/constraints, and checking rows affected.

### Exercise 23 — Evidence-Based Denormalization

A dashboard times out scanning millions of rows on heavy reads with infrequent writes.

**Task:** May you add a summary table? What must be documented?

**Solution:** Yes, a materialized view or summary read model makes sense once benchmarks justify it. Document the source of truth, exact formula, refresh cadence/events, acceptable staleness, idempotency, monitoring, and rebuild procedure.

### Exercise 24 — Skewed Materialized Summaries

A projection adds revenue on each sales event. The broker delivers one event twice.

**Task:** Risk and fix?

**Solution:** Naive `+= amount` double-counts revenue. Enforce event/order-ID idempotency/deduplication or recompute from source alongside reconciliation jobs.

### Exercise 25 — Customers Sharing Names

Customers C01 and C02 are both named "An."

**Task:** Should `current_name` serve as a key to eliminate "duplication"?

**Solution:** No. Both strings represent attributes of **two distinct people**; `current_name` does not identify `customer_id`. Use proper keys and enforce `UNIQUE` only where business rules demand uniqueness.

### Exercise 26 — Conflicting Emails During Migration

Legacy data has C01 with `an@example.test` on O100 and `an.new@example.test` on O101. Backfill uses `MIN(email)`.

**Task:** Why is that choice unjustified?

**Solution:** Alphabetical ordering never proves which email is current; order dates are not profile-update timestamps either. Use authoritative sources, audit timestamps, or approved conflict-resolution rules.

### Exercise 27 — Dual Writes Across Two Systems

An API commits to DB A and errors before writing DB B.

**Task:** What state results, and can both easily share one transaction?

**Solution:** Both stores diverge. Unless both engines explicitly participate in a coordinated distributed transaction, never assume atomicity. Designate a source of truth, outbox/idempotent events, retries, reconciliation, and failure handling.

### Exercise 28 — Tenant-Scoped Keys

Two organizations both assign `customer_code='C001'`.

**Task:** Is global `UNIQUE(customer_code)` right when codes are unique only per organization?

**Solution:** No. Use `UNIQUE(tenant_id, customer_code)` alongside tenant-qualified FKs and queries. Separate uniqueness scope from authorization scope.

### Exercise 29 — Auditing Orphans After Migration

After backfilling `Orders` and `Customers`, some `Orders` carry a `customer_id` absent from `Customers`.

**Task:** What check helps?

**Solution:** `LEFT JOIN` `Orders` to `Customers` filtering `Customers.customer_id IS NULL` (or `NOT EXISTS`). Clean violations first, then enable/validate FKs and guard all write paths—never blindly delete historical orders if they matter.

### Exercise 30 — Synthesis Design Exercise

A sales platform needs: zero-order customers, unsold catalog products, repeated products per order with promos, historical prices and shipping addresses, mutable current emails, per-warehouse inventory, fast revenue dashboards, and safe broker retries.

**Task:** Propose authoritative and derived tables alongside at least five invariants.

**Solution:** Authoritative tables: `Customers`, `Products`, `Orders`, `OrderLines(order_id, line_no, ...)`, `Warehouses`, `Inventory(product_id, warehouse_id, stock)`, plus saved-address/snapshot fields as needed. `DailyRevenue` serves as a derived projection with freshness/rebuild contracts. Core invariants: PK `customer_id`; FK `order.customer_id`; FKs on `order_lines` (`order_id`, `product_id`); positive `quantity`; non-negative `price_at_purchase` immune to `list_price` edits; non-negative inventory guarded atomically; idempotency keys preventing duplicate orders; tenant/permission enforcement; unique `(order_id, line_no)`. Wrap order confirmation in transactions with clear retention rules.

## 23. Summary and Persistent Data Design Checklist

### 23.1. Decision Tree When Seeing a Repeated Column

~~~text
Does a value repeat across multiple rows/tables?
                    |
                    v
Does it represent ONE identical business fact?
       /                             \
     No                              Yes
      |                               |
      v                               v
Distinct entity, distinct time,   Who owns the source of truth?
valid snapshot, or record             |
      |                               v
Keep per defined               Must all reads see updates instantly?
semantics                          /             \
                                Yes              No
                                 |                |
                                 v                v
                           Normalize or      Projection/cache with
                           atomic txn        freshness & rebuild rules
                                 \                /
                                  v              v
                                  Verify FDs,
                                  constraints & workflows
~~~

This is a **reasoning aid**, never a substitute for domain understanding. A historical snapshot and a current-value cache follow totally different rules even when holding identical strings or numbers.

### 23.2. Logical Model Checklist

- [ ] Defined **entities, relationships, lifecycles, and effective times** for each fact.
- [ ] Identified which **key/attributes** each column depends on by business rules.
- [ ] Distinguished candidate keys, primary keys, composite keys, and surrogate keys.
- [ ] Never guessed FDs from a handful of sample rows.
- [ ] Checked **update, insertion, and deletion anomalies**.
- [ ] Extracted repeating groups into child relations whenever independent queries/updates matter.
- [ ] Evaluated partial and transitive FDs (1NF/2NF/3NF/BCNF) under true domain assumptions.
- [ ] Verified decompositions are **lossless-join** and assessed dependency preservation.
- [ ] Kept historical snapshots distinct from synced current-value copies.
- [ ] Justified any JSON/document columns by lifecycle, queries, and constraints.

### 23.3. SQL Integrity Checklist

- [ ] Every entity/relation table has proper keys and scoped uniqueness.
- [ ] Mandatory relationships enforce FKs and `NOT NULL`.
- [ ] Data types and precision fit money, timestamps, and codes.
- [ ] Out-of-domain values blocked by `CHECK`/domains/logic.
- [ ] Handled `NULL`, `UNKNOWN`, `''`, and `0` as distinct states.
- [ ] Verified `ON DELETE`/`ON UPDATE` policies do not erase historical records unintentionally.
- [ ] Never treated FKs as a substitute for authorization.
- [ ] Cross-row and cross-table invariants protected via transactions and atomic updates.
- [ ] Concurrent writes and external retries guarded with locks/isolation/idempotency.
- [ ] Constraints genuinely **enforced and validated** on the target DBMS.

### 23.4. Performance and Denormalization Checklist

- [ ] Measured query plans, indexes, and latency before adding redundant copies.
- [ ] Named explicit source of truth and owner for every derived value.
- [ ] Specified synchronous vs. asynchronous sync mechanics.
- [ ] Documented **acceptable staleness/freshness** for readers.
- [ ] Guarded projections against duplicate or late events.
- [ ] Built rebuild/reconciliation procedures from authoritative sources.
- [ ] Evaluated write amplification, storage footprint, and operational effort.
- [ ] Never used lagging summary tables for strict financial/inventory decisions.

### 23.5. Migration and Verification Checklist

- [ ] Inventoried dependencies across APIs, reports, ETL, and sibling services.
- [ ] Separated structural changes, data backfills, and semantic shifts.
- [ ] Audited legacy rows for FD conflicts, duplicates, and orphans.
- [ ] Approved deterministic conflict-resolution rules—never arbitrary picks.
- [ ] Planned expand/migrate/contract supporting mixed app versions.
- [ ] Paired dual writes with clear ownership and partial-failure recovery.
- [ ] Validated new constraints against live rows.
- [ ] Verified backups, restore drills, and rollback/roll-forward plans.
- [ ] Reconciled critical historical totals pre- and post-migration.
- [ ] Tested **zero-order customers, unsold products, multi-line same-product orders, and conflicting legacy rows**.

### 23.6. Eight Key Takeaways

1. **A schema is a contract for structure and validity**, not merely a list of column names.
2. **Data redundancy hurts most when one fact exists in multiple places requiring synchronized edits.**
3. **Update, insertion, and deletion anomalies** arise when unrelated facts and lifecycles get crammed into one row.
4. **Functional dependencies and candidate keys** reveal where each attribute truly belongs.
5. **1NF–3NF/BCNF** organize data systematically; every split must weigh lossless joins and dependency preservation.
6. **Constraints and transactions** complement schemas: constraints guard structure/links, while transactions guard concurrent state transitions.
7. **Historical snapshots, caches, and materialized views** can be valid intentional copies, each requiring explicit semantics, ownership, and sync rules.
8. **Migrations and denormalization carry operational risk**—test, monitor, and maintain recovery paths.

**Conclusion:** A strong persistent schema does not try to make every row tiny or eliminate every `JOIN`. It places **each fact in its rightful home**, uses keys and dependencies to eliminate sync-heavy duplicates, guards links with constraints, and wraps multi-step edits in transactions. When historical preservation or read speed calls for snapshots or derived projections, define clearly which source holds truth, when lag is allowed, and how drift is detected and repaired. That discipline keeps data trustworthy as records, users, and concurrent writers scale over time.
