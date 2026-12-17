# Single-Node and Multi-Node: Introduction to Replication, Sharding, and Trade-offs

A database that performs well on a single machine can hit limits as users, data volumes, or availability requirements grow. Two key architectural directions must be distinguished: **replication** creates copies of data across multiple nodes, whereas **sharding** splits data into subsets stored and processed across multiple nodes. They solve different problems and are often combined in distributed systems.

This lesson belongs to the **Database Architecture** chapter of **DATABASE_FUNDAMENTALS**. Learners need to grasp foundational DBMS architectural choices—from relational and non-relational models, tables, keys, and integrity constraints to SQL queries, transactions, concurrent access, indexing, connectivity, and data warehouse operations. Here, the focus is deciding **when a single node suffices, when multiple nodes are needed, and what price is paid in consistency, latency, recoverability, and operations**.

We use an illustrative retail application with three datasets:

- `customers`: customer accounts and contact addresses.
- `orders` and `order_items`: orders and purchased product lines.
- `inventory`: remaining quantity of each product.

The app must record orders accurately, avoid overselling inventory, retrieve order history quickly, and remain available if one machine fails. These requirements show that **performance** and **correctness** must be evaluated together.

## 1. How Do Single-Node and Multi-Node Differ?

A **node** in this context is a component running a DBMS, typically tied to a virtual machine, physical server, or runtime environment with defined resources and failure domain. "Single-node" does not mean the application also runs on one machine: many application instances can connect to one database server. Conversely, "multi-node" can involve multiple processes or machines serving one data system, yet **it only genuinely improves fault tolerance if nodes do not share a single point of failure**.

A typical single-node DBMS architecture:

```mermaid
flowchart LR
    U["Users"] --> A["Application / API"]
    A --> D["Single-node DBMS<br/>Data + indexes + transaction log"]
    D --> S["Storage"]
    D -. "Scheduled backup" .-> B["Backup repository"]
```

Here, a single-node DBMS handles reads/writes, enforces locks and constraints, coordinates transactions, maintains indexes, and provides durability through its own mechanisms. Applications can open many connections, while data processing remains centered on one DBMS server.

### Strengths of a Single-Node Architecture

- **Easier to understand and deploy:** fewer network hops, less distributed state, centralized query paths and logs.
- **Convenient transactions:** relational DBMSs normally provide ACID, locks, foreign-key constraints, and `JOIN`s within one engine.
- **Flexible querying:** easy to tune with indexes, query plans, and schema refinements before distributing data.
- **Simpler operations:** backups, monitoring, upgrades, and performance debugging involve fewer failure modes.

### Limitations to Recognize

- **Resource ceiling:** CPU, RAM, I/O speed, bandwidth, and storage capacity on one machine are finite.
- **Single point of failure:** if the machine, disk, OS, or DBMS halts, data service stops until restored.
- **Disruptive maintenance:** upgrades or major operations may cause downtime without failover mechanisms.
- **Resource contention:** heavy analytical reads, transactional writes, and index maintenance can interfere with one another.

A single node can still be the **right and sufficient** choice for many applications. Before adding nodes, measure slow queries, fix indexes and schemas, tune connection pools, add appropriate caching, review configuration, optimize storage, and locate actual bottlenecks. Adding nodes does not fix bad SQL or poorly designed business keys.

## 2. Vertical Scaling vs. Horizontal Scaling

| Scaling Approach | Action | What Can It Help With? | Limits / Trade-offs |
| --- | --- | --- | --- |
| **Vertical scaling (scale up)** | Increase CPU, RAM, IOPS, storage, or move to a stronger machine | Boosts single-node capacity with minimal application change | Hardware costs rise; hardware ceilings and single point of failure remain if only one node |
| **Horizontal read scaling** | Add replicas capable of serving read queries | Offloads read traffic from primary write node for lag-tolerant queries | Lag between replicas; writes usually still route to the authorized writer |
| **Horizontal data/write scaling** | Split data into shards across nodes or node groups | Distributes storage and read/write load by key | Routing, cross-shard queries, rebalancing, and complex distributed transactions |
| **Separating OLTP and OLAP** | Move heavy reports to pipelines and an analytical warehouse | Prevents resource contention with transactions; optimizes historical aggregations | Sync overhead, data quality handling, and reporting lag |

Adding servers does not always scale the same dimension. **Replicating the entire dataset onto three nodes does not divide distinct data size by three**: every node still holds nearly the same dataset. Conversely, **splitting data across three shards does not automatically provide redundancy**: if each shard has only one copy, losing that shard's host loses access to its data subset.

## 3. Replication: Keeping Multiple Copies of the Same Data

**Replication** maintains multiple copies of data across nodes. Replicas improve availability, speed up recovery when a node stops, and in some architectures distribute read traffic.

Example **primary–replica** model (also called leader–follower in many systems):

```mermaid
flowchart LR
    A["Application"] -- "Writes" --> P["Primary<br/>accepts writes"]
    A -. "Lag-tolerant reads" .-> R1["Read replica 1"]
    A -. "Lag-tolerant reads" .-> R2["Read replica 2"]
    P -- "Stream changes" --> R1
    P -- "Stream changes" --> R2
```

In this model, the primary typically handles writes and streams changes to replicas. Replicas can serve eligible read queries if technology and settings permit. When the primary stops, **failover** selects/promotes an eligible replica as the new primary, requiring safeguards so two primaries never accept conflicting writes.

### Replication Is Not Backup

| Replication | Backup |
| --- | --- |
| Keeps live copies updated close to the source | Captures recovery checkpoints at one or more times |
| Supports continuous access and failover | Supports recovery from accidental deletes, corruption, ransomware, or logic bugs |
| Erroneous `DELETE` replicates to replicas | Older intact backups can restore pre-deletion records |
| Requires monitoring lag, sync, replicas, and role switches | Requires retention policies, integrity checks, and restore drills |

To protect critical data properly, you generally need **both replication and backups**, placed across appropriate storage and failure domains.

### 3.1. Synchronous vs. Asynchronous Replication

**Synchronous replication** generally requires one or more replicas to meet an acknowledgment condition **before** the primary reports a write committed. Depending on the DBMS and configuration, that acknowledgment may mean received in memory, written durably to a log, or applied. Do not assume "synchronous" automatically means every replica returns identical fresh reads at the exact response instant.

**Asynchronous replication** lets the primary confirm writes before replicas catch up. In return, if the primary fails during the replication lag window, a promoted replica **may lack writes already confirmed to the application**.

| Criterion | Synchronous | Asynchronous |
| --- | --- | --- |
| Write path | May wait for replica acknowledgment | Typically does not wait for replicas to catch up |
| Write latency | Increases if replicas or network are slow | Usually lower on the primary write path |
| Risk of losing committed writes if primary dies | Can be reduced per configured sync level and failover rules | Can lose changes not yet shipped to the promoted replica |
| Ability to keep writing if replicas disconnect | Can block or degrade if required replica count isn't met | Primary typically continues writing if local conditions allow |
| Operational burden | Monitoring quorum, timeouts, role switches | Monitoring lag and acceptable data-loss bounds |

Systems can use **hybrid combinations**, such as requiring synchronous confirmation from one nearby replica while replicating asynchronously to a distant one. Inspect exact **commit acknowledgment** rules per product rather than relying only on "sync/async" labels.

### 3.2. Replication Lag and Stale Reads

A common scenario:

1. A customer creates `order-101` on the primary and receives success.
2. The UI immediately calls the view-order API, which reads from a replica lagging by a few seconds.
3. The replica has not applied the new row yet, so the API returns "not found."

This demonstrates missing **read-your-writes consistency** when reading from replicas. Mitigations include:

- Reading state immediately after writes from the primary or a suitably consistent source.
- Using session/sticky routing so related reads hit a node that has seen the write.
- Waiting for a replica to reach the required log position/version before responding, if supported by the DBMS.
- Accepting delayed reads with clear UI expectations for non-real-time views like trend dashboards.

Never assume a `SELECT` result proves the latest data exists on every replica. Record freshness depends on replication design and read routing.

### 3.3. Other Topologies

- **Single-leader, multi-follower:** simpler write path; fits many transactional systems. Write load remains concentrated on the leader.
- **Multi-leader:** multiple regions/nodes accept writes, sometimes reducing geographic write latency while requiring conflict resolution and change ordering.
- **Leaderless (quorum-oriented):** multiple replicas participate in reads/writes and reconcile versions; consistency depends on DBMS mechanisms, quorums, repair, and conflict resolution.

Not all DBMSs support these topologies or implement them identically. "Multi-leader" does not magically solve concurrent edits to the same row in two places; "leaderless" does not mean any two operations share a single global order.

## 4. Failover: When the Writing Node Fails

A failover workflow typically includes:

1. **Failure detection** via health checks and corroborating evidence; avoid false positives from brief network slowness.
2. **Enforcing a single writer** through election/coordination and *fencing* (revoking write access from the old primary).
3. **Selecting an eligible replica** based on health, sync state, and data-loss policy.
4. **Rerouting application connections** to the new primary.
5. **Recovering and resynchronizing** the old primary before rejoining.

If the old primary keeps running while network-isolated and a replica is promoted so both accept writes, **split-brain** occurs. Write histories diverge and become hard to reconcile. Leader-election and quorum systems implement rules against split-brain, yet configuration, infrastructure, fencing, and failover mechanics remain critical.

**Detection and promotion times** usually introduce a brief disruption; adding replicas never guarantees "zero application errors." Applications must handle dropped connections, ambiguous commit outcomes, timeouts, and controlled retries.

### RPO and RTO: Two Different Questions

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time during an outage. A 5-minute RPO target means the design aims to avoid losing more than 5 minutes of recent data in defined scenarios; it is not automatically guaranteed merely by having replicas.
- **RTO (Recovery Time Objective):** target duration to restore service to an acceptable operational state.

For instance, a content website might tolerate losing a few minutes of view counters, whereas a payment system enforces far stricter bounds for confirmed transactions. RPO and RTO must tie to explicit failure scenarios and restore drills; do not confuse **targets** with **measured actuals**.

## 5. Sharding: Splitting Data Across Multiple Parts

**Sharding** partitions a dataset into multiple **shards**, typically horizontally by rows/records (horizontal sharding), so shards are stored or processed on separate nodes or node groups. Each shard holds an intentional subset of the total data.

Suppose there are millions of orders distributed by `customer_id`:

```mermaid
flowchart TD
    A["Application"] --> R["Router / shard directory"]
    R --> S1["Shard A<br/>customer group 1"]
    R --> S2["Shard B<br/>customer group 2"]
    R --> S3["Shard C<br/>customer group 3"]
    S1 --> D1["Orders + order_items"]
    S2 --> D2["Orders + order_items"]
    S3 --> D3["Orders + order_items"]
```

In this example, a customer routes to the shard owning their orders, so per-customer history queries touch only the relevant shard. However, a "system-wide daily revenue" report may need to aggregate across all shards or use an analytical data warehouse.

### 5.1. Distinguishing Shard and Partition

These terms are sometimes used interchangeably, so clarify:

- **Partition:** a slice of data split by a rule—for example, monthly partitions of a partitioned table on **the same DBMS/node**. DBMS partitioning does not imply data spans multiple machines.
- **Shard:** emphasizes distributing subsets of data across **independent nodes or node groups for storage and compute capacity**.
- **Replica:** a **copy** of a dataset or shard, not a distinct subset meant to split storage capacity.

A distributed engine may manage hundreds of internal partitions across nodes. At the application tier, shards reflect the routing layout used by the app or DBMS. Exact relationships among shard, partition, tablet, chunk, or range depend on the product.

### 5.2. Choosing a Shard Key

The **shard key** determines which shard owns each record. Common strategies:

| Strategy | Example | Strengths | Risks |
| --- | --- | --- | --- |
| **Range-based** | `customer_id` 1–100,000 on A, 100,001–200,000 on B | Contiguous range scans are convenient | Monotonically increasing keys create hot shards at the top end; uneven distribution |
| **Hash-based** | Hash `customer_id`, map hash to bucket and shard | Spreads data evenly if keys are diverse | Range queries on original keys are hard to optimize; changing shard count needs remapping |
| **List / Geo / Tenant** | Each tenant group or region assigned to a shard | Useful for isolation, compliance, or operational boundaries | One oversized tenant/region becomes a hot shard |
| **Time-based** | January data on Shard A, February on B | Fits event streams and retention policies | Live writes concentrate on the newest shard |

A good shard key is **present in critical queries, balances load well, and keeps records needing atomic transactions on the same shard**. If a query omits the shard key, the system may fall back to *scatter–gather*: querying every shard and merging results.

For example, when sharded by `customer_id`, "get orders for customer 42" routes cleanly; "get all orders containing product 99 across all customers" has no single target shard without a separate distributed index or aggregation mechanism.

### 5.3. Data Routing Methods

A naive experiment formula is:

```text
shard_id = hash(customer_id) % shard_count
```

Its flaw: changing `shard_count` from 4 to 5 **moves most keys to different shards**, triggering massive data migration. Production systems typically use **virtual buckets**, **consistent hashing**, or a **shard directory** to control movement.

Example using virtual buckets:

```text
customer_id
  → stable_hash(customer_id)
  → virtual_bucket (e.g., 1 of 256 buckets)
  → shard_directory[bucket]
  → assigned physical shard

Applications must look up the active routing path;
when migrating a bucket, handle data transfer and concurrent writes safely.
```

No strategy is free. Adding shards generally requires **rebalancing/resharding**, tracking migrated ranges, validating queries mid-migration, and updating client routing.

### 5.4. Hot Shards and Skew

Suppose 90% of revenue comes from one huge enterprise client, and all its orders land on one shard under `customer_id` sharding. Even if row counts look even across shards, the shard serving that client can overload.

**Even row distribution does not mean even traffic distribution.** Monitor read/write rates, connections, CPU, latency, storage, lock waits, and transaction sizes per shard. Sometimes a huge tenant must be subdivided or isolated onto dedicated storage, changing how that tenant's reads and transactions are guaranteed.

## 6. Combining Sharding and Replication

Production multi-node architectures usually require **both sharding and replication**: each shard gets one or more replicas to avoid losing availability when a node fails.

```mermaid
flowchart TD
    APP["Application"] --> ROUTER["Router by shard key"]
    ROUTER --> A["Shard A"]
    ROUTER --> B["Shard B"]
    A --> AP["A: primary"]
    A --> AR["A: replica"]
    B --> BP["B: primary"]
    B --> BR["B: replica"]
    AP -- "Replicate A" --> AR
    BP -- "Replicate B" --> BR
```

Looking at the diagram:

- Shard A and Shard B hold **different subsets of data**.
- Shard A's primary and replica hold **copies of subset A**.
- Same for Shard B; some products avoid per-shard primaries yet still manage replica placement.
- Failover on Shard A does not necessarily halt Shard B; however, shared routers or coordination services can still become single points of failure if left unredundant.

**Replica count example:** 4 logical shards with 3 replicas each yield **12 shard copies**. You do not strictly need 12 separate physical machines: one host may hold multiple shard replicas depending on placement rules. To survive host failures, replicas of the **same shard** must sit across separate failure domains.

If total logical data is estimated at 600 GB with 3 full copies per shard, raw replicated data alone approaches **1.8 TB before indexes, logs, metadata, free-space overhead, and compression**. Replication increases total physical footprint. Sharding shrinks the logical dataset **each shard group** holds, without eliminating replica multiplication.

## 7. Data Consistency: One Truth, Multiple Observations

Even on a single node, two queries can see different states due to isolation levels and concurrent transactions. Once data is replicated or sharded, network latency, update ordering, and cross-node coordination come into play.

Distinguish clearly:

- **ACID transaction:** atomicity, consistency with defined constraints, isolation, and durability of one transaction.
- **Replication consistency:** how and when different replicas and clients observe updated values.
- **Isolation level:** how concurrent transactions affect each other's visibility and outcomes.
- **Application consistency:** business invariants such as "a paid order must have a corresponding payment" or "never sell negative stock."

A strongly replicated system can still let apps **commit invalid business data** without proper constraints; conversely, an eventually consistent system can fit well when sync lag and reconciliation are acceptable.

### 7.1. Common Observation Models

| Concept | Practical Meaning | Example |
| --- | --- | --- |
| **Strong / linearizable consistency** | Eligible operations appear to execute in a single valid order at real-time points per system model | Once a write completes, subsequent linearizable reads see that update or a newer one |
| **Eventual consistency** | Once updates stop and operating conditions hold, replicas eventually converge | Activity feeds lagging a few seconds behind source |
| **Read-your-writes** | A session can read back what it just wrote | Updating a shipping address then reloading the address page displays the new value |
| **Causal consistency** | Causally related operations are observed in logical order | A reply never appears before the comment it responds to within guaranteed causal contexts |
| **Snapshot consistency** | Reads records from a consistent point-in-time snapshot per mechanism | Reports never mix half-before and half-after states of a change batch when using snapshots |

Consistency names and implementations **vary across DBMSs**. Never see a `QUORUM` read setting in one product and assume it provides multi-row transactions or linearizability across all operations.

### 7.2. What Is the Quorum Idea?

In some replicated systems, suppose an object has `N` replicas, writes wait for `W` acknowledgments, and reads query `R` replicas. The condition **`R + W > N`** ensures **overlap between read and write replica sets** under compatible replica/quorum models.

For example, with `N = 3, W = 2, R = 2`, any pair of two replicas shares at least one replica. Yet **set overlap alone does not guarantee linearizability**. Knowing what a reader sees also requires knowing how the DBMS picks newer versions, handles concurrent writes, behaves under sloppy quorums, resolves conflicts, repairs diverged replicas, and handles commit rules. Use the formula for **initial reasoning**, not as a standalone guarantee independent of product specifics.

## 8. Transactions When Data Spans Multiple Shards

In a single-node relational DBMS, one transaction routinely updates multiple tables:

```sql
BEGIN;

UPDATE inventory
SET quantity_available = quantity_available - 1
WHERE product_id = 101
  AND quantity_available >= 1;

-- Application checks that UPDATE affected exactly 1 row.
-- Only then inserts orders/order_items in the same transaction.

COMMIT;
```

This is an **illustrative skeleton**. In production, if `UPDATE` affects zero rows or order insertion fails, issue **`ROLLBACK`**—never call `COMMIT` unconditionally. Customer, order, and line-item values must be validated and written per business rules.

When `orders` is sharded by `customer_id` while `inventory` is sharded by `product_id`, placing an order touches **two different shards**. A local single-shard transaction **does not cover** the inventory shard update.

Some systems support **distributed transactions** using consensus coordination, distributed commits, or similar mechanisms. For instance, **two-phase commit (2PC)** runs a prepare phase followed by a commit/abort decision across participants, introducing network overhead, coordination, and blocking risk during failures. Not every DBMS uses 2PC, and 2PC alone does not solve availability, leader coordination, or full recovery.

Without cross-shard ACID transactions, a business alternative is a **saga**—breaking workflows into local transactions with compensating steps if downstream steps fail.

Illustrative order workflow skeleton:

```mermaid
flowchart TD
    A["Receive request with unique request_id"] --> B["Write PENDING order request"]
    B --> C["Request stock reservation at inventory service"]
    C --> D{"Reservation succeeded?"}
    D -- "Yes" --> E["Confirm order and proceed"]
    D -- "No" --> F["Mark failed"]
    E --> G["Finalize after business checks"]
    F --> H["Return reason and allow valid retry"]
```

This diagram **does not cover full payment handling**; instead, it illustrates separating responsibilities: unique request IDs for deduplication, intermediate states, timeouts, and release/compensation when later steps fail.

Techniques frequently needed when coordinating across shards/services:

- **Idempotency:** retrying a request with the same `request_id` never duplicates business effects.
- **Outbox pattern:** save business state and intended outbound event in the same local transaction; a publisher process later delivers events with retries, while consumers deduplicate.
- **Compensation:** business action undoing an earlier step, such as releasing reserved stock—not an instant physical rollback of the whole chain.
- **Deadlines/timeouts and explicit states:** avoid holding resources indefinitely when a component stalls.
- **Reconciliation:** periodically scan stuck orders or cross-system discrepancies and resolve them safely.

If business rules demand strict invariants across multi-shard data, evaluate **whether they belong on the same shard**, whether to adopt a DBMS with strong distributed transactions, or whether to adjust business boundaries. Moving from a single-node DBMS to multiple shards while assuming foreign keys and unique constraints automatically remain global is a classic design error.

## 9. How Keys, Indexes, and Queries Change Under Sharding

An initial relational table design:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC);
```

On a **single node**, this query can use the index to fetch order history:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Once sharded by `customer_id`, the app must know **how to route to customer 42's shard**. The `(customer_id, created_at)` index inside each shard helps searches within that shard, yet **does not route the query to the right shard**. Routing is an extra layer handled either by a distributed DBMS or the application.

Design implications become clear:

| Topic | Single DBMS / Node | Sharded Across Multiple Shards |
| --- | --- | --- |
| **Primary key** | DBMS enforces uniqueness across the entire managed table | Must decide if uniqueness is **global** or per-shard; composite `(shard_key, local_id)` or global IDs are common patterns |
| **Unique constraint** | E.g., unique email is easy to declare on one table | Emails may span shards; needs routing, global indexes, or coordination |
| **Foreign key** | Cross-table FKs inside one DBMS are directly checked | Cross-shard FKs may be unsupported or expensive; verify product capabilities |
| **JOIN** | DBMS optimizes joins on locally accessible data | Cross-shard joins may ship data over networks or require pre-aggregation/read models |
| **ORDER BY + LIMIT** | Single query plan over the table | Global top-20 may require fetching from every shard, merging, and re-sorting globally |
| **Transactions** | Can span multiple tables inside one managed scope | Multi-shard transactions need distributed capabilities or alternative coordination |

Never assume adding shards speeds up every query. If a query fans out to 20 shards, **end-to-end latency often tracks the slowest shard** plus network and merge overhead. Global aggregations usually fit better in analytical pipelines or OLAP warehouses.

## 10. CAP: Understanding Partition Limits Accurately

In distributed systems, a **network partition** occurs when some nodes cannot reach others even though both groups remain running. CAP reminds us that under a partition, a system cannot simultaneously guarantee both:

- **Consistency (C in CAP):** consistency meaning reads/writes behave like a single copy (*linearizability*), not simply "data passes SQL constraints."
- **Availability (A in CAP):** requests to healthy nodes receive valid non-error responses in the model's formal sense—not "99.9% uptime" on an operations dashboard.
- **Partition tolerance (P):** the system must handle network splits.

Because real networks **can** partition, during a split a system preserving linearizability for an object may reject or delay requests on the minority/disconnected side; a system prioritizing responses may return stale values or require reconciling updates later.

Saying "pick any two of three" is misleading: architects do not flip a permanent CP/AP switch that dictates every operation in all states. During normal networking, systems also trade off **latency vs. consistency** (often framed via PACELC), performance, recovery behavior, and per-operation guarantees. Always analyze **failure scenarios, operation types, configuration, and exact DBMS behavior**.

## 11. Core Trade-offs When Moving from Single-Node to Multi-Node

| Criterion | Single Node | Multi-Node Replication | Multi-Node Sharding |
| --- | --- | --- | --- |
| **Distributable logical data capacity** | Bounded by single-host capacity | Replicas hold copies of the same data, so capacity is not split | Splits distinct subsets of data across shards |
| **Read load** | Concentrated on one node | Can offload to read replicas subject to freshness bounds | Splits by key; global reads may fan out |
| **Write load** | One primary write path | Primary–replica typically does not scale primary writes | Distributes writes across shards if key distribution is balanced |
| **Availability** | Depends on single host and restore plan | Supports failover when designed and operated well | Improves fault tolerance only if each shard is replicated with no shared SPOF |
| **Consistency** | Mostly local transactions and isolation | Adds replica lag, ordering, and commit ack concerns | Adds cross-shard transactions, constraints, and coordination |
| **Queries** | Joins and aggregations are simpler | Replica reads use similar SQL with lag | Global queries, joins, and sorts can incur network cost |
| **Cost** | Lower initial infrastructure | Extra hosts, network, and storage for copies | Routers, metadata, rebalancing, observability, plus shard replicas |
| **Operations** | Centralized backups/restores, upgrades, monitoring | Must manage failover, replication lag, and split-brain | Must manage shard placement, hot shards, data moves, and partial outages |

These are general trends, not rigid boundaries. Distributed DBMSs can offer SQL, transactions, and automatic shard balancing—whose costs and guarantees still require verification. Conversely, traditional relational DBMSs can leverage table partitioning, read replicas, and ecosystem sharding tools.

## 12. Operating Multi-Node Systems: What Extra Work Is Needed?

Multiple nodes introduce failure modes **that do not occur the same way on one node**: dead hosts, slow networks, flapping links, clock skew, replica lag, interrupted failovers, incomplete shard migrations, or stale routing metadata on clients.

### 12.1. Watching Key Signals

- **Queries:** QPS/TPS, p50/p95/p99 latency, slow queries, errors, timeouts, connection counts, and pool health.
- **Replication:** lag in seconds or log position, lagging replicas, apply throughput, leader state, and failover history.
- **Sharding:** per-shard size and row counts, hottest shard, read/write skew, rebalance speed, and scatter–gather query count.
- **Resources and durability:** CPU, RAM, I/O, disk usage, transaction logs, backup speed, and restore-test outcomes.
- **Business health:** overdue `PENDING` orders, failed stock deductions, retried transactions, and cross-system discrepancies.

Cluster-wide averages easily mask **a hot shard or a lagging replica**. Track percentile latencies and extreme values per node/shard alongside cluster aggregates.

### 12.2. Connections and Retries During Failover

Drivers or connection pools may hold connections to an old node. When topology shifts, the app needs mechanisms to discover the new endpoint/leader, close broken connections, and retry safely.

Specifically, a write request may commit on the DBMS while **the response back to the app is lost**. The client cannot tell whether the write succeeded. Blindly retrying "charge card," "create order," or "add points" without an **idempotency key** risks executing the business action twice. Proper design looks up prior attempt status and prevents duplicates rather than assuming timeouts mean rollback.

### 12.3. Recovery and Drills

A minimal operational plan must answer:

1. What happens if a replica or shard node dies?
2. What authority elects the new primary/leader, and how is split-brain prevented?
3. If an entire cluster or region is lost, where are data and backups stored?
4. What are the RPO/RTO targets for each data class?
5. Have **real restores** been tested and post-restore data correctness verified?
6. Are rolling upgrades, schema migrations, rebalancing, and deployment rollbacks planned?

Some systems support distributed backups with cross-shard consistency points; others require coordinated snapshots/logs. Backing up individual nodes at arbitrary times **does not automatically produce a globally consistent snapshot** across cross-shard transactions. Use backup methods aligned with your DBMS and recovery goals.

## 13. Decision Roadmap: Do Not Shard Too Early

Base data architecture choices on requirements and measurements:

**Step 1 – Confirm invariants and access patterns.** What must orders, inventory, and payments guarantee? Do screens query by customer, product, time, or globally? Which actions belong in one transaction?

**Step 2 – Benchmark a single node.** Using realistically sized test data, measure throughput, p95/p99 latency, CPU, RAM, I/O, locks, indexes, and slow queries. Tune schemas, query plans, connection pools, settings, pagination, and caching based on evidence.

**Step 3 – Address availability.** If single-node downtime is unacceptable, evaluate replication, failover, and backup/restore. Set RPO/RTO targets, inspect lag, and practice failovers.

**Step 4 – Offload reads or analytical load.** When reads dominate resources, consider read replicas or caches where staleness is acceptable; use an OLAP warehouse for heavy historical aggregations.

**Step 5 – Evaluate write/storage ceilings and distribution.** Only when an optimized single node cannot keep up, evaluate shard keys, single-shard vs. cross-shard operations, hot-shard risks, and rebalance overhead. Adopt sharding only when the bottlenecks solved outweigh the added complexity.

**Step 6 – Chaos/failure testing before launch.** Simulate network splits, primary crashes, replica lag, post-commit disconnects, unavailable shards, backup restores, and shard moves under load.

### Requirement-Driven Architecture Guide

| Prominent Need | Initial Direction to Evaluate | Validation Question |
| --- | --- | --- |
| Small/medium app with many relational transactions | Single-node relational DBMS with backups; scale up resources and tune queries | Do measurements prove one node is insufficient? |
| Fast recovery if primary DB host fails | Replication + failover + backups | What RPO/RTO do primary-loss drills actually achieve? |
| Heavy read traffic tolerant of slight staleness | Read replicas and/or caches | Which screens strictly require read-your-writes? |
| Write or storage volume exceeds one resource group | Sharding / distributed partitioning by key | Does the key balance load and co-locate related transactions? |
| Very heavy system-wide reporting queries | ETL/ELT, OLAP models, and data warehouse | What reporting data refresh lag is acceptable? |
| Multi-tenant data with largely independent customer groups | Tenant-based partitioning with load balancing | Does the largest tenant exceed a single shard's capacity? |
| Multi-region deployment with high network latency | Multi-region replication or suitable distributed architecture | What guarantees govern conflicting writes, compliance, and update ordering? |

There is no rule that "single-node is always outdated" or "multi-node is always better." Choosing a relational DBMS, NoSQL store, or distributed platform depends on **data, consistency, queries, cost, operational skills, and failure verification**.

## 14. Practice Exercise: Designing an Order System

**Illustrative context:** A store has 800,000 customers generating 2,000,000 orders per month. Each order and related info averages 2 KB logically, before indexes, logs, or replicas. Most queries fetch customer order history; admin pages need system-wide revenue reports. Requirements: a single machine failure must not halt the system for long. When 1 unit remains in stock, two concurrent buyers must never both claim the last unit.

### 14.1. Estimating Storage Before Picking Architecture

Monthly order data growth, using hypothetical logical sizes only:

```text
2,000,000 orders/month × 2 KB/order = 4,000,000 KB/month
                                    ≈ 4 GB/month (decimal units)

12 months ≈ 48 GB of logical order data
```

Keeping three full copies of this portion would allocate around **144 GB after 12 months**, before indexes, logs, metadata, free space, compression, and customer/product tables. This is **not** a final production capacity estimate; measure actual row sizes and growth rates rather than relying solely on raw logical math.

Generating ~48 GB/year **alone does not justify sharding**: peak writes per second, query complexity, latency, I/O, lock contention, and retention policies determine whether one node suffices.

### 14.2. Initial Proposal and Scaling Path

**Starting phase:** use a transactional relational DBMS with appropriate constraints for `orders`, `order_items`, and `inventory`. Index `(customer_id, created_at)` for history lookups, verify total-amount queries, and use conditional inventory updates. Maintain tested backups and restores.

**When HA is needed:** add replicas and failover per DBMS capabilities, pick sync/async per data-loss and latency targets, and handle driver/pool reconnection on failover. Flows needing immediate visibility after creation read from an adequately consistent source.

**When analytical reads grow heavy:** offload revenue reporting to an OLAP model or warehouse via managed pipelines; document and surface refresh lag.

**Only if one node group hits capacity limits:** investigate sharding `orders` by `customer_id`, while explicitly addressing `inventory` keyed by `product_id`, cross-shard transactions, unique keys, payments, and global admin queries. Consider distributed DBMSs with strong transactions or adjust service boundaries and stock reservation workflows.

### 14.3. Review Questions

1. Clearly distinguish 3 replicas of one table from 3 shards holding distinct subsets. When are both combined?
2. Why might a read replica return "not found" right after a customer successfully creates an order?
3. If sharded by `customer_id`, which queries route to one shard and which must fan out? What extra design is needed to search orders by `product_id`?
4. What happens if an old primary keeps accepting writes after a new replica is promoted? How is it prevented?
5. Why is `R + W > N` insufficient to guarantee linearizability in every quorum system?
6. When placing an order must decrement `inventory` on a different shard from `orders`, what options uphold the non-negative stock invariant?
7. Replication aids recovery when a node dies, so why are independent backups and restore drills still essential?
8. Which metrics provide real evidence to adopt sharding rather than continuing single-node tuning?

**Self-assessment criteria:** a design is solid when you can trace read/write paths, define data ownership per node, describe behavior under node or network outages, specify consistency levels and RPO/RTO targets, and supply measurements showing the new architecture genuinely solves the bottleneck.

## 15. Summary

**Single-node** minimizes complexity and often works well when data models, indexes, and transactions are cleanly designed. **Replication** adds copies for fault tolerance or read scaling, bringing lag, failover, and consistency decisions. **Sharding** distributes data subsets to scale storage and key-based writes, introducing routing, hot-shard control, cross-shard constraints, and distributed transactions. Combining both handles large scale and high availability while raising operational complexity.

Before every decision, answer four questions: **how strictly must data be correct, which keys do queries access, what must the system do when a node or network fails, and what evidence proves the design is worth its cost?** Those answers matter far more than the number of servers drawn in a diagram.
