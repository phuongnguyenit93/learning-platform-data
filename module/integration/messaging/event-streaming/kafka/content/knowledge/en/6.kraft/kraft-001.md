# Why Kafka Needs a Consensus Mechanism for Metadata

A Kafka cluster can contain thousands of topics, partitions, brokers, and replicas. For producers to send records to the right place, consumers to find the right leader, and brokers to coordinate data replication, every node must share the same picture of the cluster structure. That picture is **metadata**.

Metadata changes continuously: brokers join or leave the cluster, topics are created or deleted, partitions are reassigned, leaders change, replicas enter or leave the ISR, and topic configurations are updated. If brokers see different versions of metadata, they may route requests incorrectly or make conflicting decisions. Kafka needs a consensus mechanism to establish a single order of metadata changes and ensure that critical changes are recognized only after being accepted by a sufficiently large group of controllers.

In the KRaft architecture, Kafka uses **Raft consensus** for the metadata quorum. This lesson explains the problem that consensus solves, how the metadata log is committed, what happens when a controller fails, and why this mechanism differs from event data replication.

## 1. Metadata Is the Control Map of a Kafka Cluster

Metadata describes how a Kafka cluster is organized and how brokers coordinate. It is not the event payload that producers send into topics.

Some key categories in metadata include:

| Metadata group | Examples | Components using it |
|---|---|---|
| Brokers and controllers | Broker ID, registration status, node and controller info | Brokers and controllers |
| Topics and partitions | Topic name, topic ID, partition count, topic configs | Admin client, brokers, producers, and consumers |
| Replica assignments | Which broker holds which partition's replicas | Controllers and brokers |
| Leader and ISR | Which replica is the leader, which replicas are in-sync | Producers, consumers, brokers, and controllers |
| Configurations and features | Retention, record limits, feature levels, ACLs, and cluster configs | Brokers, clients, and controllers |

For example, when a producer wants to write to `orders-3`, it needs to know which broker is currently the leader of partition 3 of topic `orders`. Consumers also need metadata to send fetch requests to the right leader. If a broker has just been replaced but other nodes have not yet agreed on the new metadata, the producer might keep sending to the old broker or to a broker that is no longer the leader.

Kafka can be viewed as two cooperating planes:

- **Data plane:** receives, writes, stores, replicates, and reads records in partitions.
- **Control plane:** manages cluster structure, replica assignments, controller election, and metadata updates.

Metadata is the shared state of the control plane. Brokers may update their metadata caches at slightly different times, but they must all rely on the same committed history of changes. Without a consensus mechanism, multiple nodes could independently make decisions without a unified order.

## 2. What Could Happen If Metadata Had No Consensus?

Suppose a cluster has three brokers A, B, and C. Partition `payments-0` currently has A as leader, with replicas on B and C. After a network failure, some nodes do not receive the latest updates.

If two independent controllers both had decision-making authority, one controller could believe A is still the leader while the other assigns B as the leader. In that situation:

- Producers connected to A might write according to the old state.
- Producers connected to B might write according to the new state.
- Consumers on different brokers might receive inconsistent metadata.
- Brokers might advertise different leaders or replica assignments.
- Topic creation, topic deletion, or configuration changes might be applied in different orders.

The system would struggle to determine which decision is valid. If two controllers act as leader simultaneously, a split-brain risk arises: each side believes it has authority to control the cluster.

Consensus solves this by establishing an ordered source of decisions. At any given time, the metadata quorum has one validly elected leader; changes are written to the metadata log and are considered committed only when they satisfy the quorum majority condition.

This provides two important properties:

- **Safety:** there are never two conflicting committed metadata histories. Nodes cannot independently recognize two different change orders.
- **Liveness:** as long as a majority of quorum members are active and the network is sufficiently stable, the system can elect a leader and continue committing changes.

Safety prioritizes avoiding incorrect state. When majority is lost, Kafka may have to pause metadata changes rather than allowing a minority group to make conflicting decisions on its own.

## 3. From ZooKeeper to KRaft: Bringing Metadata Consensus into Kafka

### 3.1. The Pre-KRaft Model

In Kafka's ZooKeeper-based architecture, Kafka relied on an external system to store and coordinate metadata. ZooKeeper maintained its own quorum and provided consistency guarantees for coordination data.

Kafka elected a controller broker to manage many cluster operations. The controller monitored cluster state, updated information in ZooKeeper, and propagated necessary changes to brokers. Brokers also watched for metadata changes from this coordination system.

That model worked, but operations required managing two systems with coupled roles:

- Kafka stored and replicated event data.
- ZooKeeper stored and synchronized Kafka's control state.

Deployment, monitoring, upgrades, and recovery required understanding the lifecycle of both Kafka and ZooKeeper. When metadata changed, Kafka also had to coordinate between the state in ZooKeeper and the state held by brokers.

### 3.2. KRaft Unifies Metadata Consensus Inside Kafka

KRaft stands for Kafka Raft. Instead of depending on ZooKeeper, Kafka maintains metadata in a log replicated across controllers in the metadata quorum. Raft decides who the leader is, the order of metadata records, and when changes are committed.

Kafka 4.x supports only KRaft; ZooKeeper mode has been removed. Therefore, KRaft is the mandatory architecture for Kafka 4.x deployments.

In KRaft:

- Nodes with the controller role participate in the metadata quorum.
- One controller holds the quorum leader role at a time.
- The remaining controllers are followers or non-leader voters.
- The leader receives and orders metadata changes as records in the metadata log.
- Voters replicate the log and acknowledge the records.
- Metadata is applied as committed state only after the quorum confirms a majority.

KRaft does not mean every business record in topics is written using Raft. Raft is used for cluster metadata consensus. Event data in each partition still uses Kafka's leader/follower replication mechanism.

## 4. How Does the Raft Quorum Work?

### 4.1. A Quorum Is the Group of Members Needed for Majority

A quorum is the minimum number of members required to confirm before a change is committed. With N voters, the majority is:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Raft is typically deployed with an odd number of voters to achieve good fault tolerance at a reasonable node cost.

| Number of controller voters | Votes needed for majority | Voters that can fail while preserving quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

For example:

- With 3 voters, only 2 voters need to acknowledge. If 1 controller fails, the remaining 2 nodes can still maintain quorum.
- If 2 out of 3 voters fail or become unreachable simultaneously, the quorum loses majority. New metadata cannot be committed.
- With 5 voters, the system can tolerate up to 2 voter failures while still having 3 votes.

Two voters are not a good HA choice: both must be active to reach majority, so losing one node loses quorum. Adding more voters is not free either; a larger quorum means more members that must communicate and synchronize. For most production clusters, 3 or 5 controller voters are usually practical to operate.

### 4.2. Leader Election Process

Raft uses terms and votes to determine a valid leader. When a follower does not receive a heartbeat from the leader within the election timeout, it can transition to candidate and request votes from voters.

A node becomes leader only when it receives a majority of votes. Voters cannot grant leadership to two different candidates in the same term. Terms increment across elections, helping nodes recognize messages from a stale leader.

Key points:

1. Followers monitor heartbeats from the current leader.
2. If heartbeats are absent long enough, a follower starts an election and increments the term.
3. The candidate sends vote requests to voters.
4. Voters check the candidate's term and log freshness before voting.
5. The candidate receiving a majority of votes becomes the leader.
6. The new leader continues synchronizing the metadata log with followers.

If two candidates run simultaneously, neither may receive a majority in the first round. A new election will take place afterward. The system prioritizes recognizing only one leader with sufficient votes rather than allowing multiple candidates to decide metadata concurrently.

### 4.3. Committing Metadata Records

After becoming leader, the controller receives metadata changes and appends records to the metadata log. The leader sends the records to followers. Once a majority of voters acknowledge a record according to Raft rules, the record reaches the committed state and can be applied to the metadata state.

~~~mermaid
sequenceDiagram
    participant A as Admin Client
    participant L as Controller Leader
    participant F1 as Controller Follower 1
    participant F2 as Controller Follower 2
    A->>L: Create topic request
    L->>L: Append metadata record
    par Replicate log
        L->>F1: Replicate record
        F1-->>L: Acknowledge
    and
        L->>F2: Replicate record
        F2-->>L: Acknowledge
    end
    Note over L,F2: Majority of voters acknowledged
    L->>L: Mark record committed
    L-->>A: Return result
~~~

With a 3-voter quorum, the leader plus at least one follower form a majority. If the remaining follower is temporarily unreachable, changes can still commit. When the follower returns, it catches up on the missing portion of the log.

If the leader writes a record only to its local disk without majority acknowledgment, that record is not yet considered committed. A new leader elected later can continue from the committed history without compromising metadata consistency.

## 5. What Does the Metadata Log Store?

The metadata log is a sequential history of cluster changes. Each record represents a change or part of the metadata state, for example:

- Creating or deleting a topic.
- Creating partitions and updating replica assignments.
- Changing leaders or replica states.
- Registering a new broker or updating registration status.
- Modifying topic configurations or cluster configurations.
- Changing feature levels, ACLs, and related security metadata.

The metadata log is not a business topic created by applications to store orders or payments. It is an internal log for cluster control state, stored in the metadata directory and replicated across controller voters.

### 5.1. Why Is an Ordered Log Needed?

Suppose an administrator performs three operations:

1. Create topic `orders`.
2. Increase the topic's partition count.
3. Change replica assignments.

If brokers applied these operations in different orders, they could arrive at incompatible views of the topic state. The metadata log provides a single order for committed changes. Nodes can replay the log in that order to rebuild the exact same metadata state.

The log also helps new or recovering nodes catch up with cluster state. Instead of guessing state from fragmented pieces of information, a node can load a snapshot and continue reading newer records.

Consensus does not mean every broker receives metadata in the exact same millisecond. The controller quorum agrees on the order and committed state; metadata updates are then propagated to brokers to update their caches. During propagation, a broker may temporarily hold stale metadata. Brokers and clients must handle responses indicating a leader change, refresh metadata, and continue sending requests to the right node.

### 5.2. Snapshots Speed Up Recovery

If the entire metadata history had to be replayed from cluster creation, recovery time would grow as the log grows. KRaft creates snapshots of the metadata state at a specific offset. Upon startup or recovery, a controller can load a snapshot and replay only the log entries newer than the snapshot.

A snapshot is a starting point to reconstruct state; the metadata log remains the history of changes. Taking snapshots does not replace the quorum, nor does it mean an old snapshot can be arbitrarily copied onto a running controller.

## 6. What Happens When a Controller or Network Fails?

### 6.1. A Follower Fails

Suppose a quorum has three voters: C1, C2, and C3. C1 is leader, while C2 and C3 are followers. C3 shuts down abruptly.

C1 and C2 still hold a 2/3 majority, so they can continue committing metadata. When C3 comes back, it reads its existing log and snapshot state, then syncs the missing entries.

### 6.2. The Leader Fails

If C1 is the leader and stops, C2 and C3 can elect a new leader. The candidate receiving a majority of votes takes over. After the election, the new controller continues processing metadata changes.

During failure detection and leader election, administrative operations requiring metadata changes may temporarily fail or require retries. Management applications should handle transient errors rather than assuming every request always succeeds immediately.

### 6.3. Losing Quorum Majority

If both C1 and C2 fail in a 3-voter quorum, only C3 remains active. C3 cannot unilaterally decide new metadata because it lacks a majority.

This means:

- A new leader cannot be elected without a majority of votes.
- New metadata changes cannot be committed.
- Administrative operations such as creating topics or changing assignments may be disrupted.
- Brokers may continue some data plane operations based on already-committed metadata and existing caches, but operations requiring the controller or failover handling may be affected.

When C1 or C2 recovers and the quorum regains majority, election and synchronization can resume. Do not attempt to bootstrap a new quorum solely from the minority node while old nodes can still return, as improper intervention can create a divergent metadata history.

### 6.4. Network Partition and Split Brain

Suppose a network partition splits a 3-voter controller cluster into two groups: group A with 2 voters and group B with 1 voter. Group A still has a majority, so it can maintain a leader and commit metadata. Group B cannot commit metadata on its own.

When the network recovers, the node in the minority group must synchronize with the history committed by the quorum. Raft's term, voting, and log rules prevent the minority group from independently accepting a conflicting metadata history.

~~~mermaid
flowchart TD
    A["Quorum with 3 voters"] --> B{"Network partition"}
    B --> C["Group A: 2 voters"]
    B --> D["Group B: 1 voter"]
    C --> E["Has majority: continues committing metadata"]
    D --> F["Minority: cannot commit"]
    E --> G["Network recovers"]
    F --> G
    G --> H["Lagging node syncs with committed log"]
~~~

## 7. Metadata Consensus Differs from Event Data Replication

This is a very easy point to confuse when learning KRaft.

| Aspect | Metadata quorum (Raft) | Partition replication |
|---|---|---|
| Purpose | Consensus on cluster control state | Replication of topic event records |
| Members | Controller voters | Brokers holding partition replicas |
| Data | Topics, partition assignments, broker registrations, configs, and other metadata | Record key/value, timestamp, headers, and record batches |
| Leader | Controller leader of the metadata quorum | Separate leader for each partition |
| Mechanism | Raft election, log replication, and majority commit | Kafka leader/follower replication, ISR, and replica fetch |
| Write condition | Metadata record committed by quorum | Producer acknowledgment per `acks`, ISR, and related configs |
| When majority is lost | Cannot commit new metadata | Partition writability depends on leader, ISR, `acks`, and `min.insync.replicas` |

For example, topic `orders` has partition 0 with leader on broker B1 and followers on B2 and B3. Event data is written by B1 and replicated to followers using partition replication. Meanwhile, the controller quorum uses Raft to agree on the metadata stating that partition 0 has replicas on B1, B2, and B3, and that B1 is currently the leader.

Raft does not require every event in `orders-0` to be voted on by the controller quorum. Conversely, ISR replication does not replace metadata consensus: the cluster still needs controllers to agree on which broker is the leader, how replicas are assigned, and what the topic structure is.

A healthy metadata quorum does not automatically guarantee that every data record has been safely replicated. To protect event data, producers and topics still need appropriate `acks`, `min.insync.replicas`, replication factor, and error-handling policies.

## 8. Designing the Controller Quorum for Deployment

### 8.1. Choosing Voter Count and Failure Domains

For production clusters, deployments typically start with 3 or 5 controller voters:

- Place controllers on independent machines or failure domains so a single host, rack, or zone failure does not break majority.
- Avoid placing all voters on the same physical machine or in the same failure domain.
- Choose the count based on fault tolerance, network latency, and operational cost.
- Do not add voters just to increase node count; every voter must be properly deployed, monitored, and upgraded.

If using three voters, arrange them so a single failure cannot take out two voters at once. If using five voters, account for distribution across racks or zones and inter-zone latency.

### 8.2. Dedicated Controller vs. Combined Mode

KRaft allows separating controller and broker roles or combining them in the same process.

- **Dedicated controller:** a node dedicated solely to the controller role. This isolates control plane load from produce/consume load and is usually suitable for large production clusters.
- **Combined broker/controller:** the same node acts as both broker and quorum member. This is simpler for labs, small environments, or deployments requiring fewer machines, though broker resource usage can impact controller responsiveness.

When choosing a model, consider cluster size, volume of metadata changes, event throughput, resource isolation requirements, and failure domain layout. Do not treat combined mode as the default for every large cluster.

### 8.3. Controller Network and Storage

Controllers need to exchange heartbeats, votes, and the metadata log with each other. Therefore:

- The network between controllers must be stable, low-latency, and free from firewall blocks or DNS misconfigurations.
- The metadata directory needs appropriate capacity, durability, and write performance.
- Prevent broker CPU, disk I/O, or GC pauses from causing controllers to miss heartbeats.
- Synchronize system clocks to simplify log correlation and incident diagnostics; Raft does not use system clocks to determine commit order, but reliable timestamps and operational logs remain important.

### 8.4. Monitoring the Quorum

Key signals to monitor:

- Current controller leader and election status.
- Number of active voters, unreachable voters, and ability to reach majority.
- Metadata log lag between leader and followers.
- Metadata commit latency and unusual election counts.
- Disk capacity, disk latency, CPU, network, and metadata log write errors.
- Unexpected broker registrations or departures, offline partitions, and frequent leader changes.

If controller elections occur repeatedly, check network latency, packet loss, CPU starvation, disk I/O, and JVM pause times. Arbitrarily increasing timeouts may delay failure detection without resolving the root cause.

## 9. Example: Creating a Topic and Reaching Metadata Consensus

Suppose `AdminClient` requests creating topic `orders` with 6 partitions and replication factor 3.

General flow:

1. `AdminClient` sends the request to a broker in the cluster.
2. The broker forwards the request to the controller currently acting as leader.
3. The controller validates the request and generates metadata records describing the topic, partitions, and replica assignments.
4. The controller leader appends the records to the metadata log.
5. Controller followers receive the records and send acknowledgments.
6. Once the metadata records meet the quorum commit condition, the controller applies the changes.
7. Brokers receive the committed metadata and create the assigned partition replicas.
8. `AdminClient` receives the topic creation result; producers and consumers can fetch the updated metadata to work with the topic.

If the controller leader fails before metadata is committed, the request may need to be retried or return a transient error. If failure occurs after commit but before the client receives the response, the client may not know for sure whether the operation completed. For administrative operations, check the topic state before retrying blindly.

Metadata consensus ensures controllers never commit two different topic structures. It does not replace checking the outcome on the client side after a timeout.

## 10. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| KRaft uses Raft to write every event | Raft is used for the metadata quorum; event data is still replicated via partition replication |
| One controller is enough for production | A single voter cannot tolerate node failure; a quorum with majority is needed for HA |
| With three controllers, losing two nodes still works | With 3 voters, 2 votes are needed; losing 2 voters loses quorum |
| The controller leader is the leader of every partition | The controller leader governs metadata; each partition has its own leader |
| Losing quorum means all producers and consumers stop immediately | Operations relying on already-committed metadata may continue; metadata changes and some failovers are affected |
| The metadata log is a business topic | The metadata log is an internal KRaft log, not used to store application events |
| Raft replaces `acks=all` and ISR | Raft protects metadata; `acks`, ISR, and `min.insync.replicas` relate to record data durability |
| Adding as many controllers as possible is always better | You must balance fault tolerance, latency, connection count, and operational cost |

## 11. Understanding and Operations Checklist

- [ ] Can distinguish between metadata and event data.
- [ ] Can explain why multiple controllers must agree on a single order of metadata changes.
- [ ] Understands the roles of controller leader, follower, and voter.
- [ ] Can calculate majority votes and the number of tolerable node failures.
- [ ] Can describe leader election, metadata log replication, and commit.
- [ ] Can distinguish Raft metadata quorum from partition leader/follower replication.
- [ ] Understands what happens when losing a leader, losing a follower, or losing quorum majority.
- [ ] Knows why a minority node must not commit metadata independently.
- [ ] Can choose dedicated controller or combined mode based on scale.
- [ ] Has a plan to distribute voters across failure domains and monitor the quorum.

## 12. References

- [Apache Kafka 4.4 – KRaft](https://kafka.apache.org/44/operations/kraft/)
- [Apache Kafka 4.4 – Design](https://kafka.apache.org/44/design/design/)
- [Apache Kafka 4.4 – Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka – KIP-500: Replace ZooKeeper with a Self-Managed Metadata Quorum](https://cwiki.apache.org/confluence/display/KAFKA/KIP-500%3A+Replace+ZooKeeper+with+a+Self-Managed+Metadata+Quorum)

Metadata consensus ensures brokers follow a single cluster control history. KRaft uses a Raft quorum to elect a controller leader and commit the metadata log, while per-partition replication continues protecting event records. Understanding both mechanisms helps design fault-tolerant clusters and diagnose control plane incidents without confusing them with data plane errors.
