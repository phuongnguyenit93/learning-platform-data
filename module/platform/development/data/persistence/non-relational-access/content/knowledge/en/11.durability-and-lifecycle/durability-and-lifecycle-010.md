# Aligning Durability Configurations with Acceptable Data Loss

## 1. The Problem: Does a Successful Write Mean Data Cannot Be Lost?

A Java application just confirmed an order, returned HTTP 200, and displayed **"Order recorded."** One minute later, the storage server loses power, a node is replaced, a deployment zone loses connectivity, or an operator accidentally deletes data. The question is not merely *whether the database returned an ACK*, but:

- Did the write reach RAM, OS page cache, a transaction/commit log, or durable storage hardware?
- How many **fault-domain-independent** copies received and retained the data?
- When a node, zone, or entire cluster becomes unavailable, up to which point can the latest records be recovered?
- At **what moment** is an order considered confirmed, and how much acknowledged data loss can the organization tolerate?
- Can backups actually restore, how long will it take, and can cross-store data be reconstructed consistently?

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java systems access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). This topic belongs to the **Durability and Lifecycle** chapter, focusing on turning business data-loss requirements into matching **write policies, replication, persistence, backups, recovery, and testing** for each datastore.

**Learning objective:** learners can define RPO/RTO per data category, separate acknowledged writes from durable data, configure Java drivers within their true scope of responsibility, recognize the limits of each mechanism, and prove recoverability through evidence-backed tests.

## 2. Four Distinct Questions About Data "Safety"

| Question | Core concept | Example |
|---|---|---|
| Has the server **accepted** the write? | Write acknowledgment | Client receives update success result |
| After process/OS crash or power loss, does data survive? | Local durability | Logs synced to durable storage per engine mechanics |
| After losing a node/zone, does a usable copy remain? | Replication and failure-domain placement | Acknowledged copies exist in independent fault domains |
| After accidental delete, ransomware, or software bug across all replicas, can data recover? | Backups, PITR, restore | Restoring to a point prior to deletion |

These answers **do not substitute for one another**. Three replicas holding the same record do not equal three independent backups. A majority-acknowledged operation still does not protect against an accidental delete replicated to all nodes. Conversely, last night's backup protects against full cluster loss yet lacks orders created after the backup timestamp.

### 2.1. Simplified Write Flow

~~~mermaid
flowchart LR
    A[Java caller] --> B[Driver / network]
    B --> C[Coordinator / primary]
    C --> D[Memory / write buffer]
    C --> E[Journal / commit log]
    C --> F[Other replicas]
    E --> G[Durable storage]
    D --> H[Data files / checkpoint]
    G --> I[Snapshots / backups / archives]
    F --> J[Other failure domains]
~~~

This diagram illustrates common mechanisms, **not** the exact order across all four technologies. MongoDB, Redis, Cassandra, and Neo4j use distinct protocols: some log before acknowledging, some replicate asynchronously, some expose write-concern controls, and some manage durability via transaction commits. Rely on **semantics of your actual version and configuration**, not generic parameter names.

### 2.2. "ACK" Is Not a Single Universal Guarantee

Three very different outcomes can look identical to callers:

1. **Single-node ACK:** one node received and applied the command under local rules.
2. **Multi-replica ACK:** sufficient copies acknowledged per consistency/write concern.
3. **Durable-log ACK:** logs or data synced according to storage policy.

An engine may combine these steps before returning success, depending on configuration. Read the contract closely: did replicas buffer in memory or fsync? At which phase did a write timeout happen? If the client receives an error, is it certain the command did not apply?

## 3. RPO and RTO: Turning "Don't Lose Data" into Measurable Targets

**Recovery Point Objective (RPO)** is the maximum acceptable time span of data loss when recovering from a **defined incident**. **Recovery Time Objective (RTO)** is the target duration to restore service to acceptable operation.

For example: if RPO is 5 minutes and only a 10:00 backup survives when a disaster strikes at 10:04, the recovery point misses changes after 10:00. If RTO is 30 minutes, the plan must prove the system serves requests again within 30 minutes—not merely start running restore at minute 30.

| Property | RPO | RTO |
|---|---|---|
| Question | How much data (in time) can be lost? | How long can the service stay unavailable? |
| Common units | Seconds, minutes, hours; convertible to transactions at risk | Seconds, minutes, hours |
| Measurement anchor | Latest acknowledged write vs. latest recovered data point | Incident detection until service meets serving conditions |
| Controls | Replication, journaling/fsync, continuous backups, PITR, reduced lag | Failover, automation, restore drills, standby infrastructure |
| Business question | Is losing the latest orders acceptable? | How long can customers wait for service restoration? |

### 3.1. Conditional RPO = 0, Not "Invulnerable Data"

An **RPO=0** target normally means zero loss of **successfully acknowledged transactions within the stated failure scope**. Never assume any system proves zero loss under every conceivable circumstance: simultaneous multi-domain failures, storage firmware bugs, misconfiguration, accidental deletions, or disasters beyond protected domains all need separate analysis.

To promise RPO=0 for a failure class, specify:

- **The success milestone** observed by the client.
- **The fault domains** designed to survive (process, node, availability zone, region…).
- **The copies / durable logs** acknowledged prior to returning success.
- **Recovery mechanics** choosing surviving replicas without rolling back acknowledged data.
- **Exceptions** such as syntactically valid yet business-wrong deletes, multi-domain failures, or external out-of-transaction data.

### 3.2. Estimating the Impact of an RPO

Suppose a system averages 200 write events/sec distributed fairly evenly. With a 5-minute RPO, **events generated in that window** are estimated at:

\[
200 \times 5 \times 60 = 60\,000
\]

This is **an estimate of events at risk within the recovery window**, not a claim that exactly 60,000 events will be lost. Financial value, priority, and reconstructibility vary per event; never evaluate impact solely by raw row count.

### 3.3. Different Data Categories Can Have Different RPOs

| Data type | Illustrative requirement | Design mindset |
|---|---|---|
| Confirmed order records | Zero loss of reported successes across modeled node/AZ failures | Strong write acknowledgment at primary source; multi-domain redundancy + restore/PITR |
| Payment transactions / ledger | Ultra-low RPO, reconcilable with payment gateways | Authoritative source with invariants, idempotency, auditing, reconciliation |
| Redis product-page cache | Entire cache may be lost, rebuild from primary | No need to apply order-grade durability |
| Cassandra activity projection | May lag a few minutes if durable source events enable replay | Event IDs, checkpoints, replay, reconciliation |
| Neo4j recommendation graph | Batch rebuildable; latency tolerance per SLA | Snapshots + source events / rebuild jobs |
| Access-control settings | May need strong recoverability and audit | Never treat as "ordinary cache" when security/permissions depend on it |

These tiers are **discussion examples**; production systems must decide via business, legal, and operational impact analyses.

## 4. Define the Failure Model Before Picking Parameters

Settings ideal for one failure mode may leave another completely exposed.

| Incident | What can be lost? | What to verify |
|---|---|---|
| Process killed while OS runs | Uncommitted ops or data only in process memory | Transaction/commit semantics, logs, restart recovery |
| OS crash, abrupt power loss | Un-fsynced data or non-compliant storage hardware | Journals/commit logs, fsync, storage barriers, UPS |
| Disk failure or lost VM/node | Copies stored solely on that node | Replication across independent hosts/zones |
| Full availability zone loss | All copies inside that zone | Multi-AZ placement, failover, remaining quorum |
| Full region loss | Copies and backups in the same region | Multi-region or offsite backups and recovery plan |
| Network partition | Replicas observe divergent write sets; timeouts | Consistency protocols, quorums, read/write/failover policies |
| Schema/logic deployment bug | Corrupted bulk writes replicated to every copy | Rollback/reprocessing capability and PITR |
| Accidental deletion / ransomware | Both primary and replicas wiped or altered | Independent immutable/offline backups, restore testing |
| Policy TTL expiry | Data dropped *per config* despite still being needed | Retention contracts, TTL audits, backup policies |
| Silent data corruption | Files exist yet cannot be read/restored properly | Checksums/integrity checks, scrubs, restore verification |

If the requirement is "survive single-node loss," a single in-memory copy is insufficient. If the requirement is "restore prior to yesterday's bad DELETE," synchronous multi-node replication is insufficient; you need point-in-time backups.

### 4.1. Failure Domains Matter More Than Raw Replica Counts

Three copies on three VMs sharing one logical volume or one availability zone can fail simultaneously. Document explicitly how **nodes, hosts, racks, zones, regions, and backup infrastructure** are isolated.

### 4.2. Software Cannot Guarantee Dishonest Hardware

Calling <code>fsync</code> matters only when the OS, filesystem, and storage devices honor durability contracts. Volatile storage caches, controller bugs, or widespread power events need separate analysis. Container-based lab exercises do not prove every guarantee of production hardware.

## 5. Operation Durability and Data Lifecycle Are Not the Same

**Operation durability** asks: once a write is acknowledged, does the change survive a specific fault?

**Lifecycle/retention** asks: how long must data be kept, and when is it deleted, moved to cold storage, archived, backed up, or restored?

For example, a durably written order might vanish after 30 days due to a misconfigured TTL. That is not a journaling failure; it is a **lifecycle policy bug**.

| Mechanism | Purpose | Cannot replace |
|---|---|---|
| Commit / journal / commit log | Recover writes after process/OS crashes per guarantee | Long-term backups, off-node replication |
| Replication | Survive node/zone faults and serve reads | Independent copies against accidental deletes |
| Snapshot | Baseline data point for restores | Changes arriving after the snapshot |
| Incremental backup / log archive | Narrow loss windows and recover near target time | Cross-store consistency issues |
| Point-in-time recovery (PITR) | Recover to a point before logic errors, per features/config | Preserving writes occurring after the restore target |
| TTL / expiration | Automatically shrink data over time | Business backup/retention commitments |
| Compaction / cleanup | Optimize storage and drop obsolete entries | Independent backup copies |

When matching durability configurations to acceptable loss, always combine **write policies** with **recoverability** and **retention policies**.

## 6. MongoDB: Write Concern, Journaling, and Safety Boundaries

### 6.1. What Question Does Write Concern Answer?

MongoDB provides <code>writeConcern</code> for callers to request replica-set acknowledgment levels. Common options:

| Conceptual setting | Primary meaning | Limits to note |
|---|---|---|
| <code>w: 1</code> | Waits for primary acknowledgment per config semantics | Writes can roll back if primary changes before sufficient replication |
| <code>w: "majority"</code> | Waits for majority acknowledgment per replica-set config | Does not stop accidental deletes, logic bugs, or majority-wide outages |
| <code>j: true</code> | Requests waiting for journaling per write-concern semantics | Does not add cross-zone replication |
| <code>wtimeout</code> | Wait limit for write concern | Timeout does not prove the server skipped the write |

In a replica set with three data-bearing voting members, majority is normally two, yet voting config, arbiters, and topology affect majority calculation. Never assume "3-node cluster" guarantees two data copies acknowledged in every topology.

A practical choice for critical data is requesting **majority acknowledgment and journaling** per server settings, paired with proper replica placement and backups. Verify exact guarantees against your MongoDB version, defaults, and deployment.

### 6.2. Java Sync Driver: Specifying Acknowledgment Explicitly Rather Than Relying on Defaults

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

// database is a previously initialized and managed MongoDatabase.
WriteConcern concern = WriteConcern.MAJORITY
        .withJournal(true)
        .withWTimeout(3, TimeUnit.SECONDS);

MongoCollection<Document> orders = database
        .getCollection("orders")
        .withWriteConcern(concern);

orders.updateOne(
        Filters.eq("_id", "ord-17"),
        Updates.set("status", "CONFIRMED"));
~~~

This applies to operations through that collection within driver/server-supported bounds. For **transactions**, verify write concern at **transaction commit**, rather than overriding the collection and assuming transactions inherit the desired level automatically.

This snippet does not prevent concurrent update races; use conditional updates/version guards where overwrites are forbidden. Also, a MongoDB operation's <code>writeConcern</code> **does not** span transactions across Redis, Cassandra, or Neo4j.

### 6.3. Scenarios Where Data Can Still Be Lost

**Primary crash before majority acknowledgment.** With <code>w:1</code>, the primary may report success before the change is safely replicated; failover can roll the change back. Test against your exact topology and write concern.

**Write concern timeout.** When majority wait expires, the client may get an error even though one or more nodes applied the write. Reconcile by operation ID; never blindly retry non-idempotent writes on timeout.

**Replicated accidental deletion.** <code>w:majority</code> does not guard against a database-valid yet business-erroneous `DELETE`. Replicas faithfully sync the same mistake; you need backups and PITR.

**Loss of an entire failure domain.** Placing a majority of nodes in one fault domain fails to survive losing that domain even though majority counts add up.

### 6.4. Journal and Backup Are Different

The journal supports engine crash recovery; it does not replace independent backups. Backups may be consistent snapshots via supported tooling or combine base snapshots with oplog/change history to restore to specific points, depending on deployment and tools.

When designing MongoDB backups, verify:

1. Snapshots/backups are consistent with topology and capture timing.
2. Correct server version, indexes, and data can decrypt and restore.
3. For PITR, continuous log windows and retention cover target recovery points.
4. Encryption keys, config, permissions, and required metadata are safely backed up too.
5. Restores do not depend on infrastructure sharing the same outage as the database.

## 7. Redis: RDB, AOF, Replication, and Intentional Cache Volatility

Redis commonly acts as a cache yet also powers stateful stores in some apps. **Those two roles demand very different durability policies.**

### 7.1. RDB Snapshots

RDB saves point-in-time snapshots per schedule or commands. If only periodic snapshots are enabled and the process crashes, writes after the last snapshot may be missing from the recoverable RDB file.

Conceptual illustration:

~~~text
10:00  RDB snapshot completes
10:04  App writes 1,000 more keys
10:05  Host loses power before next snapshot
Restore from 10:00 RDB -> writes after 10:00 may be missing
~~~

Actual loss depends on snapshot schedules, file state, errors, and other persistence modes. Never infer that configuring a 5-minute snapshot **hard-guarantees** an exact 5-minute RPO in every failure.

### 7.2. AOF and fsync Strategies

Append Only File (AOF) records operation sequences to rebuild state on restart. Depending on Redis version, AOF file layout and rewrite mechanics vary. Common <code>appendfsync</code> options target:

| Policy | Typical trade-off | Watch out for |
|---|---|---|
| <code>always</code> | Frequent AOF syncing, higher write overhead and latency | Does not replace storage/power failure tests or backups |
| <code>everysec</code> | Balances throughput against losing recent writes on power failure | Usually refers to ~1s under normal conditions, **not** a hard upper bound under every fault |
| <code>no</code> | Lets the OS decide flush cadence | Loss window depends on OS/storage and load |

Illustrative configuration:

~~~text
appendonly yes
appendfsync everysec
~~~

If Redis is strictly a rebuildable cache, lighter persistence or none may be evaluated **after** confirming cache misses violate no business invariants. If Redis holds critical sessions, queues, or unique source data, never treat it as "just a cache" mechanically.

### 7.3. Replication Acknowledgment Is Not fsync

Redis CLI example:

~~~text
SET order:ord-17:status CONFIRMED
WAIT 1 1000
~~~

<code>WAIT 1 1000</code> waits for replicas to acknowledge prior writes on **the same connection**, returning the count of acknowledging replicas per Redis semantics. It **does not prove**:

- Replicas fsynced AOF to disk.
- Failover will definitely pick a replica holding that write.
- Reads across all replicas immediately see the same value.
- A linearizable quorum or cross-store transaction with MongoDB exists.

On supporting Redis versions, evaluate mechanisms like <code>WAITAOF</code> for AOF persistence waits; always inspect return values, persistence configs, failover mechanics, and real guarantees. Never treat WAIT/WAITAOF as a drop-in substitute for transactional databases.

### 7.4. TTL and Eviction Are Intentional Data Loss

~~~java
// Lettuce sync API; connection managed outside this snippet.
redis.setex("cache:product:p-101", 60, "serialized-view");
~~~

Keys carry TTLs and may also be evicted under memory policies. That is **cache lifecycle**, not "Redis lost durability." If that data was the sole record of an unreconstructible action, TTL or eviction becomes a business risk.

For caches, appropriate metrics are **rebuildability, post-restart hit rate, and performance recovery time**, not source-data RPO. Protect primary datastores from cache stampedes using rate limits, request coalescing, and controlled warmups.

### 7.5. Are Redis Backups the Same as RDB Files Used on Restart?

RDB is a handy format for snapshots/backups, yet a snapshot sitting on the same node/volume is not a complete DR strategy. Ship copies offsite/independently, encrypt and control access, retain multiple versions, and test restores. AOF rewrites or replica sync never substitute for multi-version backups against logic bugs.

## 8. Cassandra: Consistency Level and Commit Log Are Two Orthogonal Axes

### 8.1. Which Components Does a Cassandra Write Touch?

In a simplified write path, the coordinator sends mutations to replicas per replication strategy; each replica handles its commit log and memtable per engine semantics. Data later flushes to SSTables and undergoes compaction.

~~~mermaid
flowchart TD
    A[Java CqlSession] --> B[Coordinator]
    B --> R1[Replica 1]
    B --> R2[Replica 2]
    B --> R3[Replica 3]
    R1 --> L1[Commit log + memtable]
    R2 --> L2[Commit log + memtable]
    R3 --> L3[Commit log + memtable]
    L1 --> S1[SSTables after flush]
    L2 --> S2[SSTables after flush]
    L3 --> S3[SSTables after flush]
~~~

The commit log recovers unflushed changes. Yet **a replica accepting a mutation** and **the commit log fsyncing to durable media** are two distinct levels governed by separate configs.

### 8.2. Consistency Level Controls How Many Replicas Acknowledge

With replication factor three in a datacenter, <code>LOCAL_QUORUM</code> typically requires two qualifying replicas to acknowledge before returning success. This improves node-fault tolerance and consistency choices over <code>ONE</code>, without directly controlling when commit logs fsync.

Apache Cassandra Java Driver 4.x example:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

// session created once with matching local datacenter and keyspace.
PreparedStatement insert = session.prepare(
    "INSERT INTO order_activity " +
    "(order_id, event_id, kind) VALUES (?, ?, ?)");

session.execute(insert.bind(
        "ord-17",
        java.util.UUID.fromString(
            "550e8400-e29b-41d4-a716-446655440000"),
        "CONFIRMED")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM));
~~~

The driver setting controls **required consistency level**, not server-side <code>commitlog_sync</code> across Cassandra nodes. Inspect both server commit-log settings and storage hardware.

### 8.3. Commit Log Sync and Power-Loss Durability

Cassandra provides commit-log sync modes such as <code>periodic</code>, <code>batch</code>, and version-specific options (e.g., group sync). Exact parameter names and defaults vary by major version, so consult documentation for your deployed server.

| Conceptual mechanism | Goal | Trade-off |
|---|---|---|
| Periodic commit-log sync | Maximize throughput; skip per-mutation fsync waits | Writes close to power failure risk not being durable on media |
| Wait for commit-log sync before ACK (batch/group) | Shrink un-fsynced window per configured semantics | Higher latency, I/O, and sensitivity to slow storage |
| Add more replicas | Reduce single-node correlated failure risk | Does not replace local fsync or protect whole AZ if placement is poor |

**There is no simple RPO formula equal to `commitlog_sync_period`.** Power loss, storage faults, I/O stalls, replica sync state, and recovery logic all affect surviving data. Periodic parameters never substitute for fault-injection tests.

### 8.4. Replication Factor, Topology, and Repair

When keyspaces use <code>NetworkTopologyStrategy</code>, specify replication factors **per datacenter** and place replicas across racks/zones. <code>LOCAL_QUORUM</code> applies only inside the local DC; never assume a write already has durable copies in another DC.

Cassandra repair/anti-entropy, hinted handoff, and tombstone lifecycles must be operated properly. They converge state after faults or missing replicas, yet **are not immutable backups**. If an erroneous delete syncs across replicas, quorum and repair propagate the mistake.

### 8.5. Snapshots, Incremental Backups, and PITR

Cassandra provides SSTable-based snapshots and incremental backup tools; finer-grained point-in-time recovery may require commit-log archiving and replay procedures designed into the system. Never assume enabling incremental backups alone provides out-of-the-box PITR across every version or cluster.

Before relying on Cassandra backups for RPO, test: snapshot consistency scope, flush completeness, schema/keyspace restoration, token ranges/placement, commit-log archives, tombstones, and post-restore reconciliation. Restoring valid files does not turn a multi-partition business batch into a consistent SQL transaction.

## 9. Neo4j: Transaction Log, Cluster Commit, and Graph Recovery

Neo4j manages graph transactions; committed changes must recover via the deployment's storage/transaction log mechanisms. In clusters, commits and replication/leadership follow version- and topology-dependent quorum semantics.

### 9.1. Java Driver: Committing Meaningful Transactions in Neo4j

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

final class GraphOrderWriter {
    private final Driver driver;

    GraphOrderWriter(Driver driver) {
        this.driver = driver;
    }

    void linkOrder(String orderId, String customerId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MERGE (c:Customer {id: $customerId}) " +
                    "MERGE (o:Order {id: $orderId}) " +
                    "MERGE (c)-[:PLACED]->(o)",
                    Map.of(
                        "customerId", customerId,
                        "orderId", orderId
                    )).consume();
                return null;
            });
        }
    }
}
~~~

This illustrates a managed transaction in Neo4j Java Driver 5.x. Enforce uniqueness constraints on business IDs to prevent duplicates under concurrent writes. The driver may retry callbacks on transient errors; therefore callbacks must not invoke payment services or update Redis/Cassandra without idempotency safeguards.

This code guarantees semantics only within Neo4j; it **does not** atomically commit MongoDB, Redis, and Cassandra together. Exact transaction-log/cluster durability is configured **on the server/deployment**, not inferred from <code>executeWrite</code> returning.

### 9.2. Cluster Replication Is Not Backup

When the required majority of cluster members stays healthy, Neo4j continues serving per topology and deployment mode. Yet a bad Cypher script deleting every relationship commits and replicates as a valid change. You still need backup snapshots, transaction-log retention/restore tooling, operational access controls, and restore drills checking graphs, indexes, and constraints.

Online backups, PITR support, and recovery utilities vary by edition, version, and configuration. Never base RPO targets on features unverified on your active deployment.

### 9.3. Cost of Restoring Large Graphs

Neo4j contains not just nodes and properties; relationships, indexes, and constraints govern whether queries work properly after restore. RTO can be dominated by data load duration, store verification, cluster startup, index rebuilds, and smoke tests. Measure the entire sequence, not just archive extraction.

## 10. Comparing Configurations by Protection Layer

| Layer / question | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| **Write ACK** | Write concern (w, journal, timeout) | Command ACK; WAIT/WAITAOF if suitable | Request consistency level | Transaction commit via driver |
| **Local crash recovery** | Journal, data files | RDB/AOF per config | Commit log + SSTables | Transaction log + store files |
| **Node fault tolerance** | Replica set and write concern/topology | Replication/failover, weaker than default linearizable quorum | RF, replica placement, and consistency level | Cluster replication/leadership |
| **AZ/region loss survival** | Multi-fault-domain placement / DR | Replica, persistence, offsite backup design | NetworkTopologyStrategy and DCs/backups | Cluster placement and DR/backups |
| **Accidental-delete recovery** | Versioned backups/PITR if supported | Snapshots/AOF archives/independent backups | Snapshots and archives/restores | Graph + log backups/restores if supported |
| **Intentional data removal** | TTL indexes / cleanup | TTL / eviction | TTL / tombstones | Implemented cleanup/retention jobs |
| **Does Java driver directly control everything?** | No | No | No | No |

Commonly missed point: drivers can request write concerns/consistency levels, yet **Java configuration never controls server filesystems, replica placement, snapshots, backups, or restore operations**. Responsibility is shared across application, DBA/platform, infrastructure, and risk governance.

## 11. A Verifiable Durability Rating Ladder

Rather than ranking brands ("MongoDB is always more durable than Redis"), rate protection against **specific failure classes**:

| Illustrative rating level | Minimum evidence | Insufficient to conclude |
|---|---|---|
| Write accepted | Command returns configured ACK | Survival across power failure |
| Process-restart recovery | Write, kill process, restart, and reconcile | Survival across power loss / OS crash |
| Node power-loss recovery | Controlled power/VM failure tests on representative storage | Full zone/region loss |
| Single node/zone loss survival | Replicas in independent fault domains, failover test, reconcile | Protection against replicated valid deletes |
| Backup restore | Independent backup + restore drill + data validation | RPO/RTO until timestamps and durations are measured |
| Point-in-time restore | Verified PITR/log archives up to valid target timestamp | Automatic cross-datastore consistency |
| Continuous operations | Alerts, runbooks, access controls, retention, regular drills | Immunity against unmodeled risks |

This is an **evidence ladder**, not a vendor certification. Every level must list versions, topologies, configs, and test results.

## 12. Selecting Durability Policies for a Multi-Store System

Consider an example architecture:

~~~mermaid
flowchart TB
    U[Order API - Java] --> M[(MongoDB Order + Outbox)]
    M --> E[Outbox relay / event stream]
    E --> R[(Redis cache)]
    E --> C[(Cassandra activity read model)]
    E --> N[(Neo4j relationship graph)]
    B[Backup + restore procedures] -.-> M
    B -.-> C
    B -.-> N
~~~

Assume MongoDB is the **source of truth**, outbox events share the transaction with Order, and Redis/Cassandra/Neo4j are rebuildable projections.

### 12.1. Order Requirements Differ from Cache Requirements

- **MongoDB Order + Outbox:** before the API returns success, the transaction must satisfy durability/write-concern policies strong enough for the failure model. Ensure outbox events cannot go missing when Orders commit.
- **Redis:** if acting strictly as cache, full loss is permitted since MongoDB can rebuild it; prioritize cache rebuilds and stampede protection on restart.
- **Cassandra:** if activity projections can replay from retained event streams/outbox, lag or rebuilds may be tolerated; set source-event retention longer than any plausible outage.
- **Neo4j:** graphs can rebuild from source/events while preserving indexes, constraints, and schemas; benchmark rebuild time against RTO.
- **If any projection holds unique non-reconstructible data**, it is no longer a mere projection. Define and protect that store's own RPO accordingly.

### 12.2. "Source RPO=0" Does Not Imply RPO=0 for Every Projection

Even if the outbox sits in MongoDB strongly protected, **intent to emit events** survives failover. Yet if Cassandra/Neo4j are wiped and event logs retain only 24 hours while the loss goes unnoticed for seven days, you cannot guarantee complete projection rebuilds from 24 hours of events.

To claim projections are "rebuildable," preserve **source data and required history** long enough, or keep projection snapshots paired with an unbroken replayable event range.

### 12.3. Illustrative Metrics per Store

| Store / data type | Illustrative RPO target | Illustrative RTO target | Evidence conditions |
|---|---|---|---|
| MongoDB Order + Outbox | Zero loss of ACKed transactions under modeled single-node/AZ failures | 15m for failover or 2h for full restore | Write concern, journal, placement, failover/restore drills |
| Redis cache | 100% cache loss permitted | 10m for API stabilization after warmup | Fallback, rate limiting, stampede mitigation |
| Cassandra activity | 5m lag allowed and 2h rebuild | 2h for projection outage | Sufficient source-event retention, replay/idempotency |
| Neo4j graph | 15m lag allowed or rebuild from source | 4h to restore graph | Snapshots, log/replay, indexes/constraints, rebuild benchmarks |

Figures are **illustrative problem statements**, not product defaults. Teams must separate *RPO from permanent data loss* from *projection lag during healthy operation*: a projection lagging 5 minutes yet fully replayable has no permanent data loss.

## 13. Durability Depends on Defining "Success" Timing at the API

Suppose a MongoDB write is ACKed with weak write concern, the API returns success, and a subsequent failover rolls the write back. To customers, data was "lost" because they were promised success.

Conversely, if the API returns <code>202 Accepted</code> with an operation ID after writing to a durably acknowledged queue, the contract is "request accepted for processing," **not** "order finalized." Ensure that ingestion step carries matching durability.

### 13.1. Distinguishing Three Response States

| Response | Claim permitted | Must not implicitly promise |
|---|---|---|
| <code>200/201</code> after transaction commit | Business action completed at source per chosen guarantees | All caches/projections updated without evidence |
| <code>202 Accepted</code> + operation ID | Request accepted per queue/source contract | Downstream business effects already happened |
| Timeout / connection lost | Client lacks certainty on outcome | That the database definitely skipped or rolled back the write |

When a timeout strikes after server commit yet before response delivery, non-idempotent retries trigger duplicate business operations. Require idempotency keys, version guards, and reconciliation queries by operation ID.

### 13.2. Java Code Defining the Success Boundary

~~~java
record ConfirmResult(
        String orderId,
        long version,
        boolean committedInSource,
        boolean projectionsCaughtUp) {}

// Illustrative contract only.
// If MongoDB committed while projections lag,
// return committedInSource=true, projectionsCaughtUp=false.
// Never treat a Redis cache hit as proof of source commit.
~~~

Production APIs need not expose two booleans verbatim; however, **HTTP status codes and response fields** must stay consistent with promised durability timing and scope.

## 14. RPO with Backups and PITR: Measured from Real Recovery Points

Suppose full backups run daily at 00:00 alongside differential/incremental backups. "Backups run every 24 hours" never proves production RPO is always 24 hours—backups can fail or prove unrestorable.

Measured drill example:

~~~text
Disaster simulated at:       2026-11-29 10:00:00 UTC
Latest recoverable point:    2026-11-29 09:56:30 UTC
Data recovery gap observed:  3 minutes 30 seconds

Service ready for requests:  2026-11-29 10:28:00 UTC
Observed restoration time:   28 minutes
~~~

Against targets of RPO=2 minutes and RTO=30 minutes, this drill **fails RPO** despite meeting RTO. Take all timestamps from a reliable common reference; handle clock skew via logs, sequences, or verifiable watermarks.

### 14.1. PITR Requires Both Baselines and Change Chains

Recovering to time T generally requires:

1. A **base backup** consistent with technology requirements.
2. Continuous **logs/change records** from base to T without retention gaps.
3. Tooling able to replay in order and resolve metadata/transactions properly.
4. Matching server/driver versions, decryption keys, schemas/constraints, and configs.
5. **Post-restore data validation** and controlled traffic cutover.

Never assume every datastore supports PITR with identical granularity or tooling. Where fitting PITR is unavailable, anchor RPO to snapshots/backups or replayable source events.

### 14.2. Multi-Datastore Restores Have No Natural Atomic Snapshot

Restoring MongoDB, Cassandra, and Neo4j each to "10:00" does not guarantee all three match **the same business version**. Each store has different backup points and projection lag.

If MongoDB holds Order version 10 while Neo4j's backup has only version 8, replay events 9–10 (if retained) or rebuild the projection from source. If Cassandra holds an event for which MongoDB rolled back to an earlier version, follow explicit reconciliation rules. This reinforces the need for **authoritative sources and stable event IDs/versions**.

## 15. Retention Policies, TTL, and Data Erasure Responsibilities

Within **Durability and Lifecycle**, obligations to retain data must coexist with valid obligations to delete data. A system with airtight immutable backups can still violate retention or privacy rules by holding unnecessary data too long.

### 15.1. Business Record Lifecycle

~~~mermaid
flowchart LR
    A[Created] --> B[Active]
    B --> C[Archived]
    C --> D[Retention expired]
    D --> E[Delete / anonymize]
    E --> F[Backup expiry / purge policy]
~~~

This is a conceptual diagram; real rules may require legal holds, soft deletes, pre-expiry restores, or verified erasure.

| Concept | Role | Risk if misunderstood |
|---|---|---|
| Business <code>expiresAt</code> | Defines when data ceases to be valid | Records remaining in DB are still mistakenly served |
| Database TTL | Automated data cleanup mechanism | Premature deletion or deleting records meant to be kept |
| Retention | Duration the organization must/may keep data | Backups purged before recovery needs |
| Backup retention | Duration recoverable copies are kept | Unable to recover prior to accidental deletes |
| Legal hold / compliance | Suspends deletion on valid legal grounds | Deleting evidence accidentally or retaining unlawfully |
| Secure deletion | Erasing across systems per process and tech limits | Data lingers unexpectedly in replicas/backups |

### 15.2. TTL Is Not an Exact Validity-Cutoff Mechanism

MongoDB TTL indexes, Redis key expiration, and Cassandra TTLs remove/hide data differently. Many cleanup mechanisms run asynchronously or involve tombstones/compaction. If a token expires at 10:00, the app must check <code>now >= expiresAt</code> per business rules rather than checking whether the record was physically deleted.

### 15.3. Backups Can Conflict with Erasure Requests

If the app deletes personal data at the source while immutable backups hold it for 90 more days, adopt policies aligning with retention/erasure duties, access controls, and backup expiration. Never turn "maximum possible durability" into keeping every copy forever.

## 16. Testing Plan by Failure Tier

### 16.1. Unit Tests Do Not Prove Power-Loss Durability

Mocking <code>MongoCollection.updateOne()</code> to return success does not prove MongoDB journaled anything. Likewise, testing Redis <code>SET</code> then <code>GET</code> in one process confirms only basic read/write plumbing.

Organize a test ladder:

1. **Contract/adapter tests:** drivers configure intended write concern/consistency.
2. **Restart tests:** kill process, restart, verify expected state.
3. **Node failure tests:** drop active writer node, fail over, reconcile ACKed operations.
4. **Power/storage tests:** simulate failures matching targets (on safe test infrastructure, never production data).
5. **AZ/region drills:** drop fault domains per DR plan, measure RPO/RTO.
6. **Backup/restore drills:** test sanitized realistic datasets in isolated environments, verify integrity.
7. **Logic-corruption drills:** delete or corrupt test data, PITR prior to the bug, confirm no post-point leaks.
8. **Multi-store reconciliation:** rebuild caches/projections after restoring the primary source.

### 16.2. Failure and Expectation Matrix

| Scenario | MongoDB | Redis | Cassandra | Neo4j | Evidence |
|---|---|---|---|---|---|
| Kill process post-ACK | Read Order at chosen write concern | RDB/AOF shows config outcome | Replay commit log / memtable | Restore transaction log | Event IDs survive restart |
| Node power loss | Verify journal + replicas | Compare AOF fsync policies | Verify `commitlog_sync` + RF | Transaction log / cluster | Data survival/loss range |
| Single node loss | Failover and rollback checks | Replica failover and potential lost writes | Appropriate quorum and placement | Cluster failover | Reconciled ACKed writes |
| AZ loss | Verify off-AZ replicas/backups | Rebuildability or restore | RF and nodes in other DC/zones | Cluster/DR placement | Observed RPO and RTO |
| Replicated accidental delete | PITR / snapshot restore | Independent backup restore | Snapshots/logs/source events | Backup/log restore | Can revert prior to DELETE |
| Projection data loss | Outbox retains events | Rebuild cache | Replay activity | Rebuild graph | Post-reconciliation versions/watermarks |
| Corrupted backup / missing key | Restore fails | Restore fails | Restore fails | Restore fails | Alerts, fallback backup, runbook |

Separate **process-kill tests** from **machine power-loss tests**: killing a process still lets the OS flush buffers normally; it does not fully reproduce power loss or failing storage controllers.

### 16.3. Algorithm to Reconcile "ACKed Yet Lost"

In a safe test harness, generate operation IDs and record ACKs **outside** the system under test, then compare post-failure:

~~~text
ACKED_OPERATION_IDS = IDs where client received success
RECOVERED_OPERATION_IDS = IDs found after restore

POTENTIAL_LOSS = ACKED_OPERATION_IDS - RECOVERED_OPERATION_IDS
UNEXPECTED_EXTRA = RECOVERED_OPERATION_IDS - ACKED_OPERATION_IDS
~~~

<code>UNEXPECTED_EXTRA</code> is not necessarily a bug: operations may have committed while responses dropped—that is an **unknown outcome**. <code>POTENTIAL_LOSS</code> must be checked against replicas, logs, idempotency, and failure timing; never jump to conclusions from one stale replica read.

Never store the reconciliation ledger exclusively inside the datastore being destroyed in the test, or you lose the verification evidence too. Use an independent log/test controller or separate durable telemetry channel.

### 16.4. Recovery Drills Need Explicit Acceptance Criteria

Example:

~~~text
Given:
  MongoDB Order version 8 ACKed with majority+journaling
  Outbox event E8 in same transaction
  Redis/Cassandra/Neo4j may lag

When:
  one data-bearing node fails within the modeled failure domain

Then:
  Order and E8 are read back from recovered source at matching version
  zero ACKed operations within promised scope are lost
  caches may miss yet API never treats cache as source of truth
  activity/graph replay cleanly by event ID
  failover/restore duration meets RTO
~~~

Pass results must rely on real configs, logs, transaction IDs, consistency settings, health metrics, and read-back data—never merely "cluster status is green."

## 17. Monitoring and Alerting on Durability Degradation

| Group | Signals to observe | Operational decision |
|---|---|---|
| MongoDB | Majority write latency, write-concern timeouts, journal/checkpoints, replica lag, primary changes | Are ACKs meeting required level? Where are replicas? |
| Redis | Last successful RDB save, AOF errors/fsync latency, replication offsets, restart time, evictions | Is Redis acting as rebuildable cache or durable state? |
| Cassandra | Commit-log sync latency, write latency, dropped mutations/timeouts, replica availability, hints/repairs, disk health | Is CL satisfied? Any commit-log/replica corruption risk? |
| Neo4j | Transaction commit errors, tx log/storage, cluster membership, checkpoint/backup status | Can graphs and indexes commit and restore cleanly? |
| Backup system | Backup job failures, age of last **restorable** backup, log archive gaps, integrity checks | Is RPO still achievable if an incident hits right now? |
| Recovery ops | Restore duration, restored volume, validation errors, failover time | Observed RTO/RPO vs. targets |
| Application | ACKed operations, unknown outcomes, event backlogs, projection lag, idempotency conflicts | Is promised user data staying intact? |

A backup job reporting SUCCESS does not mean a restore succeeded. A better metric is **last verified restorable recovery point**, paired with last drill timestamp and current exposure gap.

### 17.1. Recoverability SLOs

Operational objectives can be framed as:

- No backup exceeds the maximum acceptable data-loss age under its failure model.
- Elapsed time since the last passing restore drill stays within governance limits.
- No outbox event sits unprocessed longer than replay/retention bounds.
- At least one backup holds complete decryption keys and schemas/metadata to restore.
- Replicas are placed across fault domains matching DR architecture.

SLOs must specify how they are measured, avoiding vague statements like "backups always work fine."

## 18. Common Yet Flawed Choices

| Common claim | Why wrong or incomplete | Better alternative |
|---|---|---|
| "We have 3 replicas so data can't be lost." | May share an AZ, share accidental deletes, or skip fsync | Specify fault domains, ACKs, persistence, backups |
| "MongoDB writeConcern majority = backup." | Replicates identical state, including logic errors | Maintain independent backups/PITR |
| "Redis WAIT confirmed a replica, so failover is safe." | Replication ACK is not durability or failover-election proof | Measure and verify real persistence/failover |
| "Redis AOF everysec guarantees max 1s loss." | Faults and storage behave differently from ideal assumptions | State expected window, test faults, avoid hard promises |
| "Cassandra LOCAL_QUORUM fsynced two replicas." | Consistency level and `commitlog_sync` are orthogonal | Check both server and driver settings |
| "Cassandra Logged BATCH equals SQL ACID transaction." | Lacks RDBMS multi-partition isolation | Pick proper mechanisms for business invariants |
| "Neo4j commit means all systems committed." | Transactions bind only within Neo4j | Outbox/saga or redesigned ownership |
| "Nightly snapshots suffice because we have replicas." | Replicas don't undo accidental deletes; nightly loses up to a day | Base RPO on data value and matching PITR/backups |
| "Restore succeeded because files finished copying." | Database may not boot, indexes may break, apps may fail reads | End-to-end restore validation |
| "Killing a container equals server power loss." | OS/storage can still flush buffers normally | Tier fault-injection tests properly |
| "Losing cache loses orders." | If MongoDB is truth, cache rebuilds | Document roles and rebuild strategies |
| "TTL deletes at the exact moment validity ends." | Cleanup is typically async with distinct semantics | Check `expiresAt` in business logic |
| "All stores must share identical RPO." | Rebuildable projections can tolerate lag | Classify data by value and replayability |
| "RPO=0 needs no disaster qualification." | Zero loss cannot hold across unmodeled catastrophes | State failure model and guarantee limits |

## 19. Process for Selecting Configuration from Acceptable Loss

Start from the business, not driver parameter names:

1. **Classify data:** authoritative records, caches, projections, logs/audits, reconstructible vs. unique.
2. **Define success events:** what commit does HTTP success signify, under which write concern/transaction?
3. **Set RPO and RTO:** individually per data class and failure scenario.
4. **Enumerate failure domains:** process, OS, disk, node, AZ, region, logic bugs, accidental deletes.
5. **Select local persistence:** MongoDB journal; Redis RDB/AOF; Cassandra commit log; Neo4j transaction log.
6. **Select replication/placement:** protect right fault domains and specify degraded-write behavior.
7. **Design backups/PITR:** independent copies, retention, archives, encryption keys, immutable versions, restore paths.
8. **Design multi-store recovery:** source of truth, outbox, projection replay, reconciliation, version watermarks.
9. **Test failures:** track ACKed operations externally, run tiered fault simulations, measure RPO/RTO.
10. **Monitor and tune:** watch backup age, fsync/replica lag, write-concern errors, restore drills, and cost.

### 19.1. Balancing Latency, Throughput, and Durability

Waiting for extra replicas, journals, or fsyncs typically raises latency or lowers throughput compared to weaker acknowledgments. Applying maximum strictness to **every** operation wastes resources; setting it too weak on payments invites severe risk.

Define **durability targets per data class**, weigh latency/availability/cost trade-offs, and benchmark on representative workloads—never conclude from single-threaded local benchmarks.

### 19.2. Do Not Mix Failures Handled by Failover with Those Needing Backups

Losing one node in a healthy cluster calls for failover, not a backup restore. Accidentally deleting all data demands PITR or independent snapshots. Replication without backups leaves logic errors exposed; nightly backups without replication fail availability targets on single-node outages.

## 20. Practical Exercise: Proving RPO/RTO Across Four Stores

**Context:** Java Order Service uses MongoDB for Order + Outbox; Redis caches Order View; Cassandra stores activity history; Neo4j stores customer–product relationships. Design durability for three data classes: (a) confirmed orders, (b) caches, (c) replayable projections.

### Part A — Requirements Table

Complete for each class:

| Field | Question to answer |
|---|---|
| Data owner | Which store is the source of truth? |
| Acknowledgment contract | When does the API report success? |
| Tolerable loss | Can ACKed data be lost, under which failure model? |
| RPO / RTO | What are the targets and how are they measured? |
| Failure domains | Process, node, AZ, region, logical delete? |
| Server durability | Journal, AOF/RDB, commit log, or transaction log? |
| Replication | Replica count, placement, ACK semantics |
| Backup strategy | Full/incremental/PITR, retention, offsite |
| Recovery verification | ID/version checks, checksums, consistency, restore duration |

### Part B — Java and Configuration

1. Build a MongoDB writer using appropriate write concern for Orders, committing Order + outbox event in one MongoDB transaction.
2. Build a Redis cache writer with published TTL; test restarting Redis under different persistence configs in an isolated test environment.
3. Build a Cassandra writer using <code>LOCAL_QUORUM</code> while documenting server `commitlog_sync` and replica placement; explain why CL does not set fsync.
4. Build a Neo4j writer via managed transactions; document cluster architecture, transaction logs, backups, and commit boundaries.
5. Use stable operation IDs / event IDs so client-ACKed operations can be reconciled post-failure.

### Part C — Fault Injection

- **Process crash:** kill process/database instance in test after receiving ACKs, restart, and reconcile.
- **Node loss:** drop a data-holding node, wait for failover, compare results and latency.
- **Persistence gap:** vary RDB/AOF or commit-log settings in a **test environment**, observe differences under failures; never touch production.
- **Replica/zone isolation:** isolate nodes/zones to check write availability and survival of ACKed writes.
- **Logical delete:** delete a test dataset, restore from published snapshot/PITR, verify integrity.
- **Projection rebuild:** wipe test caches and projections, replay from MongoDB/outbox, compare versions/IDs.
- **Backup unusable:** simulate missing backup file/decryption key, observe alerts and fallback backup usage.

### Part D — Report

| Criterion | Required evidence |
|---|---|
| Measured RPO | ACKed operation IDs vs. recovered IDs; last recoverable point |
| Measured RTO | Detection, recovery, smoke tests, and traffic resume timestamps |
| Durability config | Version-verified driver + server configs |
| Failure domains | Placement diagram, quorum/failover rules |
| Backups | Manifests, archive gaps, restore drills, decryption keys |
| Multi-store consistency | Outbox, replay, and projection reconciliation results |
| Lifecycle | TTL, retention, deletion policies, backup retention |
| Guarantee boundaries | Tested vs. untested failures and exceptions |

**Pass criteria:** prove via tests and metrics that write/backup policies align with chosen RPO/RTO in the modeled failures; distinguish durability from replication and backups; know when Redis/graphs/activity can rebuild; never advertise guarantees exceeding actual driver and infrastructure capabilities.

## 21. Self-Assessment Questions

1. Does a write ACKed by a single node guarantee surviving power loss on that node? What else must be checked?
2. Which questions separate RPO from RTO?
3. Why must RPO=0 always specify a failure model rather than implying zero loss under every situation?
4. What risks does MongoDB majority write concern solve, and where does it fail to replace backups?
5. Does setting <code>j: true</code> automatically replicate writes to another AZ?
6. Does MongoDB <code>wtimeout</code> prove the record was not applied?
7. Which distinct failure classes do Redis RDB snapshots, AOF, and replication protect against?
8. Why is <code>appendfsync everysec</code> not a strict "at most one second lost" guarantee?
9. How does Redis <code>WAIT</code> differ from waiting for replica fsync?
10. Why does Cassandra <code>LOCAL_QUORUM</code> not mean two replicas fsynced their commit logs?
11. What different needs do Cassandra logged batches, LWT, and `commitlog_sync` address?
12. Once a Neo4j transaction commits, why are backups and restore checks still necessary?
13. If three replicas sit in one AZ, does that prove AZ-loss survival?
14. Which mechanism restores data after a mistaken DELETE replicates to every node?
15. If MongoDB is truth and Redis is cache, must Redis RPO match MongoDB RPO?
16. Why can Cassandra/Neo4j projections recover via replay **only if** source events and checkpoints retain enough history?
17. Does restoring multiple datastores to the same UTC timestamp produce a business-consistent snapshot?
18. Why does killing a process fail to fully simulate storage power loss?
19. How do you verify operations that were ACKed yet missing from recovered data?
20. Why can backup retention conflict with personal data erasure requests?
21. Is a "last backup job successful" metric enough to prove actual RPO?
22. If RPO passes yet restoring the API takes three hours against a 30-minute RTO, did the system meet its recovery SLA?

**Conclusion:** aligning durability configurations with acceptable data loss starts with **which data must not be lost, which faults must be survived, when success is declared, and how far recovery reaches**. MongoDB write concern/journaling, Redis RDB/AOF, Cassandra consistency/commit logs, and Neo4j transaction logs/clusters solve distinct slices of the problem. Replication and transactions do not replace backups; backups do not replace failover; TTL does not replace business validity rules. A durability pledge is credible only with **proper settings, proper placement, verified restores, reconciled ACKed operations, and RPO/RTO measured against a concrete failure model**.
