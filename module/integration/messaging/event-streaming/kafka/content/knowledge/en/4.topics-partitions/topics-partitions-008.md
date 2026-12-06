# Increasing Partitions and Its Impact on Key Mapping

In Kafka, a partition is the unit of storage, ordering, and parallel processing for a topic. Increasing the partition count can allow a topic to accept more parallel writes and enable consumer groups to process with higher concurrency. However, for producers that use keys to select partitions, changing the partition count also changes the key-to-partition mapping. A key previously written to one partition may be routed to another partition on subsequent sends.

This is an architectural change, not merely bumping a configuration number. Older records remain in their original partitions, while new records may be written to new partitions. Because Kafka only guarantees order within each partition, a key appearing in two partitions can break observed ordering between older history and newer events. For compacted topics, the same key may also end up in multiple partitions, and compaction does not merge them across the topic.

This article explains how Kafka maps keys, what happens when partitions are increased, the risks to ordering and log compaction, and how to plan safe scaling for Java/Spring Kafka systems.

## 1. Partitions and Keys in a Topic

A topic is divided into one or more partitions. Each partition is an independent log where records are appended with strictly increasing offsets. Kafka guarantees read order within a partition. Across different partitions, there is no total order.

Producers can send records in one of several ways:

- Explicitly specify the partition in `ProducerRecord`.
- Send a key and let the partitioner pick the partition.
- Send a keyless record and let the partitioner distribute records.
- Use a custom partitioner to apply custom routing rules.

In the most common case, a producer sends a business key such as `orderId`, `customerId`, or `accountId`. The key routes records belonging to the same entity to the same partition. Consumers in the same group can process different partitions in parallel, while records for the same key are read in order within that partition.

For example, an `orders` topic with four partitions:

~~~text
orders
  partition 0: order-100, order-104, order-108, ...
  partition 1: order-101, order-105, order-109, ...
  partition 2: order-102, order-106, order-110, ...
  partition 3: order-103, order-107, order-111, ...
~~~

This is purely an illustration. In practice, partitions are chosen by hashing the serialized key, not by taking the numeric suffix of `orderId`.

If every event for `order-100` is sent with the same key, same serializer, same partitioner, and same partition count, the producer routes them to the same partition. Consumers can process those events in offset order within the partition.

## 2. How Does Kafka Map Keys to Partitions?

With a Java producer using the default partitioner and a keyed record, Kafka typically selects the partition by hashing the bytes of the serialized key and taking the modulo with the partition count.

This can be expressed generally as:

\[
partition = positiveHash(serializedKey) \bmod partitionCount
\]

In the common `DefaultPartitioner` of the Kafka Java client, hashing is based on Murmur2. Note that Kafka hashes **the serialized bytes**, not the Java object or character string seen by the developer.

For example, if the key is the string `order-42` and `StringSerializer` produces a deterministic byte sequence, the producer uses those bytes to calculate the partition. If two producers serialize the same key into two different byte sequences, they may choose two different partitions even though the displayed values look identical.

Factors determining the mapping result:

- **Key content:** two different keys can produce different hashes.
- **Serializer:** the same object serialized differently produces different bytes.
- **Partitioner:** the default partitioner and custom partitioners can use different algorithms.
- **Partition count:** acts as the modulus of the mapping; changing it can change a key's partition.
- **Explicitly specified partition:** if `ProducerRecord` specifies a partition, the producer does not pick a partition by key hash.

For keyless records, the producer cannot hash by entity. Modern Java clients' default partitioners generally use sticky partitioning: sticking to one partition for a batching window to pack batches efficiently, then switching when appropriate. Thus, null keys also provide no per-entity ordering guarantee.

### Example with Four Partitions

Suppose a key has an illustrative positive hash value of 42. With four partitions:

\[
42 \bmod 4 = 2
\]

That key is written to partition 2.

If the topic is increased from four to six partitions, the calculation becomes:

\[
42 \bmod 6 = 0
\]

The same key may now be written to partition 0 on new sends.

Another key with an illustrative hash of 12:

\[
12 \bmod 4 = 0,\qquad 12 \bmod 6 = 0
\]

This key still maps to partition 0. Thus, not every key is guaranteed to move partitions when partitions increase; however, applications must not rely on some keys coincidentally staying put.

The numbers 42 and 12 here only illustrate modulo arithmetic, not actual hash outputs for those `orderId` strings.

## 3. What Changes When Increasing Partitions?

Suppose the `orders` topic currently has four partitions and is increased to six partitions.

Before scaling, new records were routed into partitions 0 through 3. After scaling, producers may route records into partitions 0 through 5 depending on partitioner output.

Three facts must be kept distinct:

1. **Old partitions still exist.** Partitions 0 through 3 do not change IDs or get renamed automatically.
2. **New partitions are added.** Partitions 4 and 5 initially hold no records since the topic was just expanded; new records can start being written to them.
3. **Old records do not move automatically.** Kafka does not re-read the entire log to redistribute old records across six partitions under the new mapping.

Consequently, a key's history can split into two parts:

~~~text
Before increasing partitions:
  order-42 -> partition 2
      offset 0: OrderCreated
      offset 8: PaymentAuthorized
      offset 15: OrderPacked

After increasing from 4 to 6:
  order-42 -> partition 0 (per hash and new partition count)
      offset 0: OrderShipped
      offset 1: OrderDelivered

History remains in partition 2;
new events may appear in partition 0.
~~~

Offsets only have meaning inside a partition. Offset 1 of partition 0 cannot be directly compared with offset 15 of partition 2 to deduce business order. Consumer groups may also process the two partitions at different times.

### Increasing Partitions Is Not Data Migration

Increasing partitions does not repartition existing records. It expands the topic layout so subsequent writes can use additional partitions.

If a key's entire history must reside in the same new partition, you must execute a controlled migration or data replay workflow to a target topic. Simply increasing partitions does not accomplish that.

### Increasing Partitions Does Not Automatically Increase Replication Factor

Partition count and replication factor are two separate configurations:

- Partition count determines the number of independent logs and potential parallelism.
- Replication factor determines the number of copies of each partition across brokers.

Increasing partitions does not increase the replication factor. You must verify replica assignment for the new partitions, leader distribution, and load across brokers according to cluster policies.

## 4. Impact on Per-Key Event Ordering

Kafka guarantees record order within a single partition, not across partitions. When partition counts change, the same key may map to a different partition. This is the primary risk when business logic relies on per-entity order.

Suppose order `order-42` emits events:

1. OrderCreated
2. PaymentAuthorized
3. OrderShipped

Before scaling, all three events were written to partition 2. Consumers reading by offset observe this order.

After increasing partitions, `OrderDelivered` may be written to partition 0. If a consumer processes partition 0 before finishing remaining records in partition 2, the system may observe `OrderDelivered` before `OrderShipped`.

This can cause business bugs:

- Order state reverts to an older state when delayed events are applied afterward.
- Read models display incorrect status temporarily.
- A consumer sends notifications or invokes external services in an unintended order.
- State-transition validation rejects an event because it arrives ahead of its prerequisite event.
- Retries and parallel processing make observed ordering even less predictable.

Even with a single consumer instance, the consumer reads multiple partitions with no global order between them. If listeners or application logic process concurrently, out-of-order task completion becomes even more pronounced.

### When a Key Stays on the Same Partition

Some keys may coincidentally keep mapping to the same partition ID after a partition increase. Those keys continue having old history and new records in the same log. However, this is purely an artifact of hash and modulo math, not a topic-wide guarantee.

Never build business correctness on the assumption that a key will not change partitions.

### How to Protect Business Correctness

If ordering is mandatory, add verification mechanisms at the application layer:

- Attach monotonically increasing per-entity sequence numbers or state versions.
- Consumers apply only valid next versions; stale or duplicate events are skipped or routed to special handling.
- Use conditional database updates, e.g., updating only when the new version exceeds the current version.
- Design idempotent handlers so redelivered events do not repeat side effects.
- For strict sequential requirements, maintain a stable routing lane per key and perform controlled cutovers when changing routes.

Sequence numbers do not enforce transport order between two partitions. They enable applications to detect and govern business order when records arrive out of order.

## 5. Special Impact on Compacted Topics

With log compaction enabled, Kafka retains the latest state per key within each partition. Compaction runs per partition; it does not scan the whole topic to merge identical keys sitting in different partitions.

If a key was previously written to partition 2, then after increasing partitions is written to partition 0, the topic may contain:

~~~text
partition 2:
  key=customer-42, value=ACTIVE

partition 0:
  key=customer-42, value=SUSPENDED
~~~

Even though both records share the same key, the log cleaner does not merge them across partitions. Both values can remain after compaction.

The problem becomes worse with tombstones:

~~~text
partition 2:
  key=customer-42, value=ACTIVE

partition 0:
  key=customer-42, value=null   (tombstone)
~~~

The tombstone in partition 0 only marks the key deleted within that partition. It does not remove the `ACTIVE` record in partition 2. If a consumer builds a state store by reading multiple partitions without global ordering, the final state may not match expectations.

Therefore, increasing partitions on a compacted topic storing per-key state must be evaluated very carefully. The standard contract of a compacted topic assumes the same key always routes to the same partition throughout the data lifecycle. Changing partition counts can break that assumption for new writes.

If a compacted topic's layout must change, plan a migration to a new topic, transfer full required history or state under a consistent mapping, define a cutover point, and verify state store output before switching consumers.

## 6. How Does Increasing Partitions Affect Consumer Groups?

Within a consumer group, each partition is assigned to at most one consumer in the group at a time. Multiple consumers can process different partitions in parallel.

Example:

| Partition Count | Consumers in Group | Max Parallel Utilization |
|---:|---:|---|
| 4 | 1 | 1 consumer handles 4 partitions |
| 4 | 2 | Up to 2 active consumers |
| 4 | 4 | Up to 4 active consumers |
| 4 | 6 | 2 consumers receive no partitions |
| 8 | 4 | Up to 4 consumers, each may receive multiple partitions |
| 8 | 8 | Up to 8 active consumers |

Increasing partitions creates more opportunity for consumer group parallelism, but it does not automatically spin up extra consumers. If the group still has only two consumers, scaling from four to eight partitions does not increase active consumers beyond two.

When topic metadata changes, the consumer group may trigger a rebalance to redistribute partitions. During a rebalance, processing may pause or be interrupted depending on the assignor, rebalance protocol, and client configuration. With cooperative rebalancing, revocation and reassignment can occur incrementally, yet applications must still account for assignment changes.

Other operational impacts:

- Consumers must refresh metadata to discover new partitions.
- Assignment changes can lengthen rebalances and affect latency.
- Each extra partition adds broker overhead for logs, indexes, files, metadata, and replicas.
- More partitions can increase recovery cost, leader election overhead, and disruption when brokers disconnect.
- Higher partition counts do not resolve a hot key, since all records for that key still route to one partition at a time.

### Partition Count Sets the Parallelism Ceiling, Not an End Goal

In a consumer group, partition count generally caps how many consumers can process simultaneously. However, choosing too many partitions also carries broker, client, and operational costs. Determine expected consumers, per-partition throughput, record sizes, latency, and cluster scalability before deciding.

## 7. Example: Increasing Partitions via CLI and Java AdminClient

### Using kafka-topics.sh

Suppose the `orders` topic has four partitions and should be increased to eight:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --alter \
  --topic orders \
  --partitions 8
~~~

The value passed is the desired total partition count after the change, not the number of partitions to add. In this example, Kafka increases from four to eight.

Inspect the topic layout:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
~~~

The output shows partition counts and replica assignments. Verify leaders, replicas, and ISRs of the new partitions after the change.

Kafka allows increasing a topic's partition count, but does not support directly decreasing partitions. If fewer partitions are needed, you typically must create a new topic and migrate data according to plan.

### Using AdminClient in Java

Partitions can be managed with Kafka `AdminClient`:

~~~java
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.ExecutionException;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewPartitions;

public class TopicPartitionManager {
    public static void increaseOrdersPartitions()
            throws InterruptedException, ExecutionException {
        Properties properties = new Properties();
        properties.put(
            "bootstrap.servers",
            "localhost:9092"
        );

        try (AdminClient admin = AdminClient.create(properties)) {
            admin.createPartitions(
                Map.of("orders", NewPartitions.increaseTo(8))
            ).all().get();
        }
    }
}
~~~

In production systems, topic administration is typically executed by a deployment job or authorized governance component rather than letting every service instance alter topic topology at startup.

`createPartitions` only completes partition creation. It does not migrate old records, guarantee keys stay on their partitions, or verify business order remains intact. Those conditions must be evaluated separately.

## 8. When Should You Increase Partitions?

Increasing partitions is appropriate when evidence shows the current partition count limits throughput or parallelism and the cluster has enough resources to operate additional partitions.

Signals to check:

- Consumer lag grows persistently even after consumers are tuned and adequately provisioned.
- Active consumer count is capped by the current partition count.
- Per-partition throughput has hit practical producer, broker, or consumer limits.
- Data contains enough distinct keys to distribute load evenly across more partitions.
- Brokers have headroom for additional storage, replication, file handles, and network costs.

However, if a single hot key accounts for most traffic, increasing partitions does not split that key's load. Because the key still routes to one partition, the consumer handling that hot key remains a bottleneck. In that case, re-examine the key model, entity granularity, business limits, or dedicated hot-key handling.

Before increasing partitions, evaluate:

1. Does the topic have strict per-key ordering requirements?
2. Is the topic compacted and used as a source for state reconstruction?
3. Do producers use the default partitioner, a custom partitioner, or explicit partition assignment?
4. Do all producers use identical serializers and key-generation rules?
5. Can consumers tolerate events for the same entity appearing across multiple partitions?
6. Do consumer counts, brokers, replicas, and storage align with the new partition count?
7. Can the change be executed during low traffic while monitoring rebalances?

If the topic stores an event history where applications simply consume all events, scaling may be acceptable after assessing ordering. If the topic stores key-compacted state or business logic depends on strict ordering, design a migration before making changes.

## 9. Approaches for Keeping Key Mappings Stable When Scaling

No partition-increase method automatically preserves key mappings for every topic. The right choice depends on ordering needs, compaction, acceptable downtime, and how consumers build state.

### Keep Partition Count Fixed and Optimize First

Before adding partitions, optimize producer batching, compression, linger, concurrent requests, batch consumer processing, database queries, and broker settings. This option has the least impact on key mapping.

### Use a Custom Partitioner or Stable Routing Table

Applications can maintain an explicit mapping from keys or logical shards to partitions. When adding partitions, the system moves only selected shards following a cutover plan. This requires every producer to obey the exact same routing table and configuration version.

Do not just add a custom partitioner that still computes modulo over the current partition count and assume key stability is solved. If the algorithm still reduces hash modulo current partition count, remapping still occurs.

### Use Virtual Shards

Instead of mapping keys directly to physical partitions, map keys onto a fixed number of virtual shards. A separate routing table maps virtual shards to physical partitions. When scaling, ownership of selected shards can be shifted in batches.

Virtual shards bound the blast radius of migration, yet do not eliminate data movement and ordering concerns. When a shard moves to another partition, define a write pause, migrate required state or history, and only then flip producers to the new route.

### Create a New Topic and Migrate Under Control

For compacted topics or streams requiring strict ordering, creating a new topic is often easier to control than altering a live topic's partition count in place.

A migration plan can include:

1. Create the new topic with sized partition count and replication factor.
2. Lock down key serializer, partitioner, and routing rules for the target topic.
3. Choose a cutover point or pause writes to prevent two paths from emitting unsynchronized events.
4. Migrate current state or replay required history to the new topic, ensuring all events for the same key follow one route.
5. Record event IDs or sequence numbers so consumers detect duplicates and out-of-order arrivals.
6. Verify record counts, per-key state, tombstones, lag, and replica assignment.
7. Switch consumers and producers to the new topic at a controlled checkpoint.
8. Retire the old topic only after confirming no consumers or processes still depend on it.

Migration details must fit retention, data volume, allowable downtime, and history requirements. Never delete the old topic immediately after updating producer configs.

## 10. Pre- and Post-Increase Checklist

| Timing | Items to Verify |
|---|---|
| Before change | Record partition count, replica assignment, leaders, and ISRs |
| Before change | Confirm whether the topic is compacted and whether key ordering is required |
| Before change | Audit serializers, partitioners, and key construction across all producers |
| Before change | Estimate consumer count, throughput, storage, and broker capacity |
| During change | Increase to the desired total partition count and watch for Admin API errors |
| After change | Inspect new partitions, leaders, replicas, and ISRs |
| After change | Monitor consumer rebalances, lag, throughput, and latency |
| After change | Verify whether the same key appears in different partitions |
| After change | Validate sequences/versions, business states, and duplicate behavior |
| After change | For compacted topics, inspect state stores and tombstones end-to-end |

A scaling event should be considered stable only once the system hits target throughput, consumer groups operate normally, and per-key business invariants hold.

## 11. Common Misconceptions

- **"Increasing partitions automatically redistributes old records."** Kafka keeps old records in their original partitions. Increasing partitions only opens space for new writes.
- **"The same key always stays in the same partition even when partition count changes."** That holds only while routing inputs—including partition count, serializer, and partitioner—remain compatible.
- **"Increasing partitions always increases throughput."** It increases potential parallelism. Brokers, producers, consumers, network, or a hot key can still be the bottleneck.
- **"A consumer group can scale parallelism without limit."** Partition count caps how many consumers can be assigned partitions concurrently.
- **"Compaction automatically merges identical keys across all partitions."** Compaction runs per partition. The same key in two partitions can retain two independent values.
- **"Increasing partitions is equivalent to increasing replication factor."** Those two configurations solve two different problems: parallelism and data redundancy.
- **"You can reduce partition count with an alter command."** Kafka supports increasing partitions directly; reducing partitions typically requires creating a new topic and migrating data.

## 12. Conclusion

Increasing the partition count can improve Kafka scalability and parallelism, but it also alters key mapping for new records. Existing records are not relocated, so a single key can end up with history in an old partition and new events in another. This directly affects ordering, consumer processing, and especially compacted topics.

Before scaling, clarify per-key ordering needs, active serializers and partitioners, compaction status, consumer group capacity, and broker resources. For streams without global ordering dependencies, increasing partitions can be an appropriate scaling step after load testing. For compacted topics or strict ordering requirements, rely on stable routing strategies and controlled migrations to preserve data consistency.
