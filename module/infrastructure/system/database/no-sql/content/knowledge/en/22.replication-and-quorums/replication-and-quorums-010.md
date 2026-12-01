# Failover, Selecting a New Replica, and Acknowledged Writes

A NoSQL database with three replicas is serving traffic normally. A client sends an order-creation command, receives a **success** response, and then the node that handled the write suddenly dies. The system promotes another replica to keep serving. When queried again, the newly created order is missing.

That could be an application bug, or it could be the consequence of **a misunderstood write and failover contract**: the old node acknowledged the operation before replicas eligible to become the new leader had received and durably persisted that change.

Conversely, if a system uses a replication protocol with **quorum commits** and **safe leader election**, a protocol-committed change must be preserved across failures covered by the supported failure model, even if the old leader dies. The difference between the two cases does not lie in "having three replicas," but in **when the ACK is sent, which replicas truly hold the data, when a record counts as committed, and what conditions govern electing a new leader**.

In the **Replication and Quorums** chapter of NoSQL Databases, this lesson analyzes these mechanisms using diagrams, timelines, network-partition scenarios, quorums, log sequences/terms, Java code, and tests. The focus is protecting **acknowledged writes** during failover, not merely getting the service back online.

> **Scope:** NoSQL systems may use leader–follower, leaderless replication, consensus logs, multi-leader replication, or hybrid combinations. Examples involving MongoDB, Cassandra/ScyllaDB, DynamoDB, Redis, Cosmos DB, Couchbase, and consensus KV stores illustrate how to inspect contracts — not uniform guarantees across all versions, configurations, cloud tiers, or topologies. Specific bounds must be verified against official docs for the deployed product.

## 1. What Is Failover and What Actually Needs Recovery?

**Failover** is transferring serving responsibility from an active component to a replacement when the system detects or suspects the old component is no longer responsive. In a database, that responsibility may include:

- Accepting writes for a partition/shard.
- Serving reads requiring freshness.
- Coordinating transactions or quorums.
- Managing log ordering and commit state.
- Maintaining sessions/leases or routing paths to the authoritative source.

A failover workflow often involves multiple stages:

~~~mermaid
flowchart TD
    DET["Detect failure / missed heartbeats"] --> DEC["Determine quorum and election authority"]
    DEC --> CAND["Evaluate candidate replicas"]
    CAND --> ELECT["Elect new leader/owner"]
    ELECT --> FENCE["Fence old write authority via epoch/term"]
    FENCE --> REC["Recover log, commit state, and catch-up"]
    REC --> ROUTE["Update routing / reconnect clients"]
    ROUTE --> VERIFY["Verify data and resume serving"]
~~~

Each product executes these steps in a different order or protocol, and some leaderless models perform no **leader election** of this sort. Yet every design must answer: **who has authority to decide the new state, and which writes must be preserved?**

### 1.1. Restoring Service Does Not Mean Restoring Every Write

A cluster can reopen APIs in seconds with low downtime while losing some ACKed writes. Those are two separate properties:

| Goal | Question |
|---|---|
| **Availability / RTO** | How quickly does the service resume? |
| **Durability / RPO** | Can ACKed writes be lost, and within what window? |
| **Consistency** | After failover, do readers observe committed writes in valid order? |
| **Safety** | Can two sources both believe they are leader and accept conflicting writes? |
| **Liveness** | When conditions hold, can the cluster elect a new leader and make progress? |

Fast failover that drops committed data is unacceptable for workloads requiring zero RPO within that fault model.

### 1.2. Crashes, Partitions, and Slow Networks Look Alike

A node may truly lose power, or merely face a network block or a long pause. To peer nodes, both manifest as **missed heartbeats**. A timeout alone never proves the old node stopped running.

Hence electing a new leader must include a mechanism preventing the old leader from **continuing to write as an authoritative source** if it reappears.

### 1.3. Failover Can Happen at Shard Scope

A cluster with 1,000 partitions need not have one single leader for all data. Shard S1 can lose its leader while S2 operates normally. Monitor **quorum and ownership per partition or replication group**, not just a single "database healthy" status.

## 2. Distinct States of a Write Command

Consider this command:

~~~json
{
  "commandId": "confirm-order-9001",
  "orderId": "O-100",
  "action": "CONFIRM",
  "expectedVersion": 7
}
~~~

In a replicated system, that command can pass through several milestones:

~~~text
Received by server
  -> accepted in process memory
  -> appended to local log
  -> local log synced/durable (per config)
  -> replicated to some followers
  -> committed by replication/consensus protocol
  -> applied to state machine / memtable
  -> visible through eligible reads
  -> propagated to remote region/index/cache
~~~

Steps do not always happen in strict linear order, and not every engine separates every state. A leader might apply mutations in RAM before syncing logs; a follower might receive logs before applying them. Distinguish concepts carefully.

| State | General Meaning | What **Cannot** Yet Be Assumed |
|---|---|---|
| **Accepted / received** | Node received the request | Write is durable or replicated |
| **Appended** | Entry added to log/buffer | Fsynced or quorum committed |
| **Locally durable** | Persisted on one node per storage contract | Other nodes hold data for failover |
| **Replicated** | Some peer nodes received state | Enough nodes/durability for safe failover |
| **Quorum committed** | Met commit rules of the quorum protocol | All followers applied it or all regions have it |
| **Applied** | Node's state machine/data reflects the log | All replicas caught up |
| **Client ACK** | Client received success response | How strong that milestone is depends on API, write concern, and config |

An **ACK** is the system's promise to the client at a given moment. It is not a uniform technical milestone across all NoSQL engines.

### 2.1. "Write ACKed" Differs from "Committed"

One system returns an ACK once the leader accepts a change; another waits for majority commit. Both replies can carry HTTP 200 or gRPC OK while providing very different protection.

### 2.2. "Replicated" Differs from "Durably Stored"

A follower may ACK receipt of a record in RAM or OS page cache. If it loses power, that record can vanish depending on protocol and storage. Never equate **two replicas received it** with **two durable copies on two independent devices**.

### 2.3. "Committed" Differs from "Applied"

A follower may hold a committed log entry whose state machine has not applied it yet. Direct local reads from that follower can still be stale if the API permits; strong reads may have to wait for apply or use a different read protocol.

### 2.4. "Applied" Differs from "Index/Search Updated"

An Order write committed and applied in the source database may not yet have reached search indexes, caches, or downstream projections. Never treat projection lag as proof that failover lost source data.

## 3. First Example: ACKed Writes Can Still Be Lost

A cluster has three data-bearing replicas A, B, and C. A is the write-accepting leader. Illustrative config: **the leader returns an ACK immediately after accepting the local write**, without waiting for follower confirmations.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    U->>A: Create Order O-100
    A->>A: Local append/write
    A-->>U: ACK success (leader-only)
    Note over A,C: O-100 not yet replicated to B/C
    A-xA: Crash / permanent loss
    B->>C: Elect/pick node holding old data
    Note over B,C: O-100 absent from surviving serving replica
~~~

Timeline:

~~~text
T0: A, B, C all hold Order version 7.
T1: A receives update version 8.
T2: A returns ACK under leader-only config.
T3: A dies permanently before sending update to B/C.
T4: B or C is chosen to serve.
T5: Client reads back and sees only version 7.
~~~

If the fault model permits permanent loss of node A and the contract only promises a local ACK, this is **an expected risk of the chosen configuration**, not necessarily a protocol bug. The mistake was the application treating a local ACK as failover-safe durability.

### 3.1. What If A Only Crashes Its Process and Restarts?

That differs from losing the entire node. If A's log survived durably, A may still hold version 8. Yet while the cluster elected a new leader, that version **was not necessarily cluster-committed**; the system may roll back/truncate uncommitted entries per protocol or reconcile state.

Hence "locally durable" is insufficient to conclude a write survives **a failover to another replica**.

### 3.2. What If A Recovers After B Became Leader?

A must recognize its old leadership expired, catch up with the new source, and handle its uncommitted local entries. Letting A keep accepting client writes risks split-brain.

### 3.3. What to Ask About ACKs?

Ask not merely "is writeConcern enabled?" but:

~~~text
ACK after:
    one node accepted?
    local journal/fsync?
    multiple replicas?
    majority quorum?
    replicas have durable log?
    cluster consensus commit?
    remote region persistence?
~~~

Every milestone must be paired with the failure classes the product pledges to survive.

## 4. Majority Quorums and Why New Replicas Must Be Eligible

With \(N\) voting members in a stable consensus group, a majority is typically:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Examples:

| N Voting Members | Majority Quorum Q | Voting Members That Can Fail While Retaining Quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

This is **the quorum for voting members in a standard majority model**. If witnesses, arbiters, non-data members, flexible quorums, or special topologies are used, inspect how commits and elections actually involve those members.

### 4.1. Majority Intersection Property

With N=3, any two 2-node majorities intersect:

~~~text
Q1 = {A, B}
Q2 = {B, C}
Intersection = {B}
~~~

With N=5, any two 3-node quorums intersect:

~~~text
Q1 = {A, B, C}
Q2 = {C, D, E}
Intersection = {C}
~~~

That is a crucial foundation: a commit set and an election set within compatible quorum configurations **cannot be completely disjoint**.

### 4.2. Quorum Intersection Is Necessary, Not Sufficient

You cannot conclude solely from one overlapping node that the elected replica holds all committed entries. The election protocol also requires **log-freshness rules, terms/epochs, commit rules, and safe membership transitions**.

If a node in the quorum holds the latest data yet votes for a candidate missing committed logs — should the protocol allow that — data can still be lost. Safe consensus protocols prevent this.

### 4.3. Conditions Behind the Majority Promise

A more accurate statement:

> If a record commits under a sound consensus protocol, records and votes/terms persist per protocol conditions, and quorum, election, and reconfiguration rules are respected, then a validly elected future leader must not discard that committed record within the published failure model.

This is a **conditional** guarantee, not "we have three servers so data cannot be lost."

### 4.4. Leaderless Read/Write Quorums Are Related Yet Different

In leaderless systems, R/W counts and reconciliation rules apply without a single Raft-like leader election step. Quorum overlap raises the chance of reading fresh versions, yet does not by itself guarantee linearizability under concurrency, clock skew, and sloppy quorums. That is analyzed separately.

## 5. Second Example: Majority Commit Preserves Writes Across Failover

Assume a consensus group A, B, C with leader A. The protocol requires a 2/3 majority to commit and elects only log/term-eligible leaders.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    U->>A: Write Order v8
    A->>A: Append log entry E8
    A->>B: Replicate E8
    B-->>A: ACK log per protocol
    Note over A,B: Majority A+B meets commit condition
    A-->>U: Success after commit
    A-xA: Leader fails
    B->>C: Election per term + log eligibility
    Note over B,C: New leader must not discard committed E8
~~~

Timeline:

~~~text
T0: A/B/C hold committed logs through index 41.
T1: A creates entry E8 at index 42.
T2: A and B store entry E8 per protocol.
T3: E8 reaches consensus commit condition.
T4: Client receives ACK.
T5: A dies.
T6: A valid leader is elected per quorum/election rules.
T7: Entry E8 remains part of committed history.
~~~

The guarantee that **the new leader must not discard E8** comes from more than having two copies. It requires protocols enforcing **leader completeness** or an equivalent invariant.

### 5.1. If C Lacks E8, Can C Become Leader?

Never answer with "whichever node is alive becomes leader." In a Raft-style protocol with log up-to-date election rules, a candidate missing committed entries cannot win a valid majority under safety rules; the node must catch up first to participate properly.

Never pick leaders simply by "latest timestamp," "most records," or "lowest ping latency" when those are not the protocol's rules.

### 5.2. State Machine Apply After Commit May Lag

Follower B may hold the committed log entry without having applied it to data tables yet. During recovery, B may need to apply/catch up before serving a strong read for version 8.

### 5.3. What If the Client Times Out Right Before ACK?

E8 may have committed while the response never reached the client. Client-side, the outcome is **unknown**. Retrying without idempotency can duplicate business effects, even though consensus kept the log intact.

## 6. Conditions for Electing a New Replica

In leader–follower models, multiple leader-election factors apply together:

1. **Eligibility:** is the node an eligible voting/data-bearing member in the active config?
2. **Connectivity:** can the node reach a quorum and receive valid votes?
3. **Log freshness:** is its log up-to-date per protocol criteria without missing committed history?
4. **Epoch/term:** is the new term strictly ordered, persisted, and verified?
5. **Durability:** have required entries reached protocol durability milestones?
6. **Role/fencing:** is the old leader blocked from handling writes once the term advances?
7. **Readiness:** has the node completed recovery/catch-up before serving strongly consistent APIs?
8. **Topology constraints:** do region, availability zone, priority, data placement, and product policies allow this node to lead?

Different engines name these fields differently, yet the underlying questions remain essential.

### 6.1. "Freshest Replica" Has Multiple Meanings

~~~text
Replica A:
    last appended index = 108
    committed index = 105
    applied index = 104

Replica B:
    last appended index = 107
    committed index = 105
    applied index = 105

Replica C:
    last appended index = 105
    committed index = 105
    applied index = 105
~~~

Do not pick A merely because `last appended` is highest: entries 106–108 may be **uncommitted**, left over from an old leader, and subject to replacement per protocol. Nor pick C purely for high `applied index` if that ignores term/log ordering.

### 6.2. Uncommitted Entries Can Be Discarded

Consensus logs distinguish the **committed prefix** from the uncommitted tail. A new candidate can hold a valid log lacking an old leader's uncommitted tail. Uncommitted entries can be overwritten/truncated per protocol without losing committed history.

Thus clients must never treat "leader appended the entry" as "guaranteed to survive failover" unless the API confirmed commit.

### 6.3. Selecting by Network Latency Is Insufficient

A replica near clients yet lagging in replication should not be promoted as leader if safety conditions fail. Some products let you configure node priorities, yet priorities must never override protocol safety invariants.

### 6.4. Data-Bearing Replicas vs. Voting-Only Members

A witness/arbiter assists elections or quorum formation by design, yet **does not necessarily store full data copies**. Counting votes and counting durable data copies are separate exercises. Verify write concern and post-failure data survivability whenever a group includes witnesses.

## 7. Terms, Epochs, and Fencing: Stopping Old Leaders from Writing

Suppose leader A becomes network-isolated while its process keeps running. B and C cannot reach A, so they elect B. An old client still holds a direct connection to A.

If A keeps accepting writes as leader, this can happen:

~~~text
Leader A (old):
    Order O-100 -> CONFIRMED

Leader B (new):
    Order O-100 -> CANCELED
~~~

This is **split-brain**. Prevention requires:

- Binding leadership authority to a monotonically increasing **term/epoch/generation**.
- Write-handling nodes/servers verifying the active epoch.
- Disallowing an isolated old leader without quorum from committing quorum operations.
- Rejecting messages/leases from older terms once a newer term emerges.
- Clients updating routing and never treating responses from an old source as committed if protocol conditions fail.

### 7.1. Fencing Tokens

In a lease-based workflow:

~~~text
Owner A obtains fenceToken = 41.
Lease expires or is superseded.
Owner B obtains fenceToken = 42.

Downstream storage must reject operations
with fenceToken < 42.
~~~

If the downstream target does not check fencing tokens, A can keep writing unaware its lease expired. Checking lease expiration purely inside the application **is insufficient** across long GC/process pauses or network delays.

### 7.2. Time-Based Leases Require Explicit Assumptions

Leader leases can reduce cost on certain reads, yet safety depends on protocol rules and bounded clock-drift assumptions. Never build an election scheme using `now() < leaseExpiresAt` across unsynchronized machines and assume a single leader.

### 7.3. Epochs Are Not Just Logging Metadata

Systems embed epochs/terms in log records or replication messages. Epoch checks must run on **the real write path**, not merely be logged hoping old writers stop voluntarily.

### 7.4. Zombie Writers

An old paused or partitioned worker can wake up minutes later and try writing with old authority. Failover tests must verify **rejecting writes from zombie leaders/workers**, not merely that a new leader came online.

## 8. Multiple Phases in Failover: Election, Catch-Up, Apply, and Opening Traffic

Conceptual sequence:

~~~text
1. Detect leader unresponsive.
2. Start new election term.
3. Gather votes under quorum + log freshness rules.
4. Establish new leader, fence old term.
5. Reconcile/truncate uncommitted log entries as specified.
6. Commit/apply required entries.
7. Update client routing and session state.
8. Resume reads/writes at supported consistency levels.
9. Catch up remaining followers.
10. Confirm cluster health and durability coverage.
~~~

Steps can overlap, and some APIs resume sooner than others. Yet **strong reads must never open** on a node not yet meeting the required freshness conditions.

### 8.1. A New Leader May Have Cold Caches

Data may be accurate while local caches and indexes are cold, spiking post-failover p99 latency. Correctness and recovery performance are two distinct metrics to measure.

### 8.2. Routing to the Old Leader

Clients/connection pools may cache old addresses. Upon receiving `NOT_LEADER`/term-mismatch errors, drivers must refresh topology and retry per API semantics. If a write outcome is unknown, retries must reuse `commandId` to prevent duplicates.

### 8.3. Follower Catch-Up and Log Truncation

A lagging follower may need log replay or a full snapshot if needed segments were pruned by retention. That impacts **redundancy recovery time**, not necessarily meaning cluster committed data was lost.

### 8.4. When Quorum Is Unmet

A consensus group must reject or stall quorum-requiring operations, prioritizing safety. An API serving stale local reads may stay up if the contract permits, yet must never present them as strong reads.

## 9. Do Not Conflate Election Quorums and Commit Quorums

A system may distinguish:

- **Voting quorum:** needed to elect leaders or alter membership.
- **Write/commit quorum:** needed to ACK/commit data.
- **Read quorum:** needed for certain read modes.
- **Data-bearing quorum:** replicas actually storing data.
- **Regional quorum:** members restricted to one datacenter/region.

These quorum sets can differ in sizing and purpose.

### 9.1. An Arbiter Example

Suppose two data nodes A, B and one arbiter C exist. C votes without storing Order data. If A ACKs a local write before B receives it and then A dies permanently, B+C having enough votes to elect a leader **does not magically materialize the write onto B**.

Hence **election majority does not replace replicated durable majority** when the goal is preserving ACKed writes.

### 9.2. Never Compare Two Majorities Without Checking Intersection

Two majorities across **different membership configurations** may fail to overlap if reconfiguration is done carelessly. Safe consensus protocols use explicit transition steps (such as joint consensus or equivalent rules) to protect committed entries while adding/removing members.

### 9.3. Dead Member Still Counting Toward Votes?

A permanently dead member still counts in the active voting config until a valid reconfiguration commits. Never manually edit config files on individual nodes to "drop the dead node" if that risks creating two conflicting quorum views.

### 9.4. Capacity Does Not Scale Linearly with Replicas

Scaling from three to five replicas improves voting tolerance conditionally, yet adds network, disk, election, and catch-up overhead. If all five share one availability zone or power domain, real fault tolerance stays limited.

## 10. Raft-Style Replicated Logs: Committed Prefix and Leader Completeness

Consensus systems like Raft clearly link logs and leader elections:

~~~text
Log entry:
    index
    term
    command

Leader:
    appends entries
    replicates to followers
    advances commit index under protocol rules

Followers:
    persist log/term/vote as required
    apply committed entries in order
~~~

### 10.1. Index Alone Is Insufficient

Two replicas can share `lastIndex=100` while index 100 belongs to different terms or holds divergent uncommitted tails. Raft's log up-to-date check compares **last log term and index** per protocol, not entry counts alone.

### 10.2. Raft and Committing Entries from Older Terms

In Raft, advancing `commitIndex` has subtlety around entries from earlier terms; leaders follow protocol rules — notably committing an entry from the current term to indirectly commit prior entries. Never claim **any entry present on a majority is immediately committed** regardless of term and protocol rules.

### 10.3. Leader Completeness

A core invariant: once an entry commits, leaders in all future terms contain that entry, under the protocol's assumptions and election/commit rules. This bridges **commit ACKs** and **safe new leader selection**.

### 10.4. State Machine Safety

If two state machines apply a command at the same log index, they must never apply different commands at that index in any valid history. Application order of committed entries must be preserved; otherwise replicas could ACK identically while diverging in business state.

### 10.5. Raft Does Not Automatically Solve External Side Effects

A log command `CapturePayment` committed once does not guarantee the payment gateway received exactly one HTTP call. Retrying workers/state machines can call the gateway repeatedly. Application-level idempotency and durable workflows remain essential.

## 11. Leaderless Replication: No Single New Leader to Elect

Not all NoSQL engines replicate via leader–follower. In **leaderless/Dynamo-style** systems, any coordinator can forward writes to replicas while relying on consistency levels, version metadata, conflict resolution, and repair.

~~~mermaid
flowchart LR
    U["Client"] --> CO["Coordinator"]
    CO --> A["Replica A"]
    CO --> B["Replica B"]
    CO --> C["Replica C"]
~~~

If a replica dies, another coordinator keeps serving per config. Here "failover" means **switching coordinators, replacing replicas, hinted handoff, streaming repair, or membership changes**, rather than electing one primary.

### 11.1. N, R, and W

In the simplified model:

- N is the key's replica count.
- R is the required read responses.
- W is the required write ACKs.

Under fixed membership:

\[
R+W>N
\]

guarantees read and write sets intersect in set theory.

Example N=3, R=2, W=2: any two quorums over the same preference list share at least one node.

### 11.2. Overlap Does Not Equal Linearizable Reads

Many factors remain:

- Timestamps and last-write-wins suffer from clock skew.
- Concurrent writes create conflicts or LWW drops an update.
- Hinted handoff/sloppy quorums alter physical node sets away from preference lists.
- Repair and reconciliation take time.
- Replica ACKs might not be durable.
- Membership changes can leave pre/post quorums disjoint.

Therefore never collapse **leaderless QUORUM** and **consensus committed logs** into one identical guarantee formula.

### 11.3. Newest Version vs. Conflicts

The replica holding the highest timestamp is not necessarily right by business semantics. With concurrent `CONFIRMED` and `CANCELED` writes on an order, last-write-wins does not ensure valid state transitions. Conditional mutations, ownership, or conflict-aware designs are required.

### 11.4. Read Repair Cannot Undo Bad Promises

Repair brings replicas into agreement, yet if clients already received ACKs for two contradictory reservations, eventual convergence cannot undo overselling inventory.

## 12. ACK Milestones Must Match Target Failure Modes

| Conceptual ACK / Commitment | Process Crash | Host Power Loss | Permanent Leader Loss | Entire Region Loss |
|---|---|---|---|---|
| **Memory-only local ACK** | Risk of loss | Risk of loss | Risk of loss | Not guaranteed |
| **Local durable ACK** | Locally recoverable | Depends on storage contract | May be lost if unreplicated | Not guaranteed |
| **Unclear sync replica ACK** | Depends on ACK semantics | Depends on volatile buffers | Depends on surviving copies | Cannot infer |
| **Quorum committed + protocol durability** | Usually stronger per fault model | Needs enough durable nodes | Protected within published threshold | Only if protocol/failure domain spans regions |
| **Cross-region durable/consensus commit** | Per contract | Per contract | Per contract | Depends on independent regions and failure threshold |

This table lists **analysis dimensions**, not universal guarantees attached to any product name. For instance, "majority acknowledged" can enforce differing durability requirements depending on APIs and storage options.

### 12.1. RPO = 0 Must Name the Specific Failure

"RPO = 0 upon permanent loss of a single leader node in a cluster retaining quorum" is far more accurate than "never loses data."

If an entire availability zone, region, storage domain, or all replicas fail together, those assumptions may break.

### 12.2. Do Not Define RTO With Wishful Thinking

A system may spend seconds electing, plus extra time catching up, warming caches, and reconnecting. Measure target RTO up to **when business APIs function properly**, not merely when the process reports `RUNNING`.

### 12.3. Distinguish Loss Windows from Visibility Lag

An entry that quorum-committed yet remains unapplied on a follower causes weak follower reads to look stale. That is **visibility lag**, not necessarily **data loss**. Inspect committed history at the source before declaring a write lost.

## 13. Scenarios Causing Loss of ACKed Writes

### 13.1. Leader-Only ACK Before Replication

The leader ACKs and dies permanently. The promoted replica lacks the write. Classic **acknowledged-but-not-replicated** loss.

### 13.2. In-Memory Replica ACKs Across Multi-Node Power Loss

Multi-node ACKs are insufficient if storage semantics only buffer in volatile memory/caches under simultaneous power loss. Durability must be defined at the storage layer.

### 13.3. Multi-Region Asynchronous Replication

Region A ACKs locally before B receives it. Region A is totally lost; failing over to B can drop the newest writes. That may be the documented RPO of async mode, never a "zero data loss" guarantee.

### 13.4. Unclean Leader Election

In some log-based systems favoring availability, operators may permit promoting a replica lacking committed/acknowledged history via an unsafe mode or special override. Know how the engine defines committed and warns of data loss.

Never treat `unclean leader election` as a generic setting present in every NoSQL engine.

### 13.5. Broken Reconfiguration Rules

If membership changes let a new quorum avoid intersecting the prior commit quorum without a safe transition procedure, committed writes can vanish during new leader elections.

### 13.6. Ineffective Fencing

An old leader recovers and keeps processing writes, returning unauthorized ACKs. Histories diverge, causing post-failover state selection to drop or overwrite client-visible outcomes.

### 13.7. Storage Corruption or Operational Mistakes

Quorums cannot cure every failure: manually deleting logs, restoring bad snapshots, multi-replica corruption, or inconsistent backups all lose data. Checksums, isolated-domain backups, and restore drills remain mandatory.

## 14. Electing a New Leader in a Multi-Region Cluster

Suppose five voting replicas exist:

~~~text
Region A: A1, A2, A3
Region B: B1, B2

Majority vote quorum: 3/5.
~~~

If Region A fails completely, B retains 2/5 and fails majority in this model. The cluster may have to **refuse electing a new leader** even though B holds two healthy nodes with recent data.

### 14.1. Is This a "Design Bug"?

Not necessarily. A 3+2 layout concentrated voting majority inside one failure domain; the cluster was never designed to survive **losing all of Region A** in that config. That is a topology and fault-tolerance trade-off decided upfront.

### 14.2. Balanced Geographic Quorums

A system can spread replicas across three independent regions or use an appropriate witness to keep elections alive, while still evaluating **data durability**, cross-region latency, connectivity, and leader placement policies. Adding a witness does not put a third copy of Order data in the third region.

### 14.3. Regional Write ACK vs. Global Durability

A write ACKed in Region A may be durable across multiple AZs inside A without reaching Region B yet. If A fails totally, recoverability in B depends on cross-region replication/commit mode. Never extrapolate "multi-AZ replicated" into "multi-region RPO=0."

### 14.4. Partitioned Connectivity Between Regions

If both A and B accept independent writes during a partition, conflict resolution or quotas/ownership are needed to protect invariants. For single-copy strong consistency, write availability on the side lacking authority/quorum must be restricted.

### 14.5. Failback Is Not Just Flipping DNS

When Region A recovers, establish the authoritative history, replay/catch up, fence old state, update session tokens/version bounds, and verify state. Shifting write traffic back to A before syncing risks recreating split-brain or resurrecting stale state.

## 15. Distinguishing Leader Failover from Read-Routing Failover

Not every endpoint switch is a leader election.

~~~text
Read routing failover:
    Follower A stops replying -> read another follower.

Leader failover:
    Write authority shifts from A to B.

Region failover:
    Traffic shifts across failure domains/replication groups.

Service failover:
    Application switches to a separate database cluster.
~~~

### 15.1. Read Routing Can Affect Session Consistency

A client writes version 8 on the leader, then its driver fails over reads to a follower holding version 7. Under eventual read modes, that is a stale read; if session read-your-writes is promised, clients must carry session context or use an eligible read path.

### 15.2. Cross-Cluster Failover Is Harder

Two independent clusters connected asynchronously do not share an election quorum. Flipping DNS restores APIs yet risks missing recent writes. Explicit RPO contracts and reconciliation are required.

### 15.3. Connection Routing Must Not Mask Ambiguous Errors

Drivers often auto-retry on `NOT_LEADER`. Yet if the prior request might have committed, retrying on the new leader requires idempotency or safe API retry semantics. Never assume every `connection reset` meant zero writes occurred.

## 16. Client Timeouts During Failover: Unknown Outcomes

Example:

~~~text
T0: Client sends ConfirmOrder(commandId=C-100).
T1: Leader A receives write.
T2: Majority commits.
T3: Leader A dies before replying to client.
T4: B is elected leader.
T5: Client observes timeout.
~~~

At T5, the client does not know:

- Did the write never reach the server?
- Did it arrive without committing?
- Did it commit and the ACK got lost?

**Timeout is not proof of rollback.**

### 16.1. Why Can Retries Cause Harm?

Resending `INCREMENT quantity` as a fresh command can apply it twice even though the first attempt committed. This happens even on databases with 100% sound consensus.

### 16.2. Stable Business Command IDs

~~~json
{
  "commandId": "reserve-SKU-A-7281",
  "sku": "SKU-A",
  "quantity": 2,
  "orderId": "O-100"
}
~~~

On retry, preserve `commandId`, `orderId`, and immutable intent. In the authoritative store, record or detect the command's outcome atomically alongside the mutation.

### 16.3. Reconciling After Failover

Conceptual flow:

~~~text
on write timeout:
    query committed outcome by commandId
    using an authoritative read path after failover

    if committed:
        return previous result

    if confirmed aborted/not applied:
        retry according to contract with same commandId

    if still unknown:
        return PENDING/UNKNOWN
        schedule a durable reconciliation workflow
~~~

Never treat an eventual index "not seeing `commandId`" as proof the write never committed. Under replication lag, reading the wrong replica returns temporary absence.

### 16.4. Retrying Transaction Body vs. Retrying Commit

Some transaction APIs distinguish **known aborts safe to re-run the whole unit of work** from **unknown commit results requiring commit verification or reconciliation**. Never lump both into one catch-all retry loop.

## 17. Java Pattern: ACK Contracts and Ambiguous Failover Outcomes

The following code is a **design abstraction**, not a product-specific SDK:

~~~java
public enum AcknowledgmentLevel {
    LOCAL_ACCEPTED,
    LOCAL_DURABLE,
    REPLICATED_COMMITTED
}

public record ConfirmCommand(
    String commandId,
    String tenantId,
    String orderId,
    long expectedVersion
) {}

public record WriteReceipt(
    String commandId,
    String orderId,
    long newVersion,
    AcknowledgmentLevel achieved,
    String topologyEpoch
) {}

public sealed interface ConfirmOutcome
    permits ConfirmOutcome.Committed,
            ConfirmOutcome.Rejected,
            ConfirmOutcome.Pending {

    record Committed(WriteReceipt receipt)
        implements ConfirmOutcome {}

    record Rejected(String reason)
        implements ConfirmOutcome {}

    record Pending(String commandId)
        implements ConfirmOutcome {}
}

public interface OrderAuthority {
    ConfirmOutcome confirm(
        ConfirmCommand command,
        AcknowledgmentLevel required
    );

    ConfirmOutcome lookupByCommandId(String commandId);
}
~~~

These types express the need to **declare ACK requirements and look up outcomes by stable ID**. Never assume every NoSQL engine exposes these exact three enums or dynamic per-call ACK selection.

### 17.1. Never Trust Enum Names Blindly

An adapter implementing `REPLICATED_COMMITTED` must actually use the provider's committed-level API/settings and verify topology/failure models. Returning a strong enum while executing a local-only write breaks the application contract.

### 17.2. Do Not Equate `topologyEpoch` with Commit Proof

Epochs identify leadership authority, not whether a command committed. Verify receipts/status per protocol; some products do not expose epochs to applications at all.

### 17.3. Retrying with Preserved `commandId`

~~~java
public final class ConfirmOrderService {
    private final OrderAuthority authority;

    public ConfirmOrderService(OrderAuthority authority) {
        this.authority = authority;
    }

    public ConfirmOutcome confirm(ConfirmCommand command) {
        ConfirmOutcome result = authority.confirm(
            command,
            AcknowledgmentLevel.REPLICATED_COMMITTED
        );

        if (result instanceof ConfirmOutcome.Pending) {
            ConfirmOutcome resolved =
                authority.lookupByCommandId(command.commandId());
            return resolved;
        }

        return result;
    }
}
~~~

This is not a production retry engine. `lookupByCommandId` may still return `Pending` when quorum/authority is unavailable; applications need durable background reconciliation, bounded retries, and error handling. Calling `lookup` once does not prove finality.

### 17.4. Never Confuse Durability with Business Invariants

A majority-committed write can still **durably store an invalid state** if the app mischecked balances or allowed transitioning an Order from CANCELED to CONFIRMED. Use proper conditional state transitions/transactions, not quorums alone.

## 18. NoSQL Products: Specific Questions to Ask

| Family / Product | Relevant Mechanisms | What to Check Before Promising Zero ACK Loss |
|---|---|---|
| **MongoDB replica set** | Primary election, write concern, journaling, rollback semantics | `w:1` vs. majority; journal/durability; eligible election candidates; read concern; failover rollback |
| **Cassandra/ScyllaDB** | Leaderless replicas, consistency levels, repair, LWT | `ONE`, `QUORUM`, `LOCAL_QUORUM`, hinted handoff, reconciliation, serial conditions |
| **DynamoDB** | Managed replication, conditional/transaction APIs, regional/global setup | Scope of write ACK, region failover, global table mode, conflict resolution, and idempotency |
| **Azure Cosmos DB** | Replicas/regions, consistency levels, failover policies | Region mode, RPO, session/strong consistency, write conflict/transaction scope |
| **Redis/Sentinel/Cluster** | Primary–replica replication, promotion, AOF/RDB, `WAIT` | Replica lag, promotion policy, ACK vs. persistence, failover loss window, key-slot scope |
| **Couchbase** | Active/replica partitions, durability levels, failover/rebalance | Replica durability/ACK, ambiguity handling, promotion/catch-up, transactional guarantees |
| **etcd/consensus KV** | Majority committed log, leader election/term, linearizable reads | Quorum availability, durable log, post-election reads, membership changes |

This table guides reading documentation; it does not stamp one generic guarantee across all products or versions.

### 18.1. MongoDB: Local ACK Differs from Majority ACK

In replica sets supporting these modes, choosing **primary-only ACK** differs from majority ACK regarding unreplicated write loss on primary failure. Writes lacking majority confirmation can roll back during elections/failovers per product semantics.

Read concern, write concern, journaling, and sessions play separate roles. To assess guarantees of **a committed transaction**, examine commit write concern/durability and real topology directly rather than merely calling `withTransaction`.

Crucial question: **could the newly elected primary lack any ACKed write, and at what level was that write ACKed?**

### 18.2. Cassandra/ScyllaDB: Replica Failover Differs from Leader Election

Wide-column engines of this family do not maintain a single primary per key like MongoDB replica sets. Different coordinators and consistency levels alter which replicas participate.

A `ONE` write ACKs with minimal responses; a `QUORUM` write enforces different conditions. Yet `QUORUM` does not automatically deliver multi-partition serializable transactions or prove linearizability across all reads/writes due to timestamp reconciliation and leaderless traits.

LWT/conditional operations use a separate protocol for certain invariants and should not be conflated with normal writes.

### 18.3. DynamoDB: Local Region vs. Global Replication

Managed services hide internal replica failover mechanics. To analyze ACKed writes, inspect **the regional API contract** alongside **global tables cross-region modes** if enabled. Never assume a successful source-region write is durable across total loss of that region.

Conditional writes and transaction APIs protect invariants within supported bounds, while cross-region conflict/replication semantics must be verified separately.

### 18.4. Cosmos DB: Consistency Levels Alone Do Not Explain Failover

Strong, Session, Bounded Staleness, or Eventual describe read visibility within supported scopes. Evaluating failover also requires **region topology, write-region mode, replication guarantees, RPO, and failover policies**.

A local transactional batch within one logical partition does not become a multi-region transaction merely because the account uses a strong consistency mode.

### 18.5. Redis: Promoting a Lagging Replica

With asynchronous primary–replica replication, the primary can ACK a write before followers receive it; if the primary dies and a lagging follower is promoted, that write can vanish from the new primary. Persistence settings and replica-wait commands narrow some windows yet **must not be assumed to form a consensus commit protocol**.

Even keeping an idempotency key does not resurrect a lost write if both the command record and mutation vanished from the authoritative store. If losing ACKed writes on primary death is unacceptable, choose an architecture/durability model built for it rather than adding retries.

### 18.6. Couchbase: Durability Levels and Ambiguous Outcomes

Durability and failover mechanisms give applications explicit trade-offs. Certain errors during ACK/commit yield **ambiguous outcomes**. Read SDK error classifications and design `commandId`/reconciliation instead of assuming failure.

### 18.7. Consensus KV: Safe Quorums Yet Minority Unavailability

Raft/etcd-style stores reject committed writes or linearizable reads when quorum is lost to avoid divergent histories. Stale local reads may still work in a separate mode, yet they are not strong reads.

## 19. Quorums with 5 Replicas: Election and Placement

Suppose:

~~~text
Data replicas: A, B, C, D, E
Majority = 3.

Write W1:
    replicated to A, B, C
    committed under protocol

Immediately after:
    A, B fail
    C, D, E remain
~~~

The new voting majority `{C,D,E}` intersects the commit majority `{A,B,C}` at C. A safe consensus election protocol uses log/term checks to refuse electing a leader missing **committed W1**.

### 19.1. Why Not Pick D Immediately?

If D lacks W1 while C has W1, "D is the healthiest machine" is unsafe. C must participate in the election to prevent selecting a leader that loses committed logs per protocol rules.

### 19.2. What If C Also Dies?

Only D/E remain (2/5), lacking majority. The system stops committing strong writes. That protects safety at the expense of availability.

### 19.3. Changing N When Adding Nodes

When adding F and reconfiguring from 5 to 6 members, never simply bump a number in uncoordinated config files. Protocols must preserve continuity across quorums of both configs so committed entries are never "forgotten." Operations must use official reconfiguration procedures.

### 19.4. Two Nodes in One AZ Are Not Two Failure Domains

Multiple replicas sharing a host, power feed, or rack do not provide the fault tolerance of replicas across independent infrastructure. When planning RPO, evaluate **correlated failures**, not just replica counts.

## 20. When a New Leader Holds Uncommitted Entries from an Old Leader

Another scenario:

~~~text
A old leader:
    committed indices 1..40
    uncommitted entries 41,42

B new candidate:
    committed indices 1..40
    uncommitted different entry 41 (depending on history)
~~~

A safe consensus protocol reconciles uncommitted log tails via term/index matching, potentially **truncating/overwriting uncommitted entries** while keeping every committed entry intact.

### 20.1. What Might Clients See?

If a client received an ACK under a **local-append-only contract**, it might believe entry 41 succeeded and later lose it after failover. If clients only receive ACKs after majority commit, uncommitted entry 41 was never promised durable under that contract.

### 20.2. Internal Logs Are Not Always Final Business Event Streams

An uncommitted entry can appear in a follower's log without becoming a final business event. Never treat "a log record existed on one node" as proof an Order is CONFIRMED.

### 20.3. Log Compaction/Snapshots Must Preserve the Committed Prefix

Consensus KV stores snapshot state and compact old logs. Safety relies on snapshots capturing committed entries and retaining accurate log/term metadata. Never delete logs or snapshots manually just because "nodes caught up."

## 21. Reconfiguration, Maintenance, and Rolling Restarts

Failover is not caused solely by crashes. Operators routinely:

- Restart/upgrade nodes.
- Perform maintenance on an availability zone.
- Drain a leader and transfer leadership.
- Add/remove replicas.
- Move partitions across nodes.
- Change write concerns or replication factors.

### 21.1. Maintenance Order Matters

With a 3/5 quorum, never take three voting members offline at once and expect strong writes to continue. Check currently healthy nodes, committed/applied lag, and topology placement before each step.

### 21.2. Planned Switchover Differs from Unplanned Failover

In a planned switchover, systems can cleanly pause writes, wait for followers to catch up to the promised checkpoint, transfer epoch/leadership, and update routing. This reduces unknown outcomes compared to sudden crashes, yet still requires protocol verification.

### 21.3. Retries During Leader Transitions

Clients can send commands mid-routing-switch. A command may commit on either the old or new leader depending on timing. `commandId` and fencing logic must ensure a single intent never applies twice.

### 21.4. Never Edit Membership Metadata Manually

If consensus requires membership changes via committed reconfiguration commands, hand-editing config files per host can produce incompatible quorums. Use official admin commands and consult docs for your exact version.

## 22. Failover and Multi-Record Transactions

A transaction containing:

~~~text
BEGIN
    UPDATE Inventory(SKU-A)
    INSERT Order(O-100)
    INSERT Outbox(OrderCreated:O-100)
COMMIT
~~~

If failover strikes mid-commit, the question is not just **whether all three mutations exist on the new leader**, but **whether the transaction committed atomically, where the commit decision was durably logged, and what state readers see**.

### 22.1. Distributed Transaction Coordinators Can Fail

In cross-shard transactions, a coordinator can crash after some participants prepared. Recovery must resolve commit/abort per protocol; never commit one shard on a new leader while forgetting the rest.

### 22.2. Per-Shard Quorums Do Not Create Global Atomicity

The Order shard may commit its write and the Inventory shard may commit its write, yet two independent commits do not form one atomic transaction. All-or-nothing requires product-supported transaction orchestration/2PC protocols or workflow redesign.

### 22.3. Strong Write Concern Does Not Strengthen Isolation

Majority durable ACKs protect data across certain failovers. They **do not prevent write skew**, app-layer lost updates, or split transactions across services. Atomicity/isolation and durability are orthogonal axes.

### 22.4. Transaction Callbacks Can Retry

Some SDKs automatically retry transactions on conflicts or failovers. Never call payment gateways or send emails inside callbacks that can execute multiple times. Use outboxes and idempotent consumers.

### 22.5. Unknown Commit Results

A transaction can commit durably before the coordinator/leader dies prior to sending the client response. Applications need stable `transactionId`/`commandId` values and outcome lookup. Never assume timeout equals rollback.

## 23. Reading After Failover: Writes Survive, Yet Results Still Look Old

A client gets an ACK for Order version 8. After failover, a GET returns version 7. At least three possibilities must be checked:

1. **The write never committed within the promised scope** and rolled back/dropped.
2. **The write committed**, yet the GET hit a lagging follower/replica/index.
3. **The client routed wrongly** to a stale node, cache, or un-caught-up region.

One GET response alone is insufficient proof.

### 23.1. Read from an Authoritative Source

To verify durable commits, read with consistency/read concern matching the post-failover contract, reconciling via `commandId`/version.

### 23.2. Linearizable Reads Require Protocol Support

In consensus groups, strong reads verify current leadership and sufficiently fresh commit indexes (via safely implemented read-index/lease protocols). Reading any arbitrary follower's state machine is not linearizable.

### 23.3. Read-Your-Writes Across Reconnects

Session tokens/causal context can be dropped on reconnects or load-balancer instance switches. If the API promises session consistency, preserve and pass context properly; never assume "still logged into the same account" preserves DB causal sessions.

### 23.4. Async Search/Indexes

A Search API missing Order v8 may simply reflect eventual projection lag. Check the source Order first, then check CDC/outbox/consumer lag. Never "repair the source" just because search is behind.

## 24. RPO, RTO, and Choosing Write Levels per Workload

**Recovery Point Objective (RPO)** is the maximum acceptable data loss. **Recovery Time Objective (RTO)** is the target time to restore service.

| Data | Common Requirement | Evaluation Guidance |
|---|---|---|
| Catalog cache | Rebuildable, tolerates staleness | Local replicas/caches and revalidation |
| Temporary cart | Partial loss may be acceptable per product | Real durability and recovery UX |
| Inventory reservation | Must not oversell after confirmed hold | Strong conditional writes, durable authority |
| Confirmed order | Must survive covered failures | Proper write ACK/replication/failover |
| Payment/ledger | No duplicate charges or lost settlements | Durable ledger + idempotency + reconciliation |
| Analytics events | Replayable from durable source | Durable upstream logs, coordinated checkpoints |

### 24.1. RPO by Write Count or Time Window

A service may document potential loss of recent data during a regional disaster in async mode. Never deduce "at most 1 second lost" purely from a 1-second sync interval without checking backlogs, networking, and failover modes.

### 24.2. RTO Must Include Business Readiness

~~~text
Detection time
  + Election time
  + Log catch-up / apply
  + Routing refresh
  + Client retries and reconciliation
  + Warm-up / checks
  = end-to-end recovery duration
~~~

A leader elected while strong reads hang or checkouts fail with `NOT_LEADER` has not yet achieved RTO.

### 24.3. Low RPO Can Raise Latency or Lower Availability

Waiting for durable majority/remote regions adds coordination, raising p99 latency. During partitions, nodes lacking quorum stop committing strong writes. That is an intentional trade-off for critical data.

### 24.4. Not Every Endpoint Needs the Same Level

Search can serve cached copies labeled `asOf`; `ReserveStock` needs authoritative commits or `PENDING` states rather than pretending stock is held. Pick the right contract per operation.

## 25. Metrics to Monitor Before and After Failover

| Group | Metric / Field | Meaning |
|---|---|---|
| Election | Term/epoch, leader changes, election duration | Is flapping or repeated election occurring? |
| Quorum | Eligible voters, quorum health, missed heartbeats | Is commit authority intact? |
| Replication | Follower log lag, last appended index | Which replicas lag? |
| Commit | Committed index/sequence, commit lag | Which writes are committed? |
| Apply | Applied index, state machine lag | How ready are strong reads? |
| Durability | Journal/fsync latency, durability failures | Are replica ACKs truly durable? |
| Write ACK | Counts by write concern/durability level | What are clients promised? |
| Read | Strong/weak read latency, stale-read incidents | Are stale reads happening post-failover? |
| Client | `NOT_LEADER`, timeouts, unknown outcomes, retries | Routing and idempotency health |
| Topology | Replica spread per AZ/region | Correlated failure risk |
| Data | Reconciliation gaps, rollbacks, invariant violations | Were any ACKed writes lost? |
| Catch-up | Snapshot transfer, log replay time | When is redundancy restored? |
| Recovery | Observed RTO, RPO, restored write counts | Compare against SLOs/fault models |

### 25.1. Distinguish Lag from Data Loss

`committedIndex=100` on source and `appliedIndex=98` on a follower is not data loss — the follower may still be applying logs. Yet if post-failover authoritative history stops at 98 after a client already received a committed ACK at 100, investigate protocol/config/contract violations immediately.

### 25.2. Alert on Thin Redundancy

A cluster sitting at bare minimum quorum still serves, yet one more failure stops writes. Alert on **approaching quorum loss** and replacement/catch-up progress, not merely `database up`.

### 25.3. Log ACK Evidence per Command

For tests and critical flows, record `commandId`, reply status, durability settings, and timestamps/sequences where exposed. Never rely on client clocks alone for authoritative commit ordering.

### 25.4. Avoid Logging Sensitive Payloads

Failover traces never need full payment cards, passwords, or session tokens. Record IDs, terms, indexes, outcomes, and sanitized metadata per security policy.

## 26. Fault Injection: Proving ACKed Writes Survive Failover

Proper tests generate identifiable workloads for verification:

~~~text
For each write:
    commandId = unique stable identifier
    record whether API returned successful ACK
    record acknowledgment/durability mode

Inject failure at selected point.

After cluster recovers:
    read authoritative state
    compare acknowledged commands
    classify unknown commands separately
~~~

### 26.1. Test 1 — Leader Dies After Local ACK

Issue writes with local ACK weaker than majority (if supported by product/harness), kill leader before followers catch up. Observe whether writes survive election. Goal: **understand the risk window**, not assuming every run loses writes.

### 26.2. Test 2 — Leader Dies After Majority Commit

Write using ACKs documented as majority-committed/durable under the fault model. Once ACKed, kill the leader and recover with remaining quorum. Reconcile all ACKed commands. Any loss points to config, storage, test harness, or serious bugs.

### 26.3. Test 3 — Lost ACK After Commit

Let the database commit, then drop the network response to the client. The client must keep the stable `commandId`, look up the committed outcome, and never create a duplicate business action.

### 26.4. Test 4 — Old Leader Still Alive Yet Partitioned

Create a minority partition stripping the old leader of authority, electing a new leader on the majority side per protocol. Send writes directly to the old leader and verify **fencing/terms** block unauthorized strong write ACKs.

### 26.5. Test 5 — Stale Follower Considered as Candidate

Slow down replication to one follower, then trigger a controlled failover. Verify election rules block candidates missing committed history from winning.

### 26.6. Test 6 — Follower Has Logs Yet Unapplied

Induce apply lag. Verify strong reads post-failover never return pre-commit state if disallowed by contract, and observe when traffic opens.

### 26.7. Test 7 — Membership Changes

In test environments, add/remove voting members via official procedures and trigger crashes/failovers across transition points. Verify quorum continuity and committed write preservation.

### 26.8. Test 8 — Cross-Region Outages

In multi-region topologies, issue commands with regional ACKs and, where available, stronger cross-region ACKs. Simulate source region loss within permitted fault models. Measure RPO/RTO **separately per mode**.

### 26.9. Test 9 — Redis / Async Primary–Replica

Induce controlled replica lag, write to primary, and trigger promotion. Read back state on the new primary; quantify loss windows per ACK/persistence/replication config.

### 26.10. Test 10 — Leaderless Read/Write Quorums

Test N/R/W on active topologies, injecting network delays, concurrent writes, simulated clock offsets if supported, and repair. Never test `R+W>N` arithmetic alone while ignoring conflict resolution.

### 26.11. Test 11 — Clients Holding Stale Routing

Keep connection pools pointed at the old leader post-election, issuing writes with old/new `commandId`s. Verify drivers detect term/`NOT_LEADER`, refresh routes, and avoid duplicating business mutations on retry.

### 26.12. Test 12 — Backup Restore After Incidents

Restore snapshots/backups and archived logs to a point in time, verifying zero log-chain gaps, no policy-violating resurrection of deleted sensitive data, and consistent committed command order. Live WALs never replace independent backups.

### 26.13. Test Only in Authorized Environments

Never kill production leaders, sever customer networks, fill disks, or delete live WALs just to verify CAP. Use approved staging/chaos environments with synthetic data, guardrails, rollback plans, and observability.

## 27. JUnit Skeleton: Verifying ACKed Writes

An adapter:

~~~java
public interface FailoverTestAdapter {
    void resetNamespace(String namespace);

    // Must use the configured write concern/durability of the target DB.
    WriteTestResult put(
        String namespace,
        String commandId,
        String key,
        String value
    );

    void failCurrentLeaderAndRecover();

    // Must read authoritative committed state after recovery.
    String authoritativeGet(String namespace, String key);
}

public enum WriteTestResult {
    ACK_COMMITTED,
    KNOWN_REJECTED,
    UNKNOWN_OUTCOME
}
~~~

Test skeleton:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.util.LinkedHashMap;
import java.util.Map;

class AcknowledgedWriteFailoverTest {
    private final FailoverTestAdapter db =
        TestEnvironment.failoverAdapter();

    @Test
    void acknowledgedCommittedWritesSurviveSupportedLeaderFailure() {
        String namespace = "failover-test-314";
        db.resetNamespace(namespace);

        Map<String, String> committed = new LinkedHashMap<>();

        for (int i = 0; i < 200; i++) {
            String key = "order-" + i;
            String value = "confirmed-v1";
            String commandId = "cmd-" + i;

            WriteTestResult outcome =
                db.put(namespace, commandId, key, value);

            if (outcome == WriteTestResult.ACK_COMMITTED) {
                committed.put(key, value);
            }
            // UNKNOWN_OUTCOME must be reconciled separately.
        }

        db.failCurrentLeaderAndRecover();

        for (var entry : committed.entrySet()) {
            assertEquals(
                entry.getValue(),
                db.authoritativeGet(namespace, entry.getKey())
            );
        }
    }
}
~~~

**Code limitations:** `TestEnvironment` is a hypothetical fixture. `ACK_COMMITTED` must genuinely map to an ACK contract protecting against the injected fault; never assign that label if the adapter only waits for local writes. `failCurrentLeaderAndRecover` must trigger the right failure model and wait for cluster readiness. This skeleton omits detailed concurrency, timeout handling between checks and crashes, cleanup, secrets, and fault-injection permissions; teams must supply those.

### 27.1. Keep the UNKNOWN Set Separate

A command timing out before ACK may **have committed**. Never put it into "definitely lost" or "definitely uncommitted." Look it up by `commandId` and classify accurately.

### 27.2. Never Count Total Records Alone

If 200 ACKs occurred and 200 records remain post-failover, some old keys might have vanished while others duplicated, leaving the count identical. Reconcile **every `commandId`, key, version, and expected state**.

### 27.3. Verify Topology and Fault Model

Restarting a single node proves nothing about majority election guarantees. Record deployment ID, replication factor, voting members, failure domains, write concern, and the read API used for reconciliation.

### 27.4. Passing Tests Do Not Replace Protocols

A hundred passing runs are valuable yet cannot exhaust every distributed schedule. Combine product docs, formal guarantees, config evidence, and fault testing.

## 28. Case Study: Order Confirmed, Yet Shows PENDING After Failover

Initial state:

~~~text
Order O-100:
    status = PENDING
    version = 7
~~~

Client sends `ConfirmOrder(commandId=C-9001)`. Server returns success, yet after leader failover the UI shows PENDING.

### 28.1. Step 1 — Identify the Read Path

Is the UI reading the Order source, a follower, a cache, or search? What is its read consistency? Is there a session token? Check committed state at **the authoritative source** before calling it a rollback.

### 28.2. Step 2 — Check the Write ACK Contract

Which setting did the write use: leader-only, journal, majority, or regional durability? At what milestone did the transaction commit? Are logs/receipts/operation IDs available?

### 28.3. Step 3 — Inspect the Election

Did the old leader die or merely partition? What committed log index/term does the new node hold? Did the product report any rollback/reconciliation? Was there a membership change or forced promotion?

### 28.4. Step 4 — Classify the Findings

| Observation | Likely Cause | Next Step |
|---|---|---|
| Source committed v8, UI cache v7 | Stale read model | Inspect lag/invalidation |
| New source v7, old leader only ACKed local v8 | Configured risk window | Review RPO/write concern |
| New source v7 despite valid committed ACK in fault model | Serious violation or misconfigured test/setup | Investigate immediately and preserve evidence |
| Client timed out, source holds v8 | Lost response after commit | Return prior outcome via `commandId` |
| Two sources accepted conflicting writes | Split-brain/fencing failure | Fence stale traffic, audit elections/epochs |

### 28.5. Step 5 — Never Blindly "Replay Missing Orders"

If Order v8 is absent, blindly re-sending `ConfirmOrder` can replay external effects like payments or emails. Retry only after verifying the outcome and ensuring idempotent commands. For Payments, reconcile with the gateway by `paymentId`.

### 28.6. Step 6 — Audit the Full Incident Window

Audit all commands ACKed around the failover window, not just O-100. If multiple acknowledged writes rolled back, bound the time window and business impact before remediating.

## 29. Case Study: Leader Changes Yet Committed Writes Stay Intact

A key–value store using consensus for reservations:

~~~text
T0: committed index = 100.
T1: CreateReservation(R-9001), entry index=101.
T2: majority commits 101, client receives ACK.
T3: leader A dies.
T4: leader B is validly elected in a new term.
T5: B applies index 101 and serves reads.
T6: GET Reservation R-9001 -> RESERVED.
~~~

Safeguards at work:

- The entry met **commit conditions** before ACK.
- Election quorums and eligibility preserved **committed history**.
- Old leader was **fenced**.
- B applied or served reads per protocol without returning pre-101 state when clients requested linearizable/session guarantees.
- Client retries reused the same `reservationId`.

### 29.1. What If B Has Not Applied Entry 101 at T4?

It may catch up/apply before serving fresh reads. Never treat brief apply delay as a lost entry.

### 29.2. What If a Client Reads from Weaker C?

C may not have applied yet and return older values if the API permits stale reads. That reflects read-consistency configuration, not deleted committed logs.

### 29.3. What If R-9001 Also Triggers Payment?

Quorum commit on Reservation does not automatically ensure Payment capture succeeded. The workflow still needs outboxes, idempotent `paymentId`s, and separate durable state.

## 30. Common Misconceptions

### "Three replicas guarantee ACKed writes are never lost"

False. ACKs can precede replication, replicas may lack durability, and elections may pick nodes without the write if configured weakly.

### "Leader appended to log means committed"

False. Entries on the leader alone can be discarded after failover unless protocol commit rules are met.

### "Replica with highest log index is always best leader"

False. Terms, log freshness, and committed prefixes per election protocol all matter.

### "Majority intersection alone guarantees safety"

Insufficient. Election/commit rules, durability, safe membership transitions, and fencing are also required.

### "New leader elected means recovery is complete"

Insufficient. Commit/apply progress, read readiness, routing, reconciliation, and business functionality must also recover.

### "Replica ACK means fsync"

Never assume. Read exact ACK/durability semantics.

### "Witnesses/arbiters hold a copy of data"

Do not assume. Voting members need not store application data.

### "W=QUORUM makes every read linearizable"

False. Leaderless quorums face limits from clocks, conflicts, sloppy quorums, and repair.

### "Old leader missed heartbeats so it must be dead"

False. It may be partitioned or paused; fencing/terms are mandatory.

### "Two leaders accepting writes + last-write-wins preserves invariants"

False. Acknowledged writes can vanish, inventory can oversell, and invalid state transitions occur.

### "Majority committed means every follower applied it"

False. Commit index and applied index are distinct checkpoints.

### "Stale read from a follower proves write loss"

False. It may be replica lag or a weak read mode.

### "Majority read concern equals linearizable read"

Never assume. Read the product's exact definitions.

### "Local durable ACK survives permanent leader loss"

False if the write never reached the newly elected source.

### "Replicated within one AZ survives region loss"

False. Different failure domains.

### "Election quorum and data quorum are always the same number"

Not necessarily, especially with witnesses/arbiters and custom configs.

### "Manual membership edits do not affect committed history"

False. Uncoordinated reconfiguration breaks quorum continuity.

### "Timeout on COMMIT means transaction rolled back"

False. The client may merely have lost the post-commit ACK.

### "Retrying commands on a new leader cannot duplicate"

False. Consensus commits never replace business idempotency.

### "More replicas always lower RTO"

False. Check networking, topology, quorums, elections, and catch-up; extra replicas can add overhead.

### "Strong writes make every index/cache sync instantly"

False. Derived projections can remain asynchronous.

### "Fast RTO automatically implies zero RPO"

False. Recovery speed and data loss bounds are separate objectives.

### "Killing a process proves power-loss durability"

False. OS page caches and disks survive process kills.

### "Backups guarantee ACKed writes never get lost"

Backups have intervals/retention; they do not replace quorum commits for recent writes and need log chains/restores to bound RPO.

## 31. Workflow for Choosing and Verifying Failover Configurations

1. **Classify data and the cost of losing ACKs.** Orders, ledgers, carts, and caches have different stakes.
2. **Write the fault model.** Process crash, host failure, permanent node loss, AZ/region outage, network partition.
3. **Set RPO/RTO.** Specify exactly which failures they cover rather than generic "zero loss."
4. **Diagram topology.** Data replicas, voting members, witnesses, AZs, regions, partitions.
5. **Inspect write ACK contracts.** Local accepted, durable log, replica/quorum commit per product.
6. **Inspect election eligibility.** Who can win, and how log/term/priorities are checked?
7. **Inspect fencing.** How old leaders/workers are blocked via epochs/terms/leases.
8. **Inspect state recovery.** Committed vs. uncommitted logs, truncation, replay, apply, catch-up.
9. **Inspect read consistency.** Primary/secondary, sessions, linearizable, and stale modes.
10. **Verify membership changes.** Safe rolling restarts, member removal/replacement.
11. **Verify cross-region behavior.** Sync/async replication, conflict modes, data residency.
12. **Design `commandId`/idempotency.** Retries after timeouts and failovers must never duplicate.
13. **Reconcile downstream.** Outboxes, CDC, indexes, payments, event ordering.
14. **Run fault injection.** Pre/post-commit ACKs, leader loss, minority partitions, lagging replicas.
15. **Measure p95/p99 and recovery.** Election duration, write latency, apply lag, observed RTO/RPO.
16. **Document configs and limits.** Versions/SDKs/options/failure domains and explicit non-guarantees.

### 31.1. Contract Profile Template

~~~yaml
workload: confirmed-order-write
businessInvariant:
  - "a successfully confirmed order must remain queryable"
  - "retries must not create duplicate charges"

deployment:
  product: "<database/service>"
  version: "<engine/SDK version>"
  topology: "<replicas, voters, witnesses, partitions>"
  failureDomains: "<AZ/region layout>"

write:
  api: "<specific write/transaction API>"
  acknowledgment: "<precise commit/durability condition>"
  transactionScope: "<item/partition/multi-shard>"

failover:
  electionProtocol: "<documented mechanism>"
  leaderEligibility: "<log/term and candidate rules>"
  fencing: "<epoch/term/lease enforcement>"
  uncommittedEntryBehavior: "<rollback/truncation rules>"
  knownFaultModel: "<failures the contract covers>"
  regionRpo: "<supported regional disaster contract>"

client:
  commandId: "stable across requests and retries"
  timeoutBehavior: "reconcile unknown commit"
  readAfterFailover: "<authoritative consistency mode>"

evidence:
  docs: ["<versioned official references>"]
  configSnapshot: "<safe configuration reference>"
  failoverTest: "<report/run ID>"
  owner: "<team>"
~~~

Never fill `<...>` placeholders with guesses. A technical contract holds value only when every clause cites evidence from **product docs, deployed configs, and fault-model tests**.

## 32. Practice Exercises

### Exercise 1 — Leader-Only ACK

Cluster A/B/C; leader A ACKs a write after local durable persistence before replicating. A dies permanently; B becomes leader. Is the client's ACKed write guaranteed to survive? Distinguish process restart vs. permanent node loss.

### Exercise 2 — Majority Commit and Election

N=3, write E42 committed on A/B. A dies; B/C survive. Explain why quorum overlap helps and why the election protocol must still prevent C (lacking E42) from winning if log rules are unmet.

### Exercise 3 — Last Appended vs. Committed

Replica A has `lastIndex=108, commitIndex=105`; B has `lastIndex=107, commitIndex=105`. Can you elect a leader solely by `lastIndex`? Explain the roles of terms, committed prefixes, and uncommitted entries.

### Exercise 4 — Five-Node Quorum

N=5, majority=3. A write committed on A/B/C, then A/B die. C/D/E remain. Analyze election and durability. If C also dies, why can D/E not continue strong commits in this model?

### Exercise 5 — Arbiter/Witness

Two data nodes A/B and arbiter C. A ACKs a local write before reaching B, then dies permanently. B+C elect a leader. Does voting quorum recover the write? Distinguish voting quorum vs. data-bearing quorum.

### Exercise 6 — Network Partition with Zombie Leader

Leader A is partitioned without dying; B/C elect B. Thirty seconds later A reconnects and sends mutations with its old token. Design terms/epochs/fencing to prevent two authoritative writers.

### Exercise 7 — Unknown Commit Outcome

Client sends `ReserveStock(commandId=R-9001)`; leader majority-commits and dies before ACKing. Client times out. Design reconciliation against the new leader, idempotency, and `PENDING` status when still unresolved.

### Exercise 8 — Local Durability vs. Region Outage

A write is durable on three nodes inside Region A; Region B holds an asynchronous copy. Region A fails totally before B receives it. How should this mode's RPO be described? Why do multiple AZs inside A not yield multi-region RPO=0?

### Exercise 9 — Leaderless QUORUM

With N=3, R=2, W=2, explain quorum overlap and at least four reasons you cannot deduce absolute linearizability, including clock skew, concurrent writes, hinted/sloppy quorums, and membership changes.

### Exercise 10 — Read Lag After Failover

Order version 8 committed. The new leader holds the log yet its state machine has applied up to version 7. A follower GET returns v7. How do you distinguish visibility lag from data loss and design contract-compliant strong reads?

### Exercise 11 — MongoDB

Compare failover risks between primary-only write ACK and majority write concern in an appropriate topology. Which journaling, election, read concern, and rollback semantics must be checked before promising durability?

### Exercise 12 — Cassandra/ScyllaDB

In a two-datacenter cluster, write at `LOCAL_QUORUM` in DC1 then read `ONE` in DC2 during slow replication. What can be seen? Why does this differ from leader election and not automatically form a linearizable transaction?

### Exercise 13 — Redis

Primary ACKs a Stock decrement before the follower receives it. Primary dies and follower is promoted. Explain the loss window, persistence/replication-wait roles, and why atomic scripts alone do not protect business commands across failover.

### Exercise 14 — Reconfiguration

Quorum shifts from N=3 to N=5. Explain why two independent quorum configs can be dangerous if reconfiguration skips protocols, and propose a verification process for rolling restarts/adding nodes.

### Exercise 15 — Protecting ACKed Writes

Build an integration-test harness storing `commandId`s of committed-ACK writes, kill the leader in test, await failover, and reconcile every key/version. Separate unknown outcomes cleanly.

### Exercise 16 — CAP and RTO/RPO

A system rejects strong writes in a minority partition yet serves stale local reads. Analyze consistency/availability **per operation**, then explain how to measure RTO and RPO once networking heals.

### Exercise 17 — Cross-Shard Transactions

Order lives on shard X, Inventory on shard Y. Each shard has its own majority commit without a spanning transaction. Explain why two majority ACKs do not create an atomic checkout, and propose a transaction coordinator or saga.

### Exercise 18 — Investigation Scenario

Post-failover, Search misses Order O-100 despite a client ACK. Build a decision tree separating source data loss, stale read replicas, async index lag, wrong routing, and unknown commits; list logs/metrics to gather.

### Exercise 19 — Failure-Domain Placement

N=5 places three replicas in Region A and two in Region B. Evaluate leader election upon losing A, losing B, and partitioning A/B. If RPO=0 is required on total Region A loss, how must architecture/quorum change?

### Exercise 20 — Per-Workload ACK Decisions

Given four workloads — cache, replayable analytics ingest, confirmed orders, and payment ledger — build a table of ACK/durability/replication choices, failover behavior, idempotency, and backup/PITR under a defined fault model; state latency trade-offs.

---

**Conclusion:** Safe failover is more than electing a new node and shifting traffic. What matters is **which writes were acknowledged to clients, which committed and persisted durably per protocol, which replicas qualify to lead, and how old leadership is fenced**. A write ACKed at the leader before replication can vanish if the leader dies permanently; conversely, a properly designed consensus quorum preserves committed history across leader elections within its published failure model. Quorum intersection must pair with **log freshness, terms/epochs, fencing, durability, and safe reconfiguration**. For leaderless replication, analyze R/W, version reconciliation, and repair separately without inferring linearizability from the word quorum. Finally, **a lost ACK can hide a successful commit**, so clients need stable `commandId`s, idempotency, and reconciliation. A system truly meets business needs only when **RPO, RTO, consistency, transaction scope, and failover behavior are defined per operation and verified through appropriate fault injection**.
