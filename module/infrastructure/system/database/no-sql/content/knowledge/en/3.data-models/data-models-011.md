# Boundaries Between NoSQL, NewSQL, Distributed SQL, and Multi-Model Systems

When a system must handle large data volume or traffic, many engineering teams ask: “Should we use NoSQL, NewSQL, distributed SQL, or a multi-model database?” These four labels easily feel like four mutually exclusive database categories. In reality, they describe **different dimensions**: data model, query interface, distributed architecture, transactional guarantees, and how many models one system supports.

A single database can use SQL while distributing data across many machines; a NoSQL system can provide ACID transactions; a multi-model product can support documents and graphs without necessarily sharing identical transactional guarantees across every model. Therefore, picking technology by label is far less reliable than verifying **what the system stores, how it is queried, and what guarantees it must uphold**.

This article puts all four concepts on a single coordinate map, highlights overlapping regions, explains distinctions that shape real-world design, and walks through making a decision from a concrete business problem.

## 1. Four Labels That Do Not Sit on the Same Classification Axis

First, separate the questions that are routinely conflated:

| Axis | Question to answer | Example choices |
|---|---|---|
| **Data model** | How are data and relationships represented? | Relational tables, documents, key-value, wide-column, graph |
| **Language and API** | How does the application query, write, and aggregate? | SQL, key-value API, document queries, CQL, graph query language |
| **Data distribution** | Does data sit on one node or span multiple nodes? | Single node; replication; sharding; distributed storage |
| **Transactions and consistency** | Which operations are atomic, and at what consistency level are reads served? | Single-record/document transaction, multi-record transaction, snapshot, strong/eventual consistency per mechanism |
| **Number of supported models** | Does one DBMS directly support multiple modeling and query styles? | Single-model focus; document + graph; multiple APIs/models |

From this we can understand:

- **NoSQL** generally refers to a group of databases not centered on the traditional relational model and SQL. This group spans multiple families with vastly different characteristics.
- **NewSQL** is a broad term without a single standardized boundary, typically used for systems targeting modern architectural scalability while preserving SQL and strong transactional guarantees for OLTP workloads.
- **Distributed SQL** typically refers to relational databases exposing a SQL interface while organizing storage, execution, replication, or transactions across multiple nodes as one unified logical system.
- **Multi-model database** emphasizes directly serving multiple data models within a single DBMS or platform.

Key point: **NewSQL and distributed SQL overlap heavily; multi-model is an orthogonal trait that can overlap other labels; NoSQL is a collection of multiple models**, not a single protocol or single consistency level.

### A Conceptual Map

~~~mermaid
flowchart TD
    A["Choosing a database"] --> B["Data model and queries"]
    A --> C["Transactions, consistency"]
    A --> D["Deployment and distribution architecture"]
    A --> E["Single vs. multiple models"]
    B --> F["Relational + SQL"]
    B --> G["Document, key-value, wide-column, graph"]
    F --> H["Traditional SQL / Distributed SQL"]
    G --> I["NoSQL families"]
    C --> J["ACID scope, isolation levels, read/write semantics"]
    D --> K["Partitioning, replication, consensus, locality"]
    E --> L["Multi-model if multiple models are genuinely supported"]
    H -. "Some distributed SQL systems are called" .-> M["NewSQL"]
~~~

This diagram is not an exclusive taxonomy tree. For example, a product storing documents and graphs while distributing across nodes can still belong to NoSQL and be described as multi-model. A distributed SQL product may be called NewSQL, yet not every product carrying the NewSQL label shares the same architecture.

## 2. “SQL” Is a Language; “Relational” Is a Model

To understand the boundaries, first separate **SQL** from the **relational model**.

In the relational model, data is represented as relations (typically implemented as tables); each row represents a record, and attributes are governed by a schema. Primary keys, foreign keys, unique constraints, and transactions express business invariants. SQL is the language commonly used to declare, query, and update relational data.

For example, a sales system might use:

~~~sql
CREATE TABLE customers (
    id          VARCHAR(36) PRIMARY KEY,
    full_name   VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id           VARCHAR(36) PRIMARY KEY,
    customer_id  VARCHAR(36) NOT NULL REFERENCES customers(id),
    status       VARCHAR(20) NOT NULL,
    created_at   TIMESTAMP NOT NULL
);

CREATE TABLE order_items (
    order_id     VARCHAR(36) NOT NULL REFERENCES orders(id),
    line_no      INTEGER NOT NULL,
    sku          VARCHAR(100) NOT NULL,
    quantity     INTEGER NOT NULL,
    unit_price   DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no)
);
~~~

When fetching an order and its line items, the application can write:

~~~sql
SELECT o.id, o.created_at, i.sku, i.quantity, i.unit_price
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
WHERE o.customer_id = 'c7'
  AND o.status = 'PAID'
ORDER BY o.created_at DESC, o.id DESC, i.line_no ASC;
~~~

**JOIN** is an operation across relations. It does not inherently make a database “slow,” nor does it imply single-machine execution. Its cost depends on indexes, data placement, cardinality, execution plans, and whether related rows reside close together in a distributed system.

Likewise, a database supporting SQL-like statements is not necessarily a relational database in the same sense. Some NoSQL systems offer `SELECT` syntax or a SQL-like language whose constraints, JOINs, transactions, indexes, and partitioning differ substantially from PostgreSQL or MySQL. **Syntax is the surface interface; data model and execution guarantees are the deeper contract.**

## 3. NoSQL: A Family of Architectures, Not a Declaration of “No SQL”

The term **NoSQL** is often interpreted broadly as *Not Only SQL*. Remember that NoSQL is not a single engine or standard; it is a collection of approaches optimizing different data shapes and query styles.

| NoSQL family | Primary modeling unit | Typically efficient access patterns | Key design questions |
|---|---|---|---|
| **Key-value** | Key → value | Fast lookup by known key, cache, sessions | What is the key, how does TTL work, are off-key queries needed? |
| **Document** | Document with fields and nested structures | Read/write by aggregate, filter on indexed fields | Embed or reference; how large do documents grow; which indexes serve access patterns? |
| **Wide-column** | Row/partition, system-designed column sets | Access by partition key, ordered range reads | Does the partition key balance load and cover queries? |
| **Graph** | Vertices, edges, properties, and paths | Multi-hop relationship traversals, path finding, connectivity analysis | Which relationships must queries traverse, and how deep? |

These are typical families, not an exhaustive list. Modern ecosystems also include search engines, time-series stores, vector databases, and hybrid architectures. Classifications vary across literature, products, and specific workloads.

### Document Example: Storing Line-Item Snapshots Inside an Order

For an order with a reasonably bounded number of items, a document can hold line items co-read together:

~~~javascript
{
  _id: "o104",
  customerId: "c7",
  status: "PAID",
  createdAt: ISODate("2026-11-14T08:00:00Z"),
  currency: "VND",
  items: [
    { sku: "BOOK", title: "Notebook", quantity: 2, unitPrice: 50000 },
    { sku: "PEN", title: "Pen", quantity: 1, unitPrice: 20000 }
  ],
  orderTotal: 120000
}
~~~

Illustrative MongoDB query:

~~~javascript
db.orders.find(
  { customerId: "c7", status: "PAID" },
  { _id: 1, createdAt: 1, orderTotal: 1, currency: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(10);
~~~

Here, the application centers on reading an entire order as one aggregate. Embedding snapshots of product prices and titles inside line items preserves transaction history even when the catalog changes. However, if a single order held millions of lines or frequently had individual lines updated concurrently by independent processes, document boundaries would need to be reconsidered.

### NoSQL Can Support ACID

Do not treat “NoSQL does not support transactions” as a rule. Some systems guarantee single-key/single-document atomicity; others support multi-document or multi-item transactions; scope, isolation levels, limits, and costs vary by product and configuration.

For example, MongoDB provides atomicity when updating a single document and offers multi-document transactions in supported configurations. DynamoDB offers conditional operations and transactional APIs; Redis has atomic mechanisms and transactions under its own semantics. Always read the exact contract for **transaction scope, isolation level, retryability, and failure outcomes**, rather than guessing from the NoSQL label.

NoSQL also does not mean “unstructured” data. Documents typically have an application schema, required fields, versioning rules, validators, and indexes. Without defining these, flexibility can quickly turn into unmanageable data drift.

## 4. NewSQL: Preserving Relational Transactional Strengths in Modern Architectures

**NewSQL** emerged to describe systems aiming at three goals:

1. Using SQL and familiar relational data modeling.
2. Providing transactional guarantees for OLTP (online transaction processing) workloads.
3. Scaling and operating on modern infrastructure, typically with distributed or scale-out capabilities.

However, **NewSQL is not a technical standard defining exact APIs, isolation levels, or implementation mechanics**. The name describes a set of architectural goals and can be used differently across academic literature and vendor documentation.

More important than the label are concrete questions:

- Across which keys, tables, or partitions does the DBMS support ACID transactions?
- When writing across multiple nodes, how are atomic commits and failures handled?
- How is read/write consistency guaranteed across geographic regions?
- When adding nodes, what actually scales out: storage, reads, writes, or all of them?
- What limitations exist in SQL dialect, foreign keys, constraints, indexes, and query features?
- Must the application manually manage partitions and specify shards per transaction?

A product labeled NewSQL is not automatically faster than every traditional SQL system. For a small application, a single server or primary-replica cluster can be simpler, faster, and easier to operate. Scale-out pays off when workload, resilience targets, or geographic distribution genuinely demand it.

## 5. Distributed SQL: SQL Layered Over a Distributed Data Engine

**Distributed SQL** in the sense commonly used for transactional workloads is a relational DBMS exposing a SQL interface while distributing data and execution across multiple nodes. The application interacts with one logical database; underneath, the system partitions data, replicates, and coordinates queries and transactions.

A conceptual architecture:

~~~mermaid
flowchart TD
    A["Application: SQL, transactions"] --> B["Query / transaction coordinator"]
    B --> P1["Partition A: customers"]
    B --> P2["Partition B: orders"]
    B --> P3["Partition C: inventory"]
    P1 --- R1["Replica / consensus group A"]
    P2 --- R2["Replica / consensus group B"]
    P3 --- R3["Replica / consensus group C"]
~~~

This diagram illustrates components, not every engine. Some systems partition by range, others by hash; some decouple compute and storage; others coordinate transactions or replicas in different ways.

### One SQL Statement Can Become Cross-Node Work

Suppose a system must place an order for a product with exactly one unit left in stock. In a relational database, the transaction flow can be written in PostgreSQL-style SQL:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42'
  AND available > 0
RETURNING available;

-- Continue only if UPDATE affected exactly one row.
-- Otherwise, ROLLBACK and report out of stock.

INSERT INTO orders (id, customer_id, status, created_at)
VALUES ('order-901', 'c7', 'CREATED', CURRENT_TIMESTAMP);

COMMIT;
~~~

This example assumes **inventory** and **orders** schemas already exist, and **id** plus idempotency keys are protected by appropriate constraints. **RETURNING** is PostgreSQL-style syntax; supported dialects and behaviors vary across SQL databases.

In a distributed SQL system, the **inventory** and **orders** rows may live on different partitions. To keep the transaction atomic, the system must coordinate writes, resolve contention, and finalize commit under its consensus/transaction protocol. Cross-node steps, replication, and consensus can add latency compared to a purely local single-node update.

Thus, **preserving SQL and transactional semantics does not make distribution overhead disappear**. A simple application-level statement can still trigger multiple network round trips, reads, or writes across nodes.

### How Does Distributed SQL Differ from “Having Replicas” or “Manual SQL Sharding”?

A traditional SQL database can be deployed with primary-replica failover or manual sharding. That makes the **deployment distributed**, yet does not automatically mean a single database engine consistently coordinates transactions and JOINs across shards as one logical system.

| Deployment style | What the application may have to manage |
|---|---|
| Single-node SQL | Transaction control, index tuning, backups, and handling single-node bottlenecks |
| SQL with read replicas | Choosing where to read; handling replication lag and staleness |
| Manually sharded SQL | Routing by shard key; handling cross-shard transactions/joins |
| Distributed SQL with cross-partition transactions | Less application routing logic in some designs; still must understand locality, hotspots, consistency, and transaction cost |

Some platforms or middleware sit in between these cases. Always verify actual capabilities rather than applying labels from an infrastructure diagram alone.

### Distributed SQL Is Not Every Distributed SQL Query Engine

Analytical engines can run SQL over distributed data—such as query engines scanning large files or analytical data warehouses. They **may not provide the same OLTP transactional semantics, concurrency control, and constraints** as a transactional distributed SQL database.

Two systems both execute `SELECT` across many machines yet serve different goals:

- **Transactional Distributed SQL (OLTP):** online transactional reads/writes, inventory updates, money transfers, many small concurrent requests.
- **Distributed Analytical SQL:** scanning vast record sets, aggregations, reporting, and big-data analytics.

In technical discussions, tie the phrase “distributed SQL” to workload and transactional guarantees to avoid confusion.

## 6. Boundaries Between NewSQL and Distributed SQL

The two concepts overlap heavily, yet differ in emphasis:

| Perspective | NewSQL | Distributed SQL |
|---|---|---|
| Term focus | Goal of combining SQL, relational transactions, and modern scalability | Architecture of a SQL database operating across multiple nodes |
| Definitional nature | Relatively broad product/architecture category label | More explicit description of a distributed SQL system |
| SQL | Usually a core trait | The core interface |
| Transactions | Often emphasizes ACID for OLTP | ACID scope and isolation levels must be checked per engine/config |
| Scale-out | Typically a goal | Typically a key design capability |
| Relationship between labels | Many distributed SQL systems are grouped under NewSQL | Not everything labeled NewSQL shares one architecture |

Well-known product examples often cited in the distributed SQL / NewSQL space include **CockroachDB, Google Spanner, YugabyteDB, and TiDB**. They differ in architecture, SQL compatibility, transaction mechanics, deployment options, and specific guarantees. This list is purely conceptual orientation; it does not mean these systems are interchangeable or that an application can switch simply by swapping a JDBC URL.

Never argue that “NewSQL is always more strongly consistent than NoSQL” or “distributed SQL is always ACID for every operation.” Every claim must specify **operation type, replication configuration, isolation level, read routing, and failure modes**.

## 7. Multi-Model Systems: Multiple Views and Queries in One Platform

A **multi-model database** enables one DBMS to directly support multiple data models or query styles, such as documents, graphs, key-value, and other structures. The idea is that different parts of a business domain can be modeled naturally in their best-suited representations within one platform.

Example in a commerce platform:

- **Profiles and catalogs** have flexible fields, fitting documents well.
- **Follow, referral, and interest relationships** can be represented as graph vertices and edges.
- **Session lookups by ID** have access patterns close to key-value.

If a system genuinely supports documents and graphs as native models, it can allow querying product data and user relationships inside one database product instead of maintaining two separate stores and manually syncing data.

~~~text
                   A multi-model platform
             +----------------------------------+
             | Document: products, profiles      |
             | Graph: users - follows -> users   |
             | Graph: users - likes   -> products|
             | Per-model API / query interface   |
             +----------------------------------+
                            |
                            v
                 Combined business queries
~~~

Products such as **ArangoDB** or **OrientDB** frequently appear in discussions of multi-model databases. Some cloud platforms exposing multiple APIs or data-access modes also use “multi-model” messaging. Verify in detail whether those APIs inspect the exact same dataset, share transactions/indexes, or run as independent models or underlying stores.

### What Makes Multi-Model Support Meaningful?

A product with a JSON column, key-value API, or full-text search feature is not necessarily “multi-model” in the same sense as a database with native graphs and direct edge traversal. There is no single universal cutoff. Instead of debating labels, ask:

1. **Are the data models first-class?** Does it directly represent edges/vertices, documents, key-value pairs, or merely store everything as opaque blobs?
2. **Are dedicated languages/operators provided?** Are graph path traversals, document field access, and aggregations supported as core capabilities?
3. **How do indexes and optimizers behave?** Does each model have appropriate indexes, or is one model “emulated” at high cost?
4. **Do models share transactions?** Can a document update and a graph edge commit atomically? What are the scope and isolation level?
5. **How do operations and scaling behave?** Can resources be tuned per model, or does one workload starve others?
6. **Must data be duplicated?** Does sharing one platform truly eliminate syncing, or merely place multiple APIs over separate stores?

**A multi-model system is not automatically distributed SQL; a distributed SQL system is not automatically multi-model.** The “multiple models” property is independent of SQL protocol, distributed architecture, or transactional guarantees.

## 8. Comparing the Four Groups by Verifiable Capabilities

You cannot score any category as universally “fast,” “easy to scale,” or “consistent,” because each group contains diverse products and deployment modes. The table below highlights what to focus on during evaluation:

| Criterion | NoSQL systems | NewSQL | Distributed SQL | Multi-model |
|---|---|---|---|---|
| **Primary model** | Key-value, document, wide-column, graph… | Usually relational | Relational | Multiple models in one platform |
| **Query interface** | Family-specific APIs and languages; may offer SQL-like syntax | SQL, varying dialects | SQL, varying dialects | One or multiple APIs/languages |
| **Schema** | Flexible or strict depending on engine | Usually declared relations/constraints | Usually declared relations/constraints | Per model |
| **JOINs and relationships** | Engine-dependent; many optimize key/document access | Usually supports relational queries | Usually supports relational JOINs, cost depends on placement | Model-dependent: relational JOIN, graph traversal, or document query |
| **ACID and isolation** | Depends on engine, operation, and scope | Typically a primary goal | Must verify isolation levels and transaction scope | Must verify both within and across models |
| **Partitioning / replication** | Usually central to design; some engines target single-node | Architecture-dependent | Foundational component | Product-dependent |
| **Strength when well-matched** | Specialized models and access patterns | OLTP workloads needing SQL and horizontal scale | SQL/transactions across multi-node clusters | Needing multiple interconnected data representations |
| **Risk when misapplied** | Missing required query paths or constraints | Paying distributed/operational overhead prematurely | Cross-partition latency, hot keys, distributed overhead | One engine may not optimize all models; cross-model transaction/index limits |

Common examples for orientation:

| Common name | Typical space | Boundary notes |
|---|---|---|
| PostgreSQL, MySQL | Relational SQL | Offer multiple HA/replica setups; multi-node deployment alone does not change the data model |
| MongoDB | NoSQL document | Supports field queries, indexes, and transactions within documented boundaries |
| Redis | Key-value / data-structure store | Provides TTL and rich structures; do not assume relational semantics |
| Cassandra | NoSQL wide-column | Designs tables around partitions and access paths; CQL uses SQL-like syntax |
| Neo4j | NoSQL graph | Focuses on vertices/edges and graph traversals |
| CockroachDB, YugabyteDB, TiDB, Spanner | Distributed SQL / often grouped as NewSQL | Differ in SQL dialect, transactions, deployment, and features |
| ArangoDB, OrientDB | Often grouped as multi-model | Evaluate actual models and query/transaction semantics |

Product names serve as conceptual examples, not feature certifications for any specific release. In real deployment decisions, verify capabilities against the exact target version and configuration.

## 9. CAP, ACID, and Consistency: Three Different Layers of Questions

A common oversimplification claims:

> “SQL picks consistency, NoSQL picks availability; NewSQL gets all three.”

This statement is inaccurate.

**ACID** describes transactional properties: atomicity, consistency with respect to enforced invariants, isolation, and durability. The **C** in ACID concerns keeping declared constraints and application invariants intact across a transaction; it is not the same concept as **consistency in CAP**.

**CAP** addresses limits of a distributed system during a **network partition**. Under strong linearizable consistency, if nodes cannot communicate, the system cannot simultaneously accept and complete every operation on both sides as if no partition existed. Whether the system returns errors, blocks, serves stale reads, or accepts writes depends on design and configuration.

**Read/write consistency models** are concrete contracts: is a user reading immediately after writing guaranteed to see the new value? Can regions read lagging replicas? Does a transaction cover one key, one document, one partition, or multiple partitions? A single system may offer multiple options for different operations.

Separate these during design:

| Question | Which layer? |
|---|---|
| Must decrementing stock and creating an order succeed or fail together? | Atomicity and transactions |
| Do two concurrent reservations see valid state and avoid overselling? | Isolation, concurrency control, business invariants |
| Can reading from a replica after writing to a leader see stale data? | Replication and read consistency |
| When two regions lose connectivity, does the system accept writes in both? | Partition tolerance, availability, conflict handling |
| Under normal operation, how long does a global query take? | Latency, locality, network, commit protocol |

There is no single right answer for every feature. A catalog view may tolerate data lagging by a few seconds; charging payment or allocating the final seat demands stronger guarantees. Combining consistency levels per feature is a design decision, not a contradiction.

## 10. Order Placement Problem: Same Domain, Different Design Directions

Consider a system with four requirements:

1. Customers order a product; the system must never oversell inventory.
2. Customers view their newest paid orders and individual order details.
3. Tens of millions of product-view events arrive daily for analytics.
4. Products display recommendations based on “who follows whom and which items they mutually like.”

### Option A — Relational SQL for the Transactional Core

Choose tables **inventory**, **orders**, **order_items**, and **payments**, using constraints and transactions to uphold critical invariants. Customer order views use indexes on `customer_id`, `status`, and `created_at`.

Strengths when well-matched: relational modeling and transactions make invariants explicit and cleanly link orders, inventory, and payments. Watch out for contention on very “hot” SKUs—avoid treating transactions as magic immunity against load limits.

If throughput and deployment footprint remain moderate, traditional SQL may suffice. When distributed writes or multi-node fault tolerance are genuinely needed, evaluating distributed SQL is well-grounded—justified by measured load and recovery targets, not the “modern” label.

### Option B — Document NoSQL for Aggregate-Oriented Queries

Orders are stored as documents containing snapshots of line items. This is natural when most reads fetch a single order's details or list orders by `customerId`.

If **inventory** and **orders** are separate documents, updating inventory and then inserting an order **does not automatically form an atomic multi-document transaction**. You must choose engine-supported transactions, redesign aggregate boundaries, or implement a reservation/hold protocol with idempotency and reconciliation. Define how concurrent updates to the same SKU behave, how retries work, and how to verify whether an order committed after a connection drop.

Example conditional inventory decrement in MongoDB:

~~~javascript
const result = db.inventory.updateOne(
  { _id: "SKU-42", available: { $gt: 0 } },
  { $inc: { available: -1 } }
);

// result.modifiedCount === 1: decremented one unit.
// result.modifiedCount === 0: no matching record to decrement.
~~~

This operation is atomic on **one inventory document**, yet has not created the corresponding order. Protecting order creation as well requires an appropriate transaction or compensating workflow. Adding idempotency keys detects duplicate retried requests; a single-document condition alone does not solve all network and order-creation failure cases.

### Option C — Wide-Column or Event Store for Clickstreams

With tens of millions of events per day, the primary workload may be appending and fetching events by tenant + time window. Partitioning by tenant and time bucket fits many wide-column systems or time-organized event stores.

Analyze load skew, partition counts, retention, TTL, and actual queries. Do not invoke “big data” as an automatic reason to pick NoSQL: a columnar analytical store or object-storage pipeline can also be the right fit depending on latency and query purpose.

### Option D — Graph for Multi-Hop Relationships

Recommendations like “what do your friends like?” may traverse multiple edges: **User → FOLLOWS → User → LIKES → Product**. With variable-depth paths and relationship traversals, a dedicated graph model expresses the problem more directly.

Graph query pseudocode:

~~~text
MATCH (viewer:User {id: "c7"})-[:FOLLOWS]->(friend:User)
      -[:LIKES]->(product:Product)
RETURN product, count(DISTINCT friend) AS likedByFriends
ORDER BY likedByFriends DESC
LIMIT 10
~~~

This is illustrative Cypher-style syntax, not a query guaranteed to run unchanged across all multi-model or graph databases. Real applications must enforce privacy filters, depth caps, and traversal limits, and prevent recommendation views from retaining unauthorized data.

### Should Everything Live in One Database?

Three valid directions exist depending on requirements:

- **One relational SQL system**: keeps operations simple, leveraging tables, indexes, and extensions if scale and complexity allow.
- **One multi-model system**: uses document + graph directly if features, performance, and transactions satisfy both access patterns.
- **Polyglot persistence**: SQL / distributed SQL for transactions, an event store for analytics, and a graph for recommendations. In return, you must handle syncing, defining the source of truth, and cross-system error recovery.

No option wins by technology name alone. Estimate total cost of ownership, operations, team skills, and verify error-handling workflows.

## 11. How Does Multi-Model Differ from “Polyglot Persistence”?

These two approaches are often discussed together, yet carry different operational boundaries.

**Multi-model**: multiple models are supported inside one DBMS or platform. Depending on the product, this can reduce the number of systems to administer and sync pipelines to build. Still, sharing a platform does not guarantee every model shares identical transaction scope, scaling, or performance.

**Polyglot persistence**: an application uses multiple databases, each tuned to a specific workload; for instance, PostgreSQL for orders, a document store for catalog, and a graph database for recommendations. This lets each model pick an optimal engine while introducing **data replication and cross-system consistency** challenges.

For example, an order is written in SQL and an **OrderPaid** event is sent to an analytics system. If the order transaction commits yet publishing the event fails, dashboards miss revenue. A common pattern is the **transactional outbox**: write the order and an outbox record inside the same transaction, then have a worker publish the event. Consumers must be idempotent to tolerate duplicate deliveries.

~~~mermaid
flowchart LR
    A["SQL transaction: order + outbox"] --> B["Outbox relay"]
    B --> C["Event stream"]
    C --> D["Analytics / search / graph projection"]
    D --> E["Monitor lag, retries, and reconciliation"]
~~~

An outbox solves “business commit succeeded without an event record to publish” when implemented properly; it does not magically create an ACID transaction across all target databases. Derived data can lag and requires reconciliation, replay, versioning, and event-ordering strategies.

A multi-model database can reduce internal syncing, yet if the application still integrates search indexes, caches, data lakes, or external services, these cross-system problems still apply.

## 12. Selecting Technology via Business Tests and Execution Cost

Instead of asking “NoSQL or SQL?”, answer six groups of questions in sequence:

### Step 1 — Write Down Mandatory Invariants

Examples:

- One seat must never be sold to two people.
- Collected payment must match confirmed line-item totals.
- Users may only view orders they are authorized to access.
- Product-view events may arrive late or be retried, yet must not be double-counted in aggregations.

Explicitly specify **transaction scope**: single document, multiple rows, multiple partitions, multiple regions, or multiple systems. This is key input for evaluating transactional APIs.

### Step 2 — List Access Patterns, Not Just Entities

| Query | Input | Output | Requirement |
|---|---|---|---|
| Read orders | customerId, status, cursor | 10 newest orders | Stable pagination, measured p95 target |
| Place order | sku, userId, requestId | Success/failure result | No oversell, safe retries |
| Fetch events | tenant, time range | Event timeline | High volume, bounded retention |
| Relationship recommendations | userId, traversal depth | Product list | Cost-bounded graph query |

From access patterns, trace the real read path: how many partitions, documents/rows, JOINs or traversals, and whether matching filters/indexes exist.

### Step 3 — Measure Load and Distribution

Gather numbers on QPS, read/write ratio, record size, growth rate, p95/p99 latency, tenant counts, hot keys, retention volume, and peak bursts. Deciding whether to distribute and how to shard usually depends more on **distribution skew** than raw byte totals.

For example, 1 TB of data with all requests hammering one SKU creates a totally different contention problem from 1 TB spread evenly across a million customers. Adding nodes does not automatically fix a hot key if every operation contends on the same logical resource.

### Step 4 — Specify Consistency and Acceptable Latency

A catalog API may read lagging replicas within business limits. A booking confirmation API must never return success when commit status is ambiguous. For multi-region deployments, state who may write, in which region, and whether writes continue during network splits.

Evaluate the contract beyond “strong/eventual,” including:

- Is read-your-writes guaranteed on user read paths?
- Are cross-partition transactions supported, and at what isolation level?
- When a client times out after `COMMIT`, how do you verify whether the transaction succeeded?
- Can retries create duplicate records or double-decrement stock?
- If a region loses connectivity, does the application fail, wait, or fail over?

### Step 5 — Compare Logical Complexity and Operational Cost

**Logical cost** covers complexity of schemas, queries, transactions, data syncing, and error handling.

**Operational cost** covers infrastructure, replication, backup/restore, observability, security, upgrades, indexes, compaction, storage growth, and team expertise. A feature-rich single system can reduce the count of deployed products while increasing reliance on proprietary behaviors and making per-workload tuning harder.

### Step 6 — Benchmark Against Realistic Scenarios

A database evaluation benchmark should verify:

1. **Data correctness**: transactions and constraints behave as expected under concurrent access.
2. **Correct query paths**: query plans use indexes and partitions as designed.
3. **Representative load**: includes hot keys, large records, skewed distributions, peak hours, and projected growth.
4. **Realistic failures**: node loss, network partitions, post-timeout retries, and backup restores.
5. **Operational overhead**: complex admin steps, backup/restore duration, skill requirements, and service limits.

Only results from realistic workloads justify declaring one system a better fit. Generic vendor benchmarks cannot substitute for testing your own queries, schemas, consistency needs, and configuration.

## 13. Common False Conclusions

| Common claim | More accurate understanding |
|---|---|
| “NoSQL always means eventual consistency.” | Check the system, operation, read/write settings, and scope. Many NoSQL systems offer tunable consistency or transactions. |
| “NoSQL cannot do JOINs or transactions.” | Several systems provide relational-style lookups and transactions; evaluate real capabilities and cost. |
| “NewSQL is just NoSQL with SQL syntax.” | NewSQL targets relational SQL and OLTP transactional workloads; it is not defined by syntax alone. |
| “Distributed SQL makes every JOIN faster.” | Cross-partition JOINs carry network transfer, intermediate state, and coordination costs. |
| “Adding replicas gives you distributed SQL.” | Replicas may only serve reads/HA; they do not automatically provide unified distributed SQL transactions. |
| “Multi-model always replaces specialized databases.” | Evaluate optimization, transactions, indexes, and workload suitability per model. |
| “Having a JSON column makes a system multi-model by every definition.” | A JSON column is one feature; genuine multi-model modeling and querying must be assessed separately. |
| “ACID eliminates all synchronization issues.” | ACID holds within transaction scope; events, caches, search indexes, and external services still have separate consistency boundaries. |
| “CAP proves you must always pick two of three.” | CAP describes a trade-off during network partitions under specific definitions; it is not a simplistic scorecard for all SQL/NoSQL systems. |
| “Big data requires NoSQL.” | Workload, access patterns, consistency, cost, and scaling mechanics decide; distributed SQL or analytical warehouses may also fit. |

## 14. Applied Exercises

**Exercise 1 — Identifying Classification Axes.** A product supports SQL, stores data across five nodes, provides replication, and runs cross-partition transactions. State what can be inferred from this description, and what cannot yet be concluded regarding isolation levels, JOIN capability, and the NewSQL label.

**Exercise 2 — NoSQL with SQL-Like Syntax.** A wide-column system uses `SELECT`-like statements yet requires queries to supply the partition key and does not support general relational JOINs. Why is syntax alone insufficient to classify it as distributed SQL?

**Exercise 3 — Choosing Where to Store Orders.** A system processes 200,000 orders/day; 90% of queries read details by `orderId`, 9% list orders by `customerId`, and 1% run monthly reports. Compare relational and document schemas, propose indexes/partitions, identify payment invariants, and design a contention test.

**Exercise 4 — Multi-Model or Multiple Systems?** An application needs a document catalog and graph recommendations. Identify the benefits and costs of choosing a multi-model engine versus an independent document database + graph database. Pay particular attention to updating relationship edges when an account is deleted.

**Exercise 5 — When Distribution Is Not Free.** Two services in two geographic regions write to the same inventory key. Describe abnormal network scenarios, error-response choices, and why multi-node transactions can increase latency.

**Exercise 6 — Reading a Marketing Claim.** A vendor claims its product is “NoSQL, SQL-compatible, ACID, serverless, multi-model, globally distributed.” Build a checklist of technical questions to verify data models, SQL compatibility level, transaction boundaries, consistency, deployment regions, data sovereignty, and costs under hot keys.

When solving these exercises, trace the chain **business requirements → access patterns → transactional invariants → data model → distribution and query paths → behavior under load/failures**. That chain may lead to traditional SQL, a specialized NoSQL store, distributed SQL, multi-model, or a hybrid combination. A choice proves its value by upholding defined invariants at controllable cost—not by collecting technology labels.
