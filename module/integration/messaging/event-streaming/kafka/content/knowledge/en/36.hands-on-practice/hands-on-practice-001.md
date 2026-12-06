# Order Stream with Keyed Java Producer and Consumer

In this hands-on lab, you will build a small order event stream using Kafka and Java. The producer emits `OrderEvent` events with `orderId` as the Kafka key; the consumer reads the topic, validates sequence order per order, and commits the offset after processing each batch. The goal is to observe directly how keys determine partitions, how Kafka preserves ordering within a partition, and how a consumer group distributes work.

You will run a single-broker KRaft Kafka instance locally, create a multi-partition topic, write a Java producer/consumer using the Kafka client API, verify via CLI, and make a few changes to observe ordering behavior.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Start a local Kafka broker running in KRaft mode.
- Create the `orders.events` topic with multiple partitions.
- Write a Java producer that serializes events and sends them with `orderId` as the key.
- Write a Java consumer that subscribes to the topic using a `group.id`.
- Observe events with the same `orderId` being written to the same partition.
- Validate sequences to detect duplicate, missing, or out-of-order events within the demo scope.
- Understand why Kafka only guarantees ordering within a single partition and why a consumer must process records sequentially per partition.
- Commit offsets after batch processing and understand the redelivery window when the application fails.

Overall flow:

```mermaid
flowchart LR
    A[Order Producer] -->|key = orderId| B[(orders.events)]
    B --> P0[Partition 0]
    B --> P1[Partition 1]
    B --> P2[Partition 2]
    P0 --> C[Order Consumer Group]
    P1 --> C
    P2 --> C
    C --> D[Validate sequence]
    D --> E[Apply order event]
    E --> F[Commit offset]
```

## 2. Environment Setup

Prerequisites:

- JDK 17 or higher.
- Maven 3.8+.
- Docker Desktop or Docker Engine with Docker Compose.
- A terminal capable of running `docker`, `mvn`, and Java.

The multi-line commands below use Bash/WSL/Git Bash syntax. If you are using Windows PowerShell, you can join each command onto a single line or replace the `\` line continuation with the PowerShell backtick.

Verify:

```bash
java -version
mvn -version
docker version
docker compose version
```

In this lab, the Kafka broker and the Java app run on the same machine and connect via `localhost:9092`. A single-broker configuration is only suitable for learning and testing producer/consumer logic; it cannot verify a replication factor greater than 1, ISR failover, or production durability.

## 3. Start KRaft Kafka with Docker Compose

Create the lab directory:

```text
kafka-order-lab/
├── compose.yaml
└── order-stream/
    ├── pom.xml
    └── src/main/java/vn/example/kafka/
        ├── OrderEvent.java
        ├── OrderProducer.java
        └── OrderConsumer.java
```

Create the `compose.yaml` file in the root directory:

```yaml
services:
  kafka:
    image: apache/kafka:3.9.1
    container_name: kafka-order-lab
    hostname: kafka
    ports:
      - "9092:9092"
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: PLAINTEXT://:9092,CONTROLLER://:9093
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://localhost:9092
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@localhost:9093
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: 1
      KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0
      KAFKA_AUTO_CREATE_TOPICS_ENABLE: "false"
```

Start the broker:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 kafka
```

Wait for the broker to finish starting up, then open another terminal. Verify that the broker responds:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-broker-api-versions.sh \
  --bootstrap-server localhost:9092
```

If Docker has not downloaded the image yet, the first run will take time to download. If port 9092 is already in use by another application, change both the port mapping and `KAFKA_ADVERTISED_LISTENERS` consistently, then update `bootstrap.servers` in the Java app.

## 4. Create a Topic with Three Partitions

Create the topic explicitly instead of relying on auto topic creation:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic orders.events \
  --partitions 3 \
  --replication-factor 1 \
  --config cleanup.policy=delete \
  --config retention.ms=86400000
```

Verify:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe --topic orders.events
```

You will see three partitions, each having one replica (which is also the leader) because the local broker has only one node. With a single broker, `replication-factor` must be 1.

Three partitions allow multiple orders to be processed in parallel. The producer uses `orderId` as the key; under the default partitioner, the same key is deterministically mapped to the same partition as long as the partition count does not change.

## 5. Create the Maven Project

In the `order-stream` directory, create `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>order-stream</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <kafka.version>3.9.1</kafka.version>
        <jackson.version>2.18.2</jackson.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.kafka</groupId>
            <artifactId>kafka-clients</artifactId>
            <version>${kafka.version}</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>1.7.36</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The Kafka client uses the same 3.9.1 line as the broker in the lab to minimize version differences. The application only needs the Kafka client API; there is no need to add the Kafka broker to the Maven project.

## 6. Create the `OrderEvent` Model

Create `src/main/java/vn/example/kafka/OrderEvent.java`:

```java
package vn.example.kafka;

public record OrderEvent(
        String eventId,
        String orderId,
        String status,
        int sequence,
        String occurredAt
) {}
```

Field meanings:

| Field | Meaning |
|---|---|
| `eventId` | Unique event ID for tracing and duplicate detection |
| `orderId` | Business key; also used as the Kafka record key |
| `status` | Order status such as `CREATED`, `PAID`, `SHIPPED` |
| `sequence` | Incrementing sequence number within an order |
| `occurredAt` | Timestamp when the application created the event |

`sequence` helps the consumer detect out-of-order events. Kafka offsets only increase within a partition; they do not replace the business sequence across events of an order.

## 7. Write a Java Producer Using `orderId` as the Key

Create `src/main/java/vn/example/kafka/OrderProducer.java`:

```java
package vn.example.kafka;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

import java.time.Instant;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class OrderProducer {
    private static final String TOPIC = "orders.events";

    public static void main(String[] args) throws Exception {
        String bootstrapServers = args.length > 0 ? args[0] : "localhost:9092";
        String runId = UUID.randomUUID().toString();
        String orderA = "ORD-1001-" + runId.substring(0, 8);
        String orderB = "ORD-2002-" + runId.substring(0, 8);
        ObjectMapper mapper = new ObjectMapper();

        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ProducerConfig.CLIENT_ID_CONFIG, "order-producer-" + runId);
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
        props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);

        List<OrderEvent> events = List.of(
                event(runId, orderA, "CREATED", 1),
                event(runId, orderB, "CREATED", 1),
                event(runId, orderA, "PAID", 2),
                event(runId, orderB, "PAID", 2),
                event(runId, orderA, "SHIPPED", 3),
                event(runId, orderB, "SHIPPED", 3)
        );

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
            for (OrderEvent event : events) {
                String value = mapper.writeValueAsString(event);
                ProducerRecord<String, String> record =
                        new ProducerRecord<>(TOPIC, event.orderId(), value);

                RecordMetadata metadata = producer.send(record)
                        .get(10, TimeUnit.SECONDS);

                System.out.printf(
                        "sent eventId=%s key=%s partition=%d offset=%d%n",
                        event.eventId(), event.orderId(),
                        metadata.partition(), metadata.offset());
            }
            producer.flush();
        }
    }

    private static OrderEvent event(
            String runId, String orderId, String status, int sequence) {
        String eventId = runId + ":" + orderId + ":" + sequence;
        return new OrderEvent(
                eventId, orderId, status, sequence, Instant.now().toString());
    }
}
```

The key detail is the `ProducerRecord<>(TOPIC, event.orderId(), value)` constructor: the second parameter is the key. The producer sends sequentially from a single thread and waits for acknowledgement of each event, making the send order for the same order easy to observe. Waiting for each record individually fits this lab; production systems typically send asynchronously with bounded in-flight requests to increase throughput.

`enable.idempotence=true` helps the producer avoid duplicates caused by protocol retries within the same producer session. It does not prevent the application from intentionally resending the same event as a new send after a restart; `eventId` is still required for deduplication in the consumer/database if the business logic demands it.

## 8. Write a Java Consumer for Sequential Processing and Offset Commits

Create `src/main/java/vn/example/kafka/OrderConsumer.java`:

```java
package vn.example.kafka;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Properties;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OrderConsumer {
    private static final String TOPIC = "orders.events";

    public static void main(String[] args) throws Exception {
        String bootstrapServers = args.length > 0 ? args[0] : "localhost:9092";
        String groupId = args.length > 1 ? args[1] : "orders-projection-demo";

        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        props.put(ConsumerConfig.CLIENT_ID_CONFIG,
                groupId + "-" + UUID.randomUUID());
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 100);

        AtomicBoolean running = new AtomicBoolean(true);
        ObjectMapper mapper = new ObjectMapper();
        Map<String, Integer> lastSequenceByOrder = new HashMap<>();
        Set<String> seenEventIds = new HashSet<>();

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
            consumer.subscribe(java.util.List.of(TOPIC));

            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                running.set(false);
                consumer.wakeup();
            }));

            try {
                while (running.get()) {
                    ConsumerRecords<String, String> records =
                            consumer.poll(Duration.ofMillis(500));

                    for (ConsumerRecord<String, String> record : records) {
                        OrderEvent event = mapper.readValue(
                                record.value(), OrderEvent.class);

                        if (!event.orderId().equals(record.key())) {
                            throw new IllegalStateException(
                                    "Kafka key does not match orderId: " + record.offset());
                        }

                        if (!seenEventIds.add(event.eventId())) {
                            System.err.println("DUPLICATE eventId=" + event.eventId());
                        }

                        Integer previous = lastSequenceByOrder.get(event.orderId());
                        if (previous != null && event.sequence() <= previous) {
                            System.err.printf(
                                    "ORDER VIOLATION orderId=%s previous=%d current=%d%n",
                                    event.orderId(), previous, event.sequence());
                        } else {
                            if (previous != null && event.sequence() > previous + 1) {
                                System.err.printf(
                                        "SEQUENCE GAP orderId=%s previous=%d current=%d%n",
                                        event.orderId(), previous, event.sequence());
                            }
                            lastSequenceByOrder.put(event.orderId(), event.sequence());
                        }

                        System.out.printf(
                                "processed key=%s partition=%d offset=%d sequence=%d status=%s eventId=%s%n",
                                record.key(), record.partition(), record.offset(),
                                event.sequence(), event.status(), event.eventId());
                    }

                    // Commit only after every record in this poll batch was processed.
                    if (!records.isEmpty()) {
                        consumer.commitSync();
                    }
                }
            } catch (WakeupException exception) {
                if (running.get()) {
                    throw exception;
                }
            }
        }
    }
}
```

The consumer processes records sequentially inside the poll loop. Because events with the same key reside in the same partition, they are read in offset order. The consumer commits offsets after processing the entire batch; if processing fails mid-batch, `commitSync()` is not called and the uncommitted records may be read again.

The two structures `seenEventIds` and `lastSequenceByOrder` are stored in memory for demonstration only. When the process restarts, they lose their state. Production systems must persist applied event IDs/sequences durably, such as via a unique constraint/inbox table or version check in the database. A Kafka offset commit and a database transaction do not automatically form a distributed transaction.

## 9. Build the Application

From the `order-stream` directory:

```bash
mvn -q clean package
```

If the build succeeds, Maven creates the `target` directory. If dependency download fails, check Maven Central/proxy settings and the JDK being used by Maven.

## 10. Run the Consumer Then the Producer

Open the first terminal in `order-stream` and start the consumer:

```bash
mvn -q exec:java \
  -Dexec.mainClass=vn.example.kafka.OrderConsumer \
  -Dexec.args="localhost:9092 orders-projection-demo"
```

The new consumer group will join and receive partition assignments. Because `auto.offset.reset=earliest`, a group with no committed offsets yet will read from the beginning of the topic.

Open a second terminal and run the producer:

```bash
mvn -q exec:java \
  -Dexec.mainClass=vn.example.kafka.OrderProducer \
  -Dexec.args="localhost:9092"
```

The producer sends six events for two orders. Each order has sequence `1 → 2 → 3`. The producer output shows the partition and offset assigned by the broker; the consumer output shows the key, partition, offset, and sequence processed.

Illustrative example output:

```text
sent eventId=...:ORD-1001:1 key=ORD-1001 partition=1 offset=0
sent eventId=...:ORD-2002:1 key=ORD-2002 partition=2 offset=0
sent eventId=...:ORD-1001:2 key=ORD-1001 partition=1 offset=1
sent eventId=...:ORD-2002:2 key=ORD-2002 partition=2 offset=1
sent eventId=...:ORD-1001:3 key=ORD-1001 partition=1 offset=2
sent eventId=...:ORD-2002:3 key=ORD-2002 partition=2 offset=2
```

Actual partitions and offsets depend on the topic state; the example above is illustrative only. What to observe is that all events for `ORD-1001` share the same partition and have increasing sequences; the same applies to `ORD-2002`.

## 11. Inspect Records Directly Using Kafka CLI

Open another terminal and read the topic from the beginning, printing both key and partition:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic orders.events \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

You will see that the record key is `orderId`. Stop the console consumer with `Ctrl+C` once done observing.

Inspect the consumer group:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group orders-projection-demo
```

Observe `CURRENT-OFFSET`, `LOG-END-OFFSET`, `LAG`, and partition assignment. Once the consumer finishes processing, lag should drop to 0.

## 12. Experiment with Keys and Ordering

### Experiment A — Same Key

Send multiple events with the same `orderId=ORD-1001` and incrementing sequences. Check:

- Do all events go to the same partition?
- Do offsets within the partition increase in the order the producer sent them?
- Does the consumer receive sequence `1, 2, 3`?

This is the ordering guarantee provided by keys: the same key is routed to the same partition, and Kafka preserves append order within that partition.

### Experiment B — Different Keys

Change `orderId` to `ORD-3003`, `ORD-4004` and run the producer. Different keys may land on the same or different partitions. There is no global ordering guarantee across partitions 0, 1, and 2.

### Experiment C — Omit the Key

Temporarily replace:

```java
new ProducerRecord<>(TOPIC, event.orderId(), value)
```

with:

```java
new ProducerRecord<>(TOPIC, value)
```

The record no longer has a key. With the default partitioner, null-key records are distributed according to the producer's sticky/batching mechanism and are no longer guaranteed to route all events of an order to the same partition. Re-run the test and observe the partitions.

### Experiment D — Change Partition Count

Do not reduce the partition count of an existing topic with the alter command; Kafka does not support reducing partition counts in the standard way. You can create a new topic with a different number of partitions to compare key mapping. When increasing the partition count, the default hash mapping of keys may change; old events and new events for the same order may end up in different partitions. Therefore, if long-term strict ordering is required, plan the partition count upfront or have a migration/sequencing strategy in the application.

## 13. Experiment with Consumer Groups and Parallelism

The topic has three partitions. With a traditional consumer group:

- One consumer member can be assigned all three partitions.
- Two members can split the three partitions between the two consumers.
- Three members can receive up to one partition per member.
- A fourth member will typically receive no partitions because the number of members exceeds the number of partitions.

Open another terminal and run a second consumer with the same group ID:

```bash
mvn -q exec:java \
  -Dexec.mainClass=vn.example.kafka.OrderConsumer \
  -Dexec.args="localhost:9092 orders-projection-demo"
```

The two processes in the same group will split the partitions; each record is delivered to only one member in the group at a time. Ordering within each partition is still preserved when the consumer processes sequentially, though output across the two terminals may interleave because they process different partitions.

Run a consumer with a different group ID:

```bash
mvn -q exec:java \
  -Dexec.mainClass=vn.example.kafka.OrderConsumer \
  -Dexec.args="localhost:9092 orders-audit-demo"
```

The new independent group will read the data from the beginning according to `auto.offset.reset=earliest`. The two groups do not share partitions with each other; each group receives its own independent read of the topic.

## 14. Experiment with Offset Commits and Redelivery

The consumer in this lab disables auto commit:

```properties
enable.auto.commit=false
```

and calls `commitSync()` after processing the entire batch. Experiment:

1. Run the consumer and send some events.
2. Stop the consumer gracefully with `Ctrl+C`; inspect the group offset.
3. Restart the consumer with the same group ID; it resumes from the committed offset.
4. Temporarily add a process exit right after printing `processed` but before `commitSync()`.
5. Restart with the same group ID; the records from the uncommitted batch may appear again.

This demonstrates at-least-once semantics: a record may be reprocessed if its side effect completed but the offset was not committed. For real applications, handlers must be idempotent. If the side effect is a database write, you can use the event ID as a unique key or an inbox table to apply it only once.

Do not commit offsets before processing if zero record loss is required. Committing before processing can create at-most-once semantics and lose records if the process crashes after committing.

## 15. Why Keys Alone Do Not Solve Every Ordering Problem

A key only routes records to a partition. It does not automatically serialize all producer threads or guarantee that downstream side effects complete in order.

Limitations to keep in mind:

- Multiple threads or producers sending with the same key can produce an append order that differs from the business order the threads intended.
- If a consumer dispatches records from the same partition to a parallel executor, a later event may finish its side effect before an earlier event.
- A retry topic can cause an older-sequence event to be processed after a newer event.
- Changing the partition count can change the key-to-partition mapping.
- Kafka does not create a total order across multiple partitions.

In this lab, a single producer thread sends sequentially and a single consumer thread processes sequentially to observe the baseline mechanism. In production, if strict per-order ordering is required, serialize events by order ID at the producer, process sequentially per partition or use a keyed sequencer at the consumer, and check sequence/version before updating state.

## 16. Clean Up the Environment After Practice

Stop the consumers with `Ctrl+C`. From the directory containing `compose.yaml`, stop and remove the container:

```bash
docker compose down
```

In the current configuration no volume is declared; `docker compose down` removes the container along with its writable layer containing broker data. If you later add named or anonymous volumes to persist data across recreates, `docker compose down -v` also removes those volumes. Only use `-v` when you want to delete lab volume data.

## 17. Extended Exercises

1. Add a `CANCELLED` status and ensure an order's sequence continues to increase consecutively.
2. Create an additional `orders.audit` topic and write an independent consumer group to record history.
3. Add `event-source` and `trace-id` headers; print those headers in the consumer.
4. Switch the producer from `send().get()` to an async callback while keeping a single send stream per order, and compare throughput/latency.
5. Run two producers sending the same `orderId` concurrently; observe why sequences need to be allocated/serialized at the business layer.
6. Add a simulated database sink and make the handler idempotent by `eventId`.
7. Create a new topic with one partition and compare it with the three-partition topic.
8. Run three consumers in the same group, then start a fourth consumer and observe the assignment.
9. Stop the broker while the producer is sending, observe callbacks/retries, and verify recovery after the broker comes back up.
10. Run the lab on a multi-broker cluster to test replication factor 3 and `min.insync.replicas=2`.

## 18. Completion Checklist

- [ ] Local KRaft Kafka is started and responds to API requests.
- [ ] Topic `orders.events` has three partitions.
- [ ] Java Maven project builds successfully.
- [ ] Producer sends records with key equal to `orderId`.
- [ ] Events for the same order are written to the same partition.
- [ ] Consumer prints key, partition, offset, and sequence.
- [ ] Consumer group lag drops to 0 after processing completes.
- [ ] A second consumer in the same group shares partitions with the first member.
- [ ] A new consumer group independently reads data from the beginning.
- [ ] Tested offset commits and observed redelivery when a batch is uncommitted.
- [ ] Understand that keys guarantee routing/ordering within a partition, not a total order across the entire topic.

Once completed, you have a small but complete Kafka pipeline covering the core building blocks: producer, key, partition, topic, consumer group, offset, and processing order. Keep `orderId` as the key whenever all changes for the same order must flow through the same partition, and use `eventId` and sequence numbers to verify correctness at the business layer.

## References

- [Apache Kafka 3.9 Quickstart](https://kafka.apache.org/39/getting-started/quickstart/)
- [Apache Kafka 3.9 Producer API](https://kafka.apache.org/39/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Apache Kafka 3.9 Consumer API](https://kafka.apache.org/39/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 3.9 Producer Configs](https://kafka.apache.org/39/configuration/producer-configs/)
- [Apache Kafka 3.9 Consumer Configs](https://kafka.apache.org/39/configuration/consumer-configs/)
