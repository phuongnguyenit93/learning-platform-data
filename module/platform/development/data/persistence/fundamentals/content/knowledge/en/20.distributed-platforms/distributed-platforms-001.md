# Why Data Needs to Be Replicated or Sharded

A database running on a single server can serve an application well for a long time. However, as the number of users, data volume, and service criticality grow, a single machine can become a **single point of failure**, a capacity limit, or a query bottleneck. Two foundational techniques for addressing these problems are **data replication** and **data sharding**.

- **Replication:** maintaining multiple copies of the same dataset across different nodes. The goal is typically to increase resilience, support failover when a node fails, and potentially distribute read load.
- **Sharding:** splitting a dataset into multiple parts according to a rule, placing those parts on different nodes or storage groups. The goal is typically to scale capacity, write throughput, and load distribution.

In the **Distributed Foundations** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, learners need to explain **why** to choose each technique, distinguish benefits from limitations, and understand the impact on Java persistence: transaction boundaries, SQL statement routing, potentially stale read data, retries during node failover, schema changes, security, and backups.

**Key takeaway:** replication is not synonymous with sharding; replication does not automatically guarantee the latest data on every copy; sharding does not automatically make queries faster; and neither **replaces backups**.

## 1. When Is a Single Database No Longer Enough?

Suppose an order service initially has a single PostgreSQL instance containing `customers`, `orders`, and `payments`. The application may encounter different limits:

| Symptom | Why it happens | What to prioritize |
| --- | --- | --- |
| When the DB server stops, the entire application cannot access data | One node holds the sole serving copy of the data | HA, replication, failover, and recovery |
| Many read-only requests overload DB CPU/I/O | The same instance handles all read queries | Index/query tuning, caching, then consider read replicas |
| Data, indexes, and WAL exceed a single machine's operational capacity | Disk, RAM, IOPS, and backup/restore time limits | Reduce hot data, tiered storage, or sharding |
| A single write node hits CPU/I/O or contention limits | All updates concentrate on one write leader | Optimize writes, batching, locking; shard if writes can be distributed |
| Users across multiple regions experience high network latency | Requests traverse geographic distance to the DB | Replicas closer to readers, multi-region architecture with clear consistency policies |
| One large tenant slows down other tenants | Multiple tenants contend for shared resources | Resource partitioning/isolation or tenant-based sharding |

Before deploying distributed infrastructure, check for **missing indexes, N+1 queries, long transactions, exhausted connection pools, lock contention, improper batching, and storage configuration**. These issues still persist after adding replicas or shards, and become even harder to diagnose.

An economic principle: **only add distributed complexity when limits have been measured or availability/recovery requirements force you to**. Scaling up RAM/CPU/IOPS on a single node (*vertical scaling*) and improving queries are usually reasonable steps before building multi-node routing yourself.

## 2. Replication: One Dataset, Multiple Copies

In the common primary–replica model, one **primary/leader** node receives changes; one or more replicas receive and apply those changes. Each replica holds the same data *in intent*, but at any given moment may be at **different update positions**.

```text
                    Java application
                   /                \
          Command / write         Query / read
                 |                   |
                 v                   v
           +------------+      +------------+
           |  Primary   |----->| Replica A  |
           | writes/log |      | read-only  |
           +------------+      +------------+
                 |
                 +----------------->+------------+
                                    | Replica B  |
                                    | read-only  |
                                    +------------+

      Arrows represent the stream of changes/replication,
      NOT a guarantee that all replicas are always up to date immediately.
```

Depending on the DB, replication may transfer **physical change logs** (e.g., WAL), logical row/event changes, or execute a multi-replica consensus protocol. The *leader–follower* model does not cover every system: there are multi-writer systems or systems coordinating writes via quorum/consensus. You must identify the **specific product and configuration mode** before stating its behavior.

### 2.1. Replication for High Availability

If the primary fails, the system can select an eligible replica as the new primary. This helps reduce downtime, but **replication does not automatically create HA**. A safe failover process also requires:

1. Detecting that the primary is unavailable without mistaking a transient network glitch for a dead node.
2. Identifying a replica with sufficiently up-to-date data/log position to be promoted.
3. **Fencing:** preventing the old primary from continuing to accept writes after the new primary is active, avoiding *split-brain* (two writers both believing they are the authoritative source).
4. Re-routing the application/connection pool, handling DNS/proxies, and draining/invalidating stale connections.
5. Recovering the remaining replicas and reconciling transactions with indeterminate outcomes.

**RPO** (*Recovery Point Objective*) specifies the maximum acceptable data loss after an incident; **RTO** (*Recovery Time Objective*) specifies the target service recovery time. Replication can help improve RPO/RTO, but it must be measured under real failure scenarios rather than assumed just from having "two machines."

### 2.2. Synchronous or Asynchronous?

| Replication mode | Benefits | Risks/limitations |
| --- | --- | --- |
| **Asynchronous replication** | Primary typically does not wait for replica acknowledgment before returning commit; lower write latency | Replicas may lag; if the primary fails before changes are replicated, some acknowledged transactions may be missing on the chosen replica |
| **Synchronous replication/acknowledgment** | Commit must wait for an acknowledgment condition from other nodes as configured; can reduce the risk of losing acknowledged changes | Increases latency, depends on the speed and availability of the acknowledging group; may reduce write availability when replicas do not respond |
| **Quorum/consensus-based replication** | A sufficient set of nodes participates in acknowledging changes per the protocol; useful for leader coordination and maintaining defined consistency | Requires understanding quorum, leader election, network partitions, read protocols, and log durability; higher operational cost |

**"Synchronous" is not an identical guarantee across all DBs.** Some modes only wait for the replica to *receive* the log, while others wait for the log to be *flushed* or the changes to be *applied*. Quorum ACK does not automatically imply that every read from any replica is linearizable. You must read the commit, durability, failover, and read consistency policies of the engine in use.

### 2.3. Replication for Scaling Reads

The application can send reports or lists that tolerate stale data to replicas, reducing CPU/I/O on the primary. However, adding replicas **does not automatically give the primary more write-processing capacity**; replicas also consume CPU, disk, and bandwidth to apply changes.

Replicas are useful for analytics/read-only queries, yet a heavy query can still contend for resources with the replay stream or increase lag. Routing decisions must account for data freshness and the possibility of a replica being temporarily disconnected during failover.

## 3. Stale Data and Read Consistency Levels

Suppose a customer successfully pays for an order on the primary. The API immediately navigates to the details screen, but the read query is sent to a replica that has not yet received/applied the new transaction:

```text
Time t0: Primary UPDATE orders SET status='PAID'; COMMIT succeeds
Time t1: Java API returns "payment successful"
Time t2: GET /orders/42 reads from Replica A -> still sees 'PENDING'
Time t3: Replica A applies the change -> now sees 'PAID'
```

This is **replication lag**. It does not automatically prove that the payment/commit failed. Nor should a read replica be treated as the sole source for making business decisions that strictly require seeing the latest data.

| Need | Usable strategy | What to verify |
| --- | --- | --- |
| Lists/reports tolerating a few seconds of lag | Read replica and cache with an appropriate TTL | p95/p99 lag, stale data threshold, behavior when a replica disconnects |
| **Read-your-writes:** immediately after writing, must see the just-committed change | Read from primary after write; or wait for replica to pass the appropriate commit position | Same user/session and correct version/log position; timeout when replica has not caught up |
| Decisions to reserve items/deduct inventory/transfer funds | Atomic check and update on the write source with appropriate transactions/constraints | Do not rely on a SELECT from a replica before writing without re-checking conditions |
| Data must be read across multiple regions | Replica close to users when freshness permits | Data locality, latency, and failover policy |

WAL/LSN positions, log offsets, or versions can support **waiting for a replica to catch up** in some systems, but these are DB-specific APIs/semantics; there is no single portable JDBC approach. Without a reliable position-verification mechanism, **reading from the primary** is the clearer choice for immediate post-write reads requiring freshness.

Reading from the primary also does not automatically guarantee consistency across multiple queries if each query runs in a different transaction and isolation level. When a stable snapshot or multi-row invariant is needed, you must still choose the right transaction/isolation level and write protocol.

## 4. Sharding: Splitting Data and Distributing Load

In **sharding**, each shard holds a subset of the data according to a routing rule. Instead of all `orders` rows residing on a single node, the system can partition by `customer_id`:

```text
             Java application / API
                        |
                   Shard Router
                  /     |      \
                 v      v       v
             Shard 0  Shard 1  Shard 2
             -------  -------  -------
             customer customer customer
              1, 4...  2, 5...  3, 6...

      Each shard can be an independent database
      and each shard can also have its own replicas.
```

When data is split by an appropriate key, a query/command can be routed to **exactly one shard**. Storage capacity and write operations are distributed across shards, but total system cost increases due to having many databases, backups, monitoring, migrations, and coordination mechanisms.

### 4.1. Sharding Differs from Single-DB Partitioning

**Partitioning** splits a table into logical/physical partitions, such as partitioning an orders table by month. **Sharding** usually refers to distributing data across multiple independent nodes or DB groups with routing. A table partitioned within the same instance can help manage data and limit the scan set, but **does not automatically increase the machine's total CPU/IOPS**.

Do not equate: "has `PARTITION BY`" = "is sharded across multiple machines." A distributed SQL product may automatically distribute partitions/ranges across nodes; in traditional DBs, the application or middleware may have to handle routing.

### 4.2. Choosing a Shard Key Is an Architectural Decision

A good shard key typically:

- Appears in most transactional queries to route to a single shard.
- Distributes data volume and traffic **sufficiently evenly** across shards.
- Is relatively stable over the record's lifecycle; changing the key may require migrating data.
- Keeps data needed in the same transaction on the **same shard** when possible.
- Aligns with authorization/tenant boundaries and data residency policies.

| Distribution strategy | Example | Pros | Risks |
| --- | --- | --- | --- |
| **Range-based** | Customer ID 1–1 million on shard A, next on B | Easy range-query routing and range migration | Monotonically increasing IDs can concentrate writes on one hot shard |
| **Hash-based** | `hash(customer_id)` → bucket/shard | Can distribute evenly when keys/traffic are suitable | Wide range scans and JOINs; direct modulo makes adding shards hard |
| **Directory/lookup-based** | Catalog mapping `tenant_id → shard_id` | Flexible tenant movement, easy to isolate large tenants | Catalog requires durability, consistent caching, and a mapping update process |
| **Geo/tenant-based** | Tenant data placed in compliant regions | Supports data residency requirements and resource isolation | Harder load balancing; cross-region queries are expensive |

**Evenly distributed data does not guarantee evenly distributed load.** One large customer may account for 60% of requests even if it only accounts for 1% of rows; hashing by `customer_id` still sends all of that customer's traffic to a single shard. You must measure the distribution of **QPS, write rate, I/O, size, and lock contention**, not just row counts.

### 4.3. Scaling from N to N+1 Shards Is Not Free

If the direct rule is `shard = hash(customer_id) % N`, changing `N` can alter the routes of many keys. You cannot simply increase `N` in Java configuration and hope data magically appears in the new location.

Practical design approaches include **virtual buckets**, suitable consistent hashing, or a tenant→shard routing table. When data migration is needed, you usually must:

1. Lock down the data source and write ownership for each bucket/tenant.
2. Copy data in the background and track changes occurring during the copy.
3. Sync the delta, verify counts/checksums, and check business invariants.
4. Switch router direction **in a controlled manner**, preventing two places from receiving writes for the same key.
5. Monitor errors, latency, rollback/cutover, and only clean up old data when safe.

**Direct dual-write to two shards does not automatically create atomicity.** If writing to the old location succeeds but the new location fails, data diverges. You need a migration protocol with a clear source of truth, CDC/log, or a tested consistency strategy.

## 5. Combining Sharding with Replication

Large-scale systems may have multiple shards, **each with its own primary and replicas**:

```text
                          API
                           |
                      Shard router
                    /               \
                   v                 v
               Shard A             Shard B
             Primary A            Primary B
              /     \              /     \
          Replica  Replica     Replica  Replica
             A1      A2          B1      B2
```

These two dimensions solve relatively independent problems:

- **Sharding** divides data and write load; to execute a transaction on shard A, the application must route correctly to shard A.
- **Replication** maintains multiple copies for **each shard**, helping distribute read load and recover nodes within that shard.
- **Failover of one shard** must not change the shard key or cause two shards to simultaneously own a customer. The router must update the leader endpoint/metadata of that specific shard.

This introduces more failure points: a failing shard can affect a group of customers; a shared coordination component such as a router/catalog failing can affect many shards. The design must define blast radius, access permissions, how topology changes occur, and how to run migrations across dozens or hundreds of databases.

## 6. Java Example: Intentional Primary/Replica Read Routing

With a replication group, an application may have two `DataSource` instances: one pointing to the **write endpoint** (primary) and one pointing to the **read endpoint** (replica). This diagram teaches **routing policy**; it does not replace production HA, driver, failover proxy, and TLS configuration.

Suppose the table below has the same schema on primary and replica, via DB-provided replication:

```sql
CREATE TABLE orders (
    customer_id BIGINT NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL
           CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (customer_id, order_id)
);
```

Java 17+ read path:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

public final class OrderReader {
    public enum Consistency { REPLICA_OK, PRIMARY_REQUIRED }

    public record OrderView(UUID orderId, String status, long version) {}

    private final DataSource primary;
    private final DataSource readReplica;

    public OrderReader(DataSource primary, DataSource readReplica) {
        this.primary = primary;
        this.readReplica = readReplica;
    }

    public Optional<OrderView> get(
            long customerId, UUID orderId, Consistency consistency)
            throws SQLException {
        DataSource selected = consistency == Consistency.PRIMARY_REQUIRED
                ? primary : readReplica;
        String sql = """
            SELECT order_id, status, version
            FROM orders
            WHERE customer_id = ? AND order_id = ?
            """;

        try (Connection c = selected.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setObject(2, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                if (rs.next()) {
                    return Optional.of(new OrderView(
                            rs.getObject("order_id", UUID.class),
                            rs.getString("status"),
                            rs.getLong("version")));
                }
                return Optional.empty();
            }
        }
    }
}
```

The application layer decides consistency by **use case**: for instance, a history list that does not require the latest data can use `REPLICA_OK`; checking status **immediately after commit** or making decisions involving invariants may require `PRIMARY_REQUIRED`. Applications should not automatically route every read to a replica just because a read endpoint exists.

Key points to understand:

1. `PRIMARY_REQUIRED` in this example means **do not read from an asynchronous replica**; it does not automatically raise isolation to serializable or lock any rows.
2. A query on a replica can return `Optional.empty()` even if the order was just created on the primary. Do not definitively conclude "no order exists" solely from a lagging replica.
3. `Connection.close()` in a pool usually returns the connection; `try-with-resources` does not keep a write transaction open when there is only a single SELECT.
4. During primary failover, the endpoint and existing connections can fail. Retry reads only when appropriate, and do not blindly retry commands with an unknown commit outcome.
5. Authorization must be enforced on both read and write paths; do not treat the existence of a replica as a security boundary. `customerId` must come from a trusted context.

### Writes Must Still Protect Invariants on the Write Source

Example of a conditional status update, always run on the **valid primary/leader**:

```sql
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE customer_id = ?
  AND order_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

The application checks the affected row count. Reading beforehand from a replica to display a pay button **does not replace** status and version checks at the write source. When multiple updates must commit together (e.g., payment + ledger + outbox), all steps must participate in a transaction of the proper data scope and have an error/idempotency strategy.

## 7. Java Example: Routing by Shard Key

With data partitioned by `customer_id`, queries for a customer should go to that customer's shard. Routing example **illustrating a fixed number of shards**:

```java
import javax.sql.DataSource;
import java.util.List;

public final class FixedShardRouter {
    private final List<DataSource> shards;

    public FixedShardRouter(List<DataSource> shards) {
        if (shards == null || shards.isEmpty()) {
            throw new IllegalArgumentException("Shard list must not be empty");
        }
        this.shards = List.copyOf(shards);
    }

    public DataSource forCustomer(long customerId) {
        int bucket = Math.floorMod(Long.hashCode(customerId), shards.size());
        return shards.get(bucket);
    }
}
```

For example, the repository uses `router.forCustomer(customerId).getConnection()` and always constrains `customer_id` in the SQL statement. **Do not use this modulo example as a production router when shards may be added or removed**, because changing `shards.size()` moves many keys to different locations before any data has been moved. A real system typically needs stable mappings/buckets, configuration versioning, and a migration process.

If only `order_id` is known without `customer_id`, the router cannot route directly by the example's key; it may need a lookup index/catalog, include the shard key in the API, or execute scatter-gather queries across shards. API and data key design must be considered upfront before tables grow large.

**A standard JDBC transaction belongs to a single connection/DB.** If a command needs to update shards A and B, opening two connections and calling `commit()` on each does not guarantee both succeed or both roll back together. A distributed transaction protocol can be used when truly necessary and supported by the DB, though cost and availability tradeoffs rise; usually it is better to co-locate data of the same aggregate on one shard or use an asynchronous workflow with idempotency, outbox, and compensation.

## 8. Trade-offs: Adding Nodes Does Not Automatically Make Everything Faster and Safer

| Concern | Replication | Sharding |
| --- | --- | --- |
| Scaling logical data capacity | No: each full replica stores a copy of the same dataset | Yes: each shard holds a subset of the data |
| Increasing read throughput | Possible, if reads tolerate lag and resources suffice | Possible, if queries are distributed across shards |
| Increasing write throughput across machines | Does not scale automatically with a single-leader model | Possible, when write load is evenly distributed and not bottlenecked by a coordinator |
| Increasing single-node resilience | Yes, with proper failover/replicas | Not automatically: each shard still needs its own replication/backups |
| Operational complexity | Lag, failover, consistency, replica health | Router, hotspots, resharding, cross-shard queries/transactions |
| Backup and recovery | Replicas do not replace independent backups | Must back up/restore consistently and target each shard accurately |

In real systems, you may have to choose between responding to a request immediately and preserving consistency when a **network partition** occurs. This family of issues is described in the CAP theorem, though it should not be oversimplified to "a DB always picks two of C, A, P." C in CAP means linearizable consistency of operations on an object, and A means every request to a non-failing node in the model receives a response; the choice depends on the protocol and partition conditions. **Do not use CAP as an excuse to skip durability, isolation, or backup design.**

### Replication Is Not Backup

An erroneous `DELETE`, a schema-breaking migration, or malicious data-wiping code can be replicated to every replica. Replication can also propagate logic errors, corrupted data, or accidental writes very quickly. Therefore you still need:

- Backups stored separately from the primary failure domain, with retention, access controls, and the ability to restore older versions.
- Point-in-time recovery if required and supported by the DB; retaining relevant logs over a sufficiently long window.
- Testing **actual restores** and verifying data consistency, not just checking that the backup job reported success.
- A plan to recover multiple shards at aligned points in time, especially if business relationships span shards.

### Consistency Has Multiple Dimensions

Reading a lagging replica is a **freshness/consistency between copies** issue. Two transactions on the same primary concurrently modifying an invariant is an **isolation/concurrency control** issue. Losing committed records after a crash is a **durability/failover policy** issue. These three categories are related but do not replace one another; a system can have up-to-date read replicas yet still allow lost updates if SQL commands are wrong.

## 9. Architectural Questions Before Deployment

1. **Primary goal:** reduce downtime, add read capacity, scale storage, or scale write throughput? Have bottlenecks been measured?
2. **RPO/RTO:** how many acknowledged transactions can be lost and how fast must recovery be? What geographic fault tolerance is needed?
3. **Consistency:** which use cases need read-your-writes, strong transactions, or tolerate stale data? Are lag metrics and fallback policies defined?
4. **Shard key:** what percentage of SQL statements include the routing key? Is load distribution skewed by large tenants or sequential keys?
5. **Transaction boundary:** which data must commit atomically together? Is an aggregate accidentally split across multiple shards?
6. **Topology/failover:** what determines the leader, is there split-brain fencing, and how do applications receive endpoint updates?
7. **Operations:** who manages schema migrations across shards, backup/restore, permissions, and personal data across regions?
8. **Growth:** when adding shards, how does mapping change; is there a copy/CDC/cutover/rollback plan?
9. **Retry safety:** when losing connection at commit or during failover, how are requests reconciled via idempotency keys before resending?

Metrics to monitor include **replication lag (bytes/time), failover duration, per-node read/write QPS, lock waits, cache hit rate, CPU/IOPS, per-shard size, hotspots, cross-shard query ratio, router errors, p95/p99 latency, and RPO/RTO from drills**. A report stating "we have 3 replicas, 8 shards" does not replace measured results.

## 10. Practice Exercises

### Exercise 1: Choosing the Right Technique

System A has 90% read traffic, and the primary is overloaded on read CPU while write rate is low. System B has data size and write rate growing to the limits of a single node, even though queries are already optimized.

**Hint:** A can consider **read replicas** after query/cache optimization and defining freshness requirements. B may need **sharding** on a suitable key. Single-leader replication does not automatically increase write throughput for B, and sharded B still needs HA/backups for each shard.

### Exercise 2: Reading After Commit

The payment API confirms commit on the primary, but an immediate read on a replica still sees `PENDING`. Is this a lost update or replication lag? How should the UI display correctly?

**Hint:** It may be replication lag; do not conclude a lost update solely from a single replica read. Read from the primary when read-your-writes is needed, wait for the replica to reach the update position if a reliable mechanism exists, or return the committed state from the command and sync the UI accordingly.

### Exercise 3: Uneven Sharding

There are four shards hashed by `tenant_id`. One tenant sends 70% of all requests, while other tenants split the rest evenly. Does hashing guarantee balanced load?

**Hint:** No. Rows may be evenly distributed, but most traffic from the large tenant still hits one shard. Consider isolating large tenants, routing by finer-grained buckets if the business allows, and checking the impact on transactions, permissions, and migrations.

### Exercise 4: Adding a Shard

An application currently uses `hash(customer_id) % 4`. A developer immediately changes it to `% 5` and deploys without migrating data. What can happen?

**Hint:** Many keys will route to a different shard, causing queries to miss records or writes to create data in the wrong place. You need stable mapping and a resharding process with reconciliation, delta syncing, and controlled cutover.

### Exercise 5: Two Transactions, Two Shards

Java opens a connection to shard A, deducts inventory, then opens a connection to shard B, records a booking; then commits A successfully and fails committing B. Can calling two `commit()` calls be treated as one atomic operation?

**Hint:** No. These are two independent transactions. Re-examine placing records of the same business operation on a single shard; if impossible, choose a distributed coordination mechanism or an eventual consistency/saga workflow with idempotency and appropriate compensation.

### End-of-Lesson Checklist

- Do you clearly distinguish **one dataset with multiple copies** (replication) from **each node holding a subset of data** (sharding)?
- Read replicas can lag; does the write path check invariants on the primary/leader or via DB-protected write protocols?
- Are RPO/RTO and commit durability verified through real mechanisms rather than just replica count?
- Does the shard key fit **traffic** distribution, routing, and transaction boundaries; is there a hotspot plan?
- Is there a failover/fencing protocol, post-cutover data verification, and topology management when adding nodes/shards?
- Does Java properly return connections, classify read preferences, and handle commit-unknown/idempotency during failover?
- Do backups, restores, schema migrations, authorization, and monitoring cover **all** shards/replicas?

**Conclusion:** **Replication** addresses the need for multiple copies for recovery and read scaling; **sharding** addresses the need to partition data and load across nodes. They can be combined, but neither is free: the system pays in complexity for consistency, routing, failover, migrations, and operations. Choose based on measured goals, enforce business invariants at the right transaction boundaries, and verify both normal operation and node/network failure scenarios.
