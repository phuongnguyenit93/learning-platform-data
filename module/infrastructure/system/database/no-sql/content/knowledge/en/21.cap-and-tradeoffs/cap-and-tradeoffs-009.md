# One System Can Have Multiple Modes and Guarantee Scopes

When learning the **CAP theorem**, learners often encounter simple labels like "system A is CP," "system B is AP," or "NoSQL trades consistency for availability." Those labels help kick off discussions, yet easily turn into mistakes when designing real products.

**The exact same NoSQL database can offer multiple consistency modes and multiple guarantee scopes.** A read on the leader can have different semantics from a read on a follower; a write acknowledged by one replica differs from a write waiting on a quorum; a multi-item transaction differs vastly from a single-key atomic operation; one deployment region may keep accepting writes during a split while another rejects; an index or cache can update asynchronously even after source data commits.

Instead of asking:

~~~text
"Is this database CP or AP?"
~~~

a far more useful question is:

~~~text
"For operation O, data scope S, topology T,
configuration C, client location R, and failure type F:
 - which values can be returned?
 - at what milestone is a write ACKed?
 - does the operation stay served during a network partition?
 - does the transaction cover the business invariant?
 - after failover/timeout, what must the client do?"
~~~

This lesson builds that way of thinking from CAP, consistency levels, and common configuration knobs, then illustrates them across several NoSQL families. At the end are a decision matrix, contract templates, Java examples, and scenario exercises.

> **Note:** Examples of MongoDB, Cassandra/ScyllaDB, DynamoDB, Azure Cosmos DB, Redis, etcd, and related systems solely illustrate **which guarantee dimensions to ask about**. Features, setting names, limits, multi-region behavior, and APIs vary by version, edition, and topology. Never infer a production commitment solely from a product name or summary tables here; verify the official contract for the exact mode you run.

## 1. Read CAP Accurately Before Discussing Modes

CAP stands for:

- **C — Consistency:** in the classic CAP formulation, relates to **linearizability / single-copy consistency**, not every meaning of the word consistency.
- **A — Availability:** requests sent to non-failing nodes in the modeled system receive a valid response without being blocked indefinitely waiting on unreachable components.
- **P — Partition tolerance:** the model permits messages between groups of nodes to be lost or delayed indefinitely while nodes inside each group keep running.

During a **network partition**, a distributed system cannot simultaneously guarantee linearizable consistency and availability for **every involved operation** in the CAP model. The system must define rules choosing which operations proceed, which reject/wait, or which accept weaker visibility.

### 1.1. "Consistency" in CAP Is Not Every Kind of Consistency

In practice, the word *consistency* appears everywhere:

| Term | What Is Being Discussed |
|---|---|
| **CAP consistency** | Linearizability over the operations under consideration |
| **Read consistency** | Which versions readers may see, and from where |
| **Causal consistency** | Cause-and-effect ordering between operations is preserved |
| **Session guarantees** | Read-your-writes, monotonic reads, monotonic writes, etc. |
| **Transaction isolation** | How concurrent transactions can observe/write state |
| **ACID consistency** | Data rules/invariants preserved across valid transactions |
| **Convergence** | Replicas eventually reach identical state under conditions |

A product mentioning "eventually consistent reads" may apply that to one specific read API; it does **not mean** all of its writes, transactions, and indexes share that same guarantee.

### 1.2. "Availability" in CAP Differs from Uptime SLAs

A cluster hitting 99.99% annual uptime does not prove it preserves **CAP availability under all partitions**. Real-world uptime measures serving windows against SLOs and fault environments; CAP evaluates a logical property of a distributed model.

Conversely, a system choosing linearizability and **rejecting certain writes** when quorum is lost can still achieve very high operational uptime when severe partitions are rare.

### 1.3. P Is Not an Optional Toggle Switch

On real networks, message disruptions between nodes cannot be ruled out completely. Running a single replica or placing nodes close together reduces complexity, yet does not erase communication failures between components if the system is genuinely distributed.

Hence "pick two of C, A, P" is a misleading mnemonic. More accurately: **during a partition, for operations requiring linearizability, components cannot simultaneously keep accepting all requests independently without coordinating**.

### 1.4. Three-Node Example Split into Two Sides

~~~mermaid
flowchart LR
    subgraph L["Network Side 1"]
      A["Replica A"]
      B["Replica B"]
    end
    subgraph R["Network Side 2"]
      C["Replica C"]
    end
    A <--> B
    B -.-x C
    A -.-x C
~~~

Suppose data has three replicas A, B, C; A–B remain connected while C is isolated.

- If writes require a **2/3 quorum** and the protocol properly enforces leaders/quorums, side A–B can continue serving writes while side C lacks quorum and rejects writes.
- If both sides keep accepting local writes, the system needs reconciliation rules once connectivity returns; linearizable single-copy behavior cannot be guaranteed retroactively merely because data later converges.
- A stale read on C might still succeed while new writes are blocked, if the API supports a weaker read mode.

**The very same cluster** in this scenario can be **available for weak reads**, **unavailable for strong writes** on one side, and **available for strong writes** on the other. A single cluster-wide CP/AP label erases this vital nuance.

## 2. What Is the Unit to Which a Guarantee Applies?

Never ask "how consistent is the database?" without specifying **the data unit** and **the API**.

~~~mermaid
flowchart TD
    OP["One operation"] --> KEY["One key/item/document"]
    KEY --> PART["One logical partition"]
    PART --> SHARD["Multiple partitions/shards"]
    SHARD --> CLUSTER["One cluster"]
    CLUSTER --> REGION["Multiple regions"]
    REGION --> SERVICES["Multiple databases/services"]
~~~

Common boundaries:

| Scope | Example | Design Question |
|---|---|---|
| **One key** | Flip Seat A1 status | Is an atomic conditional write enough? |
| **One document** | Edit Order with embedded line items | Is the document update atomic? |
| **One logical partition** | Order and OrderLine share a partition | Does a batch transaction cover both items? |
| **Multiple shards** | Order and Inventory on different shards | Where does distributed transaction/coordination live? |
| **One cluster** | Quorum reads/writes | How do membership, failover, and consistency work? |
| **Multiple regions** | Orders from Asia and Europe | Single writer or multi-writer with conflict resolution? |
| **Multiple services** | Order + Payment gateway | Without a shared transaction, which workflow applies? |

### 2.1. Atomic Single Item Does Not Prove Multi-Item Atomicity

Updating an Inventory item with condition `available >= quantity` can be atomic at item scope. However, if Order lives in another item, writing Inventory and creating Order **do not automatically form an all-or-nothing unit**.

### 2.2. Snapshot Reads Do Not Equal Serializable Transactions

A transaction may read a consistent snapshot yet still allow **write skew** when two transactions update different records relying on a shared invariant. Isolation scope and isolation levels must be verified explicitly.

### 2.3. Partitions Can Have Different Owners

A cluster holds thousands of partitions. One partition losing its leader/quorum may halt strong writes while all other partitions continue normally. Thus **cluster availability** is never a single cluster-wide boolean across all keys at all times.

### 2.4. Cross-Region Can Be a Separate Replication Layer

A write committed in a primary region may replicate asynchronously to a secondary region. A sound regional transaction is not necessarily committed atomically across all regions. Secondary reads can return an older snapshot even while primary source data is fully consistent.

## 3. Along Which Dimensions Can One System Have Multiple Modes?

These dimensions commonly coexist:

| Configuration Dimension | Example Choices | What Changes? |
|---|---|---|
| **Read consistency** | Weak/eventual, session, quorum, strong, linearizable per API | Which version a read may return |
| **Write acknowledgment** | Local, leader, multiple replicas, quorum | Milestone at which writes confirm |
| **Durability** | Memory buffer, journal/fsync, replicated durable | Which crash types writes survive |
| **Read location** | Leader, follower, nearest replica | Staleness, latency, routing |
| **Transaction API** | Single-item, conditional, multi-item, partition-local | Atomicity/isolation of grouped ops |
| **Partition scope** | Single partition, multiple shards | Coordination required |
| **Region topology** | Single writer, multiple writers, active–passive | Partition behavior and conflict resolution |
| **Session state** | With/without causal token/bookmark | Ability to read your own writes |
| **Index/read model** | Primary record, secondary index, search cache | Propagation lag and visibility |
| **Failure state** | Healthy, replica lag, partition, failover | Which API groups keep serving |

These dimensions are **partially independent**, though products do not support every combination. For example, strong reads from an arbitrary replica in any region may be restricted; some transactions require specific read/write concerns or cluster modes.

### 3.1. Default Config Is Not Necessarily Active Config

A service may default to eventual reads while allowing clients to opt into strong reads on supported requests. A team might rely on SDK defaults unaware that admins changed cluster settings. Record both **server configuration and client request options**.

### 3.2. Similar Terms Carry Different Semantics

Words like `quorum`, `strong`, `majority`, `snapshot`, and `serializable` appear across many products with different preconditions and constraints. You cannot copy a config name from Cassandra to MongoDB and assume identical linearizability.

### 3.3. One Endpoint Set Can Combine Multiple Modes

Example:

~~~text
GET /products
    -> search index eventually updated

GET /inventory/{sku}
    -> strongly consistent source read

POST /reservations
    -> conditional write on authoritative stock

GET /orders/{id}
    -> session read-your-writes

GET /analytics/sales
    -> snapshot of hourly materialized view
~~~

All belong to one product system yet **do not share the same freshness, isolation, or availability contract**.

## 4. Read Consistency: Common Options

### 4.1. Eventual Consistency

When no new writes arrive and delivery/repair conditions hold, replicas eventually converge to identical state. During replication lag, a reader can see an older version.

~~~text
T0: Replicas A, B: Stock=10
T1: Client updates A: Stock=8
T2: Reader on B: Stock=10 (stale)
T3: Replication reaches B
T4: Reader on B: Stock=8
~~~

**Eventual does not mean a concrete time bound.** Claiming "data lags at most 2 seconds" requires an explicit bounded-staleness guarantee or a measured SLO—it cannot be inferred from the word eventual.

### 4.2. Read-Your-Writes

After Client A succeeds on a write, subsequent reads within **the same session** must observe that write or a newer version, within the session guarantee's scope.

~~~text
A: POST changeAddress -> ACK
A: GET profile -> must see new address (within guaranteed session scope)
B: GET profile -> may still see old address under weaker read mode
~~~

Enforcing this with lagging replicas may require session tokens, routing, barriers, or waiting for replica catch-up. Not every application session is automatically recognized as a causal session by the DB.

### 4.3. Monotonic Reads

Once a client observes version 8, subsequent reads within the guarantee scope must not regress to version 7. This differs from read-your-writes: the client might be observing another user's writes.

### 4.4. Causal Consistency

If operation B causally depends on A, anyone observing B under a causal model must also observe A within the promised scope.

~~~text
A: creates Post P.
B: after reading P, writes Comment C referencing P.
C: sees Comment C without seeing Post P yet.
~~~

While eventual consistency allows that transient state, it violates causal visibility if the app requires P → C ordering. Causal consistency preserves cause–effect order, yet **does not impose a total order across independent operations**.

### 4.5. Strong / Linearizable Read

Under linearizability, each operation appears to occur atomically at a point between invocation and response, respecting real-time order of completed operations. A read completing after an ACKed write must observe that write or a newer valid version within the guaranteed object/operation scope.

**Not every API named "strong" provides global linearizability across all partitions and regions.** Verify scope alongside write concern, leader, and quorum requirements.

### 4.6. Consistent Prefix

A reader observes a **prefix of writes in committed order**, never seeing a later write while missing an earlier one. This is a distinct guarantee from read-your-writes or linearizability.

### 4.7. Bounded Staleness

A mode may bound staleness by time or version/operation count under stated conditions. Read carefully:

- Over what scope is the bound measured?
- When a replica is partitioned, does the read wait, error, or return stale data?
- Does the bound apply cross-region and across all APIs?
- Is the number a hard system limit or merely an operational SLO?

Never use the term "bounded staleness" if you only monitor average latency.

## 5. Write Acknowledgments Differ from Read Consistency

A write may be ACKed after:

~~~text
1. Leader accepts into RAM.
2. Local log is appended.
3. Local log is fsynced per durability policy.
4. Some replicas receive the write.
5. Quorum confirms per system protocol.
6. Replicas apply the write to the state machine.
7. Cross-region replicas synchronize too.
~~~

Not every database implements or exposes all seven milestones. What matters is **which milestone your current config's ACK confirms**.

### 5.1. Fast ACKs and Data-Loss Windows

If ACKed while sitting only on one leader, permanently losing that leader before replication can leave surviving nodes without that write, depending on protocol. ACKing after durable quorum writes typically strengthens single-node fault tolerance in the right topology, trading off latency and availability.

### 5.2. Quorum ACKs Do Not Replace Idempotency

A client can time out **after a write committed**, missing the ACK. Resending `DECREMENT Stock by 2` as a fresh intent can deduct stock twice. You need `commandId`/`reservationId` for reconciliation or deduplication.

### 5.3. One Setting May Affect Durability Rather Than Isolation

Enabling journal sync or wait-for-majority strengthens guarantees that writes persist/replicate before ACK. It **does not turn snapshot transactions into serializable ones** or create multi-item atomicity.

### 5.4. Read Write Concern and Read Concern Together

To claim reads after a write always see the new result, inspect both **write ACK semantics** and **read consistency/routing**. Raising write concern while still reading a lagging secondary in eventual mode will not give you read-your-writes.

## 6. Quorums R/W: A Useful Model That Is Easily Overstated

A common model for replicated data uses:

- \(N\): number of replicas of a key.
- \(R\): number of replicas participating in a read.
- \(W\): number of replicas required to confirm a write.

Given **the same static replica set** and quorums drawn from identical membership:

\[
R + W > N
\]

then read and write replica sets **must mathematically intersect**.

Example with \(N=3\):

| R | W | R + W > 3? | Intuition |
|---:|---:|---|---|
| 1 | 1 | No | Read can hit a replica missing the write |
| 1 | 3 | Yes | If write reached all, reading any replica intersects |
| 2 | 2 | Yes | Any two 2/3 quorums intersect |
| 3 | 1 | Yes | Reading all intersects the write |
| 2 | 1 | No | Read may miss the single written replica |

### 6.1. Intersection Is a Combinatorial Condition, Not Proof of Linearizability

From \(R+W>N\) you **must not automatically conclude** a database offers linearizable reads/writes. You still must check:

- Concurrent writes and winner-selection rules.
- Clock skew when using last-write-wins timestamps.
- Read repair and anti-entropy.
- Temporary replicas and hinted handoff.
- Topology/membership changes.
- Split-brain, leader elections, and conflict resolution.
- Durable ACK levels and recovery.
- Write ordering and how reads reconcile responses.

Intersecting quorums only show **at least one node sits in both sets**, not that this node holds the right value under a linearizable order in every execution.

### 6.2. Sloppy Quorums Complicate Things Further

In some Dynamo-style designs, when preferred replicas are unreachable, temporary fallback nodes accept writes and forward them later. If read/write quorums span different physical sets, \(R+W>N\) over a static preference list no longer proves real overlap.

### 6.3. Per-Datacenter Quorums

A local quorum setting may require a majority **within the current region/datacenter**. That is not equivalent to a global quorum across all regions. Cross-region disconnects can leave two datacenters processing writes under separate semantics.

### 6.4. Bigger Quorums Are Not Always Better

Raising W requires more replicas to reply before ACKing, altering latency and availability during faults. Raising R helps surface newer versions in some protocols while requiring more responses. **Tune R/W to your engine and workload**, rather than blindly maximizing parameters from a formula.

## 7. Same System: Read Paths and Write Paths Can Differ

A retail service has varied needs:

~~~text
Product catalog:
    read-heavy, tolerates briefly stale prices

Inventory:
    reservations must never exceed stock

Order details:
    user who just edited address expects to see it right away

Search:
    tolerates index lag within UX limits

Payments:
    must never charge twice on retries
~~~

All operations may touch the same product database yet require different contracts:

| Endpoint | Read/Write Path | Required Guarantee |
|---|---|---|
| `GET /catalog` | Replica/index/cache | Eventual fits if UX accepts it |
| `GET /orders/{id}` after edit | Source/session read | Read-your-writes |
| `POST /inventory/reserve` | Atomic conditional write | No overselling in owner scope |
| `POST /orders` | Transaction/conditional create | Unique OrderId, no lost event intent |
| `GET /analytics` | Snapshot/materialized view | Explicit data cutoff, lag allowed |
| `POST /payments/capture` | External gateway | Separate idempotency and reconciliation |

### 7.1. Weak Read Modes Do Not Force Weak Writes

Eventual catalog reads from an index can coexist peacefully with atomic conditional reservation writes on the source. Never call the whole database "eventual" and assume all invariants are eventual too.

### 7.2. Strong Read Modes Do Not Make Workflows Correct on Their Own

Performing a linearizable inventory read, running `if available > 0` in app code, and issuing an **unconditional write** afterward still has a race condition. Check and write must be atomic or guarded by transaction isolation.

### 7.3. Lagging Search Indexes Do Not Prove Source Transactions Failed

An order committed at the source yet temporarily invisible in search is a propagation lag issue. Verify the source transaction and read model against **two separate contracts**.

## 8. Configuration Scope: Per-Request, Per-Session, Per-Collection, Per-Cluster

The same product may configure consistency at different layers:

| Layer | What Must Be Verified |
|---|---|
| **Per API operation** | Does the request specify strong/consistent read flags? |
| **Per session** | How are session tokens or causal contexts preserved? |
| **Per transaction** | Are read concern, isolation, and write concern configurable? |
| **Per collection/table** | Do specific workloads have special transactions/indexes/TTLs? |
| **Per partition** | Do owners, quorums, leaders, or hotspots differ? |
| **Per account/cluster** | Default consistency, replication factor, failover policies |
| **Per region** | Read/write routing, single/multi-writer modes, latency |
| **Per index** | Do secondary/global indexes propagate asynchronously? |
| **Per client/SDK** | Default options, retries, caching, or routing |

### 8.1. Not Every Setting Can Be Overridden Freely

Some services set consistency account-wide; some let clients request weaker reads than the account default but not stronger; some fix transaction isolation. Check **at which layer** a setting applies and **where overrides are allowed**.

### 8.2. Session Tokens Must Propagate Across Hops

If request 1 hits service A and request 2 hits service B, achieving read-your-writes via session tokens requires propagating context along the call path. Keeping a token only in one instance's memory breaks the guarantee when the next request routes to another instance.

### 8.3. SDK Defaults Can Change

One SDK might default to eventual reads, another to a different mode, or the app might override defaults. Inspect **actual request options on the wire or in driver logs**, not just README defaults.

## 9. Example: MongoDB Offers Multiple Guarantee Levels

MongoDB clearly shows how one deployment supports distinct choices:

- **Read concern** (such as `local`, `majority`, `linearizable`, `snapshot` within supported scope) determines data visibility/snapshot guarantees for reads and transactions.
- **Write concern** (such as `w:1`, `w:"majority"`, and journaling options in supported configs) determines the write acknowledgment milestone.
- **Read preference** routes reads to primary or secondaries, affecting lag and freshness.
- **Sessions/causal consistency** enforce session guarantees under product preconditions.
- **Multi-document transactions** have their own atomicity/isolation, not automatically inherited by plain `find()` queries.

These terms **are not interchangeable**.

### 9.1. Majority Writes and Majority Reads Are Not Automatically Linearizable

Setting `majority` write concern strengthens replication/durability commitments over primary-only ACKs. Yet `majority` read concern **does not automatically mean** `linearizable` read concern; they carry different freshness contracts and leader verification steps.

To claim "after an ACKed write, every read ordered later in real time sees the write," review `linearizable` read concern, write concern, primary routing, and MongoDB's version-specific preconditions; snapshot transactions and linearizable reads are not the same mode either.

### 9.2. Snapshot Transactions Do Not Serialize Every Invariant

A snapshot transaction reads consistently across multiple documents, yet never assume cross-document write skew is always prevented. To uphold "at least one doctor on call," use an appropriate mechanism such as a guard document updated by both transactions within the same atomic boundary.

### 9.3. Secondary Reads Have Consequences

An API may read from secondaries to offload primaries or stay close to users, exposing replication lag. Routing one endpoint to the primary does not apply to other endpoints if drivers configure different read preferences.

### 9.4. Causal Sessions Have Preconditions

A session supports causal consistency when paired with proper read/write concerns and continuous session usage. If the app opens a fresh session, drops the token, or reads from a separate cache, read-your-writes no longer applies automatically.

### 9.5. A Realistic Scenario

~~~text
POST /orders/O-100/address:
    write with durability option W
    return version 8

GET /orders/O-100 (route A):
    read primary under strong mode -> may see v8

GET /orders/O-100 (route B):
    read secondary under weaker mode -> may see v7

GET /order-search?q=O-100:
    read async search projection -> may lag further
~~~

If the UI shows v7 right after an edit, the issue may lie in **read mode/routing**, not a failed transaction commit. Isolate each API path during debugging.

## 10. Example: Cassandra/ScyllaDB Have Per-Operation Consistency Levels

In the Cassandra/ScyllaDB family, **consistency levels** let clients choose replica acknowledgment thresholds per read/write, such as `ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL`, and others depending on product/version.

### 10.1. Local-Quorum Write Model

~~~text
Region A:
    Replicas A1, A2, A3

Region B:
    Replicas B1, B2, B3

Client writes with LOCAL_QUORUM in Region A.
~~~

The write can ACK once local quorum responds per protocol. That **does not mean** all replicas in Region B have applied it or that a `ONE` read in B immediately sees the new value.

### 10.2. ONE and QUORUM Have Different Tradeoffs

- `ONE` lowers required replica replies, aiding latency/availability under certain faults, while risking stale reads or fewer replicas holding the state.
- `QUORUM` involves more replicas, adding coordination; in matching topologies and fault modes, it shrinks stale-read windows.
- `ALL` requires all replicas per definition, reducing availability whenever one replica is unreachable.

**Never** conclude `QUORUM` gives general linearizability solely from `R+W>N`. Version resolution, hinted handoff, repairs, timestamps, and operation type all matter.

### 10.3. Normal Writes and LWTs Have Different Scopes

CQL supports lightweight transactions via `IF`/conditional mutations within scoped bounds. This follows a distinct path from regular timestamp-reconciled writes.

~~~sql
UPDATE inventory
SET available = 3,
    version = 8
WHERE warehouse_id = 'W-1'
  AND sku = 'SKU-A'
IF version = 7;
~~~

Conditional statements must be evaluated under the product's LWT/serial consistency semantics—never infer CAS atomicity from ordinary `ONE`/`QUORUM` writes.

### 10.4. `SERIAL` and `LOCAL_SERIAL` Are a Separate Dimension

Serial consistency options govern the LWT consensus phase and do not carry the same meaning as regular read/write CLs. Understand how settings combine per docs and datacenter scope.

### 10.5. Different Keys/Partitions, Different Invariants

An LWT on `SKU-A` does not create a transaction spanning `SKU-A` and `SKU-B` or Inventory and Order in another partition. "We use LWT" is insufficient for cross-partition transactions.

## 11. Example: DynamoDB Separates Read Paths and Transactions

DynamoDB generally offers **eventually consistent** and **strongly consistent reads** on supported APIs/resources. Secondary/global indexes and replication paths have different visibility than base items; verify exact behavior against the service, regional mode, and current release.

### 11.1. Two GET Types Have Different Contracts

~~~text
GET Stock with eventual read:
    may return a stale value under allowed conditions.

GET Stock with supported strong read:
    aims to return current source state according to API contract.
~~~

Even so, performing a strong read, running `if available >= qty` in app logic, and issuing an **unconditional write** afterward still suffers from races.

### 11.2. Conditional Writes Protect Local Invariants

~~~text
Condition:
    available >= requestedQuantity
Update:
    available = available - requestedQuantity
~~~

The database must evaluate the condition and apply the update in one atomic item operation. Strong reads help UX, while **commit-time predicates** prevent overselling that item.

### 11.3. Transaction APIs Have Different Boundaries

`TransactWriteItems` and `TransactGetItems` provide atomicity/isolation within supported scope, item/byte limits, and error models. They do not span external payment gateways or all regions simultaneously.

### 11.4. Global Replication Requires Checking Active Modes

A DynamoDB table can replicate across regions with modes/guarantees dependent on configuration and current features. Never assume all global table deployments share one conflict-resolution or strong-consistency contract. Document **regional vs. cross-region guarantees** for your exact setup.

### 11.5. Read/Write Mismatch Example

~~~text
POST /reservations:
    conditional write on source item -> RESERVED

GET /inventory via eventual read or lagging index:
    may still display old available value
~~~

To stop clients from seeing stale stock right after reserving, the read path may need another mode or return updated state directly from the successful write response. Still, **preventing oversells** must rely on conditional writes at the owner, not UI reads.

## 12. Example: Cosmos DB Offers Multiple Consistency Choices

Azure Cosmos DB for NoSQL exemplifies a service offering multiple **consistency levels** with distinct semantics, commonly described as Strong, Bounded Staleness, Session, Consistent Prefix, and Eventual within supported scope.

### 12.1. Level Names Alone Are Insufficient

For each level, verify:

- Supported account, region, partition, and resource scopes.
- How clients may override levels under active config.
- What role session tokens play.
- When a replica/region falls behind, whether reads wait, error, or return stale state.
- Throughput, latency, and availability tradeoffs.

### 12.2. Session Consistency

Session consistency typically fits user UX right after editing their own data. However, to enforce read-your-writes, applications must manage session tokens/context across APIs, especially across multiple service instances.

~~~text
Client edits Profile in Region A.
Write returns session context.
Next GET carries the required context.
System satisfies the documented session guarantee.
~~~

If tokens are dropped or queries hit a separate cache, the guarantee cannot be assumed intact.

### 12.3. Strong and Bounded Staleness Differ

Strong aims to keep reads up to date within supported bounds. Bounded staleness permits stale reads within **a defined lag window**, carrying its own tradeoffs. Picking stronger levels is unnecessary for news feeds or analytics.

### 12.4. Partition-Scoped Transactional Batches

Cosmos DB for NoSQL also provides transactional batches/stored procedures scoped to a single logical partition per API. **Read consistency levels** and **batch atomicity/isolation** are separate questions; enabling Strong account consistency does not stretch batches across partitions.

### 12.5. Multi-Region Routing

With multiple regions, single/multi-writer settings, automatic failover, and consistency levels interact specifically. If business logic demands global invariants, verify exact support for your chosen mode rather than trusting the word "Strong" alone.

## 13. Example: Redis Has Multiple Read/Write Paths and Durability Milestones

Redis highlights the gap between **atomic commands on one primary**, **replica freshness**, and **persistence durability**.

### 13.1. Atomic Commands on One Instance

Single commands or Lua scripts execute check-and-update atomically on an instance under Redis semantics.

~~~lua
local key = KEYS[1]
local qty = tonumber(ARGV[1])
local available = tonumber(redis.call("GET", key) or "0")
if qty == nil or qty <= 0 then
    return {err = "INVALID_QTY"}
end
if available < qty then
    return 0
end
redis.call("DECRBY", key, qty)
return 1
~~~

This script is **not yet idempotent**. If the response drops after decrementing, a client retry deducts again even though each script execution is atomic.

### 13.2. Replica Reads Can Be Stale

With asynchronous replication, replica reads can return pre-write values. Primary reads and replica reads in the same system therefore have different freshness.

### 13.3. WAIT Is Not Automatically a Distributed Commit

Redis APIs can wait for replica acknowledgments, yet never extrapolate that every write is durably persisted on every node or forms a linearizable multi-node transaction across failovers. Inspect replication protocols, persistence, topology, and fault models.

### 13.4. Persistence Options Shape RPO

RDB snapshots and AOF with various sync policies create distinct durability/performance tradeoffs. A command succeeding in memory does not automatically survive every power failure. **Command atomicity** and **crash durability** are orthogonal dimensions.

### 13.5. Redis Cluster Has Key-Slot Boundaries

Multi-key commands and scripts have hash-slot/topology constraints. Never assume a single-key Lua script implies atomic transactions across keys on different shards.

## 14. Example: etcd Has Multiple Read Modes

In consensus-backed KV stores like etcd, the same read API offers choices between **linearizable** and **serializable reads** per product semantics.

### 14.1. Linearizable Reads

Reads may coordinate to ensure they never return state older than an already completed write in real-time order. When quorum is lost, an isolated node cannot complete such reads.

### 14.2. Serializable Reads

In etcd's terminology, a serializable read can be served by a local member and **may be stale** relative to latest cluster state; this name **must not be confused** with "serializable transaction isolation" in ACID theory.

This example is especially instructive: **the same word "serializable" appears in completely different contexts**. Always read API definitions rather than guessing from names.

### 14.3. One Cluster, Two Availability Modes

During a partition, a disconnected follower may keep serving serializable local reads per contract while failing linearizable reads that need quorum/leader coordination. Same product, same key—yet **consistency and availability shift by API option**.

### 14.4. Use the Right Mode for the Job

Leader election, configuration authority, and lock state require strong freshness/ordering. Dashboards showing recent state may accept stale reads. Never use stale reads to decide whether you hold a lease/leadership if the contract demands linearizable authority.

## 15. Never Force Products into an Immutable "CP/AP" Table

A more helpful table:

| Product / Family | Knobs to Configure / Verify | Misconception to Avoid |
|---|---|---|
| MongoDB | Read concern, write concern, read preference, sessions, transactions | Majority read = linearizable read everywhere |
| Cassandra/ScyllaDB | Per-op consistency levels, local/global scope, LWT | R+W>N proves linearizability by itself |
| DynamoDB | Eventual/strong reads on supported APIs, conditional writes, transactions, global mode | Base strong reads cover all indexes and regions |
| Cosmos DB | Account/client consistency, session tokens, transactional batch scope, region topology | Strong read level = cross-partition ACID transaction |
| Redis | Primary/replica reads, atomic scripts, WATCH, persistence, replication waits | Atomic script = durable global transaction |
| etcd / consensus KV | Linearizable vs. local/stale reads, quorum/leader state | "Serializable read" means transaction isolation |

### 15.1. One System Can Be "CP for One Operation" and "AP-Like for Another"

During a partition, a system can reject strong writes on the minority side while still serving local stale reads. Put accurately:

~~~text
Strong write under partition:
    prioritize consistency; may be unavailable.

Local stale read under partition:
    may remain available; weaker freshness guarantee.
~~~

There is no need to stamp a permanent label onto the whole system.

### 15.2. Not Every Choice Is Purely CAP

Snapshot vs. serializable transactions differ on **concurrent read/write anomalies**, even without network partitions. Local vs. majority write concerns differ on **durability/failover**. CAP does not replace analyzing those tradeoffs.

## 16. PACELC: Tradeoffs Still Exist When the Network Is Healthy

CAP focuses on choices during **partitions**. Under normal operation, systems still trade off latency, coordination, and freshness.

**PACELC** offers a complementary lens:

~~~text
If Partition (P):
    trade Availability (A) vs Consistency (C).

Else (E), while network is healthy:
    trade Latency (L) vs Consistency (C).
~~~

Not every system cleanly separates two binary modes, yet this model reminds us **syncing extra replicas/regions typically adds latency** even without partitions.

### 16.1. Reading Near Users

Users in Region A read Catalog from the nearest replica for low latency, tolerating lag. Reservation status must come from the authoritative source or enforce commit-time conditions despite higher round-trip cost.

### 16.2. Cross-Region Write Waits

Waiting for confirmation from a distant region increases latency due to speed of light and network variance. ACKing locally and replicating asynchronously cuts write latency while altering failover loss/conflict exposure. Tie the choice to RPO and invariants.

### 16.3. Latency Is a Distribution, Not One Number

When comparing modes, measure:

- p50, p95, p99 read latency.
- p50, p95, p99 write/commit latency.
- Timeout rates and retry counts.
- Quorum wait / failover times.
- Replica/index lag.

Picking modes by average latency alone can miss severe checkout tail latency.

## 17. One Operation Can Shift Behavior Under Faults

Suppose a replicated cluster normally connects all three nodes:

~~~text
Normal state:
    strong read -> success
    quorum write -> success
    local stale read -> success
~~~

When split:

~~~text
Majority side:
    quorum write may continue
    strong read may continue

Minority side:
    quorum write may be rejected / unavailable
    linearizable read may be rejected / unavailable
    local stale read may still return a value
~~~

This is an **illustrative model**, not a promise that every product serves reads on the minority side. Some systems block all requests on demoted nodes, some error differently, and some step down leaders or wait for quorum.

### 17.1. "Returning a Response" Is Not Enough to Call It Available

Returning HTTP 503 is not equivalent to returning a valid operation result. For CAP availability, evaluate valid model responses—never count an arbitrary rejection as "still available."

### 17.2. Dangerous Stale Reads Must Be Labeled Clearly

If an API allows stale reads and displays "10 items left," clients may mistake it for authoritative truth. Dashboards should expose `asOf` or lag hints. Write decisions must enforce commit-time conditions.

### 17.3. Failover Is a Distinct Phase

After connectivity recovers, the system may run leader elections, catch up logs, reconcile conflicts, or repair replicas. An API responding during a partition does not prove final state is right; test **post-convergence / post-failover**.

## 18. Case Study: Inventory and Catalog in the Same Application

An e-commerce system models:

~~~text
Product:
    id, title, description, priceDisplay

Inventory:
    warehouseId, sku, available, reserved, version

Reservation:
    reservationId, orderId, sku, quantity, status

Order:
    orderId, status, total, version

OrderSearch:
    denormalized read model
~~~

### 18.1. Catalog Can Use Eventual Reads

Product titles/descriptions can cache, replicate, or index asynchronously. Users accept brief staleness on descriptions. Still, define lag SLOs and invalidation rather than assuming "eventual" allows unbounded delay.

### 18.2. Reservations Must Uphold Strong Invariants

Requirement:

~~~text
Never reserve more items than available.
~~~

An atomic conditional update:

~~~text
Condition: available >= requestedQuantity
Mutation: available -= requestedQuantity
~~~

protects the invariant at an Inventory owner when implemented with the right API. If `reservationId` lives in a separate item, use transactions or idempotent reservation workflows so stock isn't decremented without recording the reservation.

### 18.3. Users Need Read-Your-Writes After Editing an Order

After changing a shipping address, the UI must show the updated copy. Use session reads, strong source reads, or return the new version in the response and wait on projections if needed. Never apply Catalog's eventual mode to Order details blindly.

### 18.4. Search Is a Projection, Not an Approval Authority

A search index showing "in stock" may be lagging. Never use it as the final checkout check. Writes must validate against the Inventory owner.

### 18.5. Payments Are a Separate Workflow

An Order DB transaction does not include the payment gateway. You need `paymentId`, idempotency keys, `PENDING/CONFIRMED/FAILED` states, outboxes, and reconciliation so retries never double-charge.

### 18.6. Summary of Modes

| Flow | Source / Access Path | Primary Contract |
|---|---|---|
| View Catalog | Cache/search/replica | Eventual, lag SLO |
| View just-edited Order | Session/source read | Read-your-writes |
| Hold stock | Inventory owner | Atomic conditional update |
| Write Order + Outbox | Supported transaction scope | Atomicity/durability |
| Search Orders | Async projection | Eventual + ordering/dedupe |
| Payment | Gateway + Payment ledger | Idempotency + reconciliation |

That is the design takeaway of **"one system can have multiple modes and guarantee scopes"**: decide at the level of **operations and invariants**, not product logos.

## 19. Case Study: Network Partition Between Two Regions

Suppose an app sells the same SKU in Region A and Region B, each with a local replica:

~~~text
Global available stock = 10.

Region A:
    sees available=10
    wants reserve 8

Region B:
    sees available=10
    wants reserve 8

Network partition prevents regions from coordinating.
~~~

If both regions independently accept reserving 8 against local replicas:

~~~text
Total accepted reservations = 16 > 10.
~~~

Upon reconnection, **last-write-wins** picking one counter value may erase some reservations from final state while customers in both regions already received confirmations. Eventual convergence **does not mean** the invariant held.

### 19.1. Single-Writer Authority

Designate one region as the Inventory decision authority. The other region can display cached catalogs while routing reserve calls to the source owner. During partitions, the disconnected region must **reject or queue reserve requests**, prioritizing invariant consistency.

### 19.2. Pre-Allocated Escrow / Quotas

Split the 10 units into quotas:

~~~text
Region A quota = 6.
Region B quota = 4.
Total quota = 10.
~~~

Each region reserves only within its quota using atomic local logic. During a partition, A cannot tap B's quota without coordination. This preserves local write availability and the global invariant, at the cost of A potentially running out of quota while B still has surplus.

### 19.3. Escrow Requirements

- Allocated quotas must never exceed total inventory.
- Transferring quota between regions requires a safe protocol.
- Reservation retries must carry a stable `reservationId`.
- If a region dies, reclaiming remaining quota must prevent double-spending.
- Track outstanding reservations and expired holds.

Never split counters across arbitrary shards expecting the global sum invariant to take care of itself.

### 19.4. Queuing During a Partition Is Not Committed

A region can **enqueue requests** and return `PENDING`, but must never return `RESERVED` without confirmation from an authoritative source. This preserves UX availability at the **intent-intake** level without faking committed business writes.

## 20. API Contracts Must State Status and Consistency Explicitly

Example reservation API:

~~~http
POST /reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: reserve-9001

{"sku":"SKU-A","quantity":2}
~~~

Possible responses:

~~~text
201 RESERVED
    reservation persisted per durable/invariant contract.

202 PENDING
    request accepted, stock hold not yet confirmed.

409 INSUFFICIENT_STOCK
    precondition failed at authoritative source.

409 CONFLICT
    version/transaction conflict per API contract.

503 AUTHORITY_UNAVAILABLE
    unable to verify/commit strongly under current fault.

UNKNOWN_OUTCOME
    client timeout; query commandId before retrying.
~~~

HTTP codes and statuses here are **design suggestions**, not mandatory mappings for every product.

### 20.1. Never Call PENDING a Business Success

Returning HTTP 202 succeeds at **request intake**, not stock holding. The UI must display that status honestly instead of faking availability.

### 20.2. Returning Versions / Session Tokens

Sample response:

~~~json
{
  "orderId": "O-100",
  "status": "CONFIRMED",
  "version": 8,
  "readConsistency": "source-verified"
}
~~~

The `readConsistency` field here merely illustrates contract disclosure. Never invent fake tokens or claim stronger guarantees than the DB provides. When exposing vendor session tokens/ETags, avoid leaking sensitive internals and preserve exact semantics.

### 20.3. Contract for Read APIs

~~~text
GET /orders/O-100:
    consistency = session/read-your-writes (if supported)
    source = Order aggregate
    may wait/retry if replica does not meet session token

GET /catalog:
    consistency = eventual
    readModelLagSLO = monitored
~~~

This prevents frontends from mistaking a search-index GET for latest transactional state.

## 21. One Request Can Traverse Multiple Consistency Layers

A flow:

~~~mermaid
flowchart LR
    USER["User"] --> API["API Gateway"]
    API --> CACHE["Cache (eventual)"]
    API --> SRC["Order source (stronger write/read)"]
    SRC --> OUTBOX["Outbox"]
    OUTBOX --> BUS["Broker"]
    BUS --> SEARCH["Search projection (eventual)"]
~~~

### 21.1. Cache Consistency Is a Separate Layer

The source database may be linearizable on an item while a 60-second TTL cache still serves stale copies. When evaluating UX, account for cache invalidation, session stickiness, CDNs, and read models.

### 21.2. Database Transactions Do Not Make Message Delivery Exactly-Once

Order and Outbox can commit atomically; publishers may still deliver duplicate events if broker ACKs drop. Consumers need idempotency by `eventId` or version.

### 21.3. Strong Source Transactions Do Not Protect External APIs

Never call a payment gateway inside a DB transaction callback assuming a DB abort rolls back the charge. Use sagas and payment idempotency.

### 21.4. One User Journey Has Multiple ACK Milestones

~~~text
HTTP ACK for command accepted
DB commit ACK
Outbox event committed
Broker publish ACK
Consumer projection applied
Cache invalidation completed
~~~

Each milestone arrives at a different time. Decide explicitly **at which milestone** users are told the action is complete.

## 22. Tie Consistency Contracts to Failure Models

Decision table:

| Operation | Normal Conditions | Lost Quorum | Replica Lag | Region Outage |
|---|---|---|---|---|
| Strong item read | Read per contract | May fail/wait | Must not return stale if forbidden | Depends on failover/region mode |
| Eventual catalog read | May serve cache | Can keep serving cache | May be stale | Cache may continue, age grows |
| Quorum write | ACK after quorum per protocol | Cannot ACK without quorum | Some replicas lag | Depends on topology |
| Conditional inventory write | Check at owner | Reject to protect invariant | Never decide from stale reads | Use authority/escrow |
| Async projection read | Read index | May return stale data | Depends on lag | Depends on projection replicas |

This table illustrates possible directions; **do not use it as a specific product contract**. For each deployment, populate expected outcomes from docs and tests.

### 22.1. Fault Models Have Severity Tiers

- Client loses network while server/cluster stays healthy.
- Single replica process crashes.
- Single host loses power.
- Leader lost, triggering election.
- Majority/minority partition.
- Cross-datacenter partition.
- Full region loss.
- Storage corruption or permanent node loss.

A mode can uphold guarantees under the first fault while failing under the last. Never lump all of them into "when the cluster fails."

### 22.2. ACKs Can Drop Even After Commit Succeeds

Client timeouts do not prove writes rolled back. Query by `commandId` or use idempotent protocols to avoid duplicates on retry.

### 22.3. Controlled Degradation

For instance, search APIs continue returning labeled stale caches while payment APIs reject confirmations until quorum recovers. That is **sound engineering**, not a CAP contradiction.

## 23. Distinguish Consistency from Transaction Isolation

A system can provide:

~~~text
Read:
    strong / linearizable on one item

Transaction:
    snapshot isolation on multiple items
~~~

There is no contradiction. Strong item reads govern freshness/real-time ordering of single operations; SI governs **snapshots and interactions between concurrent transactions**.

### 23.1. Write Skew Under Snapshot Isolation

Two doctors on call:

~~~text
Doctor A: onCall=true
Doctor B: onCall=true

T1 reads A and B at snapshot S.
T2 reads A and B at snapshot S.

T1 updates Doctor A=false.
T2 updates Doctor B=false.

Both commits may succeed under SI without shared write conflict.
Final: no doctor on call.
~~~

The system implements SI faithfully yet breaks the invariant. You need a guard record, atomic aggregate, or scoped serializable transaction.

### 23.2. Single-Key Linearizable Writes Are Not Global Transactions

Each Account updates linearizably on its own:

~~~text
deduct 50 from A
add 50 to B
~~~

Without a shared transaction, a crash between steps leaves the transfer half-done. Per-key consistency does not replace whole-transfer atomicity.

### 23.3. "Serializable Read" Can Mean Something Else in an API

As in the etcd example, `serializable` on a read option may mean potentially stale local reads rather than serializable transaction isolation. Always read exact definitions.

### 23.4. Durability Is an Orthogonal Dimension

A transaction with serializable isolation that ACKs before fsync under a weak config can still vanish on power loss. Strong isolation does not automatically make writes durable.

## 24. Feature-Level Decision Matrix

Teams should fill out a matrix per **invariant and API**:

| Question | Sample Answer | Verification |
|---|---|---|
| What is the invariant? | Never reserve beyond SKU stock | Domain spec + tests |
| Authoritative source? | Inventory item at owner | Data model / routing |
| Protection scope? | One SKU/warehouse | Partition key + docs |
| Operation? | Conditional update | SDK/API |
| Read mode for UX? | Eventual catalog, session Order | Request options |
| Required write ACK? | Durable per chosen fault model | Write concern + tests |
| When quorum lost? | Reservation returns PENDING/503 | Partition test |
| Region mode? | Single writer or escrow | Deployment topology |
| Retry policy? | Stable reservationId, bounded retries | Fault injection |
| Derived indexes? | Async, lag SLO | Metrics |
| Proof tests? | Concurrent reserve, failover, stale read | Test report |

### 24.1. Write the Contract as a Reviewable Document

~~~yaml
feature: reserve-inventory
invariant: "total committed reservations never exceed available authority"
owner: "Inventory aggregate"
keyScope: "(warehouseId, sku)"

database:
  product: "<product>"
  version: "<version / service mode>"
  topology: "<replicas, shards, regions>"
  api: "<specific conditional write API>"

consistency:
  readModeForDecision: "<source or atomic predicate>"
  readModeForDisplay: "<eventual/session/strong as supported>"
  writeAck: "<exact configured durability/replication contract>"
  transactionScope: "<key/partition/cluster>"
  multiRegionGuarantee: "<documented behavior>"

partitionBehavior:
  majoritySide: "<expected>"
  minoritySide: "<expected>"
  degradedRead: "<allowed or forbidden>"
  pendingCommands: "<how accepted and reconciled>"

recovery:
  stableCommandId: true
  unknownCommitProcedure: "<query/reconcile>"
  idempotencyWindow: "<business policy>"

evidence:
  docsVersion: "<link/date>"
  configSnapshot: "<safe config reference>"
  testReport: "<run ID>"
~~~

Placeholders are not conclusions. Populate with documented facts and measurements from the target topology.

### 24.2. Never Skip Documenting What Is Not Guaranteed

A strong spec includes a section:

~~~text
NOT GUARANTEED:
    - read on secondary is not current under this mode
    - transactional batch does not span unrelated partitions
    - global strong write is not provided by current configuration
    - broker consumer may process an event more than once
~~~

Knowing **what is not guaranteed** prevents dangerous assumptions better than a wall of checkmarks.

## 25. Java: Decouple Read Modes from Business Invariants

An abstraction clarifies that a user-displayable value is not automatically safe for decision-making.

~~~java
public enum ReadMode {
    EVENTUAL_FOR_DISPLAY,
    SESSION_READ_YOUR_WRITES,
    AUTHORITATIVE_FOR_DECISION
}

public record StockView(
    String sku,
    int displayedAvailable,
    String source,
    String consistencyDescription
) {}

public record ReserveCommand(
    String commandId,
    String sku,
    int quantity
) {}

public enum ReserveOutcome {
    RESERVED,
    INSUFFICIENT_STOCK,
    PENDING,
    UNKNOWN_COMMIT
}

public interface InventoryGateway {
    StockView readStock(String sku, ReadMode mode);

    // Implementation must use atomic conditional writes
    // within authoritative scope, never relying on stale StockView.
    ReserveOutcome reserveIfAvailable(ReserveCommand command);
}
~~~

These are **illustrative interfaces**, not any vendor's Java SDK. `AUTHORITATIVE_FOR_DECISION` is a **business requirement**; implementations must map to a sufficiently strong API or reject if unsupported, rather than pretending every source read is linearizable.

### 25.1. Service Example

~~~java
public final class CheckoutService {
    private final InventoryGateway inventory;

    public CheckoutService(InventoryGateway inventory) {
        this.inventory = inventory;
    }

    public ReserveOutcome reserve(ReserveCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        // Never read eventual StockView and issue an unconditional write.
        return inventory.reserveIfAvailable(command);
    }
}
~~~

An **anti-pattern**:

~~~java
StockView display = gateway.readStock(
    "SKU-A", ReadMode.EVENTUAL_FOR_DISPLAY
);
if (display.displayedAvailable() >= 2) {
    gateway.decrementWithoutCondition("SKU-A", 2);
}
~~~

Two clients can both see stale stock and oversell. Even switching the read to strong mode does not fix **separated check and write**, since races still happen between them.

### 25.2. Guarding Unknown Commits

If `reserveIfAvailable()` times out after committing, the adapter must never return `INSUFFICIENT_STOCK` or create a new reservation. It must retain `commandId` and reconcile that command's status.

### 25.3. Model Adapters by Capabilities, Not Product Names

Define capabilities like `supportsStrongReadOnPrimaryItem`, `supportsCrossPartitionTransactions`, and `supportsSessionTokens`. Bind capabilities to **API + topology + version**, never a boolean `isCPDatabase`.

## 26. Testing Multiple Modes in the Same System

Instead of one naive test:

~~~text
write K=V1
read K -> V1
PASS: database strongly consistent
~~~

build a **test matrix**:

| Test | Read/Write Mode | Fault | What to Observe |
|---|---|---|---|
| Read after acknowledged write | Strong source read | Healthy | New value per contract |
| Read after write | Eventual replica read | Replication lag | May be stale; converges under conditions |
| Session read-your-writes | Session token/read option | Routed to another node | Does session guarantee hold? |
| Quorum write | Quorum mode | One replica down | ACK/timeout per protocol |
| Strong write in minority | Strong/quorum | 2–1 partition | Reject/wait, zero split-brain commits |
| Local stale read in minority | Weak/local read | 2–1 partition | Returns old state if API permits |
| Atomic conditional reserve | Conditional write | Two writers on same SKU | Zero overselling |
| Multi-item transaction | Transaction API | Mid-op crash | Zero partial commits in scope |
| Cross-partition negative | Partition-scoped API | Different partitions | Rejects or never claims atomicity |
| Multi-region writers | Actual region mode | Cross-region partition | Audit conflicts/invariants after convergence |
| Search projection | Async pipeline | Consumer lag | Never use search as authoritative source |
| Timeout at commit | Durable write | Lost ACK | Idempotency and reconciliation |

### 26.1. Controlled Staleness Testing

Write `v2` at source, artificially delay replication to a test replica, and read under both supported eventual and strong modes. Log which node served each read and when source committed. One eventual read returning `v2` does not prove it **always** returns fresh data; test under lag.

### 26.2. Testing Partitions on Both Sides

In a test cluster:

~~~text
Before partition:
    all nodes connected.

Inject partition:
    A/B separated from C.

On A/B:
    attempt strong read/write and weak read.

On C:
    attempt strong read/write and weak read.

Heal partition:
    verify convergence and authoritative state.
~~~

Expected outcomes come from **the specific mode's contract**. Never assume all consensus or leaderless engines behave alike.

### 26.3. Testing Failover and ACKs

Record `commandId`s, mark which received successful ACKs under the tested durability mode, then fail the leader under the supported fault model. Post-recovery, reconcile all ACKed and `UNKNOWN` commands rather than merely comparing row counts.

### 26.4. Testing Transaction Scope

Two items in the same partition commit all-or-none in a transactional batch; two items in different partitions should be rejected by the API. That **negative control** keeps teams from accidentally overclaiming API guarantees.

### 26.5. Testing Replica Lag Is Not Testing Isolation

A reader seeing a new Order while Search lags is projection lag. To test transaction isolation, query through the transactional read API and check concurrent read/write histories. Never mix the two tests.

## 27. Java JUnit: Verifying Invariants Under Concurrent Writes

An abstract integration-test adapter:

~~~java
public interface InventoryTestAdapter {
    void reset(String sku, int available);

    // Implement using real conditional write API on target NoSQL store.
    ReserveOutcome reserve(
        String commandId,
        String sku,
        int quantity
    );

    int authoritativeAvailable(String sku);
    int committedReservationQuantity(String sku);
}
~~~

JUnit 5 skeleton:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class InventoryConsistencyContractTest {
    private final InventoryTestAdapter adapter =
        TestEnvironment.inventoryAdapter();

    @Test
    void concurrentReservationsDoNotOversell() throws Exception {
        String sku = "SKU-CAP-TEST";
        adapter.reset(sku, 5);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch begin = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<ReserveOutcome> a = () -> {
            ready.countDown();
            begin.await();
            return adapter.reserve("command-A", sku, 4);
        };

        Callable<ReserveOutcome> b = () -> {
            ready.countDown();
            begin.await();
            return adapter.reserve("command-B", sku, 3);
        };

        try {
            Future<ReserveOutcome> fa = pool.submit(a);
            Future<ReserveOutcome> fb = pool.submit(b);

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            begin.countDown();

            ReserveOutcome ra = fa.get(15, TimeUnit.SECONDS);
            ReserveOutcome rb = fb.get(15, TimeUnit.SECONDS);

            // UNKNOWN must be reconciled by commandId first.
            assertNotEquals(ReserveOutcome.UNKNOWN_COMMIT, ra);
            assertNotEquals(ReserveOutcome.UNKNOWN_COMMIT, rb);

            int committed = adapter.committedReservationQuantity(sku);
            int remaining = adapter.authoritativeAvailable(sku);
            assertTrue(committed <= 5);
            assertEquals(5, committed + remaining);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

`TestEnvironment` is a hypothetical fixture built by your team. The test is meaningful only when the adapter exercises **the exact config, region, and API under test**.

### 27.1. A Barrier Does Not Guarantee Concurrent State Reads

Threads start close together, yet networks/schedulers may serialize requests. When reproducing races deterministically, use test hooks after reads or supported proxies/fault injectors while recording full operation histories.

### 27.2. Test Strong and Weak Modes Differently

Reservation invariant tests exercise **atomic conditional writes**; do not swap to eventual reads just to force a failure. To test eventual reads, expect bounded staleness and verify display/re-sync policies rather than grading eventual modes against linearizable promises they never made.

### 27.3. Never Run Destructive Chaos Tests in Production

Partitions, leader kills, disk faults, and disk-full tests belong strictly in authorized environments with synthetic data, observability, cleanup, and kill switches. Never risk live customer data to demonstrate CAP.

## 28. Observability: One System, Multiple Consistency Paths

| Metric | Helps Answer |
|---|---|
| Read latency by mode/route | How much slower are strong reads than local reads? |
| Replica lag by region/partition | How stale can eventual reads be? |
| Session token waits/failures | Are read-your-writes holding? |
| Write ACK latency by concern | How do sync/quorums impact p99? |
| Unavailable strong operations | Which APIs fail when quorum/partition hits? |
| Conditional failures | How many business predicates failed? |
| CAS/transaction conflict rate | Hot keys or isolation contention |
| Unknown commit outcomes | Is there a reconciliation backlog? |
| Leader election/failover duration | How long was authority unavailable? |
| Cross-region replication backlog | Practical RPO/lag exposure |
| Search/CDC projection lag | Read model delay behind source |
| Invariant violations | Oversells, duplicate keys, negative balances |

### 28.1. Group by Mode and Topology

Average `GET latency = 10ms` tells you nothing about remote-region strong read p99. Tag metrics with `operation`, `consistencyMode`, `region`, `readSource`, `replicaRole`, and `partitionGroup` without blowing up cardinality.

### 28.2. Measure Availability of the Right Operation

Track:

~~~text
StrongReadSuccessRate
QuorumWriteSuccessRate
EventualReadSuccessRate
ReservationCommitRate
PendingCommandBacklog
~~~

Never report a single "database availability" number that hides failed reservation commits behind cached catalog hits.

### 28.3. Base SLOs on Invariants and UX

Examples:

~~~text
Catalog:
    stale data age monitored; search latency SLO.

Inventory:
    zero known oversell invariant violations.
    reserve API correctness prioritized over accepting unverified writes.

Order details:
    read-your-writes in session under supported topology.

Analytics:
    freshness asOf timestamp explicit.
~~~

SLOs should reflect **what users need**, not simply which DB metrics are easy to export.

## 29. Common Misconceptions

### "In a CP database all operations are always strong and stop serving during partitions"

False. A system can have weak/local reads, async projections, and strong writes with distinct behaviors.

### "An AP database never has atomic operations"

False. A system may continue serving stale reads during partitions while still offering atomic conditional operations within supported local scopes.

### "CAP consistency equals ACID consistency"

False. CAP concerns linearizability; ACID C concerns transaction-preserved invariants/constraints.

### "Quorum means linearizability"

False. \(R+W>N\) ensures overlap only under matching assumptions; concurrency, membership, timestamps, and reconciliation still apply.

### "Strong read followed by write always prevents overselling"

False. Separate check and write still race. You need atomic predicates/transactions.

### "Majority writes mean all read replicas immediately hold the data"

False automatically. Read routing and replica lag still apply.

### "Strong on one item means serializable across multiple items"

False. Requires transactions with sufficient scope and isolation.

### "Snapshot isolation has zero anomalies"

False. Write skew occurs across disjoint write sets.

### "Consistency levels work identically across all regions"

Not necessarily. Local, global, session, and topology constraints differ.

### "A global table always keeps the same cross-region contract regardless of mode"

Never assume that. Check the active multi-region replication/conflict mode.

### "Eventual means guaranteed sync within a fixed number of seconds"

False. Bounding requires an explicit guarantee or measured SLO.

### "A Redis atomic script is a durable distributed transaction"

False. Atomicity, replication, and persistence are separate dimensions.

### "Session read-your-writes means all users see the write"

False. Session guarantees apply only within their scoped session.

### "HTTP 202 PENDING means the reservation is held"

False. Intent intake differs from a committed business allocation.

### "CAP only matters when a node crashes"

Network partitions occur while nodes remain alive; lost/delayed messages are the core issue.

### "Without partitions there are no tradeoffs"

Latency, throughput, transaction contention, durability, and coordination costs remain; PACELC highlights this.

### "Killing a process proves power-loss durability"

False. OS page caches and storage stacks survive process kills.

### "Product promises Strong so external caches/search are Strong too"

False. Projections and caches carry separate contracts.

### "Enabling the strongest mode on every endpoint is always good architecture"

Not necessarily. It can inflate latency/cost or hurt availability needlessly; align modes with invariants and UX.

### "One test run with no stale reads proves consistency"

False. Replication lag, partitions, and failovers must be injected or observed under the proper fault model.

## 30. Process for Selecting Consistency Modes and Guarantee Scopes

1. **List business flows and invariants.** Which data tolerates lag, and which must hold at commit?
2. **Identify authoritative sources.** Never rely on projection caches/indexes for business approvals.
3. **Draw key/partition/shard/region/service boundaries.** Map the data behind each invariant.
4. **Enumerate concrete APIs.** Reads, writes, conditional updates, transactions, batches, searches, streams.
5. **Check consistency per API.** Eventual, session, causal, strong, linearizable by scope.
6. **Check write ACKs and durability.** Local logs, fsync, quorums, regional replication.
7. **Check isolation and atomicity.** Single-key, multi-item, partition-scoped, and remaining anomalies.
8. **Check topology/region modes.** Single-writer, multi-writer, quorum membership, failovers.
9. **Define partition behavior.** Do strong ops fail/wait? Do weak reads go stale? Are queues pending?
10. **Design retries/idempotency.** Stable `commandId`, known aborts vs. unknown commits.
11. **Set per-path SLAs/SLOs.** Tail latency, staleness, write success, pending backlogs.
12. **Test concurrency and fault injection.** Never test only the happy path.
13. **Document exclusions.** Never extrapolate from one config to all APIs.
14. **Monitor drift.** SDK defaults, deployments/regions, and version upgrades can shift contracts.

### 30.1. Short Decision Template

~~~text
Feature: Inventory reservation
Invariant: no oversell in authoritative source
Primary owner: Stock item by (warehouseId, sku)
Decision API: atomic conditional update
Read UI mode: eventual allowed with staleness label
Read after own write: source/session as needed
Transaction scope: verify if reservation record separate
Write ACK: documented durability/replication option
Region mode: single-writer or preallocated quotas
Partition handling: strong commit may be unavailable
Unknown commit: reconcile using reservationId
Metrics: oversell audit, p99, replica lag, pending commands
Negative guarantee: search/catalog cache not source of stock truth
~~~

## 31. Practice Exercises

### Exercise 1 — CAP in Proper Scope

A three-node cluster A, B, C experiences a partition separating A–B from C. The system uses a 2/3 quorum to commit linearizable writes. Describe which operations continue on A–B vs. C, and why local stale reads on C can have different availability from strong writes.

### Exercise 2 — CAP Consistency vs. ACID Consistency

Explain why a system with linearizable single-item writes might still fail to protect a transfer between two accounts. Distinguish CAP consistency, transaction atomicity/isolation, and durability.

### Exercise 3 — Quorum Math

With N=5, compute intersections for pairs (R=1,W=4), (R=2,W=3), (R=3,W=3), and (R=4,W=2). Explain why overlap alone fails to prove linearizability under concurrent writes or sloppy quorums.

### Exercise 4 — Read-Your-Writes

A client updates Profile v7 to v8 and immediately reads v7 from another replica. Design session tokens/routing or source reads using product capabilities to achieve read-your-writes, and state what happens if tokens are lost between two service instances.

### Exercise 5 — MongoDB

Compare `majority`, `linearizable`, and `snapshot` read concerns; `majority` write concern; and `secondary` read preference. List questions to check in documentation before claiming a GET after POST always sees fresh data.

### Exercise 6 — Cassandra

A cluster spans two datacenters with three replicas each. Compare a `LOCAL_QUORUM` write in DC1 with a `ONE` read in DC2. Identify stale-read risks and explain why LWTs sit on a different axis from regular write CLs.

### Exercise 7 — DynamoDB

One API reads from the base table, one searches a global secondary index, and one reserves via conditional update. Write distinct consistency contracts per endpoint; never use the eventual index to check stock.

### Exercise 8 — Cosmos DB

Design Profile UX using Session consistency; highlight session-token propagation requirements. Compare with a service needing Strong or Bounded Staleness within supported bounds and list tradeoffs.

### Exercise 9 — Redis

A Lua script decrements Stock atomically on the primary; a client reads from a lagging replica and thinks the script failed. Dissect both guarantee layers and design distinct tests for atomicity, read freshness, and durability.

### Exercise 10 — etcd

Explain why "serializable read" in an etcd API does not mean "serializable transaction isolation." In a minority partition, which read mode can be stale and which requires quorum?

### Exercise 11 — Multi-Region Oversell

Two regions both see stock 10 and concurrently accept reserving 8. If both accept local writes, analyze post-replication state. Design single-writer ownership or escrow quotas totaling at most 10.

### Exercise 12 — PENDING vs. RESERVED APIs

When authority quorum is lost, the system accepts ticket requests into a durable queue. Design distinct responses for `PENDING` and `RESERVED`, idempotency keys, and post-quorum reconciliation.

### Exercise 13 — Write Skew

Two doctors are on call. If transactions read a snapshot and write separate doctor records, both can take themselves off call leaving count 0. Propose a guard record or appropriately scoped serializable isolation.

### Exercise 14 — Failure-Injection Matrix

Design a test matrix for eventual reads, session reads, strong reads, and quorum writes under: replica lag, process kills, majority/minority partitions, leader failovers, and cross-region outages. Specify contract-based expectations rather than guesses.

### Exercise 15 — PACELC

Catalog needs low p99 and tolerates lag, while Inventory requires accuracy on reserve. Describe consistency/latency choices under healthy networks and partition behavior, including appropriate SLOs.

### Exercise 16 — Critique a Claim

A doc claims: "We use a CP NoSQL store so all queries are strong, indexes never lag, multi-region transactions are always serializable, and every write is durable on all nodes." List gaps covering operation scope, index visibility, transaction boundaries, durability, region topology, and fault models.

### Exercise 17 — Distinguish Retries from Consistency

A client sends `ReserveStock`, which commits, yet the ACK drops; the client retries with a different request ID. Even if the DB is linearizable on one key, what bug occurs? Design stable `commandId` idempotency.

### Exercise 18 — Mixed Design

An app manages Product, Cart, Order, Inventory, Payment, and Search. Build a table per aggregate specifying authoritative source, read mode, write mode, transaction scope, partition behavior, staleness SLO, and reconciliation.

---

**Conclusion:** The CAP theorem is not a fixed sticker pasted onto a NoSQL product name. Inside one system, **read modes, write acknowledgments, transaction isolation, atomicity, durability, read routing, partition scope, region topology, and failure states** produce vastly different guarantees. A strong write may reject when quorum is lost while an eventual read keeps serving; one item may update atomically while multiple items do not share a transaction; the data source may commit while search indexes or replicas lag behind. Therefore, sound engineering **specifies guarantees per operation and invariant, states exact scope and conditions, verifies fault models, measures latency, and tests concurrency**, rather than answering "is this database CP or AP?" with a single label.
