# Keyspaces, Tables, and Partition-Based Data Organization

## 1. Cassandra Is Not a Relational Database with "Renamed Tables"

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, the Java application practices NoSQL access patterns through MongoDB (document), Redis (key-value), **Apache Cassandra (wide-column)**, and Neo4j (graph). The **Cassandra Foundations** chapter starts from three core questions:

1. What is a **Keyspace**, and how does it control replication?
2. How is a **Table** defined in CQL, and how does it differ from a relational table?
3. How do **partition keys** and **clustering columns** determine how data is distributed and ordered, thereby governing query capabilities?

A common requirement is "display the 30 most recent activities of a customer." If you write arbitrary CQL and try to add indexes later, the application may accidentally scan many partitions or have queries rejected by Cassandra. With Cassandra, you typically must **design tables around access patterns first**, proactively choosing partition keys, clustering keys, buckets, and replication.

### Learning Objectives

By the end of this lesson, you will be able to:

- Explain keyspaces, replication strategies, replication factors, datacenters, and failure domains.
- Write <code>CREATE KEYSPACE</code> and <code>CREATE TABLE</code>, and explain every component of <code>PRIMARY KEY</code>.
- Distinguish **partition key**, **composite partition key**, **clustering columns**, **primary key**, and **regular/static columns**.
- Predict which rows belong to a partition, their clustering order, and whether the read/write paths are efficient.
- Understand how a partition key maps to tokens, replicas, and the coordinator's responsibilities.
- Design tables for queries by tenant/customer/time and select a bucketing strategy to avoid overly large or hot partitions.
- Use Java <code>CqlSession</code> and <code>PreparedStatement</code> to read and write by partition.
- Distinguish consistency level from replication factor, local durability, and backups.
- Identify <code>ALLOW FILTERING</code>, unbounded partitions, unbounded ranges, tombstones, and batch misuse as anti-patterns.
- Build tests for data distribution, ordering correctness, and behavior under data partitioning.

## 2. A Running Business Example

Suppose a system records order activities:

~~~text
tenant-a / cust-01:
  2026-11-29T08:00Z  ORDER_CREATED   ord-101
  2026-11-29T08:05Z  PAYMENT_OK      ord-101
  2026-11-29T08:30Z  ORDER_CREATED   ord-102

tenant-a / cust-02:
  2026-11-29T08:15Z  ORDER_CREATED   ord-201

tenant-b / cust-01:
  2026-11-29T08:20Z  ORDER_CREATED   ord-901
~~~

Read requirements:

- View the 30 most recent events for **one customer within one tenant**.
- Paginate events from oldest to newest or newest to oldest.
- View a customer's activities within a specific month.
- Look up an event by <code>event_id</code> when routing information is known.
- Aggregate total daily orders; this may be **another read model**, rather than forcing it into the list table.

Cassandra fits knowing the **query shape** upfront, reading a bounded set of partitions, and leveraging clustering order. Cassandra does not have general-purpose joins or arbitrary ad-hoc filtering like a relational database in the way applications often expect.

### 2.1. Differences in the Data Model

| Aspect | Typical Relational SQL | Cassandra |
|---|---|---|
| Design starting point | Normalize entities and relationships, optimize with indexes/query plans | Access patterns, partition keys, clustering order, query-specific tables |
| Primary key | Uniquely identifies a row, usually does not determine physical node placement | **Identifies a row and determines data partitioning/ordering** |
| Joins | Can use SQL joins when appropriate | Typically denormalizes/designs separate tables for read paths |
| Querying any field | Has diverse optimizers/indexes depending on RDBMS | Constrained by partition/clustering; secondary indexes have usage conditions |
| Multi-row transactions | Many RDBMS provide broad ACID transactions | Do not assume CQL batch is a multi-partition ACID transaction |
| Scaling | Depends on engine architecture | Cassandra is designed on a distributed architecture with replicas/partitions and scale-out |

Do not assume Cassandra "has no indexes" or "has no transactions": it has secondary indexing, Storage-Attached Indexing depending on version, lightweight transactions (LWT), and batches; however, **those tools have their own limits** and do not turn the data architecture into a traditional RDBMS.

## 3. Foundational Terms to Distinguish

| Term | Meaning |
|---|---|
| **Cluster** | A group of Cassandra nodes collaborating to serve data |
| **Node** | A Cassandra instance storing or serving data according to topology |
| **Datacenter (DC)** | A Cassandra topology unit for placing replicas and choosing consistency scope; not necessarily synonymous with a cloud region in every deployment |
| **Rack** | A group of nodes sharing a failure domain per snitch configuration; affects placement |
| **Keyspace** | Namespace for tables and replication settings |
| **Table** | Schema with columns and a primary key, storing rows across many partitions |
| **Partition** | Group of rows sharing the same partition-key value; a critical unit in distribution and read paths |
| **Partition key** | One or more columns hashed into a token to determine placement |
| **Clustering column** | Column(s) determining row order and row identity within a partition |
| **Primary key** | Set of partition key + clustering columns |
| **Replica** | A node holding a copy of a partition per the replication strategy |
| **Coordinator** | The node receiving a request and routing/coordinating it to replicas |
| **Token** | Value computed from the partition key by the partitioner, used to organize token ranges |
| **SSTable** | Immutable data on disk, created and managed by flushes/compactions |
| **Memtable/commit log** | Write-path components providing in-memory buffering and crash recovery per configuration |

Cassandra does **not** randomly scatter rows by <code>event_id</code> if the partition key is <code>(tenant_id, customer_id, bucket)</code>. Rows with the same partition-key tuple have the same token and are stored in the same logical partition on the replicas for that partition.

## 4. From Java Application to Cassandra Cluster

~~~mermaid
flowchart TD
    A["Java service / CqlSession"] --> B["Coordinator node"]
    B --> T["Partition key token"]
    T --> R1["Replica node A"]
    T --> R2["Replica node B"]
    T --> R3["Replica node C"]
    R1 --> P1["Partition with same key"]
    R2 --> P2["Partition with same key"]
    R3 --> P3["Partition with same key"]
~~~

The diagram illustrates a replication factor of three in one datacenter; it does not assert that the coordinator is always one of the replicas or that the placement algorithm is identical across all cluster configurations.

A request through the Java driver typically involves:

1. The driver selects a coordinator based on topology and routing policy; if a prepared statement has a routing key, the driver can optimize using token-aware routing.
2. The coordinator identifies the replicas responsible for the token/keyspace.
3. The request is coordinated across replicas according to the consistency level.
4. Results or errors are returned to Java.

Having the **same partition key** enables accessing data in the same logical partition, but it does not mean Cassandra stores a single file per partition or that all rows always sit contiguously across every storage layer. Memtables, SSTables, and compaction manage physical data. For the designer, what matters is **key-based routing and locality**.

## 5. Keyspace: Namespace and Replication Policy

A keyspace contains Cassandra tables and defines the **replication strategy/replication factor**. From a relational database mindset, a keyspace may look like a "database namespace," but a major difference is that the replication policy lives at the keyspace level.

Example for a single-DC development environment:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_app
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
~~~

Explanation:

- <code>activity_app</code> is the keyspace name.
- <code>NetworkTopologyStrategy</code> is the replication strategy for datacenter-aware topologies.
- <code>'dc1': 3</code> requests a **replication factor of 3 in the datacenter named dc1**, requiring at least the appropriate number of nodes/failure domains to achieve the intended physical replica placement.
- <code>durable_writes = true</code> enables using the commit log for writes per Cassandra's mechanism; it does **not** automatically mean every ACK has immediately fsynced to disk.

The DC name in CQL must match the actual topology recognized by the Cassandra driver/snitch. Do not copy <code>dc1</code> to production if the cluster uses <code>dc-vietnam-1</code> or other names.

### 5.1. What Boundary Should Determine Keyspaces?

For example, a system might use:

~~~text
activity_app
  ├── activities_by_customer_month
  ├── activities_by_order
  └── activity_counts_by_day

catalog_app
  ├── products_by_category
  └── products_by_sku
~~~

You do not need a separate keyspace for every Java class, every tenant, or every endpoint. A keyspace is a boundary for namespace/replication and operational policy. Creating thousands of arbitrary keyspaces/tables per tenant can turn schema metadata, migrations, and administration into a problem.

In a multi-tenant system, many tenants typically share a schema with <code>tenant_id</code> in the partition key or primary key under a specific isolation strategy. If legal isolation or separate scaling is required, another model can be considered; there is no single universal rule for every product.

### 5.2. Replication Factor Is Not Consistency Level

<code>RF=3</code> means Cassandra places three logical replicas of a partition in the corresponding DC; it **does not mean every write automatically waits for all three replicas to ACK**.

Consistency level is chosen per request—for example <code>ONE</code>, <code>LOCAL_QUORUM</code>, or <code>ALL</code>—depending on scope and use case. RF is the **replica distribution capability**, while CL is the **completion condition for a read/write operation**. Both must also be evaluated alongside placement, failure models, storage sync, and repair.

### 5.3. Multi-Datacenter Keyspace

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_global
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_east': 3,
    'dc_west': 3
};
~~~

This is an example with two DCs, each with RF=3. <code>LOCAL_QUORUM</code> in <code>dc_east</code> does not prove a write has been fsynced in <code>dc_west</code>. Cross-DC replication and network propagation delays must be monitored and verified according to topology and consistency policy.

When changing RF/DCs or cluster topology, you must plan for bootstrap/repair/streaming and verify placement. **Modifying the keyspace schema does not instantaneously create full replica data** on new nodes for all historical records without performing the required operational steps.

### 5.4. Why Not Default to SimpleStrategy?

<code>SimpleStrategy</code> may appear in documentation or single-DC dev setups, but it is generally not recommended for production topologies with racks/DCs that require failure-domain-aware placement. <code>NetworkTopologyStrategy</code> is a more practical foundation when designing for multiple DCs/racks, though proper snitch configuration and node placement are still required.

## 6. CQL Tables: Structured PRIMARY KEY

Suppose you want an activity list by <code>tenant + customer + month</code>, newest first. One schema:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.activities_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_yyyymm int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    order_id text,
    payload_json text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_yyyymm),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

How to read the key:

~~~text
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymm),  <-- COMPOSITE PARTITION KEY
    occurred_at,                              <-- CLUSTERING COLUMN 1
    event_id                                   <-- CLUSTERING COLUMN 2
)
~~~

- The group of three columns inside double parentheses <code>((...))</code> within PRIMARY KEY defines **a composite partition key with multiple components**.
- <code>occurred_at</code> and <code>event_id</code> are clustering columns, defining row identity and order **within a partition**.
- The columns <code>event_type</code>, <code>order_id</code>, and <code>payload_json</code> are regular columns.
- Two rows with the **exact same full primary key** represent the same logical row; another INSERT does not create a separate new row with the same key, but instead writes/upserts the values according to Cassandra semantics (timestamps/conflicts/TTL).

### 6.1. Viewing the Table by Partition

With two customers belonging to the same tenant:

~~~text
Partition: (tenant-a, cust-01, 202611)
  (2026-11-29 08:30:00, event-03) ORDER_CREATED
  (2026-11-29 08:05:00, event-02) PAYMENT_OK
  (2026-11-29 08:00:00, event-01) ORDER_CREATED

Partition: (tenant-a, cust-02, 202611)
  (2026-11-29 08:15:00, event-04) ORDER_CREATED

Partition: (tenant-b, cust-01, 202611)
  (2026-11-29 08:20:00, event-05) ORDER_CREATED
~~~

Rows in the same partition are ordered by the defined clustering order, which is useful for querying the newest events without sorting the entire collection. In practice, traversal/writes and storage tables are more complex than this logical diagram, but queries must obey CQL primary key constraints.

### 6.2. Two Sets of Parentheses: A Common Source of Confusion

Compare:

~~~sql
-- Partition key is user_id; timestamp is a clustering column.
PRIMARY KEY (user_id, occurred_at)

-- Partition key is composite (tenant_id, user_id);
-- occurred_at is a clustering column.
PRIMARY KEY ((tenant_id, user_id), occurred_at)
~~~

If you write:

~~~sql
PRIMARY KEY (tenant_id, user_id, occurred_at)
~~~

then the partition key is **tenant_id alone**, while <code>user_id</code> is a clustering column. That can create an extremely large or hot partition if one tenant has millions of users/events. Missing parentheses around the partition key **completely changes how data is distributed**.

### 6.3. Single-Column Partition Key, Composite Partition Key, and Clustering Columns

| Schema | Partition key | Clustering | Risk or property |
|---|---|---|---|
| <code>PRIMARY KEY (event_id)</code> | event_id | None | Good ID lookup; does not serve lists by customer/time |
| <code>PRIMARY KEY (customer_id, occurred_at)</code> | customer_id | occurred_at | A very active customer can create an unboundedly large partition |
| <code>PRIMARY KEY ((tenant_id,customer_id), occurred_at)</code> | tenant+customer | occurred_at | Isolates tenants, but still has no time bucket |
| <code>PRIMARY KEY ((tenant_id,customer_id,bucket), occurred_at,event_id)</code> | tenant+customer+bucket | occurred_at,event_id | Bounds partition growth per bucket; requires querying multiple buckets for long-term views |
| <code>PRIMARY KEY (tenant_id, customer_id, occurred_at)</code> | tenant_id | customer_id,occurred_at | All customers in the same tenant go into one partition: prone to hotspots |

## 7. Data Distribution by Partition Key and Token

Cassandra typically uses a partitioner such as <code>Murmur3Partitioner</code> to hash the **entire partition key value** into a token. The token determines the logical position on the token ring/ranges and which replica nodes are responsible for storing it.

~~~mermaid
flowchart LR
    A["tenant-a, cust-01, 202611"] --> B["Encode partition key"]
    B --> C["Hash / token"]
    C --> D["Replica placement"]
    D --> E["Node B / rack 1"]
    D --> F["Node D / rack 2"]
    D --> G["Node F / rack 3"]
~~~

This is an illustrative diagram, not specific token values. Cassandra does not hash each clustering key to distribute rows of the same partition across different nodes: the **partition key determines routing**, and clustering keys determine row identity/order within the partition.

### 7.1. Why Are Composite Keys Good for Multi-Tenancy?

If <code>tenant_id</code> is part of the composite partition key along with <code>customer_id</code> and bucket, two tenants that share the same customer ID string will have different partition keys and thus will not collide in the same logical partition.

However, this is not an authorization mechanism: a CQL user with SELECT permission on the entire table can still read another tenant's data if the application permits it; **tenant_id in the key does not automatically enforce authorization**. Tenant scope must be enforced at the application layer and via database permissions.

### 7.2. Even Token Distribution Does Not Mean Even Load Distribution

A partitioner can spread many partition keys relatively evenly, yet a few partition keys receiving hundreds of thousands of requests per second will still create hotspots on their replicas. Good hashing does not automatically split **one hot partition** across multiple other partitions. You must model data around the workload and apply appropriate bucketing/sharding when genuinely needed.

### 7.3. Virtual Nodes and Topology

Cassandra can use virtual nodes (vnodes) to divide token ranges across nodes. Token counts/placement, bootstrap/decommission, repair, and streaming depend on the cluster version and configuration. A Java developer normally does not specify "place data on node 3," but instead chooses the **partition key** and lets replication/topology handle placement.

## 8. Clustering Columns: Ordering and Query Boundaries Within a Partition

With the table:

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymm),
    occurred_at,
    event_id
)
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)
~~~

Cassandra can return the newest events in **one partition** in the stored clustering order. Query:

~~~sql
SELECT occurred_at, event_id, event_type, order_id
FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'cust-01'
  AND bucket_yyyymm = 202611
LIMIT 30;
~~~

This is a well-aligned access path because **all partition key components are provided** and the returned row count is bounded.

If you want to read after a timestamp within the partition:

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'cust-01'
  AND bucket_yyyymm = 202611
  AND occurred_at >= '2026-11-20T00:00:00Z'
LIMIT 30;
~~~

CQL supports clustering conditions according to key/order rules, generally requiring preceding clustering columns to be suitably constrained before applying a range on a later column. Do **not** assume you can put arbitrary ranges on any clustering column and expect Cassandra to index them automatically.

### 8.1. What Does a Second Clustering Column Do?

If two events share the same <code>occurred_at</code>, <code>event_id</code> distinguishes the rows and acts as a tie-breaker. If you omit event_id from the primary key, two events occurring at the exact same timestamp in the same partition can overwrite the **same logical row**, losing the ability to store both as independent events.

This matters with BSON/Java timestamps at millisecond precision: multiple events can share the same timestamp. You can use a stable UUID (e.g., the event ID), or a <code>timeuuid</code> when requirements and ID generation fit. Do not assume every UUID has chronological ordering; random UUIDs do not encode time order.

### 8.2. Clustering Order Is Chosen at Table Creation

~~~sql
WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

Clustering order direction affects which queries are most efficient. CQL allows certain ORDER BY reversals that match the schema, but it does not provide unbounded arbitrary sorting like a relational query engine. If you need a completely different order by status or event_type, you may need a **separate query table** rather than just adding <code>ORDER BY status</code> and expecting Cassandra to handle it.

### 8.3. In-Partition Range vs. Cluster-Wide Range

A filter like <code>occurred_at >= T</code> works well after locating a single partition. By contrast, a requirement like "all events of all users since time T" is a different read path: without a partition key, it can require wide scanning/scatter-gather. Cassandra typically needs a dedicated table (e.g., sharded/bucketed timelines, summary tables, or a separate analytics pipeline) for that use case.

## 9. Create Tables Around Queries, Not Just Entities

A Cassandra table is typically designed to serve a specific group of queries. For example:

| Query | Suggested table | Partition key | Clustering |
|---|---|---|---|
| Activities by customer and month | activities_by_customer_month | (tenant, customer, month) | occurred_at DESC, event_id DESC |
| Activities by order | activities_by_order | (tenant, order_id) or add bucket if needed | occurred_at DESC, event_id DESC |
| Daily order stats | daily_order_counts | (tenant, day, shard/segment if needed) | counter/read model type depending on solution |
| Read one event by ID | events_by_id | event_id (may include tenant) | None or relevant key columns |

Data about the same event may be written to **multiple denormalized tables** to satisfy multiple read paths. This increases write amplification and creates a requirement for **cross-table consistency**. Cassandra does not automatically provide a SQL-like global transaction for business copies maintained by the application.

### 9.1. Why Not Build One Generic Table for Every Query?

If you define:

~~~sql
CREATE TABLE generic_events (
    event_id uuid PRIMARY KEY,
    tenant_id text,
    customer_id text,
    occurred_at timestamp,
    event_type text
);
~~~

this table is suited for lookups by <code>event_id</code>. A query for "the 30 newest events for a customer" lacks the partition key event_id, so it will not automatically be efficient. Adding too many secondary indexes does not necessarily solve sort/range patterns at high volume either.

### 9.2. Read Models Are a Deliberate Engineering Choice

When replicating events into <code>activities_by_order</code> and <code>activities_by_customer_month</code>, you must define:

- Where is the source of truth?
- Who writes the tables and in what order?
- If writing table A succeeds and table B fails, how do replay/repair work?
- Is the event ID stable for idempotent re-writes?
- Are TTL/retention settings identical across tables?
- When schemas change, how are migrations/rebuilds versioned?

If MongoDB stores Orders + an outbox as the source, Cassandra can act as a **projection** rebuilt from the event stream. However, that holds only if source events, retention, and the replay path are thoroughly verified.

## 10. Partition Sizing: How Wide Is Too Wide?

A partition comprises all rows with the same partition key. Choosing a partition key that is too coarse lets rows accumulate without bound, leading to large partitions often accompanied by:

- More data processed during reads, compaction, and repair.
- Hot partitions when many writers/readers hit the same key.
- Tombstone scanning and GC pressure under heavy TTL expiration or DELETEs.
- Unstable latency when paginating through a massive partition.
- Reduced ability to spread one partition's load across multiple replicas.

There is no single "best partition size" that applies to every deployment. Operational guidelines commonly advise avoiding partitions of hundreds of MiB or larger, but **actual targets must be measured** based on row size, row count, tombstone density, workload, Cassandra version, and storage configuration.

### 10.1. Illustrative Calculation

Suppose a customer generates 300,000 events/day, each event corresponding to 1 KiB of logical data.

\[
300\,000 \times 1\text{ KiB} \approx 293\text{ MiB/day}
\]

If the partition key is only <code>(tenant_id, customer_id)</code>, data will accumulate across days. If bucketed by month, a high-activity month can reach nearly 9 GiB of logical data even before layout/index/overhead; that is still huge.

Bucketing by day slows the growth of **a single** partition, though in this extreme-customer example 293 MiB/day may still be too large. You may need hourly buckets or controlled sharding depending on the workload.

This is only a logical capacity estimate. Do not multiply directly by RF to deduce partition size on a single replica; RF affects total cluster storage, while compression, SSTable format, and overhead can change physical measurements.

### 10.2. Time-Based Bucketing

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymm),
    occurred_at,
    event_id
)
~~~

Advantages:

- Partitions do not grow indefinitely if each time window holds bounded data.
- Retention by bucket/TTL policy is straightforward to implement.
- Queries within one month target a single partition.

In return, fetching the 30 newest events **across three months** requires Java to query multiple month partitions in a controlled order and merge results using timestamp and event ID. Do not write CQL filtering only by <code>tenant_id</code> and expect the server to scan months automatically.

### 10.3. Too-Small Buckets Also Have a Cost

If you bucket by minute for low-activity customers, the system will produce vast numbers of tiny partitions, and historical queries must open many partitions. Buckets must balance:

- Write rate per entity.
- Ratio of latest reads vs. historical reads.
- Retention.
- Number of partitions allowed per request.
- Concurrency/hotspot level.
- Compaction/repair overhead and small-partition counts.

### 10.4. Adding a Shard to the Partition Key When Needed

A model for ultra-hot customers:

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymmdd, shard_id),
    occurred_at,
    event_id
)
~~~

<code>shard_id</code> can be computed deterministically from the event ID or a load-spreading rule. However, querying all events for a customer/day will require fanning out across shards and merge-sorting, increasing network, CPU, and complexity.

**Do not add sharding to "scale" without designing the read path.** The goal is to reduce hotspots and cap partition size within an acceptable fan-out budget. For logic that cannot miss events, you must know the exact set of shards to scan.

## 11. Primary Key Determines Correctness and Idempotency

In Cassandra, <code>INSERT</code> typically has key-based upsert semantics: the same primary-key tuple does not create two independent rows. This matters when an event consumer reprocesses events.

Example:

~~~sql
INSERT INTO activity_app.activities_by_customer_month (
    tenant_id,
    customer_id,
    bucket_yyyymm,
    occurred_at,
    event_id,
    event_type,
    order_id
) VALUES (
    'tenant-a',
    'cust-01',
    202611,
    '2026-11-29T08:30:00Z',
    7b69022e-8f5b-4b64-b4e6-19248df672c9,
    'ORDER_CREATED',
    'ord-102'
);
~~~

If retried with the **same key and same payload** under appropriate semantics/liveness, the final row may remain identical. However, never automatically assume every Cassandra retry is idempotent: write timestamps, TTL, counter increments, list operations, and external side effects can alter outcomes.

### 11.1. Duplicate Event IDs Across Different Partition Keys

If a consumer receives the same event but computes <code>bucket</code> from processing time rather than event time each run, two replays may write into **two different partitions**. In that case, having <code>event_id</code> in the clustering key is not enough to prevent system-wide duplicates.

Better:

~~~text
partition bucket = bucketFrom(event.occurredAt)
event_id = stable ID of the original event
tenant/customer = from the verified source data
~~~

If the source data allows changing <code>occurredAt</code> or customer, you need migration/rewrite rules to maintain consistency across read models.

### 11.2. Concurrency on the Same Row

Two writers writing the same primary key with different payloads resolve via Cassandra's timestamp/conflict rules, which is not optimistic locking. If you need conditional uniqueness or state transitions on an appropriate row/partition, evaluate **lightweight transactions** such as <code>IF NOT EXISTS</code>/<code>IF</code> and their Paxos/CAS cost, rather than performing a read-then-unconditional-insert.

### 11.3. Do Not Confuse PRIMARY KEY with Cross-Table UNIQUE Constraints

<code>PRIMARY KEY (event_id)</code> protects identity within **that table** per Cassandra semantics. It does not enforce event ID uniqueness across other projection tables, and Cassandra has no RDBMS-style foreign key mechanism between tables. Cross-table invariants must be designed at the appropriate ownership/workflow layer.

## 12. CQL Queries Matching the Partition Key

For <code>activities_by_customer_month</code>, an efficient query typically supplies the full partition key:

~~~sql
SELECT occurred_at, event_id, event_type, order_id
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
LIMIT ?;
~~~

To fetch a specific event inside the partition, constrain the clustering keys as well:

~~~sql
SELECT event_type, order_id, payload_json
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

You must use the exact data types in prepared statements: bucket is <code>int</code>, timestamp is <code>timestamp</code>, and event ID is <code>uuid</code>. Do not turn everything into strings and expect Cassandra to auto-cast for every command.

### 12.1. Queries That Do Not Match the Partition Key

Invalid examples for the current access pattern:

~~~sql
-- Does not provide the full partition key, so it is not
-- a single-partition routed read as required.
SELECT * FROM activity_app.activities_by_customer_month
WHERE event_type = 'PAYMENT_OK';

-- Providing only tenant is insufficient for the three components
-- of the composite partition key.
SELECT * FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a';
~~~

Cassandra may reject such queries or require special indexing/filtering mechanisms. Do not add <code>ALLOW FILTERING</code> to turn them into production APIs without evaluating scale and proper data modeling alternatives.

### 12.2. Ranges on Clustering Columns and Ordering Constraints

A query with the full partition key and a range on the first clustering column usually works well:

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'cust-01'
  AND bucket_yyyymm = 202611
  AND occurred_at >= '2026-11-20T00:00:00Z'
  AND occurred_at < '2026-12-01T00:00:00Z'
LIMIT 100;
~~~

Constraints across multiple clustering columns follow key order, equality/range rules, and CQL limits. Do not assume you can write any arbitrary filter combination on clustering columns and keep an efficient query.

### 12.3. Why Avoid SELECT * in Endpoints?

A row may contain a large <code>payload_json</code>, extra fields, or sensitive data. <code>SELECT *</code> makes Java load more than needed; replace it with an explicit column list and paginate as required. CQL column projection does not make server reads free, but it reduces payload size and deserialization when not every field is needed.

### 12.4. CQL ORDER BY Is Not a Global Sort

<code>ORDER BY</code> in Cassandra is designed around clustering order within a partition when constraints are satisfied. A requirement for "all events across the entire cluster newest first" cannot simply add <code>ORDER BY occurred_at DESC</code> on an arbitrary table and expect the same cost as sorting one partition. Design an appropriate read model or use a dedicated analytics pipeline.

## 13. Java CqlSession: Connection and Lifecycle Management

Java applications should use **Apache Cassandra Java Driver 4.x** with the <code>com.datastax.oss.driver.api</code> package shown in the examples below. Vendor/artifact names and supported branches may vary by project, server version, or managed environment; verify compatibility at deployment time.

Illustrative Maven dependency:

~~~xml
<dependency>
    <groupId>com.datastax.oss</groupId>
    <artifactId>java-driver-core</artifactId>
    <version>4.17.0</version>
</dependency>
~~~

This version is an **example from the 4.x line**, not to be taken as the latest release. Check dependency management, driver compatibility with the Cassandra server, JDK, and organizational security requirements before choosing.

### 13.1. Creating a CqlSession

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class CassandraHello {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build()) {

            session.execute(
                "SELECT release_version FROM system.local")
                .forEach(row -> System.out.println(
                    row.getString("release_version")));
        }
    }
}
~~~

For production, host/port, local datacenter, auth provider, TLS, and driver parameters are managed via secure configuration rather than hardcoded. <code>withLocalDatacenter("dc1")</code> must match the real DC name; a wrong value can prevent selecting suitable nodes or cause bad routing.

<code>CqlSession</code> is designed to be **shared across threads**, managing connection pools and topology metadata. Do not create a new session per HTTP request; initialization involves handshakes, discovery, and establishing connections to nodes.

### 13.2. CqlSession Bean in Spring

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.net.InetSocketAddress;

@Configuration
public class CassandraConfiguration {

    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build();
    }
}
~~~

In real projects, externalize properties and security configuration. If using **Spring Data Cassandra / Spring Boot Cassandra auto-configuration**, do not arbitrarily declare an extra CqlSession when the framework already creates one; you could end up with two pools, two different DC configurations, or ambiguous bean injection. Keep ownership clear: Spring closes the bean once at shutdown, and repositories never call <code>session.close()</code> after operations.

### 13.3. The Driver Does Not Create Transactions Across MongoDB or Redis

A <code>CqlSession</code> only manages Cassandra connections and queries. It does not share transactions with MongoDB <code>MongoClient</code>, Lettuce RedisClient, or Neo4j Driver. If a Java service writes to multiple stores, you must clearly establish the source of truth, outbox/eventual synchronization, idempotency, and reconciliation.

## 14. Prepared Statements: Writing Composite Partition Keys Correctly

Prepare the CQL INSERT once and reuse the prepared statement; never concatenate strings containing user values:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

import java.time.Instant;
import java.util.UUID;

PreparedStatement insert = session.prepare(
    "INSERT INTO activity_app.activities_by_customer_month " +
    "(tenant_id, customer_id, bucket_yyyymm, " +
    "occurred_at, event_id, event_type, order_id, payload_json) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)");

BoundStatement statement = insert.bind(
        "tenant-a",
        "cust-01",
        202611,
        Instant.parse("2026-11-29T08:30:00Z"),
        UUID.fromString("7b69022e-8f5b-4b64-b4e6-19248df672c9"),
        "ORDER_CREATED",
        "ord-102",
        "{\"source\":\"orders\"}")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
~~~

This example assumes keyspace <code>activity_app</code> has <code>RF=3</code> in a healthy local DC; <code>LOCAL_QUORUM</code> on a standalone dev Cassandra node configured with RF=1 does not carry the same availability semantics.

### 14.1. Bind Values with Exact Data Types

| CQL type | Typical Java Driver 4.x API | Notes |
|---|---|---|
| <code>text</code> | <code>String</code> | UTF-8 encoding, normalize keys |
| <code>int</code> | <code>int</code>/<code>Integer</code> | YYYYMM bucket matching formula |
| <code>bigint</code> | <code>long</code>/<code>Long</code> | Avoid overflow and type mismatch |
| <code>timestamp</code> | <code>Instant</code> | Millisecond precision, UTC rules |
| <code>uuid</code> | <code>UUID</code> | Keep stable ID across retries |
| <code>timeuuid</code> | <code>UUID</code> with valid UUID version 1 | Do not assume UUID v4 is a timeuuid |
| <code>boolean</code> | <code>boolean</code> | Handle null with boxed types |
| <code>blob</code> | <code>ByteBuffer</code> | Do not arbitrarily convert binary to string |

Prepared statements inform the driver of schema/bind markers and can enable token-aware routing when the routing key is known from partition key components. Do not assume "prepared = every query is fast" if CQL still accesses an overly wide partition or lacks routing keys.

### 14.2. Deterministic Bucket Calculation

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.YearMonth;

static int monthBucket(Instant occurredAt) {
    YearMonth month = YearMonth.from(
            occurredAt.atZone(ZoneOffset.UTC));

    return month.getYear() * 100
            + month.getMonthValue();
}
~~~

Use the **event timestamp from the source** rather than <code>Instant.now()</code> in the consumer so retries/replays do not change the partition key. If the business uses local dates in a specific timezone, define the zone and contract explicitly instead of implicitly relying on the JVM timezone.

### 14.3. Primary Key Components Must Not Be Missing or Null

Every primary key component must be validly supplied per Cassandra rules. Do not design a partition key containing optional fields that are frequently null. For data missing tenant/customer or timestamp, you need validation or an explicit fallback flow at the application layer; otherwise, writes may fail.

### 14.4. Why Not Concatenate CQL Strings?

Wrong:

~~~java
// Do not do this: user input becomes part of CQL.
String cql = "SELECT * FROM activity_app.activities_by_customer_month "
        + "WHERE customer_id = '" + userInput + "'";
~~~

Aside from injection/escaping risks, this query also lacks the full partition key. Use prepared statements and whitelist any application-determined fields/operators. Bind markers are for **values**, not arbitrary substitution of table names, column names, or CQL clauses.

## 15. Java: Reading a Partition in Clustering Order

Prepared SELECT:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement recent = session.prepare(
    "SELECT occurred_at, event_id, event_type, order_id " +
    "FROM activity_app.activities_by_customer_month " +
    "WHERE tenant_id = ? AND customer_id = ? " +
    "AND bucket_yyyymm = ? LIMIT ?");
~~~

Execution:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

BoundStatement bound = recent.bind(
        "tenant-a", "cust-01", 202611, 30)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM);

ResultSet rows = session.execute(bound);

for (Row row : rows) {
    System.out.println(
        row.getInstant("occurred_at") + " " +
        row.getUuid("event_id") + " " +
        row.getString("event_type"));
}
~~~

Because the table has <code>CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)</code>, querying within one partition takes advantage of the defined order without Java having to fetch all events and sort them.

**Note:** Synchronous <code>ResultSet</code> may fetch additional pages as you continue iterating depending on driver/paging settings. Do not pour millions of rows into a List when an endpoint only needs 30 rows. <code>LIMIT 30</code> and column projection help bound the read path for the use case.

### 15.1. Why Are Buckets Not Scanned Automatically?

<code>monthBucket</code> is part of the partition key. To read 30 events across months, Java must know which buckets to check. A simple strategy:

1. Query the current month's bucket, newest first.
2. If fewer than 30 rows are returned, query the previous month.
3. Stop once 30 rows are reached or the bucket/retention limit is hit.
4. If fanning out in parallel, merge-sort deterministically by <code>occurred_at, event_id</code>.
5. Design a response cursor carrying the bucket and position needed to resume pagination.

You cannot simply add <code>WHERE bucket_yyyymm >= 202601</code> while omitting the remaining components of the composite partition key and expect a partition-local query to materialize.

### 15.2. Multi-Bucket Queries and Capacity Limits

Querying 24 months per request can generate 24 partition reads, not counting retries and multiple shards. Clearly define:

- Maximum number of buckets per API call.
- Time range supported by the product.
- p95/p99 latency when buckets are empty.
- Value of a precomputed timeline or summary table for continuous use cases.
- How late-arriving events belonging to older buckets are handled.

If users need analytics across entire histories/tenants, offload to an analytical workload instead of turning Cassandra's query path into a full scan.

## 16. Java Paging: Page Size vs. LIMIT and Cursors

In the Cassandra Java Driver, **page size** typically controls how many rows are fetched per page from the server, whereas CQL <code>LIMIT</code> caps the total number of rows returned by the query.

~~~java
BoundStatement query = recent.bind(
        "tenant-a", "cust-01", 202611, 100)
    .setPageSize(25);

ResultSet results = session.execute(query);

// Process rows via streaming/paging; iterating through the entire
// ResultSet may trigger additional requests to the server.
for (Row row : results) {
    // Process a row; stop once requirements are met.
}
~~~

This example only illustrates the two bounds; it does not provide a complete API paging-state persistence pattern. When building a cursor API, use the driver version's paging-state interface/codec, validate the token, and bind it to the **same statement, bind values, and policy**; never accept untrusted paging state and apply it to a different query.

### 16.1. Paging State Is Not an Immutable Data Snapshot

When inserts, updates, or deletes occur between pages, results can shift depending on consistency level, timestamps, tombstones, and driver semantics. Never promise "an exact consistent snapshot" solely because you use paging state. If strict completeness is required, define watermarks, upper-bound timestamps, reconciliation, or persist ID lists according to an appropriate workflow.

### 16.2. Do Not Count the Entire Collection Just for Page.total

Unlike many RDBMSs, Cassandra does not optimize <code>COUNT(*)</code> across an entire table in the way developers often expect. It may have to scan large amounts of data, especially without a partition restriction. For infinite scroll, use <code>hasNext</code>/paging state; if a total count is required, consider a dedicated counter table, precomputed aggregation, or a suitable analytical system.

## 17. Java Async and Controlled Batch Requests

Java Driver 4.x provides async APIs such as <code>executeAsync()</code> returning <code>CompletionStage&lt;AsyncResultSet&gt;</code> in appropriate contexts. Async does not make queries faster on its own if Cassandra is hot or fan-out is excessive. When scanning multiple buckets/shards:

- Cap in-flight requests using a semaphore or concurrency budget.
- Use an overall deadline instead of waiting indefinitely.
- Do not block the driver's event loop with heavy business processing.
- Cancel or discard results no longer needed per driver semantics.
- Monitor overloaded coordinators, timeouts, and p99 latency.

Pattern separating the call path:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

CompletionStage<AsyncResultSet> pending =
        session.executeAsync(bound);
~~~

Do not treat the returned future as an already-ready result. When composing multiple futures, bound concurrency and retain sufficient correlation information to detect partial failures.

### 17.1. Cassandra BATCH Is Not a Speedup Tool for All Writes

CQL supports batch statements, but **multi-partition logged batches** generally add coordination overhead; they are not an arbitrary bulk-insert accelerator. Single-partition batches have specific use cases, and logged batches assist distribution atomicity within Cassandra's supported guarantees, but they **do not provide full isolation like a multi-row/multi-partition SQL ACID transaction**.

If you need to write hundreds of thousands of independent events, you typically need prepared statements + bounded asynchronous concurrency or policy-based batching rather than stuffing everything into one giant logged batch.

## 18. Consistency Levels Relative to RF and Application Queries

With RF=3 in a single DC, the levels behave as follows:

| Consistency Level | Simplified semantics | Trade-off |
|---|---|---|
| <code>ONE</code> | One eligible replica acknowledges | Favorable availability/latency; higher chance of stale reads |
| <code>LOCAL_ONE</code> | One replica in the local DC | Useful in multi-DC setups to keep read/write paths local |
| <code>LOCAL_QUORUM</code> | Majority of replicas in the local DC (RF=3 → 2) | Balances safety/availability under the failure model |
| <code>QUORUM</code> | Quorum across the relevant replication scope | Can incur cross-DC latency in multi-DC clusters |
| <code>ALL</code> | All replicas in the relevant scope must acknowledge | Low tolerance for unavailable replicas |
| <code>SERIAL</code>/<code>LOCAL_SERIAL</code> | Used in the serial/LWT phase per supported mechanism | Not a substitute for normal read/write CLs |

**RF=3 does not mean every request waits for 3 replicas.** The driver/CQL can specify CL per statement or execution profile, and the policy must match business requirements.

### 18.1. The Quorum Formula and Its Boundary Conditions

In many scenarios within the same replication scope, the quorum intuition is:

\[
R + W > RF
\]

where R and W are the numbers of replicas required to acknowledge reads and writes, and RF is the number of replicas. With RF=3, <code>R=2, W=2</code> satisfies quorum overlap. However, do not turn this formula into a promise of **absolute linearizability** in all cases, because Cassandra uses last-write-wins timestamps, concurrent writes, read repair/replica health, and LWT mechanisms with different CAS semantics. Choose CL according to business needs and test real races/partitions.

### 18.2. CL Does Not Determine Local Fsync Timing

Cassandra has a commit log with sync modes such as periodic or batch depending on version and configuration. <code>LOCAL_QUORUM</code> defines how many replicas must ACK; it **does not directly guarantee two replicas have fsynced to storage devices**. For very strict RPO, evaluate commitlog_sync, replica placement, backups, and fault-injection tests together.

### 18.3. Do Not Hard-Wire LOCAL_QUORUM for Every Request

A projection replayable from a primary source has different requirements than unrecoverable origin data. For an eventual read model, <code>LOCAL_ONE</code> or another setting may be suitable if stale reads are acceptable; for more critical data, quorum may fit. Weigh fault tolerance, latency, and workload rather than following a "quorum is always right" mantra.

## 19. Write Path: Commit Log, Memtable, and SSTable

Logical diagram:

~~~mermaid
flowchart TD
    A["Write reaches replica"] --> B["Commit log"]
    A --> C["Memtable"]
    B --> D["Crash recovery if needed"]
    C --> E["Flush"]
    E --> F["Immutable SSTable"]
    F --> G["Compaction and cleanup"]
~~~

Cassandra typically writes mutations to the commit log and memtable; later, the memtable is flushed to an SSTable. Compaction reorganizes SSTables and cleans up obsolete data and tombstones when safe to do so.

**Do not interpret** an acknowledged CQL command as meaning all SSTables were immediately flushed. Conversely, not yet flushing to an SSTable does not necessarily mean data is lost if the commit log or replicas can recover it per configuration.

### 19.1. Commit Log Sync Is a Server Configuration

The Java driver does not directly change <code>commitlog_sync</code> or storage barriers per regular request. To claim specific durability guarantees after power loss, inspect server configuration, storage hardware, and replication/failover rather than inferring it from a successful <code>session.execute()</code>.

### 19.2. Compaction Is Not Backup

Compaction merges SSTables and removes obsolete data; it does not provide an independent backup against accidental deletions or cluster-wide failure. Snapshots, incremental backups/archives, and restore drills are essential if data cannot be rebuilt from a source.

### 19.3. Write Behavior Is Upsert, Not Append-Only INSERT

When writing to the same primary key, fields may be overwritten according to timestamp and conflict rules. Cassandra does not enforce relational-style foreign keys or unique constraints on non-key business fields outside primary-key logic. Business invariants must be carefully designed using LWTs or an appropriate authoritative data source.

## 20. TTL, DELETE, and Tombstones

Cassandra supports TTL to automatically expire data over time. Illustrative example:

~~~sql
INSERT INTO activity_app.activities_by_customer_month (
    tenant_id, customer_id, bucket_yyyymm,
    occurred_at, event_id, event_type
) VALUES (
    'tenant-a', 'cust-01', 202611,
    '2026-11-29T08:30:00Z',
    7b69022e-8f5b-4b64-b4e6-19248df672c9,
    'ORDER_CREATED'
) USING TTL 2592000;
~~~

<code>2592000</code> is roughly 30 days in seconds, not "one calendar month" in a specific timezone. TTL applies per write/cell semantics, which can cause fields to expire at different times if overwritten unevenly. Cassandra uses **tombstones** to represent deleted or expired data so deletions converge across replicas.

### 20.1. Tombstones Do Not Disappear Immediately

Tombstones must be retained and propagated appropriately until Cassandra can safely purge them via compaction and safety conditions. Running frequent DELETEs or TTLs does not immediately free disk space.

In partitions with many tombstones, queries may have to scan past many markers, increasing read cost and triggering warnings or latency spikes. Measure <code>tombstone scans</code>, partition sizes, GC grace/repair status, and compaction metrics per version.

### 20.2. gc_grace_seconds Is Not Just a "Cleanup Wait Time"

Parameters like <code>gc_grace_seconds</code> govern keeping tombstones long enough so an offline replica does not resurrect deleted data under certain conditions. Arbitrarily shortening it to save disk space introduces the risk of **zombie data** if repair and failure models are not controlled.

### 20.3. TTL Does Not Replace Expiration Checks in Authorization

If Cassandra holds tokens/sessions with expiry, the application still needs explicit expiry and authorization logic. TTL/compaction is a data lifecycle mechanism; it does not replace the condition for when an API must reject a token. Furthermore, backups and other read models may retain data longer than one table's TTL.

### 20.4. Buckets and Retention

If only 90 days of history are needed, a daily/monthly bucket model can cleanly support retention and historical queries. However, if an application relies solely on TTL while putting all events into an unbounded partition key, the partition may accumulate many tombstones and incur heavy read costs. In practice, balance TTL, bucketing, row sizes, repair/compaction, and live data.

## 21. LWT and Uniqueness: When Do You Need IF NOT EXISTS?

For an event ID acting as an identity source:

~~~sql
INSERT INTO activity_app.events_by_id (
    event_id, tenant_id, event_type
) VALUES (
    7b69022e-8f5b-4b64-b4e6-19248df672c9,
    'tenant-a',
    'ORDER_CREATED'
) IF NOT EXISTS;
~~~

<code>IF NOT EXISTS</code> uses conditional update/LWT mechanisms where supported and has different cost than a regular write. It enforces a "does not yet exist" condition under Cassandra semantics for an appropriate row/partition, but it does not automatically enforce event ID uniqueness across **all projection tables**, nor does it roll back side effects outside Cassandra.

With prepared LWT in Java:

~~~java
PreparedStatement createOnce = session.prepare(
    "INSERT INTO activity_app.events_by_id " +
    "(event_id, tenant_id, event_type) " +
    "VALUES (?, ?, ?) IF NOT EXISTS");

boolean applied = session.execute(
        createOnce.bind(eventId, tenantId, eventType))
    .wasApplied();
~~~

<code>applied=false</code> means the condition was not met according to the server result, not necessarily a connection error. On timeout, the caller must still distinguish an **unknown outcome**; never assume the LWT did or did not happen without reconciliation.

### 21.1. Do Not Apply LWT to Every Event Just to Be "Safe"

LWT incurs extra coordination and round trips compared to regular writes. If an event projection has a stable primary key and replaying the same content is safe, a regular idempotent upsert may be more suitable. When true compare-and-set on a record is required, LWT can be justified; measure it under realistic concurrency.

### 21.2. LWT Does Not Provide Foreign Keys

Cassandra does not verify that an <code>order_id</code> in activities exists in MongoDB. If cross-store referential integrity is needed, the application must design ownership, validation, and reconciliation in the business workflow.

## 22. Secondary Indexes, SAI, and ALLOW FILTERING

Cassandra offers query tools beyond the primary key, such as secondary indexes and **Storage-Attached Indexing (SAI)** on supported versions/distributions. However:

- They cannot replace choosing the right partition key for common read paths.
- Effectiveness depends on cardinality, selectivity, data distribution, combined predicates, node count, and version.
- Do not assume indexes return data in an arbitrary desired global order.
- An index supporting one filter type does not solve scans, hotspots, or oversized partitions.

### 22.1. Why Is ALLOW FILTERING Usually a Sign to Review the Schema?

~~~sql
-- Example of a suspect read path on a table partitioned by customer.
SELECT *
FROM activity_app.activities_by_customer_month
WHERE event_type = 'PAYMENT_OK'
ALLOW FILTERING;
~~~

Even though CQL may accept some filtering queries like this, filtering without an appropriate partition restriction can cause heavy work across many partitions/nodes and yield unpredictable latency as the table grows. Do not simply add <code>ALLOW FILTERING</code> to a query Cassandra rejected and consider it optimized.

For small datasets, bounded admin queries, or special-purpose analytics, filtering might be evaluated with concrete numbers; however, high-load online APIs typically require redesigning the read model or using a suitable index.

### 22.2. A Separate Read Model for event_type

If the business frequently asks for "the 50 most recent PAYMENT_OK events for a tenant on a day," design another table:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.activities_by_type_day (
    tenant_id text,
    event_type text,
    bucket_yyyymmdd int,
    occurred_at timestamp,
    event_id uuid,
    customer_id text,
    order_id text,
    PRIMARY KEY (
        (tenant_id, event_type, bucket_yyyymmdd),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id DESC
);
~~~

However, **tenant/type/day** can still become an overly hot partition if a tenant generates millions of payment events per day. You can add a <code>shard_id</code> derived from event ID, trading off fan-out on reads. Perform sizing calculations before finalizing.

## 23. Static Columns, Collections, and Data Types

Cassandra supports **static columns** shared across all rows belonging to the same partition in schemas that have clustering columns. They fit data truly scoped to a partition, such as bucket metadata; they should not be used like a global configuration table if partitions are independent.

Example:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.customer_events_static_demo (
    tenant_id text,
    customer_id text,
    bucket_yyyymm int,
    occurred_at timestamp,
    event_id uuid,
    bucket_label text static,
    event_type text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_yyyymm),
        occurred_at, event_id
    )
);
~~~

<code>bucket_label</code> is stored at the partition scope, not per clustering row. If multiple writers update different metadata on the same partition, understand the conflict/timestamp behavior.

### 23.1. Collections in Wide-Column Tables

Cassandra supports <code>list</code>, <code>set</code>, <code>map</code>, UDTs, and other types. However, an unboundedly growing collection can cause issues with reads, writes, cells, and tombstones. If you need to query individual events independently and paginate them, it is usually better to store **multiple clustering rows** inside a bounded partition rather than stuffing every event into a <code>list&lt;frozen&lt;...&gt;&gt;</code> in a single row.

### 23.2. Regular Columns Are Flexible but Do Not Support Arbitrary Queries

Adding <code>event_type text</code> or <code>order_id text</code> does not automatically make <code>WHERE event_type = ?</code> an efficient access path. The CQL schema declares data types; **primary keys and access patterns** determine the primary read paths. That is what separates it from the "add columns and let the optimizer figure it out" mindset.

## 24. Schema Migration and Keyspace Operations

### 24.1. Do Not Naively Modify a Partition Key In Place

Changing from <code>PRIMARY KEY ((tenant, customer), occurred_at)</code> to <code>((tenant,customer,bucket),occurred_at,event_id)</code> is not as simple as adding a non-key column. The partition key dictates tokens and placement; changing it usually requires creating a **new table**, backfilling/replaying data, performing a planned dual-write/read transition or migration, and then retiring the old table.

A safe migration:

1. Document current access patterns and partition bounds.
2. Create the new table matching the target schema.
3. Identify the source of truth, historical events/backfill, and deterministic bucket calculation.
4. Write new events to the new read model with idempotency keys.
5. Backfill history with bounded concurrency and checkpointing.
6. Compare event counts/checksums/versions by tenant/bucket.
7. Shift read traffic with canarying and rollback.
8. Drop the old table only when authorized, backed up, and retention is verified.

### 24.2. Keyspace RF Changes Are Also Operational Changes

Increasing RF or adding a DC affects replica placement and requires appropriate streaming/repair. Do not assume a successful <code>ALTER KEYSPACE</code> means historical data already has full durable replicas on every node. Coordinate with operations and verify topology/repair.

### 24.3. TTL, Indexes, and Compaction Are More Than Schema Text

Changing <code>default_time_to_live</code>, indexes, or compaction strategies can generate load and impact tombstones and storage. Measure on representative data, have a rollback plan, and note that existing data does not necessarily follow new TTL/schema settings the same way new data does.

### 24.4. Do Not Run DDL from Every HTTP Request

<code>CREATE KEYSPACE</code>, <code>CREATE TABLE</code>, or schema migrations should belong to a process with a clear owner and deployment path—do not let hundreds of Java pods mutate schemas during autoscaling. The CQL driver has its own schema agreement/metadata and retry behavior; verify schema agreement before sending traffic that depends on new tables.

## 25. Observability and Diagnosing Hot Partitions / Bad Queries

| Symptom | Causes worth checking | Mitigation |
|---|---|---|
| p99 spikes for one customer | Hot partition, too many rows/bucket, or tombstones | Measure partition sizes/hot keys; consider bucketing/sharding |
| Query rejected for missing partition key | WHERE does not match primary key | Design another read model or conditional index |
| Scanning millions of rows to get 20 | Missing limit/partition restriction, huge payload | Partition-local filtering, clustering ranges, and limits |
| Frequent LOCAL_QUORUM timeouts | Unavailable replicas, load/latency, placement | Check RF/topology, read/write latencies, GC/disk |
| Disk grows despite TTL | Tombstones, compaction lag, write amplification | Monitor tombstones/compaction; tune lifecycle |
| Events overwritten | Primary key lacks event ID/tie-breaker | Design stable row identity |
| Duplicate events across buckets | Bucket computed from processing time per retry | Derive bucket from immutable event time |
| Query by type is inefficient | type is a regular column without an access path | Table by type/day or SAI if appropriate |
| Late-arriving events missing from current page | Event time belongs to an earlier bucket | Define late-arrival handling and windows |
| Event counts diverge from source | Partial writes/failed consumers/retention | Reconciliation using stable event IDs/checkpoints |

Cassandra provides observability tools such as <code>nodetool</code>, metrics/JMX, tracing, and system tables depending on version. Use the tools appropriate for the running server version and avoid concluding from a single metric. Tracing has overhead; do not enable tracing on all production requests without control.

### 25.1. There Is No Universal SQL EXPLAIN Equivalent to Every RDBMS

Cassandra does not have a traditional SQL explain-plan interface that always prints a full optimizer plan like some RDBMSs. Do not write a test calling "CQL EXPLAIN" assuming it works like MongoDB's <code>explain()</code>. Instead, analyze schema/primary-key restrictions, Cassandra tracing/metrics, query latency, coordinator/replica load, partition sampling, and query results on real workloads.

### 25.2. Observing Token-Aware Routing

Prepared statements with all partition-key bind markers typically help the driver determine the routing key, enabling token-aware coordinator selection when driver policies and topology allow. This does not guarantee every request hits one exact replica like direct single-host TCP: the driver considers DCs, node health, load balancing, and failover.

### 25.3. Backups and Repair Are Independent of CqlSession

Successful driver reads/writes do not prove the cluster is repaired periodically, backups are restorable, or replicas sit in independent failure domains. Operations need runbooks for node replacement, repair, snapshot/restore, compaction, tombstones, and DC health.

## 26. Common Anti-Patterns

| Anti-pattern | Why it is dangerous | Alternative design |
|---|---|---|
| Using tenant_id as the sole partition key | One large tenant creates an extremely hot/large partition | Composite key tenant+entity+bucket |
| No bucketing for unbounded history | Partitions grow forever | Time buckets and retention |
| Tiny buckets for all low-activity tenants | Too many partitions and read fan-out | Size buckets by volume/query shape |
| Adding sharding without a merge strategy | Complex read fan-out, missed results | Deterministic shards and bounded cursor/merge |
| PRIMARY KEY lacking event ID | Same-timestamp events overwrite the same row | Stable event ID clustering |
| Using processing timestamp for bucketing | Retries write into different partitions | Use immutable event time |
| WHERE without partition key + ALLOW FILTERING | Uncontrolled distributed scans | Properly modeled read-model tables |
| Expecting ORDER BY on a regular column | Violates clustering order/CQL constraints | Table with suitable clustering |
| Using SELECT * and loading entire partitions | Network/JVM bloat | Projections/limits/paging |
| Using logged batches for all writes | Increases coordination; not a bulk-perf trick | Bounded async writes, use-case-specific batches |
| Thinking RF=3 means all 3 replicas ACK | RF differs from CL | Choose CL per failure model |
| Thinking LOCAL_QUORUM equals fsync | Replica count differs from local durability | Check commitlog_sync/storage |
| Lowering gc_grace_seconds just to free disk faster | Risk of resurrecting deleted data | Repair/lifecycle/compaction plan |
| Using LWT for every event without CAS need | Higher latency and coordination | Stable-key idempotent writes when sufficient |
| One CqlSession per request | Pool/metadata/handshake overhead | Singleton session per app lifecycle |
| Concatenating CQL strings from input | Injection, type errors, invalid keys | Prepared statements |
| Treating Cassandra write and Redis cache as one transaction | No native cross-store atomicity | Outbox + idempotent projections |

## 27. Hands-On Exercise: Order Activities with Proper Partitioning

**Context:** A Java Order Service keeps orders in MongoDB; Cassandra serves as the read model for activity history, Redis as the cache, and Neo4j as the relationship graph. Each event has <code>eventId</code>, <code>tenantId</code>, <code>customerId</code>, <code>orderId</code>, <code>occurredAt</code>, and <code>eventType</code>.

### Part A — Keyspace Design

1. Define a keyspace for a single-DC test environment and explain a replication factor matching **the actual number of nodes available**.
2. Define a two-DC production keyspace with RF3 per DC and explain LOCAL_QUORUM, LOCAL_ONE, and repair/placement.
3. Distinguish <code>durable_writes</code>, RF, CL, commitlog sync, and backups.
4. Explain why a Cassandra DC in topology is not automatically synonymous with a cloud AZ.

### Part B — Table Design

Create the read models:

~~~text
activities_by_customer_month:
  partition = tenant + customer + yyyymm
  clustering = occurred_at DESC, event_id DESC

activities_by_order:
  partition = tenant + order
  clustering = occurred_at DESC, event_id DESC

events_by_id:
  partition = stable event ID
  read = one event by ID
~~~

For each table, write CQL CREATE TABLE, 3 sample INSERTs, and 2 sample SELECTs using the full partition key. Explain what happens if two distinct events share the same <code>occurredAt</code>.

### Part C — Java Driver

Implement a repository:

~~~java
interface ActivityStore {
    void append(ActivityEvent event);

    List<ActivityEvent> latestByCustomerAndMonth(
            String tenantId,
            String customerId,
            int yearMonth,
            int limit);
}
~~~

Requirements:

- One singleton CqlSession; closed on Spring shutdown.
- Prepared statements initialized/reused, binding values with exact types.
- Partition bucket computed from <code>event.occurredAt</code> UTC.
- Never concatenate user input into CQL.
- <code>SELECT</code> includes the full partition key, column projection, and limit.
- Choose a consistency profile per environment and explain why.
- Handle timeouts/unknown outcomes without generating a new event ID on retry.

### Part D — Data Distribution Testing

Generate three workloads:

1. 10,000 customers, 20 events/day each.
2. One ultra-hot customer, 300,000 events/day.
3. Events arriving 30 days late and replayed twice.

Compare the schemas:

~~~sql
PRIMARY KEY (tenant_id, customer_id, occurred_at)
PRIMARY KEY ((tenant_id, customer_id), occurred_at, event_id)
PRIMARY KEY ((tenant_id, customer_id, bucket_yyyymm),
             occurred_at, event_id)
PRIMARY KEY ((tenant_id, customer_id, bucket_yyyymmdd, shard_id),
             occurred_at, event_id)
~~~

For each schema, identify the partition key, hotspot/collision risks, number of partitions read for the latest list, and merge cost.

### Part E — Fault Injection and Data Lifecycle

- Kill one test Cassandra node and measure reads/writes under the chosen CL.
- Simulate consumer retries with the same event ID and verify no duplicate rows appear due to bucket drift.
- Query events by type on a table not designed for type; record why CQL restricts it.
- Use TTL in a test table and measure tombstones and compaction effectiveness after heavy deletions.
- Test taking a replica offline long enough while records undergo DELETE/TTL, explaining the roles of repair and gc_grace.
- Rebuild the Cassandra read model from the source outbox/events and compare event counts/IDs per bucket.

### Part F — Evidence to Submit

| Item | Evidence |
|---|---|
| Keyspace | CQL, DC names, RF, replication strategy |
| Tables | PK, composite partition key, clustering order |
| Distribution | Token/replica diagram and partition size estimates |
| Queries | CQL with full partition key, range/limit |
| Java | CqlSession, PreparedStatement, proper binding |
| Concurrency | Stable event IDs, replay/idempotency, LWT when needed |
| Consistency | RF vs. CL vs. log durability, failure model |
| Lifecycle | TTL, tombstones, repair/backup |
| Performance | Partition sizes, hot keys, latency, coordinator/replica load |
| Recovery | Replay/read model reconciliation after failures |

**Passing criteria:** queries use the proper partition key with an explainable read path; partitions are bounded for real workloads; the Java driver does not create sessions per request; replays preserve ID/bucket; the learner clearly distinguishes RF/CL and does not use ALLOW FILTERING as a default solution.

## 28. Self-Assessment Questions

1. How does a keyspace differ from a table, and why is replication configured at the keyspace level?
2. How does NetworkTopologyStrategy use DC/RF settings?
3. Does RF3 mean every request waits for three replica ACKs?
4. Does a cluster of three VMs in the same AZ automatically survive an AZ outage?
5. In PRIMARY KEY ((tenant,customer,month),timestamp,event_id), what is the partition key?
6. If one pair of parentheses is removed to make PRIMARY KEY (tenant,customer,timestamp), what changes?
7. How do partition keys differ from clustering keys in placement vs. ordering?
8. Is a partition key's token computed from the entire tuple or each individual row's event_id?
9. Does hashing partition keys automatically split one hot partition across multiple nodes?
10. Why must event_id be a clustering column when multiple events share the same timestamp?
11. What limits arise when the partition key is only customer_id as history grows indefinitely?
12. How do monthly buckets differ from daily buckets in partition count and fan-out?
13. When shard_id is added, what must the read path for the 30 newest events handle?
14. Why is a query filtering only by event_type unsuitable for activities_by_customer_month?
15. Is ALLOW FILTERING a tool for fixing online queries on very large tables?
16. Why does ORDER BY not work as a global sort on any regular column?
17. Does Cassandra INSERT with the same primary key create two independent rows?
18. Why can a stable event ID still be written twice if the bucket is computed from processing time?
19. When is LWT IF NOT EXISTS appropriate, and what is its cost?
20. Is CqlSession created per request or per application lifecycle?
21. What does PreparedStatement provide beyond avoiding CQL string concatenation?
22. How many replica acknowledgments does LOCAL_QUORUM with RF3 in one DC require?
23. Why is R+W>RF insufficient to claim all concurrent writes are linearizable?
24. Does LOCAL_QUORUM automatically guarantee the commit log is fsynced on two replicas?
25. How does PAGE SIZE differ from LIMIT? Does paging state create a consistent snapshot?
26. Why should table-wide COUNT(*) not be the foundation for totals in every API?
27. Is a Cassandra logged batch equivalent to a multi-partition SQL ACID transaction?
28. TTL and DELETE create tombstones; why must gc_grace_seconds not be lowered arbitrarily?
29. How do static columns differ from regular columns in data scope?
30. Why does adding an event_type column not automatically create an efficient access path by type?
31. When changing a partition key, why are a new table and backfill usually needed instead of a simple column ALTER?
32. In a MongoDB-source, Cassandra-projection system, what is required to rebuild after projection data loss?
33. On timeout after an INSERT, why should you not generate a new event ID before retrying?
34. When inspecting a Cassandra query, why should you not assume a CQL EXPLAIN statement exists like in MongoDB?
35. Why is knowing the right partition key more important than having a clean Java DTO?

**Conclusion:** In Cassandra, a **keyspace** establishes the namespace and replication policy; a **table** organizes rows into **partitions** by partition key, while **clustering columns** determine row identity and ordering within each partition. Good design starts from the Java application's queries: choose full partition key components, clustering aligned with sorts/ranges, bounded buckets/shards, and prepared statements with a shared CqlSession. RF is not CL; ACK is not automatically fsync; TTL/repair/backup are not interchangeable. With Cassandra, access-pattern and partition design **is both performance design and correctness design**—not an optimization step to leave until the end of a project.
