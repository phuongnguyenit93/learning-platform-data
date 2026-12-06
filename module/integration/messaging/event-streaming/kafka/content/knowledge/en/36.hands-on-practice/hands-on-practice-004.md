# Increasing Partitions to Verify Key Mapping Changes

In Kafka, producers often use keys to route related records into the same partition. With the Java producer's default partitioner, a key is serialized into bytes, hashed with Murmur2, and reduced modulo the current partition count. Consequently, when a topic's partition count increases, the same key can map to a different partition.

This lab creates a topic with 3 partitions, sends a set of keys, and records the actual partitions returned in `RecordMetadata`. It then increases the topic to 6 partitions, resends the exact same set of keys, and compares the results. You will observe which keys stay on the same partition and which keys move to new partitions, while understanding the impact on ordering and consumer groups.

This lesson belongs to the **Hands-on Practice** chapter of the **KAFKA** module. The module covers building event streaming systems with Apache Kafka, topics, partitions, offsets, producers, consumer groups, replication, and KRaft; learners implement Java/Spring Kafka, retries, ordering, transactions, Kafka Connect/Streams, and cluster operations. This lab focuses on a configuration change that directly impacts how producers route records by key.

After completing this lesson, you will be able to:

- Create a topic with a specific partition count and inspect partition metadata.
- Send the same set of keys before and after increasing partitions.
- Use `RecordMetadata.partition()` to verify the actual partition of each record.
- Explain why some keys change partitions while others may stay on the same partition.
- Identify ordering risks when the same key starts routing to a different partition.
- Propose strategies to increase parallelism while preserving the application's ordering contract.

## 1. Objective and Principle to Verify

We will change the partition count of a test topic following this flow:

```mermaid
flowchart TD
    A[Create topic: 3 partitions] --> B[Send test keys]
    B --> C[Save key -> partition mapping]
    C --> D[Increase partitions: 3 to 6]
    D --> E[Refresh producer metadata]
    E --> F[Send the same test keys]
    F --> G[Compare mappings]
    G --> H[Explain ordering and migration impact]
```

For a non-null key, the Kafka Java client's default partitioner typically determines the partition using the formula:

\[
\text{partition} = \operatorname{toPositive}(\operatorname{murmur2}(\text{serializedKey})) \bmod N
\]

where `N` is the topic's current partition count. This formula applies when the application does not specify an explicit partition and does not use a custom partitioner. If a custom partitioner, explicit partition, or another client with a different default algorithm is used, the result may differ.

When `N` changes from 3 to 6, the key's hash value does not change, but the modulo divisor changes. Not every key is guaranteed to change partitions. For a given hash, if the result modulo 6 falls in `0`, `1`, or `2`, the partition matches the result modulo 3; if the result modulo 6 falls in `3`, `4`, or `5`, the key moves to a new partition. A sufficiently large key set allows us to clearly observe this phenomenon.

## 2. Environment Setup

You need:

- A running Kafka cluster reachable at `localhost:9092`.
- Permissions to create topics, describe topics, and increase partition counts.
- A Java project with the `org.apache.kafka:kafka-clients` dependency compatible with the broker.
- The JDK version required by your Kafka client and project.

This lab uses a replication factor of 1 so it can run on a single local broker. If using a multi-broker cluster, select a replication factor appropriate to the broker count and lab policy. Never use a production topic for this lab because partition count can only be increased, not decreased via standard alter operations.

Verify the broker is reachable:

```bash
kafka-broker-api-versions.sh --bootstrap-server localhost:9092
```

On Windows distributions, use the corresponding script in `bin\windows`, such as `kafka-broker-api-versions.bat`. If the cluster enables TLS/SASL, supply client configuration matching your environment.

## 3. Step 1: Create a Topic with 3 Partitions

Create the test topic `key-remap-lab`:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 --create --topic key-remap-lab --partitions 3 --replication-factor 1
```

Describe the topic to confirm the partition count:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic key-remap-lab
```

The output should list three partition lines: `0`, `1`, `2`. The leader may be the same broker if the cluster has only one broker.

Example output format:

```text
Topic: key-remap-lab  PartitionCount: 3  ReplicationFactor: 1
  Topic: key-remap-lab  Partition: 0  Leader: 1  Replicas: 1  Isr: 1
  Topic: key-remap-lab  Partition: 1  Leader: 1  Replicas: 1  Isr: 1
  Topic: key-remap-lab  Partition: 2  Leader: 1  Replicas: 1  Isr: 1
```

If the topic already exists from a previous run, delete the test topic and wait for deletion to complete before recreating it, or choose a new test topic name. Do not delete topics containing data you need to keep.

## 4. Step 2: Create a Java Probe to Record Partitions

Create the `PartitionMappingProbe` class. The program sends the same list of keys and prints the phase, key, partition, and offset returned by the broker. Rather than computing the expected partition client-side, `RecordMetadata.partition()` provides proof of the actual partition to which the producer wrote.

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Arrays;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.ExecutionException;

public class PartitionMappingProbe {
    private static final String TOPIC = "key-remap-lab";

    private static final List<String> KEYS = Arrays.asList(
            "customer-001", "customer-002", "customer-003",
            "customer-004", "customer-005", "customer-006",
            "customer-007", "customer-008", "customer-009",
            "customer-010", "order-1001", "order-1002",
            "order-1003", "order-1004", "order-1005",
            "account-A", "account-B", "account-C",
            "tenant-east", "tenant-west"
    );

    public static void main(String[] args)
            throws ExecutionException, InterruptedException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: PartitionMappingProbe <bootstrap-servers> <phase>"
            );
        }

        String bootstrapServers = args[0];
        String phase = args[1]; // before or after

        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.ACKS_CONFIG, "all");

        try (KafkaProducer<String, String> producer =
                     new KafkaProducer<>(props)) {
            for (String key : KEYS) {
                String value = phase + "-event-for-" + key;
                ProducerRecord<String, String> record =
                        new ProducerRecord<>(TOPIC, key, value);

                RecordMetadata metadata = producer.send(record).get();
                System.out.printf(
                        "%s,%s,%d,%d%n",
                        phase,
                        key,
                        metadata.partition(),
                        metadata.offset()
                );
            }
            producer.flush();
        }
    }
}
```

If the project does not yet include the Kafka client, add a Maven dependency matching the broker/client version in your environment:

```xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>${kafka.clients.version}</version>
</dependency>
```

Declare `kafka.clients.version` in `properties` according to the version chosen by your project. Run the class from your IDE or existing Java runner. Pass the two arguments `localhost:9092 before` for the first run and `localhost:9092 after` for the second run.

## 5. Step 3: Send Keys When the Topic Has 3 Partitions

Run the program with phase `before`:

```text
PartitionMappingProbe localhost:9092 before
```

Example output (actual partitions depend on the algorithm, serialized key bytes, and client version):

```text
before,customer-001,1,0
before,customer-002,0,0
before,customer-003,2,0
before,customer-004,1,1
...
```

Save all output to a file or table for comparison in the next step. Each line has the format:

```text
phase,key,partition,offset
```

Record at least the `key` and `partition` columns. Each partition's offset starts from its current position in the topic; it does not need to be 0 if the topic already contains data.

Re-inspect the topic:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic key-remap-lab
```

Verify that the producer wrote records to the partitions reported by `RecordMetadata`. If a partition has no records yet, it may simply be because the test key set did not hash to that partition.

## 6. Step 4: Increase Partitions from 3 to 6

Alter the topic:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 --alter --topic key-remap-lab --partitions 6
```

Describe the topic again:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic key-remap-lab
```

The output should display six partitions from `0` to `5`. Note:

- The alter command only increases partition count; you cannot reduce from 6 to 3 using this command.
- Kafka does not automatically move old records from partitions 0–2 to partitions 3–5.
- New partitions initially contain no historical data; only records sent after the increase can land in them.
- Changing the partition count can change the default partitioner's output for keys.

Wait for metadata to update before rerunning the probe. This program creates a new producer on each run, so it fetches current metadata upon connecting. If using a long-running producer, ensure the client has refreshed metadata before evaluating results.

## 7. Step 5: Resend the Same Set of Keys After Increasing Partitions

Run the class again with phase `after`:

```text
PartitionMappingProbe localhost:9092 after
```

The program uses the same topic, same key list, and same default partitioner. The payload value carries a different phase label to distinguish new records; keys remain unchanged to compare mappings.

Illustrative example output:

```text
after,customer-001,4,0
after,customer-002,0,1
after,customer-003,5,0
after,customer-004,4,1
...
```

The numbers in the example are illustrative only. Actual results must come from the output of your program on the running cluster.

## 8. Step 6: Compare Before and After Mappings

Build a table from the collected data:

| Key | Partition with 3 partitions | Partition with 6 partitions | Result |
|---|---:|---:|---|
| `customer-001` | Fill in before result | Fill in after result | Unchanged / Changed |
| `customer-002` | Fill in before result | Fill in after result | Unchanged / Changed |
| `customer-003` | Fill in before result | Fill in after result | Unchanged / Changed |
| `order-1001` | Fill in before result | Fill in after result | Unchanged / Changed |
| `account-A` | Fill in before result | Fill in after result | Unchanged / Changed |

Count how many keys changed partitions and how many stayed on the same partition. With 20 distinct keys and the default partitioner, you will typically observe both groups. Not all keys are required to change, because the outcome depends on the serialized key hash and modulo arithmetic. If all 20 keys happen to stay unchanged in your run, expand the list to 100 distinct keys and rerun both phases on a fresh lab topic for a larger sample.

Explain an example:

- Before the increase, key `customer-001` mapped to partition `1` in the 3-partition topic.
- After the increase, the same key may map to partition `4` in the 6-partition topic.
- The `before` record remains in partition `1`; Kafka does not move it to partition `4`.
- The `after` record is appended to partition `4`.

Thus, the history of the same key can span multiple partitions if the partition count changes during the topic's lifecycle.

## 9. Step 7: Verify Consequences for Ordering

In Kafka, ordering is guaranteed within the scope of a single partition. Before increasing partitions, events with the same key routinely went to the same partition under the default partitioner. After the increase, new events for that key may route to a different partition while older events remain in the original partition.

Consumer groups process partitions independently. One consumer may read a new event in partition 4 before another consumer finishes reading older events in partition 1. Kafka provides no global ordering to reconstruct the before/after relationship across two partitions.

This can affect business flows such as:

- Order state updates along `OrderCreated`, `OrderPaid`, `OrderShipped`.
- Crediting/debiting balances or updating account state sequentially.
- Building keyed projections where old and new events can be processed concurrently.
- Key-based compaction when history for the same key has spread across multiple partitions.

To observe this clearly, send an additional sequence of events with the same key `order-sequence-001` before and after increasing partitions, each carrying a sequence field `1`, `2`, `3`. Check the partitions in `RecordMetadata`, then consume using a consumer group with concurrency greater than one. You will see Kafka preserves order within each partition, but does not promise that consumers will process business order across two partitions.

## 10. Post-Lab Analysis Questions

1. Why can the same key change partitions when the partition count increases from 3 to 6?
2. Why do some keys keep the same partition after increasing the partition count?
3. Does Kafka move old records to the new partitions? What evidence in the lab demonstrates this?
4. What does `RecordMetadata.partition()` confirm that simply looking at the hash formula cannot?
5. Why can increasing partitions break keyed ordering assumptions across the time of change?
6. If you need to increase consumer parallelism while still preserving per-key ordering, what approaches would you evaluate?
7. Why should you not arbitrarily increase partitions on a production topic using the default partitioner?

## 11. Approaches When Partition Increases Are Needed in Real Systems

Before increasing partitions, clearly determine whether the topic requires keyed ordering and whether consumers rely on the assumption that all events for a key always reside in the same partition.

Commonly considered options:

- **Keep the partition count unchanged:** if keyed ordering outweighs immediate scaling needs, scale consumers/brokers within existing bounds or optimize per-partition processing.
- **Create a new topic version:** create a new topic with the desired partition count, switch producers at a cutover point, and coordinate consumers to read/drain old data before processing new data. Design the cutover so two concurrent write streams do not invert order.
- **Custom partitioner or stable shard mapping:** map keys to a fixed number of logical shards, then intentionally manage shard-to-partition assignment. This requires careful control of the algorithm and topology changes.
- **Application-level version/sequence numbers:** consumers inspect entity sequence or version numbers to detect late events, ignore stale updates, or buffer out-of-order records according to business rules. This adds application-level control, though it does not create Kafka ordering across partitions.

No single approach fits every workload. You must balance ordering, throughput, migration feasibility, and operational complexity.

## 12. Extending to Consumer Group Observation

The partition count also caps the parallelism of a consumer group on a topic. With 3 partitions, at most three consumers in the same group can simultaneously be assigned partitions of that topic; extra consumers will have no partitions to process. After increasing to 6, the group can utilize up to six consumers for this topic, depending on assignment strategy and active consumer count.

You can inspect the consumer group using:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group key-remap-lab-group
```

If the consumer group has not been created yet, the command may report that the group does not exist. Start a test consumer with this group ID and check again. Observe the partition, current offset, log end offset, and lag columns; note that consumer lag does not indicate business ordering across partitions.

## 13. Clean Up the Lab Environment

After saving your comparison results, you can delete the test topic:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 --delete --topic key-remap-lab
```

Delete only the lab topic. If the cluster disables auto topic deletion or deletion is still in progress, check the status before creating a topic with the same name again.

## 14. Deliverables

The lab is complete when you have:

- `kafka-topics --describe` outputs before and after the change, proving the partition count increased from 3 to 6.
- Before and after `key -> partition` mapping lists taken from `RecordMetadata`.
- A table classifying keys whose partition stayed unchanged versus changed.
- An explanation of why old records are not moved and why new events for the same key can route to a different partition.
- An ordering risk assessment and a proposed migration approach suitable for a production topic.

## 15. Self-Assessment Checklist

- [ ] Test topic created with 3 partitions.
- [ ] Producer sent the same key list and recorded actual partitions before the change.
- [ ] Topic increased from 3 to 6 partitions.
- [ ] Producer refreshed metadata and resent the same key list.
- [ ] Compared before/after mappings using actual observed results.
- [ ] Explained why not all keys necessarily change partitions.
- [ ] Verified that old records remain on the old partitions.
- [ ] Analyzed the impact on ordering and consumer groups.
- [ ] Cleaned up the test topic or documented why it was retained.

## 16. References

- Apache Kafka documentation — Topic operations: <https://kafka.apache.org/documentation/#basic_ops_modify_topic> — modifying partition counts and topic operations.
- Apache Kafka documentation — Producer configs: <https://kafka.apache.org/documentation/#producerconfigs> — partitioner and producer settings.
- Apache Kafka Java API — `ProducerRecord` and `RecordMetadata`: <https://kafka.apache.org/40/javadoc/org/apache/kafka/clients/producer/ProducerRecord.html> and <https://kafka.apache.org/40/javadoc/org/apache/kafka/clients/producer/RecordMetadata.html> — keys, partitions, and send result metadata.
- Apache Kafka design: <https://kafka.apache.org/documentation/#design> — partitions, ordering, consumers, and logs.

Exact mapping outcomes depend on serialized key bytes, the partitioner, and the current partition count. Use the broker/client output from your lab as evidence; do not copy the illustrative numbers from this guide as actual results.
