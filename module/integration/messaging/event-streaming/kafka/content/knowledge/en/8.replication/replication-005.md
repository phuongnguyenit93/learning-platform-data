# Why acks=all does not mean waiting for every configured replica

When a producer writes records to Apache Kafka, the **acks** property determines the level of acknowledgement the producer requires from the broker. The value **acks=all** (equivalent to **acks=-1**) is commonly chosen when an application needs high data durability. However, "all" here means all replicas currently in the partition's **ISR (In-Sync Replicas)**, not all replicas configured in the replication factor.

This distinction becomes critical when a follower lags, loses connectivity, or is removed from the ISR. For example, a partition has a replication factor of 3, yet only 2 replicas remain in the ISR. With `acks=all`, the producer waits for the 2 replicas in the ISR to satisfy the replication condition. The third replica is still in the assignment, but because it is out of ISR, it is not part of the replica set that the write must wait for.

To limit how much fault tolerance can degrade when the ISR shrinks, you must combine `acks=all` with **min.insync.replicas**. This lesson explains how the two configurations work together, what happens when replicas fall out of sync, and how to inspect a partition's actual state.

## 1. Replication factor and ISR are two different concepts

Each partition has a pre-assigned set of replicas. The number of replicas assigned to a partition is called the **replication factor (RF)**. For example, RF=3 means the partition has three copies assigned across three different brokers, typically consisting of one leader and two followers.

However, all three replicas do not always keep up with the leader. Kafka maintains a subset called the **ISR**:

- The ISR contains the leader and followers currently eligible to be considered synchronized with the leader.
- Followers in the ISR regularly fetch data from the leader without exceeding the lag limit configured on the broker.
- Followers that lag or become unreachable can be removed from the ISR.
- When a follower resumes operating and catches up with the leader's log, it can be added back to the ISR.

Therefore, RF describes the number of replicas assigned to the partition, whereas ISR describes the replicas currently participating in the synchronized set. The ISR size can vary with broker, network, and system load conditions.

| Concept | Meaning | Nature |
|---|---|---|
| Replication factor | Number of replicas assigned to the partition | Assignment configuration; changes only when replica assignment changes |
| Leader | Replica currently accepting writes and serving as partition leader | One leader at a time |
| Follower | Replica copying data from the leader | Can keep up or lag |
| ISR | Set of synchronized replicas, including the leader | Changes dynamically with replication state |
| Out-of-sync replica | Assigned replica currently not in the ISR | Not part of the set `acks=all` waits for |

Example of a partition with RF=3:

~~~text
Partition orders-0

Replica assignment:
  broker-1  leader
  broker-2  follower
  broker-3  follower

Current ISR:
  broker-1
  broker-2

Out of ISR:
  broker-3
~~~

The partition still has three assigned replicas, yet only two replicas are in the ISR. The fact that `broker-3` still appears in the assignment does not mean the producer has to wait for `broker-3` when using `acks=all`.

## 2. `acks` decides what level of confirmation the producer waits for

Producers have three primary options for `acks`:

| Value | Response condition | Characteristics |
|---|---|---|
| 0 | Producer does not wait for broker acknowledgement | Low latency, producer does not know for sure whether the broker wrote successfully |
| 1 | Leader acknowledges after appending the record to its local log | Does not wait for followers to finish replicating |
| all or -1 | Waits for all replicas in the ISR to satisfy confirmation conditions | Higher durability, depends on ISR size and state |

With `acks=1`, the leader can return success immediately after appending the record to its own log. If the leader fails before another follower receives the record, the record may be lost when a new leader is elected.

With `acks=all`, the leader returns confirmation only after the record is replicated to the replicas in the ISR per Kafka's replication mechanism. Commit eligibility is represented by the **high watermark (HW)**: the record must fall below the boundary sufficiently replicated per the ISR. A producer may therefore wait longer if a follower is still in the ISR but fetching slowly.

The key point is that the replica set evaluated is the ISR at the time replication and confirmation are processed. Kafka does not wait for a follower that has already been removed from the ISR merely because that follower remains in the replica assignment.

## 3. Example: RF=3 but acks=all waits for only two replicas

Assume topic `orders` has partition `orders-0` with a replication factor of 3:

- `broker-1` is the leader.
- `broker-2` and `broker-3` are followers.
- Initially, all three replicas are in the ISR.

When a producer sends a record with `acks=all` while all three replicas are in the ISR, the leader must wait for replication conditions across all three replicas.

Later, `broker-3` lags or loses connectivity long enough to be removed from the ISR. The new state is:

~~~text
Replica assignment: [broker-1, broker-2, broker-3]
Current ISR:        [broker-1, broker-2]
Out of ISR:         [broker-3]
~~~

A new record is sent with `acks=all`. The producer waits for `broker-1` and `broker-2` to meet replication requirements. The producer does not wait for `broker-3` because `broker-3` is already out of ISR.

~~~mermaid
flowchart TD
    P["Producer<br/>acks=all"] --> L["broker-1<br/>Partition leader"]
    L --> F1["broker-2<br/>Follower in ISR"]
    L -.-> F2["broker-3<br/>Follower out of ISR"]
    F1 --> A["Sufficient replicas in ISR<br/>meet condition"]
    A --> ACK["Leader returns ACK to producer"]
    F2 -.-> N["Not in the set waited on<br/>for this write"]
~~~

The diagram illustrates the state after `broker-3` has left the ISR. Dashed lines show that `broker-3` is still assigned as a replica and may resume syncing later, but is not part of the current ISR set.

If `broker-3` catches up with the leader, Kafka can add it back to the ISR. Thereafter, subsequent writes with `acks=all` will need to satisfy the conditions of the updated ISR, including `broker-3`.

## 4. `min.insync.replicas` sets the minimum threshold for writes

**min.insync.replicas** is the setting that defines the minimum number of replicas that must be in the ISR for the broker to accept writes when a producer uses `acks=all`.

This setting is typically configured at the topic or broker level. When a producer sends a record with `acks=all`:

- If the ISR size is greater than or equal to `min.insync.replicas`, the broker can accept the write and wait for ISR confirmation.
- If the ISR size is lower than `min.insync.replicas`, the broker rejects the write rather than accepting a replication level below the configured threshold.

The `min.insync.replicas` setting does not require all assigned replicas to be online. It sets the minimum threshold for the number of replicas currently in the ISR.

### Example with RF=3 and min.insync.replicas=2

~~~properties
min.insync.replicas=2
~~~

Assume the topic is created with a replication factor of 3. Outcomes by ISR size:

| Current ISR | acks=all | Outcome when min.insync.replicas=2 |
|---:|---|---|
| 3 | Waits for all 3 replicas in ISR | Write can succeed |
| 2 | Waits for both replicas in ISR | Write can succeed |
| 1 | Only leader remains in ISR | Rejected because below threshold of 2 |
| 0 | No valid ISR | Cannot write |

The phrase "write can succeed" still depends on broker health, partition leader availability, timeouts, permissions, and other error conditions. The table illustrates only the effect of ISR size and `min.insync.replicas`.

With RF=3 and `min.insync.replicas=2`, the cluster can continue accepting writes when one replica leaves the ISR, but rejects writes when only one replica remains in the ISR. This establishes a balance between write availability and the minimum replication level the application requires.

### Why not set min.insync.replicas equal to the replication factor?

If you set `min.insync.replicas=3` with RF=3, a single follower leaving the ISR causes the broker to reject new writes with `acks=all`. This setting forces all three replicas to stay in the ISR to continue writing.

This may suit workloads that prioritize maximum replication guarantees, but it reduces write availability during a single-broker failure. For many production systems, RF=3 and `min.insync.replicas=2` is a common configuration to maintain at least two synchronized copies whenever a write is accepted.

No single value suits every system. Choose the threshold based on acceptable data loss, availability requirements, broker topology, and fault tolerance of each workload.

## 5. Configuring topics and producers in Java

You can create a topic with three replicas and set `min.insync.replicas` to 2 with:

~~~bash
bin/kafka-topics.sh --bootstrap-server broker-1:9092 --create --topic orders --partitions 6 --replication-factor 3 --config min.insync.replicas=2
~~~

For an existing topic, you can alter the topic configuration with the appropriate admin tool:

~~~bash
bin/kafka-configs.sh --bootstrap-server broker-1:9092 --entity-type topics --entity-name orders --alter --add-config min.insync.replicas=2
~~~

A Java producer can configure `acks=all` and enable idempotence:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public class ReliableOrderProducer {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();

        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "broker-1:9092,broker-2:9092,broker-3:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(ProducerConfig.ACKS_CONFIG, "all");
        properties.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {
            ProducerRecord<String, String> record = new ProducerRecord<>(
                "orders",
                "order-1042",
                "{\"status\":\"PLACED\"}"
            );
            producer.send(record).get();
        }
    }
}
~~~

In this example:

- `acks=all` requires acknowledgement across the entire current ISR.
- `enable.idempotence=true` helps the producer avoid duplicate records caused by retries within producer idempotence guarantees.
- `min.insync.replicas=2` on the topic enforces a minimum of two replicas in the ISR for writes using `acks=all`.

Idempotence does not increase replica counts, does not modify the ISR, and does not turn `acks=all` into waiting for every configured replica. It solves a different problem: avoiding duplicate records caused by producer retries under conditions supported by Kafka.

## 6. When the ISR changes while a producer is writing

The ISR is not a static list. It changes as followers lose their ability to keep up or catch back up with the leader. This creates several scenarios that producers must handle.

### Follower is slow but still in the ISR

If a follower remains in the ISR while fetching slowly, `acks=all` may have to wait for that follower. Increased wait time can push the producer close to `request.timeout.ms` or `delivery.timeout.ms`. A timeout does not automatically prove the record was not written; producers and applications need to handle retries according to appropriate settings and semantics.

### Follower is removed from the ISR

When a follower fails to meet catch-up conditions, the leader can remove it from the ISR. After the ISR shrinks, writes with `acks=all` only need to satisfy the current ISR, provided the ISR size is not below `min.insync.replicas`.

If a follower is removed from the ISR while a record is awaiting confirmation, the high watermark can advance based on the new ISR and release the pending request without waiting for the removed follower to catch up. Thus, `acks=all` reflects the synchronization state the leader is currently using to determine commits, not the entire initial replica assignment.

If the ISR drops below the minimum threshold, the broker rejects writes. Depending on when this is detected, the producer may receive errors such as `NotEnoughReplicasException` or `NotEnoughReplicasAfterAppendException`. An error after append means the record may have been written on the leader, yet the broker could not fulfill the requested acknowledgement level. Applications should never interpret every send failure as proof that the record was definitely never appended.

### Follower catches up and rejoins the ISR

A follower must fetch enough data and satisfy synchronization criteria before being added back to the ISR. After joining the ISR, the follower once again participates in confirmation conditions for subsequent `acks=all` writes.

A follower reappearing in the ISR does not mean a producer waiting on an older write must automatically resend it. The producer handles request outcomes according to protocol and retry policies; applications should use event IDs or idempotence where appropriate to manage ambiguous outcomes.

## 7. Inspecting actual replica assignment and ISR

Do not infer how many replicas are being waited on solely from the replication factor in topic configuration. Inspect the partition state to know the replica assignment and ISR at check time.

You can use:

~~~bash
bin/kafka-topics.sh --bootstrap-server broker-1:9092 --describe --topic orders
~~~

Illustrative output:

~~~text
Topic: orders
Partition: 0
Leader: 1
Replicas: 1,2,3
Isr: 1,2
~~~

How to read it:

- `Replicas: 1,2,3` shows the three brokers assigned replicas for the partition.
- `Leader: 1` shows `broker 1` is currently the leader.
- `Isr: 1,2` shows only brokers 1 and 2 are currently in the ISR.
- `Broker 3` is still assigned, yet currently out of ISR.

In operations, monitor ISR size, count of out-of-ISR replicas, follower lag duration, and producer errors. A single `describe` command is only a snapshot at one point in time; monitor continuously or use metrics to detect abnormal ISR changes.

## 8. What does acks=all guarantee and not guarantee?

Combining `acks=all` with an appropriate `min.insync.replicas` improves durability of confirmed data, but it is not an absolute promise that every assigned copy has written the data or that no failure scenario can ever lose data.

| Statement | True or false | Explanation |
|---|---|---|
| `acks=all` waits for every replica in the replica assignment | False | It waits for replicas currently in the ISR |
| `acks=all` waits for every replica in the ISR | True | This is the replica set used for confirmation conditions |
| `min.insync.replicas` forces all assigned replicas to be online | False | It sets a threshold on the number of replicas in the ISR |
| RF=3, ISR=2, min ISR=2 can accept writes | True | Two replicas in the ISR satisfy the threshold |
| RF=3, ISR=1, min ISR=2 still writes successfully with `acks=all` | False | Broker rejects writes because ISR is below threshold |
| `acks=all` means every replica has fsynced data to physical media | False | ACK reflects Kafka replication conditions, not a physical fsync guarantee on every broker |
| `enable.idempotence` increases the number of copies | False | Idempotence handles duplicates from retries, not replication factor |

Key limitations to remember:

- **Replica assignment is not the confirmation set.** Replicas outside the ISR may not yet have the record when the producer receives an ACK.
- **`min.insync.replicas` is a threshold, not a fixed copy count.** When ISR is larger than the threshold, `acks=all` still waits for all current ISR members.
- **ACK does not equal fsync on every disk.** Kafka relies on replication and log storage mechanisms; do not interpret ACK as every replica having flushed data to physical media.
- **Losing all remaining copies can still cause data loss.** Safety depends on how many replicas actually hold the record, correlated failures, operational policies, and other durability configurations.
- **Producer timeouts can produce ambiguous outcomes.** A record may already be appended even if the application did not receive an ACK; handle retries and idempotence properly.

## 9. How to choose configurations based on system requirements

You can start from the options below and adjust to specific requirements:

| Goal | Replication factor | min.insync.replicas | Producer acks | Trade-off |
|---|---:|---:|---|---|
| Simple test environment | 1 | 1 | all or 1 | No replica redundancy |
| System needing to continue writing when losing one broker | 3 | 2 | all | Requires at least two replicas in ISR to write |
| Prioritizing replication to all three replicas before accepting writes | 3 | 3 | all | One replica leaving ISR can cause writes to be rejected |
| Workload accepting higher risk to prioritize availability | 3 | 1 | all | Can write when only one replica remains in ISR |

These are examples of policy choices, not configurations applicable to every system. For critical data, you should generally:

1. Choose a sufficiently large replication factor and distribute replicas across distinct brokers or failure domains.
2. Set `min.insync.replicas` according to the minimum number of copies required when accepting writes.
3. Configure producers to use `acks=all`.
4. Enable idempotence where appropriate to reduce retry duplicates.
5. Monitor ISR shrink/expand, producer error rates, and confirmation latency.
6. Test broker stops, follower lag, and network disconnections to verify actual policy behavior.

If high durability is required, also evaluate replica placement, rack awareness, broker configurations, recoverability, and procedures for handling data quorum loss. Simply raising the replication factor without checking ISR and `min.insync.replicas` will not ensure writes wait for the desired number of copies.

## 10. Check your understanding

1. What does RF=3 mean? — The partition is assigned three replicas.
2. What does ISR=2 mean? — Currently two replicas, including the leader, are in the synchronized set.
3. With `acks=all`, which set does the producer wait for? — All replicas in the partition's current ISR.
4. If RF=3 but one follower is out of ISR, does the producer wait for that follower? — No.
5. What does `min.insync.replicas=2` do? — Rejects `acks=all` writes if the ISR has fewer than two replicas.
6. With RF=3, ISR=2, and min ISR=2, can writes succeed? — Yes, provided all other write conditions are met; `acks=all` waits for both replicas in the ISR.
7. What happens if ISR drops to one while min ISR is two? — The broker rejects writes; the producer must handle the error.
8. Does `acks=all` prove every replica has fsynced data to disk? — No. It represents Kafka's replication condition.

When evaluating Kafka data durability, look simultaneously at replication factor, ISR, `min.insync.replicas`, and producer `acks`. **`acks=all` means waiting for all currently synchronized replicas, while `min.insync.replicas` determines the minimum number of synchronized replicas required for the broker to accept a write.** Together, these two configurations establish a write policy suited to the level of risk the system accepts.
