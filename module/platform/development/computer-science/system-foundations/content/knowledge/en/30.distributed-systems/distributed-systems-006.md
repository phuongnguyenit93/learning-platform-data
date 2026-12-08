# Data Partitioning, Request Routing, and Key Distribution

When data grows beyond a single machine's storage or processing capacity, a system can split the data into multiple parts and place them across multiple nodes. This splitting approach is called **partitioning**; when the parts are distributed across multiple servers for horizontal scaling, it is commonly called **sharding**. After splitting, the system must determine which partition each record belongs to, which node a request should be routed to, and how to prevent skewed load distribution.

Three tightly coupled questions arise:

- **Data partitioning:** which key determines which partition a record belongs to?
- **Request routing:** which component knows the partition owner and forwards operations to the right node?
- **Key distribution:** are keys spread evenly in storage size, record count, and access load?

This lesson belongs to the **Distributed Foundations** chapter in the computer system foundations track. Learners will distinguish partitioning from replication, select shard keys, compare range/hash/list partitioning, understand consistent hashing and virtual nodes, analyze hotspots and data skew, and follow request routing, partition migration, and cross-shard query handling.

## 1. Why Partition Data?

A single server has limits in CPU, RAM, disk capacity, IOPS, and network bandwidth. When data or traffic exceeds that machine's capacity, a system can scale in two directions:

- **Vertical scaling:** increasing resources on a single machine, such as adding CPU, RAM, or faster SSDs.
- **Horizontal scaling:** adding multiple nodes and dividing data/work across nodes.

Data partitioning is a core technique of horizontal scaling. Instead of one database holding all records, each node manages a subset:

~~~mermaid
flowchart TB
    APP["Application"] --> ROUTER["Router / partition map"]
    ROUTER --> N1["Node A<br/>Partition 0"]
    ROUTER --> N2["Node B<br/>Partition 1"]
    ROUTER --> N3["Node C<br/>Partition 2"]
    N1 --> D1["Part of data"]
    N2 --> D2["Part of data"]
    N3 --> D3["Part of data"]
~~~

When distributed appropriately, multiple nodes can process requests in parallel, store greater total volume, and bound the scope of some operations. However, partitioning also adds complexity: requests may span multiple nodes, data can become imbalanced, node ownership can change, and cross-partition transactions are harder.

## 2. Partitioning and Sharding

**Partitioning** splits a dataset into parts according to a rule. Partitions may reside on the same machine or across multiple machines.

**Sharding** typically refers to horizontal partitioning across multiple storage/compute nodes. Each shard holds a portion of the records of the same logical dataset.

Example with an orders table of 900 million rows:

- Partitioning by month can create partitions `orders_2026_01`, `orders_2026_02`, and so on.
- Sharding by `customer_id` can distribute customers and their orders across multiple database nodes.
- A system can also partition by month first, then distribute each monthly partition across multiple shards.

Not every partition is a separate server. In a single-machine database, a partition may be purely a physical structure inside the same database. Conversely, a shard is usually tied to a distributed deployment unit with its own owner, endpoint, and lifecycle.

## 3. Partitioning Differs from Replication

These two techniques solve different problems:

- **Partitioning:** divides a dataset into distinct subsets; each partition holds a portion of the logical data.
- **Replication:** maintains multiple copies of the same data across nodes to increase fault tolerance or read capacity.

~~~mermaid
flowchart TB
    DATA["Dataset D"]
    DATA --> PART["Partitioning"]
    PART --> P0["P0: D0"]
    PART --> P1["P1: D1"]
    P0 --> REPL0["Replica P0"]
    P1 --> REPL1["Replica P1"]
~~~

In the diagram, D0 and D1 are different parts of the dataset; each part can have replicas. A distributed system typically combines both partitioning and replication: partitioning scales capacity and throughput, while replication improves availability or read capacity.

Replicas should not be called different shards. Two replicas of the same partition hold the same logical data, whereas two different partitions hold different parts of the dataset.

## 4. Choosing a Partition Key or Shard Key

A **partition key** is the attribute or combination of attributes used to determine a record's partition. In sharded systems, the term **shard key** is commonly used for the key that determines which shard holds the record.

A good shard key should satisfy several criteria:

1. **Sufficiently high cardinality:** many distinct values to spread data across partitions.
2. **Relatively even distribution:** avoid a few values accounting for most of the data.
3. **Appropriate access distribution:** avoid concentrating most requests onto one shard.
4. **Supports common queries:** frequent operations can route to few shards.
5. **Stable:** avoid changing the key frequently, which forces data movement.
6. **Available in requests:** routers can determine the shard without querying the entire cluster.

No shard key is optimal for every workload. Choosing a key based solely on record count while ignoring access frequency can still create hotspots.

## 5. Example: Choosing a Shard Key for an Order System

Suppose the system has an `orders` table with the following fields:

| Field | Meaning |
|---|---|
| `order_id` | Order identifier |
| `customer_id` | Customer identifier |
| `created_at` | Creation timestamp |
| `region` | Business region |
| `status` | Order status |
| `total_amount` | Total amount |

Options:

- **`order_id`:** high cardinality and usually evenly distributed if generated randomly, though querying a customer's order history may hit many shards.
- **`customer_id`:** groups a customer's orders onto the same shard, fitting customer-based queries; very large customers can create hotspots.
- **`created_at`:** supports time-range queries and deleting old data, though new writes continuously concentrate on the latest partition.
- **`region`:** supports regional locality, though there are few regions and load distribution can be highly skewed.

If the workload mainly displays a customer's order history, `customer_id` may be a reasonable choice. If the workload mainly looks up random individual `order_id` values, `order_id` may fit better. If both are needed, the system can maintain distributed secondary indexes or read replicas organized around another access pattern, at the cost of increased synchronization and consistency overhead.

## 6. Horizontal and Vertical Partitioning

Two common ways of splitting data are:

- **Horizontal partitioning (row partitioning):** splits rows of the same table into multiple groups. Each group has the same schema but holds different records.
- **Vertical partitioning (column partitioning):** splits columns into groups, usually keeping an identifier key to link them back together.

~~~mermaid
flowchart TB
    TABLE["Customers table: id, name, email, profile, avatar"]
    TABLE --> H["Horizontal: split by rows"]
    H --> H1["Rows 1-1000"]
    H --> H2["Rows 1001-2000"]
    TABLE --> V["Vertical: split by columns"]
    V --> V1["id, name, email"]
    V --> V2["id, profile, avatar"]
~~~

Horizontal partitioning is typically the basis of sharding. Vertical partitioning is useful when a group of columns is rarely accessed or large in size, though queries combining both groups require a join.

## 7. Range Partitioning

**Range partitioning** divides data according to contiguous intervals of the partition key. For example, `orders` partitioned by `created_at`:

| Partition | Key Range |
|---|---|
| `orders_2026_q1` | 2026-01-01 to before 2026-04-01 |
| `orders_2026_q2` | 2026-04-01 to before 2026-07-01 |
| `orders_2026_q3` | 2026-07-01 to before 2026-10-01 |
| `orders_2026_q4` | 2026-10-01 to before 2027-01-01 |

Advantages:

- Range queries can read only relevant partitions (partition pruning).
- Old data can be archived or dropped by partition.
- Naturally ordered values such as dates, sequence numbers, or geographic ranges are easy to split into ranges.

Limitations:

- New data often concentrates in the newest range.
- One range can grow much larger than others if data distribution is skewed.
- Range splits/merges and data movement require careful boundary management.

Range partitioning fits time-series data, logs, events, and workloads that frequently query by range. Future partitions should be created before data arrives to avoid insert failures due to missing partitions.

## 8. Hash Partitioning

**Hash partitioning** applies a hash function to the partition key and maps the output to a partition:

\[
partition = h(key)\bmod N
\]

Where \(h\) is a hash function and \(N\) is the number of partitions. If the hash distributes well and keys are not heavily skewed, data can be spread more evenly than with ranges.

~~~mermaid
flowchart LR
    K1["customer_id = 101"] --> HASH["Hash(key)"]
    K2["customer_id = 202"] --> HASH
    K3["customer_id = 303"] --> HASH
    HASH --> MOD["Map to partition"]
    MOD --> P0["Partition 0"]
    MOD --> P1["Partition 1"]
    MOD --> P2["Partition 2"]
~~~

Advantages:

- Distributes key values fairly evenly if the hash function is good.
- Reduces the tendency of writes to pile into a single newest interval.
- Fits equality queries on the partition key.

Limitations:

- Range queries on the key typically must touch multiple partitions.
- Hash partitioning does not automatically balance load if certain keys have high access frequency.
- Changing N in simple modulo arithmetic can remap most keys to different partitions.

Hash partitioning fits workloads whose queries primarily perform equality lookups on the key and need even key distribution.

## 9. List Partitioning

**List partitioning** maps explicitly enumerated sets of values to specific partitions. For example:

| Partition | Region Values |
|---|---|
| `region_north` | NORTH |
| `region_central` | CENTRAL |
| `region_south` | SOUTH |
| `region_other` | Remaining regions |

Advantages:

- Easy to map along known business domains.
- Enables placing data near users or applying region-specific policies.
- Supports queries filtering by values in the list.

Limitations:

- The number of distinct values may grow over time.
- Distribution across regions may be uneven.
- A large or popular value can create its own hotspot.

List partitioning is useful when the value domain is finite and carries business meaning such as country, tenant tier, or product category. If the list changes continuously, a process is needed to manage new partitions and undeclared values.

## 10. Composite Keys and Multi-Level Partitioning

A partition key can consist of multiple attributes. For example:

\[
key=(tenant\_id, created\_month)
\]

The system can partition by tenant first, then partition each tenant's data by month. This supports tenant locality and time-based data lifecycle management.

Example two-level structure:

~~~mermaid
flowchart TD
    ROOT["Orders"]
    ROOT --> T1["Tenant A"]
    ROOT --> T2["Tenant B"]
    T1 --> A1["2026-01"]
    T1 --> A2["2026-02"]
    T2 --> B1["2026-01"]
    T2 --> B2["2026-02"]
~~~

Composite keys can improve routing and query locality, though attribute order matters. If a request provides only `tenant_id` without the month, the router can route to the tenant shard first and let the database select sub-partitions; if a tenant's data spans multiple shards, queries may have to scatter-gather.

## 11. Why Can Evenly Distributed Keys Still Create Hotspots?

Even key counts do not guarantee even access load. There are at least three types of skew:

- **Storage skew:** one partition holds more bytes or records than other partitions.
- **Request skew:** one partition receives more requests than other partitions.
- **Compute skew:** certain partitions consume more CPU or I/O due to complex queries or large data.

For instance, hashing spreads 1 million customers evenly across 16 shards, yet one celebrity customer generates 30% of all requests. Every request for that customer still lands on one shard because of the shared `customer_id`.

~~~mermaid
flowchart LR
    USERS["Many distinct keys"] --> HASH["Hash distributes evenly"]
    HASH --> SHARDS["16 shards with similar size"]
    HOT["One very hot key"] --> ONE["One shard gets most requests"]
    SHARDS --> LOAD["Actual load can be skewed"]
    ONE --> LOAD
~~~

A single key can become a hotspot even with a perfect hash algorithm. In such cases, revisit access patterns, split the logical entity, add caching, use read replicas, or separate write flows.

## 12. Choosing a Shard Key by Access Pattern

Start with the list of critical queries:

| Query | Helpful Key | Achievable Routing |
|---|---|---|
| Fetch order by `order_id` | `order_id` | Single shard if `order_id` is the shard key |
| Customer order history | `customer_id` | Single shard if `customer_id` is the shard key |
| Orders within a date range | `created_at` | One or a few range partitions if time-partitioned |
| System-wide total revenue | No single shard key | Typically requires aggregating across shards or a summary table |
| Lookup by email | `email` or secondary index | May require a distributed index or multi-shard lookup |

A system can maintain multiple access paths, but every distributed secondary index adds update, consistency, and recovery overhead. Never pick a shard key for just one query; balance reads, writes, storage, transactions, and operations.

## 13. Request Routing

Once the shard key is known, the router must identify the node owning the partition. Common components:

- **Client-side routing:** a client library holds the partition map and sends requests directly to the shard.
- **Proxy/router tier:** clients send to a shared endpoint; the router looks up the map and forwards the request.
- **Coordinator:** a node coordinating queries or transactions across multiple shards.
- **Directory/catalog service:** stores mappings between keys/ranges/partitions and owners.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Router
    participant M as Metadata
    participant S as Shard
    C->>R: Request with shard key
    R->>M: Look up partition map
    M-->>R: Partition P owned by shard S
    R->>S: Forward request
    S-->>R: Result
    R-->>C: Response
~~~

Routers can cache the partition map to reduce latency, though the map can become stale after a rebalance. Systems need metadata versioning, refresh mechanisms, redirects, or bounded retries to handle stale routing.

## 14. Directory-Based Routing

In **directory-based routing**, a metadata table maps partitions or key ranges to shard owners:

| Partition ID | Key Range / Rule | Owner |
|---|---|---|
| P0 | `customer_id` range A | `shard-1` |
| P1 | `customer_id` range B | `shard-2` |
| P2 | `customer_id` range C | `shard-3` |

The router looks up the partition ID and fetches the owner's endpoint. Metadata can be stored in a control plane or a consistent configuration service.

Advantages:

- Easy to move partitions without changing every client's hash function.
- Partitions can be assigned according to capacity or geographic location.
- Supports partition splits/merges and non-uniform mappings.

Limitations:

- The metadata service must be available and consistent.
- Routers must handle stale caches.
- The mapping table can grow large if managed per key rather than per range or partition.

## 15. Deterministic Routing via Hash Modulo

A simple approach computes:

\[
shard=h(key)\bmod N.
\]

Example:

~~~python
def shard_for(key: str, shard_count: int) -> int:
    value = stable_hash(key)
    return value % shard_count
~~~

`stable_hash` must produce identical results across clients and deployment versions. Do not use a per-process randomized hash whose output changes across runs.

The major drawback of modulo routing is that when shard count N changes, most keys may map to different shards. For example, scaling from 8 shards to 9 shards changes the owner of most keys, causing heavy data migration and invalidating routing caches.

Modulo routing fits clusters with a fixed node count or simple workloads, but requires a clear plan for resharding.

## 16. Consistent Hashing

**Consistent hashing** maps both nodes and keys onto a circular hash space (ring). Each node holds one or more tokens on the ring; a key is placed at its hash position and assigned to the next node along the chosen ring direction.

When a node is added or removed, only keys in the affected token region need to change owners, instead of nearly all keys as with simple modulo N.

~~~mermaid
flowchart LR
    RING["Circular hash space 0 ... 2^m-1"]
    N1["Node A token 20"]
    N2["Node B token 90"]
    N3["Node C token 160"]
    K1["Key X = 35"]
    K2["Key Y = 120"]
    K3["Key Z = 200"]
    K1 --> N2
    K2 --> N3
    K3 --> N1
~~~

Simplified diagram: keys are assigned to the next node token along the ring direction, wrapping around from the end back to the start. Real systems may use token ranges, multiple replica owners, or metadata directories to manage placement.

Consistent hashing reduces the number of keys moved during membership changes, but does not automatically guarantee equal storage and load across all nodes. If a node has few tokens or key distribution is skewed, one node can still receive a disproportionately large region.

## 17. Virtual Nodes (vnodes)

Instead of placing each physical node at a single token, consistent hashing can create multiple **virtual nodes (vnodes)** per machine. Each vnode represents a position or range on the ring; one physical node owns multiple vnodes.

~~~mermaid
flowchart TB
    RING["Hash ring with many tokens"]
    RING --> A["Node A: vnode A1, A2, A3"]
    RING --> B["Node B: vnode B1, B2, B3"]
    RING --> C["Node C: vnode C1, C2, C3"]
~~~

Benefits:

- Spreads many small ranges around the ring.
- When adding a node, a subset of vnodes can move from existing nodes to the new node.
- Supports heterogeneous node capacities via different vnode counts or weights.
- Reduces per-node storage variance compared to one token per node.

Costs:

- Increases metadata and number of ranges to manage.
- Rebalancing involves more small units.
- Vnodes do not automatically balance request skew caused by an ultra-hot key.

## 18. Rebalancing and Partition Migration

When adding nodes, removing nodes, or capacity changes across nodes, the system must **rebalance** to redistribute partitions. General steps:

1. Compute new placement for selected partitions.
2. Select partitions to migrate.
3. Copy a data snapshot to the destination node.
4. Synchronize writes generated during the copy.
5. Fence or pause writes on the old owner, then sync final trailing changes.
6. Switch owner and epoch in metadata in a controlled cutover operation.
7. Routers refresh the partition map; requests using stale maps must be rejected or redirected.
8. Clean up old data once in-flight requests finish and no valid old writer remains.

~~~mermaid
flowchart TD
    PLAN["Plan migration"] --> COPY["Copy snapshot to new node"]
    COPY --> CATCHUP["Catch up writes / log"]
    CATCHUP --> FENCE["Fence or lock old owner"]
    FENCE --> SWITCH["Switch owner in metadata"]
    SWITCH --> ROUTE["Router refreshes partition map"]
    ROUTE --> CLEAN["Clean old copy after safe window"]
~~~

During migration, in-flight requests, retries, and concurrent writes must be handled carefully. Updating metadata without syncing data loses updates; allowing both old and new owners to accept writes unchecked can cause split-brain.

## 19. Epochs, Fencing Tokens, and Stale Routing

A partition owner can be associated with an increasing **epoch** or generation number. On each ownership transfer, the control plane increments the epoch. Write requests carry the current epoch; a node rejects writes with stale epochs.

Example:

| Time | Owner | Epoch |
|---|---|---:|
| Before rebalance | `shard-A` | 41 |
| After cutover | `shard-B` | 42 |

If a stale router sends a write to `shard-A` with epoch 41, `shard-A` can reject it because it is no longer the owner. The router refreshes metadata and retries against `shard-B`. Fencing tokens stop an old owner from continuing writes after ownership moves.

Epochs work only if every relevant write path checks the token and the epoch issuer has appropriate consistency. If an old node can invent a higher epoch or skip validation, fencing cannot protect data.

## 20. Hot Keys and Hotspot Mitigation Strategies

When a key receives disproportionate traffic, every request for that key concentrates on a single shard. Mitigation approaches depend on the operation:

- **Read caching:** keep read copies near the application or in a distributed cache.
- **Read replicas:** distribute reads for the same partition if the consistency model permits.
- **Key salting:** append a suffix/bucket to keys to split write load; requires fan-out or merging when reading the entire logical key.
- **Time bucketing:** partition data by time so a hot key does not accumulate unboundedly in a single partition.
- **Splitting large entities:** divide a large logical entity into sub-buckets if business logic permits.
- **Queues and rate limiting:** smooth bursts and cap request rates to a single shard.

Example of key salting:

~~~text
original key: campaign-2026

campaign-2026#0
campaign-2026#1
campaign-2026#2
campaign-2026#3
~~~

Buckets can spread across multiple shards. When aggregating view counts, the application sums values across buckets. This trades one concentrated write for distributed writes and an aggregate read; aggregate accuracy and latency must be considered.

Buckets can be picked by hashing an event ID or via counters/round-robin. If every write picks the same bucket, salting will not reduce the hotspot. For counters, sharded counters can be summed; for data requiring ordering or balance updates, business invariants must hold during merging.

Not every hot key can be split arbitrarily. For example, an account balance requires serialized writes; splitting across buckets alters semantics and requires careful reconciliation.

## 21. Scatter-Gather and Multi-Shard Queries

If a query lacks the shard key or requires a global aggregation, the router may have to send the query to multiple shards (**scatter**) and combine results (**gather**).

~~~mermaid
flowchart TB
    Q["Query without shard key"] --> R["Coordinator"]
    R --> S1["Shard 1"]
    R --> S2["Shard 2"]
    R --> S3["Shard 3"]
    S1 --> G["Gather / merge"]
    S2 --> G
    S3 --> G
    G --> RES["Aggregated result"]
~~~

Scatter-gather can increase:

- Number of network round trips.
- CPU and I/O across multiple shards.
- Overall latency, often dominated by the slowest responding shard.
- Memory needed for merging, sorting, or aggregating.
- Risk of results not reflecting a single consistent snapshot without distributed snapshot mechanisms.

Query planners can optimize via partition pruning, predicate pushdown, partial aggregation, and limiting involved shards. Schema and index design should favor common queries routing to a single shard or a small subset of shards.

## 22. Cross-Shard Transactions

A transaction updating data within one shard is usually much simpler than one spanning multiple shards. When multiple shards must be updated together, the system needs commit coordination and partial-failure handling.

Common approaches:

- **Two-phase commit (2PC):** the coordinator asks participants to prepare, then decides commit or abort. It provides atomic commit under appropriate assumptions and implementation, though coordinator or participants may block on failure.
- **Saga:** breaks the workflow into local transactions with compensating actions if a later step fails. Sagas are not global physical rollbacks; compensations are new business actions.
- **Locality design:** place data frequently updated together on the same shard to minimize cross-shard transactions.

For example, transferring money between two accounts on two shards may require 2PC or a business protocol with intermediate states and reconciliation. Never assume two independent `UPDATE` commands sent to two shards commit atomically on their own.

## 23. Replication, Consistency, and Partition Placement

Once a partition is assigned to a shard owner, the system can maintain replicas of that partition. Replicas can serve reads or take over when the primary fails.

Questions to answer:

- Is replication synchronous or asynchronous?
- May reads be served from lagging replicas?
- Are writes acknowledged after primary write or after sufficient replicas confirm?
- On failover, how does the new node determine the commit point?
- How do routers discover the new owner?

Partition placement decides which node group owns which data; replication decides where copies of each partition live. These two decisions work together but do not replace each other.

## 24. Partition Pruning and Data Lifecycle Management

In databases supporting internal partitioning, the optimizer can eliminate partitions irrelevant to query predicates. For example, a query on `created_at` reads only the matching monthly partitions rather than scanning all data.

Illustrative SQL example of monthly range partitioning in PostgreSQL:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at DATE NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
) PARTITION BY RANGE (created_at);

CREATE TABLE orders_2026_01
    PARTITION OF orders
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');

CREATE TABLE orders_2026_02
    PARTITION OF orders
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');

SELECT order_id, total_amount
FROM orders
WHERE created_at >= DATE '2026-02-01'
  AND created_at <  DATE '2026-03-01';
~~~

This is partitioning inside a single PostgreSQL database; it does not automatically create shards across multiple machines. Distributing across multiple nodes requires a sharding layer or distributed DBMS with its own placement and routing mechanisms.

Time-based partitioning also aids retention: detaching, archiving, or dropping old partitions can be cheaper than row-by-row deletion, depending on the DBMS and retention rules. Always check foreign keys, indexes, backups, and replication before dropping partitions.

## 25. Simple Router Example and Limitations

A simple router can accept a shard key, compute the partition, and look up the owner table:

~~~python
def route_request(customer_id, partition_map):
    partition_id = stable_hash(customer_id) % partition_map.partition_count
    owner = partition_map.owner_of(partition_id)
    return send_to(owner, customer_id)
~~~

This code illustrates only the logical steps. In real systems:

- `stable_hash` must be consistent across all clients and languages.
- `partition_map` needs versioning and refresh mechanisms.
- Hash modulo is inconvenient when the partition count changes.
- `send_to` needs timeouts, bounded retries, and idempotency when requests can produce side effects.
- The owner may be transitioning states or unavailable.
- Authorization and tenant isolation must be checked independently of routing.

Never trust a partition ID supplied directly by an end user. The server must validate the tenant/key and resolve the owner from trusted metadata.

## 26. Failure Modes in Routing and Partitioning

| Failure | Cause | Typical Mitigations |
|---|---|---|
| Stale partition map | Router holds outdated metadata | Map versioning, redirects, refresh, bounded retries |
| Hot shard | Key or request skew | Caching, salting, key splitting, rate limiting, capacity scaling |
| Uneven storage | Skewed ranges or tenant sizes | Range split/merge, partition migration |
| Node unavailable | Owner node failed or disconnected | Replica failover, queues/retries, circuit breakers |
| Duplicate writes | Client retries after ambiguous timeout | Idempotency keys, deduplication |
| Split-brain owner | Both old and new owners accept writes | Epochs, fencing tokens, consensus/control plane |
| Cross-shard timeout | One slow participant | Deadlines, partial result policies, transaction recovery |
| Metadata outage | Router cannot fetch partition map | Controlled caching, HA control plane, fail-safe policy |

Never retry indefinitely when a router encounters a stale owner or unavailable shard. Retries need backoff, jitter, deadlines, and budgets so they do not amplify incidents.

## 27. Partitioning Design Process

A practical workflow:

1. **Measure the workload:** volume, record counts, read/write rates, key sizes, access frequencies, and query patterns.
2. **Identify invariants:** which data must be updated together or requires atomic transactions?
3. **Select partition key:** evaluate cardinality, skew, locality, and routability.
4. **Select strategy:** range, hash, list, or composite/hierarchical.
5. **Estimate partition count:** account for growth, node capacity, and operational limits.
6. **Design router:** client-side, proxy, coordinator, or directory service.
7. **Design metadata:** versions, owners, epochs, and cache invalidation.
8. **Design rebalance:** snapshot copy, log catch-up, cutover, fencing, and cleanup.
9. **Validate multi-shard queries:** scatter-gather, aggregates, joins, and transactions.
10. **Measure skew:** track storage, requests, compute, and hot keys separately.
11. **Rehearse failures:** node down, stale map, network partition, retries, and ownership transfers.
12. **Monitor post-deployment:** per-shard latency, throughput, queues, disk, CPU, replication lag, and route retry counts.

## 28. Observing Distribution and Routing in Operations

Useful metrics:

- Record count and byte size per partition/shard.
- Read/write requests per second per shard.
- CPU, memory, disk IOPS, and network throughput per node.
- p50/p95/p99 latency by partition key or route.
- Scatter-gather request counts and shards involved per query.
- Queue depth, replication lag, and transaction aborts.
- Partitions migrating, copy rate, and catch-up duration.
- Rate of requests redirected due to stale metadata.
- Top keys by read/write frequency and data size.

Do not look only at cluster-wide averages. A cluster at 35% average CPU can still have one shard pegged at 100% CPU becoming a bottleneck. Dashboards must show percentiles and top shards/keys.

## 29. Common Misconceptions

1. **Equating partitioning with replication:** partitions hold distinct subsets; replicas hold copies of the same data.
2. **Assuming partitioning always means sharding:** partitions can reside on a single machine; sharding distributes across nodes.
3. **Assuming hash partitioning guarantees even load:** hashing balances key counts, not access frequency.
4. **Assuming range partitioning is always best for queries:** queries without matching range predicates may scan many partitions.
5. **Assuming shard keys affect only storage:** they also determine routing, locality, transactions, and hotspots.
6. **Assuming hash modulo scales node count easily:** changing N can remap most keys.
7. **Assuming consistent hashing balances everything automatically:** it limits remapping during membership changes, but still needs tokens/vnodes and skew monitoring.
8. **Assuming a hot key can be solved just by adding nodes:** all requests for the same key may still land on the same owner.
9. **Assuming router map caches need no versioning:** stale metadata can send writes to an owner that already lost authority.
10. **Assuming rebalancing is just copying files:** it requires syncing new writes, fencing, cutover, and cleanup.
11. **Assuming scatter-gather costs the same as a single-shard query:** latency and resource cost depend on participating shards and the slowest shard.
12. **Assuming multi-shard transactions are automatically atomic:** 2PC, sagas, or suitable business design are required.
13. **Assuming PostgreSQL partitioning creates a database cluster:** internal table partitioning does not automatically distribute data across machines.
14. **Assuming equal key counts mean equal storage and compute:** storage skew, request skew, and compute skew must be measured separately.

## 30. Key Takeaways

Partitioning splits a dataset into parts; sharding distributes those parts across multiple nodes. The partition key decides where data lives and typically determines how requests are routed. Ranges suit ordered data and range queries; hashing spreads keys; lists map finite value domains; composite keys enable multi-level partitioning.

Routers use client-side maps, proxies, coordinators, or directory services to locate owners. Hash modulo is simple, but changing shard counts remaps many keys; consistent hashing with virtual nodes limits movement during membership changes. Still, no algorithm eliminates hot keys or request skew on its own. Rebalancing requires copying, catch-up, fencing, ownership switching, and controlled routing updates.

Queries without the shard key may require scatter-gather; multi-shard transactions require coordination mechanisms like 2PC or sagas. Partitioning differs from replication, and table partitioning within one database does not automatically create distributed sharding. **Choose partition keys from workloads and business invariants, then design routing, rebalancing, and skew observability as parts of a single cohesive system.**
