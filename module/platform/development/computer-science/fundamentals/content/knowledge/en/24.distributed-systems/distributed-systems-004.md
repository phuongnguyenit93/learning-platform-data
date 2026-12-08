# Replication, Partitioning, and Scaling Goals

A learning platform initially runs on a single server: the application queries one database containing learners, courses, and progress. As the user base grows, two million daily reads of lesson lists occur alongside thousands of progress updates. A single database server may hit limits in CPU, I/O, memory, storage capacity, or networking; a single machine failure can also take down the entire service. The organization plans to scale across multiple machines.

There are at least two distinct questions:

- **Replication:** If multiple machines hold **copies** of the data, how does the system read faster, tolerate failures, and know which copy to trust when two copies diverge?
- **Partitioning (sharding):** If each machine holds **a subset** of the data, how do we choose which subset belongs to each machine, scale capacity and writes, locate the right machine, and move data when adding machines?

These two techniques are often **combined**, yet they are not synonyms. Replicating a 1 TB database onto five machines does not reduce each machine's storage to 200 GB; partitioning data across five machines does not automatically ensure each piece has another copy if one machine fails.

This lesson belongs to the **Distributed Systems** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. We draw on algorithms, data structures, memory models, concurrency, operating systems, networking, and durable storage to understand how multiple machines cooperate to serve a workload.

## Learning Objectives

After this lesson, you can:

1. Specify *scaling goals* in terms of **throughput, latency, capacity, user count, availability, and fault tolerance**.
2. Distinguish **scale-up**, **scale-out**, **read replica**, **shard**, **replica**, **backup**, and **network partition**.
3. Explain **leader–follower**, **multi-leader**, and **leaderless** replication at the model level; avoid confusing propagation with commit.
4. Analyze **synchronous/asynchronous/semi-synchronous replication**, replica lag, and failover scenarios that lose acknowledged writes.
5. Distinguish **strong/linearizable reads**, **stale reads**, **eventual consistency**, **read-your-writes**, and their relationships.
6. Explain quorums, **R + W > N** and **W > N/2**, and the assumptions needed for them to be effective.
7. Identify **split-brain, stale leaders, fencing tokens, failover, log replication, snapshots**, and the limits of backups.
8. Compare partitioning by **range, hash, directory/lookup, consistent hashing, virtual shards**, and separate **logical partitions** from **physical machines**.
9. Choose sharding keys based on **query patterns, locality, distribution, hotspots, tenancy, and stability**.
10. Simulate key-to-shard mapping in Python using a **deterministic** hash algorithm, without relying on built-in `hash()` that is unsuitable for persistent routing.
11. Explain **resharding/rebalancing**, migrations with cutover, and risks of dual-writes, replay, versioning, and rollback.
12. Explain limitations of **cross-shard JOINs, transactions, unique constraints, secondary indexes, and aggregates**.
13. Analyze trade-offs between scalability and consistency, operational cost, **RPO/RTO**, and fault domains.
14. Design a combined sharding + replication strategy for an online learning service and construct failure tests.

## 1. Scaling Goals Must Be Measured Quantitatively

"The system needs to scale" is too vague to pick an architecture. **Scale what, in what dimension, and under what commitments?**

| Goal | Measurement Question | Example |
| --- | --- | --- |
| **Throughput** | How many reads/writes per second? | 20,000 reads/s, 2,000 writes/s |
| **Latency** | p50/p95/p99 for which operation? | p99 progress read under 200 ms |
| **Capacity** | How many bytes/records, how fast does it grow? | 8 TB after 2 years |
| **Availability** | Percentage of time valid requests are served? | Period uptime target |
| **Fault tolerance** | Which machine/zone failures can be survived? | Losing one node keeps reads running |
| **Durability** | After success is reported, what faults can committed data survive? | No committed transaction lost on single-node crash, per config |
| **Geographic latency** | Where are users located? | Low-latency reads across two continents |
| **Cost** | How many machines, egress, ops, recovery? | Increase capacity while controlling total cost |

### 1.1. Throughput Does Not Mean Latency

A system handling 10,000 requests/s might still take multiple seconds to answer some requests due to queueing. When evaluating scaling, **measure both processing rate and tail latency** under a specified load, not just total request rate.

### 1.2. Define SLOs Before Buying More Machines

An example SLO (*Service Level Objective*) could be: "Over 30 days, 99.9% of valid progress read requests have latency below 250 ms, measured at the API gateway, within planned traffic capacity." To make it actionable, state the **measurement window, load level, exclusions, and measurement point**.

An SLO does not automatically dictate replication or sharding; it tells you **which problem actually needs solving**.

## 2. Scale-Up and Scale-Out

**Scale-up (vertical scaling):** upgrading one node's resources: adding RAM, CPU, SSDs, bandwidth, or faster hardware.

**Scale-out (horizontal scaling):** adding nodes to jointly serve the load, using multiple replicas or multiple shards.

~~~mermaid
flowchart LR
    A["1 DB node: CPU 4, RAM 16 GB"] -->|"Scale-up"| B["1 DB node: CPU 32, RAM 128 GB"]
    A -->|"Scale-out"| C["3 DB nodes + request/data distribution"]
~~~

### 2.1. Why Is Scale-Up Often a Good First Step?

- Fewer components; simpler operations and backups.
- No need to change single-node transaction models.
- Can quickly relieve RAM, CPU, or I/O bottlenecks.
- Easier to benchmark with fewer network/distributed variables.

However, it hits hardware ceilings, unit costs at high tiers can rise steeply, and it **does not automatically eliminate a single point of failure**.

### 2.2. Why Scale-Out Is Not "Just Add Machines and Go Faster"

Nodes must coordinate:

- Where does each piece of data live?
- Which node receives a given request?
- Which replica is up to date?
- When a write is lost or times out, how is it verified?
- When a node loses connectivity, who may continue accepting writes?

Routing, networking, replication, coordination, and rebalancing overhead can actually degrade performance if the workload is small or the architecture is ill-suited.

### 2.3. Application Scale-Out Differs from Data Scale-Out

Adding ten web servers for static/API traffic **does not automatically speed up database writes** if everything still writes to one saturated DB node. Measure the real bottleneck before adding replicas or shards.

## 3. Distinguishing Replication and Sharding in One Picture

Suppose the dataset is `{A, B, C, D, E, F}`.

~~~text
REPLICATION — multiple identical copies (at a given sync point):
Node 1: A B C D E F
Node 2: A B C D E F
Node 3: A B C D E F

SHARDING — dividing the data:
Shard 1: A B
Shard 2: C D
Shard 3: E F

SHARDING + REPLICATION:
Shard 1 -> replica 1A: A B; replica 1B: A B
Shard 2 -> replica 2A: C D; replica 2B: C D
Shard 3 -> replica 3A: E F; replica 3B: E F
~~~

### 3.1. What Is Replication Good For?

- **Read scaling:** certain reads can be offloaded to replicas.
- **Fault tolerance:** another replica can take over per protocol if one fails.
- **Placing data closer to readers:** reduces latency and cost on some read paths.
- **Protecting against node loss:** when replicas are updated and placed across independent fault domains.

However, replication consumes **storage capacity, sync bandwidth, and coordination overhead**.

### 3.2. What Is Sharding Good For?

- **Splitting capacity:** each shard stores only part of the dataset.
- **Splitting write/CPU/I/O load** when keys and workloads distribute well.
- **Organizing data by domain:** tenant, region, time, or usage boundaries.

However, sharding makes **JOINs, aggregates, transactions, constraints, and migrations** across shards harder.

### 3.3. Neither Goal Automatically Delivers the Other

If you only add read replicas, **the primary writer can remain a bottleneck**. If you only shard data without replicas, losing one shard can make **that portion of data unavailable**.

## 4. The Word "Partition" Has Multiple Meanings

In distributed systems, **partition** can refer to:

1. **Data partition/shard:** a subset of the dataset assigned to a storage unit.
2. **Network partition:** a split in the network where one group of nodes cannot communicate with another.
3. **DB-engine table partition:** dividing a table by range/hash/time on one or more machines.
4. **Message broker partition:** an independently ordered logical log stream, which can itself be replicated.

**A network partition is not data sharding.** A database can shard data evenly and still suffer a network partition when nodes lose connectivity.

### 4.1. Logical Shards vs. Physical Nodes

A **shard** is a data division boundary. One physical node can host multiple shards; one shard can have multiple replicas on different nodes. Hardcoding "shard 7 = machine 7 forever" makes load balancing and hardware replacement much harder.

### 4.2. Time-Based Partitioning Is Not Automatically Scale-Out

Splitting a large table into monthly partitions on **the same DB server** aids retention drops, pruning, and certain queries, yet adds no extra CPU or disk from additional machines. True scale-out requires **resources across multiple nodes** or a corresponding distributed storage architecture.

## 5. Replicas Are Not Backups

Replicas typically serve reads or failover and continuously track changes from the source; backups are **point-in-time/scoped recovery copies** with independent retention policies.

| Scenario | Does a Replica Necessarily Help? | How Can a Backup Help? |
| --- | --- | --- |
| A server fails suddenly | Possibly, if the replica has enough data and failover is safe | Restores data, though usually slower than failover |
| Accidental deletion of 10,000 valid rows | Deletions can **replicate to replicas** | Restores to a timestamp before deletion |
| Software bug writes corrupted data | Corruption can propagate via replication | Recovers prior version, requires reconciliation |
| Ransomware wipes nodes sharing credentials | Replicas can be compromised too | Isolated credentials/fault-domain backup can help |
| Entire region holding all replicas fails | No, if all are in one region | Cross-region backup or replica per design |

### 5.1. Replication Does Not Automatically Mean Durability

Writing to multiple replicas can **reduce single-node data-loss risk**, but only if commit protocols, placement, storage durability, and failure models match. An acknowledgment written only to RAM on two nodes **is not equivalent** to two durable independent copies if both lose power before flushing.

### 5.2. RPO and RTO

- **RPO:** target bound on how much data/time may be lost during recovery.
- **RTO:** target time to restore service after an incident.

Asynchronous replicas may shorten downtime yet still have **non-zero RPO** when followers lag behind. Quorum replication can target stronger guarantees, yet still requires defining the failure model, quorum rules, and commit path.

## 6. Leader–Follower Replication Architecture

In a **single-leader** model, write requests go to one **leader**. The leader records logs/state and streams changes to **followers**.

~~~mermaid
flowchart LR
    W["Write client"] --> L["Leader"]
    L --> F1["Follower A"]
    L --> F2["Follower B"]
    R["Read client"] --> L
    R -.-> F1
    R -.-> F2
~~~

### 6.1. Simple Write Flow

~~~text
Client -> Leader: UPDATE score=95
Leader: validates and writes change per DB engine
Leader -> Follower A: replicate record/change
Leader -> Follower B: replicate record/change
Follower: receives, logs, applies per protocol
~~~

**When the client receives acknowledgment** is an explicit design choice: the leader may confirm success **before or after** followers acknowledge, depending on mode.

### 6.2. Reading from a Follower Can Be Stale

Suppose the leader has `score=95` while a follower still has `score=90`. A client writing successfully and immediately reading from the follower can see `90` if the protocol **permits stale reads**.

A stale read does not mean file corruption; it may be expected **replication lag**. What matters is whether the application **tolerates** that outcome.

### 6.3. A Leader Is Not Bound Forever to One Physical Machine

When the leader fails, a suitable follower can be **elected/promoted as the new leader** via failover. This process must account for un-replicated data, stale client connections, and preventing two leaders from writing concurrently.

## 7. Synchronous vs. Asynchronous Replication

### 7.1. Asynchronous Replication

The leader can confirm commit to the client and transmit changes to followers afterward:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: WRITE(k,v)
    Note over L: Commit locally per config
    L-->>C: OK
    L->>F: Replicate change
    F-->>L: Received / applied
~~~

**Advantage:** write latency does not wait for distant followers on the normal acknowledgment path. **Trade-off:** if the leader crashes before changes reach the follower chosen during failover, data already acknowledged **OK may be lost** from recovered state.

### 7.2. Synchronous Replication

The leader waits for required acknowledgments from other replicas **before reporting success**, according to a specific contract.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: WRITE(k,v)
    L->>F: Replicate change
    F-->>L: Acknowledge per protocol
    L-->>C: OK after commit condition
~~~

**Potential advantage:** improves ability to change leaders without losing acknowledged writes **provided** acknowledgment ties to durability, intersecting quorums, and safe failover.

**Trade-off:** latency depends on the awaited replicas; if required replicas are unavailable, the system may **refuse writes** under contract to protect correctness.

### 7.3. "Sync" Does Not Have One Universal Meaning

Different implementations distinguish:

- Replica **received into RAM**.
- **Logged** to storage.
- **Flushed/durable**.
- **Applied** into queryable state.

Thus "follower ACKed" does not automatically clarify whether it has applied changes for fresh reads or persisted bytes across power loss. Check the **exact ACK point** in the DBMS/protocol.

### 7.4. Semi-Synchronous and Hybrid Modes

Systems may wait for **a subset of followers** rather than all, or switch modes conditionally under faults. The term *semi-synchronous* varies across products; never assume one default mechanism across every DB.

### 7.5. Trade-Off Table

| Characteristic | Typical Async | Typical Sync / Quorum |
| --- | --- | --- |
| Write latency | Lower when not waiting for replicas | Higher due to waiting for ACKs |
| Follower read lag | Can be significant | Can still occur if ACK precedes apply |
| Leader crash right after OK | Risk of losing un-replicated writes | Better protected under proper protocol |
| Lost contact with followers | Leader can keep accepting writes | May block writes to preserve guarantees |
| Suited for | Stale-tolerant reads, DR without RPO=0 | Data needing stronger commit guarantees |

Do not choose merely by the sync/async label; specify **when the client receives OK** and **what happens on failover**.

## 8. Log Replication, Snapshots, and Apply Order

Many systems replicate an **ordered sequence of changes** as a log—WAL, binlog, operation log, or custom protocol—instead of transferring the entire database file on every write.

~~~text
Leader log:
index 101: SET score(SV001)=80
index 102: SET score(SV002)=70
index 103: SET score(SV001)=95

Follower applied up to 101:
SV001=80, unaware of index 103

Follower applies up to 103:
SV001=95
~~~

### 8.1. Why Does Order Matter?

Two operations `balance = balance + 10` and `balance = balance * 2` generally **do not commute**. Applying them out of order yields a different result. Replication protocols must define ordering, conflict rules, and commit index/offset.

### 8.2. Snapshots and Catch-Up

When a new follower joins or falls far behind the leader, it can:

1. Obtain a **consistent snapshot** at a log position.
2. Load the snapshot data.
3. Receive and apply **logs after that position**.
4. Serve only appropriate requests until readiness criteria are met.

If the snapshot and log stream are misaligned or skip entries, the replica can diverge even when every network packet arrived intact.

### 8.3. CDC Is Not Identical to Transaction Commit

**Change Data Capture (CDC)** streams DB changes to search indexes, caches, or analytics. CDC is valuable, yet pipelines can **lag, redeliver, or stall**, so consumers need idempotency/version checks and backfill mechanisms. Emitting a change toward consumers **does not prove** all consumers have applied it.

## 9. Replica Lag: Measuring at the Right Point

**Replica lag** is the gap between source and replica under a defined metric, such as:

- Difference in **log index/byte offset**.
- **Time difference** between source commit and follower apply.
- Number of unapplied transactions.
- **Observed staleness** seen by a client.

These metrics are **not synonymous**. A 1,000-byte log backlog looks tiny, yet if the follower is blocked by a long transaction, apply time lag may still be high.

### 9.1. Three Timestamps of One Write

~~~text
t=10.000: Leader acknowledges client in async mode
t=10.015: Follower receives log record
t=10.120: Follower applies and makes new read visible
~~~

At t=10.050, if a client reads the follower, it **can** observe the stale value. Log receipt differs from apply visibility.

### 9.2. Replica Lag and Read-After-Write Clients

A learner finishes a quiz and opens the progress page. If the write hits the leader while the read hits a lagging follower, the screen may display "Incomplete." This **violates read-your-writes** if the product promises users immediately see what they just saved.

System solutions depend on requirements:

- Route reads to the leader during critical windows/sessions.
- Carry a **version/commit position** and read only from a follower that has caught up to that position.
- Use DB-supported linearizable or session consistency reads.
- Explicitly show "syncing" if the product advertises weak consistency.

### 9.3. Limits of "Wait 100 ms and It Will Be Synced"

No fixed `sleep(100ms)` guarantees replica catch-up under all loads or faults. When you need a **guarantee**, rely on versions/LSNs/commit indexes and matching APIs, or read from a source providing the required consistency.

## 10. Read Models and Consistency Guarantees

To speak clearly, distinguish:

| Model / Property | Plain Description | Example |
| --- | --- | --- |
| **Linearizable operation** | Each operation appears to take effect at one instant between invoke and response, respecting real-time order of non-overlapping ops | A read starting after a write finishes sees that write or newer |
| **Sequential consistency** | A global order preserves each client's program order, though not necessarily real-time order across clients | Weaker timing condition than linearizability |
| **Eventual consistency** | Without new updates and under convergence conditions, replicas eventually converge | Feeds/metadata can be temporarily stale |
| **Read-your-writes** | A client sees updates it made within its session per contract | Saved progress appears immediately |
| **Monotonic reads** | A client never reads an older version after having seen a newer one | Score doesn't show 95 then revert to 90 |
| **Consistent prefix** | Readers never observe later data missing causal/ordered predecessors | Seeing event 103 without required effect of 102 |

### 10.1. "Strong Consistency" Needs a Definition

The phrase **strong consistency** is sometimes used loosely for linearizability or a DBMS's strong read/write mode. When documenting architecture, specify **which guarantee applies to reads, writes, transactions, single keys, or the whole system**.

### 10.2. Eventual Does Not Mean "Everything Works Even If the Network Stays Broken"

Convergence requires conditions such as replicas **eventually communicating**, metadata/updates not being dropped, and valid conflict-resolution rules. Permanent partitions or replication bugs can break convergence assumptions.

### 10.3. Guarantees Usually Have a Scope

A system may offer **linearizable single-key reads/writes**, while multi-key or cross-shard transactions **do not share that guarantee** without extra mechanisms. Never extrapolate "atomic single-key SET" to mean the whole app has serializable transactions.

## 11. Node Failures, Disconnects, and Failover

A "non-responsive" node could be:

- **Crashed**.
- Overloaded or in a GC pause.
- Experiencing packet loss or a **network partition**.
- Partially isolated in one direction.
- Running fine while requests/responses are delayed.

**Timeouts cannot reliably distinguish** among these scenarios.

### 11.1. Dangerous Failover with Async Replication

~~~text
T1: Leader L records enrollment E and returns OK to client.
T2: Follower F has not received E yet.
T3: L becomes isolated or crashes.
T4: F is promoted to new leader.
T5: Client reads F -> does not see E.
~~~

Without rules protecting acknowledged data, this results in **post-failover data loss** or weak consistency under contract. One must never promise **RPO=0** on top of this type of asynchronous replication.

### 11.2. Split-Brain

**Split-brain** happens when multiple nodes or groups simultaneously believe they hold leader/write authority while the protocol allows only one primary source. Both sides can confirm conflicting changes.

~~~text
Network partition:
Group A: Old leader L keeps accepting WRITEs from client A
Group B: Follower F is promoted to leader, accepts WRITEs from client B

Two "leaders" write to the same data -> mechanisms are needed to prevent or reconcile conflicts.
~~~

### 11.3. Fencing / Epochs / Terms

Protocols can attach a **monotonically increasing term/epoch** to leadership; write targets/storage must reject **old owners** after acknowledging a newer owner through enforced fencing.

Simply "sending a message telling the old leader to step down" is insufficient because the old node **may never receive it** due to the very network fault in progress.

### 11.4. Failover Is More Than Updating DNS

It requires:

- Selecting a replica with appropriate log/state.
- Blocking the old leader from committing unauthorized writes.
- Updating client routing.
- Handling in-flight requests and timeouts.
- Ensuring retries/idempotency for side-effecting operations.
- Rebuilding remaining replicas and restoring redundancy.

DNS caching and client connection pooling can keep connections open to the old leader for a while; the DB/protocol must enforce write authority directly rather than expecting instant client endpoint switches.

## 12. Consensus and Replication Are Not Synonyms

**Replication** means maintaining multiple copies of data/state. **Consensus** is the problem of reaching agreement on a decision/order under a fault model. Some systems use consensus algorithms like Raft or Paxos to **elect leaders and replicate logs under commit rules**, yet not all replication uses consensus.

### 12.1. Raft at a Conceptual Level

- Nodes track **terms** and a leader.
- The leader proposes log entries.
- Entries become committed under a **commit rule** tied to a quorum and safety conditions of the algorithm.
- Followers synchronize logs under safety rules, including after leader changes.

You cannot reduce Raft to `quorum=2/3` alone: you also need **election restrictions, log matching, term handling, durable persistence, state-machine apply**, and numerous invariants.

### 12.2. Majority Intersection

With 3 voters, any two majorities share at least one node. With 5 voters, any two majorities share at least one node. **Quorum intersection** underpins how protocols preserve order using metadata, logs, and safety rules; **intersection alone does not prove all data is durable**.

### 12.3. Do Not Build Production Consensus from Toy Examples

This is a subtle algorithmic domain: clocks, timeouts, crashes, retries, membership changes, and disk fsyncs all matter. Use battle-tested databases, distributed stores, or coordination libraries rather than hand-rolling a "few lines of leader/failover code."

## 13. Read/Write Quorums: Numbers and Assumptions

In a quorum replication model with N replicas:

- **W:** number of replicas that must acknowledge a write for it to succeed.
- **R:** number of replicas queried on a read.
- **N:** total replicas in the replication group.

A common condition is:

\[
R+W>N.
\]

Under fixed membership, any set of R replicas and any set of W replicas **intersect in at least one node**. Requiring \(W>N/2\) also ensures **any two write quorums** intersect.

### 13.1. Example N=3, W=2, R=2

~~~text
Replicas: A, B, C
Write gets ACK from A and B (W=2).
Read queries B and C (R=2).
Both sets intersect at B.
~~~

If B holds the latest version, readers apply a **correct version-comparison rule**, and reads truly wait for R responses, quorums help surface newer versions. Yet intersection **does not automatically prove** all reads are linearizable.

### 13.2. What Is Missing from Simple R+W Arithmetic?

- Do replicas ACK on **receive, durable write, or apply**?
- Can membership change between a read and a write?
- Is there **sloppy quorum** accepting fallback nodes outside the replica group?
- Are there **concurrent** writes, and is conflict resolution sound?
- Do versions follow **logical ordering** or potentially skewed clocks?
- Does the reader wait for all R responses and resolve according to contract?
- Do failovers/leader elections preserve all committed writes?

Thus R+W>N is an **intersection condition**, not magic turning any DB into a strongly consistent one.

### 13.3. Example N=5

| N | R | W | R+W>N? | Must Two Write Quorums Intersect? |
| ---: | ---: | ---: | --- | --- |
| 5 | 1 | 5 | Yes | Yes |
| 5 | 3 | 3 | Yes | Yes |
| 5 | 4 | 2 | Yes | **No** |
| 5 | 2 | 2 | No | No |

With R=4 and W=2, read and write quorums intersect under static membership, yet two write quorums of size 2 can be **disjoint**. With uncoordinated concurrent writers, extra mechanisms are needed for ordering and conflicts.

### 13.4. Quorums and Availability

With 3 voting nodes needing a majority of 2, when 2 voters remain reachable and healthy, the cluster **can** keep committing per protocol. If only 1 survives, the system normally rejects writes to protect safety.

Rejecting requests can be **correct for consistency** even though clients experience reduced availability.

## 14. CAP: Trade-Offs When the Network Partitions

The **CAP theorem** analyzes distributed data stores during a **network partition**, with:

- **C (Consistency)** in CAP typically referring to **linearizability** of operations.
- **A (Availability)** in the formal model meaning every non-failing node returns a non-error response; not simply an uptime SLO.
- **P (Partition tolerance)** capturing that communication across the network can split.

### 14.1. Why You Cannot Promise Everything During a Partition

~~~text
Client X -> Node A: WRITE score=95
Client Y -> Node B: READ score

A <--- disconnected ---> B
~~~

If B must answer reads immediately without reaching A, B **cannot know** what new writes A committed. The system must define behavior:

- Reject or delay requests that cannot satisfy a strong consistency guarantee.
- Or return a potentially stale copy / accept conflicting writes, reconciling afterward per published rules.

### 14.2. CAP Misconceptions

- "Pick two of three" is a **contextless** slogan; real multi-node networks can always partition.
- **CAP Availability** differs from a service's uptime SLO.
- A system choosing availability during a partition can still offer strong consistency on other paths or cases.
- CAP **does not answer** normal-case latency, throughput, backups, cost, or operational concerns.

### 14.3. Trade-Offs Outside CAP

Waiting for remote replica ACKs increases latency even when no partition exists; async replication lowers latency while permitting stale reads. These trade-offs exist during healthy networking and cannot be captured completely by CAP.

## 15. Multi-Leader Replication and Conflicts

In a **multi-leader** setup, multiple nodes accept writes and propagate updates to each other—for example across geographic regions or offline/collaborative apps.

~~~text
Region A: nickname="Lan"
Region B: nickname="Mai"
Both changes occur concurrently during a disconnect.
When connectivity returns, conflict resolution rules must decide.
~~~

### 15.1. Last-Write-Wins (LWW)

Picking the value with the "latest" timestamp sounds simple, yet:

- Clocks across machines can **diverge**.
- Timestamps do not express **causality**.
- Valid updates can be silently dropped despite business meaning.

LWW may fit overwrite-tolerant fields; never apply it blindly to **balances, last seats, or ownership**.

### 15.2. Version Vectors and Causal Ordering

Some protocols carry metadata distinguishing whether one version **depends on** another or two updates are **concurrent**. Detecting a conflict does not mean the system automatically knows **how to reconcile business semantics**.

### 15.3. What Are CRDTs?

**Conflict-free Replicated Data Types (CRDTs)** are data structures whose update/merge operations satisfy algebraic properties allowing replicas to converge under protocol assumptions. Certain counters or sets can be structured as CRDTs.

However, CRDTs **do not automatically enforce** global uniqueness, single-seat capacity, or multi-account transactions. Those invariants may require coordination or different domain modeling.

## 16. Leaderless Replication and Version Reconciliation

In a **leaderless** model, clients or coordinators send writes to multiple replicas, waiting for configured ACKs; reads query multiple replicas and reconcile versions.

Common techniques:

- **Hinted handoff:** temporarily holding updates to deliver once a target node recovers.
- **Read repair:** updating stale replicas discovered during a read.
- **Anti-entropy:** background synchronization across replicas.
- **Version metadata:** timestamps, logical clocks, or structures for handling conflicts.

### 16.1. Divergent Versions Are Not Automatically Corruption

Replica A has write #8 while replica B is at #7. With low R and W settings, clients may observe two different values. That can be documented behavior of weak consistency.

### 16.2. Synchronization Does Not Undo Business Side Effects

If two replicas both confirmed the last seat for two customers and sent emails, later reconciliation picking one winner does not **unsend** the email or compensate the losing booking.

## 17. Placing Replicas Across Fault Domains

A **fault domain** is a group of components that can fail together from a common cause:

- Shared host/disk/power supply.
- Shared rack or availability zone.
- Shared region.
- Shared credentials/admin privileges.
- Shared code/deployment logic bug.

### 17.1. Three Copies on One Machine Do Not Survive Host Failure

If all three replicas sit on one host, losing that host takes down all three. Tolerating single-host failure requires placement on **independent hosts** per requirement.

### 17.2. Across Zones and Regions

Same-zone replication offers low latency yet fails if the entire zone goes down. Cross-zone or cross-region placement separates fault domains as configured, trading higher RTT, networking, egress, and operational complexity.

**Three replicas across three regions still do not protect against a replicated logic bug** or a compromised admin credential across all three.

### 17.3. Multi-Region Majorities

If three voters span three regions needing a majority of two, one region isolated from the other two generally **cannot commit alone** under majority rules. Clients must route to the quorum-holding group or accept write failures.

## 18. Read Replicas Scale Reads, Not Infinite Capacity

Suppose a leader serves 12,000 reads/s and 2,000 writes/s. Adding three read replicas offloads consistency-compatible reads, yet:

- Replicas consume CPU, RAM, and I/O simply **applying changes**.
- The leader still handles all writes in single-leader setups.
- Hot queries or cache misses can skew load unevenly.
- Each replica adds storage, bandwidth, and operational cost.
- Reading followers can break read-your-writes under lag.

### 18.1. Idealized Load Split

If 12,000 reads/s split evenly across three replicas:

\[
12\,000/3=4\,000 \text{ reads/s/replica}.
\]

This is an **illustrative assumption**, not a benchmark guarantee. Real requests vary in cost, and load balancers rarely equalize CPU load uniformly.

### 18.2. Adding Replicas Does Not Guarantee Linear Throughput

The leader spends work producing and streaming logs; caches and queries differ; networks have limits. Always measure read p99, lag, apply throughput, and write impact after scaling.

### 18.3. Reading Immediately After Writing

~~~text
POST /progress -> leader commits version 41
GET /progress -> follower has applied up to version 40
~~~

To ensure read-your-writes, **read from the leader**, select a replica caught up to the needed version, or use a DB consistency mode with matching guarantees. Do not rely on a fixed sleep to assume synchronization completed.

## 19. When Do You Need Sharding Instead of More Replicas?

Replication keeps **multiple copies of the same data inside one replication group**. When dataset size outgrows one group or write CPU/IOPS saturate one leader, consider **partitioning data and writes across multiple shards**.

~~~text
12 TB dataset; one node safely holds ~4 TB

Full replication:
  each replica still needs ~12 TB — does not solve capacity.

Illustrative 4-way sharding:
  shard A ~3 TB
  shard B ~3 TB
  shard C ~3 TB
  shard D ~3 TB
~~~

These figures are hypothetical. Real datasets incur **indexes, metadata, replica overhead**, and often distribute unevenly.

### 19.1. Sharding Does Not Help When All Load Hits One Key

If every client updates one `global_leaderboard` row, hashing by record ID still routes **all those writes to one shard**. You may need split/batched state, a different aggregation model, or relaxed consistency requirements.

### 19.2. Before Sharding

Check first: are queries/indexes unoptimized? Can caching cut reads? Do read replicas suffice? Is scale-up still viable? Are I/O or locks the real bottleneck? **Premature sharding** complicates queries, migrations, and transactions.

## 20. Three Common Data Partitioning Strategies

### 20.1. Range Partitioning

Partition by key ranges:

~~~text
Shard A: user_id 000000..099999
Shard B: user_id 100000..199999
Shard C: user_id 200000..299999
~~~

**Pros:** range queries on the key can target only relevant shards. **Cons:** monotonically increasing IDs concentrate most new writes onto the last shard.

### 20.2. Hash Partitioning

Map keys using a hash function:

\[
\operatorname{shard}(k)=H(k)\bmod N.
\]

**Pros:** distinct keys can spread evenly under a suitable hash. **Cons:** range queries on the raw key usually hit all shards; changing N can cause **most keys to move**.

### 20.3. Directory / Lookup Partitioning

Metadata maps key/tenant → shard:

~~~text
tenant-01 -> shard-A
tenant-02 -> shard-C
tenant-03 -> shard-B
~~~

**Pros:** easy to relocate specific tenants and control placement/locality. **Cons:** requires reliable metadata, versioning, cache invalidation, and a cutover protocol when mappings change.

### 20.4. Summary Table

| Requirement | Range | Hash | Directory |
| --- | --- | --- | --- |
| Key-range queries | Can perform well | Usually hits many shards | Depends on mapping |
| Spreading many distinct keys | Depends on key shape | Can spread well | Depends on placement |
| Adding/removing nodes | Must split/move ranges | Modulo moves many keys | Updates mapping and moves data |
| Isolating a large tenant | Can be awkward | Not handled automatically | Easy per policy |
| Routing metadata | Range boundaries | Hash function and N | Versioned lookup table |

## 21. Choosing a Shard Key Based on Workload

The shard key dictates which data lives together, which queries hit **one shard**, and which must **fan out**. Key criteria:

- **Cardinality:** are there enough distinct values?
- **Distribution:** are keys balanced across bytes, writes, and reads?
- **Stability:** can the key change after record creation?
- **Query locality:** does the application know the key on incoming requests?
- **Transaction boundary:** do records updated together stay on the same shard?
- **Tenancy:** does organization data require isolated management or relocation?
- **Growth:** which keys or tenants might turn into hotspots?

### 21.1. Example: Sharding Progress by user_id

Most requests:

~~~sql
SELECT * FROM progress WHERE user_id = ?;
UPDATE progress
SET score = ?
WHERE user_id = ? AND lesson_id = ?;
~~~

Sharding by `user_id` keeps a user's records on the **same shard**, reducing cross-shard transaction needs when updating that user's progress.

### 21.2. Trade-Off: Course-Wide Analytics

A query asking "how many learners finished lesson X?" may need to **scan/aggregate across every shard** or rely on a separate analytics pipeline. You cannot assume queries filtering by `lesson_id` hit a single shard when the shard key is `user_id`.

### 21.3. Tenant_id in SaaS

Sharding by `tenant_id` co-locates an organization's data and transactions while supporting data residency or tenant migration. Yet one huge tenant can outgrow a single shard, requiring sub-partitioning or dedicated placement.

### 21.4. Monotonic Keys and Hotspots

With timestamp or auto-increment range partitioning, current writes pile onto the trailing range. If retention demands time-based drops, you can **partition by time and sub-partition by hash/key** depending on engine support.

## 22. Skew and Hotspots: Four Shards Do Not Mean Four Times the Capacity

~~~text
Requests/second load by shard:
Shard A:  4%
Shard B:  6%
Shard C: 85%  <- hotspot
Shard D:  5%
~~~

Adding nodes to Shard D will not relieve Shard C. Distinguish:

- **Data skew:** bytes/rows concentrated in one place.
- **Read skew:** one key/tenant receives disproportionate reads.
- **Write skew:** heavy updates target one place, causing contention.
- **Temporal skew:** hotspots shift by hour or day.

### 22.1. Targeted Mitigations

- Read hotspot: caching, read replicas, rate limiting where needed.
- Write hotspot: batching, sharded counters/aggregations if invariants allow, changing keys or write paths.
- One huge tenant: dedicated hardware, workload-based sub-sharding.
- Temporal skew: time partitioning combined with secondary hashing.
- CPU/DB lock saturation: optimize queries and transactions before adding servers.

### 22.2. Salting Complicates Queries Too

Adding a salt/bucket suffix to a hot key splits writes across buckets, yet reading by the original key must **query and aggregate multiple buckets**. If strict global uniqueness or multi-bucket transactions are needed, salting adds coordination overhead.

## 23. Consistent Hashing and Virtual Shards

With `H(key) % N`, changing N from 3 to 4 can **remap most keys**. **Consistent hashing** arranges hash space on a ring where nodes/vnodes occupy positions; keys map to positions on the ring relative to them.

~~~text
Illustrative hash ring:
... Node A --- keys --- Node B --- keys --- Node C ...

Adding Node D between A and B:
A slice of keys moves from its prior owner to D,
without forcing all keys to reroute.
~~~

### 23.1. No Guarantee of Perfect Balance

Ring intervals between nodes can still be uneven; a single hot key stays hot. **Virtual nodes (vnodes)** and capacity-weighted placement make distribution and rebalancing more flexible.

### 23.2. Logical Shards vs. Physical Machines

One logical shard/bucket can have multiple replicas on physical nodes. Separating **key → logical shard** from **logical shard → physical placement** makes migrating hosts easier without altering the bucket function.

### 23.3. Routers Need Versioned Metadata

If a client uses an outdated routing map during a shard move, it may write to the old owner. Systems need **redirects, epochs, fencing, or conditional forwarding**, not merely mutating an in-memory map and hoping every client updates instantly.

## 24. Python: Routing Keys to Buckets Deterministically

Python's built-in `hash()` **is unsuitable for persistent cross-process routing**, because string hashing is randomized per process. Use SHA-256 over UTF-8 with an explicit rule:

~~~python
import hashlib


def stable_bucket(key: str, count: int) -> int:
    if not isinstance(key, str) or not key:
        raise ValueError("key must be a non-empty string")
    if type(count) is not int or count <= 0:
        raise ValueError("count must be a positive integer")

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    number = int.from_bytes(digest[:8], "big")
    return number % count


users = ["SV001", "SV002", "SV003", "SV004", "SV005"]
route = {user: stable_bucket(user, 16) for user in users}
assert len(route) == len(users)
assert all(0 <= bucket < 16 for bucket in route.values())
assert stable_bucket("SV001", 16) == stable_bucket("SV001", 16)
~~~

### 24.1. Decoupling Buckets from Machines

~~~text
Logical buckets 00..03 -> node A
Logical buckets 04..07 -> node B
Logical buckets 08..11 -> node C
Logical buckets 12..15 -> node D
~~~

When adding node E, several **buckets** can migrate to E without changing `stable_bucket(user, 16)`. This is a logical routing model only, without networking, replication, or transactions.

### 24.2. Hashing Rules Also Need Versioning

If version 1 hashes `SV001` as-is while version 2 lowercases it first, keys will switch buckets. Document normalization, encoding, and mapping versions explicitly, never changing them silently once production data exists.

### 24.3. Even Hashing Does Not Guarantee Balanced Load

Five keys across 16 buckets can still collide. Moreover, one key receiving 1 million requests/s alongside four keys at 1 request/s still causes a hotspot even if **key counts** look balanced.

## 25. Rebalancing: Moving Shards When Adding or Removing Machines

When a node saturates or new machines join, the system can **transfer ownership of selected shards**. This involves more than copying files:

~~~mermaid
flowchart TD
    A["Source actively serving shard S"] --> B["Copy consistent snapshot to target"]
    B --> C["Stream/replay changes from log position"]
    C --> D["Catch up and verify invariants/checksums"]
    D --> E["Cut over ownership with epoch/metadata"]
    E --> F["Clients route to new owner"]
    F --> G["Monitor and clean up source safely"]
~~~

### 25.1. Why Copying a Snapshot Alone Is Not Enough

While copying 100 GB to the target, the source may accept thousands of new writes. If the target only holds the initial snapshot, it **misses writes made during the copy**.

A standard pattern is taking a **snapshot at log offset K** and then **replaying log entries after K** until caught up. One must define which replica may commit during each phase.

### 25.2. Cutover Is Not Just Updating an Owner Field

During ownership handoff:

- Which writes are in flight to the old owner?
- Can stale routers/clients keep sending writes there?
- Are reads permitted from the target before full log catch-up?
- Which node is authoritative if rollback is needed?
- What if metadata updates succeed yet the target crashes?

You typically need **epochs/generations, fencing, an ownership transfer protocol, and rollback states**.

### 25.3. Do Not Delete the Source Immediately After Cutover

Retain the source per policy until data reconciliation, rollback windows, retention rules, and backups are verified. Meanwhile, the old source must **block unauthorized new writes**.

### 25.4. Goals of Rebalancing

Rebalancing may aim to equalize:

- Data bytes.
- IOPS or writes/s.
- CPU and cache misses.
- Network traffic.
- Tenant isolation priorities.
- Fault-domain placement and redundancy.

Equalizing **shard count** rarely equalizes **actual workload**.

## 26. Two Shard-Migration Approaches and Dual-Write Risks

Rebalancing protocols vary with acceptable downtime and consistency guarantees.

### 26.1. Brief Write Freeze for Ownership Handoff

When a shard can pause writes briefly:

1. Mark the shard as **migrating**.
2. Pause or queue new writes in that shard's scope.
3. Copy remaining data and delta changes.
4. Reconcile row counts, versions, log positions, and invariants.
5. Switch ownership via versioned metadata with epoch/fencing.
6. Re-open writes on the new owner and redirect routers.

This is simpler to reason about than zero-downtime migration, at the cost of a **brief write pause**.

### 26.2. Online Catch-Up Migration

~~~text
Phase A: source remains sole writer; target copies snapshot.
Phase B: source ships logs; target replays changes.
Phase C: target catches up to source log, prepares cutover.
Phase D: ownership transfers via epoch/fenced protocol.
Phase E: target is owner; source rejects stale writes.
~~~

**Never allow source and target to independently confirm conflicting writes** without a sound multi-writer conflict protocol.

### 26.3. Dual-Writes Can Fail Halfway

~~~text
Client writes source -> succeeds
Client writes target -> fails
Client times out and retries
~~~

The two stores have **diverged**. Without idempotency and version checks, retries can duplicate or overwrite state. Use dual-writes only with an explicit **reconciliation, idempotency, and commit protocol**, never by casually "calling two APIs in one function."

### 26.4. Post-Migration Verification

- Counts per range/bucket, not merely global row counts.
- Checksums/hashes over normalized records sharing the same schema version.
- Log positions and applied entry counts.
- Invariants such as sum of balances, uniqueness, or registration counts.
- Sampling hot keys and recently modified records.

Two shards having **identical row counts** do not guarantee **identical data**.

### 26.5. Requests In Flight Across Cutover

A request sent to the old owner before cutover that times out afterward may be retried against the new owner. Contracts require **request IDs, commit-status lookup, epochs, and safe retries** rather than confirming a business operation twice.

## 27. Replicating Each Shard: Combining Both Techniques

~~~mermaid
flowchart TD
    C["Client/API"] --> R["Shard router: key -> shard"]
    R --> S1["Shard 1 leader"]
    R --> S2["Shard 2 leader"]
    R --> S3["Shard 3 leader"]
    S1 --> F1["Shard 1 follower"]
    S2 --> F2["Shard 2 follower"]
    S3 --> F3["Shard 3 follower"]
~~~

Each shard owns **a slice of the keyspace**; replicas within that shard hold **that same key slice** at varying sync points.

### 27.1. Illustrative Placement

| Shard | Key Slice | Replicas on Nodes |
| --- | --- | --- |
| S1 | Buckets 00–03 | A, D, G |
| S2 | Buckets 04–07 | B, E, H |
| S3 | Buckets 08–11 | C, F, I |

To survive a host crash, a shard's replicas must reside on **independent hosts**. Placement must also balance CPU/IOPS across nodes, not just shard counts.

### 27.2. Two Metadata Layers

1. **Shard routing:** which logical shard owns a key/bucket?
2. **Replica placement/leadership:** which replicas belong to the shard, who is the current leader, and what is the term/log progress?

Moving a follower to another machine need not alter the key → shard function. Transferring shard ownership changes commit authority and routing.

### 27.3. One Machine Can Serve Multiple Shards

If node A hosts S1's leader and S2's follower, losing node A affects **both shards** differently. Evaluate fault tolerance **per replication group**.

### 27.4. Per-Shard Consensus Groups

Some systems run an independent consensus group per shard with separate terms, logs, leaders, and memberships. Many groups increase heartbeat, metadata, election, and scheduling overhead. There is not necessarily a single cluster-wide quorum committing every shard.

## 28. Single-Shard vs. Multi-Shard Queries

### 28.1. Single-Shard Query

When sharded by user ID:

~~~sql
SELECT lesson_id, score
FROM progress
WHERE user_id = ?;
~~~

The router targets **one shard**; co-locating indexes and data by user improves locality when workloads fit this access pattern.

### 28.2. Scatter–Gather

To count how many learners completed each lesson:

~~~sql
SELECT lesson_id, COUNT(*)
FROM progress
WHERE completed = 1
GROUP BY lesson_id;
~~~

when partitioned by user, a coordinator may:

1. Dispatch subqueries to every shard (**scatter**).
2. Have each shard compute partial aggregates.
3. Collect and combine responses (**gather**).
4. Handle slow/failed shards and consistent-snapshot rules.

### 28.3. Fan-Out Makes Tail Latency Harder to Control

If a query must wait for **all 20 shards**, latency is gated by the slowest shard plus merge overhead. "Each shard holds 1/20th of the data" **does not imply** a cluster-wide aggregate runs 20x faster.

### 28.4. Global Secondary Indexes

If lookups frequently filter by lesson ID while sharding by user ID, options include:

- Global secondary index/registry.
- Materialized read model updated via CDC/events.
- Separate analytics store.

Each solution must define **index update lag, repair, duplicates, consistency, and backups**.

### 28.5. Cross-Shard Consistent Snapshots

A report reading shard A at t1 and shard B at t2 may combine data **from inconsistent points in time**. If a report requires a consistent global snapshot, use cross-shard snapshot isolation protocols or watermarks per system design.

## 29. Cross-Shard Transactions Are a Distinct Problem

For example, wallet A lives on shard 1 and wallet B on shard 2. Transferring 50 units requires:

- Deducting exactly 50 from A.
- Crediting exactly 50 to B.
- Never reporting success if only half committed.

Two independent local transactions are insufficient:

~~~text
Shard 1: debit A 50, COMMIT succeeds
Shard 2: credit B 50, network error / ROLLBACK
Outcome: money left A without arriving at B
~~~

### 29.1. Two-Phase Commit (2PC) Conceptually

A **coordinator** orchestrates:

1. **Prepare:** participants validate/persist preparation state and promise they can commit or abort per protocol.
2. **Commit/abort:** coordinator decides; participants obey and recover the decision across crashes.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Shard A
    participant B as Shard B
    C->>A: PREPARE(T)
    C->>B: PREPARE(T)
    A-->>C: READY
    B-->>C: READY
    C->>A: COMMIT(T)
    C->>B: COMMIT(T)
    A-->>C: ACK
    B-->>C: ACK
~~~

This illustrates only the **happy path**. Real 2PC requires durable logs, retries, recovery, participant crash/timeout handling, and resolving prepared participants unsure of the outcome.

### 29.2. Costs and Limits

- Extra round trips and higher latency.
- Locks/resources held while prepared.
- Classic 2PC can **block** if the coordinator fails at a critical phase.
- Distinguish a DB engine's transaction manager from an application-written coordinator.

Some distributed databases support multi-shard transactions, yet **not all multi-node engines provide the same isolation guarantees**.

### 29.3. Co-Location Avoids Coordination

If most transactions touch one user or tenant, sharding by user/tenant keeps records updated together on **the same shard**, reducing 2PC usage. Still, transfers between two users on different shards require an explicit design.

## 30. Sagas and Compensable Workflows

When a business workflow spans services lacking a global transaction, a **Saga** splits it into local commits paired with **compensating** actions per policy.

~~~text
Reserve seat -> Charge card -> Create itinerary

If Create itinerary fails:
    Refund/void charge if possible
    Release seat
    Record failed/compensating status explicitly
~~~

### 30.1. Compensation Is Not Atomic Rollback

An email already sent **cannot be truly unsent**. Refunds take time or can fail themselves. Workflows require intermediate statuses, **retries/idempotency, and monitoring**, rather than pretending every step vanishes cleanly on error.

### 30.2. Transactional Outbox

Within one service, write an **outbox event in the same DB transaction** as the domain mutation. A worker publishes events post-commit; consumers must handle **duplicates** by ID because events may be redelivered.

Outbox solves "DB commits then publish fails," yet **does not automatically turn** two services into a distributed exactly-once transaction.

### 30.3. When Are Sagas Appropriate?

When steps have **meaningful business compensations** and temporary intermediate states are acceptable. Invariants demanding strict atomicity—such as **never creating or losing monetary balances**—need ledger accounting and safe protocols rather than ad-hoc "refund on error" scripts.

## 31. Uniqueness and Foreign Keys Across Shards

A single-node DB can enforce:

~~~sql
UNIQUE(email)
FOREIGN KEY (course_id) REFERENCES courses(course_id)
~~~

When sharded by user ID, two users sharing an email could land on **different shards**. A shard-local unique constraint **does not enforce cluster-wide uniqueness**.

### 31.1. Handling Global Uniqueness

- Shard by the unique field if workload-compatible and all writers route consistently.
- Maintain a **global unique registry/index** with atomic updates.
- Use a distributed DB supporting **global constraints**.
- If uniqueness is only required **per tenant**, scope the constraint to that tenant.

### 31.2. Cross-Shard Foreign Keys

An enrollment on shard A references a course on shard B. Many sharded systems do not enforce cross-shard foreign keys, requiring application-level validation/transactions or schema redesign. Never assume SQL `FOREIGN KEY` declarations enforce cluster-wide integrity if the engine checks locally.

### 31.3. Global IDs

UUIDs, timestamp-embedded IDs, and centralized counters carry trade-offs regarding:

- Uniqueness assumptions.
- Ordering and index locality.
- Clock dependence.
- Recovery across restarts.
- Node ID collisions or ID-service partitions.

A unique ID **does not automatically imply strict real-time chronological order**.

## 32. Caching, Replicas, and Hot/Cold Data

Not every read must hit the database:

~~~text
Client
  -> CDN/edge cache for images and static lessons
  -> Application cache for suitable metadata
  -> Read replica for stale-tolerant queries
  -> Leader/quorum read for operations requiring fresh data
~~~

### 32.1. Caching Can Relieve Load Before Sharding

A rarely changing course catalog read millions of times fits well behind caches with well-designed **TTLs, versions, and invalidation**, letting the DB focus on writes and dynamic queries.

### 32.2. Cache Invalidation Is a Consistency Problem

Suppose an instructor edits a quiz answer; the leader commits while caches and followers hold the old version. Ask:

- What is the source of truth?
- How stale may the cache be?
- Must writers read the new version right away?
- How do caches receive invalidations, and what if an invalidation event drops?

Never rely on stale caches for **authorization decisions, payments, or last-seat sales** without strict validation at commit time.

### 32.3. Caches Are Not Backups

Caches allow eviction and offer no durability promise. And up-to-date read replicas **replicate accidental deletions too**. Backups remain an independent layer with retention and restore testing.

## 33. Capacity Planning: An Illustrative Quantitative Example with Assumptions

Assume:

- 60,000 reads/s and 6,000 writes/s.
- Each node **ideally** handles up to 12,000 reads/s or 2,000 writes/s for this workload type.
- Ignoring replication overhead, coordination, skew, and failure headroom **for illustration only**.

### 33.1. Read Replicas

If writes still go to one leader, that leader receives **6,000 writes/s**, exceeding the illustrative 2,000 writes/s limit. Adding read replicas does not remove this writer bottleneck.

### 33.2. Write Sharding

Splitting writes evenly across four shards:

\[
6\,000/4=1\,500\text{ writes/s/shard}.
\]

Average write load falls under the assumed 2,000 writes/s cap **before counting overhead and headroom**.

### 33.3. Splitting Reads

Splitting 60,000 reads/s evenly across six serving nodes:

\[
60\,000/6=10\,000\text{ reads/s/node}.
\]

Yet nodes both apply replication logs and serve queries, and query costs vary widely. This is **not production sizing math**; it merely illustrates how read-replica count and write-shard count address different targets.

### 33.4. Headroom for Node Failures

A cluster running at 100% utilization with all nodes online has zero headroom when one node fails and shifts load elsewhere. Production capacity planning must include **N+1 failure headroom, p99 targets, compaction, backups, rebalancing, and peak traffic**.

### 33.5. Replication Amplification

Replicating each logical write across three copies increases total written bytes and network traffic. Actual **write amplification** depends on storage engine, compression, indexes, WAL, and protocol; never assume 3 replicas simply multiply every resource cost by an exact factor of 3.

## 34. Observing Distributed Systems: Metrics Must Carry Semantics

| Metric | Question Answered |
| --- | --- |
| Replica apply lag / commit lag | How far behind is the replica in log/time/transactions? |
| Leader change / election count | Is leadership churning and disrupting traffic? |
| Quorum unavailable | Which shards lack enough voters to commit? |
| Per-shard storage bytes | Which shards have skewed storage growth? |
| Per-shard write/read QPS | Is there a hotspot from keys or placement? |
| Per-shard CPU/IOPS | Is real load balanced? |
| Routing stale/redirect rate | Are clients using outdated maps after cutover? |
| Cross-shard query fan-out | How many shards do queries touch and wait on? |
| Conflict/merge rate | Are multi-writer conflicts occurring? |
| Transaction abort/retry | Is coordination becoming a bottleneck? |
| Empirical RPO/RTO | How much time and data do failovers/restores take? |
| Restore verification | Can data and invariants truly be recovered? |

### 34.1. Averages Hide Hotspots

A 40% cluster-wide average CPU graph does not prove Shard C isn't saturated. Inspect **per-shard, per-node, per-tenant** metrics and latency tails.

### 34.2. Replica Lag Must Specify the Milestone

"Lag=0" on **received log offset** does not guarantee a follower has applied entries for queries. Align monitoring metrics with the **client-facing contract**.

### 34.3. Tracing by Request ID

Requests traverse gateway, shard router, leader, follower, and DB transactions. Distributed traces isolate time spent in **routing, network, locks, replica waits, coordination, or app logic**.

### 34.4. Measure After Rebalancing

Do not stop after "moved 10 shards." Confirm load and latency improved, replica counts are healthy, stale routing redirects subsided, logs caught up, and backups/restores remain valid.

## 35. Availability and Recovery Planning

Three related yet distinct goals:

1. **Availability:** which requests does the system serve during faults?
2. **Durability/RPO:** which acknowledged writes could be lost after a fault?
3. **RTO:** how fast is service restored after an incident?

### 35.1. Losing a Follower

If the leader and sufficient replicas/quorum remain healthy, writes can continue per protocol; read capacity may dip, and **redundancy is degraded** until the follower is rebuilt.

### 35.2. Losing the Leader

Requires electing/promoting a new leader, fencing the old leader, updating routing, resolving uncommitted writes, and restoring replica count. Latency and availability may fluctuate during transition.

### 35.3. Losing an Entire Zone

If every replica of a shard sits in one zone, that shard can become unavailable. **Cross-zone** placement tolerates zone failure when replica count, quorum placement, and network routing support it.

### 35.4. Accidental Deletion

Replication faithfully propagates deletions to all replicas. You need **backups/PITR or versioning/retention** per contract; failover alone cannot rewind to before a deletion.

### 35.5. Controlled Fault Injection

In appropriate test environments, exercise:

- Killing leaders and followers.
- Network partitions and reconnection.
- Heavy replica lag from throttled I/O.
- Commit timeouts where the DB actually succeeded.
- Shard migration under active writes.
- Restoring backups into an isolated environment.

**Never run destructive failover experiments directly on production** without approvals, rollback plans, and safeguards.

## 36. Case Study A — Growing a Learning Platform from 1 Machine to Many

Suppose the platform manages these data categories:

| Data Category | Access Pattern | Consistency Considerations |
| --- | --- | --- |
| Public course catalog | Very read-heavy, few writes | Can tolerate short bounded staleness |
| Per-learner progress | Read/write per user | Read-your-writes right after saving progress |
| Capacity-limited class enrollment | Many users competing for last spot | Invariant: never over-enroll capacity |
| Submissions and videos | Large objects, high bandwidth | Integrity, permissions, consistent metadata at publish |
| Analytics reports | Multi-user scans | Delayed pipeline acceptable if contract permits |

### 36.1. Phase 1 — One Well-Tuned DB and Sound Schema

Before adding shards:

- Identify slow queries and add justified indexes.
- Enforce transactions/constraints on class enrollment.
- Establish verifiable backup and restore procedures.
- Measure read/write throughput, DB CPU, I/O, and p99.
- Consider vertical scaling or batching/caching improvements.

If the bottleneck is a missing index, sharding only turns a bad query into a **distributed bad query**.

### 36.2. Phase 2 — Read Replicas and Caching

Catalog reads can use caches or replicas when **staleness is acceptable**. Immediately after saving progress, a user's subsequent read can route to the leader or a replica caught up to that commit position.

**Never route all reads to followers** if those reads decide who gets the last enrollment slot or depend on strictly fresh state.

### 36.3. Phase 3 — Sharding Progress by User

When writes or storage exceed one replication group and workloads are user-scoped:

~~~text
stable hash(user_id) -> logical bucket -> progress shard

Shard 0: progress for subset of users
Shard 1: progress for another subset
Shard 2: ...
~~~

Each shard is replicated across fault domains. Single-user progress queries hit one shard; course-wide lesson reports use scatter–gather or an analytics pipeline.

### 36.4. Phase 4 — Separating Enrollment from Progress

If thousands of students race for **the last seat in one class**, sharding progress by `user_id` does not solve contention on **that class**. Enrollment capacity needs an authoritative source using **conditional atomic updates and unique/transactional constraints**, perhaps keyed by `course_id` or a dedicated model.

This shows why **each data class has distinct access patterns and consistency boundaries**.

### 36.5. Phase 5 — Measure Before and After

Verify:

- Catalog and progress read latencies.
- Replica apply lag and stale-read rate.
- Per-shard CPU, bytes, and write QPS.
- Enrollment conflicts/retries and invariant violations (target: zero).
- Impact of node/zone failure, actual RTO/RPO.
- Total infrastructure cost and operational load.

## 37. Case Study B — Marketplace with One Last Item

An item has only **1 unit** left, with 20,000 nearly simultaneous purchase requests.

### 37.1. Pitfall: Replicate and Let Every Replica Sell Locally

~~~text
Replica A: stock=1 -> confirms Order A -> stock=0
Replica B: stock=1 -> confirms Order B -> stock=0
Network not yet synced; both returned success.
~~~

Reconciling both replicas to `stock=0` later cannot undo two **business confirmations**. This is an **invariant** problem, not merely choosing a merge algorithm.

### 37.2. Design Requires a Single Commit Authority Per Item

One viable design:

- Route purchase commands for that item to an **appropriate owner/transaction coordinator**.
- Decrement stock only if `stock > 0` atomically and durably.
- Record reservation/order in the same transaction scope where supported.
- Attach an **idempotency key** so client retries do not double-order.
- Replicate outcomes per policy and read status under matching consistency rules.

If traffic concentrates on **one single SKU**, sharding by SKU cannot split writes on that SKU. Add rate limiting/queueing, reduce lock contention, or change the business flow (such as timed holds), still guarding the invariant.

### 37.3. Post-Commit Timeouts

Clients can lose responses after DB commit. Retries need **request ID outcome lookup** rather than assuming timeouts mean nothing was ordered.

### 37.4. What Are Replicas For Here?

Replicas serve catalog/status reads where staleness is allowed, enable failover, and improve availability per protocol. They do not allow **two independent leaders to simultaneously sell the last unit** without proper coordination.

## 38. Case Study C — Multi-Region Geographic Service

A service serves users in Hanoi, Singapore, and Frankfurt. The organization wants low regional read latency while preserving account consistency.

### 38.1. Placing Replicas Near Readers

Read replicas across regions cut read RTT **provided** data has replicated and queries are served locally. If writes still travel to a single leader region, cross-region write latency remains bound by network distance.

### 38.2. Cross-Region Synchronization

Waiting for a majority across continents on every write increases latency. Switching to cross-region async requires accepting **lag and non-zero RPO** per contract.

**You cannot simultaneously have** lowest-latency local writes everywhere, full availability under half-network loss, and global linearizability for all operations.

### 38.3. Data Residency

If contracts mandate a tenant's data **stays within one specific jurisdiction**, blindly replicating across all regions **violates compliance**. Placement policies must audit logs, backups, caches, analytics copies, and metadata—not just primary tables.

### 38.4. Failover and Local Users

If the leader region loses connectivity, traffic may shift to quorum-holding regions. Yet failover must verify **commit safety, latency, access permissions, and consistency**—not merely swap DNS records.

## 39. Decision Workflow: Replicas, Shards, or Both?

A practical workflow:

~~~mermaid
flowchart TD
    A["Measure workload & SLOs: reads, writes, bytes, p99"] --> B{"Where is the main bottleneck?"}
    B -- "Unoptimized queries/CPU" --> Q["Tune schema, indexes, code, cache; re-measure"]
    B -- "Read capacity" --> R["Evaluate read replicas/caches with explicit consistency"]
    B -- "Single-node writes/storage" --> S["Evaluate shard key, data & write partitioning"]
    B -- "Single point of failure" --> F["Evaluate replication, placement, failover, backups"]
    Q --> Z["Check goals/cost and test failures"]
    R --> Z
    S --> Z
    F --> Z
    Z --> T{"Meets SLOs, invariants, RPO/RTO?"}
    T -- "No" --> A
    T -- "Yes" --> U["Monitor skew, lag, and capacity continuously"]
~~~

### 39.1. Reasoning Order

1. **Set targets:** what throughput, latency, durability, and availability are required?
2. **Measure bottleneck:** reads, writes, I/O, disk space, caching, DB locks, or network?
3. **Specify consistency:** which operations need linearizable, snapshot, or RYW guarantees?
4. **Pick strategy:** scale-up, cache, replicas, shards, or hybrid.
5. **Select keys and fault domains:** locality, skew, global invariants.
6. **Design recovery:** leader election, backups, RPO/RTO, rollback.
7. **Design migration:** snapshot, catch-up, cutover, fencing.
8. **Re-measure:** latency, throughput, cost, failure drills, data invariants.

### 39.2. Hard Disqualifiers Before Benchmarking

An option that benchmarks fast is still invalid if it:

- Violates regional data-residency rules.
- Fails core ordering/inventory invariants.
- Lacks viable backup/restore to target RPO/RTO.
- Cannot survive a required zone outage.
- Exceeds the team's operational capability.

### 39.3. Ecosystem Questions

- Does the engine offer **native sharding** or require custom routing?
- Are **cross-shard transactions** supported, and at what isolation level?
- Are there **session/version-based read consistency** APIs?
- Are reliable **backup/recovery and CDC** tools available?
- Can the engine rebalance and mitigate hotspots?
- Can ops handle **split-brain, stale routes, and replica lag**?

Never pick technology from marketing feature lists without verifying **the exact scope of guarantees**.

## 40. Common Misconceptions

| Misconception | Correction |
| --- | --- |
| "Replication and sharding are the same" | Replication duplicates copies; sharding divides keyspaces |
| "Three replicas mean each stores 1/3 of data" | Full replicas each store the entire dataset |
| "Adding a read replica doubles write speed" | A single leader can still remain the write bottleneck |
| "Sharding automatically boosts availability" | Losing an unreplicated shard breaks service for its keys |
| "Having replicas replaces backups" | Deletions, bugs, and ransomware propagate to replicas |
| "Sync replication means all followers show new writes instantly" | ACK can precede apply depending on engine |
| "Async replication cannot be used for anything important" | Appropriate whenever bounded RPO/lag fits the data |
| "Receiving an ACK means user transaction finished once" | Transport/replica ACKs differ from business commits and idempotency |
| "Byte lag=0 means follower reads are fresh" | Received log offset differs from applied/committed state |
| "Failover is just changing an IP" | Requires fencing, log safety, routing updates, and safe retries |
| "An old leader stops when its lease expires" | It may pause or not yet realize its lease lapsed |
| "Intersecting majorities alone implement consensus" | Terms, logs, elections, persistence, and apply rules are required |
| "R+W>N guarantees linearizability everywhere" | It is only an intersection condition missing protocol rules |
| "CAP means always pick 2 of 3" | Depends on partition conditions, definitions, and paths |
| "AP is completely inconsistent" | Guarantees exist with specific scopes, timing, and conflict rules |
| "Eventual consistency converges even under permanent partitions" | Assumes eventual communication and valid conflict resolution |
| "LWW never loses updates" | It can discard valid concurrent updates |
| "CRDTs solve all transactions" | They do not enforce arbitrary uniqueness or capacity invariants |
| "Four shards mean 4x throughput" | Hot keys, skew, overhead, and cross-shard queries limit gains |
| "Hashing keys balances load automatically" | Uniform key counts do not ensure uniform requests or bytes |
| "Modulo hash scales nodes without moving much data" | Changing N remaps a large fraction of keys |
| "Consistent hashing needs no rebalancing" | Actual data movement and in-flight cutover are still required |
| "Shard count equals node count" | Nodes hold multiple shards; shards hold multiple replicas |
| "Copying a snapshot finishes migration" | Log catch-up, cutover/fencing, and reconciliation remain |
| "Writing source and target together keeps them consistent" | Dual-writes can fail partially |
| "Fast single-shard queries mean fast cluster aggregates" | Fan-out waits on the slowest shard |
| "Per-shard uniqueness enforces global uniqueness" | Global uniqueness requires dedicated strategies |
| "2PC has no failure points" | Can block and hold locks/resources |
| "Saga refunds act like ACID rollback" | Compensations can lag or fail |
| "Caches are durable sources of truth" | Caches evict data and hold stale entries |
| "Low average CPU proves no hotspots" | Inspect per-shard and per-node metrics |
| "Scaling out is always cheaper than scaling up" | Coordination, traffic, recovery, and ops add cost |

## 41. Self-Study Exercises

### Exercise 1 — Distinguish Two Techniques

Given 6 records A–F, sketch a **3 full-replica** system and a **3-shard un-replicated** system. In each system, which records sit on each machine? Under what assumptions does losing one machine impact data or availability?

### Exercise 2 — Read Scaling vs. Write Scaling

A DB node handles 50,000 reads/s and 10,000 writes/s, with writes saturating CPU. Does adding 3 read replicas while keeping one write leader solve this? List metrics to measure before sharding.

### Exercise 3 — Measurable SLOs

Turn "the service must be fast and reliable" into two SLOs specifying **p99 latency, request type, time window, and workload**. Which SLO relates to read replicas, and which forces evaluating write capacity?

### Exercise 4 — Scale-Up vs. Scale-Out First

A DB uses only 20% CPU yet lacks indexes, causing multi-GB scans per query. Should you immediately buy five more DB servers? Outline an experiment order.

### Exercise 5 — Distinguish Partition Meanings

Consider three situations: user rows split by ID; a router dropping connectivity between two data centers; an orders table split monthly on one host. Name each partition type and explain.

### Exercise 6 — Are Replicas Backups?

An administrator accidentally drops an entire table; the drop replicates across three nodes. Can replicas restore yesterday's state? What backup/recovery mechanism is needed?

### Exercise 7 — Async Failover

Leader L returns OK for a write at t=10 ms; follower F receives the log at t=30 ms; L fails at t=20 ms. If F is promoted before receiving that write, what might the client see? What does this imply about RPO?

### Exercise 8 — Sync ACK

A follower confirms **receipt in RAM**, not yet fsynced or applied. Can you conclude the follower survives power loss and reads immediately reflect the new version? Explain both boundaries.

### Exercise 9 — Replica Lag

Leader commits version 85 while follower applies version 83. A learner saves progress and opens the results screen. Propose at least two ways to guarantee read-your-writes.

### Exercise 10 — Consistency Models

Distinguish linearizability, eventual consistency, read-your-writes, and monotonic reads. Give one example of each inside a learning platform.

### Exercise 11 — Quorum N=3

Evaluate `R+W>N` for `(R=1, W=3)`, `(R=2, W=2)`, `(R=1, W=1)`. Why is arithmetic alone insufficient to prove linearizable reads?

### Exercise 12 — Quorum N=5

With R=4 and W=2, must two write quorums intersect? What condition guarantees every pair of write quorums intersects under static membership?

*Check:* No. With N=5, we need `W > 2.5`, so **W must be at least 3** for every pair of write quorums to intersect.

### Exercise 13 — CAP

Two node groups A and B lose communication yet both receive requests. If the system promises linearizable reads/writes on the same key, can both sides always succeed immediately? Explain the difference between CAP Availability and an uptime SLO.

### Exercise 14 — Split-Brain

An old leader pauses, a follower wins election as new leader, then the old leader wakes up. Why is updating DNS alone insufficient? Where must fencing tokens or terms be checked?

### Exercise 15 — Majority Placement

Three voters sit across three zones; one zone suffers a complete outage. Can a majority of 2 still form? If the two remaining zones also lose connectivity with each other, how does commit capability change?

### Exercise 16 — Multi-Leader Conflict

In region A, display name becomes "Lan"; in region B, it becomes "Mai" while disconnected. State three possible reconciliation policies and a downside of each.

### Exercise 17 — LWW

Machine A's clock is 10 seconds ahead of B's. Two updates occur in the opposite real-time order of their timestamps. Why can wall-clock LWW drop the update the user actually performed later?

### Exercise 18 — CRDTs

Why is a grow-only set easier to merge than "exactly one ticket remaining"? Explain the difference between **data convergence** and **enforcing business invariants**.

### Exercise 19 — Hash vs. Range Sharding

A system has monotonically increasing user IDs; requests usually look up one user by ID, yet reports scan IDs 1000 to 9000. Compare hash and range sharding on write balance and range queries.

### Exercise 20 — Choosing Shard Key

Progress is read/written by `user_id`, while analytics aggregates by `lesson_id`. Which shard key optimizes learner workflows? How should global reports be handled?

### Exercise 21 — Hotspot

A cluster has four shards with loads 4%, 6%, 85%, 5%. Does adding capacity to the lowest-load shard help? How should you measure key distribution, tenants, and per-shard CPU/IOPS?

### Exercise 22 — Salting

A global counter sees 100,000 increments/s. Adding 100 salts reduces single-key contention, yet why does reading the **exact instantaneous count** become harder?

### Exercise 23 — Stable Hashing

Is Python's built-in string `hash()` suitable for long-lived cross-process routing maps? Explain the role of UTF-8, SHA-256, and normalization in the example.

### Exercise 24 — Consistent Hashing

Why can simple modulo remap many keys when N changes? How does a consistent hash ring limit key movement? What must still happen with **actual data** after placement changes?

### Exercise 25 — Virtual Buckets

16 logical buckets sit across four nodes A–D. Adding node E moves buckets 3, 7, 11, 15 to E. Does the `key -> bucket` function change? Which metadata must update so clients stop writing to the old owner?

### Exercise 26 — Snapshot and Log Catch-Up

Source snapshots at log index 1000 and keeps taking writes to 1300 during transfer. Target only holds the snapshot. Which log indexes must be replayed before cutover? What happens if index 1201 is skipped?

### Exercise 27 — Dual-Writes

During migration, the source write succeeds while the target write times out, and the client retries. Describe the risks and how request IDs, log positions, and reconciliation mitigate them.

### Exercise 28 — Placement

One node hosts leader S1 and follower S2 and crashes. How can both shards be impacted? Why shouldn't fault tolerance be judged solely by total machine count?

### Exercise 29 — Scatter–Gather

An aggregate query waits on 12 shards. If 11 reply in 30 ms while the last takes 2 seconds, what happens to total latency? What timeout, partial-result, and consistency choices must be documented?

### Exercise 30 — Global Uniqueness

Emails must be globally unique even though users are sharded by `user_id`. Are shard-local unique constraints enough? Propose a global index/registry or schema alternative.

### Exercise 31 — 2PC

Transferring funds across shards A and B. Outline both phases of 2PC and explain what happens if the coordinator crashes **after PREPARE before delivering its decision to one participant**.

### Exercise 32 — Saga

A reserve-seat → charge-card → send-email workflow must compensate when email fails. Can a successfully sent email be rolled back? Explain why compensation differs from ACID rollback.

### Exercise 33 — Idempotency

A client times out after an order commits, then retries to a newly promoted leader after failover. Where should the request ID live and what contract prevents duplicate orders?

### Exercise 34 — Capacity Planning

A system sees 6,000 writes/s; each shard handles up to 2,000 writes/s in benchmarks. With four evenly loaded shards, how many writes/s hit each shard? Why is that alone insufficient to declare production capacity sufficient?

*Check:* 1,500 writes/s/shard assuming even distribution; must still account for replication overhead, skew, failure headroom, and p99.

### Exercise 35 — Do Not Misread "Lag=0"

Monitoring shows follower received log matches the leader, yet applied log lags by 300 ms. Are follower queries guaranteed to see newly committed writes? Which metric should you monitor?

### Exercise 36 — Multi-Region

Users span three continents; you want low read latency and linearizable account writes. Where do you place read replicas, leader, and quorums? Describe RTT and read-your-writes trade-offs.

### Exercise 37 — Data Residency

A customer tenant requires all data to remain inside one region. If your system replicates logs, snapshots, backups, and analytics everywhere, does it comply? List components to audit.

### Exercise 38 — Learning Platform Strategy

Design a topology for: read-heavy catalog, user-scoped progress, seat-limited enrollment, large videos, and analytics. Specify which datasets use **cache, read replicas, shards, DB transactions, object storage, and pipelines**. Explain invariants and failure models.

### Exercise 39 — Testing Leader Failover

Design a drill killing the leader with an in-flight request while the client times out and retries; verify zero duplicate business writes, committed-log preservation per contract, and rejection of the old leader upon recovery.

### Exercise 40 — Synthesis Problem

A service suffers high read p99 while the writer is unsaturated, yet one tenant consumes 70% of IOPS. The CTO proposes "add five full replicas and shard by timestamp." Point out what to measure, why each proposal may miss the real target, and how to run a small experiment before re-architecting.

## 42. Design Application Checklist

1. **What scaling goal is targeted?** Throughput, p99, capacity, availability, or durability?
2. **Has the real bottleneck been measured?** Queries/indexes, CPU, I/O, network, locks, caching?
3. **Are scale-up or single-node optimizations still viable?**
4. **Is replication serving the right goal?** Read scaling, fault tolerance, DR?
5. **Is sharding serving the right goal?** Splitting data/writes rather than merely cloning?
6. **Are data partitions distinguished from network partitions?**
7. **Are replicas placed across distinct fault domains?** Hosts, zones, regions, admin credentials?
8. **Are backups/restores independent and tested?** Never substitute replicas for backups.
9. **At what milestone is a write acknowledged?** Local commit, replica receive, durable flush, apply, quorum?
10. **Are RPO/RTO and failure scope defined?**
11. **What consistency model governs reads?** Linearizable, session, eventual, RYW?
12. **Can reads hit lagging followers?** How are critical stale reads prevented?
13. **If using quorums, are membership and version protocols sound?**
14. **On leader failure, are committed logs protected?**
15. **Is split-brain blocked with real terms/epochs/fencing?**
16. **Are timeouts/retries idempotent?** Missing responses do not prove uncommitted writes.
17. **Does the shard key offer locality, cardinality, stability, and distribution?**
18. **Are per-shard bytes/IOPS/QPS and hot keys monitored?**
19. **Was range, hash, or directory chosen based on query patterns?**
20. **Is routing metadata versioned?** Are stale clients safely redirected or rejected?
21. **Are logical buckets decoupled from physical nodes?**
22. **Does resharding include snapshot + catch-up + cutover + fencing?**
23. **Are versions, logs, checksums, and invariants verified post-migration?**
24. **Are cross-shard fan-out and consistent-snapshot needs accounted for?**
25. **Are global uniqueness and foreign keys handled explicitly?**
26. **Do cross-shard transactions need 2PC, co-location, Sagas, or another pattern?**
27. **For distributed workflows, are outbox/dedup/compensation clear?**
28. **Are stale caches kept out of critical invariant decisions?**
29. **Does capacity include replication overhead and N+1 node loss headroom?**
30. **Are p99, replica lag, elections, redirects, and aborts/retries tracked?**
31. **Have controlled network partitions and leader failovers been tested?**
32. **Have data residency, security, permissions, backups, and log copies been audited?**
33. **Do ops/migration costs fit team capabilities?**
34. **Do architecture conclusions explicitly state system scope and assumptions?**

## Key Takeaways

- **Replication creates copies; sharding divides datasets.** They solve different problems and combine by replicating each shard.
- **Scaling goals must be measurable.** Adding machines does not automatically raise throughput, lower p99, or fix write hotspots.
- **Synchronous and asynchronous replication differ on the commit-acknowledgment path**; ask when followers ACK, whether data is durable/applied, and which writes failover preserves.
- **Stale reads, replica lag, and read-your-writes** belong to the read contract, not a single byte-lag gauge.
- **Quorums require full protocols.** `R+W>N` ensures read/write intersection under assumptions, not linearizability by itself.
- **CAP describes one trade-off under network partitions** with specific formal definitions; it does not replace latency, cost, and availability SLO analysis.
- **Failover must fence stale leaders.** Election, terms/epochs, fencing, and committed-log safety matter more than swapping an endpoint.
- **Shard keys dictate locality and hotspots.** Range, hash, directory, and consistent hashing all involve trade-offs, and virtual buckets do not automatically balance workload.
- **Rebalancing is a protocol**, spanning snapshots, catch-up, handoff, verification, and in-flight request handling—not mere file copying.
- **Cross-shard queries and transactions are harder than single-shard ones.** Global uniqueness, joins, aggregates, 2PC/Sagas/outbox must follow real invariants.
- **Replicas are not backups.** Backups, restores, RPO/RTO, fault-domain placement, and failure drills are mandatory in operations.
- When picking architecture, prioritize **data invariants, user goals, and operational sustainability** before optimizing machine count.

**Self-check question:** A learning platform has 12 TB of progress data, 60,000 reads/s, 6,000 writes/s, a class with one remaining seat, and users across three regions. Which shard key would you choose, how many replicas across which fault domains, how would you route read-after-write queries, how would you prevent duplicate last-seat enrollments, and what steps migrate data onto new nodes? Explicitly specify **SLOs, consistency models, invariants, quorum/failover protocols, RPO/RTO, and capacity assumptions** before naming machine counts.
