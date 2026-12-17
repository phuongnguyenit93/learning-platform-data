# Foundational Terminology and Relationships Between Data, Model, Schema, and Query

In an ordering system, we might say: "Customer Lan placed two orders", "each order belongs to one customer", "the orders table has a `customer_id` column", or "calculate the total amount Lan ordered in December". These four statements are closely related, yet belong to **four different conceptual layers**: **data**, **data model**, **schema**, and **query**.

Distinguishing these layers is the foundation for understanding Database Management Systems (DBMS), relational and non-relational models, tables, keys, integrity constraints, SQL, transactions, concurrent access, indexes, and database design, connectivity, and operational decisions.

## 1. The Big Picture

| Concept | Question answered | Example in an ordering system |
| --- | --- | --- |
| **Data** | Which values or events are being recorded? | Customer ID 1 named Lan; order 101 worth 150.000 VND. |
| **Data model** | By what principles is data organized and related? | The relational model represents data using relations, typically implemented as tables of rows and columns. |
| **Schema** | What specific structures, attributes, data types, and rules does this system have? | There is a `customers` table and an `orders` table; `orders.customer_id` references `customers.customer_id`. |
| **Database state (database instance/state)** | At this point in time, what values do those structures hold? | The `orders` table currently holds orders 101, 102, 103. |
| **Query** | What information needs to be retrieved or calculated from existing data? | Find customers whose total order value in the month is at least 100.000 VND. |
| **DBMS (Database Management System)** | Which software stores, validates, retrieves, and coordinates data usage? | PostgreSQL, MySQL, or another management system. |

The relationship can be visualized as follows:

```mermaid
flowchart TD
    A["Business requirement: manage customers and orders"] --> B["Choose data model, e.g., relational"]
    B --> C["Design schema: tables, columns, keys, constraints"]
    C --> D["Insert or update actual data"]
    C --> E["Write queries based on defined structure"]
    D --> F["Database state at query time"]
    E --> G["DBMS validates and executes query"]
    F --> G
    G --> H["Result: list, aggregation, or target value"]
```

**Key takeaway:** the model provides *the representation principles*; the schema specifies *the concrete structure*; data consists of *the actual values*; a query expresses *what you want to know or the operation to perform*; the DBMS is the system that *executes and manages*.

## 2. Data: Values Carrying Meaning in Context

**Data** consists of facts, observations, or values recorded for processing. For example:

- `1`: customer ID.
- `"Nguyễn Lan"`: customer name.
- `101`: order ID.
- `150000.00`: order amount, in VND.
- `2026-12-01`: order date.

A value standing alone can be highly ambiguous. Is `150000` an amount of money, a quantity, or an identifier? Context provided by **attribute name**, **data type**, **unit of measurement**, and **business rules** enables accurate interpretation.

**Information** is the outcome when data is placed in context or processed to answer a question. From orders 101 (150.000 VND) and 102 (50.000 VND), the system can derive the information: "Lan placed orders totaling 200.000 VND". The two order records are input data; the business-meaningful aggregation is the resulting information.

Several terms closely tied to data:

| Term | Meaning |
| --- | --- |
| **Record, row** | A set of values describing a specific object or event in a table. |
| **Attribute, column** | A characteristic stored for records, such as `full_name` or `ordered_at`. |
| **Data type** | The domain of values and how the DBMS handles a column, e.g., integer, string, date, decimal. |
| **`NULL` value** | Marker indicating no defined value in SQL; not synonymous with `0`, empty string `''`, or `false`. |
| **Metadata** | Data describing data, e.g., column names, data types, constraints, and table definitions. |

In the relational model, row order is not part of a relation's logical meaning. Whenever a deterministic display order is needed in SQL results, specify `ORDER BY`.

## 3. Data Model: A Set of Principles for Organizing Data

A **data model** describes how data is represented, what relationships can exist between data units, and what operations are valid. A model does not necessarily specify *table names* or *record values* of a particular application.

Some common models:

| Model | Typical representation | Suitable scenarios |
| --- | --- | --- |
| **Relational** | Relations composed of tuples and attributes; in SQL typically seen as tables, rows, and columns. | Managing orders, accounts, inventory with clear keys and constraints. |
| **Document** | JSON/BSON documents or similar, capable of containing nested structures. | Profiles or content with varying attributes or needing many fields read together. |
| **Key–value** | Each key maps to a value. | Caches, login sessions, simple configurations. |
| **Graph** | Vertices and edges representing entities and links. | Relationship networks, paths, or complex connectivity analysis. |

Models do not automatically determine which DBMS product is "best"; selection also depends on queries, integrity, scale, consistency, operability, and cost.

In design work, we also encounter three **levels of abstraction**:

1. **Conceptual level:** expresses business entities and relationships, e.g., "a customer can have many orders"; may use an ER diagram.
2. **Logical level:** translates ideas into structures per the chosen model, e.g., two relations `Customers` and `Orders`, with attributes and keys.
3. **Physical level:** decides how the DBMS organizes and accesses data, such as storage layout, partitioning, or indexes.

Therefore, the **relational model** is a general set of principles, while the **logical model specific to the ordering system** is how those principles are applied to a specific business domain.

## 4. Schema: The Concrete Blueprint of a Database

A **database schema** describes the structure and rules of data in a system: which objects exist, what attributes they have, their data types, and how keys and constraints are applied.

In the ordering example, choosing the relational model and designing:

```text
customers
---------
customer_id  INTEGER       PRIMARY KEY
full_name    VARCHAR(100)  NOT NULL

orders
------
order_id     INTEGER        PRIMARY KEY
customer_id  INTEGER        NOT NULL, FOREIGN KEY -> customers.customer_id
ordered_at   DATE           NOT NULL
total_amount DECIMAL(12,2)  NOT NULL, CHECK (total_amount >= 0)
```

The schema above expresses important business rules:

- `customer_id` uniquely identifies each customer in `customers`.
- `order_id` uniquely identifies each order in `orders`.
- `orders.customer_id` is a **foreign key**: an order must reference an existing customer.
- `NOT NULL` disallows marked fields from taking `NULL` values.
- `CHECK (total_amount >= 0)` prevents storing negative amounts. This rule does not yet guarantee every other business condition (such as matching item line totals).

In a relational DBMS supporting common SQL syntax, the corresponding schema can be declared with **DDL (Data Definition Language)**:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    ordered_at DATE NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
);
```

**Schema differs from stored data.** The `orders` schema does not change simply because order 104 is added. However, if a `status` column must be added to track processing state, the structure must be modified in a controlled way (often called a *schema migration*). A schema is thus relatively more stable than business data, though it still evolves over time.

> Note on the word "schema": in design contexts, a *database schema* is the structural specification. In some DBMSs like PostgreSQL, `SCHEMA` is also the name of a **namespace** containing tables and other objects. Check the context when encountering this term.

## 5. Database State: The Records Actually Present

Once tables exist, the application can insert data using SQL statements:

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (1, 'Nguyễn Lan'),
    (2, 'Trần Minh');

INSERT INTO orders (order_id, customer_id, ordered_at, total_amount)
VALUES
    (101, 1, '2026-12-01', 150000.00),
    (102, 1, '2026-12-03',  50000.00),
    (103, 2, '2026-12-04',  80000.00);
```

Assuming no other data exists, the database state in the two tables is:

**`customers`**

| customer_id | full_name |
| ---: | --- |
| 1 | Nguyễn Lan |
| 2 | Trần Minh |

**`orders`**

| order_id | customer_id | ordered_at | total_amount (VND) |
| ---: | ---: | --- | ---: |
| 101 | 1 | 2026-12-01 | 150.000 |
| 102 | 1 | 2026-12-03 | 50.000 |
| 103 | 2 | 2026-12-04 | 80.000 |

At a specific point in time, the set of currently stored values is called the **state** or **database instance**. State can change after `INSERT`, `UPDATE`, or `DELETE` operations without altering the schema.

A **valid** state must satisfy defined constraints. For example, if no customer with ID `999` exists, the DBMS rejects inserting an order referencing `customer_id = 999` when foreign keys are enforced normally. This is the role of **data integrity**.

## 6. Query: Asking Questions Over Data Under a Known Structure

A **query** describes information to retrieve or processing to perform on data. In relational systems, SQL is the standard language for declaring and working with data. SQL is not limited to `SELECT`: it also includes commands for defining structure, inserting/updating/deleting data, and managing permissions and transactions (support level and exact syntax vary by DBMS).

Suppose the business requirement is:

**"In December 2026, which customers had a total order value of 100.000 VND or more?"**

```sql
SELECT
    c.customer_id,
    c.full_name,
    SUM(o.total_amount) AS total_spent
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.ordered_at >= '2026-12-01'
  AND o.ordered_at <  '2027-01-01'
GROUP BY c.customer_id, c.full_name
HAVING SUM(o.total_amount) >= 100000
ORDER BY total_spent DESC;
```

With the sample data above, the result is:

| customer_id | full_name | total_spent (VND) |
| ---: | --- | ---: |
| 1 | Nguyễn Lan | 200.000 |

Reading the query by meaning:

1. **`FROM` and `JOIN ... ON`**: matches orders with the corresponding customer via the `customer_id` key.
2. **`WHERE`**: keeps orders from 01/12/2026 up to before 01/01/2027.
3. **`GROUP BY`**: groups orders per customer.
4. **`SUM` and `HAVING`**: totals each group and retains only groups totaling at least 100.000.
5. **`SELECT`**: picks the columns to return; **`ORDER BY`**: sorts results by total spent descending.

This is an example of a **declarative query**: the author states the conditions and desired output; the DBMS decides the physical execution steps. In practice, the query optimizer may choose a table scan or use an index, depending on data and configuration. An appropriate index can reduce retrieval time, yet **does not alter the logical meaning of the result**.

Note two limitations of the example:

- `JOIN` here is an **inner join**; customers without orders in the target range will not appear. To include customers who have not purchased yet, consider `LEFT JOIN` and how filter predicates are placed.
- `total_amount` is assumed to be the stored order amount. In a real application, you may need an order-items table, rules for discounts/taxes/refunds, and a clear distinction between "revenue" and "gross order value".

The output of `SELECT` is a **result set** computed from the data and query at execution time; it does not automatically become a permanently stored table in the database.

## 7. How Does the Relationship Change When Moving to a Non-Relational Model?

The four conceptual layers remain present in non-relational systems, even though their form differs. For example, the same order can be represented as a JSON document:

```json
{
  "order_id": 101,
  "customer": {
    "customer_id": 1,
    "full_name": "Nguyễn Lan"
  },
  "ordered_at": "2026-12-01",
  "total_amount": 150000.00,
  "currency": "VND"
}
```

- **Data:** the values `101`, `"Nguyễn Lan"`, `150000.00`.
- **Model:** documents containing fields and nested objects, rather than requiring data to be split across relational tables.
- **Schema:** the set of fields, data types, and rules expected by the application or DBMS; validation can be strict or flexible depending on the product and configuration.
- **Query:** a request to find documents with `customer.customer_id = 1`, filter by date, or aggregate amounts; query syntax depends on the DBMS.

Do not conclude that **"NoSQL = schemaless"**. Document systems may allow documents to differ in structure, yet applications still need conventions or validation rules to read, write, and interpret data reliably.

Embedding customer details inside each order makes reading a single order convenient, but may duplicate the customer name across many documents. If the name changes, you must decide whether to update copies or keep them as a snapshot at order time. This is a **model and schema design choice**, not an absolute flaw or benefit of a model.

## 8. Related Concepts Across the Database Lifecycle

Starting from the four core layers, many foundational topics can be clearly positioned:

| Topic | Relationship to data, model, schema, and query |
| --- | --- |
| **Primary keys, foreign keys** | Schema components that identify records and represent links between tables. |
| **Integrity constraints** | Schema rules restricting valid database states. |
| **Normalization** | A method for reviewing relational schema design to reduce redundancy and update anomalies. |
| **Indexes** | Structures supporting retrieval that speed up certain queries; typically incur storage and update overhead. |
| **Transactions** | Group data operations into units of work with completion or rollback rules; help preserve consistency. |
| **Concurrent access** | Addresses multiple sessions reading/writing database states simultaneously, involving isolation and contention. |
| **Application–DBMS connectivity** | How programs send statements/queries, receive results, and handle errors or transactions. |
| **Security, backup, and operations** | Protect data, control access permissions, and enable recovery when incidents occur. |
| **Data warehouse** | Organizes data for analytics; models, schemas, and queries may be optimized differently from transactional systems. |

For example, when a revenue summary query becomes slow, **do not default to editing data or adding columns**. Distinguish the business question, query formulation, data volume, indexes, and execution plan. Conversely, if an order can reference a non-existent customer, the issue first belongs to **integrity constraint design or enforcement**, not query speed.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "The data model is the existing tables." | A model is a set of organizational principles; the specific list of tables, columns, and keys belongs to the schema; stored rows are the database state. |
| "Having a schema means having data." | A schema can exist when all tables are empty. |
| "Inserting a record changes the schema." | Inserting a record changes the database state; adding a column or changing constraints is a schema change. |
| "A `SELECT` statement creates a stored table." | `SELECT` computes and returns results on demand; persisting results requires dedicated mechanisms such as creating a table or materialized view. |
| "Adding an index changes which customers get selected." | Indexes primarily affect retrieval performance, not the logical condition of a correct query. |
| "Non-relational systems need no structure or validation." | Non-relational systems still need an appropriate model and structural contract; constraints may be enforced by the DBMS or the application. |
| "SQL and DBMS are the same thing." | SQL is a language; a DBMS is the software that executes, manages, and stores data. |

## 10. Applied Scenario

A development team wants to add a feature to **filter orders by status** (`pending`, `paid`, `cancelled`). Place each change in the right layer:

1. **Business requirement:** users want to view paid orders.
2. **Data model:** can still use the relational model with the customers and orders tables.
3. **Schema:** must decide how to represent status, e.g., adding a `status` column and a constraint restricting valid values; changing the structure requires a migration plan.
4. **Data:** each order is assigned a current status value such as `paid`.
5. **Query:** add `WHERE status = 'paid'` to retrieve only matching orders.
6. **Operations:** as data grows, measure actual performance and consider indexes; when multiple processes update status, enforce appropriate transaction and concurrency rules.

### Self-Check

**Question 1.** Which layer does "The `orders` table has an `ordered_at` column of type `DATE`" belong to?  
**Answer:** Schema, because it describes a concrete structure and data type.

**Question 2.** Which layer does "Order 104 was created at 09:00" belong to?  
**Answer:** Data / database state, because it is the value of an actual event.

**Question 3.** Which layer does "Representing information as relations with rows and columns" belong to?  
**Answer:** Relational data model, because it is a general representation principle.

**Question 4.** Which layer does "Find the total amount of all paid orders" belong to?  
**Answer:** Query requirement; executing it requires knowing the schema, data, and the business definition of "paid".

**Question 5.** "Why does the exact same query return different results on two different days?"  
**Answer:** The database state may have changed (orders added, edited, deleted, or status updated) even though the model, schema, and query text remained unchanged.

**Takeaway:** when discussing database issues, clarify whether you are talking about **representation principles (model)**, **structure and rules (schema)**, **current values (data)**, or **how data is queried/transformed (query)**. This classification helps pinpoint the right place to design, fix bugs, and optimize.
