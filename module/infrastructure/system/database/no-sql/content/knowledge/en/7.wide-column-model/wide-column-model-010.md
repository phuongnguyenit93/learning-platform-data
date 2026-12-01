# Secondary Indexes and Selection Based on Version and Product Characteristics

In a **wide-column database**, data modeling usually begins with the question: **which keys does the application need to read by, over what partition scope, and in what order?** Partition key and clustering key organization lets primary queries reach the right data without probing across many partitions. Yet real products sometimes need to find records by attributes outside the primary key: order status, user email, device type, creation timestamp, category tag, or partner reference code.

A **secondary index** is one way to create an extra access path from a non-primary-key attribute to matching records. However, within the wide-column database family, the same phrase "secondary index" can refer to vastly different mechanisms. Apache Cassandra has traditional secondary indexes (often called **2i**) and, in supported versions, **Storage-Attached Index (SAI)**. ScyllaDB has secondary indexing mechanisms with its own implementation and routing capabilities. Apache HBase is typically accessed directly by row key or scan; lookups by other attributes may rely on Apache Phoenix, application-managed index tables, or an auxiliary search engine. Managed services and API-compatible products can also differ in features, versions, and limits.

Therefore, sound design does not start by asking "does wide-column have secondary indexes?" Instead, ask: **which queries need optimizing, which indexing mechanism actually exists in the exact version/product, how is the index maintained and distributed, and do read–write costs fit the workload?**

## 1. From Primary-Key Queries to Secondary Index Needs

Suppose an e-commerce system organizes orders by store:

~~~sql
CREATE TABLE orders_by_store (
    store_id uuid,
    order_id timeuuid,
    status text,
    customer_id uuid,
    created_at timestamp,
    amount decimal,
    PRIMARY KEY ((store_id), order_id)
) WITH CLUSTERING ORDER BY (order_id DESC);
~~~

With this layout, the application can access a store's orders via the partition key:

~~~sql
SELECT order_id, status, customer_id, amount
FROM orders_by_store
WHERE store_id = ?;
~~~

The partition key identifies the data group, while clustering key **order_id** governs organization and order within the partition. This is a Cassandra/ScyllaDB-style CQL example. Other wide-column databases, such as HBase, have different table semantics and APIs; do not apply CQL syntax across all products.

Now add a requirement: **"Find all pending orders for store A."** Desired query:

~~~sql
SELECT order_id, customer_id, amount
FROM orders_by_store
WHERE store_id = ? AND status = 'PENDING';
~~~

The **status** column is not part of the primary key. Depending on the database version, index type, query predicates, and configuration, the statement may be rejected, require an index, need additional filtering, or produce an unsuitable query at scale. Never allow full-dataset scans filtered in the application merely because a test dataset is small.

Conceptually, a secondary index maintains a mapping:

~~~text
Indexed attribute                    Target location / record

status = PENDING       ────────>    (store-1, order-101)
                          ├────>    (store-1, order-108)
                          └────>    (store-2, order-203)

status = COMPLETED     ────────>    (store-1, order-100)
                          └────>    (store-3, order-304)
~~~

This is a conceptual model. In practice, an index may reside alongside each node's storage files, be a separate sharded structure, or be implemented as an auxiliary table/view. **How the index is distributed determines how many nodes a query by `status` must contact and where it fetches actual records.**

## 2. Why Are Secondary Indexes Not a Default Solution?

In relational systems, putting a B-tree index on a column is a familiar choice. In distributed wide-column stores, the problem is trickier because data is split across many partitions and may be replicated across many nodes. A query on a non-partition-key column may not know upfront which nodes hold results.

You can picture two path styles:

~~~text
Lookup by partition key:
Client -> Coordinator -> Replica responsible for partition -> Rows
                      (target determined by key)

Lookup by secondary attribute:
Client -> Coordinator -> Search index across multiple data ranges
                      -> Identify candidate rows/partitions
                      -> Read corresponding records -> Results
~~~

The exact number of steps depends on the index type. Not every secondary index causes two round trips or a cluster-wide scan; nor does every index eliminate fan-out when the partition key is missing.

### Costs to Account For

| Cost | Symptom | Why It Matters |
| --- | --- | --- |
| **Write amplification** | Every base-data update triggers extra index update work. | High writes or frequently changing indexed columns raise latency, I/O, and compaction. |
| **Storage footprint** | Posting lists, metadata, index tables, or views consume extra disk/RAM. | Indexing many columns can markedly inflate storage and backups. |
| **Fan-out** | Queries must contact many nodes/shards/partitions. | Tail latency and fault tolerance depend on many cluster points. |
| **Extra lookups** | Index results yield only candidate keys, requiring fetches of base records. | Queries returning many rows can trigger many base reads. |
| **Low selectivity** | A value like `ACTIVE` appears in 90% of records. | The index matches too many candidates, doing little to cut scan cost. |
| **Ultra-hot values** | One keyword/tag is read or updated heavily. | Related index structures or partitions bottleneck easily. |
| **Deletes/updates** | Tombstones, TTLs, stale entries, reindexing/repairs. | Index effectiveness shifts over the data lifecycle, not just at initial load. |
| **Operations** | Building, rebuilding, version upgrades, handling unready index states. | A syntactically available index may still be unusable during rollout. |

Secondary indexes **do not turn a wide-column database into an arbitrarily flexible, always-cheap ad-hoc query engine**. If the product needs filtering on 15 optional fields, arbitrary sorting, and deep pagination, separately evaluate the product's query planning capabilities or design a suitable search/analytics layer.

## 3. Concepts to Distinguish When Evaluating Indexes

### 3.1. Primary Key, Partition Key, and Clustering Key

In Cassandra/ScyllaDB, the **partition key** determines routing and partitioning; the **clustering key** orders rows inside a partition as configured. A query supplying the full partition key and a suitable clustering range is normally the intended access path from data modeling time.

Example:

~~~sql
CREATE TABLE events_by_device (
    device_id text,
    event_day date,
    event_time timestamp,
    event_id uuid,
    kind text,
    payload text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

The query "list recent events of device X on day Y" aligns with the partition layout. The query "all `kind = ERROR` events across all devices over 30 days" cannot locate partitions directly; it is a **different access pattern**, needing an index, a specialized query table, or an analytics engine.

### 3.2. Selectivity and Cardinality

**Cardinality** is the number of distinct values of an attribute. **Selectivity** describes how narrowly a predicate filters records; it can be expressed simply as the ratio of matching records to total records in the inspected scope.

~~~text
10,000,000 records

status = ACTIVE   matches 9,000,000  -> 90% of records: low selectivity
email = a@b.com   matches 1          -> ~0%: very high selectivity
~~~

There is no invariant rule that "high cardinality is always good" or "low cardinality is always bad." Practical optimization depends on the **version/index engine**, value distribution, partition bounds, returned row counts, combined predicates, per-node lookup mechanics, and when base data is fetched. For instance, a `status` column with only three values can work well if **`store_id` is already specified** and each store has few pending orders; yet querying cluster-wide for `ACTIVE` with millions of results is rarely suited to a standalone index.

### 3.3. Local Indexes, Global Indexes, and Where Indexes Are Maintained

The terms **local** and **global** are easily misunderstood because they carry different meanings across products:

- **Data/partition-local:** the index is attached to data slices on a node/shard or within a partition. Searching a secondary attribute without knowing the partition may have to query many locations.
- **Global by lookup key:** a separate index structure organized by indexed value to route queries by secondary attributes. The write path may have to write to an additional partition/index view.
- **Storage-attached:** an index coupled to the storage path and data files, leveraging SSTable/compaction lifecycles and engine search structures.

These are conceptual ideas, **not three shared API definitions**. Before choosing an index called "local," read the exact product's documentation to verify whether "local" means same-partition, same-node, same-region, or a specific implementation mechanism.

### 3.4. Secondary Indexes Do Not Necessarily Guarantee Uniqueness

An index on email helps locate a user by email, but **does not automatically enforce a unique email constraint**. Two concurrent requests can both insert records containing the same email if relying solely on checking whether "the index entry exists."

Uniqueness requirements must be enforced via **unique keys, conditional writes, transactions, or appropriate protocols**. If using an inverted `email → user_id` table, claiming the email and creating the user must also handle conflicts/idempotency and partial failures between the two steps.

## 4. Apache Cassandra: 2i, SASI, and SAI Are Different Technologies

Cassandra has a history of multiple secondary indexing mechanisms. You cannot read one benchmark labeled "Cassandra index" and extrapolate results to your running version.

| Mechanism | Nature and Historical Context | Considerations |
|---|---|---|
| **Traditional secondary index (2i)** | Legacy secondary index maintained attached to per-node replicas/data. | For many queries lacking a partition key, the coordinator may have to contact many nodes; selectivity, result count, and value distribution strongly impact performance. |
| **SASI** (*SSTable-Attached Secondary Index*) | Optional indexing mechanism introduced in earlier versions; carries specific limitations and maintenance/recommendation history. | Do not treat SASI as SAI or pick SASI for new systems just because syntax appears in old blogs. Verify support and status for your release. |
| **SAI** (*Storage-Attached Index*) | Storage-attached indexing mechanism; included in Apache Cassandra 5.0. | Check supported features/operators, data types, predicates, performance, lifecycle, and index status in your exact deployment. |

Key takeaway: **SAI is not just a new name for 2i/SASI**. They have different architectures, so benchmarks, syntax, and operational guidance cannot be mixed.

### 4.1. Example Creating SAI in Apache Cassandra 5.0

Example using CQL syntax with the **`StorageAttachedIndex`** provider in a release supporting SAI:

~~~sql
CREATE TABLE orders_by_store (
    store_id uuid,
    order_id timeuuid,
    status text,
    customer_id uuid,
    amount decimal,
    PRIMARY KEY ((store_id), order_id)
);

CREATE CUSTOM INDEX IF NOT EXISTS orders_status_sai
ON orders_by_store (status)
USING 'StorageAttachedIndex';
~~~

A query by `status` can leverage the index if the syntax and predicates are supported by that version:

~~~sql
SELECT store_id, order_id, amount
FROM orders_by_store
WHERE status = 'PENDING';
~~~

However, the query above omits **store_id**. The index can help pinpoint matching records, yet you must examine **fan-out across replicas, result counts, pagination, and fetched data volume**. If 60% of orders cluster-wide are `PENDING`, exporting millions of records remains a very costly workload even with an active index.

If the application actually only views `PENDING` orders **within a single store**, check how the engine combines the partition condition with the index and measure the real query path. Do not assume adding an index makes every filter/sort combination valid or cheap.

### 4.2. Query Restrictions to Verify by Release

Even for an index on a column, mechanisms differ in how they support:

- Equality comparisons, range predicates, `IN` operators, and multi-predicate combinations.
- Numeric, text, date, collection, map entry, or vector types; index syntax for collection elements.
- Multiple indexes participating in one query; `AND`/`OR`, filtering on clustering columns.
- `ORDER BY`, `GROUP BY`, pagination, result limits, and predicates without a partition key.
- TTL, deletes/tombstones, compaction, rebuilds, and periods when an index is not yet ready.
- Performance under concurrent writes and queries on indexed attributes of varying cardinality.

For instance, a system supporting an index on **status** does not mean **`ORDER BY amount DESC`** cluster-wide executes as an optimally ordered query. **Finding candidate rows via an index** and **sorting results** are two separate capabilities; never infer one from the other.

### 4.3. ALLOW FILTERING Does Not Replace Index Design

In CQL, **ALLOW FILTERING** permits certain queries the system discourages because they require post-read filtering. It **does not create an index** and does not guarantee queries scale efficiently on large data. Small filtering after narrowing by partition key may be acceptable; on broad queries, `ALLOW FILTERING` can trigger huge scans, timeouts, and high tail latency.

Compare **re-modeling around queries**, **version-appropriate secondary indexes**, **materialized views/denormalized tables**, or a **search engine**. Using `ALLOW FILTERING` as a blanket fix is a signal to revisit the access pattern.

## 5. ScyllaDB: Pay Attention to Index Mechanics and Routing

ScyllaDB uses CQL, yet **that does not mean all index behavior matches Apache Cassandra**. Secondary indexing mechanisms in ScyllaDB relate to underlying views/index tables maintained from base data; index types can differ in **how index data is distributed, query restrictions, and read hops needed to fetch base rows**.

When consulting documentation or testing, explicitly record:

1. ScyllaDB version, edition, and topology.
2. Index types supported in that version; how **local/global** are defined.
3. Whether the indexed column corresponds to the base table's partition key or clustering key.
4. Whether the query includes the base partition key and which predicates; whether it reads an index table and then joins back to the base table.
5. When index updates become visible; how transient failures or rebuilds affect visibility.
6. Whether the indexed column updates frequently; how much write amplification the index/view incurs.
7. Whether limitations apply to **collections, static columns, TTL, materialized views, or multi-predicate queries**.

Do not copy a "Cassandra 5.0 SAI" statement or benchmark straight to ScyllaDB assuming identical providers. Nor assume an index allows every predicate merely because the CQL parser accepts `CREATE INDEX`. What governs behavior is **the specific product's feature documentation and real workload tests**.

## 6. HBase and Apache Phoenix: Indexes Are Usually Auxiliary Structures

Apache HBase organizes access primarily by **row key** and range filters/scans. If the row key lacks the searched value, scanning a large table can be very expensive. Do not assume HBase shares Cassandra's `CREATE INDEX` style.

**Apache Phoenix**, when deployed atop HBase in a compatible setup/version, provides a SQL layer and index management. An index can materialize **corresponding HBase storage structures** to query by non-row-key columns. Depending on version, options cover **global indexes**, **local indexes**, covered columns, and index state transitions.

*Conceptual example*—not DDL runnable on every HBase/Phoenix setup:

~~~sql
-- CREATE INDEX syntax style depends on the Phoenix version
CREATE INDEX idx_events_kind ON events(kind);
~~~

Before adopting this, confirm whether the application actually runs **Phoenix** or uses the raw HBase API; check Phoenix's schema/table naming, data types, index rules, and optimizer. A Phoenix SQL `CREATE INDEX` statement does not magically become a native feature of a raw HBase client.

### Option: Application-Maintained Index Tables

If the engine lacks a suitable secondary index, you can maintain an inverted lookup table yourself:

~~~text
Base table:
rowkey = DEVICE#42#2026-11-14#EVENT#999
value  = {kind: ERROR, timestamp: ..., payload: ...}

Secondary lookup table:
rowkey = KIND#ERROR#2026-11-14#DEVICE#42#EVENT#999
value  = {originalRowKey: DEVICE#42#2026-11-14#EVENT#999}
~~~

Querying `kind = ERROR` on 2026-11-14 can scan a tailored row-key range instead of the whole base table. However, the application now owns responsibility for:

- Writing the base table and index table under a defined ordering/consistency policy.
- Handling partial failures where one write succeeds and the other fails; idempotent retries.
- Updating/deleting stale entries when `kind` changes, including TTL or record deletes.
- Rebuilding the index from base data after errors or schema changes.
- Spreading keys to avoid piling all events of the same kind/day into one region/partition.
- Defining how long users may see stale entries before synchronization finishes.

Without cross-table transactions covering both tables, this pattern typically offers **eventual consistency** for the secondary lookup path. A reliable implementation uses change streams/event logs/outboxes with replay and reconciliation, where infrastructure supports it.

## 7. CQL-Compatible Services and Managed Wide-Column Systems

When using **Amazon Keyspaces**, **DataStax Enterprise/Astra DB**, or other managed services, API names and syntax may resemble Cassandra while the **feature matrix does not necessarily match self-hosted Apache Cassandra**. Index support, index types, materialized views, vector search, query limits, and upgrade paths can differ by edition, Region, and service version.

For **Google Cloud Bigtable**, verify the service's current access mechanisms and indexing/search features rather than assuming CQL `CREATE INDEX` exists by default. Row-key design, prefix/range scans, separate lookup tables, and auxiliary search services are options to weigh against real capabilities.

**Implementation rule:** write explicitly *product + version/service + index type + target query*. Saying "Cassandra 5.0 with SAI on status" is far more accurate than "NoSQL has secondary indexes."

## 8. When to Choose an Index vs. a Query-Specific Table?

Suppose an application needs three APIs:

~~~text
GET /stores/{storeId}/orders?limit=50
GET /stores/{storeId}/orders?status=PENDING&limit=50
GET /customers/{customerId}/orders?limit=50
~~~

A model with only **orders_by_store** serves the first path well, while the other two have different access predicates.

### Option A — Secondary Index

Keep **orders_by_store** and add indexes on **status** or **customer_id** if the engine supports them and benchmarks prove suitable.

Pros:
- Less custom table-sync code per query.
- Can add certain queries without changing the primary access key.
- Engine manages part of the index update lifecycle.

Cons:
- Queries lacking a partition key may fan out; index behavior differs by engine.
- Writes/updates incur extra index cost.
- Sorting, predicates, TTL, consistency, and pagination face product-specific limits.
- Queries matching many rows or low-selectivity values can remain expensive.

### Option B — Access-Pattern Denormalized Tables

Create tables tailored to the exact queries needed:

~~~sql
CREATE TABLE orders_by_store_status (
    store_id uuid,
    status text,
    order_id timeuuid,
    customer_id uuid,
    amount decimal,
    PRIMARY KEY ((store_id, status), order_id)
) WITH CLUSTERING ORDER BY (order_id DESC);
~~~

Query:

~~~sql
SELECT order_id, customer_id, amount
FROM orders_by_store_status
WHERE store_id = ? AND status = ?
LIMIT 50;
~~~

The table is structured to read a single partition directly, usually making query cost more predictable if data is reasonably distributed. Yet changing order status from `PENDING` to `COMPLETED` requires **deleting the entry in the old partition and creating a new entry**; if the canonical source resides in another table, you must manage sync, partial-write errors, and recovery. A single `status/store` with huge order volume can also grow too large: incorporate an appropriate **time bucket** or partitioning dimension.

Also account for the **orders_by_customer** API:

~~~sql
CREATE TABLE orders_by_customer (
    customer_id uuid,
    order_id timeuuid,
    store_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY ((customer_id), order_id)
) WITH CLUSTERING ORDER BY (order_id DESC);
~~~

This is not relational SQL "normalization," but **intentional duplication to serve queries**. The design should specify the canonical source of truth, change-event emission, idempotency, change ordering, and reconciliation.

### Option C — Search or Analytics Layer

If users want arbitrary multi-field filtering, full-text search, faceting, and flexible sorting, a dedicated **search index** layer may make more sense. Canonical data streams changes to the index; the system can tolerate **bounded update lag** and display sync freshness timestamps.

The advantage is search flexibility; the downside is operating another system, sync pipelines, backfills, duplicate handling, and reindexing. Never use an asynchronously updated search index as the sole authority for a transaction requiring atomicity.

### Decision Matrix

| Requirement Characteristic | Engine Secondary Index | Query-Specific Table | Dedicated Search / Analytics |
|---|---|---|---|
| Querying on a few secondary columns | Viable if engine supports it and selectivity is good | Fits very well when access patterns are stable | Usually overkill for simple lookups |
| Very high read QPS, stable query shape | Must benchmark fan-out and index overhead | Usually easy to route and predict | May add latency and operational cost |
| Many free-form filters/sorts | Capability depends on engine/version | Needs many tables, hard to combine | Usually favored |
| Continuous writes/updates to indexed fields | Incurs write amplification | Must maintain multiple records | Update/reindex pipeline incurs cost |
| Immediate consistency across multiple read views | Verify engine guarantees and consistency scope | Needs suitable transaction/sync protocol | Typically has convergence lag |
| Heavy load on low-selectivity values | Risks fan-out and huge result sets | Partition by query key and buckets | Measure common queries, caching, and sharding |
| Minimal operational overhead | Fewer external systems, though tied to engine features | More tables and sync rules | Adds product/pipeline |

**No single option wins every query.** Choose based on measured workload: data size, requests/sec, result counts, hot values, update rate of indexed attributes, and required consistency level.

## 9. Evaluation Methodology by Version and Product

Before writing `CREATE INDEX` into a migration, create a verifiable profile:

~~~yaml
storage:
  product: "Apache Cassandra"
  version: "5.0.x"
  edition: "Apache upstream"
  topology: "3 datacenters/replicas per actual configuration"
  indexType: "Storage-Attached Index (SAI)"
  featureSource: "Product docs for exact release and driver in use"

workload:
  sourceTable: "orders_by_store"
  indexedColumn: "status"
  queryShapes:
    - "WHERE store_id = ? AND status = ?"
    - "WHERE status = ?"
  totalRows: 10000000
  resultSizes: [10, 50, 1000]
  selectivities: ["0.01%", "1%", "60%"]
  concurrentReadsPerSecond: 500
  concurrentWritesPerSecond: 300

requirements:
  correctness: "Results accurate per chosen consistency contract"
  latencyP95Ms: 150
  latencyP99Ms: 350
  freshness: "Index updates readable per verified guarantee"
  availability: "Behavior during index build/replica failover defined"
  writeBudget: "Added write latency and cost within budget"

acceptance:
  - "DDL syntax and predicates supported by version"
  - "Index build finishes, read path actually uses index"
  - "Meets p95/p99 across selectivities and result sizes"
  - "Writes/TTL/deletes/compaction do not corrupt results"
  - "Node failures, timeouts, retries, and rebuilds have runbooks"
~~~

The YAML details above are a **requirements template**; thresholds and topology are purely illustrative. Real projects must supply their own numbers rather than treating them as generic guarantees for Cassandra 5.0.

### 9.1. What to Lock Down in the System Specification

- **Exact database version:** major/minor/patch and service edition.
- **API and driver:** native CQL, Phoenix SQL, HBase client, or specific index provider.
- **Index type:** 2i, SAI, SASI, local/global, Phoenix index, or application-maintained table.
- **Supported query syntax:** predicates, collections, ordering, paging, limits, combining multiple indexes.
- **Topology:** node count, replicas, datacenters/Regions, partitioner, data placement.
- **Dataset:** volume, cardinality, skew, TTL, tombstones, and indexed-column mutation rate.
- **Data path:** read consistency, write acknowledgment levels, when index sees mutations.
- **Operations:** index build/rebuild, snapshot/restore, upgrades, status monitoring, and tooling limits.

A benchmark on 100,000 RAM-resident records is insufficient to evaluate an index on 500 million records with TTLs, compaction, and continuous updates.

## 10. Measuring Performance with Selectivity, Fan-Out, and Write Amplification

Suppose there are 10 million orders with three distributions:

~~~text
Query A: status = PENDING
  6,000,000 matching rows (60%)

Query B: customer_id = C123
  20 matching rows (0.0002%)

Query C: store_id = S17 AND status = FAILED
  15 matching rows within a scoped range
~~~

These are three distinct workloads. Query B's p95 cannot represent Query A. When benchmarking indexes, include:

1. **High-selectivity lookup:** very few matching rows, returning 10–50 records.
2. **Medium-selectivity lookup:** a few thousand matching rows, application paginating.
3. **Common attribute:** most data matches, measuring rows read and deep pagination.
4. **Query with partition key:** narrow scope and pinpoint data location.
5. **Query without partition key:** potential fan-out, measuring nodes/replicas touched.
6. **Concurrent writes:** indexed columns changing frequently, with TTL/deletes and compaction.
7. **Growing data:** many SSTables/regions, tombstones, dataset exceeding RAM.
8. **Failures and maintenance:** index rebuilds, node restarts, schema changes, and upgrades.

### Metrics to Record

| Metric | Meaning |
|---|---|
| **p50/p95/p99 query latency** | Latency per query shape, including small and large result sets. |
| **Achieved throughput** | Successful requests/s at target offered load. |
| **Timeouts/errors** | Failures during fan-out, overload, or unready index states. |
| **Bytes read / rows examined** | Actual data read to produce one result. |
| **Disk and memory overhead** | Footprint of indexes and metadata. |
| **Write latency & write amplification** | Impact of indexes on inserts/updates/deletes. |
| **Compaction/rebuild duration** | Long-term operability and maintenance impact. |
| **Node/shard imbalance** | Is one node running hot while the cluster has idle headroom? |
| **Consistency/freshness** | Does the secondary read path reflect mutations per contract? |

Never measure only **read p95** while ignoring **p99**, timeout rate, write overhead, and correctness. An index with fast reads that backs up writes or drags out rebuilds can violate service SLAs.

### Pagination Does Not Make Queries Free

If a query matches six million records while the API returns 50 per page, the database must still locate the next page and maintain paging state via product mechanisms. Queries without a stable order may return "arbitrary" subsets; if business logic demands **the 50 newest records**, an index on `status` alone may not suffice to order by `created_at`. A table with an appropriate clustering key or a search engine supporting efficient sorting may be necessary.

## 11. Index Lifecycle: From Migration to Existing Data

Adding a secondary index to a production-serving table is not merely a DDL statement. The system must process historical data, build/populate index structures, and capture concurrent mutations during the build. Workflows and states vary by engine, yet common questions include:

~~~mermaid
flowchart TD
    A[Design predicates and evaluate version] --> B[Create index / secondary lookup table]
    B --> C[Build or backfill existing data]
    C --> D[Monitor readiness and sync status]
    D --> E[Run verification queries]
    E --> F[Roll out traffic gradually]
    F --> G[Monitor latency, writes, disk, and correctness]
    G --> H[Rebuild / upgrade / decommission as needed]
~~~

Prepare for:

- **Schema migration:** is the index command supported in the live environment or only in local tests?
- **Backfill:** how is pre-existing data indexed? When are queries considered complete?
- **Updates during build:** how does the engine maintain sync, or is a post-build replay needed?
- **Index repair:** how to detect/fix missing or stale index entries after incidents.
- **Rollback:** can the index be dropped without losing the base table, and how are dependent queries rerouted?
- **Operational headroom:** memory/disk/network headroom during builds; does building hurt read/write p99?
- **Version upgrades:** do upgrades require rebuilding indexes or switching syntax/providers?
- **Observability:** which metrics/traces prove queries actually hit the index and return accurate results?

**Presence of index metadata does not prove the index is ready or that the optimizer actually uses it.** Verify runtime status, explain/tracing output, and result correctness tests per supported features.

## 12. A Complete Selection Example

**Requirement:** Store staff view a list of their store's 50 newest `PENDING` orders. The system has 8 million orders across 20,000 stores; many stores have few orders, while a few large stores have hundreds of thousands. Order status transitions a few times from `PENDING` to `COMPLETED`/`CANCELLED`.

**Initial design:** Table **`orders_by_store`** partitioned by `store_id`, clustered by time/`order_id`; to filter status, evaluate SAI or an **`orders_by_store_status`** table.

### Analytical Questions

1. The query includes **store_id**. Some stores are huge: will partitions exceed engine operational limits?
2. Most orders are `COMPLETED`; what fraction of each store and the whole cluster is `PENDING`?
3. Does "newest" require strict ordering by creation timestamp? **A status index does not automatically guarantee `ORDER BY created_at`**.
4. How many requests/s hit the largest store? Could a `(store_id, status)` partition become a hot partition?
5. How rapidly does order status change? A secondary table must move entries across two partitions on status transitions.
6. Must the screen never show an order that already moved to `COMPLETED`, or is convergence lag under a few seconds acceptable?
7. Is the deployment Apache Cassandra 5.0, an older Cassandra release, ScyllaDB, or a managed service? Which indexes actually exist?
8. Are historical backfill and reconciliation workflows needed when introducing a new table/index?

### Two Candidate Designs to Test

**Design 1: SAI on `status` of the base table (if using compatible Cassandra 5.0).** Query with the partition key and predicate, measure how the engine combines predicates, and test chronological sorting and pagination requirements. Fits well when returned row counts are small and performance/consistency are proven, though never assume all sort orders are efficiently supported.

**Design 2: Table `orders_by_store_status_by_day`.** Partition by store, status, and appropriate day/month; cluster by descending time. On each status change, the pipeline updates the corresponding entry and ensures the old entry eventually disappears. The API queries the newest bucket first, gathers 50 orders, and steps back into earlier buckets when needed. Fits well when ordering and access patterns are highly stable, in exchange for maintaining denormalized data with idempotency/reconciliation.

### Illustrative Acceptance Criteria

| Criterion | Hypothetical Target | Verification Method |
|---|---|---|
| Return 50 newest `PENDING` orders | Exact expected set and defined order | Compare against canonical data, including right after status transitions. |
| p95 latency | ≤ 150 ms at target load | Benchmark with representative dataset, end-to-end measurement. |
| p99 and timeouts | p99 ≤ 350 ms; timeout < 0.1% | Histograms, error breakdown, and realistic offered load. |
| Status-update writes | Within write latency budget | Run status mutations alongside read traffic. |
| Storage footprint | Within projected disk/replica limits | Measure index/table sizes after full data load. |
| Hot partitions | Large stores still meet targets | Generate skewed workloads, measure per node/shard. |
| Recovery | Proven backfill/rebuild procedure | Test rebuilding and reconciling record counts. |

The numbers above are **simulated targets** illustrating the decision process. Only after testing both options with the same configuration, dataset, and workload does the team have evidence to select an architecture.

## 13. Misconceptions to Avoid

**"Adding a secondary index makes every query fast."** Indexes usually help **specific predicates and data distributions**. Queries returning too many results, unsupported sorts, or broad fan-out can still be very slow.

**"Every Cassandra-compatible engine has identical indexes."** Similar syntax does not mean identical implementations and version support. Read the exact docs for Apache Cassandra, ScyllaDB, or your managed service.

**"SAI, SASI, and 2i are just different names."** They have different designs, limits, and histories; benchmarks do not transfer automatically.

**"ALLOW FILTERING is a way to create an index."** It is a clause permitting certain filtered queries; it is not an index and does not guarantee avoiding scans.

**"Having a secondary index on email means email is unique."** A lookup index does not enforce a uniqueness constraint. Duplicate prevention requires separate constraints/conditional writes.

**"Secondary indexes always have the same consistency as the base table in every system."** Storage-attached indexes, materialized views, application-maintained tables, and external search indexes can differ in update mechanics, failures, and visibility timing.

**"Just test a few thousand records and add the index to production."** Test large datasets, hot-key skew, TTL/tombstones, concurrent writes, fan-out, and build/rebuild costs.

**"Indexes solve unforeseen ad-hoc query needs."** If the product constantly changes filters, full-text search, sorts, and faceting, evaluate a dedicated search solution or analytical architecture.

## 14. Practical Decision Workflow

~~~mermaid
flowchart TD
    A[List real query shapes] --> B{Full partition key and suitable clustering range?}
    B -->|Yes| C[Use primary access path, measure workload]
    B -->|No| D[Identify actual product, version, and index type]
    D --> E{Does secondary index support predicates, sort, and result count?}
    E -->|Yes| F[Benchmark index on representative data and load]
    E -->|No| G[Query-specific table or search service]
    F --> H{Meets latency, writes, consistency, cost, and recovery?}
    H -->|Yes| I[Adopt index and lifecycle plan]
    H -->|No| G
    G --> J[Define sync, backfill, and reconciliation]
    C --> K[Write query contract and tests]
    I --> K
    J --> K
~~~

Application sequence:

1. **Document each query specifically:** filter predicates, known keys, sort, limit, result size, QPS, and freshness requirements.
2. **Check the primary-key path:** can partition/clustering keys serve the query without a new index?
3. **Verify product and version:** which index types are supported, whether stable or restricted, syntax, and distribution mechanics.
4. **Compare concrete options:** secondary index, denormalized table/materialized view, application-managed index table, search/analytics.
5. **Benchmark on a representative workload:** cardinality/selectivity, hot partitions, result counts, concurrent writes, TTL, compaction, and scale.
6. **Define consistency and recovery:** when secondary read paths reflect updates, and how nodes recover/rebuild after outages.
7. **Document the decision:** which indexes exist, which queries depend on them, and what must be re-verified when upgrading or changing products.

## Conclusion

**A secondary index is an access-path choice, not a uniform feature across all wide-column systems.** Choosing an index must rest on **access patterns**, partition scope, selectivity, data distribution, write overhead, and constraints specific to the **deployed version and product**. Cassandra 2i/SASI/SAI, ScyllaDB's indexing mechanisms, Phoenix on HBase, and application-maintained index tables cannot be treated as interchangeable solutions.

When queries are stable and predictable performance is paramount, **query-driven tables** are typically a key baseline for comparison. When flexible filtering is needed, an appropriate index or separate search layer can pay off. Whichever approach is chosen, validate **read latency, write impact, result correctness, recoverability, and operational cost** before making secondary indexes a mandatory part of the architecture.
