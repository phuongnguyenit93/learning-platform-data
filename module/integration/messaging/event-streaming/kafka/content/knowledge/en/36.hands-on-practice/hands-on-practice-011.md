## Lab Objectives

This lab simulates an order-processing system running across two independent Kafka clusters: **primary** receiving live events and **backup** receiving replicas via MirrorMaker 2. You will deliberately build up a backlog, measure consumer lag, scale consumers within the same group to shorten drain time, and then rehearse failing over consumers and producers to the backup cluster.

After completing this lab, you will be able to:

- Generate load and observe backlog via **CURRENT-OFFSET**, **LOG-END-OFFSET**, and **LAG**.
- Estimate backlog drain time and identify parallelism limits imposed by partition count.
- Scale out a consumer group by adding more instances.
- Replicate topics and consumer group checkpoints between two clusters using MirrorMaker 2.
- Switch applications to the backup cluster, verify translated offsets, and evaluate risks of event loss or duplicate processing.

## 1. Architecture and Prerequisites

Prepare two independent Kafka clusters, both running KRaft and reachable from your lab machine:

| Component | Primary | Backup |
|---|---|---|
| Bootstrap server | **localhost:9092** | **localhost:9094** |
| Role | Receives and processes initial events | Receives replicas, ready to take over |
| Source/target topic | **orders.events** | **primary.orders.events** |
| Consumer group | **orders-lab-group** | Same group ID once offsets are synced |

The lab assumes both clusters are running, each with at least one broker, with TLS/SASL disabled and accessible via Kafka CLI. Use a Kafka distribution that includes Kafka Connect and MirrorMaker 2. Examples set replication factor to 1 to run on single-broker clusters; production environments require replication factors and **min.insync.replicas** suited to broker counts and durability targets.

You need a JDK compatible with your Kafka client version; the Java code here uses APIs available since Java 11. The commands below use Linux/macOS script names. On Windows, use the corresponding **.bat** files in **bin/windows**, such as **kafka-topics.bat**, **kafka-consumer-groups.bat**, and **connect-mirror-maker.bat**.

## 2. Create the Topic on Primary

Create a topic with 6 partitions so you can observe scaling parallel consumers up to the topic limit:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic orders.events \
  --partitions 6 \
  --replication-factor 1
~~~

Confirm the topic and partitions:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders.events
~~~

Record the partition count and leader. Do not delete topics containing data unless ownership is clear; choose a different lab topic name if the name is already in use.

Run the lab once on fresh topic and group IDs. When re-running, create distinct topic/group names and update both the Java code and MirrorMaker 2 filters accordingly; or reset offsets only after confirming it is a lab group and understanding the scope of records that will be re-read.

## 3. Configure MirrorMaker 2

Create **mm2-lab.properties** in Kafka's config directory:

~~~properties
clusters = primary, backup

primary.bootstrap.servers = localhost:9092
backup.bootstrap.servers = localhost:9094

primary->backup.enabled = true
primary->backup.topics = orders\\.events
primary->backup.groups = orders-lab-group

primary->backup.emit.heartbeats.enabled = true
primary->backup.emit.checkpoints.enabled = true
primary->backup.sync.group.offsets.enabled = true

replication.factor = 1
offset-syncs.topic.replication.factor = 1
heartbeats.topic.replication.factor = 1
checkpoints.topic.replication.factor = 1
~~~

These settings establish unidirectional replication from primary to backup. The topic filter restricts replication to **orders.events**; the group filter restricts checkpointing and offset syncing to **orders-lab-group**. Under the default replication policy, the target topic carries the source cluster alias prefix: **primary.orders.events**.

Start MirrorMaker 2 in a dedicated terminal and keep it running:

~~~bash
bin/connect-mirror-maker.sh config/mm2-lab.properties
~~~

On Windows, run **bin\windows\connect-mirror-maker.bat config\mm2-lab.properties**. Run the command from the root directory of your Kafka distribution.

Verify the topic on backup:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9094 \
  --list

bin/kafka-topics.sh \
  --bootstrap-server localhost:9094 \
  --describe \
  --topic primary.orders.events
~~~

Wait for MirrorMaker 2 to create the target topic with all 6 partitions before proceeding. If the topic does not appear, inspect connector/task status and MirrorMaker 2 process logs; check bootstrap servers, topic creation/write permissions, topic filters, and replication factor.

MirrorMaker 2 replicates asynchronously. Records just written to primary may not appear immediately on backup. Consumer group checkpoints are also emitted and synced periodically; do not treat the existence of the target topic as proof that offsets are ready for failover.

## 4. Generate Load to Build a Backlog

Create the **BacklogProducer** class in a Java project with the Kafka client dependency:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public class BacklogProducer {

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                    "Use: bootstrapServers topic runId recordCount");
        }

        String bootstrapServers = args[0];
        String topic = args[1];
        String runId = args[2];
        int recordCount = Integer.parseInt(args[3]);

        Properties properties = new Properties();
        properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        properties.put(
                ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        properties.put(
                ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        properties.put(ProducerConfig.ACKS_CONFIG, "all");
        properties.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

        try (KafkaProducer<String, String> producer =
                     new KafkaProducer<>(properties)) {

            for (int i = 0; i < recordCount; i++) {
                String key = "customer-" + (i % 100);
                String value = "eventId=" + runId + "-" + i
                        + ";sequence=" + i;

                producer.send(new ProducerRecord<>(topic, key, value)).get();
            }

            producer.flush();
        }

        System.out.printf(
                "Sent %d records to %s on %s%n",
                recordCount,
                topic,
                bootstrapServers);
    }
}
~~~

Run the producer against primary to send 10,000 records:

~~~text
BacklogProducer localhost:9092 orders.events primary 10000
~~~

Keys **customer-0** through **customer-99** ensure events for the same customer route to the same partition under the default partitioner. Unique **eventId** values help identify records during cross-checking and replay. Because the producer waits for acknowledgement on each send, load generation rate is moderate; increase **recordCount** if the backlog is not pronounced enough.

## 5. Run a Slow Consumer to Create Backlog

Create the **SlowOrderConsumer** class. The consumer processes each record with a simulated delay, disables auto commit, and commits offsets after each processed batch:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

public class SlowOrderConsumer {

    public static void main(String[] args) throws Exception {
        if (args.length != 6) {
            throw new IllegalArgumentException(
                    "Use: bootstrapServers topic groupId clientId delayMs offsetReset");
        }

        String bootstrapServers = args[0];
        String topic = args[1];
        String groupId = args[2];
        String clientId = args[3];
        long delayMs = Long.parseLong(args[4]);
        String offsetReset = args[5];

        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        properties.put(ConsumerConfig.CLIENT_ID_CONFIG, clientId);
        properties.put(
                ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(
                ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, offsetReset);
        properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 10);

        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(properties);
        AtomicBoolean stopping = new AtomicBoolean(false);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            stopping.set(true);
            consumer.wakeup();
        }));

        long processed = 0;
        consumer.subscribe(List.of(topic));

        try {
            while (!stopping.get()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(500));

                for (ConsumerRecord<String, String> record : records) {
                    // Replace with actual business processing in the application.
                    if (delayMs > 0) {
                        Thread.sleep(delayMs);
                    }
                    processed++;
                }

                if (!records.isEmpty()) {
                    consumer.commitSync();
                    System.out.printf(
                            "client=%s batch=%d processed=%d%n",
                            clientId,
                            records.count(),
                            processed);
                }
            }
        } catch (WakeupException exception) {
            if (!stopping.get()) {
                throw exception;
            }
        } finally {
            consumer.close();
        }
    }
}
~~~

Start one consumer on primary with the group ID used throughout the lab:

~~~text
SlowOrderConsumer localhost:9092 orders.events orders-lab-group primary-1 100 earliest
~~~

Leave the process running in its own terminal. Argument **100** introduces a 100 ms delay per record; **earliest** lets the new group read from the start of the topic. Because the producer already wrote 10,000 records before the consumer started, the new group starts with a backlog to process. To watch backlog continue growing, run another producer with a different **runId** in a separate terminal while the consumer is active.

Open another terminal and inspect lag:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-lab-group
~~~

Read the columns:

- **CURRENT-OFFSET**: committed offset of the consumer group on the partition.
- **LOG-END-OFFSET**: current end position of the partition.
- **LAG**: estimated number of records remaining to process based on offset difference.

Record the lag across all 6 partitions. Run the command repeatedly to observe lag shrinking as the consumer drains the backlog. If you run another producer while the consumer is active, lag grows when input rate exceeds processing throughput and shrinks when the consumer processes faster than writes arrive.

## 6. Scale Out the Consumer Group and Measure Drain Time

Keep consumer **primary-1** running, then open two terminals and start two instances in the same group ID, each with its own **clientId**:

~~~text
SlowOrderConsumer localhost:9092 orders.events orders-lab-group primary-2 100 earliest
SlowOrderConsumer localhost:9092 orders.events orders-lab-group primary-3 100 earliest
~~~

Wait for rebalancing to finish, then re-run **kafka-consumer-groups --describe**. Observe how the 6 partitions are split across 3 consumers. Continue adding the fourth, fifth, and sixth instances:

~~~text
SlowOrderConsumer localhost:9092 orders.events orders-lab-group primary-4 100 earliest
SlowOrderConsumer localhost:9092 orders.events orders-lab-group primary-5 100 earliest
SlowOrderConsumer localhost:9092 orders.events orders-lab-group primary-6 100 earliest
~~~

Each consumer in the same group receives distinct partitions at any moment. With 6 partitions, at most 6 consumers can be assigned partitions for this topic. Adding a seventh consumer creates no extra parallel reading capacity for the topic; the extra instance remains unassigned.

Measure in phases: record lag with only the first consumer; record again once two new consumers join and rebalance completes; finally record with all six consumers. Record lag at the start of each phase and after 30 seconds, then track the time for backlog to drop near 0. You can use a table:

| Consumers | Total lag at measurement start | Lag after 30 seconds | Estimated drain time |
|---:|---:|---:|---:|
| 1 | record result | record result | record result |
| 3 | record result | record result | record result |
| 6 | record result | record result | record result |

Estimate drain time using:

~~~text
drain time ≈ backlog / (processing throughput - input throughput)
~~~

This formula only applies when processing throughput exceeds input throughput. If consumers cannot process faster than the producer continues writing, backlog will not shrink. Actual throughput also depends on record size, business logic, I/O, batching, rebalances, brokers, and external dependencies; never assume doubling consumers will always double throughput.

Once measurements are complete, stop the instances with Ctrl+C and wait for the group to stabilize. Since consumers commit offsets per batch, stop after observing the most recent batch commit.

## 7. Verify Data and Checkpoints Reached Backup

Check the topic created by MirrorMaker 2 on backup:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9094 \
  --describe \
  --topic primary.orders.events
~~~

The target topic must have all 6 partitions. Use the console consumer to inspect some replicated records:

~~~bash
bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9094 \
  --topic primary.orders.events \
  --from-beginning \
  --max-messages 10 \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
~~~

Wait for MirrorMaker 2 to emit checkpoints after the consumer group on primary has committed offsets and no active consumers remain. Inspect the group on backup:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9094 \
  --describe \
  --group orders-lab-group
~~~

If the group has no committed offsets or checkpoint data yet, do not switch consumers to backup. Inspect MirrorMaker 2 logs and status, group filters, checkpoint topics, permissions, and the latest commit timestamp on primary. Offsets between the two clusters can differ; never manually copy numeric offset values from primary to backup. MirrorMaker 2 uses offset-sync/checkpoint topics to translate read positions to the target topic.

## 8. Rehearse Failover to Backup

Before switching clusters, agree on a point to stop writes and stop consumers on primary. In a real system, primary must be fenced to prevent both clusters from accepting writes or processing the same business stream simultaneously. This lab only simulates failover on two test clusters; do not stop brokers or alter routing in shared environments.

Execute in order:

1. Stop the producer writing to primary.
2. Stop all **orders-lab-group** consumers on primary and confirm the group has no active members.
3. Wait for MirrorMaker 2 to emit the latest checkpoint; verify group **orders-lab-group** on backup has committed offsets.
4. Stop the MirrorMaker 2 process to halt primary-to-backup replication before backup begins receiving new writes.
5. Start a consumer on backup using the same group ID, the target topic, and **auto.offset.reset=none**:

~~~text
SlowOrderConsumer localhost:9094 primary.orders.events orders-lab-group backup-1 0 none
~~~

Setting **none** causes the consumer to throw an error if a partition has no committed offset. This signals you to stop and investigate offset translation/checkpointing rather than silently re-reading from the beginning. Once offsets are synced, verify the consumer starts near the position last processed on primary and continues reading the remainder.

Send a new batch of events directly to the topic on backup:

~~~text
BacklogProducer localhost:9094 primary.orders.events backup 1000
~~~

Confirm the backup consumer processes events whose IDs start with **backup-**. From this point onward, backup is the active cluster receiving writes in the lab scenario.

MirrorMaker 2 replication and offset syncing are asynchronous. A tail window of recent data may remain unreplicated or checkpoints may lag behind at the moment primary fails. This is the RPO to measure and accept in DR design. When offsets are unavailable, follow a controlled replay process based on checkpoints and event IDs; never manually set target offsets to source offset numbers.

## 9. Controlling Duplicates and Failback

Failover can cause some events to be reprocessed, especially when records were processed on primary before the final offsets synced to backup. Business consumers should be idempotent. A common pattern is storing **eventId** alongside processing outcomes in a database with a unique constraint so redelivering the same event ID never causes a second side effect.

In the lab, compare the **eventId** of the last records processed on primary against the first records read by the consumer on backup. Record:

- Last committed event on primary.
- Group checkpoint/offset observed on backup.
- First event processed after failover.
- Whether any events were duplicated or missed.

Never immediately enable reverse MirrorMaker 2 replication from backup back to primary right after failover. Failback requires its own plan: establish which cluster has write authority, block writes on the old cluster, choose unidirectional sync direction, handle remote topics and offset translation, reconcile event IDs, and only then switch producers/consumers. Enabling bidirectional sync without controls can duplicate data or create replication loops.

## 10. Results and Completion Criteria

Record experimental results:

| Metric | Result to record |
|---|---|
| Source topic partition count | 6 |
| Total records generated | 10,000 or chosen count |
| Peak observed lag | Measurement from consumer group |
| Consumer counts measured | 1, 3, and 6 |
| Drain time at each level | Actual measured duration |
| Mirrored topic on backup | **primary.orders.events**, 6 partitions |
| Group offset on backup | Present/absent and inspected position |
| Last event on primary and first event on backup | Actual Event IDs |
| Observed duplicate or missing events | Comparison findings |

The lab meets requirements when you can generate measurable backlog, demonstrate lag changing as consumers scale, verify topics and checkpoints are replicated, fail consumers over to backup using translated offsets, and explain RPO bounds along with duplicate risks.

## 11. Operational Analysis Questions

1. When is a backlog considered an incident? Would you alert on total lag, age of the oldest record, or estimated drain time?
2. Why does adding consumers beyond the partition count not increase throughput for a single topic?
3. If input rate persistently exceeds processing throughput, should you change consumers, partitions, batching, business logic, or broker capacity?
4. Why can primary numeric offsets not be used verbatim on the mirrored topic in backup?
5. How are system RPO and RTO impacted by replication lag, checkpoint interval, failure detection time, and routing switchover time?
6. How should event IDs be stored and idempotency designed to withstand post-failover replay?
7. What preconditions are required in a failback procedure to prevent split-brain and replication loops?

## 12. Production Deployment Lessons

Backlogs must be monitored via lag, record age, and rate of change together; watching a single aggregate lag number can hide an individual stalled partition. Useful consumer count is bounded by partition count and per-instance processing capacity. Scale based on measured throughput and business-acceptable drain times.

MirrorMaker 2 provides cross-cluster replication and offset checkpointing, but it does not turn two clusters into a single synchronously consistent cluster. Monitor replication lag, checkpoint freshness, connector/task health, and backup storage capacity. DR designs must clearly define RPO, RTO, write authority at all times, primary fencing procedures, offset translation, duplicate handling, and failback runbooks.
