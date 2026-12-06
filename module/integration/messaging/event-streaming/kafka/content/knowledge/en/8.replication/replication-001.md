# Replicas, leaders, followers, and replication factor

Kafka stores data by topic and partition. So that a partition can continue operating when a broker fails, Kafka can keep multiple copies of the partition across different brokers. Those copies are called replicas. In each partition, one replica holds the leader role; the remaining replicas are followers.

The replication factor (RF) indicates how many replicas each partition has, including the leader. For example, RF = 3 means each partition has one leader and two followers. Understanding the roles of replicas, leaders, followers, and RF helps design fault tolerance, choose producer configurations, and determine how the system will respond when a broker stops or the network is interrupted.

## 1. What is a replica?

A replica is a copy of a partition log stored on a broker. Each replica has the data of the same partition and maintains its own log position. Kafka distributes the replicas of a partition across different brokers to avoid a single broker failure causing the loss of all copies of that partition.

For example, topic `orders` has three partitions and a replication factor of 3:

| Partition | Replicas on brokers |
|---|---|
| orders-0 | Broker 1, Broker 2, Broker 3 |
| orders-1 | Broker 2, Broker 3, Broker 1 |
| orders-2 | Broker 3, Broker 1, Broker 2 |

Each partition has three copies. The copies of the same partition reside on three different brokers, while each broker can hold replicas of multiple partitions.

Diagram of one partition:

~~~mermaid
flowchart LR
    P["Producer"] --> L["Broker 1<br/>Leader replica"]
    L -->|"Follower fetch / replication"| F1["Broker 2<br/>Follower replica"]
    L -->|"Follower fetch / replication"| F2["Broker 3<br/>Follower replica"]
    C["Consumer"] -->|"Fetch records"| L
~~~

In the example, the producer sends records to the partition leader. Followers fetch data from the leader and update their own logs. Regular consumers also read from the leader. Having multiple replicas does not mean the producer sends the same record separately to each broker; Kafka coordinates replication at the broker layer.

Replicas are not independent backups in the sense of long-term storage. All replicas belong to the same cluster and are affected by retention policies, operational mistakes, software bugs, or accidental deletions. Replication increases availability when a broker fails, but it does not replace backups and recovery procedures.

## 2. How do leader and follower differ?

### 2.1. Leader replica

Each partition has one active leader replica at a time. The leader is primarily responsible for normal write and read operations of the partition:

- Receiving Produce requests from producers.
- Appending record batches to the partition log.
- Serving Fetch requests from consumers.
- Coordinating with followers for replication.
- Tracking replica progress and ISR state.
- Providing the data needed for leader transition during a failure.

Producers need to send records to the broker holding the leader of the target partition. The Kafka client retrieves leader information from metadata. If the leader changes, the client must refresh metadata and resend the request to the new broker.

### 2.2. Follower replica

A follower is a replica that does not currently hold the leader role of the partition. Followers actively send fetch requests to the leader to retrieve new record batches and update their local logs.

Followers have the following main responsibilities:

- Catching up with data from the leader.
- Maintaining a copy of the partition on another broker.
- Being eligible for election as the new leader if qualified.
- Joining the ISR when meeting Kafka's synchronization criteria.

A follower may lag behind the leader briefly due to network, I/O, or broker load. That does not necessarily mean the replica has failed. Kafka monitors how well a follower keeps up to decide whether it still qualifies to remain in the ISR.

### 2.3. The controller decides which leader is active

The controller manages cluster metadata and coordinates partition state changes. When a leader broker is lost, the controller handles the broker event and selects a new leader according to the election policy, typically from the replicas currently in the ISR.

Producers and consumers do not choose a follower to become the leader themselves. Clients receive updated metadata from the cluster and then connect to the broker holding the leader role.

## 3. What does replication factor mean?

Replication factor is the number of replicas for each partition. It includes both the leader and followers.

| Replication factor | Structure of one partition | Notes |
|---:|---|---|
| 1 | 1 leader, no followers | No copies on other brokers |
| 2 | 1 leader, 1 follower | One standby copy |
| 3 | 1 leader, 2 followers | Common configuration for systems requiring fault tolerance |
| 5 | 1 leader, 4 followers | More copies, increasing storage cost and replication traffic |

RF = 3 does not mean the cluster has three brokers in total. A cluster can have more brokers; the replicas of each partition are distributed across those brokers.

Some principles:

- RF cannot be greater than the number of brokers available to place replicas for the partition.
- Replicas of the same partition must be placed on different brokers.
- Higher RF increases storage usage and replication traffic.
- Higher RF does not automatically increase throughput; the leader still serves most normal read/write requests.
- RF should be chosen based on availability goals, broker count, rack/availability zone distribution, and cost.

### 3.1. RF = 1

With RF = 1, a partition has only one copy. If the broker hosting that replica stops, the partition has no other replica to elect as leader. Data may still remain on disk when the broker returns, but while the broker is disconnected, the partition cannot serve normally.

RF = 1 is usually only suitable for labs, regenerable data, or environments that accept higher downtime and data loss risk.

### 3.2. RF = 2

With RF = 2, a partition has one leader and one follower. If one broker fails, the remaining replica can take over if it qualifies for election. However, the ability to continue accepting writes also depends on ISR, `min.insync.replicas`, `acks`, and leader election policy.

Two replicas do not provide a 2/3 majority for all data quorum decisions. You should not assume that RF = 2 always guarantees safe writes when one copy loses contact.

### 3.3. RF = 3

RF = 3 is usually a balanced choice for systems requiring broker fault tolerance. If three replicas reside on three different brokers or three failure domains, one broker can stop while two copies still remain.

With producers using `acks=all` and `min.insync.replicas=2`, the system can continue accepting writes when at least two replicas remain in the ISR. If the ISR drops below two, Kafka rejects writes under that configuration to avoid accepting data when replication falls below the required level.

RF = 3 does not guarantee the system always continues accepting writes when two brokers fail simultaneously. With `min.insync.replicas=2`, when only one replica remains in the ISR, writes are rejected. If unclean leader election is enabled to force an out-of-ISR replica to become leader, the system may resume operating, but it risks losing records that the replica had not yet received.

## 4. ISR — In-Sync Replicas

ISR (In-Sync Replicas) is the set of replicas considered by Kafka to be sufficiently synchronized with the leader. ISR includes the leader and followers that meet the synchronization criteria.

For example, partition `orders-0` has:

- Leader: Broker 1.
- Follower: Broker 2.
- Follower: Broker 3.
- ISR: Broker 1, Broker 2, Broker 3.

If Broker 3 falls behind beyond the allowed threshold, it may be removed from the ISR. In that case:

| Component | State |
|---|---|
| Broker 1 | Leader, in ISR |
| Broker 2 | Follower, in ISR |
| Broker 3 | Follower, out of ISR |

A follower removed from the ISR may still have data on disk and continue trying to catch up with the leader. Once it meets the synchronization condition again, it can be added back to the ISR.

Kafka has the broker configuration `replica.lag.time.max.ms` to define the time threshold a follower can lag behind the leader before being considered out-of-sync. Mechanism details and metric interpretation may vary by Kafka version; in operations, check the configuration and documentation of the running version.

ISR matters because it participates in replication and acknowledgement decisions. When a producer uses `acks=all`, the leader waits for the replicas currently in the ISR to acknowledge according to Kafka semantics. That does not mean waiting for every replica declared in RF if a follower has already been removed from the ISR.

## 5. High watermark and data considered committed

Each replica has a log end offset (LEO), which is the end position of the log that the replica has recorded. Replicas can have different LEOs while followers are catching up with the leader.

High watermark (HW) is the exclusive boundary offset up to which data has been confirmed replicated according to Kafka's definition. Normal consumers only read records with offsets smaller than HW. HW prevents consumers from seeing records whose replication has not yet reached the level Kafka considers committed.

Illustrative example:

| Replica | Log end offset |
|---|---:|
| Leader Broker 1 | 150 |
| Follower Broker 2 | 150 |
| Follower Broker 3 | 147 |
| High watermark | 147 |

In this simple example, follower Broker 3 is lagging. Records with offsets smaller than 147 are within the high watermark; records from 147 onward are not yet committed according to HW.

Do not confuse high watermark with a consumer group's committed offset. HW belongs to the replication state of a partition; committed offset belongs to the reading progress of a consumer group. The two values solve two different problems.

With consumer isolation level `read_committed`, Kafka also uses the last stable offset (LSO) to prevent consumers from reading past unfinished transactions. LSO and HW are related but are not the same concept.

## 6. How does producer acknowledgement relate to replication?

The producer configures `acks` to decide what level of confirmation to wait for before considering a send operation successful.

| acks | Meaning | Trade-off |
|---|---|---|
| 0 | Producer does not wait for broker acknowledgement | Low latency, but does not know whether the broker wrote successfully |
| 1 | Leader acknowledges after appending to its local log | Records may be lost if the leader fails before followers receive the data |
| all | Leader waits for replicas currently in the ISR to acknowledge per Kafka rules | Better durability, but writes may be rejected when ISR is insufficient |

In Kafka, `acks=all` is often used together with `min.insync.replicas` to set the minimum number of replicas that must be in the ISR when accepting writes.

Example topic with RF = 3:

~~~properties
min.insync.replicas=2
~~~

Producer:

~~~properties
acks=all
enable.idempotence=true
retries=2147483647
~~~

When the ISR has three replicas, the leader waits for the replicas in the ISR to acknowledge per the protocol. When one follower leaves the ISR and two replicas remain, writes can still succeed. If only one replica remains in the ISR, the broker rejects writes with an insufficient in-sync replicas error.

Set `min.insync.replicas` at the topic or broker level depending on deployment policy. This value does not automatically create additional replicas; the topic still must be created or reassigned with an appropriate RF.

### 6.1. Examples of write scenarios

Assume RF = 3 and `min.insync.replicas = 2`:

| ISR state | acks=all | Expected result |
|---|---|---|
| 3 replicas in ISR | Sufficient replicas | Write succeeds |
| 2 replicas in ISR | Meets min ISR | Write succeeds |
| 1 replica in ISR | Below min ISR | Write rejected |
| 0 active leaders | No leader serving | Write cannot be performed |

Applications need to handle write errors, retry with appropriate bounds, and monitor cluster state. Do not immediately lower `min.insync.replicas` upon seeing errors just to let producers succeed, because doing so alters the data safety level the system established.

An idempotent producer helps reduce duplicates caused by retries within a producer session. It does not replace replication factor, ISR, or `min.insync.replicas`.

## 7. What happens when a leader broker fails?

Assume partition `orders-0` has leader Broker 1 and followers Broker 2 and Broker 3. All three are in the ISR.

When Broker 1 loses connectivity:

1. The cluster detects that the broker is no longer active.
2. The controller updates broker state and performs leader election for affected partitions.
3. An eligible replica in the ISR is chosen as the new leader, for example Broker 2.
4. Broker 2 starts serving produce/fetch for the partition.
5. Clients receive errors due to stale metadata or old connections, refresh metadata, and send requests to the new leader.
6. Broker 3 continues fetching from the new leader and catches up on the log.

Before and after diagram:

~~~mermaid
flowchart TB
    subgraph Before["Before failure"]
      L1["Broker 1<br/>Leader"] --> F2["Broker 2<br/>Follower"]
      L1 --> F3["Broker 3<br/>Follower"]
    end
    subgraph After["After Broker 1 is lost"]
      N2["Broker 2<br/>New leader"] --> N3["Broker 3<br/>Follower"]
    end
    Before -. "Controller elects new leader from ISR" .-> After
~~~

During election, the partition may be temporarily unavailable. Outage duration depends on failure detection, the controller, quorum state, leader election, and the time clients take to update metadata and retry.

If an out-of-ISR replica is the only remaining active copy, Kafka defaults to prioritizing data safety and may leave the partition unavailable rather than choosing a replica that could be missing records. The `unclean.leader.election.enable` option allows electing an out-of-ISR leader in certain situations, but it risks losing data already acknowledged by the old leader that the new replica has not received.

Do not enable unclean leader election solely to reduce downtime if the business cannot accept losing records.

## 8. Rack awareness and replica placement

Placing replicas on different brokers is a basic condition, but if those brokers reside on the same physical machine, same rack, or same availability zone, a failure in that failure domain can still knock out multiple replicas simultaneously.

Kafka supports rack awareness via the `broker.rack` configuration. Operators assign each broker to its corresponding rack or failure domain. When allocating replicas, Kafka can try to spread them across different racks to reduce the risk of a single infrastructure outage affecting multiple copies at once.

Example:

| Broker | broker.rack |
|---|---|
| Broker 1 | zone-a |
| Broker 2 | zone-b |
| Broker 3 | zone-c |

With RF = 3, the goal is to place the partition's three replicas across three different zones if infrastructure and the assignment algorithm allow. Always inspect actual replica placement after creating topics or reassigning partitions; merely setting `broker.rack` does not guarantee all existing topics are automatically redistributed.

Rack awareness reduces failure-domain risk, but it does not replace a full multi-region design. Inter-region latency, network cost, quorum, recovery capability, and operational policy must also be considered.

## 9. Creating a topic with a replication factor

You can create a topic with a partition count and replication factor using the Kafka CLI:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic orders \
  --partitions 6 \
  --replication-factor 3
~~~

The command above requires the cluster to have enough brokers to place three replicas for each partition. If the cluster only has two brokers, creating a topic with RF = 3 will fail because there are not enough brokers.

View replica distribution, leader, and ISR:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
~~~

Common fields in the output include:

- Partition: partition index number.
- Leader: broker ID currently holding the leader.
- Replicas: list of brokers holding replicas of the partition.
- Isr: list of replicas currently in the ISR.

Illustrative output example:

~~~text
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
Topic: orders  Partition: 1  Leader: 2  Replicas: 2,3,1  Isr: 2,3,1
Topic: orders  Partition: 2  Leader: 3  Replicas: 3,1,2  Isr: 3,1,2
~~~

The IDs in the output are illustrative broker IDs, not partition names. If a follower is removed from the ISR, the `Isr` field will have fewer elements than `Replicas`.

## 10. Changing the replication factor

Replication factor is not a property you can change by editing a single topic config line and expecting copies to appear automatically. To change the replica count of existing partitions, you must perform replica reassignment.

General workflow:

1. Check the current leader, replicas, and ISR state.
2. Verify that target brokers have sufficient storage and network capacity.
3. Build a reassignment plan for each partition.
4. Run the reassignment tool per the instructions for your Kafka version.
5. Monitor data copy progress and ISR state.
6. Verify the new replica assignment and ensure partitions return to a stable state.

Kafka provides the `kafka-reassign-partitions.sh` tool in distributions that include this script. Depending on the version, syntax and workflow may differ; check the help output of the exact binary. Do not delete old replicas before new copies have been created and synchronized successfully.

Reducing RF also requires reassignment and reduces fault tolerance. Do not perform it while the cluster is missing ISR or recovering from an outage without assessing the impact.

## 11. Common misconceptions

### RF = 3 means the cluster can always survive two failed brokers and keep writing

Incorrect. Three replicas can store data across three brokers, but the ability to continue writing depends on the number of replicas in the ISR, `min.insync.replicas`, `acks`, and leader election. With min ISR equal to 2, when only one replica remains in the ISR, writes are rejected.

### Followers always have identical data to the leader immediately

Follower replication is asynchronous via the fetch and log-append process. Followers can lag. ISR is how Kafka tracks replicas that are sufficiently synchronized; it does not mean every follower always has the exact same LEO as the leader at every instant.

### acks=all means waiting for every replica declared in RF

Not necessarily. `acks=all` waits for the replicas currently in the ISR per Kafka semantics. If a follower has been removed from the ISR, it is not in the current acknowledgement set. `min.insync.replicas` sets the minimum threshold for the leader to accept writes.

### Consumers read directly from any follower

By default, consumers fetch from the partition leader. Some versions and configurations support replica-aware/rack-aware fetching, but that is a feature that must be configured and verified separately. Do not assume all consumers read from followers.

### Replication replaces backups

No. Replication copies data within the same cluster. Topic deletion, application logic bugs, retention, or destructive operations can affect every replica. Backups, archives, and restore procedures still need to be designed separately.

### Increasing RF increases the number of consumers that can process in parallel

No. The number of parallel consumers in a group is limited primarily by the number of assigned partitions. RF increases the number of copies and fault tolerance; it does not create additional partitions.

## 12. Replication design checklist

Before putting a topic into a shared environment, confirm:

- [ ] RF is chosen according to availability goals and the number of brokers/failure domains.
- [ ] Replicas of the same partition are placed on different brokers.
- [ ] Rack awareness is configured and actual replica placement has been verified.
- [ ] Producer `acks` matches data durability requirements.
- [ ] `min.insync.replicas` is set consistently with RF and write policy.
- [ ] Behavior when ISR drops below the threshold is understood.
- [ ] Unclean leader election has been evaluated based on the availability vs. data loss trade-off.
- [ ] Leader, replicas, ISR, under-replicated partitions, and offline partitions are monitored.
- [ ] A reassignment procedure exists for adding/removing brokers or changing RF.
- [ ] Backup/restore exists independently of replication.
- [ ] Broker failure has been tested and client recovery after leader election has been verified.

Replicas, leaders, followers, and replication factor form Kafka's core fault-tolerance mechanism. The leader receives and serves partition data; followers copy the log to stay ready to take over; RF defines the number of copies; ISR and acknowledgement determine the level of replication required before a write is confirmed. Good design balances durability, availability, throughput, and storage cost.
