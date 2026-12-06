# Relationship between acks, min.insync.replicas, and data durability

## Objectives

Kafka replicates partitions so that a single broker failure does not necessarily cause data loss or halt the entire processing stream. However, a high replication factor alone is not enough to determine how safely a record is acknowledged. The producer chooses `acks`, the topic/broker sets `min.insync.replicas`, and the ISR state shows which replicas are keeping up with the leader. These three factors work together to decide whether a write is accepted and how many replicas must confirm it.

After this lesson, you will be able to:

- Distinguish replication factor, leader replica, follower, and ISR.
- Accurately explain `acks=0`, `acks=1`, and `acks=all`.
- Understand `min.insync.replicas` as the minimum ISR threshold for `acks=all` writes.
- Predict write outcomes when ISR shrinks or leadership changes.
- Distinguish replication acknowledgement from flushing data to storage devices.
- Configure Java/Spring Kafka producers and topics to balance durability with availability.
- Verify behavior using the Kafka CLI and simulated broker failures.

## 1. Replication and ISR

A partition can have multiple replicas distributed across different brokers. One replica holds the leader role; the remaining replicas are followers. Producers send records to the leader. Followers actively fetch data from the leader and append records to their local logs.

For example, topic `orders` has a replication factor of three. Partition `orders-0` has three replicas on brokers 1, 2, and 3:

```mermaid
flowchart LR
    P[Producer] --> L[Broker 1\nLeader]
    L -->|Fetch records| F1[Broker 2\nFollower]
    L -->|Fetch records| F2[Broker 3\nFollower]
    L --> C[Consumer reads from leader]
```

Replication factor (RF) is the number of replicas assigned to a partition. RF equal to three means Kafka intends to maintain three copies per the assignment. It does not mean all three replicas are always online or always synchronized.

**ISR (in-sync replicas)** is the set of replicas currently considered by Kafka to be keeping up with the leader and eligible for safe leader election under current replication state. The ISR usually consists of the leader and followers meeting synchronization requirements. When a follower lags beyond the configured threshold or a broker loses connectivity, the follower can be removed from the ISR. When the follower catches up again, it can be added back to the ISR.

| Term | Meaning |
|---|---|
| Replication factor | Number of replicas assigned to a partition |
| Leader | Replica handling read/write requests for the partition |
| Follower | Replica fetching records from the leader to maintain a copy |
| ISR | Replicas currently considered synchronized with the leader |
| LEO (Log End Offset) | End position of a replica's log; LEOs of leader and followers can differ |
| High watermark (HW) | Boundary of records replicated to the required ISR; normal consumers only read records below HW |

Suppose a partition has RF=3. When all brokers are synchronized, `Replicas` and `Isr` may both list brokers 1, 2, and 3. If broker 3 lags and is removed from the ISR, `Replicas` remains 1, 2, 3 while `Isr` drops to 1, 2. The data assigned to broker 3 may still remain on disk; it simply no longer counts as an in-sync replica for write and leader election decisions.

## 2. What does producer `acks` decide?

`acks` is the producer configuration specifying the level of confirmation the producer waits for from Kafka on each produce request. The three common values are `0`, `1`, and `all` (equivalent to `-1`).

| Value | When does the broker acknowledge? | Characteristics |
|---|---|---|
| `acks=0` | Producer does not wait for acknowledgement from the broker | Low latency, but producer does not know whether the broker received or wrote the record |
| `acks=1` | Leader has appended the record to its local log | Does not wait for follower confirmation; records can be lost if the leader fails before followers receive them |
| `acks=all` or `acks=-1` | All replicas currently in the ISR have confirmed appending the record | Strongest replication confirmation in Kafka; pairs with `min.insync.replicas` to enforce a minimum ISR threshold |

### 2.1. `acks=0`

The producer sends the request and continues without waiting for the broker to return a result. The producer cannot know if the request was rejected, the broker disconnected, or the record was appended. This setting is only suitable for data the application can afford to lose and where throughput/latency outweighs reliability.

Do not use `acks=0` for orders, payments, inventory, critical business events, or data requiring reconciliation.

### 2.2. `acks=1`

The leader appends the record to its local log and sends an acknowledgement to the producer. Followers may fetch the record afterward. If the leader stops immediately after sending the acknowledgement but before followers receive the record, the newly elected leader might not contain the just-acknowledged record.

Thus `acks=1` offers better durability than `acks=0`, but still has a window of data loss if the leader fails prior to replication.

### 2.3. `acks=all`

The leader returns an acknowledgement only after all replicas currently in the ISR confirm appending the record. This is the strongest replication guarantee for a Kafka producer. However, `all` means all replicas in the current ISR, not all replicas assigned in the replication factor and certainly not every broker in the cluster.

Example with RF=3:

- ISR contains brokers 1, 2, 3: `acks=all` waits for all three replicas in the ISR to confirm.
- Broker 3 is removed from ISR, leaving brokers 1, 2: `acks=all` waits for the two replicas remaining in the ISR.
- Only broker 1 remains in ISR: from a replication standpoint, `acks=all` only has the leader in the ISR; `min.insync.replicas` decides whether writes are permitted in this state.

Key point: `acks=all` by itself does not mandate having at least two or three replicas. That minimum threshold belongs to `min.insync.replicas`.

## 3. `min.insync.replicas` is the minimum ISR threshold

`min.insync.replicas` (min ISR) specifies the minimum number of replicas that must be in the ISR for a broker to accept a produce request using `acks=all`. This value can be set at the topic level; if a topic does not override it, the broker uses its default `min.insync.replicas`.

Example:

```properties
# Default broker setting for topics without an override
min.insync.replicas=2
```

Or set specifically for topic `orders`:

```text
min.insync.replicas=2
```

When a producer uses `acks=all`:

- If `ISR size >= min.insync.replicas`, the broker can accept the write and wait for all ISR members to confirm.
- If `ISR size < min.insync.replicas`, the broker rejects the write because there are not enough synchronized replicas per policy.

Min ISR is an admission threshold, not the number of replicas the leader settles for waiting on. With RF=3, min ISR=2, and three replicas currently in the ISR, `acks=all` still waits for all three. If the ISR shrinks to two, it waits for both. Min ISR only ensures the ISR is never smaller than two at the moment the broker accepts a write.

`min.insync.replicas` applies only to produce requests with `acks=all` (`-1`). A producer using `acks=1` can still be acknowledged by the leader even when the ISR is smaller than min ISR. Therefore, setting min ISR to two while leaving producers on `acks=1` does not achieve the intended durability policy.

## 4. Combining RF, ISR, acks, and min ISR

Assume topic `orders` has RF=3 and `min.insync.replicas=2`.

| Partition state | ISR size | Producer `acks=all` | Producer `acks=1` |
|---|---:|---|---|
| All three replicas in sync | 3 | Write succeeds; waits for all three ISR members | Write succeeds after leader append |
| One follower disconnected, leader and remaining follower in ISR | 2 | Write succeeds; waits for both ISR members | Write succeeds after leader append |
| Both followers out of ISR, leader is the only replica | 1 | Rejected because ISR is below 2 | May be acknowledged by leader; high risk of record loss |
| Leader stops when pre-failure ISR was 3 | After election, ISR may have 2 | Writes can continue once new leader has at least two in ISR | Writes can proceed once new leader is ready |
| Leader stops after ISR had already dropped to 2 | After election, ISR may have only 1 | Temporarily rejected until ISR returns to at least 2 | Writes can proceed if new leader is active |

This table assumes the remaining follower is eligible for election as leader and the cluster suffers no additional failures. Actual results also depend on the ISR immediately before the failure, replica assignment, controller/metadata state, and leader election policy.

### 4.1. Min ISR of two with RF of three

This is a common configuration when balancing durability and write availability:

- When all three replicas are in sync, `acks=all` waits for all three.
- When one follower leaves the ISR while the leader and the other follower remain active, writes continue with two in the ISR.
- When the ISR drops to one, `acks=all` writes are rejected. Kafka forces the producer to wait for replica recovery rather than acknowledging a record existing on only one replica.

Note the leader failure case: if the ISR originally had three replicas, after the leader stops, the two remaining followers can elect a new leader and still have an ISR size of two. However, if one follower had already left the ISR beforehand and then the leader stops, only one replica may remain in the ISR; `acks=all` writes must wait until a second replica catches up.

### 4.2. Min ISR of three with RF of three

With min ISR equal to three, every produce request using `acks=all` requires all three replicas in the ISR. When a single replica leaves the ISR, writes are rejected even though the remaining two replicas could still serve reads and elect a leader. This configuration prioritizes requiring three synchronized copies before confirming a write, at the cost of lower write availability during single failures or broker maintenance.

### 4.3. Min ISR of one

Min ISR equal to one allows `acks=all` to continue accepting writes when only the leader remains in the ISR. The producer still waits for all replicas currently in the ISR, which at that moment is just one node. Records may exist solely on the leader and can easily be lost if that broker fails before followers recover.

Setting RF=3 does not automatically guarantee three copies for every record. Monitor the ISR and choose a min ISR appropriate for business requirements.

## 5. Data durability and the limits of acknowledgement

`acks=all` together with min ISR establishes a replication policy, but it does not mean every acknowledgement waits for synchronous `fsync` operations across all disks.

Kafka writes records to partition logs via OS I/O and the page cache. Followers fetch and append records to their own logs. Brokers can flush data to storage devices according to schedules and flush settings; Kafka relies primarily on replication to protect data rather than forcing synchronous flushes per record before every acknowledgement. Therefore:

- `acks=all` confirms that replicas in the ISR have appended the record under the replication protocol.
- It is not a guarantee that every copy has been fsynced to physical media before the response returns.
- Simultaneous multi-broker/disk failures, widespread power outages, storage bugs, or operational mistakes can exceed the fault tolerance of RF/min ISR.
- Replicating across brokers in the same rack or same failure domain does not protect well against an entire rack/zone outage.

To improve fault tolerance, distribute replicas across racks/failure domains using rack-aware settings like `broker.rack`, monitor ISR, keep storage and networks healthy, and maintain backups or cross-cluster replication when business requirements demand another layer of protection.

### 5.1. Unclean leader election

If no replicas remain in the ISR to become leader, Kafka must choose between availability and durability. When unclean leader election is allowed, an out-of-ISR replica can be chosen as leader so the partition resumes operating, but that replica may be missing previously acknowledged records. Such an election can cause data loss or cause logs to be truncated to match the new replica's state.

If prioritizing durability, set `unclean.leader.election.enable=false` so Kafka never elects an out-of-ISR replica as leader. The partition may become temporarily unavailable until a qualified replica recovers. If unclean election is enabled, availability can increase at the cost of risking record loss. Choose based on business requirements and your running Kafka version.

### 5.2. Producer timeouts and uncertain write outcomes

A producer can time out when the leader has appended a record but failed to deliver the acknowledgement back to the client. The client cannot conclude with certainty that the record was not written. If it retries, the record may be sent again.

With an idempotent producer, Kafka uses producer ID, epoch, and sequence numbers to recognize retries within a producer session and avoid duplicates caused by protocol retries. Idempotence does not replace business-level event IDs and does not prevent an application from generating the same event across two separate executions.

Enable idempotence when producer reliability is needed:

```properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
```

In modern Kafka clients, idempotence is often enabled by default unless conflicting configurations are present; declaring it explicitly in application configs makes intent clearer. Compatible parameter values must follow the client version in use. Do not arbitrarily lower retries or change max in-flight requests without understanding their effect on ordering and idempotence.

## 6. Choosing configurations by business requirements

No single configuration fits every topic. Determine acceptable data loss, acceptable downtime, and cluster fault tolerance.

| Data type | Suggested RF | Suggested `min.insync.replicas` | Producer `acks` | Notes |
|---|---:|---:|---|---|
| Telemetry logs where partial loss is acceptable | 2 or 3 | 1 or 2 | 1 or all | Prioritizes throughput; accepts quantified risk |
| Critical business events | 3 | 2 | all | Continues writing when at least two are in ISR; stops confirming when only one remains |
| Ledgers/payments needing strict policy | 3 or per failure-domain design | 3 or 2 depending on SLA | all | High min ISR boosts durability but reduces write availability on replica errors; requires DR and idempotency design |
| Single-broker local development | 1 | 1 | all | Tests application flow only; does not represent production durability |

The RF/min ISR values in the table are starting points for discussion, not mandatory standards. For payment data, Kafka durability does not replace transactional databases, reconciliation, the outbox pattern, consumer idempotency, and disaster recovery plans.

### Configurations to avoid

- RF=3 while the producer uses `acks=1`: the producer does not wait for replication; high RF fails to deliver its full acknowledgement benefit.
- `acks=all` with min ISR=1: writes can still be acknowledged when only one replica remains in the ISR.
- Min ISR higher than the cluster's ability to sustain ISR normally: writes will be rejected frequently, causing unexpected outages.
- RF=1 for critical production data: no followers exist to take over if the leader broker fails.
- Enabling unclean leader election without explicitly accepting data loss risk: availability may be restored using a replica missing records.

## 7. Configuring topics and producers via Kafka CLI

The hands-on steps require a cluster with at least three active brokers. Examples use bootstrap server `localhost:9092`; replace with your lab cluster address. Command to create a topic with RF=3 and min ISR=2:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic orders \
  --partitions 6 \
  --replication-factor 3 \
  --config min.insync.replicas=2
```

Check leader, replicas, and ISR:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
```

Example output line:

```text
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
```

In this example, partition 0 has leader broker 1, three replicas assigned across brokers 1/2/3, and all three are in the ISR.

View topic configuration:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe
```

Change min ISR when testing:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --alter \
  --add-config min.insync.replicas=3
```

After testing, you can set it back to two:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --alter \
  --add-config min.insync.replicas=2
```

Send records with `acks=all`:

```bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic orders --producer-property acks=all \
  --producer-property enable.idempotence=true
```

Type a few records, such as `order-1001 created`, then press `Ctrl+C` to close the producer. You can test `acks=1` in another window to compare behavior when ISR shrinks:

```bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic orders --producer-property acks=1
```

## 8. Simulating ISR reduction and observing write errors

Run this in a lab cluster with three brokers and topic `orders` configured with RF=3, min ISR=2. Do not run these experiments on production topics.

### 8.1. Normal state

Run `kafka-topics.sh --describe --topic orders` and confirm each partition has all three brokers in its ISR. Send records with an `acks=all` producer; note successful delivery.

### 8.2. Stopping one follower

Pick a partition and identify its leader broker and followers in the `--describe` output. Stop one broker holding a follower of that partition—do not stop the leader. For example, if broker 3 is a follower:

```bash
docker compose stop broker-3
```

Run `--describe` again. Once the follower is removed from the ISR, the partition may show `Replicas: 1,2,3` but `Isr: 1,2`. Send records with `acks=all`: requests are still accepted because the ISR size equals the min ISR of two, and the producer waits for both remaining ISR replicas.

Restart the follower:

```bash
docker compose start broker-3
```

Wait for the follower to catch up and rejoin the ISR before moving to the next step. A running container does not automatically mean the replica is synchronized.

### 8.3. Letting ISR drop below min ISR

Once the cluster is stable, stop both followers of the test partition while keeping the leader running. When only the leader remains in the ISR, try writing with an `acks=all` producer. The broker rejects the request because ISR size is less than two. The producer may report errors such as `NotEnoughReplicasException`; if the ISR drops after the record was already appended and while waiting for confirmation, it may encounter `NotEnoughReplicasAfterAppendException`.

In the same test state, a producer using `acks=1` can still receive acknowledgement from the leader. This illustrates that min ISR does not protect `acks=1` requests.

Restart the followers and wait for ISR to return to three:

```bash
docker compose start broker-2 broker-3
```

### 8.4. Comparing with min ISR of three

Once all three replicas are synchronized, change the topic config to `min.insync.replicas=3`. Stop one follower while keeping the leader active. Now the ISR size is two, below min ISR of three, so `acks=all` writes are rejected. Restart the follower, wait for three in ISR, and verify writes resume.

### 8.5. Lessons from the experiment

Record results in a table:

| RF | Min ISR | Current ISR | `acks=all` | `acks=1` |
|---:|---:|---:|---|---|
| 3 | 2 | 3 | Succeeds, waits for 3 ISR | Succeeds after leader append |
| 3 | 2 | 2 | Succeeds, waits for 2 ISR | Succeeds after leader append |
| 3 | 2 | 1 | Rejected | May succeed if leader remains active |
| 3 | 3 | 2 | Rejected | May succeed if leader remains active |

These outcomes apply only when the partition leader remains active and broker failures match the described states. If the leader stops, Kafka must elect a new leader; outcomes then depend on how many replicas remain in the ISR and the failover duration.

## 9. Java and Spring Kafka configuration

With the Kafka Java client, you can configure the producer as follows:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "localhost:9092,localhost:9093,localhost:9094");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());

props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
```

An idempotent producer handles retries at the Kafka protocol layer. Applications should still generate stable event IDs, log correlation IDs, and handle timeout outcomes in ways that allow checking or deduplicating at the consumer.

With Spring Boot, equivalent configuration can be declared in `application.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092,localhost:9093,localhost:9094
    producer:
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
```

Topics need their own min ISR configuration or inherit the broker default. Spring producer config does not automatically set `min.insync.replicas` on topics. Manage topic configuration via the Admin API, provisioning scripts, or cluster administration tools.

## 10. Monitoring durability in operations

Checking `acks` and min ISR in configuration files is not enough. You must monitor actual replica state and produce errors.

| Metric/state | Operational meaning |
|---|---|
| ISR count per partition | Number of replicas currently qualifying as in sync |
| Under-replicated partitions | Partitions with replicas not keeping up or unavailable |
| Offline partitions | Partitions with no active leader |
| Produce request latency | Latency can increase when the leader waits for slow followers to confirm `acks=all` |
| Produce error rate | Can rise when ISR falls below min ISR or brokers are unavailable |
| `NotEnoughReplicas` errors | Broker rejected writes because ISR did not meet threshold |
| `NotEnoughReplicasAfterAppend` errors | ISR dropped below threshold while the request was waiting for acknowledgement after append |
| Leader election/unclean election | Indicates leader changes and risk of choosing a replica missing data |

When produce latency increases, check follower lag, disk I/O, inter-broker network, request queues, and ISR state. Increasing producer timeouts does not make replicas synchronize faster; it only changes how long the client waits before concluding a request failed.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking RF=3 means every write has three copies | Followers may be out of ISR or lagging | Monitor ISR and combine min ISR with `acks=all` |
| Thinking `acks=all` always waits for exactly RF replicas | `all` only waits for replicas currently in the ISR | Set min ISR to enforce the minimum threshold |
| Setting min ISR=2 while producers use `acks=1` | Broker can still acknowledge when ISR drops to one | Configure producers with `acks=all` for critical data |
| Setting min ISR=RF without accounting for maintenance/faults | One replica leaving ISR causes writes to be rejected | Choose thresholds aligned with availability and durability SLAs |
| Enabling unclean leader election so partitions always have a leader | May elect a replica missing records and lose confirmed data | Disable unclean election when prioritizing durability |
| Treating acknowledgement as fsync on every disk | Misjudges the protective scope of replication | Understand ack as replication confirmation; design storage/DR accordingly |
| Retrying with a new event ID each time | Consumers cannot recognize the same business event | Keep event IDs stable and use producer idempotence |
| Monitoring only broker up/down status | Misses follower lag or shrinking ISR | Monitor ISR, under-replicated partitions, produce latency, and errors |

## 12. Configuration checklist for critical topics

- [ ] Replication factor matches broker count and failure domains.
- [ ] Producers use `acks=all`.
- [ ] `min.insync.replicas` reflects the minimum number of copies acceptable to the business.
- [ ] Producer idempotence is enabled with compatible settings.
- [ ] Unclean leader election is set per durability/availability priorities.
- [ ] Replicas are distributed across racks/zones when infrastructure supports it.
- [ ] Consumers process idempotently to handle retries and replays.
- [ ] Alerts trigger when ISR drops, under-replicated/offline partitions rise, or produce errors occur.
- [ ] Broker maintenance procedures wait for replica recovery before moving to another node.
- [ ] Backups or disaster recovery strategies exist for incidents exceeding the replication factor.

## 13. Self-check questions

1. Does a replication factor of three guarantee that three replicas are always in the ISR? Explain.
2. Under what leader failure scenario can `acks=1` lose records?
3. Which replicas does `acks=all` wait for? Why does it not always wait for exactly RF replicas?
4. Is `min.insync.replicas` an admission threshold or the maximum number of replicas the leader needs to wait for?
5. With RF=3 and min ISR=2, what happens when ISR drops from three to two? What happens when ISR drops to one?
6. Why does min ISR not protect a produce request using `acks=1`?
7. When a leader stops after ISR had already dropped to two, why might the new leader have only one replica in the ISR?
8. Does `acks=all` mean all replicas have fsynced data to storage devices?
9. What does unclean leader election trade off between availability and durability?
10. What type of duplicates does producer idempotence solve, and why are business event IDs still needed?

## References

- [Apache Kafka — Topic-level configuration](https://kafka.apache.org/documentation/#topicconfigs): `min.insync.replicas`, replication, and topic-related settings.
- [Apache Kafka — Producer configuration](https://kafka.apache.org/documentation/#producerconfigs): `acks`, idempotence, retries, and in-flight request limits.
- [Apache Kafka — Design: Replication](https://kafka.apache.org/documentation/#replication): leader/follower, ISR, high watermark, and the replication protocol.
- [Apache Kafka — Broker configuration](https://kafka.apache.org/documentation/#brokerconfigs): `unclean.leader.election.enable` and related broker settings.
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/): producer configuration and Kafka client integration in Spring.

> `acks=all` together with `min.insync.replicas` forms an essential foundation for Kafka durability, but does not replace business-level idempotency, database transactions, backups, or disaster recovery plans. Verify configurations and behavior on your exact Kafka version before applying to production data.
