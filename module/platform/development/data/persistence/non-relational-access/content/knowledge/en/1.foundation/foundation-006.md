# Differences from Relational Access in Queries, Constraints, and Transaction Boundaries

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, the goal is not merely knowing how to call a Java driver to read and write data in MongoDB, Redis, Cassandra, or Neo4j. More importantly, it is recognizing that when you change the storage model, **how you ask questions of the data, where correctness is protected, and the scope of what counts as an atomic write** also change. Those three differences shape data structure, APIs, indexes, error handling, and application scalability.

Consider an e-commerce application that needs to perform three operations:

1. Display a customer's 20 most recent orders.
2. Prevent two accounts from registering with the same email.
3. Create an order and deduct inventory without overselling available stock.

In a relational database, we typically start from tables, foreign keys, SQL queries, and transactions. With NoSQL, the solution depends on the **document**, **key-value**, **wide-column**, or **graph** model. There is no single universal rulebook for all NoSQL systems: MongoDB and Neo4j both support multi-record transactions; Cassandra has conditional writes; Redis has atomic commands and scripts, yet each mechanism has distinct scope and cost.

## 1. From the Relational Model to Data Access Models

### 1.1. The Relational Database Starting Point

With PostgreSQL or an equivalent RDBMS, a common design is:

```sql
CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    email       VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    created_at  TIMESTAMP NOT NULL,
    status      VARCHAR(30) NOT NULL
);

CREATE INDEX orders_customer_recent_idx
    ON orders (customer_id, created_at DESC);

SELECT o.id, o.created_at, o.status
FROM orders AS o
WHERE o.customer_id = :customer_id
ORDER BY o.created_at DESC
LIMIT 20;
```

`customers` and `orders` are two independent entities connected by a foreign key. Queries can combine multiple tables via `JOIN`; the optimizer selects an execution plan based on statistics and indexes. **SQL does not automatically guarantee efficient queries**: you still must inspect the query plan, predicate selectivity, scanned row count, and `JOIN`/sort cost.

In NoSQL, applications commonly design data **around actual read/write patterns** from the outset. A dataset optimized for the “recent orders” screen may not be optimal for a total revenue report, and sometimes two data representations must be maintained.

### 1.2. One Requirement, Different Ways of Querying

| Storage System | Typical Organization and Queries | Decisions Required Upfront |
| --- | --- | --- |
| **Relational** | Tables, keys, `SELECT`, `JOIN`, `GROUP BY`; flexible query shapes over normalized data | Keys, relationships, indexes, and query plans |
| **MongoDB (document)** | Documents with nested fields/arrays; `find`, aggregation pipeline, `$lookup` when needed | Which fields belong in one document; indexes for filter/sort; when to link documents |
| **Redis (key-value)** | Key-based access via `GET`, `HGETALL`, `ZREVRANGE`…; secondary search only with chosen structures/indexes or features | Key conventions, data types, TTL, reverse-lookup strategy, and memory capacity |
| **Cassandra (wide-column)** | CQL queries primarily by partition key and clustering columns; each table usually serves one access pattern | Partition key, partition size, sort order, and data duplication level |
| **Neo4j (graph)** | Cypher `MATCH` to traverse relationships between nodes; queries can match multi-hop graph patterns | Node/relationship types, relationship direction, indexed starting points |

**MongoDB:** if an order is usually read together with its line items, `items` can be embedded in the order document:

```javascript
// mongo shell illustration
db.orders.createIndex({ customerId: 1, createdAt: -1 });

db.orders.find({ customerId: "u-42" })
         .sort({ createdAt: -1 })
         .limit(20);

// A document may contain:
// { _id: "o-7", customerId: "u-42", createdAt: ISODate(...),
//   items: [{ sku: "P1", quantity: 2, unitPrice: 120000 }], status: "NEW" }
```

Because related data lives in the same document, reading an order may require no `JOIN`. In exchange, embedding data updated independently in many places increases duplication risk or risks oversized documents. MongoDB has `$lookup`, so you should not claim document databases “do not support joins”; evaluate the actual cost of pipelines, indexes, and data volume.

**Redis:** a shopping cart can live under key `cart:u-42`, while recent orders can be a sorted set `recent-orders:u-42` scored by creation timestamp. Fetching a single key is convenient for defined read paths, but Redis does not automatically deduce how to filter arbitrary carts by any field. If attribute search is needed, build secondary structures or use an appropriate indexing feature (such as Redis Search when deployed).

**Cassandra:** a table designed specifically for the orders screen might look like:

```sql
CREATE TABLE orders_by_customer (
    customer_id UUID,
    created_at  TIMESTAMP,
    order_id    UUID,
    status      TEXT,
    total       DECIMAL,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

SELECT order_id, created_at, status, total
FROM orders_by_customer
WHERE customer_id = ?
LIMIT 20;
```

Partition key `customer_id` determines the data group, while `created_at`/`order_id` determine ordering within the partition. Finding an order by `order_id` without knowing `customer_id` typically requires **another lookup table**, an appropriate index, or a redesign; you cannot default to flexible relational SQL `JOIN`s. If one customer places too many orders, the partition can grow large: consider time-bucketing and adjusting read paths.

**Neo4j:** when the problem explores connection chains, such as which products a customer's friends also bought, a graph expresses the pattern directly:

```cypher
MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

Finding the 20 latest orders works in both relational and graph databases; a graph's strength becomes clearer when traversing across multiple relationships with varying structure. With Neo4j, index starting points like `User.id`, inspect the execution plan, and avoid expanding the graph across unnecessary edges.

### 1.3. Implications for Java Application Design

Instead of picking a database by the slogan “NoSQL is faster than SQL”, start with **access patterns**: which APIs are called, which filter predicates are mandatory, how results are sorted, read/write frequencies, target latency, and maximum data size. Only then select the driver and storage structure.

- JDBC/JPA typically map queries and transactions onto tables/relations.
- MongoDB Java Driver or Spring Data MongoDB operate on collections, documents, and aggregations.
- Lettuce/Jedis or Spring Data Redis operate on keys, hashes, lists, sorted sets, and atomic commands.
- The Java Driver for Cassandra executes CQL designed around partitions; prepared statements parameterize and reuse queries.
- Neo4j Java Driver or Spring Data Neo4j operate with Cypher and graph transactions.

A driver **cannot compensate** for a bad partition key, a missing index, or a query pattern fighting the data model. For instance, the Java snippet below reflects filter and sort predicates that must be backed by a MongoDB `(customerId, createdAt DESC)` index:

```java
// Abbreviated example with MongoDB Java Sync Driver; assumes db is initialized.
var collection = db.getCollection("orders");
var recentOrders = collection
        .find(com.mongodb.client.model.Filters.eq("customerId", customerId))
        .sort(com.mongodb.client.model.Sorts.descending("createdAt"))
        .limit(20)
        .into(new java.util.ArrayList<org.bson.Document>());
```

Bounding results and properly closing cursors/sessions/connections remain essential. Production applications must also set timeouts, error-specific retry policies, consistency levels, and suitable connection pool sizes.

## 2. Data Constraints: Who Is Responsible for Keeping Data Valid?

“Flexible schema” **does not mean** “data needs no rules”. For instance, email uniqueness, non-negative stock quantity, whether a customer reference exists, and valid order states are all **business invariants** that must hold under concurrent requests.

In an RDBMS, we typically declare `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, `NOT NULL`; the database enforces them on write. In NoSQL, constraints may reside in **key/document structure, unique indexes, schema validation, conditional writes, transactions**, or at the application layer. You must know precisely which constraints the storage engine enforces.

| Constraint to Protect | Relational | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- | --- |
| **Unique ID** | Primary key/unique index | Unique `_id`, unique index on other fields when declared | Unique key name; `SET ... NX` to create only if absent | Primary key identifies row; `IF NOT EXISTS` for conditional write | Configured uniqueness constraint on property per label/type |
| **Data type/format** | Column types, `CHECK`, `NOT NULL` | BSON + optional collection schema validation | Mostly enforced by application and chosen data structure | CQL column types; additional business rules in application | Property types and constraints supported per version/edition |
| **Valid references** | Foreign key | No automatic relational foreign key across collections; typically checked in app/transaction | No foreign key; manage referenced keys manually | No foreign keys between tables | Relationships connect existing nodes; additional domain rules must be checked |
| **Cross-record rules** | `CHECK` per row, triggers/transactions/SQL logic for broader rules | May need transactions if rules span multiple documents | Scripts, supported transaction features, or app-level coordination | Partition design, LWT in suitable scope, or app coordination | Transactions + constraints/business logic |

### 2.1. Example: Unique Email Under Concurrent Load

Two concurrent threads running `findByEmail(email)` and then `insert` may **both observe that the email does not yet exist**. Pre-checking in Java is insufficient to guarantee uniqueness.

With PostgreSQL, a unique constraint on `customers.email` blocks duplicate writes. With MongoDB, create a **unique index** on the email field normalized according to business rules, for example:

```javascript
db.users.createIndex({ normalizedEmail: 1 }, { unique: true });
```

The application then handles duplicate key errors as business conflicts. Case normalization, whitespace trimming, and email rules must be standardized before indexing. A single-field unique index only enforces uniqueness on stored values under the chosen comparison/collation rules; if soft-deleted accounts or multi-tenancy exist, **compound/partial unique indexes** may be needed per policy.

With Redis, `SET email-owner:<email> <userId> NX` sets the key only if absent, making check-and-create on **one key** atomic. However, creating an email mapping key and then creating a user profile under another key becomes a multi-step workflow: you must handle one step succeeding and the next failing, TTL expiration, or failover. Redis does not automatically enforce unique constraints across arbitrary profile fields.

With Cassandra, `INSERT ... IF NOT EXISTS` is a **lightweight transaction (LWT)** for conditional writes, yet that condition applies to the chosen key/partition and carries consensus overhead; it does not turn arbitrary table checks into a global unique index. If email must be unique, design a lookup table/partition by email and a user-creation flow preventing conflicting sources of truth.

With Neo4j, a uniqueness constraint can protect `User.email` if declared. Linking a `User` to an `Order` via a relationship is native to the graph model; rules like “each order belongs to only one buyer” still require appropriate constraints/transactions/logic.

### 2.2. Do Not Mistake Validation for Consistency Guarantees

Checks in DTOs, Bean Validation (`@NotBlank`, `@Positive`), services, or APIs return clear errors, yet **do not replace** final enforcement at write time under concurrency. A rule that must hold strictly requires an atomic enforcement mechanism, or must be explicitly modeled as **eventually consistent** with detection and repair.

For example, `quantity >= 0` should be checked inside the conditional stock-deduction operation; do not read stock first and subtract later. Likewise, `FOREIGN KEY`s do not magically appear when migrating from SQL to MongoDB or Cassandra, so policies for orphaned references, deletions, and replica synchronization are required.

## 3. Transaction Boundaries: How Far Does Atomicity Reach?

A **transaction** is not just “calling several commands in a Java method”. It must answer three questions: which changes succeed or fail together; what state concurrent sessions observe; and what the storage system guarantees after a crash or failover. **Atomicity**, **isolation**, **durability**, and **consistency** must be assessed for the exact configuration and scope.

### 3.1. One Checkout, Multiple Changes

Scenario: create `orders`, insert `order_items`, and deduct `inventory.available`. If all data lives in the same RDBMS, they are normally placed inside **one transaction**:

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
-- Must check updated row count == 1; if 0 then ROLLBACK.

INSERT INTO orders (id, customer_id, created_at, status)
VALUES (:order_id, :customer_id, CURRENT_TIMESTAMP, 'CREATED');

INSERT INTO order_items (order_id, sku, quantity)
VALUES (:order_id, :sku, :quantity);

COMMIT;
```

This is a conceptual example; production code must verify affected row counts, handle exceptions, roll back, and use an appropriate isolation level. `UPDATE ... WHERE available >= ...` combines **checking and mutating** in a single statement to prevent lost updates. With multiple SKUs, define lock ordering, deadlock/retry handling, and out-of-stock conditions.

This boundary covers only **data managed by the same database transaction**. Calling an external payment service, sending an email, or publishing a message does not automatically roll back when the SQL transaction fails.

### 3.2. Practical Boundaries in Each NoSQL System

| System | Common Atomicity / Transaction Scope | Limits to Remember |
| --- | --- | --- |
| **MongoDB** | Modifying **a single document** is atomic; multi-document/collection transactions supported when deployment permits | Multi-document transactions add cost, resource limits, and retries; aggregate-oriented embedding keeps co-changing fields in one document |
| **Redis** | Single command is atomic; Lua scripts/Redis Functions execute atomically over valid keys; `MULTI/EXEC` runs command sequences without interleaving | `MULTI/EXEC` **does not roll back** prior commands if one command fails during execution; in Redis Cluster, multi-key ops are constrained by hash slot; durability depends on persistence/replication |
| **Cassandra** | Writes per primary key; LWT supports conditional compare-and-set; `BATCH` coordinates groups of mutations | `BATCH` is **not** a relational transaction with general isolation/rollback; intermediate states may be observable and partition/consistency level must be evaluated |
| **Neo4j** | ACID transactions for multiple node and relationship changes within the graph database | Transaction scope stays inside the database; writes to Redis, Kafka, or external APIs still require separate coordination |
| **RDBMS** | Multi-table/row transactions with ACID, constraints, and configurable isolation levels | Does not guarantee atomicity with external systems; default isolation and concurrency phenomena vary by RDBMS/config |

**MongoDB:** keeping `order` and all `items` in one document enables atomic updates to order status and embedded details together. However, `inventory` in another document or `account.balance` in another collection is **outside the scope** of a single-document operation. Multi-document transactions can be used, considering contention, timeouts, retries, and cluster setup. If placing an order and accurately deducting stock are required together, you cannot simply call two independent `updateOne()` operations and assume they form a transaction.

**Redis:** `DECRBY stock:P1 2` is itself atomic yet **does not prevent negative balances**. A Lua script can read stock, verify sufficiency, and deduct in a single execution on Redis; if another key must be updated simultaneously, evaluate script scope and hash slots. `WATCH` + `MULTI/EXEC` provides optimistic concurrency control, requiring the application to retry if the transaction aborts due to key modification. Distinguish **execution atomicity** from **durability across power loss or failover**.

**Cassandra:** `orders_by_customer` and `orders_by_id` may be two replicas supporting two read paths. A `BATCH` does not turn all replicas and stock allocation into an RDBMS-style isolated transaction. LWT can help with “reserve only if current state is valid”, but the design must clearly scope the key/partition holding the invariant. Read/write consistency levels affect data visibility; they **do not create foreign keys or cross-aggregate transactions**.

**Neo4j:** an `Order` node, `PLACED` relationship, and related node states can be created and updated inside the same ACID transaction. This demonstrates why “no NoSQL has transactions” is false. Even so, a Neo4j transaction does not cover writing to Redis cache or calling a payment gateway.

### 3.3. Consistency and Transaction Boundaries Are Different Questions

“An atomic operation” does not mean “every client always reads the latest data”, especially with replication, caches, or multi-region deployments. Systems support different consistency levels or mechanisms:

- MongoDB has `readConcern`, `writeConcern`, and session/read-preference options that must be designed alongside read-your-writes needs.
- Redis commonly uses asynchronous primary-replica replication; reading from replicas or failovers can affect observed data and durability.
- Cassandra allows choosing consistency levels per read/write; choices like quorum must be reasoned through alongside replication factor, topology, and repair processes.
- Neo4j supports graph transactions and clustered deployments; applications need proper sessions/transactions/bookmarks and routing policies if causal read-your-writes is required.

Choose consistency levels around **business invariants**. A “recently recommended products” page can tolerate a few seconds of lag; “each item may only be sold while in stock” requires explicit concurrency control at the authoritative data source.

## 4. Design Example: An Order Flow That Prevents Overselling

Suppose an architecture uses MongoDB for orders, Redis for shopping carts, and Cassandra for high-volume read reporting. Carts can expire or be rebuilt; confirmed inventory and order state require stricter rules.

```text
Client
   |
   v
Java CheckoutService
   |-- (1) read cart by key in Redis
   |-- (2) request stock reservation/deduction at authoritative source
   |-- (3) create order with idempotency key, persist status
   |-- (4) publish OrderCreated event via outbox/relay
   +-- (5) update orders_by_customer in Cassandra for reads
```

The diagram shows that **each write arrow may belong to a different transaction boundary**. There is no automatic ACID transaction spanning MongoDB + Redis + Cassandra. Upfront rules must state: which state counts as order accepted, when inventory is reserved, how long reservations hold, how failures between steps (2) and (3) recover, and which steps are safe to retry.

One practical approach is designating **a single authoritative system for inventory and reservations**. Perform the stock sufficiency check and reservation inside that system's atomic unit; every checkout request carries a unique `idempotencyKey`. Persist the outcome durably and use replayable events to update read models. If order creation fails after reserving stock, apply **controlled compensation** or reservation expiration. If events are delivered twice, consumers must process idempotently using `eventId`/data version.

When order, inventory, and outbox data all live in the **same** MongoDB deployment and valid transaction scope, multi-document transactions can be evaluated for grouping internal writes. In multi-system architectures, saga/outbox and idempotency coordinate work; they **do not produce** an instantaneous global commit. Metrics to monitor include orders stuck in pending states, retries, lagging read replicas, expired reservations, and unprocessed events.

## 5. Choosing Boundaries by Aggregate and Access Pattern

In document-oriented design, an **aggregate** can be understood as a cluster of data whose state changes and invariants must be protected together. Embedding `order.items` inside `order` usually makes sense when line items always belong to one order, are read together, and do not require independent updates across the system. Conversely, embedding `product.stock` in every order creates many stock copies and makes correctness hard when multiple buyers order the same SKU.

Decisions to document before writing Java repositories/DAOs:

| Design Question | Why It Directly Affects Code |
| --- | --- |
| What are the dominant queries? | Determines compound indexes, Redis keys, Cassandra partition keys, Neo4j relationship directions |
| Which invariants must hold immediately on write? | Determines unique constraints, conditional writes, Lua/LWT, or database transactions |
| How many documents/keys/partitions/nodes does one business action touch? | Shows whether built-in atomic scope is sufficient |
| How many copies of the same information exist? | Determines event publishing, update ordering, versioning, and drift detection |
| Are stale reads acceptable? | Determines read/write concern, consistency level, cache invalidation, and UX |
| On timeout, can the operation be retried safely? | Determines idempotency keys, deduplication, unknown-outcome handling, and retries |

In particular, **a timeout does not prove an operation failed**: the server may have committed while the response was lost. Thus, a command like “subtract 2 more from stock” is dangerous if the client retries unprotected. Attaching a stable `requestId`, using version conditions, or storing results by idempotency key makes retries safer. Even with driver-managed transaction retries, verify idempotency for any side effects outside the transaction.

## 6. Practical Trade-Offs and Claims to Avoid

**“NoSQL doesn't support `JOIN`”** is overly broad: MongoDB has `$lookup`; link queries are Neo4j's core capability; Cassandra centers on key-based lookups. The right question is whether those link queries are supported efficiently by the system and data model.

**“NoSQL has no schemas or constraints”** is also false: MongoDB supports schema validation and unique indexes; Cassandra has CQL schemas and primary keys; Neo4j has schema constraints. Constraint expressiveness and enforcement scope differ from an RDBMS, particularly for foreign keys and cross-record rules.

**“NoSQL is only eventual consistency, SQL is always strong consistency”** is inaccurate across configurations. Replication, read/write levels, isolation levels, and caching all affect what clients see. Read the guarantees of the system in use and test under real topology.

**“Using transactions solves every failure”** ignores external payments, message brokers, timeouts, retries, and unknown outcomes. Even in an RDBMS, long transactions hold locks and degrade throughput. Narrow transactions to the invariants needing protection and design recovery for the rest.

**“Duplicating data speeds up reads for free”** ignores write amplification, storage cost, late events, and replica divergence. MongoDB embedding, Cassandra query tables, and Redis projections all require update, sync, and rebuild strategies.

## 7. Applying This in Java Implementation

Before writing a `Repository`, `Dao`, or `Service`, describe each operation with the quartet **queries – constraints – atomic boundary – error handling**. For example, for `placeOrder(customerId, items, requestId)`:

1. **Queries:** read cart by key, read price/stock by SKU, write order, and allow lookup by both `orderId` and `customerId`.
2. **Constraints:** `requestId` must not create two orders; quantities must be positive; stock must never go negative; every order must have a valid status.
3. **Atomic boundary:** specify which store holds stock and its atomic update condition; if spanning multiple systems, define intermediate states and compensating actions.
4. **Errors:** classify duplicate key, conflict/failed conditional write, timeout, connection loss, and uncertain commit outcome; retry with backoff only when safe to repeat.

In integration testing, include scenarios where **two concurrent requests order the last remaining unit of an SKU**, the service crashes mid-workflow, requests retry with the same `requestId`, read replicas lag, and consumers receive events twice. Expected results are not merely HTTP status codes, but **preserved business invariants**, recoverable stuck states, and eventual convergence of all replicas per policy.

From an engineering standpoint, relational databases typically offer a unified toolkit for relational joins, declarative constraints, and multi-row/table transactions. NoSQL access opens up specialized read/write models and scaling characteristics suited to specific problems, while requiring Java applications to be more explicit about **query paths, authoritative data ownership, and actual transaction boundaries**. That provides the basis for deciding whether to use one system or combine MongoDB, Redis, Cassandra, and Neo4j in the same architecture.
