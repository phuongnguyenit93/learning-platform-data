# Leader Election and the Role of Consensus

In a distributed system, multiple machines collaborate to store data or provide a service. There is no shared memory and no perfect global clock for every machine to observe the exact same point in time. Messages can be delayed, lost, or arrive out of order; a node can stop abruptly; the network can split so groups of nodes cannot communicate with one another.

To keep operating under those conditions, many systems elect one node as **leader** to coordinate data writes, distribute work, or manage configuration. Yet choosing a leader alone is not enough to guarantee that nodes hold the same state. Systems also need **consensus** so nodes reach the same decision, such as agreeing on a written value or the order of operations in a log.

Leader election and consensus are closely related, yet solve two distinct problems. Election answers "which node is currently coordinating?"; consensus answers "what have the nodes agreed upon and in what order?". Protocols like Raft and Paxos combine the leader role with consensus mechanisms to maintain consistent state when some nodes fail.

## 1. Why Does a Distributed System Need a Leader?

Suppose a storage service has five nodes. Each node holds a copy of the data. When an application sends update requests, the system must decide:

- Which node receives and orders write requests?
- Which nodes must store a record before the update is considered committed?
- If the coordinating node shuts down, which node takes over?
- If the network splits into two groups, which group is allowed to keep accepting writes?

A common organization is the leader-follower model:

```mermaid
flowchart TD
    C[Application / client] --> L[Leader]
    L --> F1[Follower 1]
    L --> F2[Follower 2]
    L --> F3[Follower 3]
    L --> F4[Follower 4]
    F1 --> L
    F2 --> L
    F3 --> L
    F4 --> L
```

The leader receives requests, proposes operation order, and coordinates replicating data to followers. Followers store copies and report status back to the leader. When the leader fails, remaining nodes can hold an election to choose a replacement.

This model simplifies ordering write operations: instead of letting every node decide order independently, the system has one coordinator chosen by shared rules. However, the leader can become a load hotspot and must be replaced rapidly on failure. More importantly, followers are considered synchronized only under defined rules; merely receiving an entry from the leader does not necessarily mean it is safely committed.

Nor must a leader handle every operation. Some systems allow reading from followers under defined consistency levels, or divide roles by shard, partition, or service group. This lesson focuses on a group of nodes maintaining one shared logical state that need to agree on coordination authority.

## 2. Leader Election and Consensus Are Two Different Problems

**Leader election** is the process by which nodes select one node as coordinator for a term or epoch. An election algorithm generally ensures that active nodes eventually recognize the same leader, provided communication and fault assumptions hold.

**Consensus** is the problem of getting nodes to agree on a single value or sequence of decisions. A consensus protocol is commonly characterized by three properties:

- **Agreement:** no two correct nodes decide different values for the same decision slot.
- **Validity:** the decided value must be one proposed by a node per protocol rules; the protocol does not invent arbitrary values.
- **Termination:** correct nodes eventually reach a decision when the protocol's timing and communication assumptions are met.

These properties are commonly grouped into two categories:

- **Safety:** bad things never happen, such as two conflicting values both being committed.
- **Liveness:** good things eventually happen, such as the system continuing to commit new requests.

Safety and liveness must be examined separately. When the network splits, a system may stop accepting writes for lack of a quorum. Rejecting writes lowers liveness during the partition, yet can be necessary to preserve safety.

| Question | Leader Election | Consensus |
|---|---|---|
| Primary output | Current coordinating node | Agreed value or sequence of operations |
| Problem solved | Who has authority to lead in this term? | Which decision is considered agreed upon? |
| Common mechanisms | Timeouts, votes, terms, node priority | Proposals, quorums, acceptance tracking, logs, and commit rules |
| Risk if done wrong | Two leaders active simultaneously or no leader | Two conflicting states both treated as committed |

A simple election algorithm can pick a node without replicating or agreeing on data. Conversely, consensus can be built without maintaining a fixed leader. In practice, Raft and Multi-Paxos use a leader to coordinate multiple rounds of decisions, while quorum and log rules are what protect consistency.

## 3. Failure Models and Detecting Leader Failures

A silent node has not necessarily crashed. It may be processing slowly, overloaded, dropping packets, or isolated by a network partition. Hence, distributed systems usually cannot know for certain that a node is dead merely from missing responses over an interval.

Common failure types include:

| Failure Type | Manifestation | Consequence |
|---|---|---|
| Crash-stop | Node stops and does not resume during the observation window | Node stops sending messages or voting |
| Crash-recovery | Node stops and later restarts | Node may lose RAM state but recover durably persisted state |
| Message loss or delay | Requests, responses, or heartbeats fail to arrive on time | Other nodes may suspect the leader is down |
| Network partition | Groups of nodes cannot communicate with one another | Multiple groups may each assume the leader is lost |
| Byzantine failure | Node sends wrong, conflicting, or malicious messages | Requires stronger models and protocols than crash faults |

In a synchronous system, upper bounds can be placed on message transmission and processing times. However, many real networks have variable latency, so protocols typically rely on timeouts to **suspect** failures. A timeout is a trigger to start an election, not mathematical proof that the old leader stopped.

If timeouts are too short, normal network delays can trigger elections repeatedly. If timeouts are too long, detecting leader failure and recovering slows down. Protocols such as Raft randomize election timeouts within a configured range to reduce the chance of multiple nodes starting elections simultaneously.

### Why Do Asynchronous Networks Create Difficulty?

In a purely asynchronous model, there is no known upper bound on message delivery time. An infinitely slow node can look identical to a dead node to other nodes. The classic FLP impossibility result states that no deterministic consensus algorithm can guarantee termination in every execution schedule of a completely asynchronous model when even a single crash fault can occur.

That does not mean practical consensus is impossible. Real-world systems rely on additional assumptions such as **partial synchrony**: after some point in time, network and processing delays remain within sufficiently stable bounds. Timeouts, randomization, and retries allow systems to progress when the environment meets those assumptions, while quorum and log rules protect safety.

## 4. Basic Leader Election Algorithms

Before examining Raft and Paxos, reviewing two classic election algorithms clarifies how nodes coordinate to pick a coordinator.

### Bully Algorithm

In the Bully algorithm, each node has a unique ID and higher IDs take precedence for leader. When a node suspects the leader has failed, it sends an `ELECTION` message to nodes with higher IDs:

1. If no higher-ID node responds, the initiator declares itself leader and notifies the other nodes.
2. If a higher-ID node responds, that node takes over running the election.
3. Eventually, the highest-priority active node broadcasts `COORDINATOR`.

```mermaid
sequenceDiagram
    participant N1 as Node 1
    participant N2 as Node 2
    participant N3 as Node 3
    N1->>N2: ELECTION
    N2-->>N1: OK
    N2->>N3: ELECTION
    N3-->>N2: OK
    N3->>N1: COORDINATOR
    N3->>N2: COORDINATOR
```

For example, node 1 detects the old leader is unresponsive. Active node 2 replies to node 1, then asks node 3. If node 3 is also active, it becomes coordinator under the highest-ID rule.

Bully's advantage is conceptual simplicity and ease of simulation. Its drawbacks are that message counts can grow rapidly when multiple nodes start elections simultaneously, and it relies on failure detection and assumes direct communication among nodes. More importantly, selecting a coordinator by ID does not create a safely replicated log and does not prevent an old coordinator from continuing to act on external resources.

### Ring Election

In ring election, nodes are arranged in a logical ring. A node detecting leader failure sends an election message around the ring. Active nodes append their IDs to the message; once the message returns or completes a full traversal, the system selects an ID by rule, usually the highest ID. A notification of the new leader is then circulated around the ring.

```mermaid
flowchart LR
    A[Node A] --> B[Node B]
    B --> C[Node C]
    C --> D[Node D]
    D --> A
```

Ring election can reduce the need for every node to contact every other node directly, though election time depends on traversing the ring and handling unresponsive nodes. It also solves only coordinator selection. Agreeing on data state still requires consensus or an equivalent replication protocol.

## 5. Quorums and the Majority Principle

A **quorum** is a subset of nodes sufficient for an action to be considered valid under the protocol. In many crash-tolerant systems, quorums are chosen by **majority**.

With `N` nodes, the majority quorum size is:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Examples:

| Total Nodes | Majority Quorum | Crash Failures Tolerated Under Normal Conditions |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

With `N = 2f + 1`, the majority quorum has size `f + 1`, allowing the system to continue when up to `f` nodes crash, assuming remaining nodes and the network meet protocol conditions.

The crucial property of majority quorums is that **any two quorums must intersect in at least one node**. For instance, in a five-node cluster, a quorum has three nodes. There cannot be two completely disjoint sets of three nodes out of five total nodes. This intersection prevents decisions accepted by one quorum from being ignored by another quorum, provided nodes persist votes and protocol state properly.

```mermaid
flowchart TB
    subgraph Q1[Quorum A: 3/5]
        A1[Node 1]
        A2[Node 2]
        A3[Node 3]
    end
    subgraph Q2[Quorum B: 3/5]
        B1[Node 3]
        B2[Node 4]
        B3[Node 5]
    end
    A3 --- B1
```

A quorum does not mean every node has received the data. It means the required number of nodes participated according to protocol rules. A node outside the quorum may be slow, disconnected, or need to synchronize later.

Majorities also create an intentional limit: if a five-node cluster splits into a group of 2 and a group of 3, the group of three can reach quorum while the group of two cannot commit new decisions on its own. If both groups claimed write authority, the system would risk creating two conflicting histories.

## 6. Raft: Leader Election Bound to Log Replication

Raft is a leader-based consensus protocol designed for understandability and implementation clarity. It maintains an ordered **replicated log** with identical logical order across nodes. Each log entry can represent a command mutating application state.

### Node States and Terms

A Raft node is normally in one of three states:

- **Follower:** receives heartbeats and log entries from the leader; can vote for candidates.
- **Candidate:** initiates an election when no heartbeat arrives within the configured timeout.
- **Leader:** accepts client requests, replicates log entries to followers, and tracks quorums.

Each election cycle belongs to a monotonically increasing **term**. Terms act as logical epochs: messages carrying older terms can be identified as stale. If a node observes a term higher than its current term, it updates its term and reverts to follower according to protocol rules.

```mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Candidate: Election timeout expires
    Candidate --> Leader: Receives majority votes
    Candidate --> Follower: Sees valid leader / newer term
    Candidate --> Candidate: Timeout expires, starts new term
    Leader --> Follower: Sees higher term
```

### Election Flow in Raft

1. A follower receives no valid heartbeat before its election timeout expires.
2. The follower becomes a candidate, increments its term, votes for itself, and sends `RequestVote` to the other nodes.
3. Each node casts at most one vote per term and checks whether the candidate's log is sufficiently up to date.
4. A candidate receiving votes from a cluster majority becomes leader for that term.
5. The leader sends periodic heartbeats via `AppendEntries` messages so followers know a leader is active.

Election timeouts are usually randomized within a range. Randomization reduces the chance of multiple followers becoming candidates simultaneously and splitting votes repeatedly. If no candidate wins a majority before timing out, a new term can start with another election.

### Log Replication and Commit

When a client sends a write command, the leader appends the command to its local log and sends the entry to followers via `AppendEntries`. Followers verify the term and position of the preceding entry to ensure new entries attach to a matching log prefix. Once the prefix matches, followers can remove conflicting uncommitted entries and append the new entries. When entries are stored on a quorum, the leader can mark entries eligible to commit per Raft rules and apply commands to its state machine.

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    C->>L: Command X
    L->>L: Append X to local log
    L->>F1: AppendEntries(X)
    L->>F2: AppendEntries(X)
    F1-->>L: Acknowledge
    Note over L,F2: Leader + Follower 1 = majority 2/3
    L->>L: Mark X committed (if Raft commit rule holds)
    L-->>C: Success
```

The diagram assumes a three-node cluster where follower 1 stored the entry successfully. In Raft, counting a majority to directly commit an entry requires that entry to belong to the leader's current term. Entries from prior terms are committed indirectly when an entry from the current term following them commits. This detail preserves safety across leader changes.

Raft also enforces the **log matching** property and requires a candidate's log to be at least as up-to-date when voting. Thus, a newly elected leader cannot arbitrarily overwrite an entry committed on a quorum. Election and log replication work together to preserve a single consistent history.

### What Happens When the Leader Fails?

If the leader stops, followers stop receiving heartbeats and start an election after timing out. A candidate becomes leader only with a majority. The new leader checks logs and resumes replication per Raft rules. Nodes recovering from a partition receive messages with a higher term, step down from stale roles, and sync their logs with the current leader.

If the cluster loses its majority, it cannot elect a valid new leader or commit new entries. This reduces write availability, yet prevents a minority group from forging an independent history considered committed.

## 7. Paxos: Consensus Through Proposals and Quorums

Paxos is a classic family of consensus protocols. Basic Paxos describes how nodes agree on a single value; Multi-Paxos extends this to a sequence of decisions and typically uses a stable proposer to avoid repeating the prepare phase.

Logical roles are usually described as:

- **Proposer:** proposes a value and coordinates protocol phases.
- **Acceptor:** records promises and accepts proposals ordered by *ballot number*.
- **Learner:** learns which value was chosen once enough acceptors accept it.

One round of Basic Paxos can be summarized as:

1. **Prepare:** proposer chooses a unique ballot number and sends `Prepare` to acceptors.
2. **Promise:** acceptors promise not to accept lower ballots in the future and return the highest-numbered proposal they have previously accepted, if any.
3. **Accept:** if promise responses contain previously accepted proposals, the proposer must pick the value associated with the highest ballot among those responses. If no acceptor reported an accepted value, the proposer may choose its own new value. The proposer sends `Accept` with the ballot and chosen value.
4. **Accepted:** acceptors accept if their promise has not been superseded by a higher ballot. Once a quorum of acceptors accepts the same proposal, the value is chosen.
5. **Learn:** learners discover the chosen decision and nodes update application state.

```mermaid
sequenceDiagram
    participant P as Proposer
    participant A1 as Acceptor 1
    participant A2 as Acceptor 2
    participant A3 as Acceptor 3
    P->>A1: Prepare(ballot 7)
    P->>A2: Prepare(ballot 7)
    P->>A3: Prepare(ballot 7)
    A1-->>P: Promise(7)
    A2-->>P: Promise(7)
    A3-->>P: Promise(7)
    P->>A1: Accept(7, value V)
    P->>A2: Accept(7, value V)
    P->>A3: Accept(7, value V)
    A1-->>P: Accepted(V)
    A2-->>P: Accepted(V)
    Note over P,A3: Quorum accepted V
```

Ballot numbers have a total order and must be generated so proposers never collide on the same number ambiguously. When an acceptor sees a higher ballot, it honors that promise and rejects lower ballots.

Paxos's safety rests on quorum intersection and the rule preserving previously accepted values. A new proposer cannot arbitrarily impose its own value if the responding quorum indicates an earlier proposal must be carried forward.

In Multi-Paxos, a stable leader/proposer can execute the Prepare phase once for a sequence of slots, then propose values for subsequent slots using only the Accept phase until leadership changes or protocol conditions require re-preparing. This reduces round trips per decision. Raft and Multi-Paxos differ in how they structure terms, logs, and election constraints, though both use quorums to achieve crash-tolerant consensus.

## 8. Split-Brain, Epochs, and Fencing Tokens

**Split-brain** occurs when two groups or two nodes both believe they hold coordination authority and act on the same resource. This can happen when an old leader is separated from the quorum yet stays connected to some clients or external systems.

For example, a five-node cluster splits into groups of three and two. The group of three elects a new leader via quorum. Meanwhile, the old leader in the group of two may not know it lost authority and keep sending commands to a shared storage device. If storage accepts commands from both the old and new leaders, data can be overwritten or corrupted.

Terms or epochs help nodes detect stale messages, but external resources are protected only if they also verify current ownership. A common mechanism is a **fencing token**:

1. Each time new leader authority is granted, the system generates a monotonically increasing token, such as 41 then 42.
2. The leader sends the token with every operation to the protected resource.
3. The resource stores the highest token accepted so far.
4. If an operation arrives with a smaller token than the recorded one, the resource rejects it.

```mermaid
sequenceDiagram
    participant Old as Old leader (token 41)
    participant New as New leader (token 42)
    participant R as Shared Storage
    New->>R: Write(data, token 42)
    R-->>New: Accept, current token = 42
    Old->>R: Write(stale data, token 41)
    R-->>Old: Reject stale token
```

Fencing tokens work only if tokens are issued in reliable monotonic order and the target resource validates the token before executing side effects. Merely recording an epoch in an application log without any component rejecting stale commands does not prevent split-brain against external systems.

Some systems use **leases** (time-bounded ownership) to limit how long a leader may coordinate. Leases require explicit assumptions about clock skew, latency, and renewal. If clocks violate bounds or a node pauses long and resumes, the old leader may believe its lease is still valid. Hence, fencing tokens provide a valuable extra layer of protection when interacting with resources outside the consensus protocol.

## 9. Network Partitions and the Trade-off Between Progress and Safety

When a network splits into two groups, nodes inside each group may communicate internally while unable to reach the other group. A consensus protocol based on majority quorums allows only the group holding a quorum to keep committing new decisions.

In a five-node cluster:

- Group A (three nodes): can elect a leader and keep committing if other conditions hold.
- Group B (two nodes): lacks majority, so it cannot commit new writes.
- When the network heals, nodes in Group B contact the valid leader and synchronize state per protocol.

A system may continue serving certain reads on the minority side if consistency policies permit, though it must be explicit about whether reads can be stale. Reading from a follower lagging behind the leader can return stale state; **linearizable reads** require mechanisms ensuring results reflect an order consistent with committed operations.

"Majority proceeds, minority stops" should not be treated as a universal rule for every application. That is the behavior of specific quorum protocols with known membership configurations. Applications may choose other policies for ephemeral data or availability-first services, provided they clearly state consistency guarantees and conflict-merging behavior.

## 10. Crash Fault vs. Byzantine Fault Boundaries

Raft and standard Paxos variants assume nodes can crash, restart, slow down, or drop messages, but do not intentionally lie or send arbitrarily conflicting messages. This is the **crash fault** model.

If nodes can be compromised, send two different values to two groups, forge messages, or actively sabotage the protocol, the system must consider the **Byzantine fault** model. **Byzantine Fault Tolerance (BFT)** protocols require different authentication, verification, and quorum mechanisms. In several classic BFT models, tolerating `f` Byzantine nodes requires at least `3f + 1` nodes and quorums structured for stronger intersection. Exact numbers depend on synchrony, signatures, authentication, and adversary assumptions, and cannot be applied blindly to every protocol.

Therefore, do not pick Raft or Paxos merely because "a majority of nodes are alive" if the environment must tolerate malicious nodes. Define first whether the system protects against crashes, hardware failures, operational mistakes, or active adversaries.

## 11. Configuring and Operating Leader-Based Clusters

A theoretically sound protocol can still behave poorly if timeouts, networking, and storage are misconfigured. During operations, monitor:

- **Leader changes:** frequency of leader switches, unusually fast term growth, and election duration.
- **Quorum health:** participating node count, confirming follower count, and quorum-loss durations.
- **Replication lag:** follower lag relative to the leader, un-replicated and uncommitted log entries.
- **Commit latency:** time from client submission to commit and client response.
- **Disk latency:** durable log flush times; slow storage can make followers miss heartbeats or stall leader commits.
- **Network RTT/loss:** latency, packet loss, and asymmetry between nodes.
- **Election timeout:** must be large enough relative to normal latency and network jitter, yet not so large that recovery stalls.

Key practices:

1. Use common odd node counts like 3 or 5 for majority-quorum clusters; increasing node count must weigh replication and operational costs.
2. Spread nodes across independent failure domains, such as separate hosts or availability zones, so a single outage does not break quorum.
3. Durably persist critical protocol state such as terms, granted votes, and logs as required by the protocol before acknowledging.
4. Never manually delete or edit a node's logs to "make it match the leader"; use official snapshot and synchronization mechanisms.
5. Change membership through protocols supporting safe transitions. In Raft, joint consensus is a common way to avoid windows where two configurations do not intersect.
6. Test crashes, network partitions, disk slowness, packet loss, and restarts in staging environments before production.
7. Include request IDs and terms/epochs in logs to trace decisions and spot operations from stale leaders.

Do not blindly raise timeouts just to suppress elections without finding the root cause. If followers lag due to disk writes or CPU saturation, raising timeouts only masks symptoms without fixing the bottleneck.

## 12. Example: A Five-Node Cluster Handling a Write

Suppose a cluster has nodes A, B, C, D, and E. Majority quorum is three. A is currently leader in term 8.

1. Client sends command `set balance = 500` to A.
2. A appends the command to its log and sends the entry to B, C, D, and E.
3. A receives confirmations from B and C. Together with A, B, and C, the cluster has three copies and reaches quorum.
4. Per the protocol's commit rules, A marks the entry committed and applies the command to its state machine.
5. A replies success to the client; remaining followers receive commit updates in heartbeats or subsequent exchanges.

Suppose A crashes right afterward. B, C, D, and E stop receiving heartbeats. After timing out, a follower with a sufficiently up-to-date log starts term 9 and requests votes. A candidate becomes leader only upon receiving a majority of votes. Entries committed on a quorum cannot disappear when a new leader is elected; log and voting rules protect this guarantee.

If the network splits into `{A, B}` and `{C, D, E}`, the three-node group can elect a new leader and continue committing. A in the two-node group may not yet realize it lost authority. When A sends commands to resources outside the cluster, integrated systems must use terms or fencing tokens to reject stale operations. Once the network reconnects, A adopts the new term and synchronizes its log per protocol.

## 13. Self-Check

**Scenario 1:** The node with the highest ID is elected leader by the Bully algorithm. Does that prove this node holds the newest, safest copy of data?

No. Bully selects a coordinator based on ID and responsiveness; it does not ensure logs were replicated or decisions were committed by a quorum. The system needs separate consensus/data replication mechanisms.

**Scenario 2:** In a five-node cluster, only two nodes can still communicate with each other. Can those two nodes commit new writes under a majority quorum?

No. Majority quorum for five is three. The pair may perform certain local tasks if policy permits, but cannot declare new decisions committed under a majority protocol.

**Scenario 3:** Why does Raft randomize election timeouts?

To reduce the likelihood of multiple followers timing out simultaneously, becoming candidates together, and splitting votes. Randomization helps one candidate win a majority faster.

**Scenario 4:** A candidate receives a majority of votes. Can it immediately reply success to every write request?

No. It has become leader, yet each write command must still be replicated and committed under Raft's log/quorum rules. Electing a leader does not automatically mean new commands have reached consensus.

**Scenario 5:** An old leader is network-partitioned yet keeps sending commands to a shared storage device. What lets the device reject stale commands?

A monotonically increasing fencing token checked by the storage device before executing commands. Once a newer token is accepted, the device rejects any operation carrying an older token.

**Scenario 6:** Can Raft tolerate a node intentionally sending conflicting messages to sabotage consensus?

Not under Raft's standard fault model. Raft tolerates crash faults and certain communication failures, not Byzantine faults. Environments with malicious nodes require BFT protocols and matching security assumptions.

## Conclusion

Leader election helps distributed systems pick a coordinator, while consensus ensures nodes agree on values or the order of committed operations. Timeouts and heartbeats detect suspected failures; quorums, terms, log rules, and commit conditions protect safety when leadership changes or the network splits. Raft and Paxos are two common quorum-based consensus approaches. When integrating with external resources, fencing tokens stop old leaders from continuing to act after losing authority. Sound design defines the fault model, quorum limits, read/write policies, and recovery observability before deployment.
