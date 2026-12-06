# Distinguishing Replication, Partitioning, and Sharding

As an application stores more data and handles more concurrent requests, three terms—**replication**, **partitioning**, and **sharding** (splitting data across multiple independent storage units)—frequently appear together. All three change how data is laid out, yet they **answer different questions**:

- **Replication:** How many **copies** should a dataset have, where should they live, and how are they updated and synchronized?
- **Partitioning:** How should a dataset be **divided into parts** for efficient storage, querying, and management?
- **Sharding:** Which **independent nodes/databases** receive which data subsets, and how does the application find the right place holding the data?

This lesson belongs to the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers durable storage, data models, schemas, queries, indexes, transactions, isolation, and concurrency control; it also helps learners design persistence boundaries for Java, handle connection failures, evolve schemas, secure data, perform backups, and tune performance. Here, the goal is to **distinguish mechanisms, recognize trade-offs, and choose the right architecture**, rather than treating sharding as the answer to every high-load problem.

SQL examples primarily use PostgreSQL. Concepts around leader/replica, partitions, and shards apply broadly, but **syntax, transaction boundaries, consistency, and failover depend on the specific DBMS, product, and actual configuration**.

## 1. Quick Comparison Table: Copy or Split Data?

| Aspect | Replication | Partitioning | Sharding |
|---|---|---|---|
| Core question | Are extra copies kept for availability/reads? | How is a dataset split into parts? | Which subset of data belongs to which node/database? |
| Fundamental action | **Copy** data or data changes | **Split** rows/columns/datasets | **Distribute** subsets across independent storage units |
| Where does the same record appear? | Can exist on **multiple replicas** | By design, a row typically belongs to one logical partition | By shard key, a row typically has one owning shard; that shard may be replicated |
| Common purposes | Availability, recovery, read scaling, geographic distribution | Managing large data, pruning, retention, maintenance, and sometimes parallelism | Scaling capacity/writes across multiple nodes, spreading load, and limiting blast radius |
| What it does **not** automatically solve | Increasing write capacity of a single leader; guaranteeing latest reads on async replicas | Adding nodes or total hardware capacity; making every query faster | Multi-shard consistency; even distribution if the shard key is poor; automatic failover |
| Specific complexity | Replication lag, promotion/failover, consistency, split brain | Choosing a partition key, pruning, indexes/constraints, partition lifecycle | Routing, rebalancing, hotspots, cross-shard joins/transactions, global uniqueness |

**Sharding is often a distributed form of horizontal partitioning**, but not every partition is a shard. A PostgreSQL table split into 12 monthly partitions on the **same server** still resides within one infrastructure boundary. Conversely, a cluster with four independent databases holding different customer subsets is sharding even if none of those databases uses `PARTITION BY`.

**All three techniques can coexist:** a system may be sharded by tenant; each shard has a primary and one or more read replicas; and within each shard, historical tables are partitioned by month.

## 2. Intuition Through a 100-Million-Order Example

Suppose a system has **100 million orders**. The numbers below only illustrate organization, not throughput guarantees or recommended configurations.

```text
Replication (3 copies of the same logical dataset):
  Primary:   100M orders ──> Replica A: 100M orders
                         `-> Replica B: 100M orders

Partitioning (12 monthly subsets on one database):
  orders_2026_01 | orders_2026_02 | ... | orders_2026_12
       each row belongs to the partition matching the date key

Sharding (4 databases/shards by tenant_id):
  Shard 0: tenant set A       Shard 1: tenant set B
  Shard 2: tenant set C       Shard 3: tenant set D
       the union of all sets forms the system's logical data
```

In replication, a copy is updated from another via the replication mechanism; increasing the number of copies **does not mean logical data is split smaller**. In partitioning, all rows still belong to one logical table even though they reside in multiple physical partitions. In sharding, data subsets are managed by **multiple independent storage units**, so querying the entire dataset usually requires traversing multiple shards or a coordination layer.

A combined organizational diagram you might encounter:

```mermaid
flowchart TD
    App[Java application / request] --> Router[Shard router by tenant_id]
    Router --> S1[Shard A / primary]
    Router --> S2[Shard B / primary]
    S1 --> R1[Shard A / read replica]
    S2 --> R2[Shard B / read replica]
    S1 --> P1[Partition orders by month]
    S2 --> P2[Partition orders by month]
```

Arrows in the diagram indicate architectural relationships: replicas receive data via replication; partitions are storage structures **inside each shard**, not a new server created just by adding more partitions.

## 3. Replication: Multiple Copies, Not Splitting Logical Data

**Replication** maintains one or more copies of data or data changes elsewhere. Copies can serve read queries, support role failover during incidents, reduce geographic distance, or serve auxiliary workloads. The scope of replication can be an entire instance/database, tables, or configured change sets, depending on the product and replication type.

### 3.1. Leader–Follower (Primary–Replica)

The familiar model has **one primary receiving writes** and replicas applying changes from the primary:

```mermaid
sequenceDiagram
    participant Client as Java service
    participant P as Primary
    participant R as Read replica
    Client->>P: INSERT order
    P-->>Client: COMMIT acknowledged
    P-->>R: Stream / apply changes (may lag)
    Client->>R: SELECT newly created order
    R-->>Client: May not see it yet if lagging
```

If replication is **asynchronous**, the primary can return commit confirmation before replicas apply the change. This creates **replication lag**: a read on a replica can return old state even though the write to the primary has completed.

If replication is **synchronous**, commit confirmation can wait for one or more ACK levels from replicas depending on policy, but **it does not mean every replica immediately exposes new data to all reads**, nor does it guarantee zero data loss across all failure modes. You must distinguish log-receive ACK, log flush, log apply, and actual failover rules.

### 3.2. Physical and Logical Replication in PostgreSQL

| Mechanism | Idea | Key points to remember |
|---|---|---|
| **Physical/WAL streaming replication** | Replica applies the WAL change stream to maintain a matching copy of the PostgreSQL cluster | Serves standby and failover; not a free-form option to place rows of a table onto different nodes |
| **Logical replication** | Replicates logical changes of configured tables/publications | Useful for selective data, integration, or upgrades; requires attention to schemas, permissions, operation types, and conflicts |

In PostgreSQL, a **physical standby** typically serves read queries when `hot_standby` is enabled, while business writes occur on the primary. With logical replication, a subscriber should not be assumed to be a read replica fully equivalent to a physical standby: table scope, lag characteristics, and schema management can differ. Write permissions on subscribers and conflict handling also need explicit design.

### 3.3. Read-After-Write and Replica Lag

Suppose `POST /orders` writes order `id=500` to the primary and returns `201 Created`. Immediately afterward, the client calls `GET /orders/500`, but the load balancer routes the GET to a replica lagging by 200 ms. The client receives `404` even though the order exists on the primary.

This is a **read consistency** issue, not proof that the write failed. Common approaches:

1. Read again from the **primary** for post-write requests requiring *read-your-writes*.
2. Pin reads for a session to the primary for a controlled window/duration; the trade-off is higher primary load.
3. Route reads to a replica only when synchronization tracking via **log position/LSN or version** (if supported and properly implemented) confirms it has caught up to the needed point.
4. Accept stale data in the API contract for summary views or reports that do not require immediate state.

Reading an asynchronous replica **is not authoritative for concluding that a write does not exist** when reconciling an unknown commit outcome. An empty result may simply mean the replica has not caught up.

### 3.4. Failover Does Not Automatically Mean Zero Data Loss

When the primary fails, the system can **promote** a replica to become the new primary. If that replica has not yet received, flushed, or applied all data acknowledged by the old primary, recent writes may be lost depending on durability and replication settings. In asynchronous environments, explicit **RPO** (maximum acceptable data loss) and **RTO** (recovery time) targets must be set.

In addition, you need a mechanism to decide **which node has the right to accept writes** and how to isolate the old primary when the network splits. If two nodes accept writes without a handling protocol, *split brain* can occur. A cluster with many replicas but without reliable fencing/routing/failover policies can still miswrite or write to the old node after a role switch.

### 3.5. Replication Is Not Backup

If an application accidentally runs `DELETE FROM orders`, the valid delete statement can be replicated to copies. Likewise, mistaken edits or security breaches can propagate. **Backups have retention schedules, restore verification, point-in-time recovery (PITR), and separate protection boundaries**; replication primarily keeps live copies running and does not replace historical recovery strategies.

## 4. Partitioning: Splitting Data Within a Logical Structure

**Partitioning** splits a dataset by a rule to simplify storage, querying, or administration. For relational databases, the common concept is **horizontal partitioning**: partitions share a similar schema and each holds a subset of **rows**. Some contexts also refer to splitting by **column** groups as vertical partitioning, though that is a different data organization problem from splitting rows by key.

For example, partitioning a large events table by month makes dropping old data easier, bounds time-based queries, and lets each part manage its own indexes. Creating partitions **does not automatically spawn extra database servers**: many DBMSs support all partitions on one instance or on the same storage infrastructure.

### 4.1. Common Row Partitioning Methods

| Method | Splitting rule | Best suited for | Risks |
|---|---|---|---|
| **Range** | `created_at` in date/month ranges, `id` in numeric ranges | Time-series data, retention, range-filter queries | New partitions must be created on time; recent data concentrates in a hot partition |
| **List** | `region IN ('VN','TH')`, data types, org codes | Discrete values with business meaning | One popular value can hold too much data; new values must be handled |
| **Hash** | Hash function of key maps to a partition | Relatively even distribution with diverse keys | Less convenient for range pruning or time-based data expiration |
| **Composite/subpartition** | Combines rules, e.g., monthly range then hash by tenant | High volume with diverse query patterns | Increases partition count and administrative overhead |

The **partition key** is the column or expression deciding which partition holds a row. It directly affects **partition pruning**: when a query has matching predicates, the DB can skip partitions guaranteed not to hold matching results. If a query does not filter on the partition key or uses expressions that prevent pruning, the DB may still scan many partitions.

### 4.2. PostgreSQL: Partitioning by Time

Example using declarative partitioning on `occurred_at`. In PostgreSQL, a primary key or unique constraint declared on a partitioned parent must satisfy the requirement to include all partition key columns per system rules; this example uses a composite key `(event_id, occurred_at)`:

```sql
CREATE TABLE audit_events (
    event_id     BIGINT NOT NULL,
    tenant_id    BIGINT NOT NULL,
    occurred_at  TIMESTAMPTZ NOT NULL,
    event_type   TEXT NOT NULL,
    payload      JSONB NOT NULL,
    PRIMARY KEY (event_id, occurred_at)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE audit_events_2026_11
    PARTITION OF audit_events
    FOR VALUES FROM ('2026-11-01 00:00:00+00')
             TO ('2026-12-01 00:00:00+00');

CREATE TABLE audit_events_2026_12
    PARTITION OF audit_events
    FOR VALUES FROM ('2026-12-01 00:00:00+00')
             TO ('2027-01-01 00:00:00+00');

CREATE INDEX idx_audit_events_tenant_time
    ON audit_events (tenant_id, occurred_at);
```

Query selecting a time range:

```sql
EXPLAIN
SELECT event_id, event_type
FROM audit_events
WHERE tenant_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-11-05 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-11-06 00:00:00+00';
```

With the partition bounds above, the optimizer can access only `audit_events_2026_11` because the December partition cannot contain matching rows. Always **inspect `EXPLAIN` on actual data and versions** rather than assuming pruning solely from the presence of `PARTITION BY`. Queries without time predicates or full historical scans may still touch many partitions.

**Operational note:** data outside existing monthly bounds will lack a target partition and `INSERT` will fail unless another partition or an appropriate default partition exists. Production needs automated future partition creation, handling of late-arriving records, retention, and verification of partition schemas/indexes.

### 4.3. Partitioning Does Not Make Every Query Faster

- **Pruning only helps when predicates match:** partitioning by `occurred_at` does not automatically optimize `WHERE email = ?` without a suitable index or lookup strategy.
- **Many partitions add overhead:** metadata, planner, indexes, DDL, statistics, and maintenance all carry costs. Splitting into tens of thousands of tiny partitions can perform worse than a moderate number of partitions.
- **Unique constraints and foreign keys have limits:** on partitioned tables, unique constraints on the parent depend on the partition key; global uniqueness on an arbitrary column without the partition key is not enforced by default.
- **Changing the partition key can move rows:** an `UPDATE` modifying the partition key value may move a row to another partition; check locks, triggers, and associated costs.
- **Retention is not only `DELETE`:** dropping or detaching old partitions can be more efficient than bulk deletes, yet still requires considering DDL locks, dependent data, and backup policies.

Partitioning is a tool for **organizing data within one logical database**. If the bottleneck is the total write capacity of a single node, splitting into many partitions on that same node will not increase its CPU, RAM, or I/O resources.

## 5. Sharding: Distributing Datasets Across Independent Databases

**Sharding** splits a logical dataset into subsets (shards) served by **independent storage units**. In the most common pattern, each row is routed to a shard based on a **shard key**, such as `tenant_id`, `customer_id`, or `account_id`. Shards can run on separate servers/nodes with independent scaling, maintenance, and failure lifecycles.

Example for a SaaS system with 100,000 tenants:

```text
Request: tenant_id = 42
             |
             v
      [Shard router]
        |   |   |   |
        v   v   v   v
      DB0 DB1 DB2 DB3

   Each tenant has a designated owning shard.
   Data for tenant 42 typically resides on a single shard.
```

A logical `orders` table can still exist with a similar schema across shards, but **there is no standard SQL transaction spanning all shards** when each shard is an independent database. The application or a distributed database layer must handle routing, query decomposition, and coordination protocols when needed.

### 5.1. What Capacity Does Sharding Increase?

When each shard has its own compute/disk resources and load is reasonably balanced, sharding can:

- Distribute total data and index size across multiple nodes.
- Split read **and write** traffic by shard key, avoiding funneling all writes into a single primary.
- Isolate many maintenance tasks or failures to a subset of data, provided failover and shared dependencies are properly designed.
- Allow independent scaling of different data groups as demand evolves.

However, sharding **does not guarantee** throughput scales linearly with node count. A single large tenant can saturate most I/O on one shard; cross-shard queries, global transaction coordination, or a central metadata service can also become bottlenecks. Shared infrastructure such as networks, proxies, message brokers, and caches can still be *single points of failure* if not designed separately.

### 5.2. Choosing a Shard Key: A Hard-to-Change Architectural Decision

A good shard key typically meets multiple goals simultaneously:

1. **Matches dominant access patterns:** many queries carry the routing key, e.g., `tenant_id` appears in most business operations.
2. **Distributes load relatively evenly:** no few ultra-hot values choke one node; both **bytes, QPS, and write count** must be considered, not just row count.
3. **Stable:** key values do not change frequently; moving rows across shards complicates transactions and routing.
4. **Preserves business locality:** rows that need to be joined, locked, or committed together should reside on one shard when feasible.
5. **Has a scaling path:** does not hardcode all routing to the current physical node count if node growth is expected.

| Shard key | Strengths | Risks to evaluate |
|---|---|---|
| `tenant_id` | Keeps each tenant's data close together; most intra-tenant operations stay within one shard | A huge tenant (*whale tenant*) can cause a hotspot; ill-suited for cross-tenant queries |
| `customer_id` | Usually fits per-customer data well | Cross-customer operations or system-wide analytics require multi-shard coordination |
| `order_id` | Easy to locate individual orders when order ID is routable | Hard to group all orders of a tenant or customer in one transaction/shard |
| Time sequence or `created_at` | Convenient for range-based data management | New write load typically hits the current shard; prone to temporal hotspots |
| Hash of a stable key | Good dispersion when keys and traffic are diverse | Range/group queries lose locality; does not fix a single extremely hot key |

Do not pick a shard key based solely on current distribution. Simulate scenarios where **tenants grow unevenly, workloads shift, data needs regional migration, or legal data residency rules apply**. Choosing an inflexible key is much harder to fix than adding an index.

## 6. Key-to-Shard Mapping Strategies

### 6.1. Range-Based Sharding

For example, `customer_id` from `1–999999` belongs to shard A, and `1000000–1999999` belongs to shard B. The advantage is easier range lookups and keeping ordered data together. The drawback is that ranges can grow or receive traffic unevenly, and splitting/moving ranges can be difficult.

### 6.2. Hash-Based Sharding

A stable hash function turns a key into a number, then maps it to a shard/bucket. This often reduces skew when many independent keys have similar frequencies. However, **hashing cannot split a single hot key**: all writes from an oversized tenant still hit the same owner unless that tenant is separated.

**Minimalistic but dangerous example when scaling:**

```text
shard = hash(tenant_id) % number_of_physical_shards
```

If `number_of_physical_shards` changes from 4 to 5, **many keys change shards even though the data itself has not moved**. Deploying the new formula before migrating data can cause the application to read the wrong shard, return empty results, or write to the wrong place.

### 6.3. Virtual Buckets and Mapping Tables

A more flexible model decouples **key → logical bucket** from **bucket → physical shard**:

```text
tenant_id
   |
   v
hash(tenant_id) -> bucket 0..15  [stable]
                      |
                      v
             bucket ownership map
               0..3   -> DB-A
               4..7   -> DB-B
               8..11  -> DB-C
               12..15 -> DB-D
```

When adding shard E, the system can migrate **selected buckets** to E and update the bucket ownership map **after the data transfer process**. In practice, use far more virtual buckets than 16 for flexibility, though bucket count also introduces metadata and operational overhead. Alternatives include consistent hashing or a directly managed directory mapping `tenant_id` to shard.

**The bucket map is critical control data.** Applications must be aware of map versions, manage caches, and update in a controlled manner; if two instances use different versions and write concurrently, routing split-brain can occur. Bucket migration must coordinate write blocking/freezing or safe CDC/dual-write with fencing, not just editing a configuration line.

## 7. Persistence Boundaries in Java: Routing to the Right Shard

A simple abstraction is `ShardRouter`: given a tenant ID, find the bucket and then the `DataSource` managing that bucket. Repositories use the **exact datasource for the entire tenant transaction**. Do not let domain services guess shards by server name or duplicate routing formulas in multiple places.

On each shard, you can create the **same schema**, while each database stores only the tenants owned by that shard:

```sql
CREATE TABLE orders (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
```

Java example illustrating distribution logic (not a complete sharding framework):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Map;
import javax.sql.DataSource;

public final class ShardRouter {
    private static final int VIRTUAL_BUCKETS = 16; // For illustration only.
    private final Map<Integer, DataSource> bucketOwners;

    public ShardRouter(Map<Integer, DataSource> bucketOwners) {
        // Production: validate all buckets 0..15, immutable map, and version.
        this.bucketOwners = Map.copyOf(bucketOwners);
    }

    public DataSource forTenant(long tenantId) {
        // A stable function used solely to illustrate bucket routing.
        int hash = Long.hashCode(tenantId);
        int bucket = Math.floorMod(hash, VIRTUAL_BUCKETS);
        DataSource owner = bucketOwners.get(bucket);
        if (owner == null) {
            throw new IllegalStateException("Unassigned shard bucket: " + bucket);
        }
        return owner;
    }
}

final class ShardedOrderReader {
    private final ShardRouter router;

    public ShardedOrderReader(ShardRouter router) {
        this.router = router;
    }

    public String findStatus(long tenantId, long orderId) throws SQLException {
        String sql = """
                SELECT status
                FROM orders
                WHERE tenant_id = ? AND order_id = ?
                """;

        try (Connection connection = router.forTenant(tenantId).getConnection();
             PreparedStatement query = connection.prepareStatement(sql)) {
            query.setLong(1, tenantId);
            query.setLong(2, orderId);
            try (ResultSet result = query.executeQuery()) {
                return result.next() ? result.getString("status") : null;
            }
        }
    }
}
```

The code above illustrates **the routing key** and connection lifecycle. `Map<Integer, DataSource>` must be built from centrally managed bucket-ownership configuration; in production, check routing map versions, timeouts, failover, and owner-transition timing. `ShardedOrderReader` is an auxiliary class in the same snippet; in a real project, place it in its own file. `Long.hashCode` suffices to show the principle, but **must not be assumed to produce perfectly balanced distribution** across all tenant ID patterns/workloads; choose and validate a suitable hash function before production.

`tenantId` in a request is also a **security boundary**: it must be verified from the caller's identity/authorization, never accepting an arbitrary ID to read another tenant's data. Queries still include `WHERE tenant_id = ?` even after routing to the right shard to prevent cross-data mistakes and support tenant isolation policies. If a tenant is migrating, a read using an old map could hit a node that no longer holds ownership; you need rejection/redirect handling and retries using a trusted routing version.

### 7.1. Which Shard Is the Transaction Bound To?

In Spring JDBC or JPA, a transaction manager usually manages **a specific datasource or resource context**. A use case touching only tenant 42 can be protected by a local transaction on the shard holding tenant 42. However, two repository calls selecting **two different shards** inside the same `@Transactional` method do not automatically form an atomic transaction across two DBs.

If using `AbstractRoutingDataSource`, resolve the routing key **before the first connection is acquired** and keep it consistent throughout the transaction. Changing the routing context mid-transaction does not make Spring switch an already-bound connection to another shard. A `ThreadLocal` routing context also does not automatically propagate to `@Async`, executors, or reactive pipelines; define context semantics clearly and clean it up after every request.

**Do not assume** the `@Transactional` annotation is a distributed transaction mechanism. If business logic truly requires multi-shard updates to commit or roll back together, evaluate a distributed transaction protocol supported by the resources, or design a saga/eventual consistency/compensation flow with idempotency and reconciliation.

## 8. Queries and Constraints Across Multiple Shards

In a single database, a `JOIN` or `UNIQUE` constraint can be enforced by the DB at table scope. After sharding, that scope changes:

| Need | With data on one shard | With data across multiple shards |
|---|---|---|
| Find an order by `tenant_id, order_id` | Query directly on the known shard | Router identifies the exact shard, usually avoiding cluster-wide scans |
| Statistics across all tenants | Local aggregation | Scatter–gather or a separate analytics system, incurring network cost and asynchronicity |
| Join customer/order data | Local join if co-located on the same shard | Distributed join, denormalization, lookup service, or ETL pipeline |
| System-wide `UNIQUE (email)` | Single-DB constraint | Local unique **does not prevent** duplicate emails on two shards; requires a global registry/authority or requirement change |
| Foreign key | Checkable within the same database | Cross-shard FKs are typically not enforced automatically by local DBs |
| Multi-table transaction | One local transaction | If two tables live on two shards, requires coordination or data layout changes |
| Global `ORDER BY ... LIMIT` | One query planner | Must fetch from multiple shards, merge/sort, and address differing snapshot timestamps |

A UUID or distributed ID can make collision probability tiny, but **does not automatically create a global unique constraint across shards**. If the business requires absolute uniqueness for emails, ticket codes, or accounts, there must be an **authoritative allocation/verification source** handling race conditions, or a shard key design that places values needing uniqueness under the same local constraint scope.

### 8.1. Co-locating Data to Keep Transactions Local

If `orders`, `order_items`, and `payments` are frequently updated together, they can be placed on the **same shard by `tenant_id`**. An order transaction can then use FKs/constraints and commit locally, provided all related tables are truly in the same database and no operations cross that boundary. Conversely, if `customers` is sharded by `customer_id` while `orders` is sharded by `order_id` without carrying the owner, creating an order might hit multiple shards per transaction.

Sharding design should start from **use-case execution paths**, not just table sizes. Data migration costs can be high, but continuous cross-shard transaction or join costs can be even higher.

### 8.2. Cluster-Wide Queries and Analytics

Dashboards summing revenue across all tenants can fan out queries to all shards and aggregate results. However, shards may return data at different points in time, a shard may time out, and global top-N requires ordered merge strategies.

If global analytics demand is high, it is usually cleaner to **push data via CDC/events or batch ETL** to a dedicated analytics system with clear latency contracts and rebuildability. Do not turn every UI request into dozens of unbounded cross-shard queries.

## 9. Transactions and Consistency: The Biggest Difference After Sharding

Suppose 500,000 VND is transferred from account A on shard 1 to B on shard 2. Each shard runs its own transaction:

```text
Shard 1: debit A 500,000 -> COMMIT succeeds
             |
             | Connection lost / shard 2 unavailable
             v
Shard 2: credit B 500,000 -> not committed
```

Two local transactions do not automatically form a cluster-wide ACID transaction. Catching an exception and calling `ROLLBACK` on shard 1 **after it has already committed** cannot undo the debit. This is a distributed consistency problem, not solved by raising isolation on one shard.

Approaches to consider based on business needs:

| Solution | When suitable | Limitations to understand |
|---|---|---|
| **Keep data on the same shard** | Steps must be atomic and usually share `tenant_id`/aggregate | Does not solve genuinely cross-shard business flows |
| **Local transaction + outbox/event** | Subsequent steps can be processed asynchronously | Delivery may repeat; consumers need idempotency and intermediate states |
| **Saga / compensation** | Multi-step workflow with valid compensating actions | Compensation is not an atomic rollback; compensation failures must be handled |
| **Distributed transaction / 2PC** | Resource managers genuinely support it and overhead is acceptable | Complex, has in-doubt states, requires coordinator and recovery |
| **Ledger and dedicated transfer state protocol** | Financial workflows needing audit/reconciliation | Requires cross-shard invariant design rather than arbitrary dual balance updates |

For example, a saga model can write `TransferRequested` and a hold entry on the source shard, emit a message with a stable operation ID, and then record the credit on the destination. If the destination fails, the system keeps a `PENDING` state to retry or compensate per policy. **Do not assume refunds/reversals are trivial and always succeed**: in finance, workflows require ledger protocols, idempotency, reconciliation, and sufficient audit evidence.

Even with a single shard, if an operation must publish an event to a broker, the **dual write** problem still exists. Sharding merely increases the number of independent boundaries. An outbox placed in the same local transaction as business data on **each shard** with a corresponding dispatcher can serve as a foundation; consumers must handle duplicate, out-of-order, or late messages.

### 9.1. Per-Shard Isolation Is Not Cluster-Wide Isolation

A `SERIALIZABLE` transaction on shard A and a `SERIALIZABLE` transaction on shard B **do not automatically guarantee** globally serializable business outcomes across shards. Each DB's isolation level applies only to the resources it manages. Specialized distributed systems may support global transaction protocols, so check the exact product contract.

Similarly, reading two shards at two different moments can produce a report that does not correspond to **a single cluster-wide snapshot**. If exact reconciliation numbers are required, define snapshot/version/LSN or data-cutoff mechanisms according to the product and application; do not sum two arbitrary snapshots and assume consistency.

## 10. Rebalancing and Resharding: Moving Data While Serving Requests

When adding nodes or when a tenant grows too large, some buckets/tenants may need to be **moved from an old shard to a new shard**. This is not just a `COPY` operation: during the copy, requests may keep updating and deleting rows. If the router switches before the new data catches up, users may see missing data; if both locations accept writes, diverging versions can appear.

A controlled process typically includes:

1. **Planning:** identify buckets/tenants to move, data size, traffic, and dependencies; estimate duration, capacity, and pool impact.
2. **Provision target shard and schema:** apply compatible migrations/constraints/indexes, configure backups/monitoring, and verify access permissions. Do not copy sensitive data to unauthorized regions.
3. **Initial snapshot copy:** copy the scoped data and verify row counts and checksums/reconciliation on meaningful subsets.
4. **Catch up changes:** use CDC, logs, or ordered replication mechanisms to apply writes occurring since the snapshot; never treat a one-time copy as sufficient while writers are active.
5. **Fenced cutover:** define when the old node stops accepting writes or enforce a single owner; wait for the target to catch up, update the versioned routing map, and prevent instances from using stale maps to miswrite.
6. **Post-cutover monitoring:** compare data and query results, check latency, routing errors, and duplicate/unique conflicts before cleaning up old data per retention and rollback policies.

```mermaid
flowchart TD
    A[Select tenant/bucket to move] --> B[Copy snapshot to target shard]
    B --> C[Track changes / CDC]
    C --> D[Verify target caught up]
    D --> E[Block or fence writes on old owner]
    E --> F[Switch routing map/version]
    F --> G[Verify and monitor post-cutover]
    G --> H[Clean up old data when safe]
```

**Fencing** matters because an in-flight request might have looked up the routing table before cutover and only started writing after ownership moved. Simply broadcasting a new config and hoping every process adopts it immediately is insufficient for write correctness. You can use generation/epoch tokens on writes, ownership locks, or a coordination service matching the architecture. Managed sharding systems may provide this built-in; applications must understand their contracts and limits.

### 10.1. Why Direct Modulo Hashing by Node Count Hurts Scaling

With `hash(key) % N`, changing `N=4` to `N=5` remaps many keys to different nodes. Using a stable logical count of **virtual buckets** lets you move individual buckets and only change `bucket_owner[b]`, reducing unintended reshuffling. Still, **data migration remains mandatory**: a new routing map does not move rows to the new server on its own.

### 10.2. Hot Shards Differ from System-Wide Capacity Shortage

A four-shard cluster might have plenty of aggregate CPU while one large tenant's shard is overloaded. Simply adding an empty shard and moving smaller tenants away **does not reduce** the large tenant's load if all of its activity remains on one shard. Options include moving the large tenant to a stronger dedicated node, splitting its data/workloads by a new key if the domain permits, caching/tuning queries, or rate-limiting writes via queues. Splitting one tenant across multiple shards increases the cost of intra-tenant transactions and joins.

## 11. Combining All Three Techniques in One System

A large-scale SaaS architecture might use all three layers:

```text
Java service
   |
   v
Shard routing by tenant_id
   |
   +-- Shard A (PostgreSQL primary) ----replicate----> Replica A1
   |      +-- orders_2026_11 (partition)
   |      +-- orders_2026_12 (partition)
   |
   +-- Shard B (PostgreSQL primary) ----replicate----> Replica B1
          +-- orders_2026_11 (partition)
          +-- orders_2026_12 (partition)
```

Role of each layer:

- **Sharding by tenant:** determines the shard owner for reads/writes, distributing total data and load across independent primaries.
- **Time-based partitioning inside each shard:** enables monthly query pruning and retention/maintenance by data slice.
- **Replication per shard:** creates additional copies, supporting read scaling and failover workflows specific to that shard.

Here, a request creating an order for tenant 42 must **route to the shard holding write authority**, target the logical `orders` table, and let the DB resolve the partition by `created_at`; it does not need specific partition names if schema and permissions are designed properly. After commit, if a request requires read-your-writes, check the lag of **replicas belonging to that exact shard**, not an arbitrary replica anywhere in the cluster.

Note that **fault tolerance does not simply add up**: if the router/metadata service fails, healthy shards may fail to receive requests; if one shard's failover is mishandled, it can affect tenant data on that shard. Protect the control plane and verify recovery for every layer.

## 12. Choose Mechanisms by Symptom, Not by Hype

| Observed symptom | First steps to consider | Why not rush into sharding |
|---|---|---|
| Monthly reports are slow on a huge historical table | Indexes, execution plans, **range partitioning**, and pruning | Bottleneck may be scan/retention on one table, not total write capacity |
| Heavy read queries push primary CPU high while writes stay light | Caching, query tuning, **read replicas** if lag is acceptable | Replication offloads reads without splitting schemas across multiple DBs |
| Need recovery when the primary server fails | Replication + failover/fencing + backup/PITR | Sharding alone does not create standbys or backups |
| Writes from many independent tenants exceed one primary's capacity | Optimize DB/SQL first; then evaluate **tenant-based sharding** | Requires bottleneck metrics and a routing/cross-shard transaction plan |
| One tenant dominates write QPS | Tenant-dedicated node, access optimization, hotspot mitigation | Hash sharding by tenant still places that tenant on a single shard |
| Need global unique emails and cross-customer transactions | Central registry/authority or revisit data boundaries | Sharding can make global constraints harder |
| Need to read just-written data immediately while replicas return stale rows | Primary reads/read-your-writes, version/LSN coordination | Adding replicas can worsen stale reads if routing is inappropriate |
| Retain years of data and purge monthly | Partitioning and retention policies | Sharding does not replace partition creation/detach/drop workflows |

A practical progression is typically **measure load → optimize schema/indexes/SQL/transactions → manage retention/partitioning → add replication for reads/availability when appropriate → shard only when bottlenecks and access patterns genuinely demand it**. This is not a rigid order for every system, but it avoids introducing distributed complexity for problems solvable at the query or operational level.

## 13. Commonly Misunderstood Failure Scenarios

| Symptom | Possible cause | Right action |
|---|---|---|
| `INSERT` into partitioned table fails with "no partition" | No partition created covering the key value | Create partitions with proper bounds/data policy; do not blame replication |
| `POST` succeeds but reading from a replica misses it | Replication lag | Read primary when read-your-writes is needed, or wait for replica to catch up to the write position |
| Newly added shard returns empty query results | Routing switched before data copy/catchup or stale map cache | Verify owner/version, reconcile, and check shard migration; never auto-create compensating records from empty reads |
| Duplicate account codes created on two shards both succeed | Unique constraint is only local | Design a global registry or change uniqueness scope |
| Cluster-wide summary report is inconsistent | Shard snapshots taken at different times or a shard timed out | Define consistency contracts and handle partial results; do not silently treat missing data as 0 |
| Failover loses some recent commits | Replica lacked acknowledged changes, insufficient ACK/failover policy | Review RPO, synchronous ACK policies, fencing, and recovery |
| Accidental data deletion spreads to replicas | Replication copies erroneous changes too | Use verified backup/PITR; do not treat replicas as immutable backups |
| One shard runs hot despite equal row counts across shards | Traffic/CPU/locks concentrated on one key, not row skew | Measure per-shard/key QPS, p95/p99, and lock waits; mitigate hotspots or redesign ownership |

**Do not conflate error types:** connection failures during `COMMIT` can leave outcomes indeterminate even on a healthy shard; replication lag merely makes observing results harder. For non-repeatable business actions, use an operation ID and reconcile on the **authoritative write source** before deciding to retry.

## 14. Observability and Verification in Operations

Pick metrics by mechanism rather than overall latency alone:

| Layer | Metrics/signals to monitor | Meaning |
|---|---|---|
| Replication | WAL/log apply lag, replica replay position, replica delay, failover count | Shows how caught up replicas are, stale-read risk, and role switches |
| Replication / HA | Timeline/primary ownership, fencing status, drilled RPO/RTO | Prevents two primaries writing concurrently and validates real recovery |
| Partitioning | Partition count, size/indexes per part, plan/pruning, failed inserts, maintenance duration | Detects hot parts, missing partitions, planner overhead, and failed retention |
| Sharding | Size, write/read QPS, CPU/I/O, p95/p99, lock wait **per shard** | Detects skew/hot shards even when cluster averages look idle |
| Shard routing | Routing map version, owner mismatch, route misses, bucket moves, tenant auth errors | Catches misrouted reads/writes or incomplete cutovers |
| Cross-shard workflow | Saga backlog, outbox lag, retries, duplicate/dedup counts, pending reconciliation | Identifies business workflows stuck between nodes |
| Overall | Pool usage per datasource, timeouts, connection churn, backup restore tests | Surfaces operational overhead as shard and replica counts grow |

In PostgreSQL, monitoring replication typically involves views/tools such as `pg_stat_replication` on the primary and replay/receiver metrics on standbys, depending on permissions and replication type. Lag measured as **time since last commit** does not always represent live lag: when the system has no new writes, time-based metrics can mislead. Prefer comparing **required log position with received/applied positions** as supported by the engine, while measuring stale-read incidence from the application perspective if consistency is required.

With partitioning, use `EXPLAIN`/`EXPLAIN ANALYZE` to verify which partitions the planner prunes and the cost of scans/aggregations; remember `EXPLAIN ANALYZE` **executes the statement**, so exercise caution with write queries or expensive tasks in production.

### 14.1. Testing Architecture with Intentional Execution Schedules

1. **Replication lag:** write a record to the primary and read immediately from an artificially delayed replica in a test environment; verify which APIs are allowed to return stale data and which must read primary.
2. **Primary failover:** isolate the primary in a drill environment, verify only one node holds write authority, new routing works, and data matches RPO/RTO.
3. **Partition pruning:** query a single month with and without the time predicate, inspect execution plans, and compare data read volume.
4. **Partition rollover:** test inserting into a new month before/after partition creation, checking timezones and late-arriving records.
5. **Shard routing:** pass the same `tenant_id` across multiple requests/service instances and verify all reach the same valid owner; test old and new maps during cutover.
6. **Cross-shard transaction:** inject a failure between two local commits and verify saga/outbox/reconciliation prevents falsely marking the workflow complete.
7. **Rebalancing:** copy a bucket while writes occur, transfer ownership with fencing, and verify no lost or duplicated business changes.
8. **Global uniqueness:** two concurrent requests try to create a globally unique code routed to different shards; verify the authority mechanism prevents duplicates.

Concurrency tests should use barriers/latches and confirmation events to control action ordering rather than relying on `Thread.sleep` to hit race conditions. Never run destructive network or data tests on production. Also test authorization: tenant A users must not read or modify tenant B even if they know B's exact shard and ID.

## 15. Common Misconceptions

- **"Replication means splitting data across nodes."** Incorrect. In the common model, replicas maintain copies of the same logical dataset; sharding splits data ownership into parts.
- **"Creating partitions scales horizontally across multiple machines."** Untrue for local partitioning. Know the actual storage placement of partitions and shared resource boundaries.
- **"Sharding is table-level replication."** Incorrect: a shard holds a subset of logical data, whereas a shard's replica holds a copy of that subset.
- **"Adding replicas automatically increases write capacity."** Untrue for standard single-primary models; write load still concentrates on the primary, and replication has its own overhead.
- **"Missing data on a replica means the write failed."** Untrue if replication is asynchronous or lagging; check the authoritative source.
- **"Hashing by current node count is a forever routing formula."** Incorrect; changing node count remaps many keys unless accompanied by a data migration process.
- **"A unique index per shard guarantees global uniqueness."** Untrue if identical values can land on different shards.
- **"`@Transactional` wrapping two datasources is automatically cluster-atomic."** Untrue without a configured and supported distributed transaction protocol.
- **"Having multiple replicas eliminates the need for backups."** Untrue; logic bugs and accidental deletes can be replicated too.
- **"Even row counts mean even load."** Untrue when one shard receives hotter transactions or heavier queries.

## 16. Architecture Selection Checklist for Java Applications

1. **What is the real problem?** Read load, total storage, write capacity, recovery, or simply queries missing indexes?
2. **How fresh must reads be?** Do any APIs require read-your-writes, or can all reports tolerate replica lag?
3. **What is the RPO/RTO contract?** Do replication/failover have fencing, and have backup restores been drilled?
4. **Does the partition key match queries/retention?** Are pruning, partition-creation schedules, index management, and constraints addressed?
5. **Does the shard key align with transaction boundaries?** Are tables commonly committed/joined together co-located?
6. **Does routing have a single source of truth and version?** Do ownership changes have fencing, cache invalidation, and a resharding workflow?
7. **Are there cluster-wide invariants?** How will uniqueness, FKs, balances/ledgers, and cross-shard analytics be protected?
8. **Are skew/hotspots monitored at the right unit?** Measure QPS, resources, and latency per shard/tenant, not just cluster totals.
9. **Does the application manage pools and transactions per shard correctly?** Are `@Transactional`, JDBC/JPA, and context propagation verified?
10. **Are failure and recovery tested?** Have stale replicas, failovers, missing partitions, stale maps, mid-write cutovers, and out-of-order events been tested?

**Conclusion:** **Replication duplicates data**, **partitioning splits data into parts for organization and access**, and **sharding distributes those parts across independent storage units**. All three can work together in one system, yet each brings distinct trade-offs in consistency, transactions, routing, backups, and operations. In Java, good decisions start from query patterns and business invariants before choosing data layouts and persistence boundaries, rather than adopting distributed technologies solely because data size grew.
