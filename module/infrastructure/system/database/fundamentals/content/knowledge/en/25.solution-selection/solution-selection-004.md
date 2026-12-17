# Choosing Relational, Document, Key-Value, or Graph Models

An e-commerce platform needs to store customers, orders, a product catalog, login sessions, and product-to-product relationships. Everything can be stored in a relational database. Alternatively, you could choose a document database for the catalog, a key-value store for sessions/cache, and a graph database for relationship queries. Which choice makes sense depends on how the application reads, writes, updates, and operates the data.

There is no single best data model for every problem. The right model is the one that expresses the necessary data and relationships, supports critical access patterns, meets consistency requirements, and has an acceptable operational cost.

This lesson belongs to the **Solution Selection** chapter of the **DATABASE_FUNDAMENTALS** module. The module builds a foundation in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrency control, indexing, and data store operations.

After this lesson, learners will be able to:

1. Describe how data is organized in relational, document, key-value, and graph models.
2. Choose models based on access patterns, data relationships, transactions, consistency, scale, and operational requirements.
3. Identify the strengths, limits, and costs of each model.
4. Distinguish purposeful polyglot modeling from premature data fragmentation.
5. Propose a data architecture and explain the selection rationale using verifiable criteria.

## 1. Start from the Problem and How Data Is Accessed

A common mistake is starting with the question "should we use SQL or NoSQL?" before understanding what the application needs to do. SQL is a query language supported by many relational management systems; NoSQL is an umbrella term for many families of non-relational systems, not a single model.

Before choosing a database, describe:

- Which entities does the application need to store?
- How do the entities relate to one another?
- Which queries occur most frequently?
- How many objects does each read/write operation touch?
- Must multiple records be updated as an atomic unit?
- Does data require immediate consistency or accept delayed updates?
- What are the expected data volume, growth rate, and concurrent load?
- Does the system need search, aggregation, relationship traversal, or key-based lookups?
- Who operates, backs up, restores, monitors, and upgrades the system?

### 1.1. What Is an Access Pattern?

An access pattern is how the application actually reads and writes data. Examples:

| Access Pattern | Operation Example | Characteristics |
|---|---|---|
| Lookup by identifier | Fetch an order by `order_id`. | Clearly defined key, usually requires low latency. |
| Filtering and aggregation | Total revenue by month and region. | Requires filtering, joins, or aggregation over a dataset. |
| Reading a whole object | Fetch customer profile with addresses and preferences. | Can fit a document model if the whole aggregate is usually read. |
| Read/write by key | Fetch a session by `session_id`. | Needs direct lookup, TTL, or simple atomic operations. |
| Multi-hop relationship traversal | Find friends of friends or paths between two accounts. | Relationships are the core focus of the query. |
| Atomic multi-object write | Create an order, deduct inventory, and record internal payment. | Requires transactions and consistency constraints. |

A system can have multiple access patterns. Do not pick a database solely around one special query while neglecting the majority of the workload.

### 1.2. From Requirements to Selection Criteria

Write a short workload profile:

| Criterion | Questions to Answer |
|---|---|
| Read/write ratio | What are the read/write split, peak hours, and bursts? |
| Query shape | Key lookups, multi-field filtering, joins, aggregations, or traversal? |
| Data shape | Does the data have a stable, flexible, or nested structure? |
| Relationship | Few relationships, structured relationships, or many multi-hop links? |
| Atomicity | Which changes must commit/roll back together? |
| Consistency | Must read-after-write immediately see the latest result? |
| Growth | Forecasted record count, size, growth rate, and partitioning? |
| Operations | Does the team have experience backing up, restoring, monitoring, and upgrading that system? |

This provides a basis for comparing models using the same set of criteria instead of following technology trends.

## 2. Four Fundamental Data Models

### 2.1. Relational Model

The relational model organizes data into relations, typically implemented as tables. Each row is a tuple of values; each column represents a typed attribute. Primary keys identify rows; foreign keys represent relationships between tables; constraints help the DBMS enforce integrity.

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);
```

A customer can have many orders. The foreign key ensures every `orders.customer_id` references an existing customer (unless constraints are configured differently).

**Common strengths:**

- Relationships and rules are clearly expressed via PK, FK, UNIQUE, CHECK, and NOT NULL.
- SQL supports joins, filtering, sorting, aggregation, and flexible querying.
- ACID transactions fit business workflows requiring multiple atomic changes.
- Normalization reduces redundancy and avoids update anomalies.
- Ecosystem tooling, skills, monitoring, and reporting tools are typically rich.

**Considerations:**

- Multi-table models may require joins to assemble an application object.
- Schema changes require migration planning and application compatibility.
- Multi-hop relationships or deep traversals can require complex queries.
- Distributing writes across many nodes while preserving cross-node transactions can increase complexity, depending on the product.

Do not conclude that relational databases fit only small datasets or cannot scale. Many relational DBMSs offer replication, partitioning, sharding, or distributed architectures; evaluate specific product features and limits.

### 2.2. Document Model

A document database stores each object as a document, usually JSON/BSON or a similar structure. A document can contain nested sub-objects and arrays.

Example of an order:

```json
{
  "_id": "ORD-1001",
  "customerId": "CUS-20",
  "orderedAt": "2026-12-15T09:30:00Z",
  "status": "confirmed",
  "items": [
    {
      "productId": "P-10",
      "name": "Keyboard",
      "quantity": 1,
      "unitPrice": 850000
    },
    {
      "productId": "P-22",
      "name": "Mouse",
      "quantity": 2,
      "unitPrice": 320000
    }
  ],
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "postalCode": "700000"
  }
}
```

The document can store a snapshot of product names and prices at order time. When the catalog changes, past orders preserve what was sold. This is an intentional modeling decision, not meaningless data duplication.

**Common strengths:**

- Nested data is stored together with the object commonly read.
- Flexible schema, suitable for attributes that vary across document types.
- A single document can be an atomic read/write or transaction unit in many systems.
- Can reduce join counts when the application usually fetches the entire document.

**Considerations:**

- Data duplication increases synchronization costs when the same information changes across many documents.
- Many-to-many relationships or complex joins can be harder to express.
- Flexible schema does not eliminate the need for conventions, validation, or migrations.
- Document size limits, nesting limits, and multi-document transactions depend on the product.

Document database does not mean "schemaless". Schemas can be enforced in the application, via database-side validation, or both.

### 2.3. Key-Value Model

A key-value store persists mappings from a key to a value. The application knows the key to retrieve or update the value; how value contents are interpreted depends on the system and configuration.

Example:

```text
session:8f91a2 -> {
  "userId": "CUS-20",
  "role": "customer",
  "expiresAt": "2026-12-15T10:00:00Z"
}
cart:CUS-20 -> serialized shopping cart
rate-limit:ip:203.0.113.8 -> 17
```

The application can fetch a session directly using key `session:8f91a2`. Key-value stores generally do not need to understand the internal structure of the value to execute basic operations.

**Common strengths:**

- Key-based lookups are very fast and simple.
- Fits caches, sessions, tokens, counters, rate limits, and temporary state.
- Many systems support TTL, atomic increments, set-if-absent, or per-key atomic operations.
- Easy to partition by key if keys are designed well.

**Considerations:**

- Arbitrary queries over attributes inside values are usually limited or require specialized features.
- Unsuitable as a source of complex relational data without an additional modeling layer.
- Key design, TTL, eviction, persistence, and invalidation directly affect correctness.
- Large values or hotspots on a single key can cause bottlenecks.

A key-value store can hold JSON inside values, yet that alone does not turn it into a document database. The difference lies in the querying/indexing/validation capabilities and semantics provided by the system.

### 2.4. Graph Model

A graph database represents data using:

- **Node:** entities such as users, products, locations, or accounts.
- **Relationship/edge:** directed or undirected connections between nodes.
- **Property:** attributes attached to nodes or relationships.

Example:

```text
(Alice)-[:FOLLOWS]->(Bob)
(Bob)-[:PURCHASED]->(Product-10)
(Product-10)-[:SIMILAR_TO]->(Product-22)
```

Graphs fit when relationships between entities are critical data and queries frequently traverse multiple hops.

**Common strengths:**

- Directly represents many-to-many relationships and properties on relationships.
- Traversal queries such as friends of friends, paths, ownership chains, or dependencies.
- Can express complex relational path questions more naturally than many self-joins.
- Fits knowledge graphs, network-based fraud detection, and relationship-based recommendations.

**Considerations:**

- Tabular aggregations or multi-row business transactions may not be its strong suit.
- Traversal performance depends on topology, depth, node degree, and indexes.
- Models, query languages, transactions, and scaling vary across graph engines.
- Do not use a graph merely because data has relationships; nearly all databases have relationships in some sense.

## 3. Comparing the Four Models on the Same Criteria

| Criterion | Relational | Document | Key-Value | Graph |
|---|---|---|---|---|
| Primary structure | Tables, rows, columns | Nested documents | Key → value | Nodes, edges, properties |
| Relationships | FKs, joins, constraints | Embed or reference | Usually managed by application | Edges are central components |
| Typical queries | SQL, joins, aggregations | Find documents and filter fields | Get/set by key | Traversals, paths, patterns |
| Schema | Relatively explicit, evolved via migrations | Flexible, validation optional | Usually application-defined | Labels/types/properties per engine |
| Transactions | Strong ACID in many DBMSs | Per-document and optionally multi-document per product | Usually per-key/operation; broader features per system | Varies by graph engine |
| Consistency | Depends on isolation/replication; usually strong constraints | Depends on engine and transaction scope | Depends on system, replication, and configuration | Depends on engine |
| Good fit for | Transactions, tightly linked data, reporting | Nested objects, catalogs, content | Caching, sessions, lookups, counters | Multi-hop relationships, networks, paths |
| Modeling risks | Complex joins/migrations or distribution | Data duplication, oversized documents | Limited queries, key/hotspot/TTL issues | Unbounded traversals, hard-to-control topology |

These are general characteristics, not guarantees for every product. Several databases are multi-model; some document stores offer multi-document transactions, key-value stores offer advanced data structures, and relational DBMSs offer JSON types or graph extensions.

## 4. When to Choose the Relational Model?

The relational model is usually a strong choice when:

1. Data has clear entities and relationships.
2. Many operations must update across multiple tables synchronously.
3. Integrity constraints need to be enforced by the DBMS.
4. Queries require joins, multi-attribute filtering, or flexible aggregation.
5. Data carries high business value and needs clear transactions.
6. The team already has SQL skills and matching operational tooling.

### 4.1. Example: Orders and Payments

Placing an order may require:

- Creating the order.
- Creating `order_items`.
- Reserving/deducting inventory.
- Recording an internal payment transaction.
- Writing an outbound event.

If internal changes must commit/roll back together, relational transactions with appropriate constraints and locks are usually easy to express.

```sql
BEGIN;

INSERT INTO orders (
    order_id, customer_id, status, total_amount
)
VALUES (
    1001, 20, 'PENDING_PAYMENT', 1490000
);

INSERT INTO order_items (
    order_id, product_id, quantity, unit_price
)
VALUES
    (1001, 10, 1, 850000),
    (1001, 22, 2, 320000);

UPDATE inventory AS i
SET available = i.available - v.quantity
FROM (VALUES (10, 1), (22, 2)) AS v(product_id, quantity)
WHERE i.product_id = v.product_id
  AND i.available >= v.quantity;

COMMIT;
```

This example uses PostgreSQL syntax. The application must verify that the `UPDATE` affected exactly 2 rows; if fewer, it must roll back because a product does not exist or inventory is insufficient. In real implementations, handle all error branches and write an outbox record in the same transaction if needed. The goal is to illustrate how multiple related changes can be protected by one transaction.

### 4.2. When Is Relational Not the Only Choice?

Some parts of a system may have different access patterns:

- Login sessions needing token lookups and TTL.
- A catalog with attributes varying by product category.
- Recommendations needing traversal across a network of products, users, and behaviors.

You can keep orders in a relational database and use specialized systems for those access patterns if the benefits outweigh synchronization and operational costs.

## 5. When to Choose the Document Model?

The document model usually fits when:

- The application typically reads/writes an entire aggregate or nested object.
- Fields vary by object type or version.
- Relationships stay mostly within a single document or can be referenced by ID.
- Flexible schema evolution is needed alongside clear validation.
- The workload centers on retrieving documents by ID or a few indexed fields.

### 5.1. Embed or Reference?

When using a document database, a critical decision is whether to embed or reference.

**Embed** when:

- Child data is usually read together with parent data.
- Child data has a lifecycle tied to the parent.
- Element counts have a reasonable bound.
- Updating within the same document provides the needed atomicity.

**Reference** when:

- Child data is used independently in multiple places.
- The relationship cardinality is very large or grows without bound.
- Child entities need independent updates.
- Embedding makes the document too large or causes write contention.

For example, snapshots of shipping address and purchase-time name/price can be embedded in the order. Shared product catalog items can be stored separately and referenced by `productId`.

### 5.2. Intentional Denormalization

A document model may repeat product names across many order items to retain a snapshot at sale time. If the catalog renames a product, historical orders remain unchanged.

This is intentional denormalization. You must define which data is an immutable snapshot and which data must stay synchronized with an authoritative source. If mutable information is duplicated across documents, there must be a synchronization process or acceptance of eventual consistency.

### 5.3. MongoDB Example

```javascript
db.orders.insertOne({
  _id: "ORD-1001",
  customerId: "CUS-20",
  status: "confirmed",
  orderedAt: new Date(),
  items: [
    { productId: "P-10", name: "Keyboard", quantity: 1, unitPrice: 850000 },
    { productId: "P-22", name: "Mouse", quantity: 2, unitPrice: 320000 }
  ],
  shippingAddress: {
    city: "Ho Chi Minh City",
    postalCode: "700000"
  }
});

db.orders.createIndex({ customerId: 1, orderedAt: -1 });

db.orders.find({
  customerId: "CUS-20",
  status: "confirmed"
}).sort({ orderedAt: -1 });
```

This example uses MongoDB shell syntax. In a real application, you need validation for document structure, data types, state rules, workload-driven indexes, and migration plans when schemas change.

## 6. When to Choose the Key-Value Model?

Key-value fits when the application knows the key to access and most operations are reading/writing values by key:

- Sessions and login state.
- Caches of query results or precomputed configurations.
- Tokens and expiring verification codes.
- Counters, rate limits, and quotas.
- Temporary workflow state.
- Certain shopping carts or real-time ephemeral data.

### 6.1. Key Design Is Part of the Schema

Keys should follow predictable naming conventions, partition cleanly, and avoid collisions:

```text
session:{session_id}
cart:{customer_id}
product-cache:{product_id}
rate-limit:{tenant_id}:{window}
```

Key rules must decide:

- Key namespace and version.
- TTL and expiration policy.
- Tenant/user scoping.
- Partitionability and load distribution.
- Value size and serialization format.
- Invalidation strategy when source data changes.

### 6.2. Redis Example

```text
SET session:8f91a2 '{"userId":"CUS-20","role":"customer"}' EX 1800
GET session:8f91a2
INCR rate-limit:tenant-7:202612150930
EXPIRE rate-limit:tenant-7:202612150930 60
```

`SET ... EX` sets an expiration for the session. `INCR` is an atomic increment operation on a key in Redis. Real rate-limiting implementations must handle creating counters and setting TTL safely when keys do not yet exist, clock/window boundaries, tenants, and threshold policies.

### 6.3. Cache Is Not an Authoritative Source of Truth by Default

If a cache is flushed or evicted, the application must know where to load the authoritative data. A common pattern is cache-aside:

1. Read cache by key.
2. On hit, return the result.
3. On miss, read from the authoritative data source.
4. Write the result to cache with an appropriate TTL.
5. When updating the source, invalidate/update the cache per policy.

Caches can contain stale data. If business decisions such as balances, inventory, or access permissions rely on an inconsistent cache, the system can permit invalid actions. Clearly specify which data tolerates staleness and which data must be read from a source with proper consistency.

## 7. When to Choose the Graph Model?

Graph fits when relationships are central to the business domain, especially when traversing multiple hops or finding patterns among entities:

- Social networks: followers, friends, groups, and interactions.
- Recommendations: user → product → category → similar products.
- Fraud detection: accounts, devices, addresses, transactions, and shared networks.
- Knowledge graphs: entities and knowledge relationships.
- Dependency management: services, libraries, systems, and dependencies.

### 7.1. Neo4j/Cypher Example

Create nodes and relationships:

```cypher
CREATE (alice:Person {id: "U-1", name: "Alice"})
CREATE (bob:Person {id: "U-2", name: "Bob"})
CREATE (product:Product {id: "P-10", name: "Keyboard"})
CREATE (alice)-[:FOLLOWS]->(bob)
CREATE (bob)-[:PURCHASED]->(product);
```

Find products purchased by people whom Alice follows:

```cypher
MATCH (:Person {id: "U-1"})-[:FOLLOWS]->(:Person)
      -[:PURCHASED]->(p:Product)
RETURN DISTINCT p.id, p.name;
```

This query expresses a direct relationship path. In a real system, you need indexes/constraints on IDs, traversal depth controls, result limits, and cost measurements on realistic topologies.

### 7.2. Not Every Relationship Needs a Graph Database

A simple one-to-many relationship between customers and orders can be expressed efficiently using foreign keys in a relational database. Graph databases show their value when many queries regularly traverse multi-hop relationships across multiple edge types and need path/pattern discovery.

If the application only fetches entities by ID or joins a few stable tables, a graph database can add operational cost without commensurate benefit.

## 8. Data Relationships, Normalization, and Redundancy

Each model handles relationships differently:

| Model | How Relationships Are Represented | Design Questions |
|---|---|---|
| Relational | PK/FK, join tables, and constraints. | When to split tables, when to join, which constraints to enforce? |
| Document | Embed objects/arrays or reference by ID. | Does child data have its own lifecycle? Does it grow without bound? |
| Key-value | Key naming, values holding IDs or app-managed structures. | Are relational queries needed, or only key lookups? |
| Graph | Nodes and edges with types/properties. | How many hops do queries traverse and which relationships are central? |

### 8.1. Normalization in the Relational Model

Normalization keeps each fact or attribute stored in the appropriate place, reducing redundancy and insert/update/delete anomalies. For example, repeating `customer_email` on every order item row creates multiple copies that are hard to keep synchronized.

However, normalization does not mean every query must join dozens of tables at all costs. You can use materialized views, summary tables, or controlled caches for specific read workloads.

### 8.2. Denormalization in Document/Key-Value

Denormalization can reduce reads and joins by storing copies of data. In return, the system must decide:

- Which source is the source of truth?
- When the source changes, when are copies updated?
- Is stale data acceptable?
- How are out-of-sync copies detected and repaired?
- If an update succeeds only partially, how do we recover?

Without clear answers to these questions, duplicating data easily turns into consistency bugs.

### 8.3. Complex Relationships in Graphs

Graphs turn relationships into first-class queryable objects. Relationships can carry properties such as timestamp, weight, source, or status.

Still, graphs require constraints, identifiers, transactions, indexes, and lifecycle rules. A graph does not automatically guarantee data is free from duplicate edges, orphan nodes, or business-invalid loops.

## 9. How Transactions and Consistency Influence the Decision

A data model cannot be chosen in isolation from consistency requirements. Classify:

- **Strong/immediate consistency:** after a successful write, eligible reads must observe the latest value according to system semantics.
- **Eventual consistency:** replicas may differ temporarily, yet converge if new updates stop and replication completes.
- **Read-your-writes:** users see changes they themselves just wrote.
- **Monotonic reads:** a user does not read backward to an older version after having seen a newer version.

Exact terminology and guarantees depend on the system; inspect the semantics of the specific product, topology, and configuration.

### 9.1. Relational Transactions

Relational DBMSs commonly provide ACID transactions with isolation levels and constraints to protect related changes. Understand isolation levels, locking, serialization failures, and retry logic.

### 9.2. Document Transactions

Many document databases guarantee atomic operations at the single-document level, and some products support multi-document/collection transactions. Scope, cost, and limits vary by product, cluster mode, and version.

If aggregates are designed to update within a single document, the need for multi-document transactions can be reduced. Still, do not embed excessive data merely to avoid transactions when size and lifecycles do not fit.

### 9.3. Key-Value Atomicity

Key-value stores can guarantee atomicity for a single command or certain per-key operations. Some systems support transactions, scripting, or compare-and-set. That does not automatically guarantee atomicity across multiple keys across all clusters/shards.

For example, incrementing a counter with `INCR` is atomic per key. Yet updating a counter, writing an audit row in a relational database, and sending an event to a broker is a multi-system workflow requiring outbox/Saga or separate coordination.

### 9.4. Graph Transactions

Graph engines can support transactions over node/edge operations; isolation levels and distributed support depend on the engine. If the business needs to update a graph and a relational database together, a graph transaction does not automatically span the other database.

### 9.5. Choose Consistency by Data, Not by the NoSQL Label

Not every relational database offers identical consistency across all replication configurations; nor is every NoSQL database eventually consistent. Some NoSQL systems offer strong consistency within defined scopes; some distributed relational deployments have their own trade-offs.

Verify:

1. Which node(s) acknowledge writes?
2. Are reads served from primary or replicas?
3. Is read-after-write guaranteed?
4. When a network or node fails, how does the system prioritize availability vs. consistency?
5. Do transactions cover the required keys/documents/partitions?

## 10. Indexing and Querying by Model

Database selection must consider querying capabilities and indexing. Indexes accelerate specific access patterns at the cost of storage space and write/update overhead.

### 10.1. Relational Indexes

```sql
CREATE INDEX idx_orders_customer_date
ON orders (customer_id, ordered_at DESC);

SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 20
ORDER BY ordered_at DESC
LIMIT 20;
```

A composite index fits the pattern of filtering by customer and sorting by date. Index column order matters; inspect execution plans and real workloads.

### 10.2. Document Indexes

Document databases can index top-level fields, nested fields, or arrays depending on product capabilities. MongoDB example:

```javascript
db.orders.createIndex({
  customerId: 1,
  orderedAt: -1
});

db.orders.find({
  customerId: "CUS-20",
  status: "confirmed"
}).sort({ orderedAt: -1 });
```

If queries also frequently filter by `status`, evaluate an index including `status` in the appropriate order. Do not index every field because indexes consume storage and increase write amplification.

### 10.3. Key-Value Lookups

Key-value stores typically optimize primary-key access paths. If you need to find "all sessions of a user" or "all carts by status", you need secondary indexes, sets/lists, or an auxiliary data model if supported by the product.

Do not assume arbitrary querying inside values is cheap. If field-based querying becomes a primary requirement, a document or relational store may be better suited.

### 10.4. Graph Indexes and Traversals

Graph databases usually need indexes/constraints on identifier properties to start traversals from the right node. From the starting point, cost depends on node degree, depth, and branching factor.

An unbounded-depth traversal query can explode in path count. Limit depth, filter early, set timeouts, and inspect explain/profile output per engine.

## 11. Performance, Scaling, and Partitioning

Do not pick a model based on slogans like "NoSQL scales horizontally better". Scalability depends on the product, workload, key design, topology, transactions, and operational skill.

### 11.1. Relational

Can scale via index/query optimization, partitioning, read replicas, connection pooling, caching, vertical scaling, or sharding/distributed SQL depending on the DBMS. When distributing data, cross-shard joins and transactions can become more complex.

### 11.2. Document

Documents can be partitioned by a shard key. Choosing the shard key affects data distribution, query targeting, and hotspots. Low-cardinality or skewed keys can overload a single shard.

### 11.3. Key-Value

Key-value stores are usually straightforward to partition by key, though key skew can make one node/shard hot. Design namespaces, hash distribution, hotspots, TTL, eviction, and replication per requirements.

### 11.4. Graph

Distributed graphs can be harder when nodes are densely interconnected across many partitions. Traversals may hop over the network across shards. Inspect how a product supports graph partitioning and distributed traversals.

### 11.5. Estimate Through Measurement

Benchmarks should use representative data and access patterns:

- Matching data size and distribution.
- Matching read/write mix and concurrency.
- Matching durability/replication levels.
- Measuring p50/p95/p99 latency, throughput, error rates, and recovery behavior.
- Measuring normal load, bursts, failover, and index rebuilds.

A benchmark measuring only `GET` by key cannot justify choosing a database for join queries or multi-entity transactions.

## 12. Schema Evolution, Migrations, and Data Lifecycle

Flexible schemas do not eliminate change management. Every model needs a plan when fields, relationships, formats, or business rules change.

### 12.1. Relational Migrations

Migrations usually involve adding nullable columns, backfilling, updating the application, adding constraints, and removing old structures in backward-compatible steps. Avoid breaking changes to running applications without a rollout plan.

### 12.2. Document Evolution

Old and new documents can coexist. You can use `schemaVersion`, read multiple versions, and migrate gradually on document updates or via batch jobs.

```json
{
  "_id": "ORD-1001",
  "schemaVersion": 2,
  "status": "confirmed",
  "shippingAddress": {
    "city": "Ho Chi Minh City"
  }
}
```

When changing structures, decide on backward-compatible reads, writing the new version, full backfills, or lazy on-demand migrations.

### 12.3. Key-Value Evolution

Keys and value serialization form a contract between producers and consumers. When changing formats, you can version keys (`session:v2:{id}`), support reading both v1 and v2 during transition, and schedule cleanup of old keys.

### 12.4. Graph Evolution

Changing labels, relationship types, or properties requires reviewing traversal queries, constraints, and historical data. If a relationship changes meaning, version or migrate it explicitly instead of silently reusing an old type.

## 13. Operations, Security, and Cost of Ownership

A database that fits queries well is still a risky choice if the team cannot back it up, restore it, or monitor it.

Evaluate:

| Aspect | Operational Questions |
|---|---|
| Backup/restore | Are backups consistent? Is PITR available? Has restore been drilled and RTO measured? |
| Availability | How do replication and failover work? Are there split-brain or failover caveats? |
| Monitoring | How are queries, indexes, memory, disk, replication lag, and connections monitored? |
| Security | Are authentication, authorization, encryption, audit, and secret rotation met? |
| Retention | How are TTL, archiving, deletion, and legal hold implemented? |
| Upgrades | Are upgrade, rollback, and compatibility test procedures in place? |
| Skills | Does the team have experience debugging, tuning, and recovering this product? |
| Cost | What are licensing, cloud usage, storage, network, backup, support, and staffing costs? |

### 13.1. Backups Differ Across Models

- Relational: logical dumps, physical backups, WAL/binlog/transaction logs, and PITR depending on the DBMS.
- Document: collection/database/cluster snapshots/backups; understand transaction consistency and index/config metadata.
- Key-value: RDB/AOF or snapshots/replication depending on product; define durability, `fsync` policy, and acceptable data loss.
- Graph: engine-aware backups, transaction logs, and index/schema metadata per product guidelines.

Do not rely solely on replicas or cloud snapshots without restore verification. Verify that backups contain all required data, indexes, metadata, and permissions.

### 13.2. Security by Model

Access control should follow least privilege and proper scoping:

- Relational: database/schema/table/column/row-level policies depending on the DBMS.
- Document: database/collection/role and field-level controls if supported.
- Key-value: key namespaces, command permissions, tenant isolation, and secret handling.
- Graph: permissions on databases/labels/properties/graphs or equivalent per engine.

Do not assume hard-to-guess keys act as authorization. Key-value keys holding sessions/tokens must be protected like credentials; documents and graphs can also contain PII or sensitive information.

## 14. Polyglot Persistence: Using Multiple Models Purposefully

Polyglot persistence is using multiple database types/models within the same system, each serving a suitable workload.

Example:

| Need | Suitable Data Store Option | Role |
|---|---|---|
| Orders, internal payments | Relational | Authoritative source for transactions and constraints. |
| Catalog with flexible attributes | Document | Store product documents by category. |
| Sessions and cache | Key-value | Lookup by key, TTL, counters. |
| Relationship-based recommendations | Graph | Traverse user-product-category and similarity links. |

This is an architectural example, not a mandate to deploy four databases. A single relational DBMS with JSON, indexes, and caching can suffice if workloads are not yet large enough or do not need a dedicated graph engine.

### 14.1. Costs of Polyglot Persistence

Each additional database brings:

- Infrastructure, licenses, or cloud service fees.
- Separate backups, restores, monitoring, and security.
- New operational skills and incident procedures.
- Data synchronization, events, retries, and drift handling.
- Consistency management between source of truth and read models.
- Migration, testing, and upgrade overhead.

Add another database only when a clear access pattern or technical requirement cannot be reasonably met by the existing model.

### 14.2. Define the Source of Truth

If orders live in a relational database while a graph holds `Order` nodes for recommendations, define:

- Which system is the source of truth?
- Does the graph update via CDC, outbox, or batch?
- How much synchronization lag is acceptable?
- When events are lost or duplicated, how do we rebuild/replay?
- Which source must users read immediately after writing?

Secondary read models can be eventually consistent. Do not use a stale graph/cache as the sole basis for financial operations or inventory control if the business needs stronger consistency.

### 14.3. When Not to Use Multiple Databases Yet?

- The workload is still small and a single relational database handles it well.
- No measured metrics prove a bottleneck.
- The team lacks backup/restore procedures for the new system.
- Source of truth and synchronization mechanisms are undefined.
- Operational costs outweigh expected latency/scaling benefits.

## 15. Data Model Selection Process

You can apply the following process for a new project:

1. **Describe the business domain:** identify entities, attributes, relationships, and data rules.
2. **List access patterns:** record key reads/writes, frequencies, and target latencies.
3. **Define transaction boundaries:** which operations must be atomic? Does the boundary span one object, multiple tables, or multiple systems?
4. **Define consistency:** read-after-write, stale tolerance, replication lag, and failover behavior.
5. **Evaluate data structure:** normalized tables, document aggregates, key lookups, or graph traversals?
6. **Evaluate scale:** size, growth rate, concurrency, partition/shard keys, and hotspots.
7. **Evaluate operations:** backups, restores, monitoring, security, upgrades, and team skills.
8. **Create a shortlist:** pick at most a few suitable options and state trade-offs.
9. **Prototype/benchmark:** use representative data, queries, and concurrency.
10. **Verify recovery:** test backup/restore and failover before production decisions.
11. **Document the decision:** record rationale, assumptions, limits, and revisit triggers.

### 15.1. Guiding Decision Tree

```mermaid
flowchart TD
    A["Start from workload"] --> B{"Many transactions and cross-table constraints?"}
    B -->|Yes| C["Prioritize evaluating relational"]
    B -->|No| D{"Usually read/write a nested object?"}
    D -->|Yes| E["Evaluate document"]
    D -->|No| F{"Mostly lookup by key?"}
    F -->|Yes| G["Evaluate key-value"]
    F -->|No| H{"Queries frequently traverse many relationships?"}
    H -->|Yes| I["Evaluate graph"]
    H -->|No| J["Clarify access patterns and prototype"]
    C --> K["Check consistency, scale, and operations"]
    E --> K
    G --> K
    I --> K
    J --> K
    K --> L["Benchmark and test restore"]
    L --> M["Document decision and trade-offs"]
```

The decision tree only guides the shortlist. A workload may fit multiple models; measure and consider operational costs before finalizing.

## 16. Common Mistakes

| Mistake | Why It Is Unsuitable | Better Practice |
|---|---|---|
| Choosing NoSQL thinking SQL cannot scale | Ignores relational DBMS scaling capabilities and actual workload. | Measure queries, contention, and growth before changing models. |
| Choosing document because JSON is easy to write | Can complicate relationships and cross-document updates. | Define aggregates, embed/reference rules, and transaction boundaries. |
| Using key-value for all data types | Field queries and relationships become difficult. | Use key-value for key-based access patterns; pick other models for rich queries. |
| Using graph because data has relationships | FKs and joins can suffice for simple relationships. | Choose graph when multi-hop traversal is the core workload. |
| Embedding everything into one document | Documents bloat, causing update contention and duplicated data. | Embed by lifecycle/access pattern; reference independent or unbounded parts. |
| Using cache as the authoritative source | Eviction, stale data, or cache loss can corrupt business behavior. | Define the source of truth and cache invalidation policies. |
| Creating multiple databases too early | Increases sync, backup, security, and staffing costs. | Start simple; split only with measured justification. |
| Ignoring consistency | Users may read stale data or see half-applied state. | Write explicit consistency requirements and test failure scenarios. |
| Benchmarking only simple operations | Results do not represent real workloads. | Use production-equivalent data, queries, concurrency, and durability. |
| Forgetting backup/restore | Fast system that cannot recover during an incident. | Drill restores and measure RPO/RTO before launch. |

## 17. Worked Practice Exercises

### Exercise 1 — Financial Transactions

A money transfer system must debit account A and credit account B in a single atomic unit. Which model is usually an appropriate starting point?

**Answer:** A relational database is usually a suitable choice because transactions, constraints, and locking protect invariants across multiple records. Evaluate isolation levels and design retries per the specific DBMS.

### Exercise 2 — Flexible Catalog

A catalog has electronics, clothing, and food products with differing sets of attributes. The application usually fetches the entire product object. Which model is worth evaluating?

**Answer:** The document model is worth evaluating because it can store nested attributes per product category. You still need validation, indexes, and referencing rules for shared data.

### Exercise 3 — Login Sessions

An application needs to fetch a session by token, update its TTL, and delete it on logout. Which model fits?

**Answer:** A key-value store usually fits because the access pattern is lookup by key and can use TTL. Tokens must be protected like credentials.

### Exercise 4 — Relationship-Based Recommendations

An application finds products purchased by a user's friends, then finds similar products. Which model is worth trying?

**Answer:** A graph database is worth testing because queries traverse multiple relationship types. Check node degree, traversal depth, and workload; relational or a search engine may still suffice if scale and queries are simple.

### Exercise 5 — Simple One-to-Many Relationship

A customer has many orders. Simply having this relationship, is a graph database needed?

**Answer:** No. PK/FK in a relational database usually expresses one-to-many relationships well and supports simple join queries.

### Exercise 6 — Embed or Reference

An order's shipping address must stay exactly as placed, even if the customer updates their profile address later. How should it be stored?

**Answer:** You can embed an address snapshot inside the order to preserve point-in-time history. The current profile address can still be stored separately in the customer profile.

### Exercise 7 — Unbounded Child Lists

A user document has an `events` array growing to millions of elements, and each event needs independent querying. Should you keep embedding all of them?

**Answer:** Usually no. Split events into a separate collection/table, reference the user ID, and index by user/time to avoid oversized documents and update contention.

### Exercise 8 — Stale Cache

The inventory cache has not been invalidated after a new order purchased items. Should that cached value be used to decide whether to allow a sale?

**Answer:** No if inventory must be accurate. Check and update the authoritative source via atomic/transactional operations; cache is only for display if staleness is acceptable.

### Exercise 9 — Key-Value and Field Queries

An application initially stored profiles by key, but now needs to find all people by city, age, and interests. What needs to be evaluated?

**Answer:** Pure key-based key-value is not optimized for arbitrary queries. Secondary indexes/search engines, document databases, or relational databases may be needed depending on filters, joins, and transactions.

### Exercise 10 — Denormalization

A product name is copied into every order item. When the catalog changes a product name, should all historical orders be updated?

**Answer:** Not necessarily. If that field is a snapshot of the name/price at purchase time, preserving it is business-correct. Distinguish historical snapshots from mutable copies needing sync.

### Exercise 11 — Consistency

A recommendation dashboard lags updates by 30 seconds, while payment transactions must never read stale balances. Can both use the same consistency policy?

**Answer:** Not by default. Recommendations can accept eventual consistency; payment balances require consistency/transactions aligned with financial invariants.

### Exercise 12 — Polyglot Persistence

An application uses relational for orders, Redis for sessions, and graph for recommendations. Name two issues that must be solved.

**Answer:** Define source of truth and sync/event/replay mechanisms; design backup/restore, monitoring, security, and operations for each database. Handle duplicate/out-of-order events and consistency across read models.

### Exercise 13 — Horizontal Scaling

A team chooses a document database purely thinking all NoSQL systems scale horizontally easily. What analyses are missing?

**Answer:** You must analyze shard keys, key distribution, hotspots, query targeting, transactions, replication, consistency, indexes, backup/restore, networking, and operations. Scalability depends on the product and workload.

### Exercise 14 — Evaluating Graph

A system only needs to look up nodes by ID and fetch one direct relationship. Is a graph database guaranteed to be the best choice?

**Answer:** No. For simple relationships, relational or another model can be easier to operate. Graph is worthwhile when multi-hop traversals/patterns are frequent requirements.

### Exercise 15 — Documenting an Architecture Decision

A team chooses a relational database for orders and key-value for sessions. List four criteria that should be recorded in the decision.

**Suggested answer:** (1) Access patterns and selection rationale; (2) required transactions/consistency; (3) scale, latency, and key design/TTL; (4) source of truth, backup/restore, security, monitoring, and operational cost. Also document trade-offs and revisit triggers.

## Key Takeaways

**Choose a data model based on workload and how the application accesses data.** Relational fits data with clear relationships, transactions, and integrity constraints. Document fits nested aggregates/objects and flexible attributes. Key-value fits key-based lookups, caching, sessions, and temporary state. Graph fits when multi-hop relationships are the core of queries.

No model is always faster or scales better in every situation. Define access patterns, transaction boundaries, consistency, indexes, scale, recoverability, and operational skills before deciding. Embedding, referencing, normalizing, or denormalizing are all choices with trade-offs that must be explicitly documented.

Multiple models can be combined when each serves a distinct workload, provided source of truth, synchronization, retries, backups, and operational ownership are clearly defined. **A good decision is one explainable by business requirements, workload metrics, and lifecycle cost of ownership.**
