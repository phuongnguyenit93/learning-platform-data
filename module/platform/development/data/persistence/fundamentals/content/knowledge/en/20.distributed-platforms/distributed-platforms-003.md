# Distinguishing Data Partitioning from Network Partitions

In a distributed storage system, the word **partition** can refer to two completely different concepts:

- **Data partitioning:** a **design decision** to split data into parts for storage, querying, or scaling.
- **Network partition:** a **communication failure mode** in which nodes or groups of nodes cannot reliably exchange messages for a period of time.

Both appear in the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, yet they solve and cause different problems. Data partitioning answers **"where is this record stored?"** Network partitioning poses the question **"when nodes cannot reach each other, what are they permitted to do while keeping data correct?"**

Understanding this distinction is especially important in Java persistence: the application must route queries to the right shard, set transaction boundaries, handle connections/failover, control retries, and establish data consistency guarantees. A system can have well-partitioned data and still suffer a network partition; conversely, an unsharded database can still experience a network partition between its primary and replicas.

## 1. Learning Outcomes

After this lesson, you can:

1. Define **data partitioning**, **table partition**, **shard**, **replica**, and **network partition** with concrete examples.
2. Distinguish **splitting data to scale** from **loss of communication between nodes**.
3. Explain when horizontal partitioning, vertical partitioning, range/hash partitioning, and rebalancing costs apply.
4. Describe how a network partition affects leaders, quorum, read/write availability, and split-brain risk.
5. Interpret **CAP** trade-offs without confusing CAP Consistency with ACID Consistency.
6. Write PostgreSQL SQL illustrating partitioning and Java code routing reads by shard key.
7. Design handling for timeouts, **unknown commit outcomes**, failover, idempotency, and network-fault tests.

## 2. Comparison Summary Before Diving Deep

| Criterion | Data partitioning | Network partition |
|---|---|---|
| Nature | Intentional way of organizing or distributing data | Failure or degradation of communication between nodes |
| Core question | Which partition/shard does a record belong to? | Can node A communicate and agree on state with node B? |
| Requires multiple machines? | **No**: table partitioning can live on a single PostgreSQL instance | Involves at least two entities/nodes needing to communicate that fail to do so as expected |
| Purpose / motivation | Scaling, data management, reducing scan scope, splitting load | Not a feature enabled to scale; the system must **tolerate** this failure |
| Related mechanisms | Partition key, range/hash/list, shard router, rebalancing | Timeouts, failure detectors, consensus, leader election, quorum, fencing |
| Primary risks | Skew, hot shards, cross-shard joins/transactions, mapping changes | Quorum loss, unavailability, stale reads, split-brain if mis-coordinated |
| How to test | EXPLAIN/pruning, record distribution, shard load, and key-based queries | Controlled fault injection, failover, consistency and recovery testing |

**Do not infer that "data is partitioned" means "the system tolerates network partitions."** Data partitioning does not automatically create replicas, guarantee failover, or determine consistency levels when communication breaks.

## 3. What Is Data Partitioning?

**Data partitioning** splits a logical dataset into smaller groups based on defined criteria. The goals can be managing data over time, improving query performance, shrinking index regions, splitting load, or scaling storage capacity.

For example, an orders table with hundreds of millions of rows can be split by:

- **Time:** November 2026 orders in one partition, December 2026 orders in another.
- **Customer or tenant:** different tenants routed to different shards.
- **Geographic region:** data serving South, North, countries, or regions separately.
- **Key hash:** hashing `tenant_id` for relatively even distribution.

### 3.1. Horizontal Partitioning

Splits **rows** of the same logical structure by a key. For example:

~~~text
Logical table: orders
       |
       +-- November partition: orders with order_date in November
       +-- December partition: orders with order_date in December
       +-- January partition: orders with order_date in January
~~~

Each part holds different rows while typically sharing the same column set. The database engine or application layer decides which part owns each row.

### 3.2. Vertical Partitioning

Splits **columns or attribute groups** by access pattern. For example, customer profile data split into core fields and rarely accessed details:

~~~text
customers_core: (customer_id, name, status)
customers_private: (customer_id, address, extra_profile)
~~~

Both parts link via `customer_id`. This can separate access and security boundaries, though it increases the need for joins or multiple lookups. Simply splitting into two tables is not sharding across two machines.

### 3.3. Partitioning Differs from Sharding

In practice, the term **sharding** typically refers to **horizontal partitioning across multiple database instances or nodes**, with each shard holding a subset of the data.

~~~text
Java application
      |
      v
  Shard Router
   /    |    \
  /     |     \
Shard A Shard B Shard C
Tenant  Tenant  Tenant
1,4... 2,5... 3,6...
~~~

However, PostgreSQL **table partitioning** can split a table into physical partitions within the **same instance**. It aids data management and partition pruning, but does not inherently provide machine-loss tolerance or distributed transactions.

**Replicating** is a different concern: replicas hold copies of the same data or same shard, not disjoint horizontal subsets. A real system can **shard data and maintain multiple replicas per shard**.

## 4. Data Partition Key Strategies

| Strategy | How it works | Strengths | Risks |
|---|---|---|---|
| **Range** | Split by time intervals, IDs, or value ranges | Easy pruning for range queries; convenient archival of old data | New data can concentrate in a hot partition |
| **List** | Split by explicit value lists | Fits regions, business segments, or statuses | Skewed distribution; must handle new values |
| **Hash** | Hash the key to pick a partition | Can spread load relatively evenly | Less convenient for range queries; changing partition count can move many rows |
| **Composite** | Combine multiple partition levels, e.g., range then hash | Supports both data lifecycle and distribution | Complexity in administration, indexing, and routing |
| **Directory-based** | Config table/catalog mapping key → shard | Easy to coordinate moving individual tenants | Must protect accuracy, availability, and versioning of the routing catalog |

Partition key selection must follow **query patterns**. If APIs usually filter by `tenant_id` while data is split only by an unrelated ID, Java or the DBMS may need to **fan out** across many partitions/shards to find results.

### 4.1. Shard Keys Affect Queries and Transactions

Suppose the orders table is split by **tenant_id**.

- A query to "fetch orders for tenant 42" can hit **one shard** if routing is accurate.
- A query to "find all orders with status FAILED across all tenants" may need to scan **multiple shards** and aggregate.
- A transaction transferring data between two tenants may touch **two shards**; a local transaction on one `Connection` does not make cross-shard operations atomic.

A good splitting key keeps operations **that commonly occur together** on the same shard. Yet no key is optimal for every query type: trade-offs must be made among scale, locality, access patterns, and future architectural flexibility.

### 4.2. Hot Shards and Data Skew

Data partitioning does not guarantee balanced load. One massive tenant or the "current month" partition can consume heavy I/O while other shards sit nearly idle.

Signals to monitor:

- Size and row count per partition/shard.
- QPS, p95/p99 latency, CPU, and I/O per shard.
- Ratio of fan-out queries.
- Rate of incoming data and hot row concentration.
- Rebalancing duration and impact on running queries.

**Skew** is an imbalance in data or load; it differs from a **network partition**, even though both can cause a group of requests to time out.

## 5. Practice: Table Partitioning in PostgreSQL

Example of a transaction events table partitioned by **creation time**. Each month is a partition inside the same PostgreSQL instance.

~~~sql
CREATE TABLE payment_events (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    tenant_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (event_id, occurred_at)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE payment_events_2026_11
    PARTITION OF payment_events
    FOR VALUES FROM ('2026-11-01 00:00:00+00')
               TO   ('2026-12-01 00:00:00+00');

CREATE TABLE payment_events_2026_12
    PARTITION OF payment_events
    FOR VALUES FROM ('2026-12-01 00:00:00+00')
               TO   ('2027-01-01 00:00:00+00');

CREATE INDEX payment_events_tenant_time_idx
    ON payment_events (tenant_id, occurred_at);
~~~

**Why does the primary key include `occurred_at`?** In PostgreSQL, **PRIMARY KEY/UNIQUE constraints on a partitioned table** must include all partition key columns by implementation requirement, because the index enforcing uniqueness is not a single global index spanning all partitions. Consequently, **a standalone `event_id` is not guaranteed unique across all months by this partitioned table alone**. If the application requires globally unique `event_id` values, choose an ID generation design and supplementary uniqueness protection accordingly.

Inserting data through the parent table:

~~~sql
INSERT INTO payment_events
    (event_id, occurred_at, tenant_id, event_type, payload)
VALUES
    (1, '2026-11-10 09:00:00+00', 42,
     'PAYMENT_CREATED', '{"amount": 125000}'),
    (2, '2026-12-10 10:00:00+00', 42,
     'PAYMENT_SETTLED', '{"amount": 125000}');
~~~

Range query:

~~~sql
EXPLAIN
SELECT event_id, occurred_at, event_type
FROM payment_events
WHERE tenant_id = 42
  AND occurred_at >= '2026-11-01 00:00:00+00'
  AND occurred_at <  '2026-12-01 00:00:00+00'
ORDER BY occurred_at DESC;
~~~

The DBMS can perform **partition pruning**, skipping partitions that cannot contain matching rows. The exact `EXPLAIN` plan depends on statistics, version, predicate phrasing, and data; using an index or reading only one partition is not guaranteed in every case.

### 5.1. Key Limitations of Table Partitioning

1. **Does not move data across machines** merely by using `PARTITION BY`.
2. **Does not provide replicas/failover:** if the DB machine holding all partitions stops, the service is still impacted.
3. **New partitions must be managed:** an `INSERT` outside all declared bounds fails without a default partition or timely partition creation.
4. **Indexes, VACUUM, statistics, and retention** still require management.
5. **Unique/foreign keys** have version- and structure-dependent restrictions or costs.
6. **Partition pruning requires predicates aligned with the partition key**; it does not speed up every query automatically.

This exercise demonstrates **data partitioning**, not network partition simulation.

## 6. Sharding: Routing to Multiple Database Instances

When data grows too large or load exceeds a single instance's capacity, you can use **application-level sharding**, **database middleware**, or a distributed SQL platform supporting automatic distribution.

Example splitting `tenant_id` across three shards:

~~~text
              Java API
                 |
            tenant_id = 42
                 |
           Shard Resolver
             /   |   \
            v    v    v
         Shard0 Shard1 Shard2
           |      |      |
        DB node DB node DB node
~~~

A simple function might compute **hash(tenant_id) mod 3** to select a shard. But when expanding from 3 to 4 shards, many tenants shift positions under modulo arithmetic; changing the shard count in code **does not move the data**.

Production systems need strategies such as:

- **Consistent hashing** or a versioned routing catalog.
- Batched data migration and reconciliation processes.
- Coordination while data is in flight: route transitions, delta syncing, preventing misdirected reads/writes.
- Ability to roll back migration plans on error.
- Tracking tenant counts and traffic per shard.

### 6.1. Java JDBC Example Routing Read Queries

Each shard shares the same **tenant_orders** schema and stores a distinct subset of tenants. Example DDL executed **separately on each shard database**:

~~~sql
CREATE TABLE tenant_orders (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    status VARCHAR(32) NOT NULL,
    amount NUMERIC(14, 2) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

A Java router illustrating how to pick a shard from **tenant_id**:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import javax.sql.DataSource;

public final class ShardedOrderReader {
    public record Order(long id, String status, BigDecimal amount) {}

    private final List<DataSource> shards;

    public ShardedOrderReader(List<DataSource> shards) {
        if (shards == null || shards.isEmpty()) {
            throw new IllegalArgumentException("Missing DataSources");
        }
        this.shards = List.copyOf(shards);
    }

    private DataSource resolve(long tenantId) {
        // Illustrates fixed topology. DO NOT change shard count/order
        // without a data and routing migration process.
        int hash = Long.hashCode(tenantId);
        int index = Math.floorMod(hash, shards.size());
        return shards.get(index);
    }

    public Optional<Order> find(
            long tenantId, long orderId) throws SQLException {
        if (tenantId <= 0 || orderId <= 0) {
            throw new IllegalArgumentException("Invalid ID");
        }

        String sql = """
                SELECT order_id, status, amount
                FROM tenant_orders
                WHERE tenant_id = ? AND order_id = ?
                """;

        try (Connection connection = resolve(tenantId).getConnection();
             PreparedStatement query = connection.prepareStatement(sql)) {
            query.setLong(1, tenantId);
            query.setLong(2, orderId);

            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Order(
                        rows.getLong("order_id"),
                        rows.getString("status"),
                        rows.getBigDecimal("amount")));
            }
        }
    }
}
~~~

**Significance:** the `DataSource` matching the shard is selected from `tenant_id`. **WHERE tenant_id = ?** also enforces data isolation at the SQL layer and supports constraints. However, this is only a **routing demo**, not a production sharding coordinator: it lacks catalog/versioning, health/failover, resharding, distributed transactions, tenant authorization, and replica consistency.

**Caution:** changing the count or order of elements in the `DataSource` list causes modulo division to map the same tenant to a different database. Do not make that change without a migration and data verification plan.

## 7. What Is a Network Partition?

A **network partition** occurs when nodes that need to communicate cannot reliably exchange messages with one another for some period, even though one or more nodes remain running.

Consider three data nodes A, B, and C:

~~~text
Before failure:
    A <------> B <------> C
     \__________________/

When the network link splits:
    A <------> B     X     C

A and B can still communicate; C cannot reach A or B.
C may be alive yet unaware of the latest state on A and B.
~~~

From C's perspective, missing messages can stem from:

- Packet drops or severed network links.
- Latency high enough to exceed request timeouts.
- Misconfigured firewalls, routing, or proxies.
- Remote node hangs, overload, or crash.
- Failure detectors lacking enough information to distinguish the causes above.

**A timeout does not prove a node is dead.** In distributed systems, when messages fail to arrive, a node cannot always immediately distinguish **"peer crashed"** from **"network slow/unreachable."** Failover decisions must use coordination protocols rather than running a few pings and granting write authority to both sides.

### 7.1. A Network Partition Need Not Fail Every Request

An application reading existing data on node C might still receive responses from C under certain models. Yet those results may be **stale** if C has not received new updates from A/B.

Conversely, a system requiring writes to achieve quorum approval may **reject writes on C** even though C is healthy, preventing both sides from independently confirming conflicting updates.

Therefore, ask specifically **which operations remain permitted**, rather than merely asking "is the database online?"

## 8. Two Independent Concepts That Can Occur Simultaneously

A system can be in one of four states:

| Data partitioning? | Network partition? | Example | Problems to solve |
|---|---|---|---|
| No | No | A healthy single PostgreSQL instance, all clients connected normally | Standard SQL, transactions, and resources |
| Yes | No | Orders split by tenant across three shards, network healthy | Routing, load distribution, cross-shard transactions |
| No | Yes | One dataset replicated across three nodes, C loses connectivity | Quorum, leadership, read/write rights, stale data |
| Yes | Yes | Multiple shards, each with replicas; a network zone splits | Both shard routing **and** coordination/quorum per replica group |

For example, orders are split into **Shard X** and **Shard Y**, each with a primary and two replicas. A network failure might cut one replica of **Shard X** from quorum without affecting any replicas of **Shard Y**.

**Data partitioning** determines whether an order row belongs to X or Y. **Network partitioning** determines whether the replicas of X or Y can confirm/observe the same state.

## 9. Replication, Leaders, and Split-Brain Risk

**Replication** creates copies of a data subset to improve fault tolerance, serve reads, or increase durability per architecture. Replication differs from sharding: replicas of a shard hold **copies of that shard's data**.

~~~text
                 Shard tenant 0..999
                         |
                    Leader A
                    /      \
                   v        v
               Replica B  Replica C
~~~

If B and C lose contact with A, a dangerous failure is **both sides believing they hold primary write authority**. When both A and a newly promoted node accept writes for the same data, **split-brain** occurs.

Split-brain **does not happen automatically** just because the network splits. Proper leader election, quorum, **term/epoch**, and fencing protocols can prevent two valid leaders from concurrently accepting writes. The risk arises when failover coordination, configuration, or mechanisms blocking the old leader are flawed.

### 9.1. What Do Fencing and Epochs Do?

A system can grant write authority to a leader under a monotonically increasing **term/epoch**. Storage components or coordinators only accept a leader carrying a valid token/epoch; the old leader is **fenced** once a new leader takes over.

This prevents a scenario where A is isolated, B is promoted to leader, the network heals, and A resumes writing as if it were still leader. **Fencing must be enforced where write effects actually apply**; toggling an in-memory flag in Java is insufficient if A can still write to shared storage.

### 9.2. Asynchronous and Synchronous Replication

- **Asynchronous replication:** the primary can confirm `COMMIT` before replicas receive changes. Failing over to a lagging replica can lose some transactions acknowledged by the old primary.
- **Synchronous replication:** some commit mechanisms wait for acknowledgment from other nodes, reducing data loss windows at the expense of higher latency and potentially reduced write availability during connectivity/quorum loss.

The label "synchronous" does not mean all replicas have applied and serve the newest data. Check the exact **acknowledgment level**: received over network, written to memory, durably flushed, or applied/visible.

## 10. CAP: What Trade-offs Arise When the Network Splits?

In the context of CAP, **C** (*Consistency*) is a strong consistency model close to **linearizability** on data viewed as a single copy; it is **not synonymous** with ACID's C (preserving business invariants). **A** (*Availability*) means every request to a non-failing node in the model receives a valid response, not "99.99% uptime." **P** (*Partition tolerance*) is the system's ability to continue operating when nodes fail to exchange messages.

When a network partition exists, a system cannot simultaneously maintain **linearizable consistency** and **availability for all requests** on both sides of the partition under the CAP model's assumptions.

Consider a balance row replicated across two separated sides:

- If both sides allow updates and return success independently, copies can diverge; linearizable single-copy read/write semantics are lost.
- If only the side with authority/quorum can write, the isolated side may reject or block requests; consistency is preserved at the cost of availability for some requests.

**Avoid saying "every database always picks two of C/A/P"** as if they were three independent configuration checkboxes. The CAP trade-off manifests **when a network partition actually occurs**; when the network is healthy, there remain various latency and consistency trade-offs to optimize. Nor should you infer from CAP that all queries must halt at once or that an "AP" DB can disregard all business invariants.

### 10.1. Example of Two Strategies During a Network Partition

~~~text
              Network splits
      [A, B have quorum]    X    [C isolated]
              |                   |
   Reject writes on C?       C still writes?
              |                   |
     Prioritize correctness   Prioritize accepting writes
     on one unified history    on both sides, risking conflicts
                                  needing reconciliation
~~~

The right choice depends on the data. Inventory or money transfers typically require stricter rules than a table recording view counts or reconcilable events.

## 11. What Is Quorum and What Are Its Limits?

**Quorum** is the threshold number of participating node confirmations needed for an operation or decision to be valid in a protocol. With a three-replica group, many protocols use **majority = 2/3**.

~~~text
Replicas: A, B, C
Network issue: A <-> B     X     C

Group A+B has 2/3 to continue operating per protocol.
Node C alone lacks quorum to claim write/leader authority.
~~~

In a simple read/write quorum model with **N** replicas, commonly cited formulas are:

\[
R + W > N,\qquad W > \frac{N}{2}
\]

Where **R** is the read replica threshold and **W** is the write threshold. These formulas express **quorum intersection** under fixed membership. However, **intersection alone does not automatically guarantee linearizability**: you must also handle data versioning, operation ordering, concurrent writes, leader/consensus, membership changes, and message errors.

For example, **N=3, R=2, W=2** yields intersecting quorums, yet you cannot assume every system configured with those numbers is linearizable. Inspect the platform's actual consensus/replication protocol.

### 11.1. Quorum and Availability Under a Network Partition

When group A+B achieves quorum, it can continue processing certain operations per protocol. Isolated C may have to reject writes even if C's CPU and disk are healthy. This is **intentional** behavior to avoid accepting irreconcilable writes.

**Do not drive failover by ping alone:** missed heartbeats can result from slow networks. Performing failover must never allow two primaries to serve writes simultaneously outside fencing rules.

## 12. Impact on Java Applications and Transaction Boundaries

Data partitioning and network partitions affect persistence in very different ways.

### 12.1. When Data Is Sharded

A Java repository must know the **shard key** and route to the right `DataSource`. If a business operation updates data on a single shard, a local JDBC transaction suffices.

If updating **two shards**:

~~~text
Connection A -> Shard A: UPDATE source account
Connection B -> Shard B: UPDATE target account
~~~

Two separate **Connection.commit()** calls do not form an atomic commit. If A commits and B fails, data is half-written. Redesign locality or use an appropriate protocol such as saga/outbox, a supported distributed transaction mechanism, or move invariants to where atomic updates are possible.

**Do not treat `@Transactional` on an arbitrary service as guaranteeing all databases/shards commit together**: the transaction manager and underlying resources determine the actual scope.

### 12.2. When a Network Partition Occurs

Case where a Java client sends `COMMIT` and then loses connectivity:

~~~text
Java Client            Write-accepting Node
    |                         |
    |------ COMMIT ---------->|
    |                   May have committed
    X link lost               |
    |<---- response lost -----|
~~~

The client cannot conclude with certainty that the DB did not commit. The transaction may have committed with a lost response; or the node may have aborted, lost quorum, or failed over changing cluster state.

This is an **unknown commit outcome**. Reconnecting to a new node **does not carry over the old transaction**; nor does it prove the new node received all WAL from the old node if replication is asynchronous.

Important write operations should:

1. Use a **stable operation_id/idempotency key** across attempts for the same action.
2. Persist that key alongside the business change **in the same transaction** at the authoritative data source.
3. After a connection/unknown `COMMIT` error, reconcile the key and business fields on the node considered authoritative per failover rules.
4. Distinguish **transactions explicitly rejected by the DB** from **transactions whose outcome cannot yet be confirmed**.
5. Never generate a new `operation_id` to blindly retry transfers or orders.
6. For external side effects (email, message broker, payment gateway), use an outbox/idempotent consumer or appropriate compensation.

A transaction explicitly aborted by the DB due to serialization failure can be retried **as a whole transaction** if the business allows. A network timeout at `COMMIT` requires **reconciliation**, not unconditional retries.

## 13. Reading from Replicas: Stale Reads and Read-Your-Writes

Sharding decides **where each data group lives**; replication decides **where multiple copies of that group exist**. When Java reads from replicas, consistency levels matter:

| Read model | What can happen | When to apply |
|---|---|---|
| Read from confirmed primary | Observes updates per DB/protocol guarantees | Business decisions requiring strong consistency |
| Read from asynchronous replica | May miss the latest `COMMIT` on primary | Dashboards, reports, or lag-tolerant views |
| Read-your-writes | Same client must see the record it just wrote | Stick to primary, session token/LSN, or platform-supported mechanisms |
| Eventual consistency | Replicas eventually converge as updates arrive | Data may lag and the application tolerates it |

A network partition can grow **replication lag** until data on one side becomes increasingly stale. **A replica returning `SELECT` successfully does not prove its data is current.**

For example, a user creates an order on the primary, is routed to a lagging replica, and sees "order not found." If the API treats that as proof the creation failed, it may create a duplicate order. Choose read targets and session consistency policies carefully.

## 14. Failover, Routing, and Stale Metadata

When a shard has multiple replicas and its primary fails, the coordination layer can promote a new node. Yet Java must connect to the right node after failover.

Factors that can cause errors:

- **DNS cache/TTL:** the application keeps using the old address for a window of time.
- **Connection pool:** holds stale connections to a node no longer serving writes.
- **Routing catalog:** `tenant → shard` mapping changed during resharding while an instance uses an old version.
- **Replication lag:** the new node may lack every committed transaction from the old primary under async replication.
- **Leader fencing:** the old node is not blocked from writing after the new node is recognized.
- **Retry storm:** many instances reconnect and retry concurrently right as the DB recovers.

**The solution is not blindly "try the next node in the list and write to it."** Selecting a valid primary, quorum, write authority, and fencing must follow platform protocols, not repository guesswork.

### 14.1. Why Data Partitioning Gets Harder Under a Network Partition

A shard catalog might point to Shard A, while A has replicas on two sides of a split network. The application needs both:

1. **Routing to the right shard** by key.
2. **Routing to the right valid replica/leader** of that shard given cluster state.

Right shard with wrong primary causes read-only errors, stale reads, or invalid write risks. Right primary with wrong shard causes "record not found" even though data resides elsewhere.

## 15. Observing and Operating Both Types of Partitioning

### 15.1. Metrics for Data Partitioning

- Size and row count per partition/shard.
- QPS, p95/p99 latency, I/O, and CPU per shard.
- Hot keys/hot tenants and data distribution skew.
- Count of fan-out queries across shards.
- Partition pruning ratio on typical queries.
- Rebalancing status, routing catalog version, and misrouting errors.
- Rate of cross-shard transactions or compensating jobs.

### 15.2. Metrics for Network Partitions

- RTT, packet loss, timeouts, and disconnect counts between nodes.
- Heartbeat/failure detector status and quorum state transitions.
- Leader election/term/epoch, promotion/failover counts.
- Replication lag, WAL/LSN lag, and replica recovery duration.
- Rate of reads/writes rejected due to lack of quorum.
- Count of requests with **unknown commit outcome** and reconciliation time.
- Retry attempts, pending connection pool requests, and reconnect storms.

Do not watch only a single "DB up/down" metric. A node can be alive yet network-isolated; a shard can serve reads yet reject writes; a replica can return results yet lag substantially.

### 15.3. Reference PostgreSQL Queries

View a parent table and its direct child partitions:

~~~sql
SELECT
    inhparent::regclass AS parent_table,
    inhrelid::regclass AS child_partition
FROM pg_inherits
WHERE inhparent = 'payment_events'::regclass
ORDER BY child_partition;
~~~

View sizes of related relations:

~~~sql
SELECT
    relname,
    pg_size_pretty(pg_total_relation_size(oid)) AS total_size
FROM pg_class
WHERE relname LIKE 'payment_events_2026_%'
ORDER BY relname;
~~~

Check if a PostgreSQL node is in standby/recovery mode:

~~~sql
SELECT pg_is_in_recovery() AS is_in_recovery;
~~~

The query **pg_is_in_recovery()** checks the instance's recovery status; it is **not a protocol for verifying quorum or detecting network partitions**. HA systems require cluster state combined with appropriate orchestration tools.

## 16. Controlled Hands-On Testing

Use an **isolated staging environment** with synthetic data and backups before testing any failover or network failure scenario. Never cut production networks to "test durability."

| Scenario | What to verify |
|---|---|
| Query using PostgreSQL partition key | `EXPLAIN` shows proper partition pruning and correct results |
| Query without partition key | Observe whether multiple partitions are scanned and load rises |
| Tenants A and B live on two shards | Java router picks the right `DataSource`; query includes `tenant_id` |
| Adding a new shard | Migration/routing versioning prevents losing tenants when mappings change |
| One replica isolated from quorum | Isolated node does not self-grant writes against protocol; requests fail clearly |
| Primary crashes and fails over | New node is validly recognized, old leader fenced, client updates route |
| Async replica lags | APIs requiring read-your-writes do not read stale data |
| Network error around COMMIT | Application does not duplicate business effects; uses `operation_id` to reconcile |
| Connections recover in a burst | Pools/retries are bounded; no reconnect storm occurs |
| One shard runs abnormally hot | Quotas and monitoring limit impact on other shards within architectural bounds |

**Verify business outcomes**, not just HTTP 200. For instance, total orders created for a given `operation_id` must be at most one effect; two leaders must never confirm writes for the same data version; cross-shard transfers must not commit halfway without compensation.

### 16.1. Questions to Answer After Testing

1. Were any writes sent to the wrong shard after routing changes?
2. Were there stale reads from replicas in flows requiring consistent reads?
3. When quorum was lost, did the DB fail fast or stall requests until long timeouts?
4. After failover, did the application reconcile transactions with unknown outcomes?
5. When the network healed, did replicas converge per protocol without unauthorized writes?
6. Did actual RPO/RTO meet business requirements?

A single test cannot prove full distributed correctness. Fault injection must combine invariant checks, logs/metrics, and thorough understanding of the storage protocol in use.

## 17. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Data partitions and network partitions both mean splitting data." | One is **data organization**, the other is **network communication loss**. |
| "PostgreSQL PARTITION BY is multi-machine sharding." | Table partitioning can reside entirely on one instance. |
| "Having shards means having HA." | Sharding does not automatically provide replicas or failover. |
| "A replica is just another shard." | Replicas copy the same dataset; shards typically hold distinct subsets. |
| "A network partition means the node is definitely dead." | The node may be healthy while unable to exchange messages. |
| "A ping timeout is enough to elect a new primary." | Proper quorum/leader election/fencing is needed to prevent split-brain. |
| "CAP C is ACID Consistency." | CAP C is close to linearizable consistency, distinct from ACID invariant checks. |
| "R+W>N automatically guarantees linearizability." | Intersecting quorums still require protocols for versioning/ordering and membership. |
| "When the network splits, the whole cluster must stop." | Read/write capability depends on the node, quorum, and chosen guarantees. |
| "Failover to an async replica always preserves every past COMMIT." | Replicas can lag; inspect RPO and replication mechanisms. |
| "A COMMIT timeout proves the transaction did not run." | The server may have committed while the response was lost; use idempotency and reconciliation. |
| "Adding a shard only needs changing N in hash mod N." | Data must also be migrated, routing synchronized, and miswrites prevented. |
| "`@Transactional` in Java atomically commits across multiple DBs." | Transaction scope depends on the transaction manager and infrastructure. |
| "A successful replica read means the latest result." | Replicas can be stale, especially during a network partition. |

## 18. Self-Check Exercises

### Exercise 1 — Identify the Partition Type

A PostgreSQL table is split into monthly partitions, all on a single machine. What kind of partitioning is this? Does it automatically protect against machine loss?

**Hint:** range data partitioning, not a network partition, and it does not inherently provide HA.

### Exercise 2 — A Running but Unreachable Node

Replica C still answers `SELECT` queries but stops receiving heartbeats from A and B. Can you conclude C is "dead"?

**Hint:** no. C may be network-isolated. Reads may lag, and whether writes are allowed depends on the protocol.

### Exercise 3 — CAP

During a network partition, why might a system requiring linearizable writes reject writes on the isolated side even though that node is healthy?

**Hint:** if both sides write independently, there may no longer be a single linearizable order. Rejecting writes on the side lacking authority/quorum protects consistency.

### Exercise 4 — Shard Key

An application shards orders by `tenant_id`, yet reports must aggregate across all tenants. What is the potential drawback?

**Hint:** it must fan out across shards, merge results, and manage timeouts/partial failures as well as aggregated data consistency.

### Exercise 5 — Rebalancing

The router uses `hash(tenant_id) mod 3`. Operations changes it to `mod 4` without moving data. What happens?

**Hint:** many tenants route to a shard different from where their data resides, causing "not found" errors, miswrites, or unplanned data scattering. A catalog/resharding workflow is required.

### Exercise 6 — Replicas and Read-Your-Writes

A client creates an order on the primary, then reads from an async replica and does not see it. Should it create a new order because it "does not exist"?

**Hint:** no. The replica may be lagging. Use proper routing/consistency and idempotency.

### Exercise 7 — Quorum

A three-replica group splits into A+B and C. Why can C alone typically not promote itself to leader if the protocol requires majority quorum?

**Hint:** C only holds 1/3 votes, failing majority; allowing writes on both sides risks creating two divergent histories.

### Exercise 8 — Java JDBC Across Two Shards

Java uses Connection A to debit funds and Connection B to credit funds, committing each separately. Is this considered one atomic transaction?

**Hint:** no. Design for locality or use an appropriate distributed/compensating protocol.

### Exercise 9 — Lost COMMIT Response

Java sends `COMMIT`, the network drops, and no response arrives. Is it safe to immediately resend the same write with a new request ID?

**Hint:** no. Use a stable `operation_id`, reconcile against the authoritative source, and account for failover state.

### Exercise 10 — Identify Two Issues in Metrics

One shard uses 95% CPU while others use 10%; simultaneously, A and B stop exchanging heartbeats with C. What two phenomena should be named?

**Hint:** **hot shard/data skew** and **network partition**. They can happen together, yet require different remediation mechanisms.

## 19. Remember and Apply

**Data partitioning** is a design decision about **how records are split and located**. It helps scale, distribute load, and manage data, while introducing costs in routing, rebalancing, and cross-shard transactions. **Network partitioning** is a failure where **nodes cannot communicate reliably**; it forces distributed systems to define read/write rights, leadership, quorum, consistency levels, availability, and recovery behavior.

These two concepts are **independent yet frequently coincide** in platforms with many shards and replicas. Java persistence must both **pick the right shard by key** and **connect to a node authorized to serve that operation**. Network errors near `COMMIT` demand idempotency and reconciliation; local transactions do not automatically become atomic transactions across multiple DBs.

When designing systems, define business invariants first, choose partition keys from query patterns, specify consistency and RPO/RTO clearly, and test both shard routing and fault tolerance. Understanding this boundary is foundational to building Java persistence that **scales, stays consistent, and recovers cleanly when networks fail**.
