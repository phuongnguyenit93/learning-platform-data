# Three Levels of Description: User Views, Conceptual Schema, and Internal Storage

A database can serve multiple user groups while maintaining a single consistent source of data. Support staff want to view order statuses; the finance department needs aggregated figures; administrators need to know where tables are stored, what indexes exist, and how data is read. If every group depended directly on the same data representation, every structural or storage change could easily break applications.

The **three-schema database architecture**, often associated with the ANSI/SPARC model, organizes how a database is *described* into an **external level**, a **conceptual level**, and an **internal level**. The core idea is to separate usage needs, the global logical structure, and how data is organized on storage devices. This is an architectural model for understanding database management systems, not a claim that every modern DBMS implements these three levels as strictly separate software components.

This lesson belongs to the **Database Architecture** chapter of the **DATABASE_FUNDAMENTALS** module. A solid grasp of the three levels helps learners distinguish between relational and non-relational models, understand table structures, keys, integrity constraints, SQL, indexes, and transactions, and evaluate the impact of designing, connecting, and operating data systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the role and intended audience of the **external schema**, **conceptual schema**, and **internal schema**.
2. Distinguish **user views** from the global logical structure and physical storage organization.
3. Describe the two mappings: **external–conceptual** and **conceptual–internal**.
4. Distinguish **logical data independence** from **physical data independence**, along with their conditions and practical limitations.
5. Analyze a PostgreSQL example with tables, foreign keys, views, and indexes to identify which level each belongs to.
6. Avoid confusing the three-schema architecture with a three-tier application architecture or the three stages of data design.

## 2. Why Do We Need Three Levels of Description?

Consider an order management system. Every department uses orders, yet each has different needs:

| Group | Question to Answer | Typically Needed Information |
|---|---|---|
| Support staff | "What is the current status of the customer's order?" | Order ID, customer name, order date, status |
| Finance department | "What is the total amount of paid orders per day?" | Business date, order count, total amount |
| Sales application | "Can a valid order be created for this customer?" | Identifiers, customer–order relationship, mandatory rules |
| DBMS administrator | "How can we read the order list per customer faster?" | Data files/pages, indexes, statistics, execution plans |

If everyone accessed files or storage structures directly, a change such as building an index or moving a table to a new storage area could break applications. Conversely, if every group's requirements were crammed into a single structure, the logical model would be difficult to evolve.

The three-schema architecture addresses this by **describing the same data at different levels of abstraction**:

```mermaid
flowchart TB
  subgraph External["EXTERNAL LEVEL — multiple user views"]
    E1["Customer support view"]
    E2["Financial reporting view"]
    E3["Sales application view"]
  end
  M1["External ↔ conceptual mapping"]
  C["CONCEPTUAL LEVEL — shared logical model of the entire database"]
  M2["Conceptual ↔ internal mapping"]
  I["INTERNAL LEVEL — storage organization, data pages, indexes, access methods"]
  D[("Data stored on storage devices")]
  E1 --> M1
  E2 --> M1
  E3 --> M1
  M1 --> C
  C --> M2
  M2 --> I
  I --> D
```

This diagram depicts conceptual relationships, not a network deployment diagram. Typically, there are **multiple external schemas**, one **overall conceptual schema** within the scope of the database under consideration, and one corresponding internal storage organization description. Actual software may provide these abstractions and mapping mechanisms in different ways.

## 3. External Level: User Views

The **external level** describes **which part of the data a user, user group, or application sees and in what form**. Each such description is called an **external schema** (sometimes called a *subschema* or *user view*).

An external schema can:

- Select a subset of columns from entities/tables that the user needs;
- Combine information from multiple logical tables into an easy-to-use representation;
- Rename fields according to business terminology;
- Compute or aggregate data for reporting;
- Hide implementation details and information unnecessary for the task.

For example, support staff view an order as:

| Order ID | Customer | Status | Order Date |
|---|---|---|---|
| 1001 | Nguyễn An | pending | 2026-12-10 |
| 1002 | Trần Bình | paid | 2026-12-11 |

Meanwhile, the finance department may see:

| Date | Paid Order Count | Total Amount |
|---|---|---|
| 2026-12-11 | 12 | 5.200.000 |
| 2026-12-12 | 9 | 3.100.000 |

These values are **illustrative data**, not data from a real system. Both views above can be derived from the same logical tables.

### 3.1. Must an External Schema Be a SQL VIEW?

No. In a relational DBMS, a SQL `VIEW` is a convenient tool to represent part of an external schema, but **not every user view is implemented as a view**. Applications can construct views via SQL queries, APIs, query services, or a reporting layer. Conversely, SQL views are also used for many technical purposes, not solely for external schemas.

**A view does not equal access control.** Creating a view that exposes fewer columns does not automatically guarantee that an account cannot read the underlying tables. You must configure permissions on tables/views, roles, row/column-level controls, or other security mechanisms appropriate to the DBMS.

### 3.2. Benefits for Users

With dedicated views, users work with appropriate terminology and granularity. An application can continue using familiar field names and data contracts even when the underlying structure changes, **provided a compatible mapping or transformation layer is maintained**.

## 4. Conceptual Level: Global Logical Schema

The **conceptual level** describes the **shared logical structure of all data** within the scope of the database, independent of how a specific user group wants data displayed and, in principle, independent of how the DBMS stores data on disk.

The conceptual schema answers questions such as:

- What business objects/entities exist? For example: `Customer`, `Order`.
- What attributes does each object have, and what are their data types and value domains?
- How do objects relate to one another? A customer can have many orders.
- Which integrity rules must be enforced by the DBMS or the application?
- What data can be shared to serve multiple views?

In a **relational** DBMS, the conceptual schema is usually expressed closely in terms of **tables, columns, keys, relationships, and constraints**. Before converting to DDL, designers may also use an ER (Entity–Relationship) diagram to express entities and relationships. In **non-relational** systems, this level may be expressed using collections, document types, graph relationships, or corresponding logical data structures; the degree of abstraction depends on the data model and product.

### 4.1. Example of a Shared Relational Schema

The order system has two logical tables:

| Table | Key Columns | Important Constraints |
|---|---|---|
| `customers` | `customer_id`, `customer_name`, `region_code` | `customer_id` is the primary key (PK) |
| `orders` | `order_id`, `customer_id`, `created_at`, `order_status`, `total_amount` | `order_id` is the PK; `customer_id` is a foreign key (FK) referencing `customers`; non-negative amount |

```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : "has"
  CUSTOMERS {
    bigint customer_id PK
    text customer_name
    varchar region_code
  }
  ORDERS {
    bigint order_id PK
    bigint customer_id FK
    timestamptz created_at
    text order_status
    numeric total_amount
  }
```

The relationship `CUSTOMERS ||--o{ ORDERS` expresses that one customer can have **zero, one, or many** orders; under this model, each order belongs to exactly one customer because the FK `customer_id` does not allow `NULL`. Other rules such as "are refunded orders counted in revenue?" require explicit business definitions; having tables and column types alone is not enough to infer them.

### 4.2. How Does the Conceptual Level Differ from the External Level?

- **Conceptual level:** defines shared entities, relationships, attributes, and constraints. It serves the consistency of the entire database.
- **External level:** selects how to present or compute from that shared structure to fit the tasks of each group.

For instance, `customer_id` is a foreign key in the conceptual schema. Support staff may not need to see this ID in their view; instead, the system uses the foreign-key relationship to display `customer_name`.

## 5. Internal Level: Data Organization and Access

The **internal level** describes how the DBMS **represents and organizes data in storage** to carry out read/write operations. This is the abstraction layer closest to physical implementation in the three-schema model.

Depending on the DBMS, relevant topics include:

| Component | Internal-Level Question |
|---|---|
| Record and page/block organization | How are records placed, encoded, and grouped into pages? |
| Files/storage areas | Which files or storage areas do objects use? |
| Indexes | How are B-tree, hash, or other lookup structures maintained? |
| Partitioning and data layout | How is data divided into parts for storage and access? |
| Compression, storage encryption, caching | What optimizes space, I/O, and performance in a specific DBMS? |
| Access methods | Can the DBMS perform sequential scans, index scans, or other strategies? |

For example, the logical schema states that `orders.customer_id` is a column used to link orders with customers. The internal level can provide a B-tree index on `(customer_id, created_at)` to support certain queries fetching order history by customer.

Factors such as **query plans, buffer caches, and partitioning configurations** belong to execution/operational mechanisms and are closely tied to internal storage. One should not assume all of them are static definitions always exposed in an explicit `internal schema`.

### 5.1. Difference Between a Logical Table and Actual Storage

In SQL, `SELECT ... FROM orders` operates on a table object at the logical level. The DBMS decides which pages/files to read, whether to use an index or a sequential scan, and whether to access the buffer pool. Applications typically do not need page addresses or byte offsets to read an order.

That is why **a table is not identical to a single fixed physical file**, and **an index is not a business column**. How objects map down to storage depends on the DBMS and implementation choices.

## 6. Mappings Between Levels and How a Query Is Processed

The three levels are connected by two kinds of **mapping**.

### 6.1. External–Conceptual Mapping

This mapping specifies how a user view is produced from the shared conceptual schema. Operations may include column projection, row filtering, joins, renaming, calculations, grouping, and aggregation.

Example:

```text
Support view:
  order_id, customer_name, order_status, created_at
                  ↑ join orders.customer_id = customers.customer_id
Conceptual schema:
  customers(customer_id, customer_name, region_code)
  orders(order_id, customer_id, created_at, order_status, total_amount)
```

If the conceptual schema changes how customer names are represented, the mapping can be adjusted so it still returns the familiar `customer_name` field to users.

### 6.2. Conceptual–Internal Mapping

This mapping connects logical objects to storage structures and access methods. For example, the `orders` table is stored as pages; the index `idx_orders_customer_created` references row locations in the way the DBMS supports.

Indexes can be created or dropped without changing the logical definition that each `order_id` is a primary key and `customer_id` references `customers`. Physical structures affect **performance and operational cost**, even when the logical result of a SQL query remains unchanged.

### 6.3. Query Execution Flow

Suppose the application queries `v_support_orders` to display the order list:

1. The application submits a query against the authorized **external view**.
2. The DBMS resolves the view definition and its relationship to tables/columns at the **conceptual level**.
3. The optimizer builds an execution plan, considering structures and statistics related to the **internal level**.
4. The DBMS reads the data, performs the operations, and returns the result in the shape required by the view.

```mermaid
sequenceDiagram
  participant U as Application / User
  participant Q as DBMS: Parser & Optimizer
  participant S as Storage Structures
  U->>Q: SELECT from authorized view
  Note over Q: Resolve view to logical tables & constraints
  Q->>S: Read data pages / index according to plan
  S-->>Q: Matching data rows
  Q-->>U: View columns, calculations, and field names
```

This diagram is simplified: the DBMS also handles transactions, concurrency, access permissions, caching, and many other execution steps; the exact order of optimization and data reads depends on the query and the DBMS.

## 7. Two Forms of Data Independence

**Data independence** is the ability to change the description at a lower level without **requiring** changes to how higher levels or applications use the data, provided mappings and data contracts remain compatible.

| Criterion | Physical Data Independence | Logical Data Independence |
|---|---|---|
| Level where change occurs | **Internal level** | **Conceptual level** |
| Level intended to stay stable | Conceptual level and views | External views / application interfaces |
| Example | Creating indexes, changing page layout, moving storage areas | Splitting tables, adding attributes, changing entity organization |
| Condition | The DBMS still returns the same logical query results | A mapping/transformation exists to preserve the fields and semantics users need |
| Aspects to evaluate | Performance, storage capacity, lock duration, maintenance cost | Schema compatibility, data migration, application dependencies, business semantics |

### 7.1. Physical Data Independence

Example: A DBA adds an index to support order history queries by customer. The SQL query and table structure used by the application remain unchanged:

```sql
SELECT order_id, created_at, total_amount
FROM public.orders
WHERE customer_id = 101
ORDER BY created_at DESC;
```

The logical objects and meaning of the result do not change; the DBMS **may** choose the new index if the optimizer deems it appropriate. Adding an index still consumes storage and incurs write-update overhead, so physical data independence **does not mean the change has no operational impact**.

### 7.2. Logical Data Independence

Example: Initially the `customers` table has a `customer_name` column; later the data design splits it into `given_name` and `family_name`. The customer support application still expects a single full-name field. If the mapping layer reconstructs and returns `customer_name` with the same meaning, the application can keep its existing data contract.

Note: changing the structure does **not automatically** yield independence. You must plan migrations, update views/SQL/APIs, handle dependencies, and verify data meaning. In PostgreSQL, a view depending on a column can prevent dropping that column directly; changes must be coordinated in the right order rather than arbitrarily using `DROP ... CASCADE`, which could delete dependent objects.

### 7.3. Why Is Logical Independence Usually Harder?

Physical changes usually do not alter the names, types, or meaning of data exposed by SQL. Logical changes can affect keys, constraints, joins, value domains, or field semantics. A mapping layer only preserves compatibility when it can reconstruct the old contract; it cannot safely "hide" every business change.

For instance, if `total_amount` switches from VND to USD while still returning a `total_amount` field without declaring the currency unit, the application may produce wrong results even though column name and type remain identical. Independence must be evaluated together with **semantics**, not just column structure.

## 8. Hands-On with PostgreSQL: Three Views of One Database

The example below uses **PostgreSQL** syntax and hypothetical order data. DDL statements require appropriate object creation privileges. In a real environment, run these on a test database, manage changes through migrations, and align business rules before applying them.

### 8.1. Conceptual Level: Defining Tables and Constraints

```sql
CREATE TABLE public.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name TEXT NOT NULL,
    region_code VARCHAR(10) NOT NULL
);

CREATE TABLE public.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES public.customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    order_status TEXT NOT NULL
        CHECK (order_status IN ('pending', 'paid', 'cancelled')),
    total_amount NUMERIC(14,2) NOT NULL
        CHECK (total_amount >= 0)
);
```

These tables, primary keys, foreign keys, and constraints express an important part of the **shared logical schema**. `order_status` is limited to three values in this example; real order workflows may require a larger status set, status history, and more complex state-transition rules.

### 8.2. External Level: Order Support View

```sql
CREATE VIEW public.v_support_orders AS
SELECT
    o.order_id,
    c.customer_name,
    o.order_status,
    o.created_at
FROM public.orders AS o
JOIN public.customers AS c
  ON c.customer_id = o.customer_id;
```

Support staff can query:

```sql
SELECT order_id, customer_name, order_status, created_at
FROM public.v_support_orders
WHERE order_status = 'pending'
ORDER BY created_at DESC;
```

The view combines data from two tables and exposes only four columns for support operations; `total_amount` and `region_code` do not appear in this result. Hiding columns in a view **is not sufficient** to block access to the base tables: you must configure `GRANT`/`REVOKE`, roles, and row-level security if staff should only view data within their scope.

### 8.3. Second External Level: Paid Orders Revenue Report

```sql
CREATE VIEW public.v_paid_sales_daily AS
SELECT
    (o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS paid_total_amount
FROM public.orders AS o
WHERE o.order_status = 'paid'
GROUP BY (o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
```

```sql
SELECT business_date, paid_order_count, paid_total_amount
FROM public.v_paid_sales_daily
ORDER BY business_date DESC;
```

This second view is built on the **same conceptual schema** but provides a daily aggregated view. Using `AT TIME ZONE 'Asia/Ho_Chi_Minh'` clarifies the business date according to the example's business time zone. The name `paid_total_amount` here is only the **total amount of orders with status `paid`**, not a complete accounting revenue definition; refunds, taxes, discounts, and foreign currencies require separate rules.

### 8.4. Internal Level: Adding an Access-Support Structure

```sql
CREATE INDEX idx_orders_customer_created
ON public.orders (customer_id, created_at DESC);
```

This index is an example of a choice related to the **internal storage/access level**. It can assist queries that filter by `customer_id` and sort by `created_at`, though whether it is actually used depends on the data, statistics, and optimizer. Creating the index adds no business data fields and does not alter either view definition.

You can inspect the estimated plan of a query **without executing it** using:

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM public.orders
WHERE customer_id = 101
ORDER BY created_at DESC;
```

For a small table, PostgreSQL may choose a **sequential scan** even when the index exists. This does not mean "the index isn't working"; the plan must be evaluated based on data volume and cost. Never judge performance solely from the existence of an index.

### 8.5. Component Mapping Comparison

| Component in Example | Primary Description Level | Why |
|---|---|---|
| `v_support_orders` | External level | Presents information tailored to support staff needs |
| `v_paid_sales_daily` | External level | Aggregates data for reporting requirements |
| `customers`, `orders`, PK/FK, constraints | Conceptual level | Shared logical model and integrity rules |
| `idx_orders_customer_created` | Internal level | Organizes an access structure to support execution |
| Pages, files, and physical layout managed by the DBMS | Internal level | How data is stored and retrieved |

This is a **pedagogical mapping**, not the only classification of every DBMS object. For example, an index creation statement is expressed in DDL and stored as metadata, while the actual B-tree is an internal access structure.

## 9. Common Misconceptions

### 9.1. Three-Schema Architecture vs. Three-Tier Application Architecture

| Three-Schema Data Architecture | Three-Tier Application Architecture |
|---|---|
| **External – conceptual – internal** | **Presentation – business logic – data** |
| Separates ways of **describing and mapping** the same database | Separates **deployment responsibilities** of UI, business processing, and data access |
| Can reside within a single DBMS and query ecosystem | Can be separate processes/servers/services |
| Primary goals: abstraction, multiple views, data independence | Primary goals: application organization, deployment, maintenance, scaling |

For example, three servers—web, application, and database—**do not map one-to-one** to external–conceptual–internal. All three description levels can relate to the same database server.

### 9.2. Three-Schema Architecture vs. Three Data Design Stages

The design process often refers to **conceptual model → logical model → physical model**. These are **design stages or deliverables**, commonly taught through ERDs, relational tables, and storage plans. In the ANSI/SPARC model, **conceptual schema** means the overall logical description of the database; it does not necessarily match the **conceptual model** drawn during the ERD step of the design process. Always read the word "conceptual" in context.

### 9.3. Schema vs. Instance

A **schema** describes structure and rules. An **instance** is the actual dataset present at a point in time. Inserting a new order usually changes the instance without changing the schema. Adding a column or creating a constraint changes the schema. The external layer can return different data on each query even when the view definition stays unchanged.

### 9.4. Not Every Change Is "Invisible"

Changing an index may keep the interface intact while changing latency and write load. Changing a column name, type, or meaning can break contracts at the external layer. Rows locked by transactions, permission settings, DBMS optimizations, and migration durations also affect user experience. The three-schema model provides a **separation goal**, not a guarantee that every change has zero impact.

## 10. Applying Three-Level Thinking in Design and Operations

When designing a database access feature, you can check sequentially:

1. **Identify users and purpose.** Which group needs the data, at what granularity, and how much are they allowed to see? This is an **external-level** question.
2. **Define the shared logical model.** What are the entities, fields, keys, integrity rules, and relationships? Avoid creating separate duplicate tables just because different screens format data differently.
3. **Define the mappings.** Which view, query, API, or transformation layer provides the right data contract for each consumer?
4. **Evaluate storage and access.** Do read/write frequencies, data volume, and query patterns require specific indexes, partitioning, or storage strategies?
5. **Check change impact.** When changing the internal level, verify that logical results stay unchanged and performance is acceptable. When changing the conceptual level, verify that views and APIs still return data with the right names, types, **and semantics**.
6. **Verify integrity and security.** Control access permissions independently of presentation; verify constraints, transactions, concurrency handling, and proper migration procedures.

For data warehouses, similar thinking separates **reporting views** from **shared data models** and **storage/query optimization decisions**. However, distributed or NoSQL systems may have metadata and mapping mechanisms different from relational DBMSs; there is no need to force every product into a single ANSI/SPARC implementation.

## 11. Practice Exercise

**Scenario:** An e-commerce application stores an `orders` table. The support team only needs order ID, customer, and status. The finance team needs the daily total amount of paid orders. A DBA discovers that the order history query by customer is slow.

**Tasks:**

1. Identify which view/part belongs to the **external level**, which belongs to the **conceptual level**, and which belongs to the **internal level**.
2. Propose one external–conceptual mapping for the support team and one for the finance team.
3. The DBA adds a B-tree index on `(customer_id, created_at)`. What kind of change is this? What needs to be verified after the change?
4. The logical design splits `customer_name` into `given_name` and `family_name`. How can the support interface continue displaying the full name without immediately modifying application code?
5. A developer says: "Creating a SQL view is enough to prevent support staff from reading all orders." Is this statement correct?

<details>
<summary>Reference Hints</summary>

1. The two screens/reports are **external-level** views. The `orders` and `customers` tables, PK/FK relationships, and constraints belong to the **conceptual level**. Indexes and data file/page organization belong to the **internal level**.
2. The support view can `JOIN` `orders` with `customers` and select order ID, customer name, and status. The finance view can filter status `paid` and `GROUP BY` business date to compute `COUNT` and `SUM`; currency and refund rules must be confirmed.
3. Adding an index is an **internal-level** change, illustrating **physical** data independence if results and logical schema remain unchanged. You should observe query plans, latency, storage size, write overhead, and deployment impact.
4. Adjust the mapping/view layer to construct `customer_name` from the two new fields, preserving the output name, type, and semantics. Plan migrations to handle view dependencies and test thoroughly. This is the goal of **logical** data independence.
5. **No.** You must grant appropriate permissions on views/tables, restrict base table privileges, and apply row-level or context-based access controls where needed; changing the display format alone does not create an adequate security boundary.

</details>

## 12. Summary

- **External level:** multiple views tailored to specific users and applications.
- **Conceptual level:** the shared logical structure of the database with entities/tables, relationships, keys, and constraints.
- **Internal level:** data organization and access structures close to how the DBMS actually stores data.
- **External–conceptual mapping** produces user views; **conceptual–internal mapping** connects the logical model to storage structures.
- **Logical data independence** aims to keep views stable when the logical structure changes; **physical data independence** aims to keep the logical structure stable when storage organization changes.

Separating these three levels reduces application dependence on DBMS internals, enables multiple groups to share the same data, and provides a framework for assessing change. In real deployments, always verify compatibility, access permissions, data semantics, and performance impact.
