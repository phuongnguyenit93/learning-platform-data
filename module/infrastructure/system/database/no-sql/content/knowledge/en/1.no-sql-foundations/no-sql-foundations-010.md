# Suitable Problems, Limitations, and Scenarios Where Relational Systems Should Come First

## 1. Start from the Problem, Not from the Technology Name

NoSQL is an umbrella name for several types of databases that do not center on the relational table model and SQL. A **key–value**, **document**, **wide-column**, and **graph** system differ greatly in storage, querying, distribution, and consistency guarantees. Therefore, "Should we use NoSQL?" is not specific enough; ask **which NoSQL type, for which data, with which queries and constraints**.

Choosing a database is a decision about what the system must do accurately and frequently:

- **Data access:** Does the system usually read by key, fetch an entire entity, filter by multiple conditions, perform joins, or traverse multiple relationship hops?
- **Transaction boundaries:** Does a single business operation need to update multiple records/entities on an "all succeed or all fail" basis?
- **Data invariants:** Do you need foreign keys, unique constraints, balance checks, non-negative stock, or strict processing order?
- **Load and scale:** What are the actual read/write rates, storage volume, growth rate, latency targets, and access-key distribution?
- **Operations:** How does the team handle backups, recovery, auditing, schema migrations, observability, and incident response?

NoSQL is compelling when the data model and access pattern match its specialized strengths. Relational databases (RDBMS) are typically a solid choice when integrity, transactions, and relational queries are central. Large scale or varied data **does not automatically** require switching to NoSQL: many modern relational systems support JSON, indexes, table partitioning, replicas, and scaling suited to large systems.

## 2. Problems Typically Well-Suited to NoSQL

### 2.1. Key-Based Reads/Writes: Key–Value

Suppose an application manages login sessions or a request-rate counter over a short window. The application knows the key to access, wants fast reads/updates of a value, and may need automatic expiration (**TTL**).

Conceptual representation example:

~~~text
session:user-481:device-2 -> { userId: 481, lastSeen: "...", expiresAt: "..." }
rate-limit:api-key-17:minute-2026-11-14T08:30 -> 43
~~~

A key–value store can fit caches, sessions, short-lived tokens, counters, or ephemeral state. However, distinguish **rebuildable data** from **authoritative business data**. If a cache entry is lost, the application can reload it from the primary source; if a payment ledger is lost, the consequences are completely different. TTL, disk persistence policies, replication, and recovery must align with acceptable data loss.

Key–value becomes awkward when the question turns into "filter all customers by three attributes, join contracts, and sum revenue by region," because key lookup does not naturally handle arbitrary filtering and joins.

### 2.2. Reading/Writing an Aggregate Entity: Document

A product catalog has different attribute groups for phones, books, clothing, or appliances. Each product is usually fetched as a whole block for display. Document databases allow representing nested structures fairly close to what the API returns.

~~~json
{
  "productId": "P-104",
  "name": "Wireless Headphones",
  "category": "audio",
  "attributes": {
    "color": "black",
    "batteryHours": 24,
    "noiseCancellation": true
  },
  "variants": [
    { "sku": "P-104-BLK", "color": "black" },
    { "sku": "P-104-WHT", "color": "white" }
  ]
}
~~~

**Embedding data** helps when information is typically read together, object size is bounded, and edits can stay within one document. Each document can then be viewed as an **aggregate**: a unit of data the application manages together.

However, do not default to embedding everything. For instance, putting an entire purchase history into a customer document makes the document grow indefinitely; embedding thousands of reviews drives up read/write costs; duplicating the same price across millions of documents turns a price change into a massive bulk update. Many-to-many relationships or concurrent updates across entities may fit a relational design better.

Document databases can also support secondary indexes, schema validation, and multi-document transactions in certain products. Exact capabilities, guarantee scopes, and costs must be checked per DBMS and configuration; "document" does not automatically mean lacking transactions.

### 2.3. High-Volume Write Streams and Predictable Queries: Wide-Column or Time-Series

For example, each device sends temperature and status readings every few seconds. The application mostly asks: "Fetch device A's data over the last 24 hours," rarely needing ad-hoc joins with multiple business tables.

~~~text
partition key: deviceId + day
clustering key: eventTimestamp
value: temperature, battery, status
~~~

A wide-column model designed around **partition keys**, sort order, and primary queries can handle distributed write loads well. Specialized time-series databases are also worth considering for timestamped data, retention windows, and windowed aggregations.

A vital prerequisite is proper key distribution. If all events pour into a single `"today"` partition, load distribution can fail despite claims of horizontal scaling. Pay attention to partition size, **hot keys / hot partitions**, multi-partition queries, retention periods, compression, compaction, and historical query needs.

If event volume is still modest, flexible SQL querying is needed, or existing relational infrastructure suffices, a time-partitioned table in an RDBMS can be operationally simpler.

### 2.4. Multi-Hop Relationship Queries: Graph

A fraud detection system may need to find accounts sharing devices, shipping addresses, or payment methods across multiple hops. This relationship network is naturally modeled with **vertices**, **edges**, and properties.

~~~text
(Customer A) --uses--------> (Device X)
(Customer B) --uses--------> (Device X)
(Customer B) --pays with---> (Card Y)
~~~

Graph databases merit consideration when queries traverse a variable number of relationship hops or explore paths, communities, or complex connection patterns. Conversely, a "orders belong to customers" relationship and a few ordinary JOINs are not enough reason to adopt a graph store: RDBMSs handle well-structured relationships effectively.

### 2.5. Search Index as a Specialized Component

Full-text search, autocomplete suggestions, relevance ranking, and faceted filtering can be served by a search engine. This is usually a **read-serving index**, updated from the operational database. A search index should not automatically be treated as the source of truth for orders, stock, or payments. If synchronization is asynchronous, search results may lag briefly and the application must handle that case.

## 3. When Should Relational Database Systems Come First?

### 3.1. Business Flows with Multi-Entity Transactions and Strict Invariants

Consider an order placement workflow: creating an order, adding line items, and deducting stock. We want to avoid cases where the order is saved without deducting stock, or two buyers oversell remaining stock.

A relational design can use these tables:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INT NOT NULL CHECK (quantity >= 0)
);
~~~

When processing an order, the application can wrap changes **inside the same SQL transaction**: decrement stock with a conditional UPDATE, check the affected row count, then insert the order and line items; if any step fails, ROLLBACK. Core operation example:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 104 AND quantity >= 2;
-- Must verify updated row count = 1;
-- if 0, ROLLBACK and do not create the order.

-- INSERT INTO orders (...);
-- INSERT INTO order_items (...);

COMMIT;
~~~

This illustrates the principle rather than a standalone production flow: the application still assigns IDs, inspects UPDATE results, handles errors, and chooses an appropriate transaction isolation level. Relational databases natively center on these guarantees through **ACID**, locks/constraints, and concurrency control.

Note an important boundary: a SQL transaction **does not** automatically span an external payment gateway or multiple independent databases. When steps cross network boundaries, the application needs mechanisms such as idempotency, outboxes, sagas, intermediate states, and reconciliation; no database engine makes distributed-systems complexity vanish.

### 3.2. Rich Cross-Relationships and Continuously Evolving Queries

HR, accounting, ERP, or commerce systems typically have shared entities: customers, invoices, products, contracts, branches, approvers. A new reporting request might need to JOIN multiple tables, filter on multiple predicates, and aggregate by period.

Normalized design in an RDBMS keeps shared data in one authoritative place, cuts redundant updates, and expresses relationships clearly via foreign keys. SQL delivers highly flexible joining, aggregation, and business analytics when reporting criteria are not all known upfront.

In document/wide-column stores, designs usually optimize for known query patterns. New queries sometimes require adding indexes, building new projections, or remodeling storage. If ad-hoc JOINs and reporting are core, relational systems generally reduce complexity.

### 3.3. Data Integrity Expressible Directly in the Database

Requirements such as "each email within a tenant scope must be unique," "an invoice line must reference a valid invoice," "quantities must be positive," and "child records cannot be orphaned" align naturally with `UNIQUE`, `FOREIGN KEY`, `CHECK`, and RDBMS transactions.

Some NoSQL engines also offer constraints and validation, though their scope differs. When many referential constraints span a large dataset, manually checking them in application code increases places where bugs and concurrency races can arise.

### 3.4. Stability and Operability Outweigh Switching Models

A relational system should be considered first when:

- The business domain is well-understood, entities are interconnected, and data/traffic fall within relational capacity.
- The team already has migration, backup/restore, monitoring, auditing, and SQL tuning workflows.
- The product needs varied reporting, incident investigation queries, historical auditing, and BI tooling.
- A data correctness error costs far more than read-latency gains on a handful of screens.

Keeping a relational system as the primary source of truth—adding caching or a search index when needed—usually carries lower risk than migrating everything to NoSQL based on speculation about "lots of users."

## 4. Requirement-Oriented Guidance Table

| Prominent Requirement | Option to Evaluate Early | Questions to Verify |
| --- | --- | --- |
| Sessions, cache, rate limiting; key lookup, TTL | Key–value | Is data loss acceptable? Is durable storage required? |
| Entities with varying attributes, usually read as a whole | Document or SQL with JSON | Is size bounded? Are cross-entity updates frequent? |
| Device/time events, heavy writes, fixed-key queries | Wide-column or time-series | Are partitions balanced? How ad-hoc are the queries? |
| Pathfinding and multi-hop relationships | Graph | Is deep traversal truly needed, or do standard JOINs suffice? |
| Orders, stock, wallets, ledgers, rich transaction constraints | Relational | Which invariants must be protected in one transaction? |
| Multi-entity reports, evolving filters | Relational; optionally paired with an analytics warehouse | Real-time data or batch reporting? |
| Full-text search, result ranking | Search index paired with primary store | How much sync lag is acceptable? |

This table is a **starting point for evaluation**, not a rigid mapping rule. A single product can use SQL as its source of truth, key–value for caching, and document/search engines for specialized reads.

## 5. Commonly Misunderstood Limitations and Trade-Offs of NoSQL

### 5.1. "Schemaless" Does Not Mean "Designless"

A schema may not be enforced as fixed table columns, yet data still has a structure expected by code, APIs, and analytics pipelines. If v1 documents store `address` as a string while v2 stores it as an object, every reader must handle both formats or data must be migrated.

NoSQL design still requires field naming conventions, data types, validation, versioning, backward compatibility policies, and handling malformed documents. Flexible schemas help when evolution is controlled, not as a license to store arbitrary data.

### 5.2. Denormalization Speeds Reads but Complicates Writes

Duplicating product names into each order can be **right** when preserving a historical snapshot at purchase time. Yet duplicating active customer status into thousands of documents merely for fast reads risks copies falling out of sync.

Every denormalization must answer: which copy is the source of truth, how are copies updated, how much lag is allowed, and how is drift detected and repaired. Optimizing one read query often shifts cost to writes, synchronization, and maintenance.

### 5.3. Consistency Is a Property of Specific Operations and Configurations

It is inaccurate to say "all NoSQL is eventually consistent" or "all SQL is always strongly consistent in every deployment." A NoSQL product may offer strongly consistent reads within a data scope, multi-document transactions, or tunable consistency levels. Conversely, an SQL application reading from an asynchronous replica can still observe stale data.

Express requirements through observable behavior:

- After a user edits their profile, must **that user** see the new value on the next read?
- When two people buy the last item simultaneously, can the system oversell stock?
- Can search listings lag a few seconds behind source orders?
- When a network zone fails, which operations may fail and which must continue?

**CAP** addresses the trade-off between linearizable consistency and availability during a network partition within the theorem's distributed model. It does not stamp every product with an immutable "CP" or "AP" label across all operations. Beyond network faults, designs also balance latency against consistency during normal operation (often discussed via **PACELC**). When evaluating a DBMS, inspect exact guarantees for replicas, quorums, transactions, isolation levels, and fault handling.

### 5.4. Horizontal Scaling Has Operational and Query Costs

Partitioning data across nodes can increase storage or throughput, yet also introduces challenges: key distribution, hot shards, replication lag, cross-shard queries, network overhead, rebalancing, compaction, consistent backups, multi-region operations, and partial-failure handling.

Never infer "every query is automatically faster" from "supports sharding." For example, a query lacking the partition key may force scanning multiple nodes. Speed must be measured on **real access patterns** with production-like key distribution and dataset size.

### 5.5. Query and Index Capabilities Vary by DBMS

RDBMSs shine at JOINs, GROUP BYs, composite queries, and structured constraints. Some document databases also support aggregations, bounded lookups, compound indexes, and rich queries. Wide-column stores usually require query-driven tables; graph stores optimize traversals; key–value stores optimize key lookups.

Indexes speed up specific reads at the expense of storage and write-time update cost. Verify in practice **which queries can be expressed and well-optimized**, rather than guessing from an SQL/NoSQL label.

### 5.6. Total Cost of Ownership Exceeds Storage Cost

Costs include node/replica counts, IOPS, cross-region data transfer, backups, staging environments, observability, operations staffing, training, incident response, and fixing inconsistent data. Adding another specialized database increases components to monitor and recover, so measured benefits must justify the added complexity.

## 6. Practical Scenarios: Choosing Technology by Business Boundaries

### Scenario A: Online Store Needing Order Placement and Stock Management

**Requirements:** Customers can order multiple items; stock must never go negative; one order has multiple line items; reconciliation, cancellations, and revenue reporting are needed.

**Direction:** RDBMS as primary store for orders, line items, and inventory. Use transactions, conditional stock updates, keys/constraints, and idempotency to avoid duplicate orders. External payment processing requires its own state flow and reconciliation.

**Where NoSQL can complement:** Short-lived cart cache or product search index; distinguish temporary state from confirmed orders. A document database does not automatically resolve inventory contention across multiple orders.

### Scenario B: Multi-Category Product Catalog with Varying Attributes

**Requirements:** Each category has custom attributes; APIs mainly return one product with its specs; variants per product are bounded.

**Direction:** Document storage can fit nested structures and per-product reads. However, if products are part of an SQL-based commerce system, JSON/JSONB columns with appropriate indexes can meet the need without adding another DBMS.

**Points to weigh:** Which attributes are embedded vs. referenced, document size limits, update frequency, multi-criteria filtering, and analytics.

### Scenario C: Collecting Events from a Large Fleet of Devices

**Requirements:** Write-heavy; typically queried by device and time range; keep raw data 30 days then aggregate.

**Direction:** Evaluate wide-column or time-series stores. Design partition keys by device and appropriate time buckets, define TTL/retention, handle late-arriving data, and plan aggregations.

**When relational still wins:** Device count or load is modest, queries change frequently, and the team already runs partitioned RDBMS tables smoothly. There is no gain from adding more systems before real limits appear.

### Scenario D: Detecting Suspiciously Connected Account Rings

**Requirements:** Find chains of accounts sharing devices, cards, or addresses across variable-depth hops.

**Direction:** A graph database can effectively support vertex–edge models and path queries. However, financial transactions may still need SQL as the primary store; the graph serves as an analytical projection synced under explicit rules.

**When relational still wins:** Relationships are only one or two hops deep, data volume is moderate, and JOIN queries already meet latency targets.

### Scenario E: Internal Admin System with Many Report Types

**Requirements:** Users continually request new filters and breakdowns by department, contract, employee, and customer; data needs auditing and consistent links.

**Direction:** RDBMS is usually a strong default. Normalized design, query-driven indexes, materialized views, or an analytics warehouse when needed. If heavy reporting impacts transactional workloads, offload a pipeline to an OLAP system rather than hastily migrating source data to an arbitrary NoSQL store.

## 7. A Single System Can Combine Multiple Storage Models

Choosing "relational or NoSQL" does not have to be an all-or-nothing application-wide decision. An architecture can draw boundaries like this:

~~~mermaid
flowchart LR
    API[Application/API] --> SQL[(SQL: orders, inventory)]
    API --> KV[(Key-value: sessions and cache)]
    SQL --> EVT[Outbox / change events]
    EVT --> INDEX[(Search index / read projection)]
    API --> INDEX
~~~

In this model:

1. **SQL** protects business invariants and holds authoritative state.
2. **Key–value** accelerates rebuildable or short-lived data. The application must handle cache misses or stale entries.
3. **Outbox/events** propagate committed changes to indexes/projections. Consumers must handle duplicates, retries, and lag monitoring.
4. **Search index** serves specialized search patterns; whenever discrepancies arise, source-of-truth rules must be explicit.

A polyglot persistence architecture is only worthwhile when concrete benefits exist. Every extra copy adds sync, monitoring, backup, access-control, and rebuild costs. For small systems, one well-designed and well-indexed RDBMS can meet all initial needs.

## 8. Verifiable Decision-Making Process

### Step 1: Write Down Core Operations Instead of Just Listing Data

For example, in a booking application:

| Operation | Access Criteria | Mandatory Properties |
| --- | --- | --- |
| View venue details | By ID, read frequently | Low latency; cacheable |
| Search venues with filters | Location, price, amenities | Combine filters and sorting |
| Confirm booking | Room ID, time range | Must never double-book |
| Cancel and refund | Booking, payment transaction | Explicit states, reconciliation |
| Revenue reporting | Multiple tables, multiple periods | Reliable numbers, aggregations |

Looking at operations shows: reading venue info fits documents or cache, whereas booking confirmation and refunds have very different transactional demands. You cannot pick a database solely from "venues have many attributes."

### Step 2: List Invariants and Consistency Levels

Write falsifiable statements, such as "one slot must never have two confirmed bookings with overlapping times" or "never confirm a refund twice for the same transaction." Then identify enforcement mechanisms: constraints/indexes, transactions, concurrency checks, idempotency, or compensation workflows. If an invariant spans multiple services, specify the coordination mechanism.

### Step 3: Draw Data Boundaries and Query Paths

For documents, choose **aggregate boundaries** and size limits; for wide-column, choose partition keys and distribution models; for graphs, define edge types and traversal depth; for SQL, define entities, relationships, keys, and indexes. Evaluate both read and write costs, including replica updates.

### Step 4: Benchmark on Representative Data and Load

Run a small benchmark based on real queries: median and p95/p99 latency, throughput, rows/records scanned, write and index costs, key distribution, node-addition impact, and crash recovery time. Compare against a reasonably tuned relational baseline; if the simpler option meets targets, do not introduce new components.

### Step 5: Verify the Operational Lifecycle

Confirm backup/restore mechanisms and recovery drills, schema changes, change auditing, encryption/access control, replica and lag monitoring, managed-service limits, cross-region costs, and drift-remediation plans. These are selection criteria, not afterthoughts left until post-launch.

## 9. Common Wrong Conclusions

| Hasty Conclusion | More Accurate Thinking |
| --- | --- |
| "Big data forces using NoSQL." | Measure load and queries; SQL also has partitioning, replicas, indexes, and scaling options. |
| "NoSQL has no transactions." | Transaction capabilities vary by system and scope; verify guarantees alongside real costs. |
| "Flexible documents need no schema." | Structure remains a contract between data and code, requiring validation and version/migration plans. |
| "Nested data should always live in one document." | Embed only when lifecycles align, data is read together, and size/update costs stay bounded. |
| "Adding replicas speeds up all queries and guarantees fresh reads." | Replicas serve specific goals; reading from async replicas can lag. |
| "Distributed means no need to worry about hot keys." | Partition keys and traffic distribution decide whether load stays balanced. |
| "Picking NoSQL eliminates JOINs and constraints." | Relationship and invariant needs still exist, sometimes shifting into app code or sync pipelines. |
| "One database is enough for everything." | Keeping one sufficient system is often best, yet specialized workloads may justify extra components. |

## 10. Selection Thinking Exercises

Consider the three requirements below and propose **a starting option**, **a risk to measure**, and **a condition that would make you change choices**:

1. An app logs user actions, where each event has type-specific attributes; primarily viewed as event timelines per user and time range.
2. A course marketplace manages students, purchase orders, course access rights, instructors, and revenue reports; daily transaction volume is still modest.
3. A social network needs "friends of friends of friends" recommendations at variable depth, while also managing membership subscription payments.

Reasoning hints: case (1) should evaluate time-oriented event models and partitioning/retention; (2) has rich relationships and transactions, so it typically starts with an RDBMS; (3) can use a graph for deep relationship queries while handling payments with dedicated transactional guarantees. In all three, the final answer depends on measured load, latency targets, and operational capacity.

## Conclusion

NoSQL shines when **primary access patterns, data structures, and scaling needs** match a specialized storage model: key lookups, reading aggregates, distributed event writes, or graph traversal. Key limitations show up in ad-hoc joins, multi-entity updates, integrity constraints, replica management, and operational complexity—varying by product.

When a problem centers on **ACID, transactional correctness, rich cross-relationships, and diverse reporting**, evaluate relational systems first. Choose technologies by business invariants, query patterns, performance numbers, and recoverability, adding NoSQL only where its benefits are clearly demonstrated.
