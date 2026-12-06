# Raft, Leader Election, and Quorum Conditions

## Lesson Objectives

KRaft uses the Raft protocol so multiple Kafka controllers agree on cluster metadata without needing ZooKeeper. To understand KRaft's fault tolerance, you need to understand how Raft elects a leader, replicates the log, determines committed entries, and why a group of nodes must maintain a reachable majority of members.

After this lesson, you will be able to:

- Explain the roles of leader, follower, term, log replication, and commit index in Raft.
- Calculate the number of votes required for a controller quorum to achieve majority and how many nodes can be lost while continuing operation.
- Describe the leader election process when the current controller fails or the network partitions.
- Distinguish KRaft's controller quorum from data partition leaders/ISR.
- Read metadata quorum status and recognize signs of lost quorum.
- Choose controller count, placement, and configuration aligned with fault tolerance requirements.

## 1. Why Does KRaft Need Consensus?

A Kafka cluster has many brokers and many partitions. Brokers must share a consistent view of metadata state, such as:

- Which brokers are participating in the cluster and which have left.
- Which topics exist, how many partitions each topic has, and where replicas are placed.
- Which broker is currently the leader of each partition.
- Topic configurations, ACLs, and related administrative settings.
- Which changes have been accepted and the order of those changes.

If each broker decided metadata independently, nodes could observe conflicting states. For example, two brokers might both believe they are the active controller, or some brokers might apply a topic change while others do not know about it yet.

KRaft solves this problem with a group of controllers maintaining a **metadata log**. The controller group uses Raft to agree on the order of metadata changes. At any point in time, one controller is the leader of the metadata quorum; the remaining controllers follow and replicate the log.

KRaft stands for Kafka Raft. This mechanism replaces the metadata coordination role previously handled by ZooKeeper. Raft is a consensus algorithm tolerant of crash and network failures; it is not designed to tolerate Byzantine nodes intentionally sending forged data.

## 2. Raft Components and Terminology

### 2.1. Leader and Follower

A Raft group has one elected leader and followers. The leader coordinates appending entries to the log; followers receive log copies and report replication progress.

In KRaft:

- **Active controller** is the leader of the metadata quorum. It processes metadata changes and coordinates cluster state.
- **Standby controllers** are followers of the metadata quorum. They replicate the metadata log and can become active controller when the current leader is no longer active.
- **Brokers** serve producers/consumers and store data partitions. A Kafka process can run as broker, controller, or combined depending on deployment configuration.

Example of a three-controller quorum:

```text
              KRaft metadata quorum

       Controller 1       Controller 2       Controller 3
          LEADER             FOLLOWER           FOLLOWER
             |                  ^                  ^
             |---- append ------|------------------|
             |                  |                  |
             +------ commit after majority -------+
```

There is only one valid leader per quorum term. When the leader can no longer communicate with a majority, it cannot continue committing new metadata entries. A new leader must be elected in a new term.

### 2.2. Term and Election

**Term** is a monotonically increasing election generation number. Each time a new election starts, the term increments. Terms help nodes recognize information from an outdated leader.

A node can be in one of these states:

- **Follower:** receives heartbeats and log replication from the leader.
- **Candidate:** starts an election, increments the term, and requests votes from other nodes.
- **Leader:** has received a majority of votes and coordinates log replication in the current term.

If a follower does not receive a heartbeat within the election timeout, it can transition to candidate and start an election. A timeout does not necessarily mean the node is dead; a slow network or JVM pause can also delay heartbeats.

### 2.3. Log, Commit Index, and State Machine

Raft maintains an ordered log. The leader receives new entries, appends them to its log, and sends entries to followers. When an entry has been replicated sufficiently according to quorum rules, it is considered committed. Nodes apply committed entries to their state machines in exact log order.

Three concepts to distinguish:

- **Appended:** an entry has been written to a node's log, but may not yet be confirmed by the quorum.
- **Replicated:** an entry has been copied to one or more followers.
- **Committed:** an entry has satisfied Raft's commit condition; nodes can apply the entry to agreed metadata state.

An entry appearing only on the leader is not yet durable according to the quorum. If the leader fails before the entry commits, the new leader might not retain that entry. Therefore, administrative applications should not equate sending a request over the network successfully with a metadata change being committed.

In standard Raft, the commit index indicates the highest log position confirmed as committed. Raft also has a safety rule regarding terms: a leader does not rely solely on an old-term entry being replicated to a majority to commit it directly; committing an entry from the current term under quorum rules ensures prior entries are safely preserved. Kafka implements Raft for the metadata quorum with protocol and version-specific details.

## 3. Leader Election Process

### 3.1. Election When the Leader Stops Responding

A basic election proceeds in sequence:

1. A follower misses heartbeats within the timeout and suspects the leader is no longer active.
2. The follower transitions to candidate, increments the term, and votes for itself.
3. The candidate sends vote requests to other members.
4. Members receiving the vote request inspect the candidate's term and log freshness.
5. If the candidate receives votes from a majority of members, it becomes leader for that term.
6. The new leader sends heartbeats so followers recognize the current leader and continue replication.

The log freshness check is critical. A candidate with an outdated log must not win simply by sending vote requests first. Nodes vote strictly according to Raft rules, comparing terms and log state to protect committed entries.

### 3.2. Why Can't Two Valid Leaders Exist in the Same Term?

A node votes for at most one candidate in a given term under election rules. Two different candidates cannot simultaneously win a majority in the same member set if any two majorities must overlap.

Example with a 3-voter quorum, majority is 2:

```text
Possible winning vote groups:
  Candidate A: Controller 1 + Controller 2 = 2 votes
  Candidate B: Controller 2 + Controller 3 = 2 votes

Both groups contain Controller 2.
Controller 2 cannot vote for both A and B in the same term.
```

With a stable quorum, any two majorities always intersect. Combined with the one-vote-per-term rule and log freshness checks, Raft prevents two valid leaders from committing conflicting log branches.

### 3.3. Split Brain and Network Partitions

A network partition occurs when one group of nodes cannot communicate with the rest. For example, three controllers are split into a two-node group and a one-node group.

- The two-node group can achieve majority, elect a leader, and continue committing metadata if other conditions are met.
- The one-node group lacks majority, so it cannot elect a valid leader or commit new metadata.
- If the old leader lies on the minority side, it loses the ability to commit. Upon learning of the new term, it must follow the new leader.

This is how Raft prevents split brain at the consensus layer. The minority side may still have running processes and hold some local data, but it has no authority to decide new metadata for the cluster.

## 4. Quorum Conditions

### 4.1. What Is Majority?

A standard Raft quorum requires a **strict majority** of the total voters:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Where:

- `N` is the total number of voters configured in the quorum.
- `Q` is the minimum number of voters that must participate to achieve majority.

Half is not enough. With four voters, three votes form a majority; two votes are only half and are insufficient.

### 4.2. How Many Failed Nodes Can Be Tolerated?

If a quorum has `N` voters and needs `Q` voters to operate, the maximum number of voters that can be lost while retaining majority is:

\[
f = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

Example table:

| Voters (N) | Majority (Q) | Tolerable voter failures (f) | Quorum resilience |
|---:|---:|---:|---|
| 1 | 1 | 0 | Losing the single node loses quorum |
| 2 | 2 | 0 | Both must remain active |
| 3 | 2 | 1 | Can lose one voter |
| 4 | 3 | 1 | Can lose one voter |
| 5 | 3 | 2 | Can lose two voters |
| 6 | 4 | 2 | Can lose two voters |
| 7 | 4 | 3 | Can lose three voters |

Hence, quorums with an odd number of voters are typically chosen. Four voters provide no more fault tolerance than three voters, yet require three votes instead of two. Similarly, six voters tolerate no more failures than five voters.

### 4.3. Example of a Three-Controller Quorum

With three controller voters, the quorum requires two nodes:

```text
Normal state:
  C1 leader + C2 follower + C3 follower
  3/3 nodes reachable -> quorum satisfied

One controller fails:
  C1 leader + C2 follower + C3 down
  2/3 nodes reachable -> quorum still satisfied

Two controllers fail:
  C1 down + C2 down + C3 remaining
  1/3 nodes reachable -> quorum lost
```

When leader C1 fails while C2 and C3 can still communicate, one of them can be elected as the new leader. During the election, operations needing metadata commits may be delayed or temporarily fail. Once the new leader stabilizes, the quorum can proceed.

### 4.4. Quorum Requires Both Count and Reachability

Having enough running processes does not guarantee quorum. Voters must be able to reach each other via the controller listener and exchange vote/replication requests.

For example, all three controllers are running, but a firewall blocks traffic between C1 and C2/C3 while C2 and C3 can still communicate. Group C2+C3 has a majority and can continue; C1 is in the minority and cannot commit. If all three nodes are completely isolated from each other, the cluster has no communicating majority.

Factors that can prevent quorum from being met:

- Controller processes stopped or crashed.
- Network failure between controllers, missing routes, or firewall blocks.
- DNS/hostname of controller listeners failing to resolve properly.
- Controller CPU, disk, or GC overload delaying heartbeats and replication.
- Metadata log disk errors or out-of-space conditions.
- Inconsistent voter, node ID, or listener configurations.

## 5. KRaft Controller Quorum and Partition Replication Are Two Different Mechanisms

This is the most important point when reading Kafka status. Both mechanisms have leaders and followers, yet they manage different data types and use different decision rules.

| Aspect | KRaft controller quorum | Partition replication |
|---|---|---|
| Purpose | Agree on cluster metadata | Replicate data records of a topic partition |
| Log | Metadata log of the controller quorum | Data log specific to each partition |
| Leader | Active controller of the quorum | Leader replica of a partition |
| Follower | Standby controller | Follower replicas on brokers |
| Coordination mechanism | Raft consensus and voter majority | Kafka partition replication, ISR, and leader election |
| Commit/ack condition | Majority of metadata quorum voters | Per ISR, `acks`, `min.insync.replicas`, and producer/broker configs |
| Scope | Cluster metadata | A specific partition |

The Raft controller quorum does not copy payloads of all topics into the metadata log. Business records remain stored in partition replicas on brokers. Likewise, a partition's ISR is not the voter set of the controller quorum.

### 5.1. Leader of the Metadata Quorum

The active controller is the leader of the Raft quorum. When a broker registers, a topic is created, or partition assignments change, the controller processes the metadata change and writes to the metadata log. The change is applied as committed metadata only when quorum consensus is reached.

If the controller quorum loses majority, the cluster cannot commit new metadata changes. Administrative operations and control plane decisions requiring the controller may be disrupted. Some existing data flows may continue if relevant partition leaders and replicas remain active; however, re-electing partition leaders or applying cluster changes can be affected because the control plane lacks quorum.

### 5.2. Leader of a Data Partition

Each partition has one leader replica and may have follower replicas. Producers send records to the leader. Followers fetch data from the leader, and Kafka tracks the set of synchronized replicas called the ISR (in-sync replicas).

When a partition leader fails, the controller uses replica state and leader election policies to choose a new leader. This is a decision about one partition, not a Raft leader election of the controller quorum.

For a producer with `acks=all`, the broker acknowledges writes based on ISR status. `min.insync.replicas` sets the minimum ISR threshold to accept writes. For example, RF=3 and `min.insync.replicas=2` allows writes when at least two replicas are in the ISR; if ISR drops below the threshold, writes can be rejected. This differs from a three-voter controller quorum needing two votes to commit metadata.

### 5.3. The Two Layers Can Affect Each Other But Cannot Replace Each Other

A cluster can have a healthy metadata quorum while a partition loses all eligible replicas, leaving that partition offline. Conversely, partitions may still have active leaders and replicas while the controller quorum is experiencing issues; existing data flows may continue within existing state limits, but the cluster loses the ability to perform many control plane changes.

Therefore, when seeing a "quorum" error, determine whether it refers to:

- The metadata controller quorum lacking majority.
- A partition's ISR dropping below `min.insync.replicas`.
- A partition having no eligible replica to serve as leader.
- A consumer group or another system using the term quorum in its own context.

Do not handle every situation by arbitrarily increasing replication factor or adding controllers.

## 6. Choosing Controller Count and Placement

### 6.1. Voter Count

For fault-tolerant production, three voters are a common configuration to tolerate one controller failure; five voters can tolerate two controller failures at the cost of higher operational overhead and a majority requirement of three.

Adding more controllers does not always make a cluster healthier. Voter count should be chosen based on simultaneous failures to tolerate, latency across failure domains, and operational capacity. The quorum must maintain majority during maintenance, upgrades, or loss of an infrastructure zone.

### 6.2. Distributing Across Failure Domains

Three controllers placed on the same physical machine or in the same availability zone can all be lost when that host or zone fails. To leverage quorum fault tolerance, distribute voters across independent failure domains, such as three racks or three availability zones where infrastructure allows.

At the same time, ensure:

- Controller listeners have stable DNS, routing, and firewalls across voters.
- Sufficient CPU and RAM so controllers process metadata and heartbeats on time.
- The metadata log resides on durable storage with appropriate capacity and I/O.
- System clocks are synchronized to ease logging and incident investigation, even though Raft does not rely on wall-clock timestamps to determine log order.
- Upgrade procedures never take down too many voters simultaneously and break majority.

### 6.3. Dedicated Controller vs. Combined Broker/Controller

Kafka can run controller-only nodes or combined broker/controller nodes depending on deployment model and version.

- **Dedicated controller** isolates control plane load from producer/consumer load and broker disk I/O. This is typically suitable for large production clusters or where resource isolation is needed.
- **Combined broker/controller** saves resources and is simpler for local, development, or small clusters. However, an overloaded broker can affect the controller running in the same process.

Do not take a lab combined configuration as the default for high-load production. Decisions must be based on resources, topology, failure domains, and the deployment guidelines for your Kafka version.

## 7. Configuring and Observing a KRaft Quorum

### 7.1. Identifying Controller Nodes

In KRaft, `process.roles` defines a process's role. For example, a dedicated controller node may use:

```properties
process.roles=controller
node.id=1
controller.listener.names=CONTROLLER
listeners=CONTROLLER://controller-1.example.internal:9093
```

Broker nodes can use `process.roles=broker`; combined nodes can use `process.roles=broker,controller` if the deployment model allows.

Declaring quorum members depends on the quorum mode and Kafka version. With static quorum configurations on versions using `controller.quorum.voters`, the voter list looks like:

```properties
controller.quorum.voters=1@controller-1.example.internal:9093,2@controller-2.example.internal:9093,3@controller-3.example.internal:9093
```

Newer Kafka versions support dynamic controller quorums and use different bootstrap/membership mechanisms, such as `controller.quorum.bootstrap.servers`. Do not mix static and dynamic configurations; follow the exact documentation for your Kafka version and cluster storage formatting process. `node.id` must be unique within the cluster and controller listeners must be reachable by voters.

### 7.2. Checking Quorum Status

Kafka provides `kafka-metadata-quorum.sh` to inspect the metadata quorum. For example:

```bash
kafka-metadata-quorum.sh \
  --bootstrap-server localhost:9092 \
  describe --status
```

This command can display information such as:

- `LeaderId`: the node currently leading the metadata quorum.
- `LeaderEpoch`: the term/epoch of the current leader.
- `HighWatermark`: the metadata log position committed by the quorum.
- Voter list and related status.

To check metadata quorum replication progress:

```bash
kafka-metadata-quorum.sh \
  --bootstrap-server localhost:9092 \
  describe --replication
```

Field names and output format can vary by Kafka version. Inspect leader, epoch, high watermark, and follower log lag together; seeing a single `LeaderId` is not sufficient to conclude all voters are healthy.

### 7.3. Warning Signs

Watch for these signs:

- No metadata quorum leader or repeated continuous elections.
- Follower metadata log lagging far behind the high watermark.
- Controller listener connection errors or timeouts.
- High controller CPU, GC pauses, or disk latency.
- Metadata change requests timing out or failing.
- Voters frequently disconnecting and rejoining.

A single election after intentionally stopping a leader can be normal behavior. Unexplained repeated elections usually indicate network, resource, or quorum configuration issues requiring investigation.

## 8. What Happens When Quorum Is Lost?

When the number of reachable voters drops below majority:

1. No candidate can receive enough votes to become a valid leader.
2. The old leader cannot commit new metadata entries because it cannot confirm majority.
3. Administrative operations requiring metadata updates may time out or fail.
4. The cluster cannot fully execute control plane changes, such as handling certain broker/partition assignment updates or re-electing partition leaders when controller intervention is needed.
5. Once connectivity to enough voters is restored, an election can occur and the quorum resumes from the committed metadata log.

Never arbitrarily delete the metadata log, alter the voter list, or reformat storage to "restart the quorum." Such actions can destroy committed metadata state or produce a cluster with a divergent history. First determine which nodes still have data, which voters are reachable, the leader epoch, and the high watermark; then follow the recovery procedure appropriate to your version and topology.

## 9. Example of Quorum Calculation and Failure Scenarios

Suppose a cluster has five controller voters: C1, C2, C3, C4, C5.

Required majority:

\[
Q = \left\lfloor \frac{5}{2} \right\rfloor + 1 = 3
\]

The cluster can lose at most two voters and still retain quorum.

| Scenario | Reachable voters | Quorum intact? | Result |
|---|---:|---|---|
| Normal | 5/5 | Yes | Leader commits metadata normally |
| C5 stopped | 4/5 | Yes | Quorum continues operating |
| C4 and C5 stopped | 3/5 | Yes | Still has majority; little margin for another failure |
| C3, C4, and C5 stopped | 2/5 | No | Cannot elect a leader or commit new metadata |
| Network split 3 nodes vs. 2 nodes | 3/5 group | 3-node group has quorum | 2-node group cannot commit metadata |

If the current leader is in the two-node group, the three-node group can elect a new leader after timeout. If the three-node group is isolated and the old leader is already inside it, the majority group can continue when election and log freshness conditions are met.

## 10. Controller Quorum Operations Checklist

Before deploying or modifying a KRaft quorum, verify:

- Voter count is selected based on tolerable controller failures.
- Voters are distributed across independent failure domains.
- Each node has a unique `node.id` and correct `process.roles`.
- Controller listeners resolve DNS and are reachable between voters.
- Static/dynamic quorum config matches the Kafka version.
- Metadata log storage is durable and appropriately sized.
- Upgrades or maintenance never stop more voters than majority can tolerate.
- Dashboards/alerts exist for leader epoch, high watermark, replication lag, and elections.
- Recovery procedures exist for lost majority; metadata storage is never reformatted arbitrarily.
- Controller quorum alerts are distinguished from ISR/under-replicated partition alerts.

## 11. Self-Check Questions

1. What type of data does KRaft use Raft to agree upon in a Kafka cluster?
2. What is the difference between follower, candidate, and leader in Raft?
3. What role does term play when an old leader returns after a network partition?
4. Why is an entry newly appended on the leader not necessarily committed?
5. What is the formula for majority quorum with `N` voters?
6. How many controller failures can three controller voters tolerate? Why can't two controllers tolerate one failure?
7. Why do four voters not increase fault tolerance compared to three voters?
8. How do KRaft active controller election conditions differ from partition leader election conditions?
9. Do `min.insync.replicas` and controller quorum majority have the same meaning?
10. When controller quorum is lost, why might some existing data streams keep running while metadata changes are disrupted?

## Conclusion

Raft allows KRaft to maintain an ordered metadata log by electing a leader and committing changes only when a voter majority is reached. With `N` voters, quorum requires `floor(N/2)+1`; thus three voters tolerate one failure and five voters tolerate two failures while remaining nodes can communicate. The controller quorum manages cluster metadata, while partition leaders/ISR manage data record copies. Distinguishing these two mechanisms is foundational for designing controller topologies, interpreting alerts, and recovering Kafka clusters safely.
