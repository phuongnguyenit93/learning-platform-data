# Costs of Indexes, Replication, Consistency Levels, and Transactions

A **NoSQL database** can read very fast with a few indexes, survive node failures via replication, support stronger reads, or commit multiple documents in a transaction. However, those capabilities are **not free**. Every extra index increases what must be updated on writes; every replica consumes storage and sync traffic; tighter consistency forces requests to wait on more nodes or reject when quorum is lost; long transactions increase contention, resource hold times, and retry costs.

When load testing, the right question is not “how many features can we enable?” but:

> For a given workload and correctness contract, **which configuration meets SLOs at acceptable cost, fault tolerance, and operational complexity?**

This lesson belongs to **Performance and Benchmarking** in **NoSQL Databases**. We examine four cost groups—**indexes, replication, consistency levels, and transactions**—and especially their **combined interaction**. Examples use Java backends with MongoDB, Cassandra, DynamoDB, or Redis, measuring p95/p99, throughput, resources, conflicts, replication lag, and result correctness.

All numbers in this lesson are **design illustrations or hypothetical benchmark figures**, not fixed performance specifications of any vendor or version. To conclude about a real system, measure against its actual topology, driver, dataset, and access patterns.

## 1. What Does “Cost” Include?

Never reduce everything to average milliseconds. A configuration change impacts multiple dimensions:

| Cost Dimension | Measurement Example | Consequence |
|---|---|---|
| **Read latency** | p50, p95, p99 GET/query | Read user experience |
| **Write latency** | p95/p99 update, commit | Write user experience |
| **Throughput** | Ops/s within allowed error rate | Load serving capacity |
| **CPU** | Primary/replica CPU, compaction | Saturation |
| **Memory** | Index cache, buffers, heap, allocators | Headroom / OOM |
| **Storage** | Data, indexes, oplog/WAL, snapshots | Capacity and spend |
| **Disk I/O** | IOPS, throughput, queue depth | Read/write bottlenecks |
| **Network** | Cross-AZ/region bytes, RTT | Cost and latency |
| **Availability** | Time without quorum/leader | Availability SLO |
| **Freshness** | Replication lag, read staleness | Data quality |
| **Correctness** | Lost updates, overselling, anomalies | Business invariants |
| **Operational cost** | Backups, reindexing, repairs, migrations | Operational effort |
| **Monetary cost** | DB instances/RCU/WCU/bytes/egress | Budget |

An option that raises write latency by 20% while eliminating overselling is not a failure if preventing overselling is a mandatory business invariant.

## 2. Performance Always Travels with a Consistency Contract

Compare:

~~~text
Candidate A:
  read from any replica
  fast acknowledgment
  few transactions
  15 ms p99

Candidate B:
  read under stricter consistency contract
  wait for required acknowledgments
  transactions protecting multi-writes
  40 ms p99
~~~

You cannot conclude A is “better” from p99 alone. If A lets users see stale data or commit invalid states, the two configurations **do not solve the same problem**.

Write down upfront:

- How stale is data allowed to be?
- What replicas must acknowledge a write before success?
- Must an operation be atomic across one item or multiple items?
- Is read-your-writes required?
- Under a network partition, prefer waiting/rejecting or serving stale data?
- Which anomalies must be prevented: duplicates, lost updates, write skew, overselling?

**Benchmarks are fair only when competing configurations satisfy the same mandatory requirements.**

## 3. Four Feature Groups in One Diagram

~~~mermaid
flowchart TD
    Java["Java API / driver"] --> Query["Query planner / write coordinator"]
    Query --> Index["Index structures"]
    Query --> Tx["Transaction / concurrency control"]
    Tx --> Primary["Authoritative data state"]
    Primary --> Replica["Replication / log propagation"]
    Query --> Consistency["Read/write consistency policy"]
    Consistency --> Replica
    Index --> Storage["CPU / RAM / Disk IO"]
    Tx --> Storage
    Replica --> Network["Network / extra storage"]
    Consistency --> Latency["Wait / retries / unavailable"]
~~~

Components interact:

- A transaction updating three documents must maintain indexes on all three.
- Replication propagates those mutations or transaction-log records per protocol.
- A consistency level awaiting more replica replies increases wait time.
- A conflicted transaction generates extra read/write attempts.
- Index builds compete for I/O with replication and foreground queries.

Thus you cannot measure “index cost” in isolation, add “replication cost” mechanically, and predict every workload.

## 4. Establish a Baseline Before Optimizing

A system changing indexes or consistency needs a baseline:

~~~text
Workload:
  80% read point lookup
  10% filtered search
  10% conditional write

Data:
  10 million documents
  average document 2 KiB
  key cardinality and skew recorded

Topology:
  3 replicas, one region, AZ placement documented

Contract:
  writes meet configured durable acknowledgment
  business updates do not overwrite newer versions
  read freshness policy documented

Measurements:
  p50/p95/p99, throughput, errors, retry counts
  CPU, memory, disk IO, network, replication lag
~~~

If a baseline records only “QPS” without read/write mix and data distribution, you cannot isolate where bottlenecks originate.

## 5. Separate Achieved Throughput from Offered Load

**Offered load** is the request rate the client attempts to send. **Achieved throughput** is the rate of successful or completed operations per a defined outcome rule.

Example:

~~~text
Client offers 20,000 ops/s
Server completes 12,000 ops/s
3,000 ops/s timeout
5,000 ops/s queued or rejected
~~~

Never report “cluster achieved 20,000 ops/s” merely because the load tool issued 20,000 requests. Classify successes, business rejections, throttling, failed transactions, and timeouts separately.

High throughput achieved by ignoring errors or dropping requests is **not useful performance improvement**.

## 6. Little's Law Helps Interpret Load Metrics

In a relatively steady state:

\[
L \approx \lambda W
\]

Where:

- \(L\): number of operations currently in the system.
- \(\lambda\): operation completion rate.
- \(W\): average time an operation spends in the system.

For example, 2,000 requests/s with 50 ms average end-to-end time:

\[
L \approx 2000\times0.05=100
\]

Meaning roughly 100 in-flight requests on average within the measurement scope.

This is a **steady-state average relationship**; it does not replace p99 analysis and breaks when arrival/completion scopes mismatch or the system is under sustained overload.

## 7. Why p99 Matters More Than the Mean Under Replication

A write waiting on multiple nodes is exposed to the **straggler** among responding nodes. Even when each node is fast on average, a network pause, compaction, or GC elongates the latency tail.

For example, a write ACKs in 5 ms most of the time, yet 1% of requests take 200 ms due to a slow replica or retry. The mean looks fine while p99 breaches the SLO.

Never assume “replication factor 3 means 3x latency”. Cost depends on **ACK semantics, topology, required responders, network RTT, and contention**.

---

## 8. Indexes: Why Reads Speed Up While Writes Get Costlier

An index is an auxiliary structure enabling lookups by field or predicate without scanning the entire dataset.

MongoDB example:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1 }
);
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "t-17",
  status: "PENDING"
}).sort({ createdAt: -1 }).limit(20);
~~~

When access patterns match the index, the engine cuts documents read and sorted. However, every insert, delete, or change to indexed fields must update the corresponding index metadata.

## 9. What Costs Does an Index Incur?

| Cost Category | When It Occurs |
|---|---|
| Index entry storage | Per indexed key/document entry |
| Memory/cache footprint | Hot index pages retained in RAM |
| Write CPU | Key encoding/comparisons, structure maintenance |
| Write IO | Page updates, WAL/logs, LSM memtables/SSTables |
| Compaction/maintenance | Merges, splits, cleanup, vacuum, or rebalancing per engine |
| Replication traffic | Indexed data or mutation logs replayed per engine |
| Index creation/rebuild | Data scans, sort/merge, building index |
| Operational complexity | Monitoring, uniqueness, index migrations |
| Query planning | Choosing among candidate indexes |

**Not all of these costs scale linearly with index count.** Updating an unindexed field incurs different index maintenance than inserts, deletes, or mutating indexed keys.

## 10. Modeling Write Amplification

Suppose one logical write writes 2 KiB of business data, yet the database must:

~~~text
Append to transaction log
Update primary data structure
Update 3 secondary indexes
Replicate log / mutation
Flush and compact persisted structures
~~~

Define one practical storage metric:

\[
WA_{\text{storage}}=
\frac{\text{physical bytes written to storage}}
{\text{logical user-data bytes written}}
\]

And an operation-level form:

\[
WA_{\text{operation}}=
\frac{\text{internal write operations}}
{\text{business write requests}}
\]

The two definitions are **not equivalent**. Each engine measures differently; never assign a fixed constant like “every index adds exactly one disk write”.

## 11. Indexes Expand Storage Across Replicas

Suppose logical data is 100 GiB and secondary indexes are 30 GiB per replica. With replication factor 3, a very rough estimate:

\[
S_{\text{replicated}}\approx3\times(100+30)=390\text{ GiB}
\]

Excluding WAL/oplog, compaction headroom, filesystem overhead, snapshots, backups, and engine-specific buffers. This estimates **assuming each replica stores equivalent data and indexes**, not an exact bill for every engine.

Adding a new 10 GiB-per-replica index adds roughly 30 GiB across replicas before ancillary overhead.

## 12. Index Costs in Read-Heavy Workloads

If 95% of requests read by `tenantId,status,createdAt`, a matching compound index can slash latency dramatically. Extra RAM and write I/O pay off because they:

- Eliminate collection scans.
- Slash documents examined.
- Eliminate in-memory sorts / temporary spill.
- Reduce random disk reads.
- Raise read throughput on identical hardware.

What matters is the **fraction of queries benefiting** and reduction in origin work—not maximizing index count.

## 13. Index Costs in Write-Heavy Workloads

At 80% inserts/updates, a rarely queried index imposes pure waste:

~~~text
10,000 writes/s
  -> maintain primary data
  -> update secondary index A
  -> update secondary index B
  -> update secondary index C
  -> replicate and persist
~~~

Adding index D that only 0.01% of reads touch can cut write throughput, inflate disk usage, and shrink effective cache space.

Verify index usage, query plans, write p95/p99, and background compaction/maintenance before adding or dropping indexes.

## 14. “Rarely Used” Indexes Are Not Always Useless

A unique index may see few read queries yet enforce a **uniqueness invariant**:

~~~javascript
db.usernames.createIndex(
  { tenantId: 1, normalizedUsername: 1 },
  { unique: true }
);
~~~

Dropping it merely because its read usage counter is low allows duplicate usernames.

Similarly, TTL indexes or indexes serving incident/admin queries hold **functional value** beyond planner hit counts. Every index must justify itself under **performance, correctness, lifecycle, or operations**.

## 15. Compound Indexes and Field Ordering

Two indexes:

~~~javascript
{ tenantId: 1, status: 1, createdAt: -1 }
{ createdAt: -1, tenantId: 1, status: 1 }
~~~

perform very differently for queries filtering by `tenantId` and `status` and sorting by `createdAt`.

When designing compound indexes, weigh:

- Equality predicates.
- Range predicates.
- Sort order.
- Selectivity.
- Prefix usage.
- Index-covered projections.
- Multi-tenant access patterns.
- Actual query shapes.

Never create every field permutation to “guarantee an index match”. Every permutation costs storage and writes.

## 16. Covering Indexes: Avoid Document Fetches, Yet Indexes Can Bloat

A query needs only `tenantId,status,createdAt,orderId`. If an index holds every needed field per engine semantics, the query can skip fetching full documents.

Benefits:

- Fewer random data-page reads.
- Lower I/O and p95 for read-heavy endpoints.

Costs:

- Larger index entries.
- Hot RAM consumed.
- Any update to covered fields must update the index.
- Large fields rarely belong inside indexes.

Do not force “covered” queries by stuffing huge payloads into indexes without measuring memory, write throughput, and read latency.

## 17. High Cardinality, Low Cardinality, and Selectivity

An index on `status` with two values (`ACTIVE`/`INACTIVE`) helps little if queries match 70% of the dataset; combined with `tenantId` and sort order, it can be very effective.

Conversely, high-cardinality `orderId` excels for point lookups.

**Cardinality is not the sole criterion.** Inspect histograms/distributions, predicates, sizes, plans, caching, data skew, and actual filtered subsets.

## 18. Multikey, Inverted, and Vector Indexes Have Different Costs

Not every index has “one entry per document”.

- Array/multikey indexes emit multiple entries per document.
- Full-text inverted indexes build per-token posting lists.
- Geospatial indexes use spatial trees/grids.
- Vector ANN indexes involve graphs, quantization, training, and memory/recall trade-offs.
- TTL/expiration indexes drive background cleanup.
- Unique indexes perform constraint checks.

A document with thousands of tags incurs far heavier index maintenance than one with a scalar field. **Measure index entry counts/sizes** where exposed rather than extrapolating from document count.

## 19. Poor Index Selectivity Keeps Reads Slow

Example:

~~~text
Data: 20 million orders
Query: status IN ["PENDING", "APPROVED"]
Result: 15 million documents
~~~

An index on `status` cannot rescue a query that still must fetch massive numbers of documents. Fixes may need:

- Cursor pagination.
- Better predicates / tenant scoping.
- A read model tailored to the access pattern.
- Compound indexes matching sort + filter.
- Field projection.
- Eliminating unbounded scans.
- Asynchronous analytics paths.

**Having an index** does not guarantee a fast query.

## 20. Indexes and Hot Write Paths

A secondary index key with skewed distribution—such as all updates landing in one timestamp range or hot partition—causes contention.

Costs come not just from per-document updates, but also from:

- Continually mutating the same index pages.
- Storage compaction backlogs.
- Hot partitions in index-backed datastores.
- Lock/latch contention.
- Large index scans competing with write I/O.

When benchmarking, model the **true write-key distribution**. Uniform random keys hide production hot-key contention.

## 21. Index Builds Are a Separate Workload

Building an index on a large collection may require:

~~~text
Read existing dataset
Build/sort index entries
Write index pages/SSTables
Catch up concurrent writes
Update catalog metadata
~~~

Depending on engine, version, and deployment, builds may run online yet still spike resource/lock pressure. Always:

- Test on production-like staging data.
- Provision disk/temporary headroom.
- Throttle load and watch replication lag.
- Prepare rollback / drop-index paths.
- Measure p95/p99 *during* the build, not only afterward.
- Never assume all cluster members finish building simultaneously.

## 22. Dropping Indexes Also Carries Risk

Dropping an index improves write paths and saves storage, yet can flip read query plans into scans/sorts and spike tail latency. If the index enforces uniqueness or TTL, dropping it breaks correctness or lifecycle rules.

To test safely:

1. Inventory queries and index usage over a sufficient window.
2. Verify constraint/functional roles.
3. Predict fallback query plans.
4. Benchmark workload mixes before/after.
5. Canary where supported by the engine.
6. Monitor p99, CPU/I/O, and errors.
7. Keep a rebuild plan ready.

## 23. MongoDB: Using `explain` to Compare Indexes

Shell example:

~~~javascript
db.orders.find({
  tenantId: "t-17",
  status: "PENDING"
}).sort({ createdAt: -1 }).limit(20)
  .explain("executionStats");
~~~

Useful signals:

- Winning plan: index scan vs collection scan.
- `totalKeysExamined`.
- `totalDocsExamined`.
- `nReturned`.
- Execution time stats per API.
- Sort/fetch stages.
- Targeted shard count in sharded clusters.

Never take one warm-cache `executionTimeMillis` from `explain` as production p99. `explain` reveals the plan; **load tests** measure contention and tail latency.

## 24. Java and MongoDB Index Definitions

Java sync driver example:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import org.bson.Document;

public void ensureOrderReadIndex(
        MongoCollection<Document> orders) {

    orders.createIndex(
        new Document("tenantId", 1)
            .append("status", 1)
            .append("createdAt", -1)
    );
}
~~~

This illustrates the index-creation API—never call `createIndex` on every HTTP request. Manage schema/index migrations deliberately during deployments.

When calling `createIndex`, account for index options, collation, and shard keys for unique constraints. Updating code annotations alone without deploying migrations to production may leave expected indexes absent.

## 25. DynamoDB GSIs Carry Both Read and Write Costs

A DynamoDB Global Secondary Index (GSI) serves access patterns on keys different from the base table. Writes to the base table trigger asynchronous GSI updates, increasing:

- Index storage.
- Write capacity consumption.
- Propagation work and throttling risk.
- Billing costs under the chosen capacity mode.
- GSI eventual consistency lag.

GSI queries **do not support strongly consistent reads** like base tables in standard APIs. Never add GSIs just to query arbitrary fields; choose partition/sort keys around access patterns and maintenance costs.

## 26. Cassandra Indexes Differ from MongoDB Indexes

Cassandra and LSM wide-column stores follow a different query architecture. Secondary indexes, materialized views, search integrations, or SAI features vary by version and carry distinct performance, consistency, and maintenance semantics.

In Cassandra, table design starts from:

- Partition key.
- Clustering columns.
- Query predicates.
- Partition sizes and data locality.
- Replication topology.
- Write/read consistency.

Never copy “index every field” habits from MongoDB onto a Cassandra table expecting equivalent throughput.

## 27. Index Costs Occur Even on Failed Writes

An update may:

- Check constraints before writing.
- Touch structures/indexes.
- Hit conflicts or abort.
- Generate WAL/temporary work depending on engine.
- Retry.

As transaction conflicts rise, **index work repeats across attempts** even when business-level committed write QPS stays flat. Track `DB writes attempted` separately from `business writes committed`.

---

## 28. Replication: Goals and Trade-Offs

**Replication** maintains multiple copies of data or logs across nodes/regions for resilience and read serving. It provides:

- Node and disk failure tolerance.
- Failover to a new leader/primary.
- Multi-location read serving per consistency policy.
- Configurable acknowledgment and durability levels.

Costs typically include:

- Multiple copies of data and indexes.
- Mutation/log replication traffic.
- CPU for replaying, indexing, and compaction.
- Network round trips or ACK waits.
- Monitoring, repairs, rebalancing, and snapshots.
- Consistency and conflict management.

**Replication does not replace backups/PITR:** logical deletes or application corruption replicate cleanly to every replica.

## 29. Replication Factor and Storage Footprint

Let:

- \(D\): logical data + indexes on one replica in a simple model.
- \(RF\): number of replicas holding equivalent copies.

Rough estimate:

\[
S_{\text{cluster}}\approx RF\times D
\]

If each replica uses 130 GiB and RF=3:

\[
S_{\text{cluster}}\approx390\text{ GiB}
\]

Excluding logs, compaction space, snapshots, backups, metadata, headroom, and sharding/RF layout details.

In sharded clusters, **each node** does not necessarily hold the full dataset; RF typically applies **per shard/partition**. Never confuse `3 nodes` with `RF=3` in every topology.

## 30. Replication Network Amplification

Suppose a source receives 1,000 logical updates/s, each carrying 2 KiB of business payload:

\[
B_{\text{logical}}=1000\times2\text{ KiB/s}\approx1.95\text{ MiB/s}
\]

If propagated to two additional replicas, minimum replication payload is roughly double that payload under simple assumptions—before headers, logs, batching, compression, retries, or engine encoding.

Never say “RF=3 always costs 3x network bytes”. In leader-follower replication, the primary sends to two followers; in gossip/anti-entropy systems, paths differ. **Measure actual inter-node traffic.**

## 31. Synchronous vs Asynchronous Replication

Two distinct concepts often conflated:

- **Synchronous acknowledgment path:** request success waits for multiple replicas or a commit quorum.
- **Asynchronous propagation:** leader responds before followers finish applying.

Both can coexist in one system depending on ACK policies, write concerns, and background replication. A fast leader ACK **does not prove** every replica is durable yet.

## 32. Quorums in an Idealized Model

With \(N\) replicas, if writes require \(W\) replicas and reads query \(R\) replicas, the condition:

\[
R+W>N
\]

ensures read and write sets **overlap by at least one replica** in an idealized model.

For example, \(N=3, W=2, R=2\):

\[
2+2>3
\]

However, this is **only an intersection condition**, not proof that any real engine is linearizable: linearizability also depends on version ordering, conflict resolution, read repair, failure models, coordinator protocols, stale replicas, hinted handoff, and engine-specific semantics.

Never apply this formula mechanically to MongoDB read/write concerns, DynamoDB, Redis, or all Cassandra modes and declare strong consistency.

## 33. RF Alone Does Not Reveal Acknowledgment Policy

Two RF=3 clusters can behave very differently:

~~~text
Cluster A:
  RF=3
  write ACK from local/leader only

Cluster B:
  RF=3
  write ACK after an eligible quorum
~~~

Base storage looks similar, yet:

- Write ACK latency differs.
- Behavior during replica loss differs.
- Risk of losing acknowledged writes on failover differs.
- Availability when eligible replicas drop differs.

Benchmarks must document **both RF and consistency/ACK policies**.

## 34. Replication Lag Is the Cost of Asynchrony

A follower can fall behind the source:

~~~text
Primary committed version=1000
Secondary applied version=995
Lag=5 versions, or measured in time/bytes where supported
~~~

High lag stems from:

- Network congestion.
- Disk/CPU bottlenecks on followers.
- Large writes or transactions.
- Compaction or index builds.
- Snapshots / initial sync.
- Throttling / load imbalance.
- WAN latency or partitions.

Do not measure only primary write p99. If the app reads from followers, **freshness** is a critical output metric.

## 35. Time-Based Lag vs Operation-Count Lag

Two ways to measure:

- `appliedThroughVersion` or log-position delta.
- `timeSinceSourceCommit` or replay delay.

When write traffic pauses, “5 events behind” could be minutes old; during a traffic surge, 1,000 events behind could be only seconds old. Time-based lag also faces clock skew and source/target timestamp semantics.

Know **what has actually been applied** on each node rather than mixing incompatible lag numbers.

## 36. Multi-Region Replication

Cross-region replication adds:

- WAN RTT.
- Bandwidth/egress charges.
- Data residency constraints.
- Region-outage behavior.
- Concurrent write conflicts.
- Read locality vs staleness.
- CDC backlogs and retention risk.

A “local reads, primary-region writes” layout speeds up reads while raising write latency and complicating read-your-writes.

**Reading from the nearest region does not provide causal consistency automatically**; it requires session/version tracking or explicit mechanisms.

## 37. Availability Is Shaped by Quorums

If an operation requires quorum ACKs and a network partition leaves too few eligible replicas, the system rejects or times out even while surviving nodes run.

In many use cases that is the right choice to avoid diverging writes. Never “improve availability” by silently weakening consistency when business invariants forbid it.

Measure:

- Success rate under failure scenarios.
- Failover duration.
- Operation latency during elections.
- Unknown commit outcomes.
- Data staleness/loss exposure.
- Quorum recovery time.

## 38. A Secondary Is Not a Free Copy

In a MongoDB replica set, the primary serves writes while secondaries replay the oplog. Yet secondaries still consume:

- Data and index storage.
- CPU to apply writes.
- Disk flushes and maintenance.
- Replication buffers and network.
- Snapshot/backup overhead.
- Monitoring and connection handling.

Adding a secondary can scale reads **if read preferences/consistency permit**, yet does not scale primary write capacity linearly with node count.

## 39. How Do Replication and Indexes Interact?

A write mutating indexed fields causes:

~~~text
Primary:
  update data + indexes
  append change/log

Replica:
  receive relevant log/mutation
  apply data changes
  maintain equivalent index structures
~~~

Depending on the engine, replication ships logical operations/log entries rather than raw index pages. Index write amplification on each replica does not automatically inflate replication wire bytes by the exact index entry count.

When benchmarking index costs on replicated clusters, measure **primary write work** and **secondary apply/lag** separately.

## 40. Replication Does Not Eliminate Hot Partitions

If 90% of writes target one logical key or partition, RF=3 does not turn those updates into three independent writable owners.

Writes still obey concurrency/ordering protocols, causing:

- Hot leader/coordinator.
- CAS conflicts.
- Serialization bottlenecks.
- Compaction pressure.
- Replica catch-up lag.

Fixes require aggregate redesign, shard-key tuning, batching, or domain command queues—not simply raising RF.

---

## 41. Consistency Levels Define When Data Can Be Read/Written

Choices may prioritize:

- Fast reads from any replica.
- Reads likely to see recent commits.
- Session-scoped causal ordering.
- Consistent snapshot reads.
- Quorum or leader reads.
- Bounded-staleness reads.
- Rejecting operations when guarantees cannot be met.

You cannot impose one universal ordering like “eventual < quorum < linearizable” across all APIs and engines ignoring implementation details. **Identical names do not always mean identical guarantees.**

## 42. Read Latency by Replica Wait Count

In an idealized model:

~~~text
Read from 1 healthy local replica:
    one path

Read requiring 2 confirmations:
    coordinator contacts replicas,
    waits for required results,
    resolves versions as protocol defines
~~~

Wait times can grow due to network/stragglers, though parallelism, read repair, or caching can shift outcomes. Never hard-code rules like “QUORUM reads are always twice as slow as ONE reads”.

Benchmarks must measure **latency distributions and error rates** under both healthy and degraded topologies.

## 43. What Do Eventual Reads Trade Away?

Reading from a lagging replica or local projection brings:

**Potential benefits:**

- Lower latency and WAN traffic.
- More nodes serving reads.
- Higher availability during regional isolation.
- Offloaded leader CPU.

**Limitations:**

- Reading stale states.
- Violating read-your-writes.
- Possible non-monotonic reads (time moving backward) without session guarantees.
- Wrong business decisions if stale caches/followers act as authority.

Eventual reads fit many discovery views, never as the sole check protecting quotas or money transfers.

## 44. Strong Reads Alone Do Not Make Follow-Up Writes Safe

A stronger read guarantees seeing recent state per contract, yet if the app follows up with an unconditional write, state can change in between:

~~~text
Read available=1
Another request reserves 1
Write available=0 based on old read
~~~

Preventing lost updates and overselling requires **atomic conditional writes or transactions**, not stronger reads alone.

**Read freshness and update atomicity are two independent axes.**

## 45. Causal / Session Consistency for Read-Your-Writes

When a user updates a profile and immediately reads it back, the system may need:

- Session tokens/versions.
- Primary/local-writer read routing.
- Causal sessions with matching read/write concerns.
- Waiting for projections to reach the source version.
- Returning the write payload directly.

Causal consistency requires tracking metadata and constraining routing or waiting. Costs include **routing constraints, wait delays, and fewer eligible read nodes**, preventing users from seeing their own updates disappear temporarily.

## 46. MongoDB: Three Settings Never to Confuse

| Setting | Answers |
|---|---|
| `readPreference` | Which server role does the driver read from? |
| `readConcern` | With what isolation/visibility semantics is data read? |
| `writeConcern` | When and on how many nodes is a write acknowledged? |

For instance, `readPreference=secondary` does not guarantee read-your-writes; `writeConcern=majority` does not make queries lacking proper read concern linearizable; `readConcern=snapshot` applies only within supported scopes.

Exact behavior depends on MongoDB server/driver version and topology; never extrapolate all consistency guarantees from a single option.

## 47. Java MongoDB: Configuring Read/Write Concerns

Java Sync Driver example:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

public final class OrderReads {
    private final MongoCollection<Document> orders;

    public OrderReads(MongoClient client) {
        this.orders = client.getDatabase("shop")
            .getCollection("orders")
            .withReadPreference(ReadPreference.primary())
            .withReadConcern(ReadConcern.MAJORITY)
            .withWriteConcern(WriteConcern.MAJORITY);
    }

    public Document get(String id) {
        return orders.find(new Document("_id", id)).first();
    }
}
~~~

This illustrates API configuration rather than claiming `MAJORITY` satisfies every linearizable requirement. Configure policies per use case/operation; measure p99 and verify read-your-writes/visibility during failover scenarios.

## 48. MongoDB: Majority Does Not Always Mean Linearizable Reads

Separate these concepts:

- Majority acknowledgment protects durability/rollback bounds per contract.
- Majority read concern carries specific visibility semantics.
- Linearizable read concern (under supported conditions) has distinct requirements and costs.
- Snapshot reads serve a consistent read set within scope.
- Read preference and causal sessions also affect routing.

Never read from a secondary with majority read concern and assume real-time linearizability after concurrent writes.

## 49. Cassandra: LOCAL_ONE vs LOCAL_QUORUM

In a multi-datacenter Cassandra cluster, `LOCAL_ONE` and `LOCAL_QUORUM` offer different trade-offs:

- `LOCAL_ONE` waits on one eligible replica in the local DC.
- `LOCAL_QUORUM` requires a local-DC quorum per replication strategy.
- Stricter levels increase latency and lower availability during failures.
- Read repair, anti-entropy repair, and conflict resolution still matter.

Never assume from `R+W>RF` that every Cassandra setup linearizes every operation. Cassandra uses last-write-wins/timestamp conflict semantics with distinct caveats.

## 50. Java Cassandra: Per-Statement Consistency

Java Driver 4.x-style example:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public final class ProductQuery {
    private final CqlSession session;
    private final PreparedStatement select;

    public ProductQuery(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT name, status FROM product_by_tenant "
          + "WHERE tenant_id=? AND product_id=?"
        );
    }

    public void query(String tenantId, String productId) {
        BoundStatement statement = select.bind(tenantId, productId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }
}
~~~

This demonstrates the consistency-level API only; the table needs a matching partition key and local DC topology. Measure coordinator/replica latencies, timeouts, consistency errors, and stale reads across failure scenarios.

## 51. DynamoDB: Strong vs Eventually Consistent Reads

Where supported by the API, DynamoDB offers `ConsistentRead=true` on base tables and LSIs; GSIs do not support strong reads that way.

The choice affects:

- Read capacity consumed.
- Query latency.
- Visibility of recent updates.
- Billing / throttling behavior.
- Region-specific read paths.

Never rely on an eventually consistent GSI read as the sole check before mutating a critical invariant; use conditional writes or transactions on authoritative items.

## 52. Java AWS SDK v2: Consistent Read

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import java.util.Map;

public void readStronglyWhenSupported(DynamoDbClient client) {
    GetItemRequest request = GetItemRequest.builder()
        .tableName("Inventory")
        .key(Map.of(
            "pk", AttributeValue.fromS("SKU#A"),
            "sk", AttributeValue.fromS("STATE")
        ))
        .consistentRead(true)
        .build();

    client.getItem(request);
}
~~~

This example assumes a composite primary key on the table. Never copy `consistentRead(true)` blindly to a GSI or cross-region replica expecting API support.

## 53. Redis: Atomic Primary Execution Does Not Equal Strong Durability

Redis executes commands and Lua scripts atomically on the primary, yet:

- Replication to replicas is typically asynchronous in part.
- AOF/RDB persistence trades off durability against I/O.
- Failover can lose acknowledged writes depending on timing/config.
- Commands like `WAIT` wait for replica acknowledgments yet **do not turn Redis into a consensus DB linearizing all transactions**.

Using Redis as a cache vs as a source ledger entails vastly different requirements. Never treat Redis hit ratio or RTT as proof of business-state safety.

## 54. Consistency Changes Read Routing

When reads can hit any local replica, the driver has more candidates. When reads require the leader/primary, candidates shrink.

Potential impacts:

- Higher leader CPU.
- WAN reads when the primary sits in another region.
- Reduced read load balancing.
- Tail spikes during leader elections.
- Lower read availability when the leader is unreachable.

Measure per-node/per-region distributions and **network hop counts**, not only endpoint-level p99.

## 55. Strong Consistency Does Not Replace Authorization

Even a linearizable read leaks another tenant's data if the application filters wrongly. Even a serializable transaction executes wrong business actions if authorization checks fail.

Performance benchmarks need correctness assertions alongside latency metrics. Never “optimize” by stripping tenant checks, unique constraints, or audit safeguards.

---

## 56. Transactions: What Is the Price of Atomicity and Isolation?

A multi-document transaction may require:

- Starting a session/transaction context.
- Capturing or maintaining snapshot/MVCC state.
- Reading dependencies under isolation rules.
- Holding locks/intents or validating versions.
- Managing undo/redo/log records.
- Detecting conflicts/deadlocks.
- Running a commit protocol / coordination.
- Replicating commit records.
- Retrying entire attempts on aborts.
- Cleaning up resources post-commit/abort.

Exact steps depend on the engine. Never assume every NoSQL transaction uses two-phase commit or locks whole documents identically.

## 57. Single-Document Operations Avoid Heavy Transaction Overhead

If the invariant is simply:

~~~text
available >= quantity
available := available - quantity
~~~

and the data lives in one document/item, an atomic conditional update is far simpler than opening a multi-document transaction.

MongoDB:

~~~javascript
db.inventory.updateOne(
  {
    _id: "tenant-17#sku-A",
    available: { $gte: 2 }
  },
  {
    $inc: { available: -2 }
  }
);
~~~

When the filter matches zero documents, that means `SOLD_OUT` or missing entity—not a transient error to retry endlessly.

## 58. Optimistic Concurrency Pays Re-Read and Retry Costs

A document:

~~~json
{
  "_id": "order-100",
  "status": "PENDING",
  "version": 7
}
~~~

An update filters on `version: 7` and increments to `8`. If another writer changed state first, the update matches nothing. Correctness holds, yet the failed attempt already spent:

- Prior read.
- Network request.
- Version/condition check.
- Any transaction setup.
- Retry backoff.
- Re-reading dependencies.

As hot-key contention climbs, successful business throughput can drop even as total DB requests surge.

## 59. Retry Amplification

Let:

- \(A\): total attempts.
- \(C\): committed business operations.
- \(Q\): total query/read-write requests.

Measure:

\[
\text{AttemptsPerCommit}=\frac{A}{C}
\]

\[
\text{DBRequestsPerCommit}=\frac{Q}{C}
\]

If 10,000 successful business operations take 15,000 attempts, the system averages 1.5 attempts/success. If each attempt reads three documents and writes two, DB load far exceeds business QPS shown on dashboards.

Report **rejected/failed business requests** too rather than dropping them from denominators to polish metrics.

## 60. Conflict Probability Scales with Transaction Duration

Qualitatively:

~~~text
Transaction A:
  read inventory
  call payment gateway (200ms)
  write order
  commit
~~~

Holding state/snapshots open longer increases the odds another writer mutates overlapping data. Calling a payment gateway inside a transaction is doubly dangerous because transaction retries can duplicate external side effects.

Better:

~~~text
Short DB transaction:
  validate state
  reserve inventory
  insert Order + Outbox
  commit

External workflow:
  process payment idempotently
  reconcile outcome
~~~

**Never place external network I/O inside a retryable transaction callback** without strict anti-duplication design.

## 61. Snapshot Isolation Is Not Automatically Serializable

Classic two-doctors example:

~~~text
A.onCall=true
B.onCall=true

T1 reads A and B; writes A=false
T2 reads A and B; writes B=false
~~~

Under snapshot isolation without overlapping write-conflict or predicate protection, both can commit, leaving zero doctors on call.

Therefore:

- **“Using a transaction”** does not automatically prove an invariant holds.
- Verify exact isolation semantics.
- Route the invariant through a shared owner/counter document updated conditionally.
- Or use serializable protection where supported by the engine.
- Test real concurrent write skew.

A fast transaction benchmark that violates invariants is **invalid**.

## 62. Phantoms in Bookings

Rule: forbid two overlapping bookings for the same room.

~~~text
T1 queries overlapping bookings -> none
T2 queries overlapping bookings -> none
T1 inserts booking A
T2 inserts booking B
~~~

If the two transactions trigger no write conflict or constraint and isolation lacks predicate locking, both succeed.

Design options:

- Unique occupancy slot keys.
- Shared owner/serializing record.
- Conditional reservations.
- Transactions with true predicate-protecting isolation.
- Domain conflict checks with versioning/fencing.

Never assume a `SELECT` inside a transaction suffices if the engine allows write skew.

## 63. Multi-Document Transactions Differ from Multi-Shard Transactions

A transaction confined to one shard/partition group behaves differently from one spanning multiple shards/nodes.

Cross-shard transactions often require extra coordination, logs, commit protocols, and network hops. Engines lacking arbitrary distributed transactions may require sagas.

Variables to measure:

- Document/item counts.
- Shard/partition counts.
- Read/write counts.
- Query selectivity.
- Transaction duration.
- Commit acknowledgment policy.
- Retry/conflict rates.
- Distributed coordinator round trips.

Never extrapolate a single-document update benchmark to predict an order creation spanning three shards.

## 64. Two-Phase Commit Is One Model, Not a Universal Formula

Some distributed transactions use variants of two-phase commit:

~~~text
Coordinator:
  Prepare participating shards
  Collect votes
  Decide commit/abort
  Persist and propagate decision
~~~

Costs include extra network round trips, coordinator state, and recovery work.

However:

- Not every engine or transaction uses 2PC.
- Systems may use Paxos/consensus or other protocols.
- Single-shard transactions differ from cross-shard transactions.
- Commit time does not scale by one fixed constant across workloads.

Inspect your **actual engine and version architecture** before attributing tail latency to 2PC.

## 65. Isolation Level and Contention Trade-Offs

In certain workloads:

- Stricter isolation eliminates critical anomalies.
- Yet it introduces validation failures, serialization retries, or waits.
- Long transaction scopes degrade tail latency.
- Fewer concurrent commits succeed on hot aggregates.

Never weaken isolation if it is the sole mechanism protecting an invariant. Instead, **redesign the data model** so an atomic single-document operation preserves the invariant without broad transactions.

## 66. MongoDB Java: Transaction Callback

MongoDB Java Sync Driver context illustration:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public String reserveAndCreate(
        MongoClient client,
        MongoCollection<Document> stock,
        MongoCollection<Document> orders,
        String sku,
        String orderId) {

    TransactionOptions options = TransactionOptions.builder()
        .readConcern(ReadConcern.SNAPSHOT)
        .readPreference(ReadPreference.primary())
        .writeConcern(WriteConcern.MAJORITY)
        .build();

    try (ClientSession session = client.startSession()) {
        return session.withTransaction(() -> {
            var r = stock.updateOne(
                session,
                and(eq("_id", sku), gte("available", 1)),
                inc("available", -1)
            );

            if (r.getMatchedCount() != 1) {
                throw new IllegalStateException("SOLD_OUT");
            }

            orders.insertOne(session, new Document()
                .append("_id", orderId)
                .append("sku", sku));

            return orderId;
        }, options);
    }
}
~~~

This is **not production checkout code**: it omits idempotency, business error mapping, outbox, versioned pricing, concurrent duplicate handling, driver exception classification, and deadlines. Ensure your MongoDB deployment and driver support transactions and handle errors properly.

When benchmarking, compare:

- Single-document conditional update.
- Two-document transaction.
- Cross-shard transaction where supported.
- Contention rates on the same key.
- p95/p99 and transaction abort/retry counts.

## 67. DynamoDB `TransactWriteItems` Has Distinct Costs

DynamoDB transactional APIs deliver atomicity within API bounds, yet carry:

- Distinct request/billing semantics vs non-transactional writes.
- Validation and condition checks.
- Item/action size and count limits.
- Transaction conflicts/cancellations.
- Retry/idempotency token semantics.
- Capacity/throttling behaviors.
- Region/account scoping.

Never claim “transactions double latency” without measuring; likewise, never assume multi-item transactions span Global Tables regions or external services with identical guarantees.

## 68. Cassandra LWT: Coordination Overhead

Cassandra Lightweight Transactions (LWT) use Paxos-style coordination for conditional mutations within supported scopes, requiring extra replica exchanges compared to regular writes.

Example:

~~~sql
UPDATE inventory
SET available = ?, version = ?
WHERE tenant_id = ?
  AND sku = ?
IF version = ?;
~~~

LWT prevents lost updates, yet inflates p95/p99 under contention or high network RTT. Never apply LWT to every write unless invariants truly need conditional semantics.

Also, **one LWT does not turn a multi-partition workflow into an arbitrary serializable transaction**.

## 69. Redis `MULTI` and Lua Do Not Equal ACID Transactions

Redis executes Lua scripts atomically on the server and supports `MULTI/EXEC/WATCH` with specific semantics. However:

- `MULTI` has no SQL-style rollback for runtime command errors.
- Atomic execution differs from durable commit across failovers.
- Redis Cluster restricts multi-key operations by hash slot.
- `WATCH` conflicts force client retries and re-reads.
- Long scripts block the event loop and spike latency for every client.

Low p50 on a Redis script benchmark does not prove ledger-grade durability or isolation.

## 70. Distinguish Commit Retries from Transaction-Body Retries

When a transaction aborts on a conflict, the driver/app must **open a new attempt and re-read state**.

When a commit response is lost, the transaction **may already have committed**. Blindly replaying the body risks creating duplicate orders or external side effects.

Ensure:

- Clear driver retry contracts.
- Stable operation/idempotency IDs.
- Unknown-commit handling.
- Outcome reconciliation.
- Separate transaction-retry metrics and commit-retry metrics.

In benchmarks, count **verified final commits**, never assuming every timeout rolled back.

## 71. Transactions with Secondary Indexes: Compounding Effects

Suppose a transaction inserts three documents across collections with four secondary indexes each.

Compared to one single-document conditional update, it may:

- Generate many index entries.
- Write more log records.
- Touch multiple shards.
- Require extra replication acknowledgments.
- Hold snapshots longer.
- Introduce more conflict points.
- Retry the entire bundle if one write fails.

Effects **turn non-linear** near capacity/I/O saturation. Never multiply “3 docs × 4 indexes = 12x slower” to forecast response latency.

---

## 72. Combined Interactions: A Decision Table

| Change | Read Path | Write Path | Resources / Correctness |
|---|---|---|---|
| Add useful secondary index | Often faster | Higher maintenance | More storage/RAM |
| Add unused index | Minimal gain | Often slower | Waste / compaction |
| Increase RF | Possible extra read replicas | More replication work | Durability/availability per policy |
| Wait for more write ACKs | Unchanged directly | Higher ACK latency | Stricter durability/consistency |
| Stricter read consistency | Longer wait / fewer candidates | Unchanged directly | Better freshness/correctness in scope |
| Use conditional write | Prevents lost updates | Condition check/conflicts | Protects business invariant |
| Add multi-item transaction | Coherent snapshot possible | More coordination/retries | Atomic multi-write |
| Shrink transaction scope | Smaller snapshots/locks | Fewer conflicts | Must preserve invariants |
| Route reads to cache/projection | Often faster reads | Invalidation/indexing overhead | Freshness must be governed |

This table shows **directional tendencies**, not rigid performance laws.

## 73. Scenario: Adding Indexes Then Raising RF

A system starts with 1 primary + 2 replicas and one simple index. The team adds three indexes for dashboards.

Observed effects:

~~~text
Primary write CPU increases
Secondary apply workload increases
Replication lag increases under peak writes
Write p99 rises
Dashboard queries become faster
~~~

Benchmarking only dashboard queries post-index misses costs on the write pipeline and followers.

Measure simultaneously:

- Indexed query p99.
- Write throughput and p99.
- Index size per replica.
- Replication lag.
- Disk/CPU utilization.
- Queue depth and repair/compaction.

## 74. Scenario: Raising Consistency Amid Heavy Indexing

A query shifts to reading from multiple replicas or the leader under a stricter guarantee. If replicas are busy building indexes, tail latency gets pinned by the slowest node.

Do not diagnose from the read-concern change alone; observe:

- Selected server/replica latency.
- Index/cache warmness per node.
- Compaction/index-build progress.
- Cross-AZ RTT.
- Failovers/retries.
- Eligible server count under policy.

**Consistency and maintenance workloads routinely collide at p99**, where averages mask stragglers.

## 75. Scenario: Transactions on a Hot Key

An app receives 10,000 requests/s updating one inventory aggregate. Each transaction reads stock, price, and coupon, then writes Order and Inventory.

When stock is a hot key:

- Attempts contend heavily.
- Write conflicts and serialization aborts surge.
- Every retry re-reads multiple dependencies.
- Secondary index/update costs repeat.
- Tail latency and CPU spike.
- Retry storms can erupt.

The fix is not necessarily adding CPU. Consider:

- Single-document atomic conditional decrement.
- Splitting reservations from non-atomic steps.
- Per-aggregate/key queuing.
- Capping concurrent writers.
- Sharded counters if the domain accepts those consistency semantics.
- Bounded retries/backoff and admission control.

## 76. Scenario: Lowering Consistency to Boost Throughput

An experiment relaxes reads to any follower and gains 40% higher throughput.

Before deploying, ask:

- How stale can reads get?
- Is read-your-writes required?
- Can any user session see state move backward?
- Do write paths depend on conditional invariants?
- During failover or high lag, how old is data?
- Are tenant, security, or financial operations affected?

For discovery search with clear staleness tolerance, it may be great. For checking coupon redemption before spend, it is likely an **unacceptable trade-off**.

## 77. A Composite Cost Model

Qualitatively:

\[
C_{\text{total}}=
C_{\text{index}}+
C_{\text{replication}}+
C_{\text{consistency-wait}}+
C_{\text{transaction}}+
C_{\text{retry}}+
C_{\text{operations}}
\]

This is a **cost breakdown**, not a formula summing independent latencies or dollars. Components share CPU/I/O and overlap; steps can run in parallel or trigger non-linear queueing.

Near saturation, adding just 10% offered load can multiply p99 severalfold due to queueing.

## 78. Amdahl's Law and the Limit of Optimizing One Stage

If a request spends 20% of its time in index scans, speeding up scans infinitely cannot cut total time by more than that 20% while everything else stays fixed.

\[
Speedup = \frac{1}{(1-f)+f/s}
\]

With \(f=0.2\), \(s\to\infty\):

\[
Speedup_{\max}=\frac{1}{0.8}=1.25
\]

Speeding up an index 10x will not speed up system throughput 10x when replication, transaction coordination, or application serialization is the true bottleneck.

## 79. Capacity Planning Cannot Rely on Single-Operation Benchmarks

A database might reach 50,000 warm-cache simple GET/s yet sustain only 5,000 mixed ops/s when 20% are large writes with indexes and transactions.

Capacity planning must incorporate:

- Weighted operation mix.
- Item/document sizes.
- Index counts/sizes.
- RF and network zones.
- Consistency/ACK policies.
- Transaction size and lifetime.
- Hot-key distributions.
- Background compaction/repairs.
- Failover headroom.
- Peak burst durations.
- p95/p99 SLOs and error budgets.

Never size an entire system from one simple GET benchmark score.

---

## 80. Controlled Benchmarking Methodology

When comparing configurations, vary **one primary factor per run** where feasible while verifying correctness:

~~~text
Baseline:
  indexes I0
  RF=3
  read/write consistency C0
  no multi-document transaction for point-update

Variant A:
  add candidate index I1

Variant B:
  same indexes, modify consistency policy

Variant C:
  same indexes/consistency, use transaction

Variant D:
  interaction combination
~~~

Some factors cannot be isolated completely—changing RF may alter topology/rebalancing—so document every difference explicitly.

## 81. Benchmark Matrix

A usable matrix:

| ID | Indexes | RF | Read Policy | Write Policy | Operation |
|---|---|---:|---|---|---|
| A | Primary only | 3 | Eligible local/default | Default ACK | Point read/write |
| B | + targeted index | 3 | Same as A | Same as A | Filtered read/write |
| C | Same as B | 3 | Stronger eligible read | Same as A | Point/read mix |
| D | Same as B | 3 | Same as B | Stronger ACK | Write |
| E | Same as B | 3 | Same as B | Same as D | Multi-document tx |
| F | Same as B | 3 | Same as B | Same as D | Hot-key tx |

This is a **conceptual matrix**; not every engine supports every combination. Never write vague labels like “stronger” in final reports: record **exact API option names, versions, and real semantics**.

## 82. Record Full Experimental Conditions

Every benchmark run needs:

~~~yaml
benchmarkRun:
  engine: MongoDB
  serverVersion: recorded
  javaDriverVersion: recorded
  topology: recorded
  storageClass: recorded
  regionZones: recorded
  replicaCount: 3
  indexDefinitions: recorded
  readPreference: recorded
  readConcern: recorded
  writeConcern: recorded
  transactionMode: recorded
  dataCount: 10000000
  avgDocumentBytes: 2048
  keyDistribution: zipfLike
  readWriteMix: "80/20"
  clientConcurrency: recorded
  offeredLoad: recorded
  warmupDuration: recorded
  steadyMeasurementDuration: recorded
  errorPolicy: recorded
~~~

This is an illustrative benchmark-documentation schema aimed at **reproducibility**, not merely saving one p99 chart screenshot.

## 83. Accurate Data Is Required to Measure Indexes Fairly

Test datasets must mirror production in:

- Document sizes and field entropy.
- Cardinality and skew.
- Array lengths / multikey entries.
- Index selectivity.
- Active vs archived data.
- Tenant size distributions.
- Shard/partition key distributions.
- Update-in-place vs insert/delete mix.
- TTL expiry rates.
- Query result sizes.
- Compression ratios.

Uniformly random keys give misleading index selectivity; tiny datasets fitting in RAM hide disk I/O and compaction costs.

## 84. Warm-Up, Steady State, and Maintenance Phases

Separate stages:

1. **Cold start:** unwarmed driver pools, caches, and OS page caches.
2. **Warm-up:** long enough for JIT, pools, caches, and compaction to settle.
3. **Steady state:** measure latency/throughput without growing backlogs.
4. **Burst:** measure spike response.
5. **Index build / repair:** measure background interference.
6. **Node failure / election:** measure degraded behavior.
7. **Recovery / catch-up:** measure replica recovery and lag drain.
8. **Long soak:** uncover memory leaks, compaction debt, and storage growth.

Never treat a few minutes of steady-state numbers as proof of sustained capacity if replication queues keep climbing.

## 85. Open-Loop vs Closed-Loop Load Generation

**Closed-loop** clients wait for responses before sending the next request. When the server slows down, offered load automatically drops, making results look “okay”.

**Open-loop** holds arrival rate independent of latency, exposing saturation and queue buildup—requiring tight client capacity and backlog guardrails.

If load tools suffer **coordinated omission**, requests that would have arrived during server pauses go unrecorded as real latency. Choose load/measurement methods matching real arrival semantics and verify generator capacity.

## 86. Warm Caches Can Hide Index Costs

When 100% of index pages and documents sit in RAM, queries run far faster than cold or RAM-exceeding production states.

Measure across:

- Warm hot cache.
- Working set larger than RAM.
- Cold start after node restart.
- Index page faults / cache misses.
- Disk queues.
- Compaction / index builds.

Both conditions matter; never present only the rosier run.

## 87. Measuring p95/p99: Never Average Percentiles

If three Java API pods export separate p99s, **never average those three p99s** and call it service-wide p99.

Merge request-level observations or compatible histograms before computing aggregate quantiles. Also inspect per-pod/zone p99 to spot hot instances.

PromQL example with a classic histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(db_operation_duration_seconds_bucket{
      operation="checkout"
    }[5m])
  )
)
~~~

Metric names/labels are illustrative. Buckets, sampling, throughput, and intervals must suit meaningful quantile estimation.

## 88. Do Not Measure Only Completed Successes

A trial yields:

~~~text
Offered requests: 100,000
Succeeded: 70,000
Timed out: 20,000
Rejected: 10,000
Success p99: 80ms
~~~

Measuring only the 70,000 successes makes p99=80ms look great because 20,000 slow requests **were dropped from the percentile**.

Report:

- Offered RPS.
- Success RPS.
- Business rejection rate.
- Timeout / transport error rate.
- p99 across requests with defined outcomes.
- Deadline violations.
- Queue depth and in-flight count.
- Client-observed latency.

Never “optimize” a config by causing more timeouts and reporting success-only p99.

## 89. Saturation and Queueing

When CPU, disk, or connection pools near limits, a small load bump causes:

- Queue waits to climb.
- Tail latency to jump sharply.
- Retry storms.
- Replication lag buildup.
- More transaction conflicts.
- Blocked application threads.
- Surging error rates.

Find the **SLO breaking point** and headroom, not just max throughput at 100% CPU.

## 90. Measure Replication Lag After the Test Too

For example, write throughput hits 10,000 ops/s for one minute with fast primary replies, yet secondary backlogs grow by 500,000 mutations.

The system is not in steady state if it is simply **deferring work debt** to replicas. Keep watching:

- Lag during load.
- Catch-up time after load.
- Oplog/log retention margin.
- Read freshness.
- Follower disk/CPU.
- Recovery impact.

A config that holds throughput briefly while building unrecoverable lag lacks sustained capacity.

## 91. Measure Transaction Conflict Rates by Key

Two benchmarks both at 10,000 writes/s:

- Uniform random keys.
- 90% writes hitting 10 hot keys.

Transaction aborts and p99 differ drastically. Measure:

- Conflict rate per aggregate class.
- Retry attempts per success.
- Coordination wait time.
- Source read/version churn.
- Hot partition/key distributions.

Never blame the driver or RF if the data model itself funnels contention into one owner document.

## 92. The Java Load Generator Must Not Be the Bottleneck

A Java load test can be throttled by:

- Small thread pools.
- Synchronous blocking calls.
- Connection pool exhaustion.
- GC pauses.
- Serialization CPU.
- NIC / ephemeral port exhaustion.
- Generator placed in a distant region.
- Per-request TLS setup.
- Excessive synchronous logging.

To prove the DB is the bottleneck, prove **the client has ample headroom** or distribute across multiple load generators. Monitor client CPU/GC/pools alongside server CPU/I/O.

## 93. Java: Latency Measurement with Clear Boundaries

Pseudocode measuring an operation:

~~~java
long started = System.nanoTime();

try {
    WriteOutcome outcome = orderRepository.confirmConditionally(
        tenantId, orderId, expectedVersion
    );
    metrics.outcome(outcome.category()).increment();
} catch (Exception ex) {
    metrics.failure(classify(ex)).increment();
    throw ex;
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.dbOperationTimer.record(
        elapsed, java.util.concurrent.TimeUnit.NANOSECONDS
    );
}
~~~

This is **Java pseudocode** since domain repository/metric types and exception classifiers require concrete implementation. `System.nanoTime()` suits elapsed duration, not shared cross-node timestamps.

Tag metadata for operation type, cache hit/bypass, consistency mode, and transaction path so comparisons share identical scope.

## 94. Never Use JMH Microbenchmarks to Draw End-to-End DB Conclusions

JMH excels at measuring **in-process Java work** such as serialization, key encoding, or hashing. However, MongoDB/DynamoDB/Cassandra round trips are governed by networks, server scheduling, replication, storage, queueing, and workload mixes.

A JMH test calling a remote DB poorly models production arrival processes. For end-to-end tests, use proper load generators, representative environments, and server telemetry.

Pair JMH for Java micro-optimizations with **system benchmarks** for the database.

## 95. Minimum Metric Set per Cost Category

| Category | Metrics |
|---|---|
| Index | index size, usage, keys/docs examined, index build progress, write amplification |
| Replication | per-replica CPU/IO, lag, log apply rate, network bytes, failover/catch-up |
| Consistency | read/write latency by policy, stale read counts, quorum failures, unavailable |
| Transactions | duration, aborts/conflicts, retry attempts, commits, unknown outcomes |
| Storage | disk IO queues, compaction debt, space/headroom, WAL/oplog |
| API | offered/success RPS, p50/p95/p99, timeouts, error rates |
| Java driver | pool wait, connections, selected nodes, retry counters |
| Business | invariant violations, duplicate operations, stale authorization/pricing |
| Cost | instance/storage/index/egress/throughput billed units |

If a KPI lacks a direct measurement path, never infer it from average read latency.

## 96. Recording Structured Benchmark Results

Hypothetical results table:

| Trial | Successful ops/s | Read p99 | Write p99 | Conflict % | Replica Lag |
|---|---:|---:|---:|---:|---:|
| A: few indexes | 8,000 | 95 ms | 20 ms | 1% | 0.2 s |
| B: added index | 7,500 | 30 ms | 28 ms | 1% | 0.5 s |
| C: B + wide tx | 5,200 | 35 ms | 80 ms | 8% | 1.1 s |

These numbers are **constructed for illustration**, not actual MongoDB or engine measurements.

For a read-critical workload, B may beat A despite slightly slower writes. If transaction C is mandatory for correctness, A and B are not valid candidates to compare.

## 97. Monetary Cost Differs from Performance Cost

Managed NoSQL services bill for:

- Provisioned/on-demand throughput.
- Consumed read/write capacity.
- Storage and indexes.
- Cross-region replication.
- Backups/restores.
- Data transfer.
- Instance/cluster size.

Self-managed deployments also incur on-call, hardware, repairs, upgrades, and incident response.

An index cutting DB CPU enough to downsize instances can **save money overall** despite extra index storage. Conversely, adding an extra cross-region replica satisfies resilience while raising egress and storage bills.

## 98. Total Cost of Ownership Should Include SLO Risk

When a config saves 10% in cloud spend while raising downtime or stale-read risk, evaluate:

- Financial cost.
- SLO violation probability.
- Recovery time.
- Data loss/consistency risk.
- Operational complexity.
- Engineering maintenance burden.
- Compliance/security requirements.

Never turn every risk into an arbitrary dollar guess; enforce **guardrails and mandatory correctness** before optimizing spend.

---

## 99. Experiment A: Adding an Index for a Frequent Query

### Hypothetical Setup

~~~text
Collection: 10 million orders
Reads: 5,000/s
Writes: 1,000/s
Query: tenantId + status + sort createdAt
Candidate index: {tenantId:1,status:1,createdAt:-1}
~~~

### Procedure

1. Run baseline without the candidate index; inspect query plans.
2. Measure read and write p95/p99, CPU/I/O, and docs examined.
3. Build the index per migration plan; measure **build cost too**.
4. Once nodes stabilize, warm up and run the identical workload.
5. Record index size, read speedup, write penalty, and replica apply lag.
6. Check secondary query plans too, not only the target query.
7. If net-beneficial and within constraints, roll out safely.

### Lesson

An index pays off when **total read/query gains** outweigh maintenance overhead and operational risk under SLOs.

## 100. Experiment B: Raising Replication Factor

### Hypothetical Setup

~~~text
RF=2 vs RF=3
Read/write policy kept as comparable as engine allows
Data size and partition distribution documented
~~~

### What to Measure

- Storage/index bytes per replica.
- Replication network sync bytes.
- Primary/coordinator write p99.
- Read p99 across selected replicas.
- Fault tolerance and availability under single-node loss.
- Recovery / catch-up time.
- Verify consistency semantics were not silently altered.

### Lesson

Adding replicas **improves fault tolerance** at the cost of storage, networking, and apply work; it does not scale write capacity linearly.

## 101. Experiment C: Changing Consistency Levels

### Hypothetical Setup

~~~text
Read policy R1: allow local replica
Read policy R2: require stronger guarantee as supported
Write policy: fixed
~~~

### What to Measure

- Read p50/p95/p99.
- Stale-read violations relative to source versions.
- Read-your-writes behavior.
- Timeouts during node/zone faults.
- Cross-AZ/region bytes.
- Per-replica load and tail latency.

### Lesson

If R1 fails mandatory freshness requirements, never pick R1 for its lower p99. If both satisfy contracts, treat R1 vs R2 as a latency/availability/cost trade-off.

## 102. Experiment D: Atomic Update vs Multi-Document Transaction

### Hypothetical Setup

~~~text
Operation 1:
  decrement stock if available >= q

Operation 2:
  decrement stock + insert Order + add Outbox
~~~

These are **two different business operations**, so comparing raw latency and declaring transactions “X times slower than a decrement” is meaningless on its own. To isolate transaction overhead, compare implementations delivering **identical logical effects and correctness** within engine capabilities.

Measure transaction lifetime, commits, aborts, retry amplification, and end-to-end business success.

## 103. Experiment E: Wide vs Narrow Transactions

Suppose both approaches protect the invariant:

~~~text
Wide:
  read 20 documents
  update 5
  hold transaction 250 ms

Narrow:
  read 3 authoritative dependencies
  update 2
  hold transaction 20 ms
~~~

If the narrow transaction genuinely upholds all business rules, it slashes conflicts and tail latency. Never drop 17 reads merely for speed; prove they are not decision dependencies first.

**Narrowing scope legitimately is great optimization; dropping invariants to shrink scope is a correctness bug.**

## 104. Experiment F: Adding a Unique Constraint

A unique index or conditional insert adds validation/maintenance cost to writes while preventing duplicate usernames or coupon redemptions.

In reports, mark:

~~~text
Correctness guardrail:
  duplicate keys committed = 0
~~~

If an option without the unique constraint commits duplicates, it **fails requirements** and cannot win on raw throughput.

## 105. Experiment G: Background Index Build Under Load

During peak traffic, an index build consumes I/O:

~~~text
Index build start
Read p99 rises
Write queue grows
Replication lag increases
Index build completes
Cluster catches up
~~~

Decide upfront:

- Index build window.
- Throttling / capacity reserve.
- Resource headroom.
- Monitoring thresholds.
- Rollback/abort capability.
- Replica catch-up budget.

An index that looks great post-build can still carry an **unacceptable migration cost** if rolled out without planning.

## 106. Experiment H: Failover and Retries

Do not benchmark only healthy clusters. Run fault injection in authorized environments:

1. Stabilize the workload.
2. Step down a primary/leader or take down one node per procedure.
3. Count timed-out requests and unknown commit outcomes.
4. Observe topology discovery/selection.
5. Measure read/write SLOs during elections.
6. Verify zero lost or duplicated business effects.
7. Observe recovery and replica catch-up.

If forbidden in production, execute in staging or a representative test cluster.

## 107. Experiment I: Hot Keys and Retry Storms

Test two distributions:

~~~text
Uniform: 100,000 keys, accesses spread evenly
Skewed: 90% writes target 10 keys
~~~

Measure conflict rates, transaction durations, retries, and successful throughput. If the skewed run collapses, revisit aggregate boundaries, conditional primitives, and admission control—do not simply enlarge pools.

## 108. Experiment J: Cross-Region Consistency

With users/clients across two regions:

- Measure read locality.
- Measure commit/replication RTT.
- Verify data residency.
- Test concurrent writes if active-active.
- Simulate region isolation.
- Measure stale windows and conflict reconciliation.
- Verify endpoint failover does not duplicate business operations.

Never label an active-active setup a strong global transaction merely because regions replicate automatically.

---

## 109. Anti-Patterns in NoSQL Performance Tuning

1. **Benchmarking only warm-cache GETs**, ignoring writes and index maintenance.
2. **Adding indexes blindly**, overloading disk and I/O.
3. **Dropping a unique index because reads rarely hit it**, breaking domain constraints.
4. **Increasing RF expecting write throughput to scale with RF**.
5. **Monitoring only the primary**, missing follower apply lag.
6. **Calling quorums linearizable** without checking engine semantics.
7. **Using eventual reads for payment approvals**, breaking freshness/invariants.
8. **Doing strong reads followed by unconditional writes**, still losing updates.
9. **Using multi-document transactions for single-item atomic updates** unnecessarily.
10. **Using transactions without preventing write skew or phantoms**.
11. **Holding transactions open during external API calls**.
12. **Raising retry limits to mask hot-key contention**.
13. **Dropping timed-out requests from latency histograms**.
14. **Averaging instance p99s** and calling it cluster p99.
15. **Reporting offered QPS instead of successful QPS**.
16. **Benchmarking tiny datasets in RAM** and extrapolating to production.
17. **Omitting driver, server, and topology versions**, breaking reproducibility.
18. **Changing multiple knobs at once**, obscuring cause and effect.
19. **Cutting monetary cost while ignoring resilience/SLO risk**.
20. **Using one-size-fits-all consistency/transaction assumptions** across MongoDB, Cassandra, DynamoDB, and Redis.
21. **Letting queues/replication lag grow at test end** while claiming sustained throughput.
22. **Ignoring index storage across replicas**.
23. **Skipping invariant checks under concurrent writes**.
24. **Inferring transaction success when commit outcomes may be unknown**.
25. **Enlarging connection pools endlessly when the server is saturated**.

## 110. Exercise A — Index Footprint and RF

Data + indexes on one replica equal 130 GiB, RF=3.

**Question:** Roughly what is the base cluster footprint before logs/headroom?

**Solution guide:** \(3\times130=390\) GiB. Add oplog/WAL/compaction/snapshots for real capacity planning.

## 111. Exercise B — Adding Another Index

A new index uses 8 GiB per replica, RF=3.

**Question:** Roughly how much does total data/index storage grow assuming symmetric replicas?

**Solution guide:** Roughly 24 GiB, before temporary/build overhead.

## 112. Exercise C — Ideal Quorum

N=3, W=2, R=2.

**Question:** Does \(R+W>N\) hold? Does it automatically prove linearizability on every NoSQL engine?

**Solution guide:** Yes, \(2+2>3\), yet it only guarantees set intersection in an idealized model; linearizability also depends on engine consistency, versioning, and conflict semantics.

## 113. Exercise D — Replication and Write Capacity

A primary has two secondaries. The team adds a third secondary.

**Question:** Will write throughput definitely rise 33%?

**Solution guide:** No; the primary still coordinates writes and replication work grows. Impact depends on topology and ACK policies.

## 114. Exercise E — Strong Reads and Lost Updates

Two clients strongly read `stock=1` and both issue unconditional `stock=0` writes.

**Question:** Does a strong read prevent overselling?

**Solution guide:** No. Use conditional decrements, CAS, or transactions enforcing the invariant at write time.

## 115. Exercise F — Rarely Queried Unique Index

A unique index on `(tenantId,username)` is rarely queried for reads.

**Question:** Should it be dropped because index usage is low?

**Solution guide:** No if it enforces uniqueness; preserve the constraint before changing indexes.

## 116. Exercise G — Write Amplification

A 2 KiB logical write generates 16 KiB total physical storage writes under defined test conditions.

**Question:** What is storage write amplification?

**Solution guide:** \(16/2=8\). State scope and measurement method rather than comparing arbitrarily against engines using other definitions.

## 117. Exercise H — Conflict Retries

10,000 business commits require 15,000 transaction attempts.

**Question:** Average attempts per commit?

**Solution guide:** 1.5 attempts/commit; if some failed without committing, report their rate and attempt counts too.

## 118. Exercise I — Peak-Hour Index Build

Read p99 jumps from 40 to 180 ms during a build; replication lag rises too.

**Question:** What must you measure before concluding the index build caused it?

**Solution guide:** Disk/CPU/build progress, per-replica lag, request mix, latency histograms, pool wait; compare runs with and without the build under equivalent conditions.

## 119. Exercise J — Strongly Consistent GSI

An app queries a DynamoDB GSI with `ConsistentRead=true` to guard a quota.

**Question:** Where is the flawed assumption?

**Solution guide:** GSIs do not support strongly consistent reads in that API; enforce quotas via authoritative conditional or transactional writes.

## 120. Exercise K — Cassandra LOCAL_QUORUM

Switching from `LOCAL_ONE` to `LOCAL_QUORUM`.

**Question:** Can you expect strictly lower read latency?

**Solution guide:** No. Measure replica waits and failure rates; stricter consistency trades off latency/availability depending on workload.

## 121. Exercise L — Transaction Write Skew

Two transactions edit two different doctors after reading that both are on-call.

**Question:** Do multi-document transactions automatically prevent breaking “at least one doctor on-call”?

**Solution guide:** Not under snapshot isolation lacking conflict/predicate protection; use appropriate invariant design or serializable semantics.

## 122. Exercise M — Closed-Loop Load Generator

The server slows down 10x, and closed-loop clients naturally send fewer requests.

**Question:** What can successful QPS hide?

**Solution guide:** The system was never tested at target arrival rates; examine offered load, coordinated omission, queueing, and client limits.

## 123. Exercise N — Percentiles

Three instances report p99 of 50, 100, and 200 ms.

**Question:** Is their average 116.7 ms the service-wide p99?

**Solution guide:** No. Merge observations or histograms properly; results depend on per-instance request counts and distributions.

## 124. Exercise O — Fast Yet Stale Reads

Follower reads take 4 ms; primary reads take 12 ms. Follower lag is 5 seconds; users need read-your-writes within 100 ms.

**Question:** Pick the follower because it is faster?

**Solution guide:** No unless a causal/session/version mechanism satisfies the freshness SLO. Speed never compensates for breaking the contract.

## 125. Exercise P — Unindexed Query

An unindexed query runs in 5 ms on 10,000 in-RAM documents; production holds 100 million documents.

**Question:** Can you forecast 5 ms in production?

**Solution guide:** No. Inspect query plans, data scale, selectivity, and realistic disk/cache workloads.

## 126. Exercise Q — Transactions and Emails

A transaction callback writes an Order, sends an email, then aborts and retries.

**Question:** Which costs and risks fail to show up in DB commit p99?

**Solution guide:** Duplicate emails, external latency, unrolled-back side effects, and retry amplification. Use outbox and idempotent consumers.

## 127. Exercise R — RF and Backups

An RF=3 cluster suffers an app bug deleting all Order documents.

**Question:** Does replication replace backups/PITR?

**Solution guide:** No; logical deletes replicate everywhere. Maintain independent recoverable backups and run restore drills.

## 128. Exercise S — Replication Debt

The primary processes 20,000 ops/s in a benchmark while secondary lag grows continuously.

**Question:** Does the benchmark prove sustained throughput?

**Solution guide:** Not yet; steady state requires bounded backlogs and catch-up times within SLO.

## 129. Exercise T — Comparing Two Configs with Different Correctness

A has no unique constraint and hits 15,000 writes/s; B enforces uniqueness against duplicates and hits 12,000 writes/s.

**Question:** Is A better?

**Solution guide:** If uniqueness is mandatory, A is **invalid** and cannot be selected by raw throughput.

## 130. Exercise U — Hot Key

A hot stock aggregate causes 60% transaction aborts as concurrent clients rise.

**Question:** Is adding CPU the only solution?

**Solution guide:** No. Shrink transaction scope, use atomic conditional updates, admission control, per-key queues, or redesign the aggregate.

## 131. Exercise V — Multi-Region Cost

RF grows from two local replicas to three replicas with one in another region.

**Question:** Which costs must be added?

**Solution guide:** WAN egress/RTT, replication lag, data residency, conflict/failover semantics, storage, and recovery costs.

## 132. Exercise W — Index Scans and Covered Queries

A compound index lets queries read indexed fields without document fetches, yet index size balloons.

**Question:** What is the optimization conclusion?

**Solution guide:** Measure read p95/p99, RAM, write maintenance, storage/replication, and spend on realistic workloads; covered is not automatically optimal.

## 133. Exercise X — Retry Storm

SDK retries up to 3x, service retries 3x, gateway retries 3x.

**Question:** How many theoretical attempts can occur if every layer retries?

**Solution guide:** In nested retries, up to \(3\times3\times3=27\) low-level attempts; enforce shared deadlines and retry budgets.

---

## 134. Checklist Before Tuning the Four Cost Drivers

**Business Requirements**

1. Are mandatory invariants written down explicitly?
2. How much read staleness is permitted?
3. What durability/ACK level does write success require?
4. Is read-your-writes or causal session consistency needed?
5. Which cases need multi-item transactions vs single-item atomic updates?
6. Are timeout / unknown-commit semantics documented?

**Indexes**

7. Which index serves which query shape?
8. Are any low-read indexes protecting unique or TTL constraints?
9. Do you have query plans and keys/docs examined?
10. Are index sizes and RAM headroom measured?
11. Was write throughput measured after adding indexes?
12. Are index build/compaction impacts and rollback plans evaluated?
13. Did you account for multikeys, large fields, and hot index ranges?

**Replication**

14. Which shards/partitions does RF apply to?
15. Was replicated data + index footprint calculated?
16. Were replication network, CPU, and I/O measured?
17. Are apply lag and log retention margins monitored?
18. Were node/AZ failures and recovery tested?
19. Are independent backups/PITR in place rather than treating replication as backup?
20. Were cross-region egress and data residency accounted for?

**Consistency Levels**

21. Are exact engine read/write options documented?
22. Did you keep read preference distinct from read/write concerns?
23. Are eventual projections kept out of authoritative invariant checks?
24. Were read-your-writes and stale reads tested?
25. Were quorum assumptions checked against engine semantics?
26. Were both healthy and degraded topologies benchmarked?

**Transactions**

27. Can the invariant be reduced to an atomic single-item operation?
28. Does your deployment properly support multi-document transactions?
29. Does isolation prevent required write skew / phantom anomalies?
30. Are transaction scopes short and free of external API calls?
31. Are retries, aborts, and unknown outcomes measured?
32. Do idempotency and outbox patterns protect replays and side effects?
33. Are hot-key conflicts hidden behind endless retries?

**Load Testing and Decisions**

34. Are dataset, workload mix, and key distribution held consistent?
35. Are offered load, achieved throughput, errors, and rejections separated?
36. Are warm-up, steady state, burst, and soak phases included?
37. Does the load generator have ample headroom, avoiding coordinated omission?
38. Are p95/p99 scoped accurately without averaging p99s?
39. Are server CPU/I/O, network, pools, and queues measured?
40. Was replication lag verified to return to steady state post-test?
41. Are driver/server versions, topologies, and indexes logged for reproducibility?
42. Are dollar cost, headroom, ops effort, and SLO risk compared?
43. Do tests enforce correctness and freshness guardrails?
44. Is there a canary and rollback plan for every config change?

## 135. A Benchmark Report Template

~~~yaml
study: IndexReplicationConsistencyTransactionTradeoffs
scope:
  service: JavaOrdersApi
  database: NoSQL
  workload: documentedReadWriteMix
correctness:
  required:
    - noOverselling
    - uniqueOrderPerOperationId
    - noCrossTenantWrites
    - documentedReadFreshness
variants:
  - id: baseline
    indexConfiguration: I0
    replicaConfiguration: R0
    readWritePolicy: C0
    transactionPath: T0
  - id: candidate
    indexConfiguration: I1
    replicaConfiguration: R1
    readWritePolicy: C1
    transactionPath: T1
measurement:
  input:
    - offeredRps
    - concurrency
    - dataSize
    - keySkew
    - documentSize
    - runtimeAndDriverVersions
  result:
    - successfulRps
    - businessRejections
    - timeoutErrorRate
    - readP95
    - readP99
    - writeP95
    - writeP99
    - transactionAbortRate
    - attemptsPerCommit
    - sourceCpuIo
    - indexBytes
    - replicationLag
    - networkEgress
    - monthlyCostEstimate
    - invariantViolationCount
runPhases:
  - coldStart
  - warmup
  - steadyState
  - burst
  - failover
  - recovery
guardrails:
  - noCorrectnessRegression
  - noUnboundedReplicationBacklog
  - deadlineAndErrorSlo
  - regionDataResidency
decision:
  chooseOnlyAmongContractCompliantVariants: true
  rationale: recordTradeoffs
~~~

This is an **experimental-methodology YAML document**, not runnable configuration for MongoDB, Cassandra, DynamoDB, Redis, or a load tool. Map field names to concrete instrumentation.

## 136. Conclusion

In NoSQL, **indexes, replication, consistency, and transactions are four levers trading resources and complexity for different properties**:

- **Indexes** buy faster selective queries at the cost of storage, RAM, write maintenance, and migration overhead.
- **Replication** buys fault tolerance and read scaling opportunities at the cost of storage, networking, apply work, and lag/failover complexity.
- **Consistency levels** govern visibility and acknowledgment rules; tightening them can constrain routing, raise wait latency, or reduce availability under faults.
- **Transactions** buy atomicity and isolation within supported scopes at the cost of coordination, contention, commit overhead, retries, and recovery complexity.

Most critically, **costs compound**. A hot-key transaction touching multiple secondary indexes, waiting on quorum ACKs across multiple shards produces a p99 vastly different from summing isolated microbenchmarks.

> **Never pick the highest-QPS configuration if it violates correctness. Pick the configuration upholding invariants and SLOs, tolerating faults, accounting for full cost, and keeping enough headroom for long-term operations.**

Engineers should close every decision with evidence-backed answers: **which queries sped up; how much extra each write cost; whether replicas kept up; which read/write guarantees held; whether transactions preserved invariants; how p99 and error rates shifted; and whether cost remains sustainable as load grows or a node fails.**
