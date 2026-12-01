# Synchronous, Asynchronous Replication, and Write Acknowledgment Timing

A Java application sends a request to create an order to a NoSQL database with three replicas. The database returns **success**, yet a few milliseconds later the node that accepted the write crashes. If another replica becomes leader, does the order survive? If the client only receives a **timeout**, can we conclude the order was never created? And if the write has already replicated to two nodes, can a query against the search index or the third replica already see the order?

These questions all revolve around one concrete architectural decision:

> **At what point does the database acknowledge a write (write acknowledgment), and what does that acknowledgment guarantee about storage, replicas, readability, and recovery?**

In the **Replication and Quorums** chapter of **NoSQL Databases**, this lesson analyzes **synchronous replication**, **asynchronous replication**, and hybrid models; distinguishes request-received ACK, log-written ACK, committed ACK, replica ACK, and query-visible ACK; clarifies **quorums, data durability, failover, replica lag, write concern, read consistency, RPO/RTO**, alongside examples for MongoDB, Cassandra, Redis, HBase, DynamoDB, and Java.

Core idea: **"Write succeeded" has no single universal meaning across NoSQL systems.** It must be interpreted by **the specific operation, replica count, logging mechanism, consistency/durability level, geographic scope, and failover protocol**. Never deduce that data has reached every replica, been fsynced, appeared in search indexes, or survived every disaster simply because the client received HTTP 200.

> **Convention:** Diagrams and calculations are illustrative models, not universal statements for every product. Some services completely hide the replication path and publish only an API contract. Option names, default behaviors, and specific guarantees must be verified against the actual engine's version, configuration, and documentation.

## 1. What Problem Does Data Replication Solve?

**Replication** means maintaining multiple copies of data or related logs across different nodes, drives, zones, or regions.

Common goals:

- **Fault tolerance:** one node fails while the system retains enough copies to recover or keep serving.
- **Scaling read throughput:** certain replicas can serve read traffic.
- **Reducing geographic latency:** serving users from a nearby region if the read contract allows.
- **Recovery:** data or logs on replicas support recovery after node loss.
- **Maintenance:** migrating, replacing machines, and upgrading with less disruption.
- **Regional availability:** certain topologies continue operating when a zone/region fails.

Replication does not automatically achieve all of these goals at once. For instance, an **asynchronous** replica aids recovery from some failures, yet can miss the latest writes when the leader dies. A fast read replica may return **stale data**.

### 1.1. Replicas, Leaders, Followers, and Authoritative Copies

In a **single-leader** model:

~~~~text
                Client write
                     |
                     v
                Leader (L)
                /        \
               v          v
          Follower A   Follower B
~~~~

The leader is typically the ingestion/coordination point for writes requiring ordering. Followers receive logs or changes and apply them per protocol.

In **leaderless/quorum-style** systems, clients or coordinators communicate with multiple replicas and count responses per consistency level. There is no fixed single leader by default for every write.

In **multi-leader** systems, multiple locations can accept writes and exchange changes later; ordering, conflicts, and convergence rules must be understood.

**"Synchronous replication" does not necessarily mean "single-leader," and "asynchronous replication" does not necessarily mean "leaderless."** These are two orthogonal design dimensions.

### 1.2. Replication and Sharding Are Two Different Things

- **Replication:** keeping copies of the same dataset or data unit.
- **Sharding/partitioning:** splitting a dataset into parts and assigning nodes to own each part.

A system may have 100 shards, each replicated three times. When saying **RF=3**, clarify whether that means **three copies per shard** or three nodes for the entire cluster. If shard A loses quorum, shard B may still operate; each shard's status need not match the cluster as a whole.

## 2. Write Acknowledgment Timing Has Multiple Milestones

A write operation can pass through a sequence of stages:

~~~~text
T0 Client sends request
T1 Database node receives request
T2 Request is validated and queued/buffered in memory
T3 WAL/commit log is appended
T4 Log or file reaches durable sync per config
T5 Other replicas receive or record corresponding logs
T6 Protocol determines the operation is committed per rules
T7 State is applied to data serving reads
T8 Server sends ACK
T9 Client receives ACK
T10 Other read replicas / indexes become query-visible
~~~~

These are **conceptual milestones**, not a universal ordering across all NoSQL engines. For example, some protocols commit before applying to the state machine, or send an ACK prior to fsync under weak configs. Search indexes may update long after T9.

### 2.1. Things Commonly Labeled "Write Succeeded"

| Acknowledgment Milestone | What May Have Happened | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Request accepted | Node accepted the command | Not necessarily committed or durable |
| In-memory applied | Change exists in RAM | Can be lost on crash if not persisted durably |
| WAL appended | Log entry written to log stream | Append is not necessarily fsync; other replicas may lack it |
| Durable locally | Node reached local durability contract | May not survive whole-node/zone loss without other copies |
| Replicated to one follower | One follower responded per protocol | Did that follower fsync or merely buffer in RAM? |
| Quorum acknowledged | Node count met quorum/consensus condition | Does not mean all replicas applied it or it is searchable |
| Transaction committed | Valid commit decision per protocol | Does not cover external payments/emails/indexes |
| Query-visible | Specific read path already observes the write | Another read replica may still be stale |
| End-to-end business success | Business invariants and required steps confirmed | Must be defined by the application, not DB ACK alone |

**Remember:** Counting ACKs without defining **what the ACK confirms** causes misconceptions about durability. "Two nodes received the write" differs from "two nodes fsynced the log" and may differ from "consensus entry committed."

### 2.2. Database ACK Differs from HTTP Success

~~~~text
Mobile -> API Gateway -> Order Service -> Database
                                           |
                                          ACK
~~~~

The database may return an ACK to Order Service, yet the gateway times out before the service replies to mobile. Or the service may return **202 Accepted** merely for enqueuing an event, even though the database business step has not committed yet.

Therefore, distinguish between:
- **DB write ACK:** per the database contract.
- **Service response:** per the service's business contract.
- **Client observation:** the outcome the client actually received.
- **Downstream visibility:** whether search, cache, or reports see it yet.

Never use HTTP status codes as sole proof of write durability.

## 3. Asynchronous Replication: Commit Source First, Replicas Follow

In common asynchronous replication architectures, the leader can acknowledge writes to the client **without waiting for one or more followers to catch up**.

~~~~mermaid
sequenceDiagram
    participant Client
    participant L as Leader
    participant F as Follower
    Client->>L: WRITE Order O-901
    L->>L: Append/apply according to local contract
    L-->>Client: ACK
    L-->>F: Replication update (later)
    F->>F: Apply replicated update
~~~~

Benefits:
- **Shorter write path:** avoids waiting on distant follower round trips on the critical path.
- **Less blocked by slow followers:** the leader can keep accepting writes per policy.
- **Can suit multi-region replication:** remote regions catch up in the background.
- **Decouples background sync work:** can batch, compress, and pipeline.

Risks:
- **Replication lag:** followers lack the newest writes.
- **Positive RPO on failover:** if the leader dies before writes are safely replicated, ACKed writes may be lost or require recovery.
- **Stale reads:** if clients read followers during lag.
- **Backlog:** followers/streams slower than source write rate fall farther and farther behind.
- **Conflicts if multiple write sources are allowed:** requires clear resolvers and semantics.

### 3.1. Example of Write Loss After ACK

~~~~text
T0 Leader L commits/ACKs O-901 per local policy.
T1 Client receives "Order created".
T2 L has not finished sending O-901 to F1, F2.
T3 L fails permanently, its logs unrecoverable.
T4 F1 is elected new leader and lacks O-901.
~~~~

If the protocol and durability policy allow the leader to acknowledge **before** qualified replicas are protected, O-901 can vanish from the dataset after failover.

**This is a risk of the chosen replication/durability contract, not a claim that every system with async followers always loses data.** Some systems have other mechanisms to protect ACKed writes; verify the actual failover path.

### 3.2. Async Replication Does Not Mean "Unreliable"

For workloads tolerating RPO below a defined bound, async can be a sound choice:
- Search indexes/read models.
- Dashboards that do not require strict real-time freshness.
- Logging data recoverable from another durable event log.
- Multi-region reporting replicas.
- Read replicas in distant regions.

The condition is that you **specify which data may lag or be lost, how replay works, catch-up bounds, and reconciliation mechanisms**.

### 3.3. Propagation Delay Is Not Just Distance

Lag can stem from:
- Slow log generation/emission at the source.
- Network RTT, bandwidth, and packet loss.
- Queue backlogs.
- Follower apply/compaction/index I/O.
- Large transactions or batches.
- Backpressure/throttling.
- Replica restarts, recovery, or snapshot bootstraps.

Do not conclude "two datacenters 50 ms apart always have 50 ms lag." Measure **commit-to-follower-visible latency** and **oldest unreplicated/apply backlog**.

## 4. Synchronous Replication: ACK Depends on Replica Confirmation

In a synchronous design, a write is typically **not acknowledged as successful to the client** until a designated set of replicas or replication protocol meets its published condition.

~~~~mermaid
sequenceDiagram
    participant Client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    Client->>L: WRITE Order O-901
    L->>L: Record write/log
    L->>F1: Replicate
    L->>F2: Replicate
    F1-->>L: Replica acknowledgment
    L-->>Client: ACK when configured condition met
    F2-->>L: Maybe catches up later
~~~~

In the example above, the condition may be leader + follower F1, allowing F2 to lag. **That is synchronous-to-quorum**, not "wait for all replicas."

Potential benefits:
- Reduces risk of losing ACKed writes on single-node failures within the fault model.
- Enables electing a new leader while preserving committed entries, when consensus/quorum protocols are designed properly.
- Clarifies commit points for writes needing strong durability.

Trade-offs:
- **Write latency** can depend on slow followers/networks or quorum thresholds.
- When required nodes are missing, **write availability drops**.
- Must manage membership, leader elections, log recovery, and failover capability.
- Cross-region RTT may sit on the critical path.
- Sync replication does not automatically make external cache/index reads strong.

### 4.1. Waiting for All Replicas Differs from Waiting for a Quorum

Example N=3:
- **All-replica ACK:** may require all 3 nodes to meet the condition.
- **Majority/quorum ACK:** usually requires 2/3 in a majority protocol.
- **One remote copy:** a config guaranteeing the leader and one specific follower, which is not automatically equivalent to majority consensus under complex membership/failover scenarios.

If F2 goes offline:
- All-replica writes may stall or fail.
- Majority writes can keep running with L+F1.
- Async-local writes respond at yet another milestone.

**Never call all of these "sync = all 3 replicas must finish."** Contracts must state exact counts, placement, and acknowledgment levels.

### 4.2. At Which Layer Is a "Replica ACK" Sent?

A follower might ACK:
1. Receiving the message over the network.
2. Writing to a memory buffer.
3. Appending to its WAL.
4. Persisting the log durably per policy.
5. Applying to queryable storage/state.
6. Publishing to indexes/read views.

These levels are **not automatically equivalent**. Counting ACKing nodes does not prove a write survives simultaneous power loss across nodes unless the protocol commits corresponding durability.

### 4.3. Semi-Synchronous or Hybrid Replication

Some systems use hybrid strategies:
- Synchronous with **one copy or a majority within a region**.
- Asynchronous to other regions.
- Synchronous log/commit, asynchronous read-model apply.
- Wait for the "fastest K nodes meeting requirements," while the rest catch up after ACK.
- Apply strong write concern only to critical transactions.

Example:

~~~~text
Client VN
   |
   v
Leader VN
   |\
   | \-- Sync follower VN (durability/availability in region)
   |
   +---- Async replication to EU and US
~~~~

The system may guarantee ACKed writes survive **a single VN node failure** in its fault model, yet still have **non-zero RPO if the entire VN region fails** before EU/US receive all changes.

**Whenever someone says "synchronous replication," always ask how far geographically it is synchronous.**

## 5. Comparison Along the Write Path, Not Good/Bad Labels

| Property | Asynchronous Replication | Synchronous Replication to a Defined Group |
| --- | --- | --- |
| ACK path | May return before followers finish | Usually waits for follower/quorum condition |
| Write latency | Can approach local write path | Usually incurs added coordination/RTT |
| Slow follower | Can grow lag/backlog | Can slow ACKs if in the required group |
| Follower offline | Leader may continue per policy | Writes may block if required group is unmet |
| RPO on leader loss | Risk of losing unprotected ACKed writes | Can be lower or 0 within guaranteed fault model |
| Read at other replica | May be stale | Still may be stale if unapplied or weak read mode |
| Network partition | May accept local writes on multiple sides if allowed | Usually blocks sides lacking quorum/authority |
| Conflict resolution | Critical if multi-writer | Still needed with multi-leader/offline operations |
| Operational cost | Lag monitoring, replay, reconciliation | Leader/quorum, tail latency, membership, recovery |
| Search serving | Can update indexes in background | Does not update external search immediately |
| Durability | Depends on WAL/fsync/replica policy | Also depends on ACK durability level |

**Sync does not mean safe in every scenario; async does not mean guaranteed data loss.** Define *failure type* and *ACK level* before comparing.

## 6. WAL, fsync, and "On Disk"

To understand acknowledgment timing, separate replication from local durability.

A write path in many storage engines:

~~~~text
Write request
  -> WAL/commit log append
  -> In-memory state / memtable
  -> ACK according to durability and replication policy
  -> Flush/checkpoint to persistent data files
  -> Compaction/cleanup later
~~~~

**WAL (write-ahead log)** supports recovering updates not yet flushed to main data files. Even within the WAL, multiple milestones exist:
- Bytes written by the application into a buffer.
- Bytes handed to the OS kernel.
- Bytes flushed/fsynced per policy.
- Storage infrastructure confirming the persistence level it genuinely supports.

### 6.1. Buffered Write Differs from Durable Write

A node accepting updates in RAM can:
- Return ACKs very quickly.
- Lose data if the process/machine loses power before durable logging.

A node syncing logs before ACK can:
- Increase write latency.
- Improve crash recovery within the limits of the storage device and mechanism.

Yet **fsyncing one node** does not save data if its disk/node/zone fails permanently. Evaluate replication and backups accordingly.

### 6.2. Replication Differs from Backups

Three replicas do not replace backups:
- A mistaken DELETE can replicate to all three.
- Application bugs can write corrupt data across every replica.
- Malicious writes/ransomware can hit multiple copies simultaneously.
- Replication offers no history to roll back before a logic bug.
- Multi-region setups can still suffer common-mode failures.

Backups/snapshots, restore drills, PITR where available, retention, and backup security form the **logic/operational recovery layer**, while replication mainly supports **online availability and copy fault tolerance**.

### 6.3. WAL Retention Also Depends on Replicas and CDC

If a follower stays offline or a change-stream consumer lags, the leader may have to retain logs until caught up — or enforce max retention and force the follower to re-bootstrap.

Log backlogs can increase:
- Disk usage.
- Post-incident network replay.
- Recovery time.
- Risk of losing CDC resume capability if cursors expire.

**A successful ACK today does not guarantee every downstream consumer can catch up forever if log retention is exceeded.**

## 7. Quorum: How Many Copies Must Acknowledge?

For a group of **N** replicas, we commonly define:
- **W:** number of replicas required to acknowledge a write.
- **R:** number of replicas participating in a read.

In a simple quorum model, if:

\[
R+W>N
\]

then the two sets share at least one replica in common, **when chosen from the same stable set of N**.

Example N=3, R=2, W=2:

\[
2+2>3
\]

This supports building read mechanisms that see fresh data if the protocol selects versions/commits properly.

### 7.1. Why Intersection Alone Does Not Prove Linearizability

A shared replica might:
- Have received the update but not yet marked it committed.
- Not yet have applied the right version for reads.
- Return stale data because the read algorithm lacks proper version selection.
- Belong to a different membership set after reconfiguration.
- Have accepted a hinted/sloppy write on behalf of a home replica.
- Hold concurrent writes without an agreed order.

For **linearizability**, you need proper protocols for **write identity, versions/terms/ballots, logs/leaders, commits, read semantics, and membership**. The condition R+W>N is set-intersection intuition, not a complete proof.

### 7.2. Majority Replication

In a majority protocol with N=3:
- Majority = 2.
- When one node dies, the two remaining nodes **can** still reach majority if connected.
- On a 2-vs-1 partition, the side with 1 cannot reach majority.

With N=5:
- Majority = 3.
- Can lose two voting members and still reach 3 if remaining nodes connect.
- Losing three voting members loses majority.

These examples assume **stable membership and a majority-decision protocol**. Do not infer voter/ACK requirements solely from data-replica counts if the system uses special nodes, witnesses, or placement rules.

### 7.3. Calculating Conditional Fault Tolerance

In ideal majority replication:

\[
f = \left\lfloor\frac{N-1}{2}\right\rfloor
\]

is the number of voters that can fail while retaining majority, **assuming surviving voters stay connected and serve requests properly**.

- N=3 → f=1.
- N=5 → f=2.
- N=7 → f=3.

This is not a guarantee that **every request succeeds while f nodes are down**: leader elections, routing, storage latency, node placement, and transaction configs can still delay or time out requests.

### 7.4. Local Quorum and Cross-Region Quorum Differ

Suppose a cluster has 3 replicas per region across three regions:
- **LOCAL_QUORUM:** requires sufficient replicas within the protocol-defined datacenter/locality.
- **Global quorum:** requires a wider scope per config.
- **Cross-region consensus:** can put inter-region RTT onto the commit path.

Exact consistency-level names vary by engine. Never assume every label containing **QUORUM** denotes the same replica set or guarantee.

### 7.5. Does N=3, W=1 Mean "Guaranteed Data Loss"?

No. W=1 indicates an acknowledgment threshold in that model, **not a 100% probability of losing data**. If the leader stays healthy and background replication is fast, data replicates fully. However, if a failure strikes right before another safe copy is made, a loss window exists.

Say precisely: **W=1 in certain configs creates a window where ACKed data is not yet replicated enough to meet the target fault tolerance.**

## 8. Leader ACK, Majority Commit, and Read Visibility Timing

Distinguish three states:
1. A follower **received the entry**.
2. The entry is **committed** per consensus/protocol.
3. The follower **applied** the entry to its state machine/read view.

In a log-replicated state machine group, this can happen:

~~~~text
Leader L:    log entry 42 committed and applied
Follower F1: log entry 42 stored, not yet applied
Follower F2: currently at entry 41
~~~~

The leader may ACK once the commit condition is met, yet:
- F1 may take extra time to apply.
- F2 is still behind.
- Search indexes consuming CDC have not received the event yet.

A read hitting F2 without an appropriately strong read protocol can still see entry 41.

### 8.1. "Write Acknowledged" Does Not Mean "Readable on Every Replica"

If a product allows secondary or local replica read preferences, clarify:
- Are stale reads permitted?
- Is there a mechanism for **read-your-writes**?
- Is there a session/causal token or commit index requirement?
- Are reads routed to the leader/quorum per protocol?
- Does a secondary holding an unapplied log count as sufficiently fresh?

**Quorum ACK and query visibility on another replica are two independent milestones.**

### 8.2. One Way to Preserve Read-Your-Writes

After a write is ACKed with version/commit index 42, the client can send:

~~~~text
READ key K
requireMinVersion = 42
~~~~

A system supporting valid session tokens can:
- Read only from replicas that have applied at least 42.
- Wait for the replica to catch up.
- Route to the leader/fresh replica.
- Return temporarily unavailable if unmet.

This token is an architectural pattern, not a universal NoSQL API. Never compare an unrelated timestamp from one cluster with a commit index from another.

### 8.3. External Indexes Have Their Own Freshness

~~~~text
Source committed v42
    -> Outbox/CDC
    -> Broker
    -> Indexer
    -> Search refresh
    -> Query searchable v42
~~~~

A source ACK does not guarantee the index is query-visible. An asynchronous search index needs a **freshness SLO**, measuring commit-to-searchable lag, retries, and reconciliation; decisions like checkout must never blindly rely on prices/stock in search.

## 9. Reading After Writing: Four Cases with Different Outcomes

Suppose a user just updated product P-42's price from 1,500,000 to 1,390,000.

| Subsequent Read Path | Might See Old Price? | Notes |
| --- | --- | --- |
| Authoritative read with appropriate read-after-write mode | No, if write committed and contract holds | Verify write/read concern, leader/transaction/session |
| Lagging async secondary read | Yes | Replica lag |
| Background GSI/search index read | Yes | Index update + refresh lag |
| TTL cache read | Yes | Cache invalidation/TTL is decoupled from commit |

### 9.1. Latest Read Differs from Durability Guarantee

A cache might receive P-42 v18 very early while the source write lacked sufficient durability. If the source loses the write in a crash under a weak config, the cache could temporarily show state that disappears from the source after failover.

Conversely, the source may be durable while search is still stale.

Thus two questions:
- **How durable is it?**
- **On which read paths is it visible?**

must be answered separately.

### 9.2. Monotonic Reads Across Multiple Replicas

A session reads v18 from replica A, then the next request hits replica B holding only v17:

~~~~text
Read A -> v18
Read B -> v17
~~~~

If an API promises **monotonic reads**, it must use context/routing to prevent moving backward. Not every eventual read mode promises this.

Verify read consistency **per session**, not just write ACK levels.

## 10. When the Leader Fails: Timelines to Distinguish

### 10.1. Crash Before Write Is Received

~~~~text
T0 Client send WRITE.
T1 Packet never reaches leader.
T2 Network timeout.
~~~~

No write executed on that leader. Yet the client can only be sure with proper evidence; a generic timeout does not prove whether the packet arrived.

### 10.2. Write Only in RAM, Not Yet Durable

~~~~text
T0 Leader receives WRITE.
T1 Updates memory.
T2 Not yet WAL/fsynced as required.
T3 Node crashes.
~~~~

Under a config allowing early ACKs, the update can be lost. If not yet ACKed, a client timeout matches an unresolved state.

### 10.3. Locally Durable, Not Yet Replicated

~~~~text
T0 Leader fsyncs local WAL.
T1 ACKs client per local policy.
T2 Leader loses entire disk/node.
T3 Other replicas have not received the write.
~~~~

Local durability does not mean surviving permanent node loss; without recovery from local disk/backups, the write can be lost.

### 10.4. Replicated to One Follower, Commit Condition Unmet

~~~~text
T0 L sends entry 42 to F1.
T1 F1 ACKs receipt/storage.
T2 Protocol commit rule not yet satisfied.
T3 L crashes.
~~~~

The entry on F1 is **not necessarily committed**. A new leader may overwrite uncommitted history per protocol; never rely on "F1 once saw the entry" to claim the client write committed.

### 10.5. Majority-Committed Then ACK Lost

~~~~text
T0 Majority meets commit condition for OP-101.
T1 Leader sends ACK.
T2 Network drops ACK.
T3 Client times out.
T4 Client retries OP-101.
~~~~

In a sound consensus system under its fault model, committed entries are preserved per contract. Yet the client **cannot tell from a timeout**. Retries must reuse **the same logical operation ID/transaction identity**, never invent a new intent.

### 10.6. ACK Succeeded, Follower Read Still Stale

~~~~text
T0 Majority commits v18.
T1 Client receives ACK.
T2 Client reads secondary that has not applied v18.
T3 Secondary returns v17 per eventual mode.
~~~~

This can be **valid behavior for an eventual secondary read**, though it violates any endpoint promising stronger guarantees while returning v17.

### 10.7. Partition and Split-Brain

If two sides split and each accepts conflicting writes:
- The protocol must protect a single leader/commit authority or adopt explicit conflict semantics.
- An old leader lacking quorum must be prevented from acknowledging invalid writes per contract.
- **Terms/epochs/fencing tokens** can stop an old writer from mutating state after leadership changes.

**Replica count alone does not stop split-brain.** You need leader election/consensus and partition rules.

## 11. Lost ACK: Write Outcome Is UNKNOWN, Not Auto-Rolled Back

A critical scenario with NoSQL and Java:

~~~~mermaid
sequenceDiagram
    participant App as Java service
    participant DB as NoSQL cluster
    App->>DB: Reserve stock, operationId=OP-101
    DB->>DB: Commit according to write concern
    DB--xApp: Write ACK lost
    App-->>App: Timeout = UNKNOWN outcome
~~~~

From the client's perspective, a timeout could mean:
- The request never arrived.
- The server rejected it.
- The server is still processing it.
- The server committed it and the ACK was lost.

Never treat a timeout as proof of **"no side effect."**

### 11.1. Atomic Increments Can Still Duplicate on Retry

~~~~text
Stock=10.

Attempt 1: DECREMENT 1, committed -> stock=9
ACK lost.

Attempt 2: DECREMENT 1 with a new operationId
-> stock=8

One purchase intent, decremented twice.
~~~~

Each decrement may be atomic, yet **not idempotent**.

### 11.2. OperationId and Deduplication Guard

Every business intent must carry a stable ID:

~~~~json
{
  "operationId": "OP-101",
  "customerId": "C-42",
  "sku": "BOOK-42",
  "quantity": 1,
  "requestFingerprint": "sha256:..."
}
~~~~

A solid design when storage supports transactions:

~~~~text
BEGIN TRANSACTION
  IF OP-101 already COMMITTED:
      return prior result

  IF stock >= 1:
      stock := stock - 1
      create reservation RES-901
      save OperationResult OP-101 -> RES-901
      save OutboxEvent ReservationCreated
  ELSE:
      save operation rejection under appropriate contract
COMMIT
~~~~

If the ACK is lost, retrying with **the same OP-101** looks up and returns the committed result. Concurrent requests with the same OP-101 must face a **unique/conditional guard**, not merely a pre-insert GET check.

### 11.3. Transaction Retry Differs from Commit Retry

In some databases/drivers:
- Errors marked retriable inside a transaction may allow retrying the full transaction per contract.
- **Unknown commit result** errors may require retrying **the commit for the exact transaction identity**.
- Retrying a full body containing external side effects can double-charge or send duplicate emails.

Never assume a `SocketTimeoutException` has identical semantics across all SDKs. Follow the specific driver's guidance and use application idempotency for critical flows.

### 11.4. A Read Missing the Record Does Not Prove Uncommitted

If a client times out and queries an **eventual** replica/GSI/search index, not seeing OP-101 does not prove the command never committed.

Even a strong read from the source missing the record **at time t1** does not prove the first request will not commit at **t2 > t1** if it is still in-flight without a duplicate-effect guard.

**Safer pattern:** retry with **the same operationId** under a unique/conditional guard and maintain durable result lookup.

## 12. Calculating Acknowledgment Time: Local, Quorum, and Cross-Region

Suppose a write involves:
- 2 ms local validation/serialization.
- 3 ms local append/apply.
- 2 ms local log sync.
- 4 ms intra-zone node round trip.
- 70 ms round trip to another region.
- 2 ms protocol/commit bookkeeping.

If the commit path must wait for one follower in the same zone:

\[
T_{\text{ACK}} \approx
T_{\text{local}} + T_{\text{local-replication}} + T_{\text{coordination}}
\]

An illustrative estimate:

\[
T_{\text{ACK}}\approx(2+3+2)+4+2=13\text{ ms}
\]

If commit must wait for a round trip from a remote region:

\[
T_{\text{ACK}}\approx7+70+2=79\text{ ms}
\]

**This is a highly simplified model**, not an exact formula for every protocol: steps can run in parallel, followers may fsync slowly, protocols may take multiple round trips, requests queue, quorums wait on the k-th fastest node, and tail latency does not equal the sum of averages.

### 12.1. Majority Latency Depends on Order Statistics

With 3 replicas (leader + F1 + F2), only leader and one follower need to ACK:
- F1 responds in 4 ms.
- F2 responds in 90 ms.

Quorum can finish with F1 without always waiting 90 ms, if the protocol permits.

Yet if F1 fails and F2 is distant, p99 spikes. When placing replicas, examine **voter placement, network RTT, and failover**, not just average node counts.

### 12.2. Multiple RTTs May Still Be Required

A consensus/transaction protocol may require:
- Leader election and term synchronization.
- Log appends.
- Commit index propagation.
- Read barriers.
- Cross-shard transaction prepare/commit.

Thus **synchronous replication latency is not always exactly one RTT**. Benchmark products on real configurations.

### 12.3. Pipelining and Batching

Pipelining/batching entries can lower per-write overhead and boost throughput. However:
- Large batches increase latency for writes waiting on the batch.
- Crashes/retries must handle operation identities properly.
- Batches arriving at followers may take time to apply.
- Never equate "batch sent" with "every operation in the batch committed."

## 13. RPO and RTO: Interpreting from ACK Timing

**RPO (Recovery Point Objective)** is the business-acceptable data loss limit by time/volume after a target incident.

**RTO (Recovery Time Objective)** is the target time to restore service.

A sync-to-quorum write policy protects ACKed writes against losing some nodes; it does not automatically yield RPO=0 **against all disasters**, such as losing an entire region holding the quorum while other regions only receive async replication.

### 13.1. RPO by Incident Type

| Scenario | What to Evaluate | Risk |
| --- | --- | --- |
| Process lost, disk intact | Node WAL/fsync/recovery | Loss of undurable in-memory writes |
| Permanent single-node loss | Replica ACK/placement | Loss of writes present only on that node |
| Zone loss | Which zones hold replicas | Sync within one zone may be insufficient |
| Region loss | Cross-region sync or async | Async lag can create positive RPO |
| Mass accidental DELETE | Backups/PITR/audit | Replication spreads errors fast, does not fix them |
| Payment double-charge logic bug | Idempotency/ledger/reconciliation | RPO is not the only metric |
| Search index lost | Rebuild from source/outbox | Takes time, though source may remain safe |

Saying "RF=3 so RPO=0" lacks context. Three copies in **one region, one power feed, or shared storage** carry very different risk from three copies spread across proper failure domains.

### 13.2. Estimating Potentially Unreplicated Data

Suppose:
- Ingest rate: 20,000 events/s.
- Payload: 1 KiB/event.
- Cross-region replica lags by 5 seconds at incident time.

Rough estimate of unpropagated events:

\[
20.000\times5=100.000\text{ events}
\]

Payload:

\[
100.000\times1.024=102.400.000\text{ bytes}
\approx97,66\text{ MiB}
\]

If the source region is lost leaving only the remote replica, **there may be a risk window** around 100,000 events, depending on actual lag and ACK boundaries. This is not a guaranteed loss figure: some events may not have been ACKed, some may exist elsewhere, or producers/durable logs may replay them.

### 13.3. p99 Lag Is Not a Hard RPO Guarantee

If monitoring reports **p99 replication lag under 2 seconds**:
- 1% of cases still exceed that threshold.
- An outage can grow lag unboundedly without caps.
- Timestamps may measure `eventTime` rather than source commit.
- Metrics for dropped/stuck messages may be missing.

To set an RPO target, evaluate the **worst credible failure**, replay/backfill capabilities, and durably confirmed checkpoints.

### 13.4. RTO Depends on Recovery, Not Just Replication

A replica holding complete data yet needing to:
- Replay hours of logs.
- Rebuild indexes.
- Wait for leader election.
- Validate consistency/repair.
- Warm caches.

still suffers long RTO.

Test **end-to-end failover under load**, not just counting living replicas.

## 14. Async Replication Lag, Backlog, and Catch-Up Capacity

A follower receives updates at 8,000 events/s, yet can apply only 6,000 events/s:

\[
R_{\text{backlog}} = R_{\text{produced}} - R_{\text{applied}}
\]

\[
R_{\text{backlog}}=8.000-6.000=2.000\text{ events/s}
\]

After 10 minutes:

\[
B=2.000\times600=1.200.000\text{ events}
\]

Suppose the source stays at 8,000 events/s while the follower is scaled up to 12,000 events/s:

\[
R_{\text{net-drain}}=12.000-8.000=4.000\text{ events/s}
\]

Ideal time to drain the backlog:

\[
T_{\text{catch-up}}=\frac{1.200.000}{4.000}=300\text{ seconds}=5\text{ minutes}
\]

This excludes retries, compaction, network stalls, transaction apply overhead, and other incidents.

### 14.1. An Online Replica Is Not Necessarily Caught Up

A follower with a healthy TCP connection may still be:
- Slow to apply.
- Replaying its WAL.
- Lagging after a snapshot bootstrap.
- Throttled.
- Missing log segments needing repair.

Measure **source commit index/offset**, **replica received index**, **replica applied index**, **oldest pending age**, and **query-visible version** where the engine exposes them.

### 14.2. Long-Term Backlog Growth Is a Capacity Problem

If average apply throughput stays **below source write rate** in steady state, lag grows continuously. Raising log retention only postpones running out of disk; it never fixes the bottleneck.

Options:
- Scale follower CPU/I/O/network.
- Fix hot shards or index apply bottlenecks.
- Increase parallelism per key/partition where ordering permits.
- Batch/compress appropriately.
- Balance maintenance/compaction load.
- Optimize payloads and snapshot bootstraps.
- Rate-limit sources or apply admission control where backpressure contracts exist.

**Never silently drop events to shrink lag** if the pipeline requires completeness without reconciliation.

### 14.3. Async Pipelines Can Lose Resume Capability

A source retains changelogs for only 24 hours. If a follower/indexer stays offline for 30 hours, its checkpoint may expire.

When that happens:
- Do not assume resuming from the old offset will always succeed.
- You may need to **re-snapshot/backfill** and then catch up.
- Protect incoming updates during the rebuild.
- Check deletes, tombstones, and versions to avoid resurrecting stale data.

## 15. Combining a Sync Source with Async Read Models

A practical architecture often uses both:

~~~~mermaid
flowchart TD
    API["Order API"] --> DB[("Authoritative Order DB")]
    DB --> REPL["Synchronous / quorum replicas"]
    DB --> OUT[("Transactional outbox")]
    OUT --> BUS["CDC / event bus"]
    BUS --> IDX[("Search index")]
    BUS --> ANALYTICS[("Analytics projection")]
    BUS --> NOTIFY["Notification worker"]
~~~~

Creating an order:
1. The API checks conditions and commits **Order + OperationResult + Outbox** within supported transaction scope.
2. The database ACKs once the chosen write concern is met.
3. A relay publishes outbox events.
4. Search/analytics/notifications update asynchronously.

At step 2, **the order is confirmed at the source per contract**, yet **search and email are not finished**. Downstream steps need:
- Event IDs/versions.
- Retries and idempotency.
- Lag monitoring.
- Dead-letter handling and replay.
- Reconciliation.

### 15.1. Non-Atomic Dual Writes

Flow:

~~~~text
1. Write Order DB -> ACK.
2. Update Search Index -> timeout.
3. API crashes.
~~~~

The source has the order while search misses it. Without a durable outbox/CDC, the change may **never reach the index**.

A **transactional outbox** records the publish intent inside the source transaction; since relays can publish duplicates, consumers must be idempotent.

### 15.2. Do Not Make Checkout Wait for Search Indexes

A payment/checkout API typically needs:
- Authoritative prices/inventory and atomicity boundaries.
- Operation IDs preventing double charges.
- Appropriate durability guarantees.

It generally **does not need** to wait for search indexes to become searchable before confirming success. Forcing checkout to wait on every downstream system ties checkout p99 to the slowest subsystem without strengthening payment invariants.

### 15.3. Two Types of ACKs in Event-Driven Systems

A service may return:
- **202 ENQUEUED:** the event is durably accepted into a log/queue per policy.
- **201 COMMITTED:** the business record is confirmed per authority policy.

Both ACK types are valid for **two different API contracts**. Never swap labels to cut latency and tell users an order is finalized when only the intent was queued.

## 16. MongoDB: Write Concern, Replication, and Read Concern

In MongoDB, distinguish:
- **Write concern:** requested write acknowledgment level from the database, including member count per config.
- **Journaling:** requirements around writing to the journal per options/version.
- **Read concern:** isolation/commit guarantee of read state.
- **Read preference:** choosing primary vs. secondaries.
- **Transactions/sessions:** adding extra boundaries and semantics.

A MongoDB Java driver example:

~~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class OrderWrites {
    private final MongoCollection<Document> orders;

    public OrderWrites(MongoCollection<Document> source) {
        this.orders = source.withWriteConcern(
                WriteConcern.MAJORITY
                        .withJournal(true)
                        .withWTimeout(5, TimeUnit.SECONDS)
        );
    }

    public void insertOrder(String id, String operationId) {
        orders.insertOne(new Document("_id", id)
                .append("operationId", operationId)
                .append("status", "PENDING"));
    }
}
~~~~

This is an intentional configuration example, not a default recommendation for every workload. In practice, check driver/replica set versions, WriteConcern error handling, transaction scope, and ID collisions.

### 16.1. w:"majority" Does Not Mean All Secondaries Can Read It Yet

A write ACKed with majority write concern may still not have been received/applied by **another secondary**. Queries with weak secondary read preferences can still return stale results.

For read-your-writes/causal sessions/stronger reads, configure appropriate read concern, sessions, and read paths. **Setting W=majority alone does not make every `find()` across the cluster linearizable.**

### 16.2. Write Timeout Is Not Proof of Rollback

If a write concern times out, the request may already have applied on the primary or some members without reaching the requested confirmation within the deadline. Distinguish between:
- Explicit validation or duplicate-key errors.
- Write concern errors.
- Network timeouts.
- Unknown transaction commit results.

Never treat every timeout as **"insert definitely does not exist."** Use **operationId/unique keys** and look up/retry per contract.

### 16.3. Journaling and Majority Have Version/Config Nuances

The relationship between majority write concern, journal commits, and replica set parameters depends on MongoDB version and configuration. To claim "majority ACKs survive power loss," verify your active journaling and storage contract.

**Never use a single code snippet to claim every MongoDB deployment achieves RPO=0 under every incident.**

### 16.4. Change Streams Do Not Make External Indexes Immediately Consistent

MongoDB Change Streams or outboxes carry commit notifications to consumers, yet indexers must still process and refresh search. Source majority ACKs do not prove Elasticsearch/OpenSearch is already searchable.

## 17. Cassandra: Consistency Levels and Replica Acknowledgments

Cassandra uses distributed replication and provides per-read/write **consistency levels**.

Examples (general intuition, depending on replication strategy and datacenter layout):

| Consistency Level | Write ACK Intuition | Trade-off |
| --- | --- | --- |
| **ONE** | Valid response from one replica per protocol | Good conditional latency/availability; lacks quorum protection |
| **TWO/THREE** | Requires corresponding replica count | Needs more responses |
| **QUORUM** | Requires quorum across the defined scope | Can reduce write availability when replicas are missing |
| **LOCAL_QUORUM** | Quorum within the local datacenter/locality | Fits certain multi-DC topologies |
| **EACH_QUORUM** | For writes requiring quorum in each configured DC | Cross-DC availability/latency trade-offs |
| **ALL** | Requires all involved replicas | One unavailable replica can fail/time out writes |

Read/write levels and serial consistency levels for **LWT** carry distinct semantics; never lump them all together.

### 17.1. Cassandra's Write Path Differs from Single-Leader Consensus

A Cassandra replica writes to its commit log and memtable per engine protocol; not every regular write runs Raft/Paxos consensus. **QUORUM on regular reads/writes differs from lightweight transactions using Paxos/LWT.**

Therefore, never say:
> "Picking QUORUM means all multi-partition operations are automatically serializable."

Consistency levels and LWT/transaction atomicity/isolation are separate dimensions.

### 17.2. Hinted Handoff and Read Repair Do Not Change Chosen ACK Meaning

A coordinator may use **hints** or repair to help lagging replicas catch up within configured limits. However, hints:
- Do not replace replica ACKs required by the consistency level.
- Do not guarantee every stale read is fixed immediately.
- Do not guarantee uncommitted data survives forever if nodes die.
- Do not replace scheduled anti-entropy repair.

**Hints/repair are convergence and recovery mechanisms**, not an independent promise that every `ONE` operation has `QUORUM`-grade durability.

### 17.3. LOCAL_QUORUM and Cross-Region RPO

An application writing successfully in the local datacenter at LOCAL_QUORUM may not yet have copies in another region at ACK time. If an entire region fails before remote replicas catch up, evaluate RPO from that topology's replication contract, not the name LOCAL_QUORUM alone.

### 17.4. LWT and Unknown Outcomes

When using CAS/LWT to reserve a room/slot, the coordinator can time out after the protocol already decided the operation. Clients must not blindly retry with a new ID assuming no write occurred.

Store **operationId/bookingId inside the protected record itself**, or an appropriate ledger, to reconcile outcomes.

## 18. Redis: Replication ACK Does Not Automatically Mean fsync

Redis typically executes atomic commands on an instance with configurable replication and persistence. When a client sends:

~~~~redis
INCRBY views:post-42 1
~~~~

The command ACK reflects execution on the primary, not that the replica destined to become primary after failover has already received it.

Some Redis APIs can **wait for replicas to acknowledge receiving writes**, e.g. **WAIT**:

~~~~redis
INCRBY views:post-42 1
WAIT 1 1000
~~~~

General meaning: wait up to a timeout for a number of replicas to ACK replication. However:

- **WAIT does not turn Redis into a strong consensus system or linearizable transactions across failovers.**
- A replica replication ACK does not equal AOF fsync on every replica.
- `WAIT` returns how many replicas responded, which may be fewer than requested; the app must handle it rather than assuming success.
- If the connection drops after `INCRBY` before the client sees the response, retrying can still **double-count**.

Some versions offer mechanisms related to **AOF persistence acknowledgment**. Exact commands/capabilities depend on version; never assume every Redis deployment provides transactional-database durability.

### 18.1. Non-Idempotent Counter Example

~~~~text
INCRBY +1 executes on primary.
Client times out before seeing response.
Client resends +1.
Counter may increment twice.
~~~~

For exact workloads, use operation IDs/ledgers or guarded atomic scripts, and evaluate whether Redis truly meets business durability/recovery requirements.

### 18.2. Caches Differ from Authoritative Sources

A Redis cache may keep serving during a network split while an inventory authority elsewhere temporarily lacks quorum. Never use **cached stock counts** to approve sales when the authoritative path is unavailable.

## 19. HBase: Distinguishing WAL, RegionServer, and Replication

HBase models storage via regions, RegionServers, MemStores, HFiles, and a **WAL** for recovery. A `Put` ACK path must be evaluated alongside:
- Operation durability settings.
- WAL state and sync policy.
- Which RegionServer owns the region.
- Replay mechanics when a RegionServer crashes.
- HDFS/storage replication.
- Asynchronous cross-cluster replication if configured.

### 19.1. Storage Replication and Cross-Cluster Replication Differ

A `Put` may be served by a RegionServer backed by intra-cluster HDFS/WAL replication. Copies in **another cluster** sync via a separate pipeline with their own lag and RPO.

Never say:
> "HBase has multiple HDFS replicas, so clusters in other regions can already read the Put immediately."

### 19.2. Log Sync vs. Query Visibility

Even once the WAL reaches configured durability, external search/read models still process updates afterward. Furthermore, region moves/recovery can impact latency without causing logical "double writes."

Monitor API durability, WAL metrics, region transitions, HDFS health, and replication lag rather than only client `Put` successes.

## 20. DynamoDB: Tables, Indexes, and Multi-Region Have Distinct Contracts

DynamoDB is a managed NoSQL service; physical replica write mechanics are not controlled by the application like a self-hosted cluster.

Separate these pieces:
- **Table write success** per API contract.
- **Read consistency** on tables/LSIs where supported.
- **Global Secondary Indexes (GSIs)** update asynchronously with eventual-read semantics.
- **Global tables/multi-region options** have specific consistency/replication models depending on features and config.
- **TransactWriteItems/conditional writes** carry distinct atomicity and idempotency contracts.

### 20.1. Lagging GSI Reads Do Not Prove Table Write Failure

~~~~text
T0 PutItem Products P-42 -> success
T1 Query GSI CategoryPrice -> P-42 not yet present
T2 GSI catches up -> P-42 appears
~~~~

This can simply be **index lag**. Never use a missing GSI entry to retry a `Put` as a brand-new intent.

### 20.2. Global Tables Require Reading the Exact Enabled Mode

Never claim all global table configurations share one multi-region consistency model. The service has options/features that depend on version and setup; document **which write path holds authority, which regions accept writes, conflict resolution rules, and read contracts**.

For money transfers or global inventory holds, reading a marketing blurb about "global replication" is not enough; evaluate blocking conditions, cross-region latency, and concrete invariants.

### 20.3. Conditional Writes Alone Do Not Solve Retries After ACK Loss

An `UpdateItem` checking `available >= qty` prevents negative stock, yet a client timing out and resending **the same decrement** can deduct stock a second time if enough remains.

You need an `operationId`/ledger and, when necessary, a transaction spanning business records within service limits. A transaction API's `ClientRequestToken` has its own idempotency window and conditions; it does not replace long-lived business IDs when needed.

## 21. Commit Paths in Java: Separating Server Outcomes from Observed Outcomes

A Java API can model three primary states:

~~~~java
public enum WriteOutcome {
    COMMITTED,
    REJECTED,
    UNKNOWN
}

public record WriteResult(
        String operationId,
        WriteOutcome outcome,
        String resourceId,
        String reason
) {}
~~~~

The goal is **never converting a `TimeoutException` into `REJECTED`** without proof of rollback.

### 21.1. A Meaningful Repository Contract

~~~~java
public interface OrderRepository {
    WriteResult createIdempotently(
            String operationId,
            String requestFingerprint,
            OrderCommand command
    );

    WriteResult findOperationResult(
            String operationId
    );
}
~~~~

This is an architectural interface; **`OrderCommand`** is application-defined. Implementations must:
- Use the authoritative data source.
- Write the order and ledger within appropriate atomicity boundaries.
- Enforce a unique/conditional guard on `operationId`.
- Select a write concern matching accepted risk.
- Never treat an eventual read missing the record as proof of non-commit.
- Provide a reconciliation path when outcome is `UNKNOWN`.

### 21.2. Service Layer Example

~~~~java
public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public WriteResult placeOrder(
            String operationId,
            String fingerprint,
            OrderCommand command
    ) {
        try {
            return repository.createIdempotently(
                    operationId, fingerprint, command);
        } catch (TransportTimeoutException ex) {
            return new WriteResult(
                    operationId,
                    WriteOutcome.UNKNOWN,
                    null,
                    "Result not observed; reconcile by operationId");
        }
    }
}
~~~~

The **`OrderCommand`** and **`TransportTimeoutException`** types are application examples; this snippet does not compile standalone until they are defined. The key is that a network error must never automatically signal a business failure.

### 21.3. Client Generates operationId Before Sending Requests

~~~~text
Client:
  opId = stable identifier of this business intent
  persist opId locally
  send createOrder(opId)

If timeout:
  query status of opId
  retry same opId under idempotency guard
  stop only after bounded retry budget
  keep UNKNOWN/PENDING when unresolved
~~~~

Never generate a new ID on each HTTP retry, or the server may treat it as a brand-new order request.

### 21.4. Do Not Just Enable SDK Retries and Call It Done

Retries can happen at:
- HTTP client.
- API gateway.
- Service code.
- Database SDK.
- Message broker.
- Scheduled workers.

All layers must share **the logical operation identity** or enforce scoped idempotency. Exponential backoff reduces load, yet does not stop double decrements when the first ACK is lost.

## 22. Synchronous Writes Do Not Replace Multi-Document Transactions

Suppose an order requires:
- Decrementing inventory.
- Creating an Order.
- Writing an OperationResult.
- Writing an OutboxEvent.

Even when **each write replicates synchronously to a majority**, four separate writes can **partially commit** if the service crashes mid-flight.

~~~~text
1. Inventory decrement -> majority ACK.
2. Insert order -> timeout/crash.
3. Ledger not written.
4. Outbox not written.
~~~~

Replication concerns **copying executed writes**, not bundling four writes into one atomic transaction.

If the engine supports sufficiently scoped transactions:

~~~~text
BEGIN
  Conditional inventory reserve
  Insert Order
  Insert OperationResult
  Insert OutboxEvent
COMMIT
~~~~

Simultaneously evaluate:
- Transaction atomicity.
- Isolation against concurrent overselling.
- Commit durability/replication.
- Unknown commit results.
- Post-commit read-your-writes.
- External payment/email side effects.

**Never use strong write concerns to compensate for missing transactions**, nor use transactions to assume data has replicated to every region.

## 23. Impact on p99, Throughput, and Headroom

### 23.1. Sync Paths Add Latency Dependencies

If a write ACK waits on a follower:
- Slow follower disk I/O can spike p99.
- Network bursts increase queuing.
- Quorum membership shifts change which replicas are awaited.
- Follower compaction/GC can raise apply/sync latency.

Async paths decouple followers from the critical path, yet:
- Queues/logs accumulate.
- Replica read freshness drops.
- Recovery RTO can lengthen.
- RPO for target incidents can worsen.

**Trading ACK latency for replication lag and recovery risk is a trade-off to measure**, not a simplistic formula like "sync takes exactly 2x longer."

### 23.2. Cross-Region Network Bandwidth

Suppose source payload ingest is **50 MiB/s** and full copies must be sent to two other regions:

~~~~text
Source payload throughput: 50 MiB/s
Replication copy to EU:    ~50 MiB/s
Replication copy to US:    ~50 MiB/s
Aggregate outbound data:  ~100 MiB/s
~~~~

That is illustrative payload only, excluding compression, logs, protocol overhead, retries, and engine distribution mechanics.

If steady network bandwidth sustains only **70 MiB/s**, queues will grow without compression/batching/scaling while the source keeps pushing 100 MiB/s outbound. Evaluate averages alongside bursts, QoS, and network faults.

### 23.3. Replication Lag Does Not Equal Consumer Apply Lag

Milestones:

~~~~text
source committed
  -> event emitted
  -> follower received
  -> follower durable/appended
  -> follower applied
  -> follower query-visible
~~~~

If a metric only tracks **network replication lag** while the apply queue is backed up, users still read stale data. Measure the milestone matching your read path.

### 23.4. Log and Snapshot Capacity

Slow followers can force the source to retain extra logs. When bootstrapping a new replica, transferring a large snapshot and replaying logs causes:
- Higher disk read bandwidth.
- Network contention against foreground requests.
- Higher compression/decompression CPU.
- Longer time to restore quorum after node replacement.
- Reduced headroom for compaction/logs/snapshots.

A sound design evaluates **steady state and recovery bursts**, not just a healthy-cluster benchmark.

## 24. Dashboards That Properly Observe ACKs and Replication

A dashboard should align these metric groups along the same timeline:

| Group | Metrics to Look For | Question |
| --- | --- | --- |
| Write ACK | p50/p95/p99 DB write latency by concern | Are writes ACKing fast or slow? |
| Rejected/unknown | Timeouts, write concern errors, unknown outcomes | Are operations in undetermined commit states? |
| Quorum | Healthy voters, reachable replicas, quorum availability | Which groups can commit? |
| Leader | Term/epoch, election duration, step-down events | Are failovers or split-brain risks occurring? |
| Log | Durable/commit/applied index; WAL/fsync latency | Which milestone have replicas reached? |
| Replication | Source-to-replica receive/apply lag | Which copies are falling behind? |
| Freshness | Commit-to-query-visible p99 per read path | How soon do readers see new values? |
| Backlog | Pending bytes/events, oldest pending age | Is the pipeline keeping up? |
| Storage | Disk free, IOPS, throughput, queues, compaction | Is background I/O causing lag? |
| Network | RTT/packet loss/bandwidth per link | Are partitions or congestion happening? |
| Recovery | Replica bootstrap time, log replay, restore RTO | How long until safe state after failure? |
| Durability | Empirical drill RPO, retained ACKed writes | Do confirmed writes survive? |
| Business | Duplicate orders/debits, negative stock, reconciliation | Are business invariants intact? |

### 24.1. Avoid a Single Generic "Replication Delay" Metric

Specify clearly:
- Which replica, shard, and region.
- Delay from **source commit** vs. client `eventTime`.
- Receive, durable, apply, or searchable lag.
- Whether unprocessed/lost events are included.
- Whether the metric is mean, p99, or oldest pending.
- How counters/offsets reset on node restarts.

Two regions reporting "50 ms lag" may measure completely different things and cannot be compared directly.

### 24.2. Synthetic Probe Measuring Write-to-Read

An illustrative probe:

~~~~text
1. Generate unique key K and version V.
2. Write K=V with a specific consistency/durability mode.
3. Record ACK or commit timestamp.
4. Read from target replica/region/index under test.
5. Mark "visible" only when the actual query observes V or newer.
6. Record latency, timeouts, and stale read counts.
~~~~

When testing **read-your-writes**, the probe must carry proper session context/routing. For `DELETE`s, verify the item disappears from queries, not just point reads by ID.

One passing probe does not prove the whole system is caught up; test across keys/shards/zones and fault scenarios.

## 25. Controlled Benchmarks for Sync and Async Replication

Benchmarks must hold dataset, replica count, failure domains, offered load, and read/write mix constant. You cannot compare **intra-zone sync** against **three-region async** and attribute all differences purely to sync vs. async.

### 25.1. Multi-Phase Experiment

1. **Healthy baseline:** measure write p99, read p99, lag, throughput, and durability policy.
2. **Slow follower:** throttle disk I/O or network on one follower in a test environment.
3. **Follower down:** verify which groups still achieve write ACKs.
4. **Network partition:** split living nodes; log full operation histories.
5. **Leader failure:** kill the leader pre- and post-commit in test.
6. **ACK loss:** drop responses after DB commit to verify UNKNOWN/idempotency.
7. **Recovery:** bring replicas back and measure catch-up, headroom, and conflict resolution.
8. **Rebalance/rebuild:** measure performance during snapshot streaming + log replay.
9. **Repeat:** re-run across configs with the same seed and offered load.

### 25.2. Workload Matrix

| Scenario | Varied Parameter | What to Measure |
| --- | --- | --- |
| ONE/local ACK | Weaker allowed write concern | Latency, lost ACK recovery, RPO |
| Quorum ACK | Multiple replicas required | p99, availability, committed history |
| All-replica ACK | All replicas must respond | Impact of slow/offline followers |
| Async remote replica | Distant region off ACK path | Cross-region lag, RPO/RTO |
| Sync remote replica | Remote sits on ACK path | RTT, throughput, and p99 |
| Minority partition | Nodes alive yet lacking quorum | Rejection vs. stale reads per mode |
| Leader failover | Leadership changes under load | Zero lost committed writes per contract |
| Follower apply backlog | Apply rate below ingest | Queue growth and catch-up |
| Slow WAL fsync | Elevated durable log latency | ACK p99, stalls |
| Indexer paused | Search stops catching up | Source durable vs. query-visible |
| Lost ACK | Client times out post-commit | Idempotent retries without duplicates |
| Snapshot restore | Restoring an older copy | RPO, replay, and reconciliation |
| Mixed read modes | Primary/secondary/search | Read-your-writes and stale-read rates |
| Cross-shard transaction | Multi-item writes | Atomicity, commit p99, and unknown outcomes |

### 25.3. Illustrative Benchmark Spec

~~~~yaml
experiment: sync-async-replication-write-ack
topology:
  regions: [VN, EU, US]
  replicasPerShard: 3
  shardCount: 32
workload:
  offeredWritesPerSecond: 10000
  offeredReadsPerSecond: 30000
  operations:
    - insert_order_with_operation_id
    - conditional_reserve_inventory
    - point_lookup
    - read_after_write
    - query_search_index
ackModes:
  - local_contract
  - quorum_contract
  - all_replicas_if_supported
  - cross_region_if_supported
failureScenarios:
  - healthy
  - slow_follower
  - leader_crash_before_commit
  - leader_crash_after_commit
  - lost_commit_ack
  - minority_partition
  - cross_region_link_down
  - recovery_catch_up
measure:
  - write_ack_p50_p95_p99
  - write_concern_errors
  - unknown_operation_count_and_age
  - source_to_replica_receive_apply_lag
  - commit_to_read_visible_lag
  - acknowledged_writes_preserved_after_failure
  - replica_log_gap_and_replay_time
  - backlog_bytes_and_oldest_age
  - quorum_available_ratio
  - p99_read_and_write_per_region
  - network_disk_cpu_headroom
  - business_invariant_violations
~~~~

This is an **experiment design template**, not a runnable benchmark config. Many managed services do not expose every ACK mode or let you inject network faults between replicas; measure and inject faults only within permitted product/environment boundaries.

### 25.4. Hypothetical Results

| Mode/Scenario | p99 ACK | p99 Remote Read Staleness | Minority Write Success | Key Takeaway |
| --- | ---: | ---: | --- | --- |
| Local ACK, healthy | 18 ms | 1.5 s | Depends on protocol | Low latency, remote lag |
| Same-zone majority, healthy | 35 ms | 1.3 s | Possibly no | Stronger local durability/quorum |
| Cross-region quorum, healthy | 160 ms | 0.8 s on specific read path | Possibly no | RTT on ACK path |
| All-replica ACK, one follower lost | Timeout/reject | Undefined | Possibly no | Availability drops |
| Async remote link down | 20 ms | Grows with outage | Depends on protocol | Remote RPO/backlog grows |
| Quorum leader failover | Temporary p99 spike | Depends on read routing | Per quorum | Verify retained committed writes |

**Hypothetical numbers illustrate how to read results**, not engine limits. You cannot infer from p99 ACK that reads are query-visible across all replicas, nor conclude from this table that one mode is universally best.

## 26. Fault Injection: Dropping ACKs at the Hardest Moments

### 26.1. Incidents to Test

| Failure Timing | Observable Symptom | Evidence to Verify |
| --- | --- | --- |
| Before leader receives write | Client timeout | Never guess state without tracing/guards |
| After in-memory update, before durability | Node crash | Recovery matches ACK/durability contract |
| After local durable, before replication | Node loss | RPO under node loss |
| After follower receipt, before quorum commit | Leader crash | Uncommitted entries handled per protocol |
| After quorum commit, before client ACK | Client UNKNOWN | Same-op retry does not duplicate |
| After ACK, before follower apply | Stale secondary read | Read path respects consistency mode |
| Network partition after a write | Strong read on minority | Never return stale under strong label |
| Two-sided leader election | Both regions think they are leader | Fencing/terms block double commits |
| Replica restart from old snapshot | Log replay needed | No committed entries lost |
| Log retention exceeded while offline | Resume fails | Snapshot bootstrap/reconcile |
| Search index outage | Source write succeeds | Search lag does not corrupt checkout |
| Multi-region disaster | Source region lost | RPO matches cross-region contract |
| Client retries +1 | Lost ACK then resent | Idempotency guards non-idempotent ops |
| Cross-shard partial workflow | One write commits, another fails | Transaction/saga stays consistent |

### 26.2. Recording History by Operation ID

Every write/read in tests should capture:
- `operationId`.
- Key/shard/region.
- Invoke and return timestamps with reliable ordering.
- Requested read/write concern.
- Result: success/rejected/timeout/unknown.
- Version/commit index if exposed.
- Leader term/epoch and replica offsets if available.
- Expected business constraints.

After the test:
1. Reconcile **ACKed writes** against post-failover state per durability contract.
2. Locate UNKNOWN operations and resolve final state via ledger.
3. Verify zero duplicate bookings/decrements.
4. Verify strong-read histories against the promised model.
5. Measure recovery time, lag, and remaining backlog.

**Never classify every timeout as a failed write when building verification histories**; a timed-out operation may actually have committed.

### 26.3. Tests Must Stay Within Promised Guarantees

If a product promises **RPO=0 for single-node loss** without promising region-wide survival, do not simulate a regional disaster and call it a bug in the single-node contract. Conversely, if the business requires surviving region loss with RPO=0, a config protecting only single-node loss **fails business requirements**, even if the engine operates exactly as designed.

## 27. Runbook: Write Succeeded, Yet Replica Does Not See Data

When receiving a report like "Order API succeeded, yet EU cannot see the order," classify before acting.

### Step 1 — Verify the Source

- What is the exact `operationId`/`bookingId`?
- Under which write concern was the write ACKed?
- Does the source/leader hold the committed record?
- Was there an unknown commit or write concern timeout?
- Did the transaction/ledger and outbox commit together?

### Step 2 — Identify the Problematic Read Path

- Is EU reading the authoritative DB, a follower, a GSI, a cache, or search?
- Does that read path promise strong, causal, RYW, or eventual consistency?
- Up to which milestone has the replica **received, durably stored, applied, or made it query-visible**?
- Could clock skew distort lag readings?

### Step 3 — Find the Replication Bottleneck

- Network link, packet loss, throughput, queue depth?
- Follower CPU/disk IO/compaction?
- Missing log segments or snapshot bootstrap?
- Leader failover/membership/quorum churn?
- Is backlog growing or draining?

### Step 4 — Protect Sensitive Operations

- Checkout must verify prices/stock at the authority with conditional guards.
- If commit outcome is UNKNOWN, keep the `operationId` and reconcile.
- Never create a new order merely because EU search does not show it.
- For access permissions, do not rely on stale policy replicas when strict enforcement is required.
- Never force failover or bypass quorum merely to return HTTP 200.

### Step 5 — Recover

- Fix replication/consumer pipelines and capacity bottlenecks.
- If the log gap exceeds retention, bootstrap/reconcile with supported tools.
- Check tombstones/deletes and event versions before replaying.
- Throttle retry storms and rate-limit bulk backfills competing with API traffic.
- Monitor lag, backlog, p99, and UNKNOWN operation counts until stable.

### Step 6 — Verify

- ACKed writes within the fault model remain intact.
- Eligible read modes do not serve stale data violating contracts.
- Replica/region query visibility meets freshness SLOs.
- Zero duplicate debits/orders occurred.
- Measured RPO/RTO align with targets.
- Dashboards separate DB replication delays from downstream index delays.

## 28. Pitfalls to Avoid

1. **"Write ACK means all replicas have the data."** Not if only local/quorum ACKs were required.
2. **"Synchronous replication means waiting for all nodes."** It may sync only to a subset/quorum.
3. **"A follower ACK means it fsynced."** Read the protocol's ACK definition.
4. **"Local fsync makes region loss safe."** Not if remote regions lack safe copies.
5. **"Async replicas always lose data."** No; it is a timing/fault-model risk.
6. **"Sync replication guarantees zero data loss ever."** Not against all logic, infrastructure, and config failures.
7. **"Quorum ACK is linearizable for all APIs."** Proper protocols, read paths, and membership are also required.
8. **"R+W>N is full proof of strong consistency."** Set intersection alone is insufficient.
9. **"W=majority means all secondaries have applied it."** Not necessarily.
10. **"Follower online means caught up."** Receive/apply lag may exist.
11. **"Search index misses the write means DB didn't commit."** Async indexes have visibility lag.
12. **"1-second replica lag guarantees RPO <= 1 second."** Lag is an observed metric, not a hard guarantee.
13. **"Replication replaces backups."** Erroneous deletes/bugs replicate; backups/PITR are needed.
14. **"WAL append equals WAL fsync."** Not automatically equivalent.
15. **"HTTP 202 means order committed."** It may only mean intent enqueued.
16. **"Timeout means rollback."** The commit ACK may simply have been lost.
17. **"Retrying atomic +1 never double-counts."** Atomic increments are not idempotent.
18. **"Every replica sits in a different region because RF=3."** Verify actual placement.
19. **"Local quorum prevents region data loss."** Remote RPO must be evaluated separately.
20. **"ALL is always safest."** One failed replica can collapse write availability.
21. **"ONE is always fastest in all cases."** Depends on topology, caching, contention, and protocol.
22. **"Synchronous replication covers payments and emails."** Not outside a covering transaction/protocol.
23. **"Slow followers only hurt followers."** If on the ACK path, source p99 rises too.
24. **"Increasing log retention fixes lag forever."** If apply lags ingest, backlog still grows.
25. **"Leader failover finished means RTO is met."** Verify read correctness, catch-up, and traffic handling.
26. **"More replicas always reduce latency."** Coordination and cost may rise per policy.
27. **"No packet loss means no trade-offs."** PACELC latency/consistency trade-offs still apply.
28. **"Cassandra QUORUM and MongoDB majority are the same protocol."** Different mechanisms; do not equate them.
29. **"Redis WAIT equals fsync/consensus."** Waiting for replication ACKs does not automatically guarantee global persistence.
30. **"Query-visible index proves commit durability."** Visibility and durable storage are separate dimensions.
31. **"Having transactions removes the need for operationId."** Retrying after lost ACKs remains ambiguous client-side.
32. **"Backlog reaching 0 proves zero lost events."** Verify offsets/IDs and correctness.

## 29. Case Study Exercise: Multi-Region Orders

An e-commerce system using Java 21 and NoSQL has:
- Region VN as the primary checkout hub; EU/US serve remote users.
- **10,000 order writes/s** at peak.
- Average log payload **2 KiB/operation** before compression and overhead.
- Each shard has **3 replicas** placed per failure-domain strategy.
- Search indexes update asynchronously.
- Supports choosing local ACK, majority ACK, or cross-region ACK per platform capabilities.
- Client deadline 3 seconds, automatic retries with backoff.
- Inventory must stay non-negative and each **`operationId`** reserves stock at most once.
- Read p99 SLO under 200 ms for listings; checkout must uphold data invariants.
- Business asks for RPO targets for **single-node loss** and **total VN region loss**.

### Part A — Draw the Write Acknowledgment Timeline

Trace the path:
1. Client sends write.
2. Leader receives.
3. WAL append.
4. Local durable milestone.
5. Follower 1 receives/acks.
6. Follower 2 receives/acks.
7. Protocol decides commit.
8. Server sends ACK, client receives.
9. Secondary read/search index observes write.

Mark **which milestone** each ACK mode waits for and why T5/T6/T9 cannot be assumed simultaneous.

### Part B — Quorum

With N=3, majority=2:
- When one node fails and two stay connected, can writes continue?
- On a 2–1 network split, which side holds majority?
- If a minority node still serves stale reads, which read mode is that?
- Why does an ACKed majority write not prove every GSI/search index reflects it immediately?
- Why does quorum intersection not prove all multi-item transactions are serializable?

### Part C — Regional RPO

Assume ingest is 10,000 writes/s at 2 KiB each and remote replication lags by 8 seconds when VN fails.

1. Compute operations potentially in the unreplicated window: **10,000 × 8 = 80,000 operations**.
2. Compute corresponding payload: **80,000 × 2 KiB = 160,000 KiB ≈ 156.25 MiB** before overhead.
3. Explain why this is a risk estimate rather than guaranteed lost writes.
4. Describe strategies to shrink remote RPO and their ACK latency cost.
5. If VN dies while all majority voters live in VN, does "majority ACK" alone protect against region loss?

### Part D — Backlog Math

Source emits 10,000 events/s; EU replica applies only 7,000 events/s for 20 minutes.

1. How many events does the backlog grow by?
2. If apply throughput increases to 16,000 events/s while the source holds at 10,000 events/s, how long to drain the backlog in an ideal model?
3. If changelogs are retained for 30 minutes and the replica outage lasts 45 minutes, what recovery plan is needed?

**Hint:** Backlog **(10,000−7,000)×1,200 = 3,600,000 events**. Net drain **6,000 events/s**, ideal drain time **600 seconds = 10 minutes**.

### Part E — Lost ACK and Retries

Operation **OP-101** committed a stock reservation, and the ACK was lost. The Java client timed out and prepares to retry.

- Why is retrying with OP-102 wrong?
- Design an **`OperationResult`/unique guard** so OP-101 reserves at most once.
- If a search read in EU does not show OP-101 yet, can we conclude it never committed?
- While unverified, should the UI display CONFIRMED, REJECTED, or UNKNOWN/PENDING?

### Part F — Sync/Async per Endpoint

Propose contracts for:
- Search listing.
- Price detail.
- Checkout reserve.
- Payment.
- Audit event ingestion.
- Analytics dashboard.

For each endpoint, specify **read/write path, ACK milestone, freshness SLO, target RPO, and partition/follower-failure behavior**. Explain why one mode need not cover the entire system.

### Part G — Fault Injection

Design tests for:
1. Leader crash before WAL sync.
2. Leader crash after local ACK but before remote replication.
3. Leader crash after majority commit but before client ACK.
4. Follower received log but not yet applied.
5. Cross-region link down for 5 minutes.
6. One follower with slow disk I/O.
7. 2–1 network partition.
8. Search indexer paused for 15 minutes.
9. Client retrying a non-idempotent decrement.
10. Replica bootstrapping from an old snapshot.

For each test, specify **write concern**, observed response, post-recovery source truth, RPO risk, latency, expected outcome, and reconciliation method.

### Part H — Java Client and Runbook

Build a repository interface returning **COMMITTED / REJECTED / UNKNOWN**. Ensure `operationId` stays unchanged across retries. Write a runbook answering:

> "Customer saw a checkout timeout; 30 seconds later EU search still lacks the order, yet a confirmation email was sent."

Where do you check whether the order committed? Does the email prove the order was durably ACKed? Should a second order be created? What should be done while EU search/replicas lag?

### Solution Outline

A sound design can:
- Confirm checkout against **an authoritative source** with atomic/conditional reservation and a write concern matching node-loss risk.
- Use **durable `operationId`s** to prevent double reservations when ACKs are lost.
- Distinguish **local/majority/cross-region** when setting regional-loss RPO.
- Sync search/analytics via **asynchronous outbox/CDC** and measure freshness separately.
- Never let stale search directly authorize inventory allocation.
- During partitions, preserve safety by returning **PENDING/UNKNOWN or temporarily rejecting** when confirmation conditions are unmet.
- Actually test leader failover, replica lag, lost ACKs, and recovery in a staging/test environment.

## 30. Questions Before Choosing ACK Timing

Before shipping a replication configuration to production, answer clearly:

1. **Which operations need protection?** Single item, multiple items, or a full workflow?
2. **After which step does ACK happen?** Receipt, WAL append, fsync, quorum commit, or apply?
3. **Does a replica ACK confirm log receipt or durability?**
4. **How many nodes/voters are required?** How is the quorum set defined?
5. **In which failure domains do replicas live?** Host, rack, zone, or region?
6. **Does a leader crash after ACK preserve writes within the target fault model?**
7. **Where do post-ACK reads go?** Primary, secondary, GSI, search, cache?
8. **Are read-your-writes or linearizable reads required?**
9. **If an ACK is lost, which `operationId` does the client use to query/retry?**
10. **If quorum is missing, will the API wait, reject, or accept local intent?**
11. **How much does cross-region sync raise p99 in real benchmarks?**
12. **What are actual remote async RPO/RTO?**
13. **Do lag metrics measure receive, durable, apply, or searchable?**
14. **Is log retention long enough for expected outages and bootstraps?**
15. **Are duplicate events/counter decrements prevented on retry?**
16. **Are transactions/outboxes used when a business action spans multiple records?**
17. **Do backups/restores/PITR exist for logic errors?**
18. **Have node loss, zone loss, region loss, and lost ACKs been tested?**
19. **Are leader terms, quorum health, and write concern errors monitored?**
20. **Is partition behavior honestly communicated to users?**

**Conclusion:** **Synchronous and asynchronous replication differ primarily in which conditions must finish before a write is acknowledged**, yet **ACK timing is also shaped by WAL/fsync, quorum/consensus, topology, transactions, and durability policies**. An ACK may confirm a write at one node, a quorum, or a regional scope, without automatically proving **every replica has applied it, every search index is query-visible, or data survives every disaster**. In distributed NoSQL, define write concern by **failure domain and RPO**, read consistency by **actual query path**, and **`operationId`/idempotency** for ambiguous timeouts. Then verify via **replica lag, p99, quorum availability, failover, crash recovery, and business invariants**, rather than merely labeling a config "sync" or "async."
