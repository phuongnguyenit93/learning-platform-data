# ApsaraDB for MongoDB: Choosing Replica Sets or Sharding on Alibaba Cloud

## 1. Context, Objectives, and Scope

In the **Caching and NoSQL Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, Spring Boot applications may run on ECS or ACK, store images in OSS, and use databases to manage orders, profiles, or events. MongoDB suits many document-oriented datasets, yet **your choice of deployment topology** directly governs read/write speed, consistency, recoverability, query structure, and cost.

**ApsaraDB for MongoDB** is Alibaba Cloud's managed MongoDB service, offering **standalone, replica set, and sharded cluster** deployments depending on version/SKU/region. This lesson answers the question: **when is a replica set sufficient, and when must you move to sharding?**

After studying, you can:

1. Describe primary, secondary, hidden, and read-only nodes in an **ApsaraDB replica set**.
2. Explain failover, elections, oplog, replication lag, read preference, read concern, and write concern.
3. Understand **mongos**, **shards** (each a replica set), **ConfigServer replica set**, chunks, and the balancer.
4. Choose shard keys based on cardinality, write distribution, query targeting, uniqueness, and hotspots.
5. Compare range/hashed/compound sharding, targeted queries, and scatter-gather queries.
6. Design HA connection URIs over VPC for Spring Boot apps running on ACK/ECS.
7. Distinguish single-document atomicity, multi-document transactions, and cross-shard distributed transactions.
8. Plan costs, capacity, monitoring, backup/restore, security, and migrations from replica sets to sharded clusters.
9. Troubleshoot failovers, stale reads, sharding errors, and balancer imbalances.
10. Complete hands-on labs profiling workloads, creating indexes/shards, comparing query plans, and planning scale.

**Constraints to remember:** ApsaraDB docs updated in 2026 cover MongoDB 8.0 alongside older versions. Features, shard/mongos limits, topologies, storage classes, resharding operations, and APIs vary across versions and regions. All configurations here are **sandbox examples**, containing no real endpoints or credentials.

## 2. Where Does MongoDB Fit in an Alibaba Cloud Architecture?

MongoDB is a document database: records are stored as BSON with nested objects, arrays, and a more flexible schema than relational rows. In an e-commerce app, MongoDB works well for multi-attribute product catalogs, personalization profiles, or business events, whereas:

- **ApsaraDB RDS / PolarDB / OceanBase** typically fit best when relational modeling, joins, and SQL transactions are central.
- **Tair (Redis-compatible)** handles low-latency caching, sessions, counters, or key-value structures; **never treat it by default as MongoDB's source of truth**.
- **OSS** stores large objects/files such as images and videos; the database holds metadata, URLs/keys, and status.
- **Tablestore/Lindorm** suit different NoSQL access patterns and scales depending on requirements.
- **ACK/ECS/Function Compute** run application compute, not database storage.

~~~mermaid
flowchart TD
    CLIENT["Web / mobile"] --> API["Spring Boot API on ACK / ECS"]
    API --> CACHE["Tair / cache for hot reads"]
    API --> MDB["ApsaraDB for MongoDB - source of truth per use case"]
    API --> OSS["OSS: images and large files"]
    MDB --> AUDIT["Backup / monitoring / audit"]
~~~

### 2.1. Flexible Schema Does Not Mean No Schema

If documents have uncontrolled data types, the app breaks during reads, indexing, and migrations. Enforce:
- JSON Schema validation per MongoDB/version support.
- Application DTOs and compatibility policies.
- Indexes aligned with read patterns.
- Stable business keys and idempotency.
- Schema version fields inside documents when needed.

Never adopt MongoDB merely to avoid data modeling. Document layout, indexes, and query predicates govern speed and shardability.

### 2.2. NoSQL Does Not Mean Mandatory Eventual Consistency

MongoDB provides **read concern, write concern, read preference**, and transactions to control consistency and durability. A replica set can read from the primary with strict consistency, whereas reading secondaries can return lagged data due to replication delay. In sharded clusters, each shard still replicates and distributed transactions carry specific conditions.

## 3. Three Deployment Options for ApsaraDB for MongoDB

| Topology | Components | Fit | Limitations |
| --- | --- | --- | --- |
| **Standalone** | Single independent node | Learning, dev, non-critical testing | No automatic replica-set failover |
| **Replica set** | Primary, secondaries, hidden node; optional read-only nodes per SKU | Production needing HA, writes fit one primary, read scaling | Writes still funnel through one primary |
| **Sharded cluster** | Multiple mongos, multiple shard replica sets, ConfigServer replica set | Dataset and write throughput require distributing across shards | Shard key/index/migration/transaction complexity and larger cost footprint |

Per Alibaba Cloud's **Product Overview** (updated 2026), an ApsaraDB replica set includes a primary, secondaries, a hidden node, and optional read-only nodes; a sharded cluster has three component types: **mongos, shard, and ConfigServer**. Obtain exact node counts, read-only options, and topologies from the Console for your purchased edition.

### 3.1. Never Use Standalone for Critical Production

Standalone runs a single node for reads and writes. If that node fails, there is no replica-set quorum election to promote a replacement. For any workload with an SLA, evaluate replica sets or sharding.

### 3.2. Replica Sets Are a Sensible Starting Point for Most Systems

While dataset size and write TPS fit comfortably on one primary, a replica set is **simpler than a sharded cluster**, delivers HA/failover, and can offload reads to secondary/read-only nodes.

### 3.3. Choose a Sharded Cluster Only with Genuine Scale-Out Needs

Sharding helps when:
- Dataset/storage or working-set indexes outgrow a practical single replica set.
- Write throughput on one primary bottlenecks even after query/schema optimization.
- Traffic and storage must distribute across multiple shards.
- Query shapes can target specific shards or a small subset of shards.
- The team can manage the balancer, index/unique constraints, migrations, and costs.

Sharding **will not fix** unindexed queries, poor schemas, or a single hot document updated constantly.

## 4. Replica Set: Primary, Secondary, Hidden, and Read-Only

Logical model:

~~~mermaid
flowchart TD
    APP["MongoDB driver using replica set URI"] --> P["Primary - receives writes"]
    APP -. "Allowed read preference" .-> S["Secondary - replicates oplog"]
    APP -. "Read-only use case" .-> R["Optional read-only node"]
    P -->|"Oplog replication"| S
    P -->|"Oplog replication"| H["Hidden node - standby"]
    P -->|"Configured replication"| R
    S -. "Election on primary failure" .-> P
~~~

### 4.1. Primary

- Exactly **one primary** exists at a time during healthy replica set operation.
- Handles writes; default reads target the primary.
- Records mutating operations in the **oplog** for replication.
- Can change during failover/elections; **the physical primary address is never static**.

### 4.2. Secondary

- Applies oplog entries to stay synchronized.
- Eligible to be elected primary if meeting quorum and constraints.
- Can serve reads per **read preference**; data may lag behind primary.
- Monitor replication lag and load whenever enabling read splitting.

### 4.3. Hidden Node in an **ApsaraDB Managed Replica Set**

ApsaraDB 2026 docs describe the hidden node as a standby:
- Receives replication.
- **Participates in elections** per ApsaraDB mechanics.
- **Cannot be elected primary** per the SKU specification.
- Can replace failed secondary/read-only roles via service automation.
- Should not be added directly to app URIs to serve application reads.

Distinguish this managed product behavior from upstream **self-managed MongoDB hidden members**. Do not attempt to override hidden node roles on a managed cluster based on generic upstream docs.

### 4.4. Optional Read-Only Nodes

Read-only nodes scale read traffic and typically expose separate endpoints:
- Never elected primary.
- Do not take direct application writes like the primary.
- Incur replication lag that must be monitored.
- Adding read-only nodes incurs separate billing.
- Avoid using them to read balances/stock right after writes if strict read-your-writes is required without proper consistency controls.

### 4.5. Oplog

The **oplog** records changes for replication. If a secondary stays disconnected longer than the retained oplog window, it may require an expensive full resync. Oplog sizing/retention, catch-up behavior, and tuning follow ApsaraDB capabilities and docs.

## 5. Replica Set Elections, Majority, and HA Limits

Suppose a replica set has three voting members. A majority election needs quorum:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

With **N=3** voting members:

\[
Q=2
\]

This ensures a network partition prevents an isolated minority from electing a rogue primary and accepting conflicting writes.

**Do not assume N=3 across every ApsaraDB replica set SKU.** Different SKUs vary secondary/hidden/read-only roles; verify exact voting members and election behavior on your live instance.

### 5.1. When the Primary Fails

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant DRV as MongoDB driver
    participant OLD as Old Primary
    participant SEC as Elected Secondary
    APP->>DRV: insertOne/updateOne
    DRV->>OLD: Send write
    OLD--xDRV: Disconnect / stepdown
    SEC->>SEC: Election if eligible
    DRV->>SEC: Server discovery / topology refresh
    DRV-->>APP: Safe retry write or transient error
~~~

Drivers handle server discovery and topology monitoring, yet **automatic failover does not guarantee zero errors**. ApsaraDB docs note brief connection interruptions during role switches; apps need timeouts, reconnects, safe retries, and protection for non-idempotent writes.

### 5.2. Majority Write Concern and Rollback Risk

- **`w:1`:** primary acknowledges immediately; recent un-replicated writes can roll back upon failover.
- **`w:"majority"`:** waits for a majority of voting data-bearing members per MongoDB semantics; boosts durability at the cost of extra RTT/I/O.
- **`journal`** and `writeConcern` settings must match engine/version support. Never assume `w:majority` protects against every disaster or replaces backups.

A write concern timeout **does not prove the write failed**: it may have applied locally while failing to reach majority acknowledgment in time. Use unique business keys and verify state before retrying.

### 5.3. Multi-Zone Deployment

Spreading replicas across availability zones limits single-machine or single-zone failure risk. However, if **two voting nodes sit in the same zone**, losing that zone can break quorum and stall elections. Therefore:
- Verify actual node placement across region/AZs.
- Select multi-zone topologies aligned with availability targets.
- Test failover impacts by primary location and zone fault.
- Test read/write concerns during both normal operation and zone outages.
- Add cross-region backup/DR if required.

**Replication does not replace backups.** Accidental `DELETE`s, app bugs, or logical corruption replicate to every member.

## 6. Read Preference: Which Node Serves Reads?

MongoDB drivers typically support:

| `readPreference` | General Behavior | When to Use |
| --- | --- | --- |
| **`primary`** | Primary only | Needs latest data; safe default for transactional logic |
| **`primaryPreferred`** | Primary first, falls back to secondary | Accepts stale-read trade-off during failover |
| **`secondary`** | Allowed secondaries only | Reporting/read-only tolerant of lag |
| **`secondaryPreferred`** | Secondaries first, falls back to primary | Offload reads while retaining fallback |
| **`nearest`** | Lowest network latency node | Only when consistency and topology are understood |

ApsaraDB may also offer **`readPreferenceTags`** targeting read-only nodes or specific secondaries depending on SKU and storage mode. Verify exact tag names/semantics in instance docs rather than guessing labels.

### 6.1. Read Preference Is Not Read Concern

- **`readPreference`:** which node/replica receives the read.
- **`readConcern`:** isolation/consistency guarantee of the returned data.
- **`writeConcern`:** acknowledgment requirement for writes.

Reading a secondary with `readConcern: "majority"` **does not guarantee reading the latest committed write**: the secondary can still lag behind the primary. APIs that update state and immediately read it back may require primary reads plus causal consistency/sessions.

### 6.2. Read-Splitting Trade-Offs

Suppose an app has:
- 70% product metadata GETs.
- 20% order status GETs immediately after updates.
- 10% writes.

Staleness-tolerant catalog reads can route to read-only nodes, whereas order status needs read-your-own-writes. Never apply `secondaryPreferred` globally across **every** collection/operation without classifying business paths.

### 6.3. Proper Replica Set URI Pattern

~~~text
mongodb://<user>:<password>@node-a.example.internal:3717,node-b.example.internal:3717,node-c.example.internal:3717/shop?replicaSet=<real-replset-name>&authSource=admin&readPreference=primary&w=majority
~~~

This is a **syntax template only**; retrieve exact hosts, port 3717, `replicaSet` ID, database, TLS, and `authSource` from **Database Connections** in the ApsaraDB Console. In production, **never hardcode a single primary endpoint**. ApsaraDB recommends **`ConnectionStringURI`** so drivers discover role changes automatically after failover.

Never commit URIs containing real usernames/passwords into source control or print them in logs.

## 7. Read Concern and Write Concern: Examples of Consistency Control

### 7.1. Three Scenarios

| Requirement | Commonly Evaluated Settings | Warning |
| --- | --- | --- |
| Fast cache-like catalog reads | `secondaryPreferred` + suitable read concern | Can be stale right after updates |
| Critical order state | `primary` + `majority` or transaction/session semantics | Must test under failover and timeouts |
| Financial transactions | Transactions + `majority` writeConcern + schema invariants/idempotency | MongoDB alone doesn't replace domain correctness |

Common read concern levels:
- **`local`**: node's local data; may include writes later rolled back.
- **`majority`**: data acknowledged by a majority; protects against rollbacks, yet not linearizable.
- **`snapshot`**: consistent point-in-time snapshot, especially within transactions.
- **`linearizable`**: strongest real-time read on **primary**, with quorum checks and latency overhead.
- **`available`**: special semantics in sharded reads (may return orphaned data); avoid by default for strict consistency.

Exact support and limits vary by version; consult ApsaraDB "Transactions and Read/Write Concern" docs.

### 7.2. Single-Document Write Example in mongosh

~~~javascript
// DEMO on a sandbox database; never run in production.
use shop_lab

db.products.updateOne(
  { _id: "sku-1001" },
  { $set: { name: "Jacket", updatedAt: new Date() } },
  { upsert: true, writeConcern: { w: "majority", wtimeout: 5000 } }
);

db.products.findOne({ _id: "sku-1001" });
~~~

Note: depending on `mongosh`/driver version, per-command `writeConcern` options on `updateOne` vary; this illustrates majority acknowledgment intent. Application-wide defaults are often cleaner via **`MongoClient`/database/collection `withWriteConcern`**.

### 7.3. One Document Is Atomic; Multiple Documents Need Transactions

MongoDB guarantees atomicity for updates to **a single document**; mutating two documents across two collections is not all-or-nothing by default. When both must succeed together, use multi-document transactions (where supported) or design idempotency/outboxes/sagas when external side effects are involved.

## 8. When Does a Replica Set Stop Being Enough?

Look for **measured evidence**:
- Primary CPU/IO saturates under write TPS even after optimizing indexes and document sizes.
- Dataset + indexes/working set no longer fits node limits or scale-up budgets.
- Oplog replication lag and disk IOPS climb during peak hours.
- Adding secondary/read-only nodes offloads reads, yet writes still bottleneck on the single primary.
- One huge collection needs storage and write throughput split across nodes.
- Scaling up to top instance specs becomes uneconomical or unavailable.

Do not migrate solely because "we hit 500 GB" without examining queries/indexes/working sets; a well-provisioned replica set can handle terabytes depending on workload/SKU, whereas sharding with a bad shard key performs worse.

### 8.1. Steps Before Choosing Sharding

1. Identify top slow queries, index misses, collection scans, and unnecessary projections.
2. Shrink document sizes and eliminate unbounded nested arrays.
3. Design selective indexes; consider covered queries.
4. Avoid updating a single hot document on every event.
5. Add app-tier/Tair caching for appropriate reads.
6. Add read-only nodes/read splitting if read-heavy.
7. Tune connection pools, backpressure, and batch writes.
8. Scale up primary spec/storage if viable.
9. Archive/offload historical/analytics data off the hot replica set.
10. Benchmark peak workloads under identical consistency settings.

**Sharding should be the conclusion of workload profiling, not a knee-jerk reflex.**

## 9. Sharded Cluster: mongos, Shards, and ConfigServer

~~~mermaid
flowchart TD
    API["Spring Boot App on ACK/ECS"] --> M1["mongos A - router"]
    API --> M2["mongos B - router"]
    M1 --> CS["ConfigServer replica set - metadata"]
    M2 --> CS
    M1 --> SH1["Shard 1 - replica set (primary/secondary/hidden)"]
    M1 --> SH2["Shard 2 - replica set"]
    M1 --> SH3["Shard 3 - replica set"]
    M2 --> SH1
    M2 --> SH2
    M2 --> SH3
~~~

### 9.1. mongos

- **Query router**; does not store user documents like shard data nodes.
- Receives client calls, inspects shard keys/queries, and routes to relevant shards.
- Merges multi-shard results during scatter-gather queries.
- Scales horizontally when router throughput or connection counts climb.
- **A single `mongos` node has no replica-set election**: HA requires multiple `mongos` endpoints and a matching multi-host/SRV URI.

ApsaraDB docs emphasize that if a lone `mongos` fails, clients pinned to it lose service until recovery. Production must use **multi-mongos `ConnectionStringURI`/SRV** where supported.

### 9.2. Shards

Each shard holds a **subset** of user data, usually deployed as a **replica set** for HA. Adding shards:
- Increases potential aggregate resources, storage, and write capacity.
- Redistributes **sharded collections**.
- Unsharded collections remain on one primary shard unless explicitly sharded.
- Balancer/resharding chunk movement consumes substantial network and I/O.

### 9.3. ConfigServer Replica Set (CSRS)

- Stores **cluster metadata for shards, chunks, and sharded collections**.
- Enables `mongos` to map key ranges to target shards.
- In ApsaraDB sharded clusters, ConfigServer runs as a **three-node replica set**.
- Critical control-plane component—never use it as an application database.
- Never connect application CRUD traffic directly to ConfigServer.

### 9.4. Footprint and Limits

ApsaraDB docs (September 2026) state **`mongos` and shard nodes have default per-instance maximum limits**, though actual permitted counts vary by version, edition/SKU, region, and quota. Never treat doc maximums as sizing recommendations or guaranteed regional inventory.

Sharded cluster budgets must cover **`mongos` + each shard replica set + ConfigServer**, plus any optional read-only nodes; never assume "two shards" costs the same as two standalone machines.

## 10. Sharding Does Not Happen Automatically for Every Collection

A common misconception:

> "Buying a 3-shard cluster automatically spreads every collection evenly across all 3 shards."

**False.** Per Alibaba Cloud docs, without explicitly sharding a collection, its data sits on **one shard** while others remain idle. You must:
1. Identify collections needing distribution.
2. Choose a shard key and matching index.
3. Shard the collection per version syntax.
4. Let the balancer/chunk migrations distribute chunks.
5. Verify actual per-shard distribution rather than looking only at aggregate cluster storage.

### 10.1. Chunks and Chunk Migration

**Chunks** group documents by shard-key ranges as the unit of distribution/migration per MongoDB version. `mongos` routes using chunk metadata, while the balancer moves chunks/ranges across shards to curb skew.

**Never assume** the balancer guarantees an exact 50/50 document split: byte sizes, document sizes, jumbo chunks, zone rules, and balancing policies all affect placement.

### 10.2. Balancing Has Operational Cost

Enabling sharding on an already populated collection:
- Index builds/scans consume disk I/O.
- Initial distribution and chunk migrations raise network and disk load.
- Write latency can rise while placement stabilizes.
- Often requires scheduling during an **off-peak window** per Alibaba Cloud guidance.
- Migration lag and destination-shard headroom must be planned.

Never permanently disable the balancer to dodge I/O; use scheduled balancer windows and monitor skew.

## 11. Shard Key: The Hardest Decision to Reverse

The **shard key** determines which shard owns each document. Good keys align with both **data/write distribution** and **business query patterns**.

Criteria:
- **High cardinality:** many distinct values.
- **Low frequency/skew:** no single key value or mega-tenant dominates traffic.
- **Write distribution:** avoid monotonically increasing hotspots.
- **Query targeting:** predicates include the shard key or shard key prefix where appropriate.
- **Uniqueness:** satisfies unique index rules on sharded collections.
- **Immutability/stability:** avoid frequent key changes or unsupported dependency shifts.
- **Growth friendliness:** new shards cleanly absorb new chunks or migrations.
- **Security/tenant isolation awareness:** key values may map to business identities.

### 11.1. Examples of Good and Poor Shard Keys

| Shard Key | Potential Problem |
| --- | --- |
| **`status`** with 3 values | Low cardinality, severe skew |
| Monotonic **`createdAt`** range | Tail chunks absorb nearly all writes, hot shard |
| **`tenantId`** when one tenant drives 80% traffic | Hot tenant cannot split across shards |
| **Hashed random `orderId`** | Good `orderId` read/write spread, yet `tenantId` queries scatter |
| Compound **`tenantId + orderId`** | Helpful for tenant-scoped queries, though placement/hashed/range need review |
| **`email`** | High cardinality, but mutability/PII/uniqueness/access patterns need caution |

### 11.2. Do Not Look Only at Document Counts

If 100 shards hold equal document counts yet one shard receives 70% of writes, the cluster still stalls. Measure:
- Documents and bytes per shard.
- Inserts/updates/deletes per shard.
- Query p95/p99 across shards, `mongos`, and app routes.
- Hot document/key frequencies.
- Chunk/range size skew.
- Balancer migration rates.
- Index storage and I/O distribution.

## 12. Range, Hashed, and Compound Sharding

| Attribute | Range Sharding | Hashed Sharding | Compound Sharding |
| --- | --- | --- | --- |
| Splitting method | Contiguous key value ranges | Hashes key then partitions hash space | Combines multiple ordered fields |
| Point lookup by key | Targeted | Targeted | Depends on sufficient prefix/equality |
| Range query by key | Efficient if key and index align | Value ranges typically scatter | Depends on component order |
| Monotonic keys | Hot tail range risk | Spreads writes well if high cardinality | Requires careful prefix/suffix design |
| Global uniqueness | Supported via unique/shard key rules | Unique hashed indexes have constraints | Check MongoDB version rules |
| Changing key later | Requires resharding evaluation | Potentially full data movement | Tighter constraints/schema coupling |

### 12.1. Time-Range Sharding

~~~javascript
// Illustrative for an event log collection queried by time-window.
// Never run blindly on a collection serving live production traffic.
sh.shardCollection("lab.events", { createdAt: 1 });
~~~

With monotonically rising `createdAt`, inserts funnel into the chunk/shard owning the latest timestamp range. Range sharding only makes sense when range queries dominate and distribution/zoning/chunking mitigates hot tails.

### 12.2. Hashed by orderId

~~~javascript
// mongosh example run via mongos on a sandbox sharded cluster.
// Run only after provisioning DB, indexes, and permissions.
sh.shardCollection("lab.orders", { orderId: "hashed" });
~~~

Hashed sharding distributes writes when `orderId` has high cardinality. However, `find({tenantId: ...})` omitting `orderId` scatters across all shards; hashing `orderId` alone won't optimize merchant-wide order listings.

### 12.3. Compound Keys

You might evaluate **`{ tenantId: 1, orderId: "hashed" }`** on versions supporting compound hashed shard keys. Field order matters heavily:
- Queries filtering by `tenantId` narrow to a subset of key ranges, though not necessarily **one** shard.
- Queries filtering both `tenantId` and `orderId` target cleanly.
- If one tenant is huge, the hashed suffix spreads that tenant's data across chunks/shards when version/placement allows.
- Review global uniqueness, unique indexes, and resharding constraints.

Never rush into changing a shard key to fix a slow query before checking indexes and explain plans, as resharding demands storage headroom and hours of data migration.

### 12.4. Can a Shard Key Still Be Changed?

Per Alibaba Cloud docs:
- Pre-MongoDB 4.4 had major restrictions on altering shard keys.
- MongoDB 4.4+ introduced **`refineCollectionShardKey`** (appending suffix fields).
- MongoDB 5.0+ introduced **`reshardCollection`** to change keys under compatibility rules.

**Engine support does not mean it is enabled on every ApsaraDB managed SKU.** Check version, storage, cluster state, permissions, maintenance windows, and rollback options. Getting the shard key right upfront remains far less risky.

## 13. Targeted Queries vs. Scatter-Gather

A sharded cluster parallelizes work, yet **`mongos` needs to know which shard holds the data**. If a query includes the full shard key, `mongos` routes to one shard (or small subset). Without the shard key, `mongos` fans out (**scatter-gather**) to **every shard** and merges results.

Suppose **`orders`** is sharded on **`{ orderId: "hashed" }`**:

~~~javascript
// Illustrative queries; no cluster admin privileges needed.
db.orders.findOne({ orderId: "ORD-1001" });

// Missing orderId -> may scatter across all shards.
db.orders.find({ tenantId: "shop-A" }).limit(20);

// Collection-wide aggregations run distributed across shards.
db.orders.aggregate([
  { $match: { status: "PAID" } },
  { $group: { _id: "$currency", total: { $sum: "$amountMinor" } } }
]);
~~~

A **`tenantId` index** on each shard speeds up local scans, yet **does not tell `mongos` which shard owns that tenant**. Those are two separate questions: *does the query use an index?* vs. *how many shards receive the query?*

### 13.1. Fan-Out Amplification

An illustrative model: across 8 shards, a targeted request hits roughly 1 shard, whereas a scatter query fans out to all 8:

\[
FanOut_{\text{targeted}}\approx1,\qquad FanOut_{\text{scatter}}\approx8
\]

Parallel execution means scatter latency isn't necessarily 8× slower, yet total CPU, RPC, and index scans multiply significantly.

### 13.2. Measuring with `explain`

~~~javascript
// On a sharded sandbox collection with query-plan permissions.
db.orders.find({ orderId: "ORD-1001" }).explain("executionStats");
db.orders.find({ tenantId: "shop-A" }).explain("executionStats");
~~~

Compare winning plans, involved shards, `docsExamined`, `keysExamined`, and execution time. `explain` output from **`mongos`** differs from a standalone **`mongod` replica set** and varies by MongoDB version.

### 13.3. Workload Matrix Guiding Shard Key Choice

| Query | Assumed Frequency | Goal |
| --- | ---: | --- |
| GET specific `orderId` | Very high | Targeted lookup |
| UPDATE specific `orderId` | High | Targeted idempotent write |
| GET all orders for one shop | High | Tenant-scoped query; consider compound key/read model |
| System-wide reporting | Lower, yet heavy | Offload to analytics instead of choking OLTP |
| GET by email | Medium | Secondary index accepting scatter trade-offs |
| UPDATE hot counter | Very high | Redesign document; adding shards won't suffice |

## 14. Unique Indexes, `_id`, and Idempotency on Sharded Collections

### 14.1. Why Uniqueness Gets Harder

In a replica set, the primary enforces unique indexes across the whole collection. In a sharded cluster, documents span multiple shards. **MongoDB enforces strict rules to guarantee uniqueness across distributed shards**:

- Unique indexes on sharded collections generally require **the shard key as a prefix of the unique index**, depending on key/index type and version.
- **Hashed indexes cannot enforce uniqueness** (`unique: true` is disallowed on hashed keys); never pick a hashed key expecting global business uniqueness from it alone.
- When **`_id` is not the shard key**, review cluster-wide `_id` uniqueness rules rather than assuming replica-set behavior.
- Design shard keys, unique indexes, and migrations together.

### 14.2. Per-Tenant Uniqueness Example

Suppose each shop has independent `orderNo` values:

~~~json
{
  "tenantId": "shop-A",
  "orderNo": "SO-0009",
  "customerId": "customer-17",
  "status": "CREATED"
}
~~~

Business rules require **`(tenantId, orderNo)`** to be unique while allowing identical `orderNo` across different shops. To enforce this in a sharded DB, choose a shard key/index compatible with that constraint. Sharding on hashed **`orderId`** makes enforcing uniqueness on **`(tenantId, orderNo)`** unsupported at the desired scope.

### 14.3. Never Check-Then-Insert as a Duplicate Guard

~~~text
Worker A: findOne(orderNo) -> not found
Worker B: findOne(orderNo) -> not found
Worker A: insert(order)
Worker B: insert(order)
~~~

Two concurrent not-found results do not prevent duplicates. Use an enforced DB unique constraint or an authoritative idempotency/transaction mechanism.

## 15. Atomicity and Distributed Transactions

MongoDB guarantees **single-document** updates are atomic. When business operations must mutate multiple documents/collections atomically, use **multi-document transactions** on supported versions.

| Scenario | Replica Set | Sharded Cluster |
| --- | --- | --- |
| Single-document atomic update | Yes | Yes |
| Multi-document transaction | Supported on compatible versions | Supported per version and conditions |
| Cross-shard transaction | N/A | Uses distributed coordination with extra overhead |
| Failover mid-transaction | Can abort/retry | Can abort/retry across multiple shards |
| External payment API calls | Outside DB transaction | Also outside DB transaction |

### 15.1. Document Design to Minimize Distributed Transactions

A small shopping cart fits in one document:

~~~javascript
{
  _id: "cart-1001",
  customerId: "customer-17",
  items: [
    { skuId: "sku-11", qty: 2 },
    { skuId: "sku-24", qty: 1 }
  ],
  updatedAt: ISODate("2026-11-29T00:00:00Z")
}
~~~

Updating one document avoids multi-collection transactions. However, **never let arrays grow unbounded** or pack entire event histories into one document: you hit BSON size limits, hot-document contention, and write amplification.

### 15.2. Transaction Example in mongosh

~~~javascript
// Run only on sandbox instances supporting transactions.
// Collections must exist and account must hold permissions.
const session = db.getMongo().startSession({ readPreference: { mode: "primary" } });
const lab = session.getDatabase("lab");

try {
  session.startTransaction({
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });
  lab.orders.insertOne({ _id: "order-demo-1", status: "CREATED" });
  lab.order_events.insertOne({ _id: "event-demo-1", orderId: "order-demo-1" });
  session.commitTransaction();
} catch (error) {
  try { session.abortTransaction(); } catch (_) {}
  throw error;
} finally {
  session.endSession();
}
~~~

This is a **mechanics example**, not a production retry loop. In Java/Node.js/Python, prefer the driver's callback/`withTransaction` API handling **`TransientTransactionError`**, **`UnknownTransactionCommitResult`**, timeouts, and idempotent retries. A commit timeout does not guarantee the commit rolled back.

### 15.3. Avoid Long-Running Transactions

Cross-shard transactions incur lock waits, two-phase overhead, cache pressure, and RPCs. Never keep a transaction open while calling payment APIs or streaming large files. Workflows spanning DB + OSS + payment gateways require **outboxes/sagas/compensating actions**, not a single MongoDB transaction.

## 16. Connecting to a Sharded Cluster: Apps Use mongos URIs

Normal applications must connect to **`mongos` endpoints**, never directly to individual shard data nodes or ConfigServer. `mongos` handles routing and abstracts data placement.

### 16.1. Multi-mongos ConnectionStringURI

~~~text
mongodb://<app-user>:<password-from-secret>@mongos-a.example.internal:3717,mongos-b.example.internal:3717/lab?authSource=admin&readPreference=primary&w=majority
~~~

Syntax **example only**; obtain real hostnames, ports, auth databases, and TLS flags from Console → Database Connections. Connecting to **a single `mongos`** creates a router single point of failure even while shards stay healthy.

### 16.2. ConnectionStringURI SRV

ApsaraDB sharded clusters may offer **`mongodb+srv://`** for DNS SRV `mongos` discovery. Considerations:
- May require clicking **Apply for Private SRV Endpoint** before the Console issues the address.
- SRV support depends on storage type and MongoDB driver version.
- DNS TXT records may supply `authSource` or options.
- Per July 2026 Alibaba Cloud docs, **private SRV inside a VPC** caps the number of `mongos` nodes load-balanced; check when running many routers.
- Never assume public and private SRV records share networks or certificates.
- Test connectivity from actual **ECS/ACK node/pod paths**, not just your laptop.

### 16.3. mongos Is Not an HTTP API

MongoDB speaks its TCP wire protocol (optionally over TLS). Running **`curl HTTPS` against the endpoint** proves nothing about DB read/write capability. Use `mongosh`/drivers, DNS/TCP checks, and permitted metrics.

### 16.4. VPC and Network Policy

1. Verify region and VPC/vSwitch for both app and database.
2. Prefer **private database endpoints**.
3. Restrict allowlists/IP whitelists and Security Groups to exact sources.
4. Check routes, DNS, NACLs, and actual ports; never open `0.0.0.0/0` for production MongoDB.
5. Enable TLS with CA verification where supported.
6. Separate RAM privileges managing ApsaraDB resources from **MongoDB database users** running queries.
7. Deliver URIs and passwords via Secret Manager/Kubernetes Secrets; never commit to Git.
8. Enable auditing and monitor auth failures/unauthorized attempts.

**VPC reachability does not grant DB authentication. Valid DB credentials do not open VPC routes.**

## 17. Spring Boot and the MongoDB Java Driver

Spring Boot apps typically use **Spring Data MongoDB**, `MongoClient`, and repositories/aggregations.

### 17.1. Injecting Connection URIs Without Plaintext

Kubernetes Deployment fragment for Spring Boot 3.x:

~~~yaml
env:
  - name: SPRING_DATA_MONGODB_URI
    valueFrom:
      secretKeyRef:
        name: mongodb-connection
        key: uri
~~~

The Secret must reside in the **same Kubernetes namespace** and be provisioned securely. The URI should hold the official `ConnectionStringURI` or SRV endpoint, credentials, TLS, and verified timeouts. Never log the full URI, as it contains the password.

### 17.2. Sample Repository

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.repository.MongoRepository;
import java.util.Optional;

@Document(collection = "orders")
class OrderDocument {
    @Id
    public String id;
    public String tenantId;
    public String orderId;
    public String status;
}

interface OrderRepository extends MongoRepository<OrderDocument, String> {
    Optional<OrderDocument> findByTenantIdAndOrderId(String tenantId, String orderId);
}
~~~

Repository methods **do not select the shard key**; shard targeting depends on whether queried fields match the collection's actual shard key in the DB.

### 17.3. Transaction Manager When Needed

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTxConfiguration {
    @Bean
    MongoTransactionManager mongoTransactionManager(MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
~~~

With full configuration, services can use **`@Transactional`** per Spring Data version. Avoid wrapping every simple point lookup in a transaction. Handle transaction retries and never hold transactions open across outbound HTTP calls.

### 17.4. MongoClient and Pool Sizing

**`MongoClient` should be a singleton connection manager reused** across the app's lifecycle—never instantiated per HTTP request. The driver manages pooling, server discovery, monitoring, and retries.

With 25 Pods and a `MongoClient` max pool of 40 connections **per target server**, total connections depend on topology, read preference, `mongos` count, and background monitoring sockets. Never assume total DB connections always equal `25 × 40`.

Monitor pool checkout wait times, connection churn, `mongos` CPU, shard connections, and error rates; never mask a slow query/index bottleneck with huge pools.

## 18. Data Modeling by Access Pattern

### 18.1. Multi-Attribute Product Catalog

~~~json
{
  "_id": "sku-9001",
  "categoryId": "coat",
  "attributes": { "color": "blue", "size": "M", "waterproof": true },
  "priceMinor": 329000,
  "currency": "VND",
  "imageKey": "products/sku-9001/main.webp"
}
~~~

MongoDB fits flexible product attributes cleanly. Store actual image files in **OSS**. Search APIs must build indexes matching filter/sort queries and evaluate dedicated search options rather than relying solely on shard keys.

### 18.2. Time-Ordered Event Logs

If `event.createdAt` rises monotonically, range sharding on timestamp heats up the latest range. A hashed key spreads writes, yet querying "last 24 hours" scatters across shards. Evaluate retention/TTL, OSS archival, and dedicated analytics stores.

### 18.3. Multi-Tenant SaaS by Merchant/Tenant

Sharding on **`merchantId`** skews whenever one mega-merchant dominates traffic. Evaluate compound keys, intra-tenant sharding, rate limits, or isolating large tenants. **Shard keys are not authorization**; APIs must still authenticate and enforce `tenantId` filters to stop cross-tenant leaks.

## 19. Scaling the Exact Bottlenecked Component

| Symptom | Check | Potential Action |
| --- | --- | --- |
| Replica set primary high write CPU | Query indexes, doc sizes, disk, `writeConcern` | Optimize first, then scale up or evaluate sharding |
| Replica set read overload | Read lag, `readPreference`, read-only nodes | Read splitting with clear consistency policy |
| High `mongos` CPU/connections | Router throughput, driver pools | Add/distribute `mongos` |
| One hot shard | Shard key/skew/hot document | Redesign key/queries/reshard where supported |
| All shards hot | Workload, total TPS, index overhead | Add shards and rebalance |
| ConfigServer pressure | Metadata activity, CS storage/CPU | Upgrade CS spec if managed SKU permits |
| Disk growth | Documents, indexes, oplog, fragmentation | Expand disk, archive, TTL |
| Multi-shard queries | `explain`/targeting | Change access pattern/indexes/shard key |
| Balancer overloading peak hours | Chunk migrations, write latency | Set off-peak active windows |
| Single `mongos` outage | App pinned to one router | Switch to multi-mongos URI/SRV |

Adding `mongos` does not raise shard write capacity; adding shards does not cure hot documents or unindexed queries.

## 20. Matrix: Choosing Replica Set vs. Sharding

| Criterion | Replica Set | Sharded Cluster |
| --- | --- | --- |
| Production HA | Yes, via election and proper topology | Yes, per shard/CS plus multi-mongos when configured properly |
| Write scalability | Single primary; mainly scale-up | Scale-out along shard key |
| Read scaling | Secondaries/read-only nodes | Across multiple shard primaries and read-only nodes per SKU |
| Storage scale-out | Limited by single-instance spec | Sharded collections split across shards |
| Consistency | Read/write concern, transactions | Same, plus distributed transaction semantics |
| Query logic | Simpler | Targeted vs. scatter; cross-shard joins/aggs |
| Index uniqueness | Easier to enforce | Constrained by shard key/index prefix rules |
| Network/operations | Fewer moving parts | `mongos`, CSRS, balancer, multiple shards |
| Minimum cost | Usually lower | More components and replica sets |
| Best for | Moderate data/load, read-heavy | Massive datasets/write TPS with well-distributed keys |

### 20.1. Decision Workflow

~~~mermaid
flowchart TD
    A["App needs managed MongoDB"] --> B{"Requires production HA?"}
    B -->|No| C["Standalone for sandbox only when appropriate"]
    B -->|Yes| D["Measure QPS/TPS, size/indexes, p99, and skew"]
    D --> E{"Does one primary suffice after tuning/scale-up?"}
    E -->|Yes| F["Replica set"]
    F --> G{"Read bottleneck?"}
    G -->|Yes| H["Read-only nodes / read splitting"]
    G -->|No| I["Keep replica set and monitor"]
    E -->|No| J{"Good shard key and migration plan?"}
    J -->|No| K["Redesign access patterns and key"]
    J -->|Yes| L["Sharded cluster sandbox benchmark"]
    L --> M{"SLO, balance, cost, consistency met?"}
    M -->|Yes| N["Controlled sharding rollout"]
    M -->|No| K
~~~

## 21. Migrating from a Replica Set to a Sharded Cluster

Do not assume a single one-click **Convert** button preserves all constraints with instant rollback. You can use **Data Transmission Service (DTS)** or supported migration/sync pipelines per version and topology.

~~~mermaid
flowchart TD
    SRC["Source replica set"] --> ASSESS["Assess indexes, schema, shard key, and oplog window"]
    ASSESS --> DEST["Provision sharded target with mongos/VPC"]
    DEST --> PREP["Create collections/indexes, shard key, and distribution"]
    PREP --> FULL["DTS full copy"]
    FULL --> CDC["Incremental data sync"]
    CDC --> VERIFY["Counts, sample hashes, transaction invariants, p95"]
    VERIFY --> GATE{"Cutover gate passed?"}
    GATE -->|No| FIX["Fix and continue syncing"]
    GATE -->|Yes| QUIESCE["Control source writes and sync lag"]
    QUIESCE --> SWITCH["Switch app URI to mongos HA"]
    SWITCH --> OBS["Observe, rollback/reconcile if needed"]
~~~

### 21.1. Pre-Migration Assessment Items

- Source/target MongoDB engine versions and driver compatibility.
- Shard keys and index constraints per collection.
- Unique indexes, `_id`, and business idempotency.
- Is the source oplog window large enough for full copy + CDC?
- Network access, VPC/region, and permissions for DTS.
- Special collections (capped/time-series) supported?
- Change streams, transactions, schema validators, indexes, TTLs.
- Special characters/encodings in field names.
- Does DTS preserve transaction boundaries? Some modes split transactions into individual statements.
- Dual-run quotas and costs for source + target.

### 21.2. Cutover and Rollback

1. Run baseline full copy and incremental sync.
2. Continuously monitor CDC lag and data validation.
3. Pause or throttle writes during the cutover window.
4. Wait for lag to hit near-zero and verify checkpoints.
5. Roll out the new `mongos` URI, testing reads/writes/latency.
6. Keep the source intact for rollback readiness.
7. Once the target accepts writes, **never simply flip the URI back to source** without reverse sync/reconciliation.

DTS docs updated 2026 list restrictions on MongoDB source/destination pairs, unique indexes, capped/time-series collections, and transaction replication. Always read the **Precautions and limits** page for your exact pair before starting.

## 22. Backups, PITR, and DR

### 22.1. Replication Is Not Backup

Because secondary/shard replicas mirror changes, bad deletes or corrupt writes replicate everywhere. Maintain independent backups and restores:
- Scheduled automatic backups per retention.
- Manual backups prior to migrations.
- PITR where supported by edition/version.
- Restore tests into a **separate** instance for verification.
- Cross-region DR aligned with RPO/RTO and data residency.

Sharded backups require **cross-shard consistency** provided by the platform. Never treat random independent per-shard snapshots as a transactionally consistent backup.

### 22.2. RPO, RTO, and Restore Drills

| Concept | Meaning | Verification Method |
| --- | --- | --- |
| RPO | Max data lost on restore | Test PITR/backup chain |
| RTO | Time to restore service | Restore + VPC/URI cutover + app smoke tests |
| Retention | Backup/oplog retention span | Test restoring an older point |
| Failover | Primary election within replica set/shard | Controlled node-role switch |
| DR | Full AZ/region loss | Test secondary site/failback |

Run tests solely on sandbox instances or authorized provider workflows. Never delete production databases to "prove backups work."

## 23. Security: RAM, Database Users, VPC, and Encryption

ApsaraDB for MongoDB is a **managed database**, yet security remains a shared responsibility. Allowing an ECS host through the firewall does not mean every Pod in ACK should read every collection.

### 23.1. Distinguishing RAM from MongoDB Users

| Identity | Managed By | Scope |
| --- | --- | --- |
| Alibaba Cloud RAM principal | RAM | Create/edit/delete instances, backups, whitelists, billing |
| MongoDB database user | MongoDB auth | Collection reads/writes, index creation, aggregations per DB role |
| ACK Pod service account | Kubernetes | Workload identity/RBAC for Kubernetes/cloud APIs per integration |
| Kubernetes Secret/Secret Manager | Secret delivery | Mounts URIs and credentials to authorized Pods |
| CI/CD migration account | MongoDB + RAM/DTS per workflow | Executes schema/index migrations and checks data |

**RAM instance management rights do not replace MongoDB authentication.** Conversely, MongoDB root does not need RAM permissions to alter VPCs or backups. Never share DB root across microservices.

### 23.2. Network Isolation

- Prefer private **VPC endpoints** by default; enable public endpoints only when strictly needed and risk-reviewed.
- Keep IP whitelists narrow; in ACK verify actual egress IPs per CNI/network mode.
- Configure Security Groups/NACLs/routes for exact TCP hosts and ports—never open `0.0.0.0/0` on production MongoDB.
- Separate production/staging accounts, VPCs, and credentials.
- With PrivateLink/CEN/cross-region links, verify exact ApsaraDB endpoint support instead of assuming VPC peering exposes every host automatically.

### 23.3. Encryption

The ApsaraDB Security White Paper lists **TLS in transit** and **TDE/encryption at rest** subject to edition support. Enforce:
1. Enable TLS and enforce driver certificate/hostname validation.
2. Manage certificate rotation and secrets separately.
3. Verify TDE/encryption, KMS key management, and backup encryption support per SKU/region.
4. Keep credentials out of images, public `application.yaml`, and startup logs.
5. Enforce least-privilege quotas/roles for migration, app, and observer accounts.

Never disable TLS certificate validation merely because DNS or CA trusts weren't configured properly.

### 23.4. Secret Rotation and Failover

When rotating MongoDB passwords:
- Plan Secret/credential provider updates.
- Confirm new Pods receive updated URIs/tokens.
- Verify database roles on the new user before revoking the old one.
- Roll out applications if drivers cache old credentials.
- Monitor auth failures, reconnects, and retries.
- Never reset the DB root password and restart everything blindly.

## 24. Capacity and Cost Estimation

### 24.1. Replica Sets Are Not Single Billable Nodes

A replica set contains multiple nodes for HA. Pricing depends on instance type, node count, storage class/capacity, and billing method. Sharded clusters add **multiple `mongos`, multiple shard replica sets, and ConfigServer**. 2026 "Billable items" pages break down charges by topology.

Preliminary conceptual model (not a quote):

\[
C_{\text{replica}}\approx C_{\text{instance/spec}}+
C_{\text{storage}}+C_{\text{backup}}+C_{\text{network}}+C_{\text{monitoring}}
\]

\[
C_{\text{sharded}}\approx
\sum_i C_{\text{shard}_i}+
\sum_j C_{\text{mongos}_j}+
C_{\text{configserver}}+
C_{\text{backup}}+C_{\text{network}}+C_{\text{ops}}
\]

**Exact pricing for ConfigServer, hidden/read-only replicas, backups, transfers, and bandwidth follows current product rate cards.** Never multiply one `mongod` price by logical shard count and call it total cost.

### 24.2. Capacity Must Account for Full Data Footprint

Suppose logical data + indexes equals 1 TiB on a topology with **3 data-bearing copies**. Rough estimate:

\[
RawReplicatedBytes\approx1\ \text{TiB}\times3=3\ \text{TiB}
\]

**This is not actual provisioned storage or billable size**: WiredTiger compression, oplogs, indexes, checkpoints, temp files, fragmentation, headroom, and SKUs alter totals significantly. Sharding partitions logical data across shards, while each shard still keeps HA replicas.

### 24.3. Shard Count Does Not Scale Throughput Linearly

Assume 30,000 writes/s; an idealized hypothesis check:

\[
WritesPerShard_{\text{ideal}}=\frac{30.000}{6}=5.000\ \text{writes/s}
\]

That holds **only under perfectly uniform write distribution**. In practice, hot tenants, global indexes, transaction fan-out, `mongos`/CS bottlenecks, replica lag, and disk IOPS yield much lower real throughput.

**Never pick six shards from simple division**; benchmark real queries, data distribution, and consistency first.

### 24.4. Headroom for Node Failures and Migrations

Size extra capacity for:
- Node failovers and secondary catch-up.
- Peak traffic coinciding with backups/index builds.
- Balancer/chunk migrations when adding shards.
- CDC migration dual-runs.
- Cluster upgrades/maintenance.
- `MongoClient` connection surges during ACK autoscaling.
- Unexpected document/index growth.

A cluster running every shard at 95% CPU has zero headroom for failover or chunk movement, regardless of "horizontal scalability" on paper.

### 24.5. When Is a Replica Set More Cost-Effective?

When single-primary write throughput suffices, a replica set avoids `mongos`, ConfigServer, multiple shard replica sets, resharding/migration overhead, and operational complexity. Sharded clusters become economical when workloads reach a scale where vertical scale-up or app-level sharding grows too costly or brittle. Compare **cost per successful business operation at matching SLOs**, not single-node prices across mismatched tiers.

## 25. Monitoring, SLOs, and Metric Interpretation

### 25.1. Application Dashboard

- HTTP QPS/RPS, p50/p95/p99, and error rates.
- `MongoClient` pool checkout wait times and socket timeouts.
- MongoDB read/write latencies, retryable writes, and transactions.
- Query fingerprints, examined-to-returned ratios, target shard counts.
- Business invariants: zero duplicate orders, non-negative inventory, freshness met.
- Post-failover timeouts, retry counts, and duplicate side effects.

### 25.2. Replica Set Dashboard

- Primary/secondary CPU, memory, IOPS, and disk.
- Network ingress/egress.
- **Replication lag**, oplog window, and member state.
- Connections, open cursors, slow operations.
- Election/stepdown/failover events.
- Read-only node saturation and stale-read incidents.
- Backup success/failure, retention, and restore readiness.

### 25.3. Sharded Cluster Dashboard

| Component | What to Watch |
| --- | --- |
| **`mongos`** | CPU, connections, routing, timeouts, metadata refreshes |
| **Shard primary** | Write QPS, CPU, disk, lock waits, slow queries |
| **Shard secondary** | Replication lag, read QPS, resource pressure |
| **ConfigServer** | Resource health, config metadata stability, capacity |
| **Balancer** | Chunk migrations, failed rounds, backlog, and skew |
| **Cluster-wide** | Uneven bytes/docs/writes per shard, scatter-gather, p99 |
| **Backup/DTS** | Task state, lag, backup jobs, archive retention |

In ApsaraDB Console **Node Monitoring**, filter by specific node roles; group averages can mask one hot shard. 2026 docs note metric variations by storage type/version—a chart showing `0` may indicate unsupported telemetry rather than zero load. Cross-verify with product docs and external observability.

### 25.4. Data Skew Ratio

Suppose six shards hold document sizes:
- 500 GB, 500 GB, 500 GB, 500 GB, 500 GB, 1,500 GB.

Total 4,000 GB, mean ~667 GB, yet one shard is triple its peers. A simple ratio:

\[
SkewRatio=\frac{\max(ShardBytes)}{\operatorname{mean}(ShardBytes)}
=\frac{1.500}{4.000/6}=2,25
\]

This metric highlights **storage** imbalance, not write-hotness. Track write TPS, CPU, query targeting, and hot documents alongside it.

### 25.5. Safe Logging

Never log connection URIs containing passwords, full PII documents, tokens, or credentials. Log:
- Correlation IDs.
- Query patterns/fingerprints.
- Permitted collection names and index/plan metadata.
- Read preference/concern during consistency triage.
- Server error codes and timeout causes.
- Request duration, resolved target type, and retry counts.

## 26. Troubleshooting Replica Sets and Sharded Clusters

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Writes fail post-election | Client pinned to old primary, bad connection string | Multi-host replica set URI and topology discovery |
| `NotPrimary`/`NotWritablePrimary` | Node role changed | Driver failover/reconnect, retryable writes |
| Newly written data missing on read | Reading lagged secondary | `readPreference`, `readConcern`, causal sessions |
| Majority write timeout | Missing acks/quorum or lag | Member states, network, disk, `writeConcern` |
| Write succeeded despite client timeout | Lost acknowledgment | Business idempotency keys, readbacks |
| Single `mongos` endpoint timeout | Router failed | Multi-mongos URI/SRV |
| Collection unevenly distributed | Missing `sh.shardCollection` or balancer stalled | `sh.status()`, distribution, balancer |
| Very slow sharded queries | Scatter-gather, missing index, poor shard key | `mongos` explain, `nShards`, keys/docs examined |
| One shard full, others empty | Skew/hot key/chunk or zone policy | Balancer state, shard-key distribution |
| Unique index rejected | Shard key violates uniqueness prefix rule | Key/index prefix and MongoDB version |
| Query timeouts during balancing | Heavy chunk migration I/O | Balancer window, shard metrics |
| `TooManyConnections` | Oversized `MongoClient` pools / ACK scale-out | Pools, `mongos`, per-server connection counts |
| `SSLHandshakeFailure` | Wrong CA/hostname/driver TLS | Cert validation, endpoints, system clock |
| `AuthenticationFailed` | Wrong DB user, `authSource`, stale Secret | URI credentials, user roles |
| No route/timeout | Bad VPC/SG/allowlist/DNS | Actual source IP, VPC, TCP port |
| High DTS lag | Source write rate, oplog, target capacity | DTS task, oplog window, target disk |
| Restore failed | Backup chain/log/edition/quota | Backup/PITR docs and restore job |
| High storage growth | Indexes, oplog, TTL, fragmentation | Per-node disk breakdown |
| Duplicate events/orders | Non-idempotent retries | DB constraints, request keys, outbox |
| Fast in dev, slow in prod | Skewed data / different working set | Realistic load tests and `explain` |

### 26.1. Investigation Flow

~~~mermaid
flowchart TD
    A["App failing or slow"] --> B{"Connectivity/auth error?"}
    B -->|Yes| C["VPC/URI/Secret/TLS/allowlist"]
    B -->|No| D{"Node role or mongos error?"}
    D -->|Yes| E["Replica election, topology discovery, multi-mongos"]
    D -->|No| F{"One shard hot or query scattering?"}
    F -->|Yes| G["Shard key, index, explain, balancer"]
    F -->|No| H["Transaction conflicts, disk/CPU, pool, CDC"]
    C --> I["Verify SLO and business invariants"]
    E --> I
    G --> I
    H --> I
~~~

**Fix the right layer.** Never grant DB root or open public CIDRs for an application timeout; never add `mongos` nodes to fix a single hot document.

## 27. Hands-On Lab A: Replica Set, Read Preference, and HA

**Prerequisites:** ApsaraDB replica set sandbox with verified name/region/VPC, scoped MongoDB user, and `mongosh` or demo app. Never touch production nodes or expose URIs/passwords.

### 27.1. Preparation

1. Create a sandbox replica set or use an approved test instance.
2. Copy the real **`ConnectionStringURI`** containing all members and the `replicaSet` ID.
3. Verify VPC, Security Group/whitelist, and TLS.
4. Create a DB user scoped only to **`lab.products`**.
5. Record instance version, storage, AZs, and billable items.
6. Seed a small synthetic dataset with zero real customer data.

### 27.2. Execution

~~~javascript
use lab

db.products.insertOne({
  _id: "sku-lab-1",
  name: "Example jacket",
  priceMinor: 250000,
  updatedAt: new Date()
});

db.products.createIndex({ name: 1 });
db.products.findOne({ _id: "sku-lab-1" });
db.products.find({ name: "Example jacket" }).explain("executionStats");
~~~

These use **`mongosh` syntax**, assuming the DB user holds insert/index privileges in sandbox. Configure `readPreference`/`writeConcern` on drivers, sessions, or collections per version docs.

Next:
1. Test reads with **`primary`**.
2. Test **`secondaryPreferred`** if valid read nodes exist; record lag and SLO.
3. Run writes with `writeConcern: majority`.
4. Watch node roles/replication lag in monitoring.
5. If the provider supports **manual role switches** in sandbox, run an approved switch and measure driver reconnect duration.
6. Confirm retries with the same business key produce zero duplicate writes.

### 27.3. Results

| Test | Read Preference | Write Concern | p95 Latency | Failover/Retry | Notes |
| --- | --- | --- | --- | --- | --- |
| Point read | primary | — | ... | ... | ... |
| Read secondary | secondaryPreferred | — | ... | ... | ... |
| Insert | primary | majority | ... | ... | ... |
| Role switch | primary | majority | ... | ... | ... |

Never fabricate measurements. If manual switches aren't permitted, simulate driver disconnects and note explicitly that real failover was not run.

## 28. Hands-On Lab B: Sharding, Shard Keys, and `explain`

**Prerequisites:** A **sharded cluster sandbox** with at least two shards per SKU/Console, `mongos` URI, and test collection admin rights. Synthetic test data only.

### 28.1. Choosing the Key

Assume most requests lookup/update orders by **`orderId`**. Choose **hashed `orderId`** for distribution experiments while noting that `tenantId`-only queries will scatter.

### 28.2. Steps

1. Connect via the **`mongos`** URI, never direct shard endpoints.
2. Create DB **`lab`** and collection **`orders`** where permitted.
3. Create a hashed index on `orderId`.
4. Shard the collection per version-supported syntax.
5. Insert a controlled batch spanning diverse `orderId`s.
6. Wait for the balancer within sandbox bounds.
7. Inspect `sh.status()` and shard distribution metrics.
8. Run `explain("executionStats")` for point lookup by `orderId` and query by `tenantId` alone.
9. Compare targeted shards, latency, and `docsExamined`.
10. Draft a key-change plan assuming `tenantId` queries later dominate.

~~~javascript
// mongosh in a sharded cluster sandbox.
// From MongoDB 6.0+, sh.enableSharding is typically no longer required.
// On older versions, check version-specific docs before enabling.

use lab
db.createCollection("orders");
db.orders.createIndex({ orderId: "hashed" });
sh.shardCollection("lab.orders", { orderId: "hashed" });

// Create only 20 small records; real benchmarks need representative scale.
for (let i = 1; i <= 20; i++) {
  db.orders.insertOne({
    orderId: "ORDER-" + i,
    tenantId: i % 4,
    status: "CREATED",
    amountMinor: i * 1000
  });
}

sh.status();
db.orders.find({ orderId: "ORDER-1" }).explain("executionStats");
db.orders.find({ tenantId: 1 }).explain("executionStats");
~~~

**Note:** With only 20 documents, the balancer may not split chunks across shards; this verifies commands/plans rather than real data-distribution benchmarking. Command permissions and auto-split behavior vary by MongoDB version; verify on your instance. Never loop millions of inserts in production to force balancing.

### 28.3. Report Table

| Test | Key in Predicate | Targeted Shards | Documents Examined | p95 |
| --- | --- | --- | --- | --- |
| Point by `orderId` | `orderId` | ... | ... | ... |
| Lookup by `tenantId` | `tenantId` | ... | ... | ... |
| Cluster-wide aggregation | None | ... | ... | ... |

### 28.4. Key Selection Exercises

Given three workloads:
- **A:** 95% GET by `orderId`.
- **B:** 80% GET all orders for one merchant.
- **C:** 90% append events ordered by `createdAt`.

Propose a hashed/range/compound key and list **at least two trade-offs** for each. No single key works best for all three.

## 29. Hands-On Lab C: Migration and Restore Planning

### 29.1. Replica Set → Sharded Target

1. Check source/target versions and DTS supported topologies.
2. Inventory collections, indexes, TTLs, data sizes, and oplog window.
3. Select shard keys for collections needing sharding.
4. Provision target sandbox with `mongos`/ConfigServer/shards.
5. Pre-create indexes/collections and enable sharding properly.
6. Run full data migration test.
7. Enable incremental sync where DTS supports it.
8. Generate new writes at source and measure lag.
9. Validate counts, hashes, and business invariants.
10. Throttle source writes, cut over test app to `mongos` URI.
11. Test planned rollback handling if target already received writes.
12. Clean up resources per policy without touching real sources.

### 29.2. Restore Drill

- Take a backup of the test collection/instance per product capabilities.
- Pick a valid PITR/backup timestamp.
- Restore to an isolated sandbox instance.
- Verify indexes, user roles, collection counts, sample docs, and sharding metadata.
- Point the test app over the new VPC path.
- Record actual RPO/RTO, costs, and encountered issues.

## 30. Case Study: E-Commerce Platform

### 30.1. Hypothetical Workload

A retail platform has:
- 2,000 merchants, including 10 very large ones.
- Multi-attribute product catalog, 1 million SKUs, images in OSS.
- 20,000 GET/s during sales and 3,000 writes/s.
- 90% GET product by `skuId`, 5% filter by merchant, 5% analytics.
- Spring Boot API on ACK, MongoDB over VPC.
- Internal SLO requiring GET p95 under 100 ms (**not a MongoDB guarantee**).

### 30.2. Phase 1: Replica Set

Start with a right-sized multi-zone replica set and optional read-only node; cache hot catalog in Tair and add indexes for `skuId`, `category`, and `merchant`. Keep images in OSS. Monitor primary write CPU, secondary lag, and p99.

**Do not shard right away** if read bottlenecks can be solved with caching, indexes, and read nodes.

### 30.3. Phase 2: Sharding Once Writes and Data Outgrow Thresholds

Once write volume/dataset outgrows practical single-primary capacity:
- Measure `merchant`/`skuId` distribution.
- Evaluate **hashed `skuId`** as shard key since point GET/UPDATE by `skuId` dominates.
- Queries by `merchantId` may scatter; evaluate read models or secondary indexes.
- Monitor `mongos` latency, shard QPS, and balancer activity.
- Test read/write concerns, migration/uniqueness, and failovers.
- Retain a rollback plan and CDC validation.

### 30.4. Failure Scenarios

| Incident | Proper Response |
| --- | --- |
| Primary role switch | Driver topology discovery + bounded retries |
| `mongos` A fails | Multi-mongos URI/SRV fails over routers |
| VIP merchant triggers hot traffic | Rate limit, revisit key/tenant isolation |
| Shard 2 fills disk | Scale storage, investigate skew/balancer |
| Database password leaked | Revoke/rotate and audit—don't just swap URI |
| Accidental collection `DELETE` | Restore from backup/PITR—don't wait on replication |
| DTS lag during cutover | Hold target writes, wait/investigate |
| Queries by `merchantId` slow down | Explain scatter-gather, update read models/keys |

## 31. Production Checklist and Misconceptions to Avoid

### 31.1. Checklist

- [ ] Verified workload fits the MongoDB document model rather than merely avoiding SQL.
- [ ] Measured DB size, indexes, active working set, read/write TPS, and p95/p99.
- [ ] Tuned queries, indexes, and caching before adopting sharding.
- [ ] Avoided standalone deployments in production needing high availability.
- [ ] Replica sets use multi-node `ConnectionStringURI`, never pinning one primary endpoint.
- [ ] Configured `readPreference`/`readConcern`/`writeConcern` per operation rather than routing all reads to secondaries.
- [ ] Monitored replication lag and primary election events.
- [ ] Sharded clusters connect via multi-mongos URI or supported SRV.
- [ ] Blocked regular app CRUD from connecting directly to shards or ConfigServer.
- [ ] Explicitly sharded collections needing distribution.
- [ ] Reviewed shard keys for cardinality, skew, targeted queries, and growth.
- [ ] Verified unique constraints and `_id` semantics post-sharding.
- [ ] Verified targeted vs. scatter queries with `explain` and measured real cost.
- [ ] Configured balancer windows and pre-splitting/resharding plans per docs.
- [ ] Designed protections against hot documents and VIP tenant skew.
- [ ] Kept transactions short and bounded; handled `UnknownTransactionCommitResult` and idempotent retries.
- [ ] Aligned data models and schema validation with upgrades and rollbacks.
- [ ] Connected strictly via VPC/private endpoints, allowlists, and TLS where supported.
- [ ] Enforced least-privilege DB users—never shared root across apps.
- [ ] Distributed credentials via secret managers/Kubernetes Secrets; never logged URIs.
- [ ] Built separate dashboards for `mongos`, shards, ConfigServer, balancer, and per-node metrics.
- [ ] Configured alarms for CPU, disk, connections, lag, slow queries, and backup failures.
- [ ] Tested backup/restore/PITR and DR against RPO/RTO.
- [ ] Verified DTS compatibility, CDC lag, and data integrity for migrations.
- [ ] Avoided assuming cutover rollback only needs reverting the URI after target writes begin.
- [ ] Budgeted shards/`mongos`/ConfigServer, read-only nodes, backups, network, and ops.
- [ ] Assigned owners/runbooks, version-upgrade plans, and safe failover test procedures.

### 31.2. Common Misconceptions

| Misconception | Accurate Fact |
| --- | --- |
| "Multi-node replica sets split writes evenly." | Only one primary accepts writes normally |
| "Secondaries always return the latest data." | Replication lags; consistency depends on `readConcern`/sessions |
| "Hidden nodes can always become primary." | Per ApsaraDB SKU docs, hidden nodes cannot be elected primary |
| "`w:majority` prevents all data loss." | Protects per semantics and topology; backups/DR remain mandatory |
| "Buying 4 shards automatically balances data across all 4." | You must shard collections with good shard keys and balancer |
| "Hashed keys are always best." | Better write spread, yet range/tenant queries can scatter |
| "Adding shards fixes a hot document." | One document remains a single contention point |
| "Unique indexes work the same in sharded clusters as replica sets." | Shard-key prefix rules apply and must be reviewed |
| "`mongos` stores data." | `mongos` routes; shards store data; CS stores metadata |
| "One `mongos` is enough for HA." | Configure multi-mongos URIs/SRV |
| "Adding `mongos` raises per-shard write capacity." | Scales routers only; shards retain their own limits |
| "A replica set replaces backups." | Bad mutations replicate everywhere |
| "VPC connectivity equals DB authentication." | Network and auth are separate layers |
| "Schemaless means no validation needed." | Contracts, indexes, and versioning remain vital |
| "DTS always preserves transaction boundaries." | Check exact task-type limitations |
| "Rolling back after cutover only needs swapping the URI back." | Target writes need reverse sync/reconciliation |

## 32. Official Documentation to Cross-Check

Verify all capabilities against exact MongoDB version/SKU, region, and deployment date. Official sources referenced:

1. [Replica set instances — ApsaraDB for MongoDB](https://www.alibabacloud.com/help/en/mongodb/product-overview/replica-set-instances) — roles of primary, secondary, hidden, read-only, HA.
2. [Sharded cluster instances](https://www.alibabacloud.com/help/en/mongodb/product-overview/sharded-cluster-instances) — `mongos`, shard replica sets, ConfigServer, and component scaling.
3. [Functions and features](https://www.alibabacloud.com/help/en/mongodb/product-overview/functions-and-features) — managed architectures and service capabilities.
4. [Configure sharding to maximize performance](https://www.alibabacloud.com/help/en/mongodb/use-cases/configure-sharding-to-maximize-the-performance-of-shards) — shard keys, hashed/range, `sh.shardCollection`, and balancer.
5. [How a replica set works](https://www.alibabacloud.com/help/en/mongodb/use-cases/how-a-replica-set-in-mongodb-works) — elections, read preferences, and write concerns.
6. [Connect to replica set for read/write splitting and HA](https://www.alibabacloud.com/help/en/mongodb/use-cases/connect-to-a-replica-set-instance-and-implement-read-or-write-splitting-and-high-availability) — `ConnectionStringURI` and node roles.
7. [Connect to sharded cluster](https://www.alibabacloud.com/help/en/mongodb/user-guide/connect-to-a-sharded-cluster-instance) — multi-mongos URI/SRV, private endpoints, and limits.
8. [Use a connection string URI with sharded cluster](https://www.alibabacloud.com/help/en/mongodb/use-cases/use-a-connection-string-uri-to-connect-to-a-sharded-cluster-instance) — `mongos` HA and load balancing.
9. [Transactions and Read/Write Concern](https://www.alibabacloud.com/help/en/mongodb/use-cases/transactions-and-read-write-concern) — atomicity, distributed transactions, consistency.
10. [Backup and Restore Overview](https://www.alibabacloud.com/help/en/mongodb/user-guide/data-backup-and-restoration/) — backup/PITR by topology.
11. [Configure automatic backups](https://www.alibabacloud.com/help/en/mongodb/user-guide/configure-automatic-backup-for-an-instance) — backup schedules, log retention, and limits.
12. [Node Monitoring](https://www.alibabacloud.com/help/en/mongodb/user-guide/basic-monitoring) — metrics by role/node.
13. [Billable items](https://www.alibabacloud.com/help/en/mongodb/product-overview/billable-items) — billing dimensions by architecture.
14. [ApsaraDB security white paper](https://www.alibabacloud.com/help/en/mongodb/support/security-white-paper) — auth, VPC, TLS/TDE, backups.
15. [DTS MongoDB migration considerations](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mongodb-database) — migration pairs and data limits.
16. [Migration between ApsaraDB MongoDB instances](https://www.alibabacloud.com/help/en/mongodb/user-guide/migrate-data-from-an-apsaradb-for-mongodb-instance-to-another-apsaradb-for-mongodb-instance) — full/incremental migration.

**Version note:** Help Center pages may describe MongoDB 4.2, 4.4, 5.0, 6.0, or 8.0 concurrently. For instance, **`sh.enableSharding` is no longer mandatory starting in MongoDB 6.0** per ApsaraDB docs, and **`refineCollectionShardKey`/`reshardCollection`** depend on version and managed support. Always check your instance version before running admin commands.

**Conclusion:** **Replica sets** are the right fit when HA, read scaling, and single-primary write capacity remain sufficient after optimization; **sharded clusters** fit when data and writes genuinely require horizontal distribution and the team can manage shard keys, `mongos`/ConfigServer/balancer, unique index constraints, and migrations. Never decide purely on GB size or node counts—base your choice on **query patterns, consistency, SLOs, load distribution, RPO/RTO, security, and total cost** within your Alibaba Cloud architecture.
