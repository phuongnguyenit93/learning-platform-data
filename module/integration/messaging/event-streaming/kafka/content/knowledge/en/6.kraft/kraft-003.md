# Metadata Log, Snapshots, and Metadata Synchronization

In Kafka using **KRaft**, cluster metadata is managed by a metadata log and a group of controllers coordinating via the Raft protocol. The metadata log records changes to cluster structure and configuration; snapshots store a point-in-time image of metadata state at an offset so nodes can recover quickly without replaying the entire history.

These two mechanisms allow controllers to maintain identical metadata state across changes, controller restarts, or when a node falls behind. The active controller then propagates metadata updates to brokers so brokers update their metadata caches and continue serving data requests.

Three workflows should be distinguished:

1. **Replication within the controller quorum:** controllers synchronize the metadata log using Raft.
2. **Controller state recovery:** a controller loads a snapshot and replays remaining metadata records.
3. **Metadata distribution to brokers:** the active controller sends metadata updates so brokers update their local state.

These are related steps, not the same replication mechanism.

## 1. What Is Metadata and Where Is It Stored?

Metadata describes how a Kafka cluster is organized and operated. It is not the payload of messages that producers send into topics. Metadata can include:

- Broker identifiers and registration status.
- Topics, partitions, and their configurations.
- Replica assignments, leaders, and partition-related metadata.
- Dynamic configurations for brokers, topics, and the cluster.
- ACLs, SCRAM credentials, and security settings managed through metadata.
- Feature levels and cluster structural changes supported by the Kafka version.

In the KRaft architecture, metadata is written to a **dedicated metadata log** managed by the controller quorum. This is an internal control plane log, not a business topic for application consumers to read like `orders` or `payments`. The metadata log has its own offsets and record history; its offsets are unrelated to offsets of data partitions.

For example, when an administrator creates topic `orders`, the controller must record the topic name, topic ID, partition count, replication factor, and replica assignments. When topic configuration changes, another metadata record is persisted. Current metadata state is the result of applying committed changes in log order.

### Control Plane and Data Plane

Kafka responsibilities can be divided into two planes:

| Component | Role |
|---|---|
| Controller quorum | Manages metadata and decides cluster structural changes |
| Active controller | Leads the quorum, coordinates metadata changes, and sends updates to brokers |
| Controller follower | Replicates the metadata log, keeps up with the leader, and maintains metadata state |
| Broker | Stores, replicates, and serves data topic records; also keeps a metadata cache to route and handle requests |
| Producer/consumer | Sends and reads records based on metadata published by the cluster |

A node can be configured as broker-only, controller-only, or combined depending on the deployment architecture. In a role-separated cluster, dedicated controller nodes handle metadata; brokers receive metadata updates to know which topics and partitions to serve.

## 2. The Metadata Log Is Replicated Using Raft

KRaft uses a group of controllers forming a **metadata quorum**. One controller is elected leader of the Raft log; in Kafka, this is the active controller. The remaining controllers are followers or observers depending on configuration and quorum membership state.

When metadata changes, the general flow is:

1. An administrative request or internal change arrives at the active controller.
2. The active controller validates conditions and generates the required metadata records.
3. Records are appended to the leader's metadata log.
4. Other controllers fetch and replicate records from the leader.
5. Once records are acknowledged by a majority of voters under Raft rules, they become committed.
6. Controllers apply committed records to their metadata image.

With a quorum of N voters, the required majority is **floor(N / 2) + 1**. Thus, a three-voter quorum can continue committing when one voter is unavailable; a five-voter quorum can tolerate two voter failures. If majority is lost, the cluster cannot commit new metadata changes until quorum is restored.

~~~mermaid
flowchart TD
    A["Metadata change request<br/>Create topic / Update config"] --> L["Active controller<br/>Raft leader"]
    L --> M["Append metadata record<br/>to metadata log"]
    M --> F1["Controller follower 1<br/>replicate log"]
    M --> F2["Controller follower 2<br/>replicate log"]
    F1 --> Q["Majority of voters acknowledged"]
    F2 --> Q
    M --> Q
    Q --> C["Record committed"]
    C --> I1["Metadata image<br/>Controller 1"]
    C --> I2["Metadata image<br/>Controller 2"]
    C --> I3["Metadata image<br/>Controller 3"]
    C --> B["Active controller sends<br/>metadata update to brokers"]
~~~

Example with three controller voters:

~~~text
controller-1: leader
controller-2: follower
controller-3: follower

A metadata record is appended:
  controller-1: append succeeded
  controller-2: replicate succeeded
  controller-3: disconnected

2/3 voters acknowledged:
  majority = 2
  record can be committed
~~~

This illustrates the majority condition. Appending on a single leader alone is not enough to treat a metadata change as committed. Leader epochs and Raft election rules prevent an old leader from continuing to decide state after leadership has moved to another node.

### Metadata Log Offsets and High Watermark

The metadata log uses offsets to identify record positions. Two markers should be distinguished:

- **Log end offset (LEO):** the last position appended to the log on a replica; different replicas can have different LEOs.
- **High watermark (HW):** the metadata offset committed by the quorum. Controllers apply committed state as effective metadata state.

Therefore, a LEO higher than the HW does not automatically mean all trailing records are committed. When the leader changes, uncommitted log tails are handled according to Raft synchronization and recovery rules. Do not inspect an offset on a single controller and conclude the entire cluster has applied the change.

## 3. How Do Metadata Image and Snapshot Differ?

**Metadata image** is the in-memory representation of current metadata state used by a controller. It is built by applying metadata records in order. For example, after applying records for creating a topic, adding partitions, and updating configurations, the image reflects the topic with its latest configuration.

**Metadata snapshot** is a durable persisted copy of the metadata image at a specific position in the metadata log. A snapshot captures the state built up to a metadata offset, allowing a controller to load the recent state rather than replaying the log from the beginning.

| Concept | Contents | Purpose |
|---|---|---|
| Metadata log | Sequence of records describing metadata changes | Replication, commit, and storing change history |
| Metadata image | Current state after applying records | Enables controllers to process metadata |
| Metadata snapshot | Persisted image at a specific offset | Shortens recovery and node synchronization time |

Suppose the metadata log has changes from offset 0 to 12,000, and a snapshot was created at offset 10,000. Upon restart, the controller can load that snapshot and replay records after the snapshot to reconstruct the image up to the latest committed state.

~~~text
Metadata log:
0 -------------------------------------------- 12,000
                         |
                         +-- Snapshot at offset 10,000

Recovery:
1. Load snapshot up to offset 10,000
2. Replay records after snapshot offset
3. Apply up to committed metadata offset
4. Complete current metadata image
~~~

A snapshot is a state image, not a backup of business topic data. It does not contain payloads from `orders` or `payments`. Nor does it replace Raft replication: controllers still must maintain the metadata log and quorum to agree on new changes.

### Why Are Snapshots Needed?

If a cluster runs for a long time, the metadata log can accumulate many records. If every controller startup had to replay the entire log, recovery time would grow with the amount of history to process.

Snapshots help:

- **Faster startup:** load an aggregated state instead of replaying from the start.
- **Fewer log records to replay:** only apply records after the snapshot offset.
- **Support far-behind followers:** when a follower no longer has the log segments needed to catch up, an appropriate snapshot lets the follower rebuild its image and continue fetching newer log entries.
- **Reduce old history storage pressure:** snapshots alongside metadata log retention/cleanup help manage necessary log history.

Snapshots are created and used according to Kafka's internal policies. Do not assume Kafka creates a snapshot immediately for every new record, or that every controller holds identical snapshot files at the exact same moment.

## 4. Metadata Synchronization When a Controller Starts

When a controller starts, it must learn the cluster's committed metadata state before fully participating in control tasks. The general recovery flow includes:

1. **Read metadata storage:** the controller opens the metadata log and valid snapshots in the configured storage directory.
2. **Load the latest usable snapshot:** the snapshot provides the metadata image up to a specific offset.
3. **Replay log after the snapshot:** the controller reads subsequent metadata records in order and applies them to the image.
4. **Catch up with the quorum:** if the node lacks records compared to the leader, it continues fetching and replicating the log; if needed log segments are no longer available, snapshots can bring the node to a suitable point.
5. **Follow new commits:** the controller continues receiving new records, updating state, and participating as a voter/observer per quorum configuration and status.

~~~mermaid
flowchart TD
    S["Controller starts"] --> D["Open metadata storage"]
    D --> N{"Valid snapshot exists?"}
    N -->|Yes| L["Load metadata image from snapshot"]
    N -->|No| E["Build image from available log"]
    L --> R["Replay metadata records after snapshot"]
    E --> R
    R --> C{"Caught up to committed log?"}
    C -->|No| F["Fetch records or snapshot from leader"]
    F --> R
    C -->|Yes| I["Metadata image synchronized"]
    I --> Q["Continue participating in metadata quorum"]
~~~

In practice, steps may be coordinated and executed according to Kafka's internal mechanisms; the diagram depicts the logical sequence to help learners understand recovery.

### When a Follower Falls Behind

Suppose a controller follower is down for a period of time. Meanwhile, the leader continues committing metadata records and the log is managed under retention policies. When the follower returns:

- If the records the follower is missing can still be fetched from the leader, the follower downloads, appends, and applies them.
- If the follower fell too far behind and the needed log portion has already been pruned from the fetchable range, the leader can provide a snapshot at an appropriate offset.
- The follower loads the snapshot, then continues syncing records after the snapshot to catch up with current committed state.

Not just any snapshot is sufficient for a follower to catch up. The snapshot must belong to the same cluster, be valid, and have an offset aligned with synchronization progress. A node must never take a snapshot from another cluster or mix incompatible snapshots with its metadata log.

## 5. Active Controller Distributes Metadata to Brokers

Metadata log replication among controllers does not mean brokers also replicate the Raft log. Brokers receive metadata updates from the active controller and update their local metadata caches.

For example, when topic `orders` is created and the metadata change commits:

1. The active controller updates its metadata image.
2. The controller sends metadata updates to relevant brokers.
3. Brokers apply the changes to their metadata caches.
4. Brokers learn which partitions the topic has, which replicas are assigned, who the partition leaders are, and related configs.
5. Producers and consumers fetch metadata through the Kafka protocol to send requests to the right brokers.

Metadata updates can be sent as incremental deltas or required state depending on Kafka protocol and version. Brokers may need to resynchronize upon startup or when detecting they have fallen behind updates.

~~~mermaid
flowchart LR
    Q["Controller quorum<br/>metadata log + snapshot"] --> A["Active controller<br/>metadata image"]
    A --> U1["Metadata update"]
    A --> U2["Metadata update"]
    U1 --> B1["Broker 1<br/>metadata cache"]
    U1 --> B2["Broker 2<br/>metadata cache"]
    U2 --> B3["Broker 3<br/>metadata cache"]
    B1 --> P["Producer / Consumer"]
    B2 --> P
    B3 --> P
~~~

The metadata cache lets brokers handle requests without querying the controller for every message. However, metadata may take a short time to propagate after a change commits. Applications should handle transient errors such as leader not yet available or stale metadata using appropriate Kafka client retry settings.

## 6. What Happens When the Active Controller Fails?

When the active controller disconnects or stops, the remaining voters elect a new leader via Raft. The new controller leader continues from the synchronized metadata log and committed records.

Operational consequences include:

- If the quorum retains a majority of voters and elects a leader, the cluster can continue committing metadata changes.
- If the quorum loses majority, new metadata changes cannot be committed. Administrative operations such as creating topics, updating configurations, or changing assignments may be disrupted.
- Brokers can continue serving some data operations based on existing metadata and leadership, though operations requiring the controller or new metadata can be impacted.
- When the controller returns, it must sync the metadata log and image with current quorum state before resuming its role.

Never resolve a controller failure by deleting metadata storage or manually copying snapshot files between nodes. Such actions can corrupt Raft state or cause the node to diverge from the cluster's history. Recover the node following the operational guide for your Kafka version and verify the cluster ID, node ID, voter configuration, and metadata directory.

## 7. Inspecting Metadata Quorum Status

Kafka provides a command-line tool to inspect the metadata quorum. Depending on Kafka version, invocations and displayed fields may differ. On versions supporting this command, check status with:

~~~bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  describe --status
~~~

This command returns summary information such as current leader, leader epoch, high watermark, and voter/observer lists. To observe replication status across nodes, use:

~~~bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  describe --replication
~~~

When reading the output, watch these indicators:

| Field | Meaning during inspection |
|---|---|
| LeaderId | Node currently leading the metadata quorum |
| LeaderEpoch | Current leadership generation; changes upon new leader election |
| HighWatermark | Committed metadata log offset |
| LogEndOffset | Log position appended by a node |
| Lag | Replica synchronization distance behind the leader |
| Voter / Observer | Role of the node in the metadata quorum |
| LastCaughtUpTimestamp | Last time the node was recorded as caught up to the leader, if shown by that version's tool |

Numbers should be viewed over time and compared across nodes. A small transient lag on a follower can be normal; continuously growing lag, voters failing to catch up, or frequent leader changes indicate a need to investigate network, disk I/O, CPU, or node health.

## 8. Operational Principles and Common Confusions

**Do not equate the metadata log with data topics.** The metadata log stores cluster control state; data topics store business records. They have different purposes, offsets, and management mechanisms.

**Do not equate metadata snapshots with full Kafka backups.** Metadata snapshots do not contain all data segments of topics. Protecting business data still requires replication and proper backup/restore strategies for data logs.

**Do not treat LEO as committed offset.** Log end offset can exceed the high watermark. Only committed metadata is considered valid quorum state.

**Do not assume brokers replicate the Raft metadata log.** The controller quorum replicates the metadata log; brokers receive metadata updates and maintain caches to serve data operations.

**Do not delete the metadata directory to force synchronization.** Metadata storage holds history and state required by Raft. Investigate the quorum, logs, snapshots, and node configuration before performing any recovery action.

**Keep the quorum fault-tolerant.** For production clusters, typically use an odd number of voters such as three or five for clear majority and expected fault tolerance. Place controllers across appropriate failure domains so a single host or network zone failure does not take out majority simultaneously.

**Monitor lag and storage capacity.** Controllers need sufficient space and I/O to append, replicate the metadata log, and create snapshots. When lag rises or snapshots are not generated as expected, restart and follower recovery times can increase.

Configurations controlling snapshots and metadata retention can differ across Kafka versions. Before altering snapshot thresholds, metadata retention periods, or storage limits, consult documentation for your exact version and measure the impact on controller catch-up performance.

## 9. Self-Check Questions

1. What kind of data does the metadata log store? — Changes to cluster structure and configuration, not business topic payloads.
2. Who replicates the metadata log in KRaft? — Controllers participating in the metadata quorum via the Raft protocol.
3. When is a metadata record considered committed? — When it satisfies acknowledgment by a majority of voters under Raft.
4. What is a metadata snapshot used for? — Storing the metadata image at an offset to reduce the amount of log replay needed during startup or sync.
5. When a controller starts, what does it typically do with snapshots and logs? — Loads an appropriate snapshot, replays records after the snapshot, and catches up to the committed log.
6. Do brokers directly replicate the Raft metadata log? — No; brokers receive metadata updates from the active controller and update their metadata caches.
7. If the quorum loses majority, what is affected first? — The quorum cannot commit new metadata changes until majority is restored.
8. Does a metadata snapshot replace topic data backups? — No; snapshots only store metadata state.

The metadata log, snapshots, and synchronization process form the foundation for KRaft to keep the control plane consistent across restarts, follower lag, and controller failures. When operating a cluster, observe the leader, high watermark, replication lag, and snapshot state; and always distinguish synchronization among controllers from metadata distribution to brokers.
