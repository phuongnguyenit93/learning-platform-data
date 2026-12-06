# Roles of Controller Quorum, Active Controller, and Voter

## KRaft Needs a Mechanism to Agree on Cluster Metadata

A Kafka cluster does more than store records in topics. The cluster must also agree on control information such as which brokers are participating, which topics exist, how many partitions a topic has, which brokers hold replicas, who the partition leader is, and which configurations are in effect. This information is the cluster metadata.

In the KRaft architecture, Kafka uses a group of controllers and a Raft-style consensus protocol to store, replicate, and decide metadata. This group is called the **controller quorum**. One member is elected as the **active controller** (the leader of the metadata quorum); members with voting rights are called **voters**. The active controller coordinates metadata changes, while the quorum ensures changes are committed in a consistent history.

This forms Kafka's control plane. Producers and consumers still exchange records directly with brokers; the controller does not sit in the data path of every application record. However, if the controller quorum loses its ability to reach consensus, administrative operations and cluster state transitions can stall, gradually impacting recovery and partition coordination.

In the KAFKA module, understanding the controller quorum alongside topics, partitions, offsets, producers, consumer groups, replication, and KRaft is essential for implementing event streaming with Java/Spring Kafka, handling retries, ordering, and transactions, integrating Kafka Connect/Streams, and monitoring and recovering clusters.

## 1. Which Parts of Kafka Does the Controller Manage?

### 1.1 Metadata and the Control Plane

The controller is responsible for coordinating cluster-level state. Typical responsibilities include:

- Managing broker registration and liveness status.
- Managing topic metadata, partitions, replica assignments, and related configurations.
- Tracking broker/replica status and coordinating partition leader changes when needed.
- Processing metadata changes such as topic creation or deletion, configuration updates, and assignment changes.
- Distributing new metadata so brokers update the state they use when serving clients.

The controller does not store all business data of topics. Records such as `OrderCreated` or `PaymentCompleted` are stored in partitions on brokers. KRaft's metadata log records structural and state changes of the cluster, such as a topic being created, replicas being assigned to a partition, or topic configurations changing.

### 1.2 Controllers and Brokers Can Run on the Same or Separate Nodes

Kafka supports two common deployment models:

- **Dedicated controller:** nodes with the controller role focus exclusively on the metadata quorum; broker nodes focus on serving data. This is usually preferred for production clusters needing scalability and resource isolation.
- **Combined broker/controller:** the same node acts as both broker and controller. This is convenient for development environments or small clusters, though node resources and failures simultaneously affect both the control plane and data plane.

A node can have `process.roles=controller`, `process.roles=broker`, or both roles depending on the deployment configuration. In the dedicated controller model, the number of brokers does not equal the number of voters; only nodes participating in the controller quorum vote on the metadata log.

```mermaid
flowchart TB
    subgraph ControlPlane[Control plane: KRaft controller quorum]
      C1[Controller 1: Voter, Active Controller]
      C2[Controller 2: Voter]
      C3[Controller 3: Voter]
      C1 <--> C2
      C1 <--> C3
      C2 <--> C3
    end
    subgraph DataPlane[Data plane: Kafka brokers]
      B1[Broker 1]
      B2[Broker 2]
      B3[Broker 3]
      B1 --- B2
      B2 --- B3
    end
    C1 -->|Metadata and control commands| B1
    C1 -->|Metadata and control commands| B2
    C1 -->|Metadata and control commands| B3
    Client[Producer / Consumer] --> B1
    Client --> B2
    Client --> B3
```

The diagram illustrates controllers and brokers as two logical role groups. In combined mode, a single node can appear in both logical planes.

## 2. What Is the Controller Quorum?

The controller quorum is the set of controller voters cooperating via Raft to maintain an agreed-upon metadata log. Voters hold copies of the metadata log, and one voter is elected as leader. In Kafka, this leader is the active controller.

The quorum uses the majority principle. A metadata change is considered committed only when acknowledged under the consensus condition of a majority of voters. Thus, a single voter or a network-isolated minority cannot unilaterally decide a metadata history different from the rest of the cluster.

If a quorum has \(N\) voters, the minimum number of votes required for a majority is:

\[
QuorumSize = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

The number of voters that can be lost while still preserving majority is:

\[
FailuresTolerated = N - QuorumSize
\]

### 2.1 Examples with 3 and 5 Voters

| Number of voters | Votes needed (majority) | Voters that can be lost while keeping quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

With 3 voters, the quorum needs 2 votes. If one controller stops or loses connectivity, the remaining two voters can still elect a leader and commit metadata. With 5 voters, 3 votes are required and up to 2 voter failures can be tolerated.

An odd number of voters is usually more efficient for fault tolerance. Four voters still require 3 votes, the same as a 3-voter configuration, so adding a fourth voter does not increase the number of tolerable failures. More voters also increase communication, storage, and operational overhead; you should not increase the count just to have a larger number.

### 2.2 Quorum Does Not Require Every Voter to Be Alive

Raft is designed to keep operating when part of its membership is unavailable, as long as a majority can communicate and reach agreement. A failed voter can restart, catch up on the metadata log, and rejoin the quorum.

Conversely, if the number of reachable voters drops below majority, the quorum cannot commit new metadata. A minority group must not unilaterally continue as if it were the entire cluster, as doing so could create two conflicting metadata histories.

### 2.3 Placing Voters in Independent Failure Domains

With 3 voters, distribute them across independent servers, racks, or availability zones when infrastructure allows. If all 3 controllers reside on the same physical host or in the same failure domain, a single underlying incident can take down the entire quorum despite having three voters.

When designing controller placement, consider:

- Never place a majority of voters in the same failure domain that could fail together.
- Network links between controllers must be stable, have appropriate latency, and be protected.
- Disks storing the metadata log must be durable with suitable capacity and IOPS.
- Maintain node recovery procedures so voters can return and catch up on the log.

Do not spread voters across high-latency network regions or unstable links merely for geographic distribution. Raft requires exchanging heartbeats, votes, and log entries; slow networks can cause frequent elections or lengthen commit latency.

## 3. What Is the Active Controller?

The active controller is the voter currently serving as leader of the controller quorum. At any given time, a healthy metadata quorum has only one valid leader. The active controller receives and coordinates metadata changes, writes them to the metadata log, and replicates the log to other voters according to the Raft protocol.

The remaining controller voters act as followers while a leader exists. They maintain log replicas, monitor leader liveness, and participate in voting when a new leader election is needed. Followers do not independently claim authority to commit metadata changes.

### 3.1 The Active Controller Is Not a Partition Leader

These two leader concepts address different scopes:

| Role | Scope | Responsibility |
|---|---|---|
| Active controller | Entire cluster metadata quorum | Coordinates metadata and cluster state |
| Partition leader | A specific partition | Handles produce/fetch operations per partition mechanics |

A cluster has only one active controller at a time, whereas it can have hundreds or thousands of partition leaders distributed across many brokers. The active controller can decide or coordinate partition leader transitions, but it does not directly process every record sent by producers to a partition.

### 3.2 How Is the Active Controller Elected?

KRaft uses Raft's leader election mechanism. When the controller quorum starts or the current leader is no longer considered active, voters monitor heartbeats and timeouts to determine when a new leader election is needed.

Conceptually, the process proceeds as follows:

1. A voter that does not receive a valid heartbeat from the leader within the configured timeout transitions to a state eligible to run for election.
2. A voter increments the election term/epoch and sends vote requests.
3. Voters cast votes following Raft rules, which account for the candidate's term and how up-to-date its log is.
4. A candidate receiving a majority of votes becomes the new leader.
5. The new leader continues synchronizing and committing the metadata log across the quorum.

```mermaid
sequenceDiagram
    participant V1 as Voter 1
    participant V2 as Voter 2
    participant V3 as Voter 3
    V1->>V2: RequestVote (new term)
    V1->>V3: RequestVote (new term)
    V2-->>V1: VoteGranted
    V3-->>V1: VoteGranted
    Note over V1,V3: V1 has 2/3 majority and becomes active controller
    V1->>V2: Append metadata records
    V1->>V3: Append metadata records
    V2-->>V1: Replication progress
    V3-->>V1: Replication progress
```

The diagram is a conceptual illustration. The actual protocol also involves conditions on terms, log offsets, commit state, heartbeats, and handling split votes when multiple candidates run simultaneously.

### 3.3 Terms and Epochs Prevent Stale Leaders from Continuing Control

Raft uses terms (election periods) to distinguish leader generations. When a new leader is elected, the term increments. Messages or decisions belonging to an older term cannot be treated as the latest authority once the quorum has moved to a higher term.

Kafka also uses epochs and metadata offsets to track progress and detect stale state. These mechanisms help brokers and controllers distinguish committed metadata from unconfirmed changes, while preventing an old controller from continuing to act as leader after losing authority.

## 4. Voter, Follower, and Observer

### 4.1 Voter

A voter is a member with voting rights in the controller quorum. A voter:

- Participates in electing the active controller.
- Stores and replicates the metadata log.
- Acknowledges log progress under the Raft protocol.
- Is counted in the total membership when calculating majority.

The active controller is also a voter; leader is not a role outside the quorum. When the active controller changes, another voter can be elected as leader.

### 4.2 Follower Voter

A follower voter is a voter not currently holding the leader role. It receives the metadata log from the leader, persists a copy, and votes in elections. If the leader fails, a follower with a sufficiently up-to-date log that secures a majority can become leader.

Followers remain essential to quorum availability. In a 3-voter cluster, if the leader is lost and only one follower remains active, that voter cannot achieve majority on its own. At least two reachable voters are required to elect a leader and commit metadata changes.

### 4.3 Observer

Some KRaft versions/configurations support controller observers. An observer can follow and replicate the metadata log, but it does not vote and is not counted toward majority. Observers are useful when you want a node to stay up-to-date with metadata without altering the quorum denominator or required vote count.

For example, if a quorum has 3 voters and adds 1 observer, the majority remains 2 out of 3 voters; the observer does not turn the quorum into 4 voters and does not increase the number of tolerable voter failures. If membership needs to change, follow the membership procedures and features supported by your Kafka version.

Do not call every controller follower an observer. A follower voter still holds voting rights; an observer does not. This distinction is critical when calculating quorum and planning incident response.

## 5. How Is the Metadata Log Committed?

KRaft stores metadata changes as a sequence of records in the metadata log. The active controller receives valid changes, appends records to the log, and replicates them to voters. Once Raft's majority condition is satisfied, the record is considered committed. Controllers and brokers then apply the committed metadata according to their synchronization flow.

For example, when creating topic `payments` with 6 partitions:

1. The topic creation request is handled in the control plane.
2. The active controller determines the metadata changes required, including the topic and partition assignments.
3. The changes are written to the metadata log and replicated within the controller quorum.
4. Once the metadata records are committed, the new state is applied and distributed to brokers.
5. Brokers update their local metadata to serve producers/consumers and manage the corresponding replicas.

The metadata log is not a regular business topic created by applications to send events. It is an internal log for cluster state. KRaft can generate metadata snapshots to reduce the amount of log replay needed when a controller starts or recovers; a snapshot captures metadata state at a given offset, while the log continues holding changes after the snapshot.

### 5.1 Commit Differs from Append Alone

A record may be written on the leader without yet being confirmed by the quorum. If the leader fails before the record is committed, the new leader follows the valid log state agreed upon by the quorum; do not assume every newly appended record is already effective metadata.

For administrative operations, applications should wait for responses from the Kafka Admin API and handle timeouts safely. A timeout does not necessarily prove the change failed; the client might fail to receive the response even though the change was committed. When retrying, inspect the current state or use appropriate idempotent operations.

### 5.2 Snapshots and Recovery

When the metadata log grows long, controllers can create snapshots to restore state without replaying the entire history from the beginning. A snapshot does not replace the quorum; it is an optimization for recovery and metadata synchronization. A new or lagging voter may need to fetch a snapshot plus subsequent records to catch up with the leader.

## 6. What Happens When Controllers Fail?

### 6.1 Active Controller Stops While Majority Remains

Suppose a cluster has 3 voters. Voter 1 is the active controller and stops. The remaining two voters can still communicate and elect a new leader. During the election and synchronization window, metadata operations may temporarily slow down or time out. Once the new leader stabilizes, the quorum resumes processing metadata changes.

```mermaid
flowchart TB
    subgraph Before[Before failure]
      A1[Controller 1: Active] --- A2[Controller 2: Follower]
      A1 --- A3[Controller 3: Follower]
    end
    subgraph After[After election]
      B1[Controller 1: Down]
      B2[Controller 2: Active] --- B3[Controller 3: Follower]
    end
```

### 6.2 Losing Majority

If 2 out of 3 voters stop or are network-isolated, the remaining voter cannot form a quorum on its own. The metadata log cannot commit new changes and the cluster cannot elect a new valid active controller from the minority.

Brokers may still retain previously received metadata, and existing partition leaders may continue serving some data plane traffic for a period of time. However, controller-dependent operations, broker registration/heartbeats, metadata updates, and new leader coordination will be affected. Do not treat the fact that existing producers/consumers are still running as proof that the controller quorum is healthy.

### 6.3 A Broker Failure Does Not Equal a Controller Voter Failure

In the dedicated controller model, a broker can fail while the controller quorum remains healthy. The active controller observes the broker state change and can coordinate replicas/partitions according to metadata and cluster policy. Conversely, a controller can fail while brokers continue serving existing partitions.

In combined mode, a single node failure simultaneously removes both the broker and the controller voter running on that node. Therefore, a single incident can impact both the data plane and the control plane.

## 7. Distinguishing the Controller Quorum from Partition Replication

These are two distinct mechanisms and must not be conflated:

| Aspect | Controller quorum (KRaft) | Partition replication |
|---|---|---|
| Goal | Consensus on cluster metadata | Replication of a partition's records |
| Members | Controller voters | Brokers holding replicas of the partition |
| Leader | Active controller | Partition leader |
| Mechanism | Raft majority over voters | Leader/follower replication and ISR |
| Data | Metadata log and snapshots | Records inside topic partitions |
| Acknowledgment condition | Majority of voters under Raft | Per `acks`, ISR, and related replication configs |

For example, a controller quorum has 3 voters and partition `orders-0` has replication factor 3. These are two different member sets, even though in combined mode a single node may act as both a voter and a broker holding replicas. The controller quorum needs 2/3 voters to commit metadata; a partition write with `acks=all` relies on the partition's ISR and `min.insync.replicas`, not on controller voter votes.

If a partition has replication factor 3 and `min.insync.replicas=2`, whether a producer can write when one replica fails depends on ISR status and `acks`. That reveals nothing about how many voters are alive in the controller quorum. Conversely, the controller quorum may lose majority while some partitions still have sufficient ISR to serve current traffic.

## 8. Conceptual Controller Quorum Configuration

In static quorum deployments on Kafka versions supporting this configuration, controller nodes typically have properties similar to:

```properties
process.roles=controller
node.id=1
listeners=CONTROLLER://controller-1:9093
controller.listener.names=CONTROLLER
controller.quorum.voters=1@controller-1:9093,2@controller-2:9093,3@controller-3:9093
metadata.log.dir=/var/lib/kafka/metadata
```

Other controller nodes use their own `node.id` and declare matching membership. Broker-only nodes use the `broker` role and configure endpoints to connect to the controller quorum. In combined mode, `process.roles` can include both `broker,controller`.

Kafka supports different quorum configuration mechanisms depending on version, including static membership and dynamic quorum. Some newer releases use bootstrap server settings for the controller quorum and dynamic membership management workflows; do not blindly copy `controller.quorum.voters` from an older guide to a newer version without checking version-specific documentation. Also distinguish bootstrap addresses used to discover the quorum from the actual voter membership list.

Configuration items that must be consistent:

- Unique `node.id` for every Kafka node.
- Appropriate `process.roles` matching the topology.
- Controller listener and reachable/advertised addresses properly configured between controllers.
- Listener security, authentication, and ACLs suited to the environment.
- Metadata log directory located on durable storage and actively monitored.
- Voter membership managed consistently with the version's quorum mode.

Never delete the metadata log or change a node ID casually to fix a controller that fails to start. The metadata log holds quorum state; improper deletion or membership edits can break recoverability or produce inconsistent cluster identity.

## 9. Monitoring Controller Quorum Health

The controller quorum should be monitored as a critical service. Do not merely check that the Java process is running; verify the leader, voter reachability, metadata log replication, and election timings.

Key signals to watch include:

| Category | What to observe | Abnormal signs |
|---|---|---|
| Leader | Current active controller, leader changes | Repeated elections or no stable leader |
| Quorum | Reachable voters and majority | Available voters approaching or falling below majority |
| Metadata log | Log end offset, committed offset, follower lag | Voters falling behind the leader or slow commits |
| Election | Election rate, heartbeat timeout, leader election duration | Multiple elections within a short period |
| Infrastructure | Network latency/loss, disk latency, CPU, GC | Delayed heartbeats, I/O bottlenecks, or paused controllers |
| Broker registration | Broker heartbeats and registration state | Brokers marked disconnected while their processes remain alive |

Exact metric names and query tools can vary by Kafka version and monitoring stack. When deploying, verify metrics via JMX/metrics endpoints on your exact Kafka version, then configure alerts based on baseline and SLO rather than arbitrary thresholds.

### 9.1 Checklist When the Controller Quorum Has Issues

1. Identify which node is currently the active controller and which nodes are voters.
2. Check how many voters are running and reachable; compare against majority.
3. Inspect controller logs for election timeouts, vote requests, network errors, or metadata log errors.
4. Check the metadata log disk, permissions, free space, and I/O latency.
5. Verify listeners, DNS, firewalls, TLS/SASL, and `node.id` configuration.
6. Recover failed nodes under current membership; observe log catch-up.
7. Confirm a stable active controller exists, metadata commits resume, and broker registrations return to normal.
8. Check partition leaders/ISR separately to confirm the data plane has stabilized.

Do not try to force a minority voter to become leader by modifying membership or deleting data before determining quorum state. Before special recovery actions, preserve data copies and follow the recovery procedure for your running Kafka version.

## 10. Operational Example: Creating a Topic During Controller Leader Change

Suppose a cluster has three controller voters `C1`, `C2`, `C3`; `C1` is the active controller. An administrator submits a request to create topic `payments`.

1. The request is sent via the Kafka Admin API to an appropriate broker.
2. The request is forwarded to the control plane for the active controller to process.
3. `C1` generates metadata records for the topic and partition assignments.
4. The metadata records are replicated to voters.
5. When a majority acknowledges under Raft, the change is committed.
6. Brokers receive the new metadata and update the topic state.

If `C1` stops after sending records but before the client receives a response, two outcomes are possible: the change was not committed, or it was committed but the response did not reach the client. Therefore, a client receiving a timeout should not immediately conclude the topic definitely does not exist. Query metadata or check state before retrying topic creation.

If `C1` stops before metadata is committed, `C2` and `C3` can elect a new active controller and continue from the quorum-agreed log. If only one voter remains active, no new leader can be elected and no new metadata can be committed until quorum is restored.

## 11. Common Misconceptions

**"Every broker is a voter."** Incorrect in the dedicated controller model. Only nodes participating in the controller quorum as voters count toward majority. Broker-only nodes are not automatically voters.

**"The active controller is the leader of every partition."** The active controller is the leader of the metadata quorum. Each partition has its own partition leader served by a broker.

**"With three controllers, all three must be active to write metadata."** A 3-voter quorum only needs a majority of 2. One voter can be unavailable and the quorum continues operating.

**"Observers also count toward majority."** Observers do not vote and do not count as voters. Distinguish observers from follower voters.

**"Losing the controller quorum means all producers/consumers stop immediately."** Not necessarily. Some existing partitions may continue serving based on broker state and known metadata, though control plane operations and coordination/recovery are affected.

**"The controller quorum and ISR are the same quorum."** The controller quorum agrees on metadata via Raft; ISR reflects in-sync replicas of each partition and participates in data write acknowledgment rules. The two mechanisms have different members, data, and goals.

## Conclusion

The controller quorum is the foundation of metadata consensus in KRaft. Voters participate in leader elections and replicate the metadata log; the active controller is the voter serving as leader, coordinating cluster state changes. Majority enables the cluster to continue operating when a subset of voters fails, while preventing a minority group from creating a divergent metadata history.

When operating KAFKA, distinguish the active controller from partition leaders, voters from observers, and the controller quorum from partition ISR. Design an odd number of voters across independent failure domains, monitor the quorum and metadata log, verify configuration against your exact Kafka version, and rehearse leader and voter recovery. These practices keep the control plane stable so brokers can continue serving event streaming predictably.
