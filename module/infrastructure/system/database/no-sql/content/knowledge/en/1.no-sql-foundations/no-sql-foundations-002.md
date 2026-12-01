# Distinguishing SQL, the Relational Model, and Specific Database Management Systems

When first learning about NoSQL, we often hear phrases like "SQL is a relational database," "PostgreSQL is SQL," or "MongoDB has no relationships." These expressions are easy to understand in casual conversation, yet they conflate **three concepts at three different layers**:

1. **The data model** defines how data is represented, the relationships between data elements, and meaningful constraints.
2. **The query/manipulation language** defines how users or programs express requests against the data.
3. **The database management system (DBMS)** is the software that actually stores, retrieves, protects, and operates on the data.

Distinguishing these three layers is foundational to understanding accurately how "NoSQL" differs from relational database systems, as well as choosing technology by requirements rather than by name.

## 1. The Big Picture: Three Different Questions

| Layer | Question to Answer | Examples |
| --- | --- | --- |
| **Data model** | How is data logically organized and constrained? | Relational model, document model, key–value, graph |
| **Data access language or API** | How are create, read, update, delete, and query commands expressed? | SQL, MongoDB Query Language (MQL), Cypher, Redis commands, Cassandra Query Language (CQL) |
| **Database management system** (DBMS) | Which software receives requests, manages storage, executes queries, and provides required guarantees? | PostgreSQL, MySQL, Microsoft SQL Server, MongoDB, Redis, Neo4j, Apache Cassandra |

You can visualize a query flowing through the following chain:

```text
Application needs to find orders for customer 1
                │
                ▼
Language/API: expresses the request via SELECT, find(), ...
                │
                ▼
DBMS: parses the request, plans execution, accesses data,
      uses indexes, checks permissions, and returns results
                │
                ▼
Data interpreted according to the chosen model:
tables and keys / documents / graphs / key–value / ...
```

This diagram illustrates roles rather than rigid boundaries: a single DBMS can support multiple data types, multiple access interfaces, and partial characteristics of several models.

**Short example:** In a system using PostgreSQL, the **relational model** guides how we design the `customers` and `orders` tables with foreign key constraints; **SQL** lets us write `SELECT ... JOIN ...`; **PostgreSQL** receives that statement, plans execution, reads data, and returns results. The three names refer to three aspects of the same system.

## 2. What Is the Relational Model?

**The relational model** is a way of describing data at the logical level. Theoretically, a *relation* is a set of *tuples* with defined *attributes*. In practice with an RDBMS, we usually work with **tables, columns, and rows**.

Suppose an e-commerce application manages customers and orders:

**`customers`**

| customer_id | full_name |
| --- | --- |
| 1 | An |
| 2 | Bình |

**`orders`**

| order_id | customer_id | total_amount |
| --- | --- | --- |
| 101 | 1 | 350000 |
| 102 | 1 | 120000 |

This design carries logical meaning:

- Each record in `customers` represents a customer; `customer_id` uniquely identifies that customer.
- Each record in `orders` represents an order; `order_id` uniquely identifies the order.
- `orders.customer_id` references `customers.customer_id`, expressing that every order belongs to an existing customer if a foreign key constraint is declared and enforced.
- Total amount can be constrained to be non-negative. These rules reflect business semantics, independent of how queries are written.

Core concepts to distinguish:

| Concept | Meaning |
| --- | --- |
| Relation | A set of tuples sharing a set of attributes in the theoretical model; in an RDBMS, usually represented as a table. |
| Attribute | An information field of a relation; usually represented as a column. |
| Tuple | A data element of a relation; usually represented as a row. |
| Domain | The set of valid values for an attribute, such as integers or non-negative monetary values when appropriately constrained. |
| Primary key / candidate key | A way to uniquely identify a tuple using selected attributes. |
| Foreign key | A constraint referencing a key in another relation or the same relation, if the design uses this constraint. |

In relational theory, operations on data are grounded in **relational algebra**, such as *selection*, *projection*, *join*, and *union*. The model describes data and operations at the logical level; it does not require all implementations to use the same query syntax or the same on-disk storage format.

### Distinguishing "Relation" from "Link Between Two Tables"

The word *relation* in the **relational model** carries the mathematical meaning of a relation consisting of tuples. In application design, we also say "a one-to-many relationship between customers and orders," meaning **an association between entities**, commonly represented by a foreign key. The two usages are related, but not identical.

In particular, **having links between objects does not automatically mean the data follows the relational model**: graph databases also store links, and document databases can also reference other documents. The distinction lies in the organizational model, semantics, and data constraints.

### Logical Model Differs from Physical Storage

A logical table is not necessarily written as a contiguous "table" on disk. A DBMS may use data pages, buffers, B-trees, other indexes, or various storage strategies. Those are **implementation details**, not the definition of the relational model.

Similarly, data *normalization* is a useful design technique in relational environments, but not every relational system must store all data in maximum normal form. Individual systems may choose normalization or denormalization suited to their query and update requirements.

## 3. What Is SQL, and What Is SQL Not?

**SQL (*Structured Query Language*) is a language used to define and work with data**, standardized and supported by many DBMSs. SQL statements generally express **what result is needed**; the DBMS chooses how to execute it using its optimizer and execution engine.

Some common operation groups:

| Operation Group | SQL Examples | Purpose |
| --- | --- | --- |
| Schema definition | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` | Create or modify data objects. |
| Data reading and manipulation | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | Query or modify records. |
| Transaction control | `BEGIN`, `COMMIT`, `ROLLBACK` | Group operations into transactions and decide to commit/abort. |
| Access control | `GRANT`, `REVOKE` | Manage permissions on objects in DBMSs supporting this syntax. |

Example SQL statement:

```sql
SELECT c.full_name, o.order_id, o.total_amount
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE c.customer_id = 1;
```

The author requests the customer's name and orders for customer ID `1`. **SQL expresses the request**; the SQL text itself does not store data, allocate memory, manage files, or statically decide which index must be used.

### SQL and the Relational Model Are Related, Not Identical

SQL grew alongside relational database systems and has many operations corresponding to relational algebra. However, SQL in practice **is not an exact replica of the pure relational model**:

- A relation in the mathematical model is a **set** of tuples, whereas typical SQL results may contain **duplicate rows**; `DISTINCT` removes duplicates when needed.
- SQL commonly includes **`NULL`** for missing/unknown values, leading to three-valued conditional logic in many expressions; this differs from the basic mathematical relational formulation.
- SQL includes many practical features such as stored procedures, JSON, extended data types, and DBMS-specific functions. These features are not synonymous with the core requirements of the relational model.

Therefore, saying "SQL = relational model" is imprecise. A system can use the relational model while providing a query language other than SQL; conversely, a non-purely relational system can still offer an SQL interface or SQL-like syntax.

### SQL Standard and SQL Dialects

SQL has a shared standard, but each DBMS implements different subsets and adds its own **dialect**. For example, PostgreSQL has `ON CONFLICT` to handle insert conflicts, while MySQL has `ON DUPLICATE KEY UPDATE` for a closely related problem.

Thus, "two systems both support SQL" **does not mean** every SQL query will run identically on both. Differences also appear in data types, functions, transaction handling, optimization, and proprietary features. When evaluating application portability, you must examine both the specific SQL in use and the DBMS behaviors the application depends on.

## 4. What Is a DBMS? An RDBMS Is One Kind of DBMS

**A DBMS (*Database Management System*) is software that manages databases.** This software provides capabilities such as accepting commands and APIs, managing data in memory or on disk, executing queries, access control, failure recovery, as well as transactions, backups, or distribution depending on the product.

An **RDBMS (*Relational Database Management System*)** is a DBMS whose foundation manages data according to the relational model. Familiar examples include PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, Oracle Database, and SQLite. These products share much in SQL querying capability, yet they are not the same software or the same feature set.

Examples of what a **DBMS** decides or implements, beyond the data model and query syntax:

- How files, data pages, buffer pools, and indexes are organized.
- How execution plans for `JOIN`s, filtering, or sorting are generated.
- Concurrency control, transactions, data recovery, and fault handling.
- Permission systems, backups, replication, and scalability according to product configuration or architecture.
- Specific data types, functions, administrative utilities, and limits.

**PostgreSQL is the name of a DBMS**, **SQL is a language PostgreSQL supports**, and **the relational model is a model used to design data that PostgreSQL manages**. PostgreSQL also supports the `jsonb` data type, showing that a modern relational DBMS can handle document-structured storage scenarios without changing its name to "NoSQL DBMS."

Another common confusion: **Microsoft SQL Server** has the word "SQL" in its product name, yet the whole phrase refers to a specific management system; it is not synonymous with the SQL language itself.

## 5. Complete Example: Same Problem, Three Layers of Roles

Suppose the business requirement is: "Store customers and orders; look up all orders for customer ID `1`."

### 5.1. Design Using the Relational Model

We choose to represent customers and orders as two logical relations, defining primary keys and foreign keys. In a DBMS like PostgreSQL, we can create the data with SQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    total_amount DECIMAL(12, 2) NOT NULL CHECK (total_amount >= 0)
);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'An'), (2, 'Bình');

INSERT INTO orders (order_id, customer_id, total_amount)
VALUES (101, 1, 350000), (102, 1, 120000);
```

In this snippet:

- **The relational model** guides how data is split into `customers` and `orders`, each table carrying one kind of information and linked via `customer_id`.
- **SQL** provides the `CREATE TABLE` and `INSERT` statements to express the structure, constraints, and data to write.
- **PostgreSQL** (if chosen to run the example) executes the statements, stores records, and validates the primary keys, foreign key, `NOT NULL`, and `CHECK`.

To retrieve the data:

```sql
SELECT c.full_name, o.order_id, o.total_amount
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE c.customer_id = 1
ORDER BY o.order_id;
```

Expected result from the sample data:

| full_name | order_id | total_amount |
| --- | --- | --- |
| An | 101 | 350000.00 |
| An | 102 | 120000.00 |

`JOIN` is written in SQL to combine information from two tables based on a condition, while the DBMS chooses the concrete execution strategy. Whether the foreign key is enforced and the query runs depends on the capabilities and configuration of the DBMS, not merely on how tables are named.

### 5.2. Design Using the Document Model in MongoDB

For the same business requirement, one option in MongoDB is to store each order as a **document**, along with the customer information needed by the order-reading screen:

```javascript
db.orders.insertMany([
  {
    _id: 101,
    customer: { id: 1, fullName: "An" },
    totalAmount: 350000
  },
  {
    _id: 102,
    customer: { id: 1, fullName: "An" },
    totalAmount: 120000
  }
]);

db.orders.find(
  { "customer.id": 1 },
  { _id: 1, "customer.fullName": 1, totalAmount: 1 }
);
```

This example uses the **MongoDB Query API/MQL**, not SQL. Across the three layers:

- **The document model** allows each order to contain a nested `customer` object inside the order document; documents belong to the `orders` collection.
- **The MongoDB query API** uses `insertMany()` and `find()` to write and read documents, with syntax suited to this model.
- **MongoDB** is the DBMS software that handles storage, searching, indexing, and corresponding management functions.

Placed alongside the relational model, this document example **duplicates the customer's name** across multiple orders. Renaming the customer may require updating multiple documents if the application wants copies kept up to date. This is a **trade-off of embedding information**, not a mandatory characteristic of every NoSQL model: MongoDB also allows storing references to other documents and supports aggregation operations such as `$lookup`.

The two code snippets illustrate **two data designs and two access interfaces** for the same business goal. They do not prove which approach is inherently faster, better, or easier to scale; evaluating that requires examining data volume, query patterns, update patterns, indexes, consistency requirements, and real system configurations.

## 6. Placing NoSQL at the Right Conceptual Layer

**NoSQL** is an umbrella name for several groups of management systems and data models that **do not use the traditional relational table model as their central organizing structure**. In the common interpretation, NoSQL can be understood as *Not Only SQL*: data access is not restricted to SQL. It is neither the name of a single unified query language nor a reference to a single product.

Some common groups:

| Model/DBMS Group | DBMS Example | Notable Representation and Access |
| --- | --- | --- |
| **Document** | MongoDB | BSON/JSON-like documents, supporting nested objects and arrays; queried via API/MQL and aggregation pipelines. |
| **Key–value** | Redis | Key-based access, storing multiple data structure types; uses Redis commands/APIs. |
| **Wide-column** | Apache Cassandra | Query-driven tables with partition keys and clustering columns; uses **CQL**, which looks similar to SQL in many places but differs in semantics and query capabilities. |
| **Graph** | Neo4j | Nodes, relationships, and properties; commonly queried with Cypher to traverse link patterns. |

Notice that **the naming of each layer remains distinct**. "MongoDB" is the DBMS name; "document" is the primary data model; "MQL" is the query interface. "Cassandra" is the DBMS name; "wide-column" describes the model family; "CQL" is the access language with SQL-like syntax. Having a `SELECT` statement in CQL does not turn Cassandra into an RDBMS with `JOIN` semantics and constraints like PostgreSQL.

Conversely, a relational DBMS such as PostgreSQL can store and query JSON. Thus, merely seeing JSON is not enough to conclude it is "NoSQL," and merely seeing `SELECT` syntax is not enough to conclude the data adheres to the relational model.

### Do Not Equate NoSQL with Other Properties

The following claims are usually overly absolute:

- **"NoSQL means schemaless."** Many document engines allow flexible structures, yet applications still need conventions and schema validation; some DBMSs even support structural validation. "Flexible schema" does not mean "no data rules."
- **"NoSQL does not support transactions."** Transaction support and guarantee scopes depend on the DBMS, version, operation type, and configuration. Some NoSQL systems provide ACID transactions within a defined scope, even across multiple documents.
- **"NoSQL has no relationships or cannot join."** Data can contain references, graph links, or join-like combinations; the features and costs of combining data depend on the engine. For example, MongoDB has `$lookup`, though its design and behavior differ from an RDBMS `JOIN`.
- **"RDBMS cannot scale horizontally while NoSQL always scales horizontally."** Partitioning, replication, distribution, and scaling capabilities depend on product architecture and deployment; you cannot deduce them solely from an SQL/NoSQL label.
- **"NoSQL is faster than SQL."** Speed depends on queries, data, indexes, design model, hardware, distribution level, and consistency requirements. SQL is a language, so by itself it is not directly comparable in performance to a DBMS.

When comparing technologies, choose **the same layer for comparison**: PostgreSQL vs. MongoDB compares two DBMSs; relational model vs. document model compares two models; SQL vs. MQL compares expressiveness and query capabilities.

## 7. How to Identify Which Layer a Statement Refers To

| Statement | Primarily Refers To | Explanation |
| --- | --- | --- |
| "Use `SELECT`, `WHERE`, `JOIN` to fetch data." | **Language** | These are SQL clause structures or equivalent syntax. |
| "Each order has a foreign key referencing a customer." | **Logical model and design** | This describes how data is organized alongside referential constraints. |
| "We run PostgreSQL 16 on the server." | **DBMS and deployment** | Names the product/software and version. |
| "An index is needed to improve queries filtering by customer ID." | **Access design and implementation** | An index is a mechanism implemented by the DBMS to speed up access; many models can use it. |
| "The order document contains an array of products." | **Document model** | Describes the data structure without naming which software stores it. |
| "Use `db.orders.find()`." | **Query API** | Familiar MongoDB syntax to query a collection. |
| "The application uses SQL Server." | **DBMS** | SQL Server is the name of a specific management system, even though it contains the word "SQL." |

More accurate phrasing in technical documentation:

- Replace "**SQL stores data**" with "**The DBMS stores data; the application uses SQL to manipulate the data**."
- Replace "**SQL has a one-to-many relationship**" with "**the relational data model represents a one-to-many relationship; a foreign key is one way to enforce that constraint in an RDBMS**."
- Replace "**MongoDB is a NoSQL language**" with "**MongoDB is a document-oriented DBMS that provides a query language/API for documents**."
- Replace "**Is SQL or NoSQL faster?**" with "**Is PostgreSQL or MongoDB a better fit for this specific data pattern, query workload, and operational requirement?**"

## 8. Applying This Distinction in System Design

When starting a storage problem, you can examine the three layers in order to avoid picking technology before understanding requirements:

**Step 1 — Define logical structure and business invariants.** What entities exist in the data? Which relationships and constraints must be protected? Is data typically read as single records, aggregate documents, multi-hop link paths, or by partition? Which parts must be updated together?

**Step 2 — Examine query capabilities and application usage.** Do you need filtering, joins, aggregations, sorting, ad-hoc queries, or key-based retrieval? Which of SQL/CQL/Cypher/MQL does the development team already know? How important are API stability and query portability?

**Step 3 — Select and evaluate a specific DBMS.** Compare features, transaction guarantees, consistency mechanisms, indexing, distributed capabilities, backups, tooling maturity, cost, and operability. Then benchmark on data volumes and query patterns close to production reality.

For example, an order system requiring foreign keys and consistent operations across multiple tables might start by evaluating an RDBMS such as PostgreSQL. A profile management system with flexible structure, typically reading/writing whole documents, might consider a document DBMS like MongoDB. A system tracing complex link chains might evaluate a graph DBMS like Neo4j. These are **selection guidelines**, not a rule that each problem type can only use one model.

## 9. Remember with Three Diagnostic Questions

When encountering a new term, try placing it under the right question:

1. **"How is the data understood and linked?"** → The answer belongs to the **data model** (relational, document, graph, key–value...).
2. **"How do I express operations on the data?"** → The answer belongs to the **language or API** (SQL, MQL, CQL, Cypher...).
3. **"Which software actually runs and manages the data?"** → The answer belongs to the **DBMS** (PostgreSQL, MongoDB, Redis, Neo4j...).

In the context of NoSQL thinking, distinguishing these three concepts prevents cross-layer comparisons. **SQL is a language; the relational model is a way of organizing data; PostgreSQL, MongoDB, and similar products are specific management systems.** Sound architectural decisions begin with the problem's data, operations, and constraints, and only then move to choosing the right DBMS.
