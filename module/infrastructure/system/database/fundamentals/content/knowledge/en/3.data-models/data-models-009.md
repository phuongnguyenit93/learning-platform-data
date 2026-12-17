# SQL vs. NoSQL: Model Classification, Query Capabilities, and Misconceptions

When designing a database for a product, the question "should we use SQL or NoSQL?" arises very early. Framing the question this way is helpful for starting discussion, yet easily leads to poor decisions if **SQL** and **NoSQL** are treated as two technologies with completely opposite properties.

**SQL (Structured Query Language)** is a **language** for defining, querying, and manipulating data, typically associated with relational databases. **NoSQL** is a broad umbrella term for many **management systems and data models** beyond the traditional relational table model (often interpreted as *Not Only SQL*). A NoSQL system can still support a SQL-like language; an RDBMS can still store JSON, provide search capabilities, or deploy distributedly.

This lesson belongs to the **Data Models** section of the **DATABASE_FUNDAMENTALS** module. Its goal is to understand how DBMSs are classified by model, how models affect queries, constraints, and operations, and thus establish a sound basis for choosing technology per real requirement.

## 1. Identifying the Conceptual Layers Correctly

A data storage system can be examined through distinct layers:

| Layer to Distinguish | Question | Examples |
|---|---|---|
| **Data model** | How is data organized and linked logically? | Relational, document, key–value, graph, wide-column |
| **Query language / API** | How does the application read and write? | SQL, MongoDB Query API, Redis commands, Cypher, CQL |
| **Data guarantees** | What consistency, constraint, and transaction rules does the system enforce? | Foreign keys, uniqueness, ACID transactions, consistency levels |
| **Deployment architecture** | How is data stored and distributed across infrastructure? | Single server, primary–replica, sharding, distributed cluster |
| **Workload optimization** | Which access patterns is the system efficient at? | Joined queries, key lookups, event-stream writes, relationship traversal |

These layers are related yet do not substitute for one another. For instance, an **RDBMS** (Relational Database Management System) is a management system based on the **relational model** and typically uses **SQL**. A document database may offer rich queries and transactions, while its data model and access design still differ from a relational database.

```mermaid
flowchart TD
    A["Business requirements and access patterns"] --> B{"Choose suitable data model"}
    B --> C["Relational"]
    B --> D["Document"]
    B --> E["Key–value"]
    B --> F["Wide-column"]
    B --> G["Graph"]
    C --> H["Query language / API"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Constraints, transactions, indexes, distribution, operations"]
```

**Note:** the diagram above shows steps of reasoning, not a rigid pipeline. In practice, access patterns, operational budget, technical ecosystem, and consistency requirements all influence model selection together.

## 2. Common Data Model Categories

| Model | Data Organization | Typical Suitable Access Patterns | Example Management Systems |
|---|---|---|---|
| **Relational** | Tables, rows, columns; logical relationships via keys | Filtering, `JOIN`, aggregation, varied queries, cross-table transactions | PostgreSQL, MySQL, SQL Server, SQLite |
| **Key–value** | Identifying key mapped to a value | Key-based reads/writes, counters, caches, sessions | Redis, Aerospike |
| **Document** | JSON/BSON documents or similar structures; can nest objects, arrays | Fetching/updating a composite entity, field filtering, document aggregation | MongoDB, Couchbase |
| **Wide-column / column-family** | Rows grouped by partition key, flexible columns; query-driven design | Partition-keyed reads/writes, large event streams, distributed write loads | Apache Cassandra, ScyllaDB |
| **Graph** | Nodes, edges, and their properties | Multi-hop relationship traversal, pathfinding, link networks | Neo4j, Amazon Neptune |

### 2.1. Relational: Explicitly Described Structure and Links

In the relational model, entities such as `customers` and `orders` are typically stored in separate tables. Primary keys identify records; foreign keys express valid references across tables. SQL supports filtering, joining, grouping, sorting, and data manipulation.

**Common strengths:** clear schema, centrally enforced integrity constraints, flexible queries, and multi-table transactions. **Costs to weigh:** table design, schema migrations, indexes, multi-join queries, and distributing data across many nodes can grow complex as load or scale increases.

### 2.2. Key–Value: Optimized by Access Key

A key like `session:abc123` can map to login session data. When the application knows the key, it looks it up quickly using the DBMS's mechanisms. However, if you need "all sessions from one city" while data is stored solely by session key, the application usually must add indexes, auxiliary structures, or offload part of the query to another system.

Do not conclude that **every key–value system only supports two commands GET/SET**. Actual command sets, data types, secondary queries, and durability levels depend on the specific product.

### 2.3. Document: Storing an Entity Together with Related Data

A customer document can nest addresses and an order list. This helps when those pieces are frequently read together. If the order list grows unboundedly, is updated independently, or is shared by multiple subsystems, **cross-document references or separate collections** may fit better than nesting everything in one document.

"Document" does not mean "unstructured": many document databases support indexes, *schema validation*, uniqueness rules, and various forms of transactions.

### 2.4. Wide-Column: Organized by Partition and Expected Queries

In many wide-column systems, the **partition key** determines which partition holds the data, while **clustering keys** organize data within the partition. Design typically starts from a known question: "Fetch the latest orders of a customer."

Query-driven thinking matters here: making a table convenient for one access pattern does not generally imply `JOIN` support or querying arbitrary columns like an RDBMS. The term *wide-column* is also **not synonymous** with a *columnar analytics database*; those are distinct architectural concepts.

### 2.5. Graph: Relationships as Direct Query Targets

The graph model represents users, products, or organizations as **nodes/vertices** and "bought," "follows," or "belongs to" as **edges**. It shines when multi-hop traversals such as "friends of friends," shortest paths, or network analysis are needed.

An RDBMS can still store edges in a relational table and query graphs with SQL, including recursive queries where supported. Choose a graph database when graph representation and frequent relationship traversals bring clear benefits.

### Other Labels Are Not Always Independent Models

**Time-series** databases optimize timestamped data; **search** engines optimize full-text search; **vector databases** optimize vector similarity search; **data warehouses** optimize analytical queries. These labels primarily describe **workloads, indexes, or architectures** and can overlap with relational, document, or other models. **Multi-model** systems can offer multiple data organizations and query styles within one product.

## 3. One Problem, Multiple Data Representations

Consider a simple sales system:

- Customer An (`C01`) has two orders: `O101` paid 500,000 VND and `O102` unpaid 200,000 VND.
- Customer Bình (`C02`) has order `O103` paid 300,000 VND.
- Customer Chi (`C03`) has no orders yet.
- The business needs to find paid orders per customer and compute total revenue.

Three illustrative query requirements:

1. **Q1:** Find An's paid orders.
2. **Q2:** Compute total paid amount for each customer, including those with no orders.
3. **Q3:** Ensure no order references a nonexistent customer.

Different models express and solve these requirements differently.

### 3.1. Relational Model and SQL

Using separate tables (illustrative syntax close to PostgreSQL):

```sql
CREATE TABLE customers (
    customer_id VARCHAR(16) PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id     VARCHAR(16) PRIMARY KEY,
    customer_id  VARCHAR(16) NOT NULL
                 REFERENCES customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(12) NOT NULL
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

INSERT INTO customers (customer_id, full_name)
VALUES ('C01', 'An'), ('C02', 'Bình'), ('C03', 'Chi');

INSERT INTO orders (order_id, customer_id, total_amount, status)
VALUES
    ('O101', 'C01', 500000, 'PAID'),
    ('O102', 'C01', 200000, 'NEW'),
    ('O103', 'C02', 300000, 'PAID');
```

To answer **Q1**, use `WHERE` combined with `JOIN`:

```sql
SELECT o.order_id, c.full_name, o.total_amount
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id = 'C01'
  AND o.status = 'PAID'
ORDER BY o.order_id;
```

Result: `O101 | An | 500000`.

To answer **Q2**, use `LEFT JOIN` and aggregation:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.total_amount), 0) AS paid_total
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| Customer | Paid Order Count | Paid Total |
|---|---:|---:|
| An | 1 | 500000 |
| Bình | 1 | 300000 |
| Chi | 0 | 0 |

`LEFT JOIN` preserves Chi. The `status = 'PAID'` condition sits in `ON` so customers with no paid orders are not dropped from the result. `COUNT(o.order_id)` counts orders with IDs, while `COALESCE` converts an empty `SUM` to 0.

For **Q3**, `FOREIGN KEY` lets the RDBMS reject orders pointing to a nonexistent customer. This constraint is enforced by the DBMS regardless of which interface writes the data. If a group of changes must commit together, use transactions via `BEGIN`/`COMMIT` (exact syntax varies by system).

### 3.2. Document Model: Reading Nested Data

Example of a customer document in JSON:

```json
{
  "_id": "C01",
  "fullName": "An",
  "orders": [
    { "orderId": "O101", "status": "PAID", "totalAmount": 500000 },
    { "orderId": "O102", "status": "NEW",  "totalAmount": 200000 }
  ]
}
```

If each customer is a document and orders are nested inside the `orders` array, An's info can be fetched in **one document read**. Example MongoDB syntax:

```javascript
db.customers.findOne(
  { _id: "C01" },
  { fullName: 1, orders: 1 }
);
```

To extract only paid orders and compute totals for **Q1/Q2**, an *aggregation pipeline* can be used; e.g., computing An's total:

```javascript
db.customers.aggregate([
  { $match: { _id: "C01" } },
  { $unwind: "$orders" },
  { $match: { "orders.status": "PAID" } },
  {
    $group: {
      _id: "$_id",
      paidOrderCount: { $sum: 1 },
      paidTotal: { $sum: "$orders.totalAmount" }
    }
  }
]);
```

Result for An: `{ _id: "C01", paidOrderCount: 1, paidTotal: 500000 }`.

**There is no rule saying "NoSQL cannot JOIN or aggregate."** MongoDB offers aggregation pipelines and `$lookup` to join collections when appropriate. Still, **embedding**, **referencing**, and `$lookup` carry different costs, limits, and behaviors; choose according to data size and access patterns.

For **Q3**, if orders are elements inside a customer document, nesting itself attaches those orders to their containing customer, yet the application still must protect other business rules, such as unique order IDs across documents. If orders are stored in a separate collection keyed by `customerId`, do not assume foreign keys work like relational tables: check the specific system's integrity mechanisms and control strategy.

**Trade-off:** an `orders` array growing very large or updated continuously can make nesting awkward. Separating order documents, indexing, and querying by `customerId` is usually a better fit in that case.

### 3.3. Key–Value: Lookup by Known Key

Example storing frequently read values in Redis:

```text
SET customer:C01:name "An"
SET order:O101:status "PAID"
SET order:O101:total "500000"

GET customer:C01:name
GET order:O101:status
```

Key-based operations are quite direct. However, the question **"What are all PAID orders of An?"** cannot be answered from these key–value pairs alone without auxiliary structures, suitable key conventions, product index/query features, or another store.

This example also does **not** enforce Q3: the three keys above create no relational constraint between customer and order. Some key–value systems support rich data structures and strong atomic operations, yet cross-entity integrity must be checked separately.

### 3.4. Wide-Column: Optimizing a Specific Query Pattern

If the problem is primarily **reading a customer's newest orders**, orders can be organized by partition key `customer_id`, with clustering keys `ordered_at` and `order_id`.

Illustrative CQL example on a Cassandra-family system:

```sql
CREATE TABLE orders_by_customer (
    customer_id  text,
    ordered_at   timestamp,
    order_id     uuid,
    status       text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), ordered_at, order_id)
) WITH CLUSTERING ORDER BY (ordered_at DESC, order_id ASC);
```

Queries can then target a partition:

```sql
SELECT order_id, ordered_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = 'C01';
```

This example uses `uuid` and timestamps to illustrate clustering keys; it is **not** a literal schema for directly inserting the three `O101`-style codes from the start. CQL resembles SQL in some statements, which does not mean it offers the same set of joins, aggregations, and transactions as an RDBMS. Table design in these systems prioritizes target queries and sometimes requires storing data in multiple shapes to serve multiple access patterns.

### 3.5. Graph: Querying by Links

Represent customers and orders as nodes connected by `PLACED` edges:

```mermaid
flowchart LR
    C1["Customer C01: An"] -->|"PLACED"| O1["Order O101: PAID"]
    C1 -->|"PLACED"| O2["Order O102: NEW"]
    C2["Customer C02: Bình"] -->|"PLACED"| O3["Order O103: PAID"]
    C3["Customer C03: Chi"]
```

Cypher example:

```cypher
MATCH (c:Customer {customerId: 'C01'})-[:PLACED]->(o:Order)
WHERE o.status = 'PAID'
RETURN c.customerId, o.orderId, o.totalAmount
ORDER BY o.orderId;
```

A single-hop relationship like this can be expressed with `JOIN` in SQL. Graph databases usually show clearer advantages when repeatedly traversing **multiple types and levels of links**, such as social network paths, fraud-ring detection, or service dependencies.

## 4. Query Capabilities Depend on Data Design

Query power cannot be judged solely by SQL/NoSQL labels. At least four factors must be distinguished:

1. **Can the language express the query?** SQL supports rich relational expressions; some document systems support joins and pipelines; graph systems have edge-traversal languages; key–value APIs may lean toward direct keys.
2. **Does the schema colocate data needed together?** Nested documents, normalized tables, or keyed partitions affect read counts, data transferred, and complexity.
3. **Are suitable indexes and execution plans present?** `JOIN` can be fast with the right indexes; reading a huge document can still be expensive if only a few fields are needed; queries off the partition key can be inefficient or restricted.
4. **Do results meet freshness and consistency requirements?** Analytical queries may tolerate slightly lagging data; money transfers or inventory holds generally cannot arbitrarily rely on stale data.

The table below serves as a **guide**, not a guarantee for every product:

| Need | Model / Tool Worth Considering | What to Verify |
|---|---|---|
| Multi-table queries, multi-dimensional reports | RDBMS, SQL-capable data warehouse | Indexes, join structure, capacity, query plans |
| Fast ID-based profile reads with nested data | Document or relational with JSON | Document size, field update frequency |
| Caches or key-accessed state | Key–value | TTL, durability, cache policy, stale-data handling |
| Very large event streams, read by entity/time | Wide-column, time-series, or event stores | Partition keys, load distribution, retention |
| Pathfinding across many relationship layers | Graph or capable relational solution | Traversal depth and style, cardinality, latency |
| Aggregating multiple data sources for analytics | SQL-capable analytics system and suitable connectors | Sync latency, scan cost, metric definitions |

One system can use **multiple technologies**: an RDBMS holds transactional data; key–value acts as cache; a search engine indexes search; a warehouse serves analytics. In that case, synchronization mechanisms, duplicate/drift handling, and cross-system permissions must be designed.

## 5. Schemas, Constraints, and Normalization: Differing in Control Style

A **schema** describes structure and rules of data. The relational model is typically built with table schemas and RDBMS-enforced constraints; document systems can accept flexible fields while still supporting document validation. "Schema-less" usually only means **not forcing every document to share the exact same field set at write time**, not that the application can ignore structure governance.

For order data, ask:

- Must order IDs be unique across the whole system or only per customer?
- Must total amount be non-negative?
- Is deleting a customer allowed while orders remain?
- How do order structures evolve from older versions to newer versions?
- Must reports run on live state or a slightly delayed replica?

An RDBMS often answers several of these using `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `FOREIGN KEY`. In the document model, schema validation, unique indexes, transactions, and application rules can be combined. In key-distributed models, conditional operations and conflict controls may be needed.

### Normalization and Denormalization Are Not "Right" vs. "Wrong"

**Normalization** reduces information duplication and limits update anomalies. For example, a customer's email should have one clear source of truth; copying the email into every order can make updating emails hard to keep consistent.

**Intentional denormalization** can reduce joins and read round trips. For example, an order can store the **shipping address at order placement time** to preserve history, even if the customer edits their profile address later. This is not necessarily bad duplication, because the two fields carry **different semantics**.

In NoSQL systems, denormalization is often a strategy to serve queries; in an RDBMS, summary tables, materialized views, or derived fields can also be used. What matters is defining the **authoritative source of truth**, update strategy, and acceptable lag.

## 6. Transactions, Concurrent Access, and Consistency

### 6.1. ACID Is Not Just for SQL

**ACID** describes transaction properties: **Atomicity** (all-or-nothing), **Consistency** (preserving defined consistency rules), **Isolation** (isolation according to the applied level), and **Durability** (persisting after commit).

Relational systems typically provide ACID transactions, and many NoSQL systems also have **transactions or atomic operations** within defined scopes, some supporting multi-document, multi-key, or multi-partition transactions. You must check **transaction scope**, isolation level, partial-failure behavior, and real limits of the product/version in use.

Do not assume that because a system supports "transactions," every distributed operation carries the same guarantees or cost as a local transaction.

### 6.2. Read/Write Consistency Differs from Constraint Consistency

The word **consistency** appears in multiple contexts:

- **Consistency in ACID:** transactions respect designed and enforced constraints.
- **Strong consistency / linearizability:** a model of how concurrent operations are observed as occurring atomically in an order consistent with real time.
- **Eventual consistency:** when new updates stop and the system operates normally under model assumptions, replicas eventually converge.

A system may allow configuring different consistency levels per operation type or deployment region. "NoSQL is always eventually consistent" is false; "SQL always reads the latest data from every replica" is also false.

### 6.3. How Should CAP Be Understood?

The **CAP theorem** addresses a trade-off in **distributed systems during a network partition** among:

- **Consistency (C):** in CAP's sense of strong consistency / linearizability.
- **Availability (A):** every request sent to a non-failing node receives a non-error response per the theorem's definition.
- **Partition tolerance (P):** the system can face scenarios where groups of nodes cannot exchange messages.

When a network partition truly occurs, a system cannot simultaneously guarantee both full **C** and full **A** under CAP's definitions. **CAP is not a scorecard saying SQL = CA, NoSQL = AP**; every real distributed system must cope with network failures and define its behavior. Outside partition events, designers also weigh latency, load, replication mechanisms, and other consistency models.

### 6.4. Concurrent Inventory Update Example

Suppose inventory has 1 item left and two users order simultaneously. If the application sequentially runs "read inventory → check → subtract 1" without concurrency control, both may read 1 and think the order succeeded.

In an RDBMS, one way to handle this is a conditional update inside a transaction:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 'P01'
  AND quantity >= 1;
```

The application must check **the number of rows actually updated** to decide whether the order succeeded. This SQL assumes an `inventory` table with `product_id` uniquely identifying products and a `quantity` column; it is a standalone example unrelated to the customer/order tables in Section 3.

In another system, the solution might be a **conditional write**, **compare-and-set**, transaction, or suitable locking mechanism. The crux is guaranteeing the business invariant under concurrency, not the SQL/NoSQL label.

## 7. Scalability and Performance: No Absolute Winner

Several popular claims must be treated as hypotheses to verify:

| Claim | More Accurate Assessment |
|---|---|
| "SQL cannot scale horizontally." | Distributed RDBMSs, sharding mechanisms, and multi-node managed relational services exist. Ease and limits depend on the system. |
| "NoSQL is always faster than SQL." | Latency and throughput depend on queries, indexes, data, partitioning, load, caches, and consistency guarantees. |
| "No JOIN means definitely fast." | Denormalization can cut reads yet increase update cost, storage, and drift risk; oversized documents can also slow things down. |
| "More replicas make writes faster." | Replicas can boost read capacity and availability, while writes may pay sync costs; this depends on configuration. |
| "Adding indexes has no side effects." | Indexes cost space, maintenance overhead, and can slow down writes. |
| "Big data automatically means NoSQL." | Volume is only one factor; query patterns, structure, transactions, cost, and ops team also matter. |

For distributed systems, also monitor **partition skew (hot partitions)**, key distribution, replica sync, recovery capability, and cross-region data transfer costs. A design can be blazing fast on a small test sample yet perform poorly when one customer generates millions of records.

## 8. Choosing SQL, NoSQL, or Both: Decision Process

You do not need to start with product names. Describe verifiable requirements:

1. **Entities and relationships:** What objects exist? One-to-many, many-to-many, or multi-hop traversal?
2. **Critical queries:** Which queries carry most of the load? Ad-hoc aggregations, ID lookups, time ranges, or pathfinding?
3. **Data rules:** What levels of uniqueness, valid references, multi-entity atomic commits, and concurrent write control are required?
4. **Load and distribution:** Read/write rates, data size, geographic regions, latency targets, and expected growth?
5. **Operations:** Backup/recovery, monitoring, security, schema migration, staffing cost, and team expertise?
6. **Prove by testing:** Build realistic sample data and indexes; measure key queries, write load, node failures, recovery, and total cost.

Illustrative directional choices:

| Problem | Reasonable Starting Point to Evaluate | Reason |
|---|---|---|
| Payments, ledgers, tightly constrained orders | RDBMS with well-defined transactions and constraints | Needs correctness of state changes and relational queries |
| User profiles with nested structures evolving per feature | Document or RDBMS with JSON columns | Profile-centric access; weigh schema and updates |
| Catalog caches, short-lived session tokens | Key–value | Keyed reads and expiration policies are central |
| Very high-volume events by device and time | Time-series or wide-column | Access patterns are usually known upfront and time-oriented |
| Link networks across accounts, multi-hop paths | Graph or capable relational solution | Relationships and traversals are central |

**Hybrid technology** makes sense when each system solves a clear slice. Yet each added system brings extra duties for syncing, error handling, permissions, and operations. Add a second system only when measurable benefits exceed integration costs.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| **"SQL is a database; NoSQL is a rival language."** | SQL is a language; NoSQL is a group of management systems/models outside traditional relational tables. |
| **"NoSQL means you cannot use SQL."** | Some NoSQL systems support SQL or SQL-like syntax; SQL can also query non-relational sources via integration layers. |
| **"NoSQL has no schema."** | Structure can be flexible while still needing data contracts, validation, and change management. |
| **"NoSQL has no ACID transactions."** | Many systems offer atomic operations or transactions; inspect actual scope and guarantees. |
| **"SQL always guarantees valid business data."** | Constraints and transactions only enforce modeled rules; business-logic bugs can still occur. |
| **"NoSQL does not support JOIN, filtering, or aggregation."** | Capabilities vary by system; document and graph systems can offer powerful joining, filtering, and aggregation. |
| **"RDBMS only has fixed tables and cannot hold JSON."** | Many modern RDBMSs support JSON types and querying/indexing inside JSON. |
| **"SQL = consistent, NoSQL = available."** | Consistency settings, transactions, and failure behavior depend on architecture, not simple labels. |
| **"Only NoSQL systems can run distributed."** | Distributed RDBMSs exist; both groups include single-node and multi-node architectures. |
| **"NoSQL is always better for Big Data."** | Consider access traits and the analytical ecosystem, not data size alone. |

## 10. Design Thinking Practice

### Exercise 1. Classify by Need

Pick **one model to evaluate first** and explain why:

- A system needs to read device profiles by `device_id`, each containing configuration info that varies by device type.
- A system needs revenue reports by customer, item, region, and accounting period while ensuring valid reference keys.
- A system needs shortest paths between accounts connected by money transfers.
- A system needs to look up session state by token with a short expiration window.

**Hint:** consider document, relational/SQL, graph, and key–value respectively. These are starting points for evaluation; other solutions can also work if designed well.

### Exercise 2. Distinguish "Queryable" from "Efficiently Queryable"

A collection stores customer documents with tens of thousands of orders embedded in each document. The application only needs the **20 most recent orders**. State two risks of this storage layout and propose an alternative structure.

**Hint:** documents may grow too large or require transferring/writing lots of data; orders can be split into a separate collection, indexed by `customerId` and timestamp, and paginated appropriately. Measure reads, writes, and document size limits.

### Exercise 3. Reading Consistency Requirements

A coupon system allows a maximum of 100 redemptions with many concurrent users. Which transaction, conditional update, or atomic mechanism of a DBMS should enforce the limit? Why is reading the counter first and then writing back insufficient?

**Hint:** the core issue is not "SQL vs. NoSQL" but ensuring counter increment and limit check happen atomically under contention, while handling retries and connection errors.

### Exercise 4. Evaluating Statements

Which statement below is acceptable without correction?

A. Every NoSQL system has no schema.

B. Every SQL system stores data on a single server.

C. Query language, data model, and distributed architecture are distinct aspects that must be evaluated together.

D. Adding more replicas always decreases write latency.

**Answer:** **C**. A, B, and D are inaccurate absolute claims.

## 11. Key Takeaways

- **SQL is a language**, whereas **NoSQL is a family of management systems/models**; the two labels are not conceptually symmetric.
- **Relational, document, key–value, wide-column, and graph models** differ mainly in how data is represented and which access patterns are optimized.
- **Query capability cannot be deduced from the SQL/NoSQL label alone**: inspect joins, aggregations, indexes, partition keys, time-range queries, distribution, and data freshness.
- **Schema, constraints, ACID, consistency levels, and scalability** are properties that must be verified for the specific DBMS, version, and configuration.
- Choose technology from **business rules and real queries**, then test with data, load, and failure conditions close to the target environment.
