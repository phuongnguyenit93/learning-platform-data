# Goals for Scalability, Availability, and Data Flexibility

In the NoSQL mindset, the first question is not "should we use MongoDB, Redis, or Cassandra?", but **what traffic volume the system must serve, how it must keep operating when failures occur, and how the data will evolve**. The three goals that commonly lead teams to consider NoSQL are **scalability**, **availability**, and **data flexibility**.

NoSQL is a family of data storage and querying approaches, not a single model. Document, key–value, wide-column, and graph database engines differ greatly in how they distribute data, guarantee consistency, and support queries. Therefore, those three goals are **requirements to evaluate**, not properties that every NoSQL database automatically fulfills.

## 1. Starting from the System Problem

Suppose an e-commerce platform has the following requirements:

- A product catalog growing from a few thousand to tens of millions of items; traffic spikes heavily during promotions.
- Buyers need to browse products and view their shopping carts even when a database server goes down.
- Each product category has different specs: phones have battery capacity, shoes have sizes, and books have authors and ISBNs.
- Orders and payments must enforce strict business constraints, such as never recording the same payment twice.

Do not lump every requirement into "use NoSQL to be faster." Break them down:

| Practical Requirement | Technical Goal | Question to Answer |
|---|---|---|
| Store more data and serve more users | Scalability | Can capacity increase by adding resources or new nodes? |
| Keep serving when a server or availability zone fails | Availability | Which components provide redundancy, fail over automatically, and recover within what timeframe? |
| Add product attributes without constantly altering a shared schema | Data flexibility | Can multiple structures be represented while still controlling data quality and versioning? |
| Keep prices, inventory, and payments accurate | Correctness and consistency | Which invariants must be protected via transactions or synchronization rules? |

The three primary goals can reinforce one another, yet they also create trade-offs. Increasing replica counts can improve fault tolerance, but raises synchronization costs. Partitioning data expands capacity, but makes cross-partition queries harder. Allowing flexible structures speeds up product development, yet demands disciplined schema governance.

## 2. Scalability: Serving Growing Load While Meeting Service Quality

**Scalability** is the ability to increase a system's capacity as data volume, request volume, or processing demand grows. A system scales well when adding resources maintains targets for latency, throughput, and stability under expected load.

### 2.1. Vertical Scaling and Horizontal Scaling

| Scaling Approach | Mechanism | Benefits | Limits to Watch |
|---|---|---|---|
| **Vertical scaling (scale up)** | Increase CPU, RAM, disk, or I/O on the running machine | Simpler regarding data distribution; usually requires fewer application changes | Bounded by hardware limits, high cost of large machines, and a single point of failure |
| **Horizontal scaling (scale out)** | Add more nodes to share data or traffic | Allows incremental resource growth, load distribution, and better fault tolerance when properly designed | Must solve routing, data balancing, synchronization, and network failures |

Many NoSQL engines are designed with horizontal scaling in mind, yet **adding three nodes does not mean throughput triples cleanly**. There are also coordination overhead, networking, indexing, replica writes, hot nodes, and application bottlenecks. An SQL system can also scale horizontally; NoSQL has no monopoly on this capability.

### 2.2. Data Partitioning / Sharding

When a dataset is too large or too busy for one node to handle, the system can split the data into multiple **partitions** or **shards**. Each shard holds a portion of the data; a router or application layer determines where requests go.

```text
                   Application
                       |
                   Data router
                /       |       \
               /        |        \
         Shard A     Shard B     Shard C
       cust 1..    cust ...    cust ...
```

Common strategies:

- **Hash-based partitioning:** hashes a partition key (e.g., `customerId`) and maps it to a shard. Usually distributes data well if the key has high cardinality, though range queries or queries without the key may have to fan out across many shards.
- **Range-based partitioning:** splits by key ranges (e.g., time intervals or ID ranges). Convenient for range queries, yet continuously writing new data into the same range can create a hot node.
- **Geographic or tenant-based partitioning:** places data by region or enterprise customer. Beneficial for data locality and data residency requirements, though uneven load distribution must be handled.

For example, if most cart reads and writes look up by `customerId`, that can be a sensible partition key. Conversely, using a nearly constant value such as `country = "VN"` for most records funnels traffic into very few partitions. Partition key selection must be driven by **access patterns**, key distribution, and growth projections.

> **Key distinction:** Sharding splits *data and load* across multiple nodes. Replication creates *copies* of data, primarily to increase fault tolerance or serve reads. The two techniques can be combined, but they do not substitute for one another.

### 2.3. Read Scaling, Write Scaling, and Storage Capacity Are Three Different Problems

- **High read demand:** May require appropriate indexes, caching, read replicas, or query distribution. Caching works well when a certain update lag is acceptable and cache expiration/invalidation strategies are in place.
- **High write demand:** Must examine the write path, sharding, index update costs, write acknowledgment levels, and contention on hot keys. Adding read replicas does not automatically solve a write bottleneck.
- **Rapid data growth:** Must project real storage capacity including raw data, indexes, replicas, logs, headroom, and backups; also define TTL/archival policies where appropriate.

An unindexed query pattern can force the system to scan huge numbers of documents. Adding more machines in that scenario only masks the problem temporarily; the access model must be optimized first.

### 2.4. Measuring Scalability with Metrics

Do not use server count alone as a metric. A benchmark might set a target such as: "when increasing from 2,000 to 8,000 requests/second, the system maintains **p95 read latency below 100 ms** and an error rate below 0.1%." That is an illustrative target, not a guarantee from any specific NoSQL product.

Important metrics include:

| Metric | Meaning |
|---|---|
| Throughput (requests/s, reads/s, writes/s) | Amount of work completed per unit of time |
| Latency p95/p99 | 95%/99% of requests finish within the respective threshold; reflects tail experience |
| Error rate and timeouts | Fraction of requests failing or taking too long |
| CPU, RAM, I/O, and network utilization | Potential bottleneck locations |
| Storage capacity and data growth rate | Ability to hold data today and in the future |
| Load skew across partitions | Likelihood of *hot partitions*, hot nodes, or uneven distribution |

Evaluation should step up load gradually, observe bottlenecks, add resources, and then verify whether service quality is actually sustained. Beyond average load, test traffic bursts, data scans, and shard rebalancing windows.

## 3. Availability: Maintaining Service When Components Fail

**Availability** describes a system's ability to serve requests when users need it. A database can be very fast under normal conditions yet have low availability if a single machine failure halts the entire service.

### 3.1. Availability Targets Must Be Measurable

A common expression is the percentage of time the service operates during an observation period:

\[
\text{Availability} = \frac{\text{Uptime}}{\text{Total observation time}} \times 100\%
\]

Using a 30-day month as an example, a **99.9%** target corresponds to roughly **43.2 minutes of maximum downtime** per month. Real-world measurement must explicitly define what "available" means: is an open TCP port sufficient, or must read/write requests succeed within deadline?

Distinguish the following:

- **SLI (Service Level Indicator):** a measurable metric, such as the percentage of cart read requests succeeding within 200 ms.
- **SLO (Service Level Objective):** an internal target set on an SLI, e.g., 99.9% of requests meet that condition over a period.
- **SLA (Service Level Agreement):** an agreed service commitment, potentially tied to remedies if missed.
- **RTO (Recovery Time Objective):** the acceptable recovery duration after an incident.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss measured as time elapsed before the incident.

RTO and RPO are goals that must be designed for and verified; merely having a data replica does not prove they are met.

### 3.2. Replication and Failover

A cluster can store the same data across multiple nodes:

```text
                         Application
                            |
                     Cluster endpoint
                            |
                      Primary / Leader
                       /            \
              Replica 1          Replica 2

              (illustrative model)
```

In some systems, a leader accepts writes and propagates changes to replicas; when the leader fails, the remaining nodes can elect or promote a new leader. Other systems use a leaderless model where multiple nodes accept requests. Mechanisms, synchronization levels, and consistency guarantees depend on each product and configuration.

For failover to be effective, test the entire chain: failure detection, role transition decision, routing updates, application reconnection, and handling in-flight requests. If there is only a single entry point or a single deployment zone and that point fails, having multiple replicas behind it is not enough.

### 3.3. Replicas Do Not Replace Backups

Replication helps survive hardware failures and sometimes improves read throughput, yet accidental deletions, application-corrupted data, or erroneous writes are also replicated to replicas. Therefore you need **backups, restore testing, retention policies, and point-in-time recovery if the system supports it**.

Measures to improve availability are typically combined:

1. Distribute replicas across independent machines or fault domains.
2. Monitor node health, replication lag, timeouts, and free disk capacity.
3. Automated failover with safeguards against two nodes simultaneously claiming write leadership (*split brain*).
4. Bounded retries, backoff, timeouts, and **idempotent** writes when duplicate delivery is possible.
5. Independent backups and periodic recovery drills.
6. Graceful degradation: temporarily serving cached data or read-only mode for tolerable features while protecting operations that require strict accuracy.

**Note:** Database availability is only one piece of application availability. DNS, networking, authentication, load balancers, queues, and dependent services can all cause user requests to fail.

## 4. Availability and Consistency: Understanding the Trade-Off Properly

When data resides on multiple nodes, an update takes time to propagate. If the network experiences a *network partition*, nodes in two groups cannot communicate with each other. From this arises a core trade-off of distributed systems.

### 4.1. Reading the CAP Theorem Correctly

CAP consists of:

- **Consistency (C):** in the CAP context, every successful operation observes a consistent state as if there were a single copy, typically expressed as *linearizability*.
- **Availability (A):** every request sent to a non-failing node receives a non-error response, without waiting indefinitely.
- **Partition tolerance (P):** the system continues operating under a handling strategy when part of the network drops or delays messages to another part.

**When a network partition occurs, it is impossible to simultaneously guarantee full C and A as defined by CAP.** A system prioritizing consistency may reject or delay certain requests; a system prioritizing serving requests on all sides may allow replicas to diverge temporarily and reconcile later.

```text
   Node group A      X  network partition  X      Node group B
   [Data v1]                                      [Data v1]
       |                                              |
   New write request                             Read/write request

   Options when unreachable:
   - Reject/block some operations to keep required consistency
   - Or continue serving some operations and accept temporary divergence
```

CAP does **not** say a system must permanently pick two of the three properties at all times; it addresses behavior during a network partition and guarantees on individual operations. Beyond CAP, systems also trade off latency, scalability, cost, and write durability. Do not look solely at a "CP" or "AP" label and conclude a DBMS suits every workload.

### 4.2. Consistency Levels That Applications Actually Experience

| Level or Property | What Can Users Observe? | Suitable Examples or Caveats |
|---|---|---|
| **Strong consistency** | After a successful write, subsequent reads adhere to the defined strong consistency model | Account balances or states needing immediate decisions; often requires weighing latency and availability during faults |
| **Eventual consistency** | After an update, some replicas may return stale data; once updates stop and the system recovers, they converge to the same state | View counts, recommendation data, or information tolerant of bounded staleness |
| **Read-your-writes** | A user reading back sees the exact update they just wrote | Shopping carts and user profiles often need this experience even if other replicas lag |
| **Causal consistency** | Causally related operations are observed in their dependency order | Comment threads and replies that depend on each other |

In practice, a DBMS may allow configuring consistency levels per operation or per session. **You cannot infer consistency guarantees from the NoSQL label alone**; read the database's contract and verify how clients read from replicas.

The concepts **ACID** (transactional properties) and **BASE** (an approach emphasizing availability and eventual consistency) likewise do not form an absolute SQL/NoSQL boundary. Some NoSQL databases support ACID transactions; some SQL databases support asynchronous read replicas and flexible storage types. Identify which invariants must be protected at the single-document, multi-record, or multi-service level.

### 4.3. Example: Display State vs. Payment Transactions

When a user updates their profile avatar, some followers seeing the old avatar for a few extra seconds is usually acceptable. However, if two requests both deduct from the same inventory item or both issue a refund, accepting two unreconciled states can cause business errors.

Therefore, instead of saying "the system must be strictly consistent" for all data, classify **business invariants**: which operations require serialized single-source processing, which may lag on display, which conflicts can be reconciled, and which data requires reading back the version just written.

## 5. Data Flexibility: Models Adapted to Business Evolution

Relational databases typically organize data according to declared tables, columns, and constraints. Certain NoSQL families allow records of the same kind to have different sets of attributes, or allow storage structured to mirror the application's access relationships directly. This helps handle semi-structured data and rapid product iteration.

However, **flexible schema does not mean data needs no schema**. Schema can be expressed in application code, API specifications, validation rules, or database-side validators. Skipping schema governance merely shifts errors from write time to read and processing time.

### 5.1. Four Common NoSQL Model Families

| Family | Data View | Often Suitable For | Trade-Offs to Remember |
|---|---|---|---|
| **Key–value** | Key mapped to value | Sessions, caches, counters, simple key lookups | Querying by attributes inside values can be limited |
| **Document** | JSON/BSON documents and nested structures | Product catalogs, profiles with many variants, application content | Must manage document versioning, indexes, and document size |
| **Wide-column** | Partitions with columns/cells tailored to access patterns | Events, telemetry, large distributed write volumes | Table design is tightly coupled to queries and partition keys |
| **Graph** | Vertices, edges, and relationship properties | Relationship networks, link-based recommendations, path analysis | Not every simple counting or search task needs a graph |

These are **models**, not a rule that "each product belongs to only one category" or a promise of performance. Common examples include Redis (key–value), MongoDB (document), Apache Cassandra (wide-column), and Neo4j (graph); each product has additional capabilities that must be verified.

### 5.2. Example: Product Catalog with Varying Attributes

One way to represent documents in a document database:

```json
{
  "_id": "product-1042",
  "category": "laptop",
  "name": "Laptop A",
  "price": 21990000,
  "currency": "VND",
  "attributes": {
    "ramGb": 16,
    "storageGb": 512,
    "screenInches": 14
  },
  "schemaVersion": 2
}
```

```json
{
  "_id": "product-2050",
  "category": "book",
  "name": "Book B",
  "price": 125000,
  "currency": "VND",
  "attributes": {
    "author": "Author B",
    "isbn": "9780000000002",
    "pages": 320
  },
  "schemaVersion": 2
}
```

Both documents share common fields for search and display, while `attributes` varies by `category`. When adding a new product type, the application can declare validation rules for that type without adding empty columns to every product.

Example MongoDB syntax to look up 16 GB RAM laptops:

```javascript
db.products.createIndex({ category: 1, "attributes.ramGb": 1 });

db.products.find(
  { category: "laptop", "attributes.ramGb": 16 },
  { name: 1, price: 1, attributes: 1 }
).limit(20);
```

The index above illustrates one query pattern. You must examine real data, selectivity, query shapes, write overhead, and execution plans before committing to production indexes. A field existing on only a few product types can also influence index design.

### 5.3. Designing Around How the Application Reads and Writes

In the relational model, normalization generally reduces duplication and helps manage relationships. In a document store, **embedding** data frequently read together can save join queries, though it is not always beneficial.

For instance, the shipping address at checkout time can be stored as a *snapshot* inside the order to preserve history. Conversely, inventory data updated continuously and shared by many orders needs a single consistent point of control; carelessly duplicating inventory counts across many documents easily produces stale or incorrect data.

Key design questions:

- Which data is always read together and shares a similar lifecycle?
- Which data updates frequently or is referenced by many objects?
- What are the DBMS's limits on document size, atomic operations, and transactions?
- Which keys do primary queries filter, sort, paginate, or aggregate on?
- When the model changes, how long will old and new versions coexist?

### 5.4. Flexibility Must Be Paired with Data Governance

A flexible yet controlled design should:

1. **Define required fields and data types:** `price` must be a valid number, `currency` must be explicitly defined, `category` must belong to supported values.
2. **Version the schema:** e.g., `schemaVersion: 2` so reading code knows how to handle older documents.
3. **Deploy backward-compatible changes:** new code can read both old and new versions during transitions; run backfill tools when needed.
4. **Create indexes aligned with real queries:** flexible structure does not eliminate query cost; too many indexes also slow down writes.
5. **Define data lifecycles:** archival, TTL, policy-based deletion, and access control; avoid storing unnecessary sensitive data.
6. **Monitor data quality:** detect documents missing fields, wrong types, anomalies after version rollouts, and deserialization errors.

Flexibility is most valuable when it lowers the cost of product changes **without losing control over correctness**.

## 6. How Do the Three Goals Affect Each Other?

| Design Decision | Scalability | Availability | Data Flexibility | Accompanying Trade-Offs |
|---|---|---|---|---|
| Shard by `customerId` | Helps distribute customer load across nodes | One failed shard can still affect that shard's customer subset | Does not directly change schema | System-wide or multi-customer queries become more complex |
| Create multiple replicas across fault domains | Can offload read traffic | Improves fault tolerance if failover works properly | Does not directly change schema | Increases cost, latency, and consistency complexity |
| Use nested documents for the catalog | Reduces query round-trips to fetch an entity | Can reduce reliance on join queries | Supports differing attribute groups | Documents can grow large and be hard to update when data is shared |
| Cache hot read data | Reduces read load on primary store | Can help serve partial traffic when primary store has issues | Cached values are typically simpler | Stale data, invalidation, cache stampede, and operational complexity |
| Require write acknowledgments from multiple replicas | Can increase per-write overhead | Reduces risk of losing acknowledged writes in some configs | Does not directly change schema | Higher latency or blocked writes when insufficient nodes are available |

No single configuration maximizes all three goals simultaneously. Choose an approach based on the priorities and risk tolerance of each business flow.

## 7. Applying This to a Concrete Architecture

Consider an e-commerce system with three data groups:

| Component | Business Characteristics | Options to Consider | What Must Be Verified |
|---|---|---|---|
| **Product catalog** | Diverse attributes, read-heavy, frequent schema evolution | Document database; optionally paired with a search engine for full-text search | Indexes, filtering/sorting, data freshness, document size |
| **Session / temporary cart** | Key-based access, low latency, expirable | Key–value store; depending on requirements, cache or primary store | Data-loss tolerance, TTL, write durability, behavior on cache loss, and read-your-writes needs |
| **Orders / payments** | Strictly constrained states, requires transactions and auditing | Database with suitable transactions, typically SQL or NoSQL verified for the needed transaction scope | Atomicity, duplicate prevention, consistency, recovery, and audit trails |

```mermaid
flowchart TD
    U[User] --> API[Application / API]
    API --> C[Document-based catalog]
    API --> K[Key-value cart / session]
    API --> O[Transactional order store]
    C -. "replicate / search as needed" .-> S[Search index]
```

This diagram depicts one **design option**, not a mandatory architecture. For a small system, a relational database with JSON columns and caching can meet all requirements at lower operational cost. Only once scale and access patterns become clear is there solid basis to weigh splitting data stores.

Suppose orders and carts live in two separate stores: you cannot assume updating both is a single atomic transaction. The application must design proper state machines, retry/idempotency mechanisms, event emission, or compensating workflows. Increasing architectural flexibility simultaneously complicates cross-component consistency.

## 8. Turning Goals into Selection and Testing Criteria

Before choosing a solution, answer verifiable questions instead of saying "we need it fast, always on, and easy to change schema":

| Category | Questions to Quantify | Illustrative Criteria Example |
|---|---|---|
| Data scale | How many records today, annual growth rate, index and replica overhead? | Storage grows 5x over 24 months |
| Workload | Read/write ratio, peak load, hot keys, critical queries? | Peak 8,000 reads/s and 1,000 writes/s |
| Performance | What are p95/p99 targets for each critical operation? | Product detail read p95 under 100 ms |
| Availability | SLO, fault tolerance scope, and recovery time? | Losing one node does not disrupt catalog reads beyond defined RTO |
| Data loss | What RPO is acceptable? | Confirmed orders require business-approved RPO |
| Consistency | Which features tolerate stale reads? Which must read recent writes? | Catalog allows short lag; payments require strict control |
| Data evolution | How do new attributes appear and must old data be migrated? | Add product types while older app versions still read shared fields |
| Operations | Who manages backups, failover, upgrades, security, and monitoring? | Recovery drills and replication lag alerts in place |

Once criteria are defined, test with **realistic data and access patterns**: load data at projected scale, run read/write traffic, introduce hot keys, sever network connections or stop a node in staging, measure failover latency, test backup restores, and verify reading older document versions.

The numbers in the table are merely examples of how to set targets. Selecting products and configurations is only justified when checked against real system requirements.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "NoSQL is always faster than SQL." | Performance depends on data, queries, indexes, load, hardware, and configuration; either can be fast or slow. |
| "NoSQL automatically scales horizontally." | Sharding capabilities and operations vary across engines; partition key selection and hot-node handling are still required. |
| "Having three replicas means zero data loss." | You must inspect write acknowledgment rules, replication lag, correlated failures, human errors, and backups. |
| "NoSQL is always eventually consistent." | Consistency levels vary by database type, configuration, and operation. |
| "Document databases do not need a schema." | Schema and validation remain necessary, whether enforced in the application or database. |
| "Flexibility means everything should go in one document." | Size limits, concurrent updates, reuse, relationships, and atomicity requirements still apply. |
| "CAP means pick two of three in every situation." | The C/A trade-off in CAP becomes mandatory during network partitions; many other criteria exist outside CAP. |

## 10. Conclusion: Choose Goals First, Technology Second

The NoSQL mindset begins by examining **how data is accessed and changed** in a distributed system:

- **Scalability:** distributing data and load so the system continues meeting throughput, latency, and capacity metrics as scale increases.
- **Availability:** designing redundancy, failover, and recovery so services still meet targets during real failures.
- **Flexibility:** letting data reflect business variety and evolution while retaining validation, versioning, and controlled querying.

These three goals only make sense when tied to **business invariants, consistency levels, cost, and operational capability**. The right database is the one that satisfies measured and verified requirements; whether it carries an SQL or NoSQL label does not replace that design process.
