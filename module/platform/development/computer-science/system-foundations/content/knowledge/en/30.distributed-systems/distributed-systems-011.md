# Conceptual Raft and Paxos: Agreeing on an Ordered Log

A distributed service often runs across multiple machines to improve fault tolerance and remain operational when a machine fails. Yet when multiple machines each store a copy of data, they must agree on which operation happens first, which happens next, and which state is considered accepted. If each machine picks update ordering on its own, replicas can diverge and return conflicting results.

**Consensus** solves the problem of getting multiple nodes to agree on a single value or sequence of decisions even when messages can be delayed or lost and some nodes can stop operating. A key application is a **replicated log**: nodes agree on the same ordered log of commands, then apply those commands to their state machines.

This lesson uses **Raft** as a conceptual example. Raft organizes nodes into followers, candidates, and a leader; the leader coordinates log writes, replicates log entries to followers, and marks entries committed upon reaching a majority. Paxos is another family of consensus algorithms sharing the same fundamental goal; the end of the lesson compares Raft and Paxos side by side to highlight shared principles and conceptual differences.

Within the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this material connects distributed systems concepts across networking, storage, processes, and reliability. The focus is understanding how a group of machines produces a unified update order, the limits of majorities during network partitions, and what applications must still handle themselves.

## Learning Objectives

After this lesson, learners can:

- Explain the consensus problem in distributed systems and the role of a replicated log.
- Describe the follower, candidate, and leader roles in Raft.
- Explain election terms, heartbeats, `RequestVote`, and `AppendEntries` conceptually.
- Describe how the leader replicates logs and determines which entries are committed.
- Explain why majorities produce intersecting quorums and help preserve data safety.
- Distinguish safety from liveness when part of a cluster loses connectivity.
- Distinguish log entries that are received, committed, and applied to the state machine.
- Identify limits of consensus: Byzantine faults, side effects outside the state machine, linearizable reads, and cluster membership configuration.
- Compare the shared goals of Raft and Paxos conceptually.

## 1. The Problem: Multiple Replicas Need the Same Order

Suppose an account balance service runs on three machines. Each machine stores a copy of the data. Two requests arrive nearly simultaneously:

1. Deposit 100,000 VND into the account.
2. Withdraw 50,000 VND from the account.

If machine A applies the deposit first and then the withdrawal, while machine B applies the withdrawal first and then the deposit, replicas may compute different states (for instance, if a withdrawal fails when balance is insufficient). For non-commutative operations, execution order affects the outcome.

One solution is to agree on command order first, and then require every replica to apply that exact order:

~~~text
Client commands
      |
      v
Consensus protocol
      |
      v
Ordered replicated log
      |
      +------------------+
      |                  |
      v                  v
 State machine A     State machine B
      |                  |
      v                  v
  State A             State B
~~~

Example agreed log:

~~~text
Index 1: OpenAccount(73)
Index 2: Deposit(73, 100000)
Index 3: Withdraw(73, 50000)
Index 4: SetLimit(73, 200000)
~~~

If every replica starts from the same initial state, applies the same commands in the same order, and the commands are deterministic, they will reach the exact same logical state.

This is the idea of **state machine replication**. Consensus helps nodes agree on the command log; the state machine applies that log to produce service state.

### 1.1. Why Not Just Broadcast Commands to All Machines?

If a client sends the same command directly to every node, messages can arrive in different orders. One node might receive command A before B, while another receives B before A. Simply sending copies does not create a shared order.

Nor is it enough for each node to pick the next command using its local clock. Machine clocks can skew, messages can be delayed, and nodes can disconnect. The time one machine observes an event does not prove other machines observed the same order.

Consensus provides a coordination rule to agree on decisions even when message delivery is imperfect.

## 2. Consensus, Replicated Logs, and State Machines

Three concepts often appear together with distinct roles:

- **Consensus:** nodes agree on a decision or value.
- **Replicated log:** stores decisions in an indexed sequence, typically with each entry containing a command and term info.
- **State machine:** executes committed commands strictly in order to update application state.

In a Raft system, the log is an ordered sequence of entries. Each entry typically contains:

- **Index:** position of the entry in the log.
- **Term:** term in which the leader created the entry.
- **Command:** command or data to apply.

Example:

| Index | Term | Command |
|---:|---:|---|
| 1 | 1 | `OpenAccount(42)` |
| 2 | 1 | `SetRole(42, reader)` |
| 3 | 2 | `CreateProject(9)` |
| 4 | 2 | `AddMember(9, 42)` |

Index defines position in the log. Term indicates during which leadership period the entry was created. These two fields let followers check whether their log prefix matches the leader's.

An entry may already be saved on one or a few nodes before being committed. **Committed** means the protocol considers the entry safely accepted and ready to apply to the state machine. Once committed, nodes apply entries in index order.

Do not confuse three distinct states:

1. **Received/appended:** the node received and wrote the entry to its local log.
2. **Committed:** the protocol determined the entry is accepted.
3. **Applied:** the node executed the command on its local state machine.

An entry can be appended without being committed; a committed entry may not yet be applied on a given node if that node is busy or just restarted.

## 3. Raft's Fault Model and Assumptions

Raft is designed to handle crash or crash-recovery faults in a group of nodes that do not intentionally send false information. Nodes can:

- Stop abruptly or restart.
- Run slowly due to load, scheduling, or I/O.
- Lose or receive messages late.
- Split into groups unable to communicate over the network.
- Recover after failures and rejoin the cluster.

Raft is not a Byzantine-fault-tolerant algorithm. It does not protect against a node intentionally lying, forging messages, or sending arbitrary logs to subvert consensus. The Byzantine model requires different mechanisms and assumptions.

### 3.1. Why Is a Majority Needed?

With a cluster of \(N\) nodes, Raft uses a majority quorum:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Examples:

| Nodes | Majority Required | Crash Failures Tolerated Under Normal Conditions |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

A 5-node cluster needs at least 3 nodes to elect a leader and commit log entries. If 2 nodes stop operating, the remaining 3 nodes can still proceed. If only 2 nodes remain, they lack a majority and cannot commit new entries.

### 3.2. Intersecting Quorums

Any two majority groups within the same fixed membership always share at least one node. For instance, with 5 nodes:

- Quorum A: nodes 1, 2, 3.
- Quorum B: nodes 3, 4, 5.

The two quorums intersect at node 3.

Intersection prevents information accepted by one majority from being arbitrarily ignored by another majority. Combined with voting rules and log completeness checks, quorums protect committed entries across leader transitions.

This is why a 5-node cluster cannot split into two independent 3-node groups under the same membership configuration: any two groups of 3 must share at least one node, and a node cannot operate independently on both sides of a partition simultaneously.

### 3.3. A Majority Does Not Solve Every Failure

Quorums tolerate a bounded number of crashes and partitions within protocol assumptions. They do not automatically protect against:

- Losing an entire site or simultaneous multi-domain failures exceeding the threshold.
- Widespread data corruption from software bugs.
- Administrators deleting data across all replicas.
- Byzantine nodes or compromised credentials.
- All nodes losing durable data simultaneously due to storage or configuration flaws.

Thus, consensus does not replace backups, geographic replication, integrity checks, or administrative access controls.

## 4. Three Node Roles in Raft

Each Raft node is normally in one of three states:

~~~text
              Election timeout
      +--------------------------------+
      |                                v
  FOLLOWER ----------------------> CANDIDATE
      ^                                |
      |                                | Receives majority votes
      |                                v
      +----------------------------- LEADER
                 Higher term             |
                                          |
                                  Leader failure /
                                  election timeout
                                          |
                                          v
                                      CANDIDATE
~~~

### 4.1. Follower

A follower receives heartbeats and log entries from the leader. It responds to vote requests and `AppendEntries`. In basic designs, clients send write requests to the leader; followers may forward requests or redirect with leader information depending on implementation.

A follower does not decide to commit a new command simply upon receiving it from a client. It follows the validly elected leader.

### 4.2. Candidate

When a follower receives no heartbeat within the configured timeout, it can start an election:

- Increment term.
- Transition to candidate.
- Vote for itself.
- Send `RequestVote` to other nodes.
- Wait for votes.

If it receives a majority of votes in that term, the candidate becomes leader. If it receives a valid heartbeat from a leader with a current or higher term, the candidate reverts to follower. If no one wins, another election timeout triggers a new election.

### 4.3. Leader

The leader coordinates receiving write commands, appending entries to its log, and replicating them to followers. It tracks follower log synchronization progress and determines when entries qualify for commit.

The leader sends periodic heartbeats so followers know the cluster has an active leader. If the leader stops or is isolated from the majority, the rest of the cluster can elect a new leader.

## 5. Terms and Leader Election

A **term** is a monotonically increasing election generation number. Terms can be thought of as markers distinguishing leadership epochs.

Each node stores the highest term it has seen. Upon receiving a message with a higher term, the node updates its term and transitions to follower. Consequently, an old leader cannot keep acting as valid leader after learning of a newer term.

### 5.1. Randomized Election Timeouts

If all followers started elections at the exact same instant, votes could split evenly. Raft randomizes election timeouts within a range to reduce the chance of simultaneous candidacies.

For example, a follower missing heartbeats past its timeout starts an election. Another node may have a longer timeout and receive `RequestVote` before running itself.

Timeouts must match network latency and system load. Too short a timeout causes unnecessary elections; too long a timeout slows leader failure detection and recovery.

### 5.2. RequestVote and Voting Conditions

A candidate sends vote requests containing its term and last log details, typically `lastLogIndex` and `lastLogTerm`.

A follower votes for a candidate only if:

- The request's term is not older than the term the follower knows.
- The follower has not already voted for another candidate in that term.
- The candidate's log is at least as up to date according to Raft's log comparison rule.

The log-freshness rule is crucial. A candidate lacking committed entries must not win an election merely by getting lucky votes. Followers compare the term of the last log entry first; if equal, they compare index.

### 5.3. Having a Leader Does Not Mean the Cluster Can Always Write

The leader needs a quorum to commit new entries. If the leader can only reach a minority, it cannot complete commits under majority rules. The rest of the cluster holding a majority can elect a new leader.

An isolated leader may not realize immediately that it lost coordination authority. However, it cannot validly commit entries without majority confirmations. Upon seeing messages with a newer term, it must step down.

## 6. Replicating Logs via AppendEntries

Once elected, the leader accepts write commands and appends new entries to its local log. It then sends `AppendEntries` to followers.

Conceptually, an `AppendEntries` request carries:

- The leader's term.
- Details of the entry immediately preceding the new entries (`prevLogIndex`, `prevLogTerm`).
- The log entries to replicate.
- `leaderCommit`, the commit index known by the leader.

Followers check the term and log-prefix consistency. If the entry immediately before the new entries does not match, the follower rejects the request so the leader adjusts its sync position. Once the prefix matches, the follower may overwrite conflicting uncommitted entries and write the new entries.

### 6.1. Log Matching Property

Raft maintains an important invariant called the **Log Matching Property**:

If two logs contain an entry with the same index and term, then the logs are identical in all preceding entries.

This property is upheld because followers accept new entries only when the preceding entry matches in both index and term.

For example, the leader sends:

~~~text
prevLogIndex = 4
prevLogTerm  = 2
entries      = [ (5, term 3, "AddMember") ]
~~~

A follower accepts the new entry only if its entry at index 4 has term 2. If not, the follower replies with failure so the leader backs up to an earlier matching point and retries.

### 6.2. Followers May Lag Behind or Hold Extra Uncommitted Entries

A newly restarted follower may miss recent entries. A follower previously attached to an old leader may hold uncommitted entries that the current leader no longer keeps.

The leader adjusts its send index until the follower matches the log prefix. Uncommitted entries may be replaced by the valid leader's log. Committed entries must be preserved under Raft's safety guarantees.

Not every entry ever written to a follower is guaranteed to be a final decision. What matters is commit status and the rules protecting committed logs.

## 7. When Is a Log Entry Committed?

A log entry is considered committed once the leader determines it has been replicated to a majority of nodes under Raft's commit rules.

In a 5-node cluster, if the leader and at least two other followers have stored an entry, it reaches a 3/5 quorum. The leader tracks the replicated log index on each follower and advances its commit index when conditions are satisfied.

Raft has a key subtlety: a leader directly advances the commit index only for an entry from its current term once replicated on a majority. Entries from previous terms are committed indirectly when a subsequent current-term entry commits. This rule preserves safety across leader transitions.

### 7.1. Commit Example on a 5-Node Cluster

~~~text
Cluster: A, B, C, D, E
Leader: A
Quorum: 3

A: [1, 2, 3, 4]
B: [1, 2, 3, 4]
C: [1, 2, 3, 4]
D: [1, 2]
E: [1, 2]

Entry 4 is present on A, B, C => 3/5 => majority reached
~~~

If entry 4 satisfies the term commit rule, the leader marks it and preceding entries committed, and notifies followers of the commit index via subsequent `AppendEntries`.

### 7.2. Committed Entries Differ from Entries Simply Present on a Majority

Do not oversimplify to "seeing the same entry on three machines always means committed" while ignoring terms and log state. Raft's rule combines replica count with entry term and leadership history. That condition protects the cluster in edge cases where old and new leaders had differing logs.

Applications should also not tell clients a command is durably accepted merely because the leader appended it to its local log. Write contracts normally confirm success only after the entry is committed and applied per system workflow.

## 8. Applying Logs to the State Machine

Once entries are committed, each node applies them in index order to its local state machine.

Example:

~~~text
Committed log
   |
   v
Apply index 1: CreateAccount(73)
   |
   v
Apply index 2: Deposit(73, 100000)
   |
   v
Apply index 3: Withdraw(73, 50000)
   |
   v
Current account balance: 50000
~~~

Nodes can apply at different speeds. A heavily loaded node may lag behind, yet must still apply in the exact same order. Once it catches up, its logical state converges with the rest if the state machine is deterministic and starts from a compatible state.

### 8.1. State Machine Determinism

For identical logs to yield identical states, applying commands must be deterministic. If commands read local clocks, random numbers, or external state that differs across nodes, replicas can diverge.

A common design embeds resolved values directly into the log command, or ensures environment-dependent inputs come from a single source before appending to the log.

For instance, instead of each node calling its local clock for `created_at`, the leader puts the chosen timestamp into the command. Every state machine applies that exact timestamp.

### 8.2. Side Effects Outside the State Machine

Consensus protects the order of commands in the log; it does not automatically ensure an email, payment, or external API call happens only once.

If every node applying `SendEmail` sends an email directly, a single command can trigger multiple emails. Decouple committed state from emitting side effects—for example using a transactional outbox, a single deduplicating worker, or an external system supporting idempotency.

Similarly, when a client times out after a command commits, the client may resend. Applications need request IDs or idempotency keys to detect duplicate submissions. Consensus does not automatically turn every API into exactly-once.

## 9. Safety and Liveness

Two key properties for evaluating consensus algorithms are safety and liveness.

### 9.1. Safety: Never Accept Conflicting Decisions

Safety states that the system never produces an erroneous outcome under its specification. For a replicated log, nodes must never commit two different commands at the same index. Once an entry commits, future leaders must preserve that entry and all required preceding entries.

Raft relies on rules for terms, voting, log freshness, replication, and commits to uphold invariants such as:

- At most one valid leader exists per term.
- Leaders only append entries to the end of their log.
- Logs matching at an index and term match in all earlier entries.
- New leaders must have logs fresh enough to retain committed entries.
- State machines never apply two different commands at the same committed index.

### 9.2. Liveness: Eventually Continue Making Progress

Liveness states that the system can complete work under appropriate conditions. Raft requires a reachable majority, eventual message delivery, sufficiently stable processing times, and timeouts permitting leader election.

If a network partition leaves no side with a majority, the cluster preserves safety by not committing new commands. This is an intentional choice: never create two conflicting committed histories just to keep every side accepting writes.

### 9.3. Example: A 3–2 Partition

A 5-node cluster splits into two groups:

~~~text
Partition A:  A --- B --- C       Partition B: D --- E
              3 nodes             2 nodes

Quorum needed: 3
A can elect a leader and commit if nodes A, B, C can communicate.
Side D, E lacks quorum and cannot commit new commands.
~~~

If the old leader sits in the 2-node group, it loses the ability to commit. The 3-node group can elect a new leader. When connectivity heals, nodes in the minority group resynchronize under the leader with the newer term.

Clusters do not guarantee every client in every partition can write. Clients connected to the minority side may receive errors, timeouts, or redirects depending on implementation.

### 9.4. Safety Does Not Mean Zero Data Loss in All Disasters

Raft protects committed entries within its fault model and durable storage assumptions. If multiple nodes lose disks simultaneously, firmware bugs corrupt data across replicas, or an entire site is destroyed, quorums cannot reconstruct lost data on their own.

Backups, cross-domain placement, integrity checks, and disaster recovery plans remain necessary. Replicated logs increase tolerance to certain faults; backups provide recovery to a point before widespread disasters or logic errors.

## 10. Snapshots and Log Compaction

Logs can grow indefinitely. Keeping every entry since cluster creation inflates storage usage and restart recovery times. Raft supports **snapshots** to persist state machine state at an applied index and then compact older log entries.

A snapshot must carry enough metadata for a follower to know which index and term the captured state corresponds to. When a follower falls far behind and the leader no longer retains the required old entries, the leader can ship a snapshot so the follower catches up.

General flow:

1. A node has applied logs up to index K.
2. It takes a snapshot of the state machine at index K.
3. The snapshot records the corresponding index and term.
4. Log entries at or before K can be compacted per retention policy.
5. A far-behind follower can receive the snapshot and resume receiving newer log entries.

Snapshots do not replace long-term backups. Raft snapshots primarily serve log compaction and in-cluster state synchronization. A committed logic error may already be baked into the snapshot; independent backups and version retention remain essential.

## 11. Changing Cluster Membership

A Raft cluster must know the exact set of voting nodes to compute quorums. Changing membership arbitrarily can create two non-intersecting majorities and break safety.

One approach in Raft is **joint consensus**: transitioning through an intermediate configuration containing both old and new members. During transition, decisions must satisfy quorum conditions of both configurations per joint consensus rules. Once the new configuration commits, the cluster switches to the new configuration.

Conceptually, this ensures quorums continue intersecting throughout the transition. That is why adding or removing nodes in a consensus cluster must follow a controlled reconfiguration process rather than editing node lists on each machine independently.

Membership changes must also account for:

- Whether new nodes have caught up on logs before receiving voting rights.
- Which phase old nodes still participate in quorum during.
- Whether the cluster keeps enough majority if a node fails during the transition.
- Consistency of node IDs, keys, certificates, and network addresses.

## 12. Raft and Paxos Conceptually

Raft and Paxos both solve consensus under crash faults and imperfect communication, yet differ in presentation and workflow structure.

| Aspect | Raft | Paxos |
|---|---|---|
| Goal | Agree on log entry order in a replicated state machine | Agree on a single value; Multi-Paxos extends to a sequence of decisions |
| Common organization | Leader coordinates log replication | Proposer, acceptor, and learner; Multi-Paxos typically optimizes with a stable leader |
| Role of term/epoch | Terms tie to election epochs and log entries | Ballot numbers distinguish proposals and priority |
| Accessibility | Design structured into leader election, log replication, and safety | Prepare/promise and accept/accepted phases can be harder to trace |
| Log management | Log matching and commit index are central | Multi-Paxos coordinates Paxos decisions across log slots |
| Core guarantee | Safety under crash faults per assumptions | Safety under crash faults per assumptions |

### 12.1. Single-Value Paxos

In basic Paxos, roles are typically described as:

- **Proposer:** proposes a value.
- **Acceptor:** participates in accepting proposals.
- **Learner:** learns which value was accepted per rules.

A proposer uses a proposal number to ask for permission to proceed. Acceptors reply with promises not to accept older proposals, and may later accept a value under protocol rules. Once a quorum of acceptors accepts the same proposal, the value is chosen.

Paxos ensures safety via intersecting quorums and the rule requiring proposers to carry forward previously accepted values. This is a conceptual summary; variants and implementation optimizations differ in details.

### 12.2. Multi-Paxos and Logs

To build a replicated log, a system must agree on multiple values ordered by index. Running an independent Paxos instance per index is the conceptual baseline, whereas Multi-Paxos typically maintains a stable leader/proposer to avoid repeating the prepare phase.

Raft was designed to integrate leader election and log replication into one unified structure that is easier to describe and implement for replicated logs. Both require quorums and must still handle leader loss, partitions, durable storage, and follower recovery.

## 13. Reads and Writes in a Replicated State Machine

Write commands typically go through the leader and replicated log. Reads can be subtler when **linearizability** is required—meaning every read/write operation can be viewed as taking effect at a single point between invocation and response, consistent with valid real-time ordering.

If a follower reads its local state machine immediately while lagging behind, it can return stale data. If a leader reads directly from its state machine without checking its role and quorum status, an isolated leader could answer from stale history.

Implementations need safe read mechanisms, such as:

- Placing read operations in the log as committed entries.
- Using `ReadIndex` or an equivalent quorum confirmation check.
- Using lease reads only when the implementation's timing and clock assumptions hold.

Thus, "using Raft" does not automatically mean every read from every replica is linearizable. Inspect the system's specific read contract.

## 14. Observing and Operating a Cluster

Because consensus is a distributed protocol, monitoring only process status is insufficient. Observe cluster health and synchronization lag as well.

Useful metrics include:

- Current leader and current term.
- Number of leader elections over a period.
- Election duration and leaderless time.
- Commit index and last applied index per node.
- Replication lag or log gap between followers and leader.
- `AppendEntries` failure rate and frequency of follower resyncs.
- Write latency from client submission to commit.
- Disk status, fsync latency, and storage errors.
- Reachable node count and quorum status.
- Snapshot, log compaction, and follower catch-up status.

A follower with `lastApplied` below `commitIndex` may be lagging on state machine execution, while a follower with diverging logs may need resynchronization. Distinguish network latency, durable write latency, and state machine latency.

### 14.1. Warning Signs

- Frequent leader changes may signal overly sensitive timeouts, unstable networks, or high CPU/I/O load.
- Rising commit latency may reflect slow followers, difficulty reaching quorum, or slow storage flushes.
- A follower lagging for a long time makes the cluster more vulnerable to losing quorum on another failure.
- Prolonged or failed snapshots prevent log compaction and hinder follower catch-up.
- Repeated `AppendEntries` rejections may indicate log divergence or sync errors.

Do not blindly increase timeouts or delete logs to treat these symptoms without finding root causes. Improperly mutating log data can break safety guarantees.

## 15. Common Limits and Misconceptions

### 15.1. "Having a leader means every write succeeds"

The leader still needs a quorum to commit. If disconnected from a majority, the leader cannot guarantee new commands are accepted.

### 15.2. "All followers must be up for the cluster to write"

The cluster needs only a majority. Some followers can be down or slow while the cluster keeps progressing, provided a quorum remains reachable and other assumptions hold.

### 15.3. "An entry present on a follower is committed"

An entry on one follower might not have reached a quorum. Track the commit index and Raft's term commit rules.

### 15.4. "Consensus guarantees side effects happen only once"

Consensus orders commands in the log. Sending emails, calling payment gateways, or handling retried requests still requires idempotency, deduplication, and reconciliation.

### 15.5. "Majorities protect against all failure types"

Raft handles crash faults per assumptions, not Byzantine nodes or widespread data loss outside the model. Backups, storage protection, and failure-domain separation remain necessary.

### 15.6. "Every replica can serve the freshest reads"

Followers can lag behind the leader. Linearizable reads need an appropriate state-verification mechanism rather than reading arbitrarily from replicas.

### 15.7. "Adding nodes always makes the system faster"

Every command must replicate and reach quorum. Adding nodes can increase fault tolerance, yet also increases replication traffic, coordination, and complexity. Throughput and latency depend on architecture, networking, storage, and batching.

## 16. Self-Check

1. Why must replicas agree on command order before applying commands to state machines?
2. In Raft, when does a follower transition to candidate?
3. What situations do terms help a cluster detect?
4. Why must `RequestVote` check candidate log freshness?
5. What does `AppendEntries` use previous log entry info to check?
6. How many nodes does a 5-node cluster need for quorum? How many crash failures can it tolerate under the basic model?
7. A log entry was appended on two nodes in a 5-node cluster. Is it committed?
8. Under Raft rules, why does a leader directly commit only based on entries from its current term?
9. What happens to write capability when a cluster splits into a 3–2 partition?
10. Why do Raft snapshots not replace independent backups?
11. Does consensus automatically ensure emails or payments occur only once?
12. Why can reading directly from a follower return stale data?
13. What fundamental goal do Raft and Paxos share?
14. Raft handles crash faults, but which fault class does it not handle?

**Answer hints:**

1. Non-commutative operations can produce different states if applied in different orders.
2. When a follower receives no heartbeat within its election timeout and decides to initiate an election.
3. Terms distinguish leader election epochs and let nodes detect stale messages or old leaders.
4. So a candidate missing committed entries cannot win an election and lose accepted history.
5. Checks that the log prefix matches in index and term before accepting new entries.
6. Needs 3/5 nodes; tolerates 2 crash failures if remaining nodes communicate and storage works properly.
7. Not yet. Two copies do not form a 3/5 majority.
8. That rule prevents a new leader from misjudging the commit status of entries from older terms.
9. The 3-node side can elect a leader and commit; the 2-node side lacks quorum and cannot commit new commands.
10. Snapshots serve log compaction and replica sync; committed logic errors may be in snapshots, and snapshots may share the cluster's failure domain.
11. No. Side effects outside the state machine need idempotency, deduplication, or outbox/reconciliation.
12. Followers may not have received or applied the latest committed entries.
13. Both enable multiple nodes to agree on decisions despite crash faults and imperfect messaging.
14. Raft does not tolerate Byzantine faults, i.e., nodes intentionally sending false information or behaving arbitrarily.

## 17. Conclusion

Raft illustrates how a group of nodes agrees on an ordered command log: a leader is elected per term, accepts commands, replicates logs to followers, and commits upon reaching a majority under safety rules. Nodes apply committed entries in the same order to maintain consistent logical state.

Quorums allow clusters to continue operating when some nodes crash, yet a side lacking a majority must stop committing to protect safety. Consensus also solves only decision ordering; applications must still handle side effects, duplicate requests, linearizable reads, backups, and failures outside the model.
