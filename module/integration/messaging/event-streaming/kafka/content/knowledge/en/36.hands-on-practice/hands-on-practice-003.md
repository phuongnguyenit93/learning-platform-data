# Scaling Consumers and Observing Partition Assignment

In Kafka, a consumer group can consist of multiple consumer instances reading the same topic. Kafka distributes partitions among members in the group; when the number of instances changes, the group performs a rebalance to establish a new assignment. This hands-on lab guides you through running multiple consumers sharing a `group.id`, scaling the number of instances up and down, observing which partitions are assigned to each instance, and understanding the parallelism limit determined by the partition count.

## 1. Objectives and Lab Model

After completing this lab, you will be able to:

- Create a multi-partition topic and run multiple consumer instances belonging to the same group.
- Observe `onPartitionsRevoked()` and `onPartitionsAssigned()` when the group rebalances.
- Explain the relationship between partition count, active consumers, and unassigned consumers.
- Distinguish between scaling process counts and increasing `concurrency` on a Spring Kafka listener.
- Inspect assignments, committed offsets, and lag using Kafka CLI.

The model uses a topic with six partitions and a single consumer group. Each process running the observer program acts as an independent consumer instance. All instances in the same test run must share the same `group.id` while using distinct `client.id` values to distinguish them in logs.

```mermaid
flowchart TB
    T[Topic: consumer-scale-lab\n6 partitions] --> G[Consumer group: scale-lab-v1]
    G --> C1[Consumer observer-1]
    G --> C2[Consumer observer-2]
    G --> C3[Consumer observer-3]
    C1 --> P0[Partition 0]
    C1 --> P1[Partition 1]
    C2 --> P2[Partition 2]
    C2 --> P3[Partition 3]
    C3 --> P4[Partition 4]
    C3 --> P5[Partition 5]
```

The diagram illustrates a balanced assignment with three consumers and six partitions. The specific partitions assigned to each member depend on the partition assignor and group state at rebalance time; do not rely on the diagram to assume specific partition IDs for each process.

## 2. Prepare a Topic with Six Partitions

Start the Kafka broker in your lab environment. For a local single-broker cluster, set the replication factor to `1`; in a multi-broker cluster, choose a replication factor matching your cluster configuration and policy.

Create the topic:

```bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic consumer-scale-lab \
  --partitions 6 \
  --replication-factor 1
```

On Windows, scripts are typically located in `bin\windows` with a `.bat` extension:

```powershell
bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --if-not-exists --topic consumer-scale-lab --partitions 6 --replication-factor 1
```

Confirm the topic has exactly six partitions:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic consumer-scale-lab
```

The output should contain lines from `Partition: 0` to `Partition: 5`. Assignments can be created even when the topic has no records, because a consumer group distributes partitions based on topic metadata.

You can open another terminal to send test data:

```bash
bin/kafka-console-producer.sh \
  --bootstrap-server localhost:9092 \
  --topic consumer-scale-lab
```

Enter several lines such as `order-001`, `order-002`, `order-003` and press Enter. Send enough data so the consumers have records to read and you can observe processing logs. Partition distribution across consumers can still be observed even when the topic is empty.

## 3. Create an Assignment Observer Consumer

Add a `kafka-clients` dependency compatible with the Kafka client version your project uses. The example below is a standalone Java program. It accepts four arguments in order: bootstrap servers, topic, group ID, and client ID. Each execution of the program creates one consumer instance.

```java
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRebalanceListener;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Collectors;

public class PartitionAssignmentObserver {

    public static void main(String[] args) {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                    "Usage: <bootstrap-servers> <topic> <group-id> <client-id>");
        }

        String bootstrapServers = args[0];
        String topic = args[1];
        String groupId = args[2];
        String clientId = args[3];

        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        properties.put(ConsumerConfig.CLIENT_ID_CONFIG, clientId);
        properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(properties);
        AtomicBoolean shuttingDown = new AtomicBoolean(false);

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            shuttingDown.set(true);
            consumer.wakeup();
        }, "shutdown-" + clientId));

        try {
            consumer.subscribe(Collections.singletonList(topic),
                    new ConsumerRebalanceListener() {
                        @Override
                        public void onPartitionsRevoked(
                                Collection<TopicPartition> partitions) {
                            System.out.printf("[%s] REVOKED: %s%n",
                                    clientId, formatPartitions(partitions));
                        }

                        @Override
                        public void onPartitionsAssigned(
                                Collection<TopicPartition> partitions) {
                            System.out.printf("[%s] ASSIGNED: %s%n",
                                    clientId, formatPartitions(partitions));
                        }
                    });

            while (true) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(500));

                for (ConsumerRecord<String, String> record : records) {
                    System.out.printf(
                            "[%s] topic=%s partition=%d offset=%d key=%s value=%s%n",
                            clientId,
                            record.topic(),
                            record.partition(),
                            record.offset(),
                            record.key(),
                            record.value());
                }

                // Commit only after finishing processing the polled batch.
                if (!records.isEmpty()) {
                    consumer.commitSync();
                }
            }
        } catch (WakeupException e) {
            if (!shuttingDown.get()) {
                throw e;
            }
        } finally {
            consumer.close();
            System.out.printf("[%s] Consumer closed.%n", clientId);
        }
    }

    private static String formatPartitions(Collection<TopicPartition> partitions) {
        return partitions.stream()
                .sorted(Comparator.comparing(TopicPartition::topic)
                        .thenComparingInt(TopicPartition::partition))
                .map(partition -> partition.topic() + "-" + partition.partition())
                .collect(Collectors.joining(", "));
    }
}
```

Key points in the program:

- `subscribe()` registers the topic so Kafka manages consumer group membership and assignment. `assign()` is manual partition assignment and is not used in this lab.
- `onPartitionsRevoked()` is called when the consumer is about to give up partitions during a rebalance. `onPartitionsAssigned()` reports the partitions assigned afterward.
- `client.id` identifies the process in logs and metrics; `group.id` is what determines whether consumers join the same group.
- `enable.auto.commit=false` and `commitSync()` after batch processing make the commit point explicit in this example. In real applications, idempotent handling is needed because a rebalance or failure between processing and committing can still cause records to be re-read.
- The shutdown hook calls `wakeup()` to interrupt `poll()` and allow a controlled consumer close. Only the thread owning the consumer should invoke regular consumer operations; `wakeup()` is the exception designed to wake the consumer from another thread.

If running on a cluster with TLS/SASL, add security configurations and credentials via secrets or environment variables. Do not put passwords in source code or command lines saved in shell history.

## 4. Run One, Two, and Then Three Consumers

Package the program into a runnable JAR such as `partition-observer.jar`. Run each command below in a separate terminal. Use the same topic and group ID, while setting different client IDs.

**Test A — one consumer:**

```bash
java -jar partition-observer.jar localhost:9092 consumer-scale-lab scale-lab-v1 observer-1
```

Wait for the `ASSIGNED` line. With one consumer in the group and a six-partition topic, that consumer receives all six partitions.

**Test B — add a second consumer:**

Open a second terminal and run:

```bash
java -jar partition-observer.jar localhost:9092 consumer-scale-lab scale-lab-v1 observer-2
```

Watch both terminals. The group rebalances: the old assignment is revoked and a new assignment is published. With a six-partition topic and two consumers, common assignors distribute evenly, typically three partitions per consumer. Do not assume which consumer will receive which partition IDs.

**Test C — add a third consumer:**

```bash
java -jar partition-observer.jar localhost:9092 consumer-scale-lab scale-lab-v1 observer-3
```

After the rebalance, three consumers can divide the six partitions into two partitions each. Record the `ASSIGNED` list from each terminal.

**Test D — scale up to seven consumers:**

Open four more terminals with client IDs `observer-4` through `observer-7`, keeping group ID `scale-lab-v1`. Because there are only six partitions, at most six consumers can be assigned partitions at one time; at least one consumer will have no partitions to read. An unassigned consumer can remain a member of the group and wait for the next rebalance.

## 5. Scale Down Consumers and Observe Rebalance

Reduce the consumer count by pressing `Ctrl+C` in one terminal. The program closes the consumer gracefully; the partitions previously assigned to the departing member are redistributed among the remaining members.

Repeat at different scales and record the results in the table:

| Partitions | Consumers in group | Consumers that can receive partitions | Expected observation |
| ---: | ---: | ---: | --- |
| 6 | 1 | 1 | One consumer receives all six partitions |
| 6 | 2 | Up to 2 | Partitions are split between two members |
| 6 | 3 | Up to 3 | Can split two partitions per member |
| 6 | 6 | Up to 6 | Each member can receive one partition |
| 6 | 7 | Up to 6 | At least one member receives no partitions |

The assigned partitions must sum to six. Specific assignments depend on the assignor, the topics subscribed by the group, timing of member joins/leaves, and cluster metadata. When a process terminates abruptly, the broker may have to wait for heartbeat or session timeouts before removing the member; therefore, rebalance duration can be longer than a controlled consumer close.

## 6. Inspect the Group Using Kafka CLI

While the consumers are running, open another terminal and describe the group:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group scale-lab-v1
```

The command reports topic, partition, committed offset, log end offset, lag, and consumer ID recorded by the broker for the current assignment. Depending on the Kafka version and group state, some columns may show `-` when no offset has been committed or a member has no assignment.

You can inspect the group state:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group scale-lab-v1 \
  --state
```

Compare the CLI output with the `ASSIGNED` logs in each terminal. When the group has seven members for a six-partition topic, one member may appear without an assigned partition. Use `--members --verbose` if your Kafka version supports it to view detailed member and assignment info.

On Windows, use `bin\windows\kafka-consumer-groups.bat` instead of the `.sh` script.

## 7. Experiment with Changing the Partition Assignor

The partition assignor determines how partitions are divided among consumer members. Common assignors include:

| Assignor | Characteristics |
| --- | --- |
| `RangeAssignor` | Assigns consecutive partitions per topic to consumers; across multiple topics, overall distribution can be skewed among members |
| `RoundRobinAssignor` | Distributes partitions across subscribed topics one by one in turn among eligible members |
| `StickyAssignor` | Attempts to preserve existing assignments where possible, minimizing partition movement between members |
| `CooperativeStickyAssignor` | Maintains sticky assignment stability while supporting cooperative rebalancing, revoking partitions incrementally |

To compare, configure `partition.assignment.strategy` in the program's `Properties`. For example, using `RoundRobinAssignor`:

```java
properties.put(
        ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
        "org.apache.kafka.clients.consumer.RoundRobinAssignor");
```

All consumers in the same group must have compatible assignor configurations. When switching strategies for an experiment, stop all members, update the configuration across all instances, and restart them with the unified configuration. Do not arbitrarily change the assignor on a single running member, as mismatched configurations can cause group transitions to fail or behave unexpectedly. Availability of cooperative assignors depends on the Kafka client and broker versions.

With a single topic of six partitions, `RangeAssignor` and `RoundRobinAssignor` may produce similar count distributions. To see the difference more clearly, create a second topic with a different partition count, subscribe the same group to both topics, and compare per-topic assignments and total partitions per member.

## 8. Connection to Spring Kafka

In a Spring Kafka application, the `concurrency` attribute on `@KafkaListener` controls how many consumer containers/consumer instances are created for that listener within a single application instance. For example:

```yaml
spring:
  kafka:
    consumer:
      group-id: order-projection-v1
      auto-offset-reset: earliest

app:
  kafka:
    consumer:
      concurrency: 2
```

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    @KafkaListener(
            topics = "${app.kafka.topic}",
            groupId = "${spring.kafka.consumer.group-id}",
            concurrency = "${app.kafka.consumer.concurrency:1}")
    public void onMessage(ConsumerRecord<String, String> record) {
        System.out.printf("partition=%d offset=%d value=%s%n",
                record.partition(), record.offset(), record.value());
    }
}
```

You can scale by increasing `concurrency` or by increasing the number of application replicas. If each replica runs two consumers and there are three replicas with the same `group.id`, the group has six consumer instances. With a six-partition topic, up to six instances can receive partitions; adding more instances will not increase the number of partitions processed in parallel. If replicas accidentally use different group IDs, each group receives its own copy of the data stream according to group semantics, leading to behavior different from scaling out a single group.

When using Spring Kafka, inspect the Kafka client assignment logs and configure logging appropriately. If you need callbacks at the container layer, configure a `ConsumerAwareRebalanceListener` on `ConcurrentKafkaListenerContainerFactory`; this callback is useful for logging revokes/assigns and completing any work needed before partitions are handed over.

## 9. Analysis Questions and Common Issues

**Why doesn't increasing consumers from six to eight increase throughput proportionally?** Because the topic only has six partitions. Within a single group, one partition can be assigned to at most one consumer member at a time; the remaining two members have no partitions to process. Increasing parallelism beyond this limit requires evaluating a partition count increase and its impact on key ordering, existing data, broker load, and downstream capacity.

**Why do logs show `REVOKED` followed by `ASSIGNED`?** The group is transitioning assignments. Consumers give up old partitions and receive new assignments after the coordinator completes the corresponding rebalance phase. With a cooperative assignor, revocation can happen incrementally rather than revoking all partitions at once.

**Why aren't two processes sharing partitions?** Verify that they share the same `group.id`, subscribe to the right topic, connect to the same cluster, and are not accidentally using `assign()` or distinct group IDs. Check member state with `kafka-consumer-groups --describe --group ... --members --verbose` if supported by your version.

**Why doesn't a new consumer read from the beginning?** `auto.offset.reset=earliest` only applies when the group has no valid committed offset. If the group has already committed offsets, the consumer resumes from the committed offset. Use a new group ID for an independent run or stop the entire group before performing a controlled offset reset procedure.

**Why aren't partitions reassigned immediately after killing a process?** If a process is killed or loses connectivity, the broker must detect that the member is inactive based on heartbeats and timeouts. Check `session.timeout.ms`, group state, and broker logs before concluding an assignment is stuck.

**Why might records be reprocessed after a rebalance?** If the application processes a record without committing the offset before the partition is revoked, the new consumer may re-read from the older committed offset. Design idempotent handlers, choose an appropriate commit strategy, and avoid processing delays exceeding `max.poll.interval.ms`.

## 10. Checklist and Deliverables

- [ ] Created topic `consumer-scale-lab` with six partitions and verified via `kafka-topics --describe`.
- [ ] Ran one consumer and recorded all six assigned partitions.
- [ ] Scaled to two and three consumers with the same `group.id`; recorded revoke/assign callbacks.
- [ ] Scaled to seven consumers and identified the unassigned member.
- [ ] Scaled down consumers via controlled process shutdown and observed new assignments.
- [ ] Cross-checked each process's logs with `kafka-consumer-groups --describe` output.
- [ ] Tested at least one alternative assignor configured uniformly across the group.
- [ ] Tested Spring Kafka `concurrency` configuration and explained total consumer instance count.
- [ ] Recorded partition count, member count, assignment, rebalance duration, and lag for each trial.

Your lab report should include a results table for 1, 2, 3, 6, and 7 consumers; screenshots or logs of `ASSIGNED`/`REVOKED`; CLI outputs; and an explanation of parallelism limits. Once finished, stop all consumers, verify the group has no active members, and delete the test topic if the environment no longer needs it.
