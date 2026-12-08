# Synchronous and Asynchronous Replication and Latency vs. Data-Loss Trade-offs

## 1. Why Do Distributed Systems Need Data Replication?

A critical service generally cannot rely on a single machine. Machines can fail, disks can lose data, and data centers can lose connectivity or require maintenance. **Replication** maintains multiple copies of the same data across different processes, machines, or geographic regions.

Replication supports:

- **Availability**: another copy can continue serving when one node fails.
- **Durability**: acknowledged written data can survive the failure of a node or device.
- **Read scalability**: multiple replicas can share read load.
- **Disaster recovery**: copies in another region help recover if an entire site fails.

However, maintaining multiple copies raises a key question: when a client writes data to the primary node, to what extent must the system wait for other replicas to receive or store the data before returning success?

Two common approaches:

- **Synchronous replication**: a write is acknowledged only after meeting acknowledgment conditions from one or more replicas per policy.
- **Asynchronous replication**: the primary node can acknowledge a write before other replicas receive or store the change.

This difference creates a trade-off between latency, continued availability during network failures, and the amount of data that could be lost if the primary node crashes.

This topic belongs to the Distributed Foundations chapter of Computer Science System Foundations. It connects replication, network latency, logs, consistency, quorums, failover, and fault tolerance to explain what is actually guaranteed when a system reports that data was written successfully.

## 2. Leader and Follower Model

A common model uses one leader (primary) node accepting writes and one or more follower (replica) nodes receiving changes from the leader.

~~~mermaid
flowchart TD
    C["Client"] --> L["Leader / Primary"]
    L -->|"Log or data changes"| F1["Follower A"]
    L -->|"Log or data changes"| F2["Follower B"]
    L -->|"Log or data changes"| F3["Follower C"]
    F1 --> R["Read from replica (if policy allows)"]
    F2 --> R
    F3 --> R
~~~

In this model:

- Clients send writes to the leader.
- The leader determines change ordering and typically records changes in a write-ahead log (WAL) or replication log.
- The leader sends logs or change data to followers.
- Followers receive, durably write, or apply changes per protocol.
- The client receives a success response at a defined acknowledgment point.

Followers can serve reads to offload the leader, though reading from a follower may return stale data if replication lags behind. A system must define when reading from replicas is allowed and what consistency level is provided.

Leader/follower is only one model. Some systems use multi-leader, leaderless replication, or consensus protocols where multiple replicas participate in commit decisions. Those models have different conflict and acknowledgment rules.

## 3. Lifecycle of a Write Operation

A write operation in a replicated system typically passes through multiple milestones:

1. Client sends write request.
2. Leader validates, executes the transaction, or generates a log record.
3. Leader writes the log to memory or local storage.
4. Leader sends the log record to replicas.
5. Replicas receive data, and may write to durable logs and/or apply changes.
6. The protocol's commit/ACK condition is reached.
7. Leader returns response to client.

Not every system executes steps in this exact order. Some databases ship logs before commit; some storage systems acknowledge after replicas flush logs; some systems record at a quorum before updating readable state.

It is crucial to distinguish the milestones:

- **Sent**: data has been transmitted onto the network.
- **Received**: replica received data into memory.
- **Persisted / flushed**: data has been written to the storage layer the system considers durable.
- **Applied**: changes have been applied to readable data structures.
- **Committed**: the protocol determined the change satisfied commit conditions.
- **Acknowledged**: client received a success response.

These milestones are not synonymous. A replica receiving a log does not guarantee it flushed to disk; flushing a log does not guarantee it applied to indexes; a client timeout does not prove the transaction did not commit.

## 4. Synchronous Replication

With synchronous replication, the leader waits for an acknowledgment condition from replicas before confirming the write to the client.

Simple example with one leader and one follower:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: Write transaction T
    L->>L: Generate and write WAL
    L->>F: Send WAL record T
    F->>F: Receive and flush WAL
    F-->>L: ACK durably stored
    L->>L: Commit per policy
    L-->>C: Success
~~~

In this example, the client receives success only after the follower confirms durable log storage. If the leader fails after replying, the follower already holds the log needed to continue or recover the transaction per protocol.

### 4.1. Acknowledgment Conditions Must Be Defined

The word "synchronous" can mean different things across products:

- Waiting for a follower to receive bytes into RAM.
- Waiting for a follower to write logs into the OS page cache.
- Waiting for a follower to flush logs to storage.
- Waiting for a follower to apply changes to data.
- Waiting for a sufficient number of replicas or a quorum to confirm.

The mode name alone does not reveal exact durability guarantees. Read the database, message broker, or storage documentation to know which milestone an ACK represents.

### 4.2. Benefits

- Reduces the window of losing acknowledged data if the leader fails.
- Can ensure replicas are sufficiently up to date to become leader under failover rules.
- Supports stronger consistency levels when combined with proper election and commit protocols.
- Reduces the chance of a client reading back successfully written data only to find it missing on a promoted node.

### 4.3. Costs

- Higher write latency because of waiting on network and replica processing.
- One slow replica can prolong commit times if policy requires waiting on that replica.
- Disconnections can cause writes to block or fail.
- The system must handle timeouts, retries, and uncertain outcomes.
- Cross-region distances increase round-trip times considerably.

Synchronous replication does not automatically keep the entire system always available. When confirmation conditions cannot be met, the system may have to reject writes to preserve consistency or durability guarantees.

## 5. Asynchronous Replication

With asynchronous replication, the leader can respond to the client immediately after the write meets local conditions, while sending or applying changes on followers continues in the background.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: Write transaction T
    L->>L: Write and commit locally
    L-->>C: Success
    L-)F: Send WAL/log T afterward
    F->>F: Receive, store, and apply T
~~~

The client receives a response sooner because it does not wait for followers. However, if the leader fails after replying and before followers receive the log, changes may be lost when failing over to a follower.

### 5.1. Benefits

- Usually lower write latency because no round trip to replicas is waited on.
- Writes can proceed while a follower is temporarily disconnected.
- Well-suited for distant replicas or disaster recovery targets.
- Leader can batch and ship logs more efficiently.

### 5.2. Costs

- There is a window where data is acknowledged yet lacks another copy.
- Replicas can lag, causing read queries to return stale data.
- Failover can lose a portion of logs not yet received by replicas.
- Applications must handle read-after-write and retries carefully.

Asynchronous replication does not mean data will definitely be lost. It means the system accepts a window during which other copies are not guaranteed to hold the latest changes.

## 6. Latency Trade-offs

In synchronous replication, clients typically wait an extra amount of time for transmission and processing at replicas. A simple estimate:

\[
T_{ack} \approx T_{local} + RTT_{replica} + T_{replica\_flush} + T_{coordination}
\]

Where:

- \(T_{local}\): time for the leader to process and write logs locally.
- \(RTT_{replica}\): network round-trip time between leader and replica, depending on measurement.
- \(T_{replica\_flush}\): time for the replica to persist durably.
- \(T_{coordination}\): extra acknowledgment, commit, or consensus overhead.

This is an estimation model, not an exact formula for every system. Some stages can overlap; some systems use pipelining or group commit.

### 6.1. Same-Region vs. Cross-Region Example

Suppose:

| Component | Same Data Region | Different Geographic Regions |
|---|---:|---:|
| Leader processing and log write | 2 ms | 2 ms |
| RTT to replica | 1 ms | 70 ms |
| Replica log flush | 2 ms | 4 ms |
| Other acknowledgment handling | 1 ms | 2 ms |
| Estimated total | 6 ms | 78 ms |

Numbers are illustrative only. Real networks vary, storage has tail latency, and systems may have multiple replicas. Still, the example shows that cross-region synchronous replication can raise write latency substantially.

### 6.2. Tail Latency and Slow Replicas

If policy requires every replica in a group to confirm, one replica with high p99 latency can pull up the leader's p99 write latency.

Some systems wait for a subset or quorum instead of every replica. This reduces dependence on the slowest node, but requires protocols ensuring proper quorum intersection and failover to prevent losing committed data.

### 6.3. Group Commit

Databases can batch multiple transactions into a single log flush. Rather than each transaction waiting for its own flush, multiple transactions are acknowledged together once the log batch is durable.

Group commit improves I/O efficiency and can reduce average cost per transaction. However, the first transaction in a batch may wait briefly for the batch to form.

## 7. Data Loss and RPO Trade-offs

**Recovery Point Objective (RPO)** is the maximum acceptable data loss after an incident, often expressed as a time interval of potentially lost data.

With asynchronous replication, if the leader acknowledges writes at time \(t_0\) while the follower only receives logs at \(t_1\), a leader failure in between can lose un-replicated writes.

~~~text
Time --------------------------------------------------------->

Leader:    W1 ---- W2 ---- W3 ---- W4 ---- crash
Client:    ACK    ACK    ACK    ACK
Follower:  W1 ------------ W2 ----------- (W3, W4 not arrived)

After failover:
          W1, W2 remain; W3, W4 may be lost
~~~

Replication delay can be measured by time, log bytes, or log position. Actual RPO depends on the log position of the newly promoted replica and surviving copies.

With synchronous replication, if ACKs are sent only after enough replicas flush logs and failover rules only promote replicas holding committed logs, the loss window for acknowledged writes can be narrowed dramatically. This guarantee still depends on the system's fault tolerance count, storage durability, and election protocol.

### 7.1. Conditional Zero RPO

A system may advertise zero RPO within a defined failure scope, such as one storage node failing while quorum survives. That does not mean data loss is impossible in every scenario.

Out-of-scope scenarios can include:

- Multiple nodes or an entire region failing simultaneously.
- Software bugs writing corrupt data replicated synchronously to all replicas.
- Operators accidentally deleting data or running bad migrations.
- Devices reporting flush completion without actually guaranteeing durability as assumed.
- Synchronous replicas misconfigured or dropped from quorum.

Replication does not replace backups, versioning, and disaster recovery plans.

## 8. Replication Lag

**Replication lag** is the delay between leader state and replica state. It can be expressed as:

- Time from leader commit to replica receipt.
- Time until the replica flushes logs.
- Log position gap or count of unapplied transactions.
- Delay from when a change occurred until queries on the replica see it.

These definitions are not identical. A replica may have received and flushed logs yet apply slowly; or have applied data while a lag metric measures a different log offset.

### 8.1. Causes of Lag

- Slow networks, packet loss, or outages.
- Followers lacking CPU, RAM, or I/O.
- Leader producing logs faster than followers can receive and apply.
- Large transactions or DDL taking followers long to process.
- Batch applies or checkpoints creating load spikes.
- Distant replicas with high RTT.
- Replicas rebuilding or catching up after offline periods.

### 8.2. Lag Can Rise and Fall

A follower may temporarily fall behind the leader and later catch up when load drops or apply speeds up. Track lag magnitude, rate of change, and duration.

Looking at a single point-in-time lag sample can mislead. For instance, 10 seconds of lag dropping rapidly differs from 10 seconds of lag climbing steadily.

### 8.3. Reading from Lagging Replicas

If an application writes to the leader and immediately reads from a follower, the result may not reflect the recent write. This is read-after-write inconsistency.

Approaches:

- Read from the leader for requests requiring read-your-writes.
- Attach a session or token indicating the committed log position; read from a replica only once it has applied up to that position.
- Use sticky routing for a window after writes.
- Wait for a replica to catch up with a clear timeout.
- Accept eventual consistency if business logic permits.

Never use fixed sleeps as a consistency guarantee. Lag varies with load and incidents.

## 9. Semi-Synchronous Replication

**Semi-synchronous replication** is a middle ground: the leader waits for at least one acknowledgment condition from one or a subset of replicas, without necessarily waiting for every replica.

For example, a system with three followers may require at least one follower to confirm log receipt or flush before the leader replies to the client. Remaining followers sync asynchronously.

The label "semi-sync" alone does not specify what the ACK guarantees. Some products wait only for replica data receipt, while others wait for log writes. Some products automatically fall back to asynchronous if no eligible replica responds within a configured timeout.

### 9.1. Benefits and Limitations

- Lower write latency than waiting on all replicas.
- Increases likelihood that at least one other copy received data before ACK.
- Can keep accepting writes when some replicas are unavailable.
- Not automatically equivalent to quorum commit or consensus.
- If falling back to async, data protection changes with runtime state.

When using semi-sync, monitor actual synchronization state rather than just initial configuration.

## 10. Quorum Replication

Some systems use quorums: a write or read operation requires participation from a specified count of replicas.

Suppose there are \(N\) replicas:

- \(W\): number of replicas needed to acknowledge a write.
- \(R\): number of replicas participating in a read.

In the simple model, the overlap condition is commonly expressed as:

\[
R + W > N
\]

This ensures the read replica set and write replica set share at least one member if both sets are chosen from the same \(N\) replicas.

Example with \(N=3\):

| Setting | Interpretation |
|---|---|
| \(W=2\) | Writes require two replicas to confirm |
| \(R=2\) | Reads query two replicas |
| \(R+W=4>3\) | The two sets overlap by at least one replica |

### 10.1. Quorums Do Not Automatically Guarantee Linearizability

The overlap condition is an important intuition, but insufficient on its own to prove all reads and writes are linearizable. The system also needs:

- Versioning or log ordering rules.
- Handling for concurrent writes.
- Rules for selecting the newest value and resolving conflicts.
- Commit protocols, leader epochs, or appropriate consensus.
- Handling for failed replicas, stale replicas, and reconfiguration.

A Dynamo-style system may use quorums yet still provide eventual consistency or session consistency, depending on its algorithm. A consensus system using majority quorums can provide stronger guarantees via term/epoch rules and commit indexes.

### 10.2. Majority Quorum

With \(N\) nodes, a majority is typically:

\[
Q = \lfloor N/2 \rfloor + 1
\]

With three nodes, majority is two; with five nodes, majority is three. Any two majorities within the same configuration overlap by at least one node.

In consensus protocols like Raft, replicating a log entry to a majority is not the whole story: commit conditions also tie to terms and protocol safety rules. Never lift a majority formula to build a custom commit mechanism while bypassing the rest of the protocol.

## 11. Synchronous Replication Is Not Synonymous with Consensus

Synchronous replication describes when a leader waits for replica confirmations. Consensus solves how multiple nodes agree on an order or value under failures and delayed messages.

A primary/standby database setup can replicate WAL synchronously yet still rely on an external failover mechanism to decide who gets to be primary. If two nodes are permitted to accept writes after a partition, split-brain can happen.

Consensus protocols such as Raft or Paxos add concepts:

- Term/epoch or ballot numbers to distinguish leader generations.
- Quorums to make decisions.
- Log ordering and commit indexes.
- Rules for electing leaders and preventing old leaders from continuing valid writes.

Synchronous replication may be part of a consensus system or database HA setup, but the two concepts do not replace each other.

## 12. Failover and Split-Brain Risk

**Failover** transfers serving duties from a failed leader to a chosen replica. This process must identify which replica is sufficiently up to date and stop the old leader from continuing to write.

~~~mermaid
stateDiagram-v2
    [*] --> PrimaryA
    PrimaryA --> DetectFailure: Missed heartbeat or failure
    DetectFailure --> ElectLeader: Check quorum and log
    ElectLeader --> PrimaryB: Election succeeded
    PrimaryB --> RecoverA: Node A returns
    RecoverA --> FollowerA: Resync under new epoch
~~~

### 12.1. Split-Brain

Split-brain happens when two nodes or two groups of nodes both believe they are valid leaders and accept writes simultaneously. This can create two diverging data histories.

To avoid it:

- Use quorums or an authoritative coordination mechanism.
- Bind leaders to monotonically increasing terms/epochs.
- Fence old nodes before new nodes accept writes when required by protocol.
- Use leases only when clocks, durations, and safety conditions are designed properly.
- Never allow two primaries to write to the same storage backend without locking/fencing.

### 12.2. Fencing

Fencing prevents an old node from continuing to mutate resources after leadership has transferred. It can use storage fencing, lease epochs, generation tokens, or appropriate infrastructure controls.

Merely detecting missed heartbeats from an old leader is insufficient to prove it has stopped. The network can partition while the old process keeps running.

## 13. Geographic Cross-Region Replication

Replication within the same rack or region typically has lower RTT than replication across geographic regions. Consequently, architectures often distinguish:

- Synchronous replicas within the same region to survive node or rack failures.
- Asynchronous replicas to a distant region for disaster recovery.
- Independent backups to recover from logical errors or accidental deletes replicated to replicas.

### 13.1. Why Not Synchronize Every Region?

If every write must wait for confirmation from a region tens or hundreds of milliseconds away, user latency rises and write availability drops when cross-region links fail.

A system may choose:

- Synchronous writes within a local region for durability against local failure scopes.
- Asynchronous shipping to a DR region to keep latency low.
- Accepting a non-zero RPO for full-region disasters if business requirements allow.

This choice is driven by RPO, RTO, latency, and cost; there is no single universal configuration for every service.

### 13.2. RTO

**Recovery Time Objective (RTO)** is the target duration to restore service after an incident. RPO measures potential data loss; RTO measures how long the service may be down or degraded.

A system with near-zero RPO can still have a long RTO if failover, data verification, or infrastructure recovery takes a long time.

## 14. Replication in Databases

Databases typically replicate change logs rather than resending the entire database after every transaction.

### 14.1. Write-Ahead Log

A WAL records changes sequentially before corresponding data pages are written to their final locations. Replicas can receive the WAL and replay it to reconstruct state.

~~~text
Client transaction
       |
       v
Primary database
       |
       +--> WAL record
                |
                +--> Local durable log
                |
                +--> Send to replica
                          |
                          v
                     Replica WAL
                          |
                          v
                     Replay / apply
~~~

### 14.2. Shipping, Receiving, Flushing, and Replay

In databases, one can distinguish:

- Log generation: primary produces WAL records.
- Log shipping: primary sends records over the network.
- Log receiving: standby receives records.
- Log flushing: standby saves logs per durability requirements.
- Replay/apply: standby applies logs to update readable database state.

A replica may receive WAL quickly yet replay slowly. Therefore, receive lag and replay lag should be tracked separately.

### 14.3. Read Replicas

Read replicas offload read queries but can return stale data. Some applications use the primary for post-write queries and replicas for reporting or queries tolerating eventual consistency.

If replica lag exceeds a threshold, the system can temporarily stop routing reads to that replica or choose another replica.

## 15. Replication in Message Brokers and Log Systems

Message brokers may store each partition or log segment across multiple brokers. A leader replica receives produce requests, and followers fetch logs and acknowledge per configuration.

Common terms:

- **Replication factor**: number of copies of a partition.
- **Leader replica**: replica accepting writes and typically serving primary reads.
- **Follower replica**: replica following logs from the leader.
- **In-sync replicas (ISR)**: subset of followers meeting the broker's synchronization criteria.
- **Acknowledgment policy**: number or type of replicas required to confirm before the producer receives success.

For example, a broker may require confirmation from the leader and replicas in the ISR per policy. If ISR shrinks below a minimum threshold, the broker can reject writes to avoid acknowledging a write with lower safety than configured.

Do not assume every broker shares database transaction semantics. Check exact ACK policies, ISR membership rules, unclean leader election settings, and log durability.

## 16. Replication and Consistency Models

A consistency model describes what clients can observe when data is updated across multiple replicas.

### 16.1. Strong Consistency / Linearizability

Linearizability requires each operation to appear to take effect at a single point in time between its invocation and completion, while respecting the real-time order of non-overlapping operations.

A system can achieve linearizability via appropriate commit and read protocols, typically coordinating through a quorum or authoritative leader.

Synchronous replication can support strong consistency, but waiting for replica ACKs alone is insufficient if the read path and failover do not obey commit order.

### 16.2. Eventual Consistency

Eventual consistency allows replicas to differ temporarily, provided that if no new updates occur and communication continues, they eventually converge.

It suits workloads such as feeds, analytics, or distributed caches where temporary staleness is acceptable.

### 16.3. Session Guarantees

An application may require:

- **Read-your-writes**: after a client writes, that same client reads back its change.
- **Monotonic reads**: a client does not observe state regressing to older versions than previously read.
- **Monotonic writes**: writes from a single client are applied in order.
- **Writes-follow-reads**: writes following a read preserve required ordering relative to the read data.

Session guarantees can be achieved using routing, session tokens, versions, or causal metadata without forcing every client to always read from the leader.

## 17. Timeouts, Retries, and Uncertain Outcomes

A client sends a write and waits for an ACK. If it times out, at least three possibilities exist:

1. The request never reached the leader.
2. The leader received it but has not committed.
3. The write committed and the ACK was lost on the return path.

The client cannot conclude the write failed from a timeout alone.

### 17.1. Idempotency Keys

To retry safely, an application can send a unique idempotency key or request ID. The server stores the outcome of that request and returns the stored result if it receives the same ID again.

This prevents creating two logical transactions when the client does not know whether the previous attempt committed.

### 17.2. Retries Do Not Solve Replication Lag

Retrying writes increases load and creates duplicates if the server lacks idempotency. For reads hitting a lagging replica, repeatedly retrying the same replica does not guarantee fresh data immediately.

Classify errors as timeouts, leader changes, stale reads, or replication lag, and apply matching retry/backoff/routing policies.

## 18. Failure Modes and What Can Be Lost?

| Incident | Synchronous with Proper Quorum | Asynchronous |
|---|---|---|
| One slow follower | Can raise latency if that follower is required; quorum can use other replicas | Leader usually keeps writing, lag may rise |
| One disconnected follower | Writes continue if enough quorum remains per policy | Leader usually continues writing |
| Leader fails right after ACK | Writes committed on quorum can be preserved with proper failover | Writes not yet reaching replicas may be lost |
| Entire primary region lost | Depends on whether replicas in other regions are synchronous | Logs not yet shipped to DR region may be lost |
| Logic bug or accidental delete | Propagates immediately to synchronous replicas | Propagates after a delay |
| Split brain | Proper consensus/fencing prevents two valid leaders | Async alone does not prevent split brain |

No replication mode handles every failure class by itself. Replication protects against certain hardware and node failures; backups, versioning, access controls, and operational processes handle other risk categories.

## 19. Choosing Modes by Business Requirements

| Requirement | Typical Design Direction |
|---|---|
| Financial transactions needing acknowledged writes preserved within node-failure scope | Synchronous/quorum commit with consensus-backed failover or equivalent safety mechanisms |
| Feeds or caches tolerating short-term stale data | Asynchronous replication |
| Cross-region disaster recovery prioritizing primary-region latency | Cross-region async with accepted RPO |
| Low latency while ensuring at least one other copy received logs before ACK | Semi-synchronous, after verifying exact semantics |
| Read scaling tolerating bounded stale reads | Read replicas and lag/session-aware routing |
| Recovery from accidental deletes or ransomware | Independent backups, immutable backups, and restore testing; replication alone is insufficient |

These suggestions must be adapted to the specific workload, protocol, and product capabilities.

## 20. Measurement and Monitoring

To operate replication, monitor:

- Write latency p50/p95/p99.
- Time the leader spends waiting for ACKs.
- RTT and packet loss between leader and followers.
- Log bytes sent, received, flushed, and applied.
- Replication lag by time and log position.
- Counts of healthy, in-sync, and skippable replicas.
- Synchronous-to-async fallback occurrences if the product supports fallback.
- Leader elections, failovers, and recovery durations.
- Queue backlogs, disk flush latency, and apply throughput.
- Quorum health and commit index/epoch if exposed by the protocol.

### 20.1. Do Not Alert Solely on Average Lag

Low average lag can hide one replica falling far behind. Monitor each replica individually, tracking maximum lag, trend, and duration.

For quorum systems, alert when eligible confirming replicas approach the minimum threshold. Alerting only once quorum is lost leaves operators no time to act before writes are disrupted.

### 20.2. Measure the Right Milestone

If a metric measures only when a follower receives logs, it does not show whether logs flushed or replayed. When the goal is read-after-write, measure until data is readable. When the goal is durability, verify exact flush semantics.

## 21. Example: Estimating the Data-Loss Window

Suppose a leader produces 5,000 log records per second. An asynchronous follower lags by 2 seconds when the leader fails.

Estimated records not yet reaching the follower:

\[
5,000 \times 2 = 10,000 \text{ records}
\]

This is only an estimate assuming a steady log rate and lag measured over the relevant interval. One record may represent a small or large transaction; record count does not translate directly to transaction count or bytes lost.

If the log rate is 8 MiB/s and replica lag is 2 seconds, the byte backlog is approximately:

\[
8 \text{ MiB/s} \times 2 \text{ s} = 16 \text{ MiB}
\]

If the follower already received the data yet replays slowly, the 16 MiB may already sit durably on the follower; data-loss risk differs from the case where 16 MiB was never sent. Distinguish receive lag, durable lag, and apply lag.

## 22. Replication Design Checklist

Before putting a system into production, answer:

1. By which protocol are leaders and followers elected/assigned?
2. Does write ACK represent received, flushed, applied, or committed?
3. How many replicas must confirm?
4. How many node failures can the system tolerate while continuing writes?
5. When too few replicas are available, do writes block, fail, or fall back to async?
6. When a client times out, how is transaction outcome determined?
7. Do retries carry idempotency keys or request IDs?
8. How stale can read replicas become?
9. How is read-your-writes guaranteed?
10. Which replica does failover select, and how is the old leader stopped?
11. Is there fencing or term/epoch to prevent split-brain?
12. Under which failure scope are RPO/RTO committed?
13. Is cross-region replication sync or async?
14. Are backups independent of replication?
15. Have node loss, network partitions, and data restores been rehearsed?

## 23. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
|---|---|---|
| Synchronous means every replica has the data | Some systems wait only for one replica or a quorum | Read the exact ACK policy |
| Replica received the log means it is durable | Data may sit only in RAM or page cache | Distinguish received, flushed, and applied |
| Async always loses data | Data may catch up before failures | Async creates a risk window, not guaranteed loss |
| Sync guarantees zero loss in any disaster | Failure scope and durability have limits | Define failure model and backups |
| Quorum alone suffices for linearizability | Ordering, versions, commit, and read protocols are also needed | Quorum is one part of the protocol |
| Timeout means write failed | ACK may be lost after commit | Handle uncertain outcomes and idempotency |
| Replica lag is only time | Can be measured by receive, flush, apply, or log position | Specify the exact metric |
| Replication replaces backups | Logical errors can propagate to all replicas | Keep independent backups and test restores |
| Two nodes cannot reach each other so one is dead | Could be a network partition | Use quorums, epochs, and fencing |

## 24. Self-Check

1. At what ACK timing do synchronous and asynchronous replication differ?
2. Why does synchronous replication usually increase write latency?
3. Does a follower receiving a log mean the log is durable?
4. At which milestones can replication lag be measured?
5. Why can reading from a follower right after writing return stale data?
6. How does RPO differ from RTO?
7. How does semi-synchronous replication differ from waiting on every replica?
8. What does the condition \(R+W>N\) express, and what does it not guarantee on its own?
9. Why must quorums be paired with log ordering and epochs?
10. How does synchronous replication differ from consensus?
11. What is split-brain and how does fencing help?
12. Why does a timeout not prove a write has not committed?
13. How do idempotency keys make retries safe?
14. Why does replication not replace backups?
15. Why must receive lag and replay lag be distinguished for diagnostics?

**Answer hints:** Sync waits for replica confirmation conditions before ACK whereas async ACKs before replicas catch up; sync adds RTT and flush latency; receiving logs does not guarantee flush; lag can be measured at receive/flush/apply/log position; followers may not have applied the write yet; RPO measures potential data loss while RTO measures recovery time; semi-sync waits on a subset or confirmation condition; \(R+W>N\) ensures overlap in the simple model without automatically giving linearizability; quorums need versioning/ordering/commit rules; replication propagates changes whereas consensus agrees on order and leadership; fencing stops an old leader from continuing writes; timeouts can happen after commit; idempotency keys help servers recognize retries of the same operation; logical errors replicate to copies so independent backups are required; receive lag vs. replay lag separates arrived data from applied data.

## 25. Conclusion

Synchronous and asynchronous replication differ primarily in their write acknowledgment conditions. Synchronous waits for replicas or a quorum to reach a defined milestone before ACKing, narrowing the data-loss window at the cost of higher latency and dependence on replica reachability. Asynchronous ACKs earlier and usually delivers lower latency, but introduces replication lag and risk of losing un-replicated changes if the leader fails. Semi-sync and quorums offer middle options, yet actual guarantees depend on ACK semantics, log ordering, epochs, commit protocols, and failover. Sound design explicitly specifies failure models, RPO/RTO, read consistency, retry semantics, and independent backups; safety cannot be judged by a sync or async label alone.
