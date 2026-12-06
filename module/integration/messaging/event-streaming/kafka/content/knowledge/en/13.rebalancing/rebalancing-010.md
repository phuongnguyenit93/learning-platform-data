# Verifying Ordering and Duplicate Records During Rebalance

Kafka guarantees record ordering within each partition by offset. When a consumer group rebalances, partition ownership transfers from one consumer to another; the new consumer resumes reading from the most recently committed offset. If the old consumer applied business effects without committing offsets before losing the partition, the new consumer may re-read that record. This is a common cause of duplicate processing under at-least-once semantics.

Rebalancing itself does not reorder records in the partition log. Observed out-of-order completion typically stems from the application processing multiple records of the same partition asynchronously, allowing stale tasks to continue running after partition revocation, or committing offsets past unfinished records. Therefore, verification requires simultaneously tracking `eventId`, business sequence, partition, offset, consumer ID, processing timestamps, and committed offsets.

This article builds a Java/Kafka scenario to induce intentional rebalances, log partition lifecycle events, detect duplicates via `eventId`, verify per-key ordering, and analyze the window between business processing and offset commits. The material applies to KAFKA systems using Java/Spring Kafka where consumers must maintain correctness during scale-in/out, restarts, or sudden failures.

## 1. How Rebalancing Affects Partition Ownership

A consumer group divides topic partitions among its consumer members. Within the same group, at any moment, a partition is assigned to at most one member under the active assignment. When members join/leave the group, subscriptions change, or the coordinator detects an inactive member, the group may rebalance to redistribute partitions.

General sequence:

1. The group coordinator detects an assignment change is needed.
2. The old consumer receives a revocation notice for partitions being taken away (revocation scope depends on the assignor).
3. The old consumer should safely finish in-flight work and commit offsets of successfully processed records.
4. The group generates a new assignment and notifies the new consumer of assigned partitions.
5. The new consumer resumes from the group's committed offset; if records were processed without committing offsets, those records may be redelivered.

```mermaid
sequenceDiagram
    participant C1 as Consumer A
    participant K as Kafka / Group coordinator
    participant C2 as Consumer B
    C1->>K: Poll and process partition P0
    Note over C1: Process record offset 120
    K-->>C1: Rebalance, revoke P0
    C1->>K: Commit next offset 121 (if processing finished)
    K-->>C2: Assign P0
    C2->>K: Fetch from committed offset
    K-->>C2: Next record starting at offset 121
```

If the commit step does not happen, Consumer B may re-receive offset 120. This does not mean Kafka wrote two copies of the record in the log; it is a redelivery or re-execution of the same record. Distinguishing a `duplicate record in Kafka log` from `duplicate processing` is essential during investigations.

## 2. At What Scope Is Ordering Guaranteed?

Kafka guarantees read order within a single partition by offset. Each partition is an ordered log. Kafka does not provide global ordering across partitions of the same topic.

| Scope | Guarantee / Limitation |
|---|---|
| Single partition | Records are stored and fetched in offset order |
| Same key with stable partitioner | Routed to the same partition, thus preserving per-key ordering |
| Multiple keys across partitions | No global ordering across partitions |
| Concurrent multi-consumer processing | Task completion order may differ from polled order if the application introduces concurrency |
| Rebalance | Does not reorder log entries, yet can redeliver uncommitted records and overlap old/new tasks if the application fails to stop in-flight work |

For example, a producer sends order state changes with key `orderId=ORD-1001`:

| Sequence | Key | Value | Partition |
|---:|---|---|---:|
| 1 | `ORD-1001` | `CREATED` | 2 |
| 2 | `ORD-1001` | `PAID` | 2 |
| 3 | `ORD-1001` | `PACKED` | 2 |
| 4 | `ORD-1001` | `SHIPPED` | 2 |

If the producer uses the same key and partition mapping does not change, these events are written to the same partition. Consumers can verify order using offsets and sequences. If the producer omits keys or changes keys, events for the same order can land in different partitions and lose cross-partition ordering.

Note on increasing partition counts: with the default partitioner, changing the partition count can route keys to different partitions for subsequent sends. If long-term per-entity ordering across topology changes is required, design an explicit partitioning and migration plan rather than relying implicitly on keys.

## 3. Distinguishing Rebalance Duplicates from Producer Duplicates

An `eventId` appearing multiple times in the Kafka log and an `eventId` being processed multiple times by consumers are two distinct phenomena.

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Same `eventId` at multiple offsets in the log | Application-layer producer resends, non-idempotent retries, or upstream replay | Read log by partition; compare offsets and timestamps of the eventId |
| Same `eventId`, same partition/offset logged as processed multiple times | Consumer re-read after uncommitted offset or duplicate processing logs | Compare consumer logs against committed offsets and revoke/assign timestamps |
| Two consumers record the same event closely together | Old consumer kept processing asynchronously after revocation while new consumer re-read from committed offset | Log consumer ID, generation/assignment, task start/end, and offset commits |
| Events finish as sequence 2 then sequence 1 | Non-sequential parallel processing within the same partition or overlapping old tasks post-rebalance | Compare poll order, processing start/end, and per-key sequences |

Producer idempotence (`enable.idempotence=true`) helps Kafka recognize protocol retries within the same producer session to avoid producer-layer retry duplicates under supported conditions. It does not prevent consumers from reprocessing records when offsets go uncommitted. Consumers still need timely commits and idempotent business processing when Kafka offsets cannot commit atomically with external systems.

## 4. Generating Verification Data with eventId and sequence

Each event should carry three fields:

- `eventId`: unique UUID per event emission, used to detect when the same event is processed multiple times.
- `orderId`: stable key, keeping events of the same order in the same partition.
- `sequence`: monotonically increasing number per `orderId`, used to detect business out-of-order execution.

Event model:

```java
package com.example.kafkalab.event;

import java.time.Instant;

public record OrderLifecycleEvent(
        String eventId,
        String orderId,
        long sequence,
        String status,
        Instant occurredAt
) {
}
```

Producer using `orderId` as the key with idempotence enabled:

```java
import com.example.kafkalab.event.OrderLifecycleEvent;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

import java.time.Instant;
import java.util.Properties;
import java.util.UUID;

Properties properties = new Properties();
properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "localhost:9092");
properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.ACKS_CONFIG, "all");
properties.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");

KafkaProducer<String, String> producer = new KafkaProducer<>(properties);
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

for (long sequence = 1; sequence <= 100; sequence++) {
    OrderLifecycleEvent event = new OrderLifecycleEvent(
            UUID.randomUUID().toString(),
            "ORD-1001",
            sequence,
            "STEP-" + sequence,
            Instant.now());

    String json = mapper.writeValueAsString(event);
    ProducerRecord<String, String> record =
            new ProducerRecord<>("order-lifecycle-lab", event.orderId(), json);

    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            System.err.printf("send failed eventId=%s error=%s%n",
                    event.eventId(), exception.getMessage());
        } else {
            System.out.printf("sent eventId=%s key=%s partition=%d offset=%d%n",
                    event.eventId(), event.orderId(), metadata.partition(), metadata.offset());
        }
    });
}

producer.flush();
producer.close();
```

The snippet requires the corresponding imports from `java.util`, `java.time`, Jackson, and the Kafka Producer API. In real projects, manage producers via try-with-resources or application lifecycle; the example calls `flush()` before closing to wait for queued sends to complete.

When testing multiple orders, maintain a separate sequence counter per `orderId`. Do not use a single global sequence across partitions, as cross-partition global ordering is not guaranteed by Kafka.

## 5. Preparing the Test Topic and Consumer Group

Create a three-partition topic with a replication factor matching your lab broker count:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic order-lifecycle-lab \
  --partitions 3 \
  --replication-factor 1
```

If the cluster has at least three brokers and you need to verify replication alongside rebalances, use a replication factor of three. On a single-broker lab, replication factor one suffices to test consumer groups and ordering, not broker failures.

Consumers share a common group ID, e.g., `order-lifecycle-audit`. Start with one consumer so it receives all three partitions. Then start a second consumer with the same group ID to trigger a rebalance and partition redistribution. Stopping and restarting the second consumer creates additional assignment handovers.

Check assignments and group state:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-lifecycle-audit
```

This command reports members, client IDs, partition assignments, current offsets, log end offsets, and lag. Run it while two consumers are active and after rebalances settle to verify which member owns each partition.

## 6. Java Consumer Recording Revoke, Assign, and Commit

The sample consumer processes records sequentially on the consumer thread, disables auto-commit, and saves the next offset after each successful record. When partitions are revoked, the consumer commits the last successfully processed offset for only those partitions. When partitions have already lost ownership (`onPartitionsLost`), the consumer does not attempt to commit old offsets.

```java
package com.example.kafkalab.consumer;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRebalanceListener;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;
import com.example.kafkalab.event.OrderLifecycleEvent;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.io.IOException;
import java.time.Duration;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class RebalanceAuditConsumer {
    private static final String TOPIC = "order-lifecycle-lab";
    private static final ObjectMapper MAPPER =
            new ObjectMapper().registerModule(new JavaTimeModule());
    private final String consumerId = UUID.randomUUID().toString();
    private final Map<TopicPartition, OffsetAndMetadata> nextOffsets = new HashMap<>();

    public static void main(String[] args) throws Exception {
        new RebalanceAuditConsumer().run();
    }

    public void run() throws IOException {
        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, "order-lifecycle-audit");
        properties.put(ConsumerConfig.CLIENT_ID_CONFIG, "audit-" + consumerId);
        properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "20");
        properties.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, "300000");

        AtomicBoolean running = new AtomicBoolean(true);
        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(properties);
        Thread shutdownHook = new Thread(() -> {
            running.set(false);
            consumer.wakeup();
        }, "consumer-shutdown-" + consumerId);
        Runtime.getRuntime().addShutdownHook(shutdownHook);

        try (consumer) {
            consumer.subscribe(List.of(TOPIC), new ConsumerRebalanceListener() {
                @Override
                public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
                    Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
                    for (TopicPartition partition : partitions) {
                        OffsetAndMetadata next = nextOffsets.get(partition);
                        if (next != null) {
                            offsets.put(partition, next);
                        }
                    }

                    if (!offsets.isEmpty()) {
                        consumer.commitSync(offsets);
                        offsets.keySet().forEach(nextOffsets::remove);
                    }
                    System.out.printf("consumer=%s revoked=%s committed=%s%n",
                            consumerId, partitions, offsets);
                }

                @Override
                public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
                    System.out.printf("consumer=%s assigned=%s%n",
                            consumerId, partitions);
                }

                @Override
                public void onPartitionsLost(Collection<TopicPartition> partitions) {
                    // Ownership is already lost: do not commit offsets for these partitions.
                    partitions.forEach(nextOffsets::remove);
                    System.out.printf("consumer=%s lost=%s%n", consumerId, partitions);
                }
            });

            try {
                while (running.get()) {
                    ConsumerRecords<String, String> records =
                            consumer.poll(Duration.ofMillis(250));

                    for (ConsumerRecord<String, String> record : records) {
                        processSynchronously(record, consumerId);

                        TopicPartition partition = new TopicPartition(
                                record.topic(), record.partition());
                        nextOffsets.put(partition,
                                new OffsetAndMetadata(record.offset() + 1));
                    }

                    if (!nextOffsets.isEmpty()) {
                        consumer.commitSync(new HashMap<>(nextOffsets));
                    }
                }
            } catch (WakeupException exception) {
                if (running.get()) {
                    throw exception;
                }
            }
        } finally {
            try {
                Runtime.getRuntime().removeShutdownHook(shutdownHook);
            } catch (IllegalStateException ignored) {
                // JVM shutdown has already started.
            }
        }
    }

    private static void processSynchronously(
            ConsumerRecord<String, String> record, String consumerId) throws IOException {
        OrderLifecycleEvent event = MAPPER.readValue(
                record.value(), OrderLifecycleEvent.class);
        long startedAt = System.currentTimeMillis();
        System.out.printf(
                "PROCESS_START consumer=%s eventId=%s orderId=%s sequence=%d topic=%s partition=%d offset=%d time=%d%n",
                consumerId, event.eventId(), event.orderId(), event.sequence(),
                record.topic(), record.partition(), record.offset(), startedAt);

        // Replace with a synchronous, idempotent business operation.
        // In the lab, perform the test side effect here, then delay before returning
        // to widen the window before the next poll/offset commit.
        try {
            Thread.sleep(200);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Processing interrupted", exception);
        }

        long completedAt = System.currentTimeMillis();
        System.out.printf(
                "PROCESS_DONE consumer=%s eventId=%s orderId=%s sequence=%d partition=%d offset=%d time=%d%n",
                consumerId, event.eventId(), event.orderId(), event.sequence(),
                record.partition(), record.offset(), completedAt);
    }
}
```

The example assumes synchronous business processing on the consumer thread. `nextOffsets` is updated only after processing succeeds; the committed offset is `record.offset() + 1` because Kafka stores the next position to read. When a partition is revoked, the callback commits offsets only for that partition. With cooperative rebalance, the callback may receive only a subset of revoked partitions, so do not clear state for partitions still retained.

`onPartitionsLost` is invoked in situations where the consumer no longer has guaranteed partition ownership. Once ownership is lost, do not attempt to commit old state. This API is available in modern Kafka client versions; if using an older client, check your version and apply appropriate callbacks.

### 6.1. Recording Rebalances with Spring Kafka

With `@KafkaListener`, you can attach a `ConsumerAwareRebalanceListener` to the listener container to log pre-commit, post-commit, assign, and lost phases. Listener container configuration example:

```java
import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.listener.ConsumerAwareRebalanceListener;
import org.springframework.kafka.listener.ContainerProperties;

import java.util.Collection;

@Configuration
public class RebalanceListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String> auditContainerFactory(
            ConsumerFactory<String, String> consumerFactory) {
        var factory = new ConcurrentKafkaListenerContainerFactory<String, String>();
        factory.setConsumerFactory(consumerFactory);
        factory.getContainerProperties().setAckMode(ContainerProperties.AckMode.RECORD);
        factory.getContainerProperties().setConsumerRebalanceListener(
                new ConsumerAwareRebalanceListener() {
                    @Override
                    public void onPartitionsRevokedBeforeCommit(
                            Consumer<?, ?> consumer,
                            Collection<TopicPartition> partitions) {
                        System.out.println("REVOKED_BEFORE_COMMIT " + partitions);
                    }

                    @Override
                    public void onPartitionsRevokedAfterCommit(
                            Consumer<?, ?> consumer,
                            Collection<TopicPartition> partitions) {
                        System.out.println("REVOKED_AFTER_COMMIT " + partitions);
                    }

                    @Override
                    public void onPartitionsAssigned(
                            Consumer<?, ?> consumer,
                            Collection<TopicPartition> partitions) {
                        System.out.println("ASSIGNED " + partitions);
                    }

                    @Override
                    public void onPartitionsLost(
                            Consumer<?, ?> consumer,
                            Collection<TopicPartition> partitions) {
                        System.out.println("LOST " + partitions);
                    }
                });
        return factory;
    }
}
```

Attaching the factory to the listener:

```java
@KafkaListener(
        topics = "order-lifecycle-lab",
        groupId = "order-lifecycle-audit",
        containerFactory = "auditContainerFactory")
public void onMessage(String payload) {
    // Process synchronously and idempotently by eventId.
}
```

With `AckMode.RECORD`, the container acknowledges the offset after the listener successfully processes each record. `onPartitionsRevokedBeforeCommit` and `onPartitionsRevokedAfterCommit` reveal the pre- and post-commit points when partitions are revoked. You do not need to commit manually inside the callback if the container already manages acknowledgements; configure the ack mode explicitly and verify behavior with your Spring Kafka version. Even with `RECORD`, crashing after a side effect but before committing can still cause replay, so consumers still require idempotency.

In real applications, handle `CommitFailedException` and commit errors inside callbacks according to operational policy. Never continue assuming offsets are committed if the commit failed. The new consumer may re-read unconfirmed records.

## 7. Why Completing Processing Without Committing Creates Duplicates

Suppose consumer A reads record offset 120:

1. Consumer A calls the database and updates the order to `PAID`.
2. The database transaction commits successfully.
3. Before consumer A commits Kafka offset 121, the process is killed or the partition is revoked.
4. Consumer B is assigned the partition and reads from the latest committed offset, 120.
5. Consumer B repeats the `PAID` update for the same event.

Kafka provides at-least-once delivery: uncommitted records can be redelivered. If the database operation is not idempotent—for instance, crediting a balance without checking `eventId`—the business effect can be applied twice.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant DB as Database
    participant K as Kafka
    participant B as Consumer B
    A->>K: Fetch offset 120
    A->>DB: Apply event 120
    DB-->>A: Commit succeeds
    Note over A,K: A stops before committing offset 121
    K-->>B: Reassign partition
    B->>K: Fetch from committed offset 120
    K-->>B: Redeliver offset 120
    B->>DB: Apply event 120 again
```

If the consumer commits offset 121 before updating the database, a failure between commit and database write can lose the business effect: Kafka will not redeliver record 120 even though the database was never updated. Therefore, for external side effects, the standard order is to complete business processing first and then commit offsets, combined with idempotency to tolerate replay.

## 8. Measuring Duplicates and Ordering from Logs

For verification, collect at least these fields:

| Field | Purpose |
|---|---|
| `eventId` | Identify the same event being processed multiple times |
| `orderId` | Group events belonging to the same entity and Kafka key |
| `sequence` | Detect out-of-order business execution per `orderId` |
| `topic`, `partition`, `offset` | Pinpoint record position in the log |
| `consumerId` | Identify which member processed the record |
| `processStart`, `processEnd` | Detect overlapping old/new tasks and completion order |
| `commitOffset` | Identify the position confirmed by the group |
| `rebalanceEvent` | Correlate revoke/assign/lost with processing timestamps |

Checks to run:

1. **Duplicate processing:** group logs by `eventId`; if the same `eventId` has multiple `PROCESS_DONE` entries, the consumer processed it repeatedly.
2. **Duplicates in log:** group Kafka records by `eventId`; if the same `eventId` appears at multiple offsets, the producer/upstream wrote multiple records.
3. **In-partition ordering:** sort by offset and verify sequences for the same key increase according to business rules.
4. **Completion ordering:** sort by `processEnd`; if a later sequence finishes before an earlier sequence, the application introduced parallel processing or overlapping stale tasks.
5. **Post-rebalance replay:** find `eventId`s processed by consumer A before revoke and by consumer B after assign, then compare the committed offset at handover time.
6. **Missing events:** compare the set of `eventId`s successfully acknowledged by the producer against the set of `eventId`s processed by consumers once lag reaches 0.

Do not conclude data loss solely from a gap in sequence numbers. The producer may have skipped emitting a sequence, or an event send may have failed. The ground-truth baseline must be the `eventId`s acknowledged by the producer or a known test data manifest.

## 9. Inducing Intentional Rebalances in the Lab

Run the experiment in this sequence:

1. Create topic `order-lifecycle-lab` with three partitions and produce 100 events for the same `orderId=ORD-1001`, sequences 1 through 100.
2. Start Consumer A in group `order-lifecycle-audit`; verify A receives all partitions and begins processing.
3. Add a controlled processing delay, e.g., 200 ms per record, to easily observe revoke/assign and consumer lag.
4. While A is processing, start Consumer B with the same group ID. Observe `onPartitionsRevoked` and `onPartitionsAssigned` callbacks.
5. Stop Consumer B gracefully, then restart it. Observe the reassignments.
6. Repeat the test by forcibly killing a consumer in the lab to simulate process loss before commit. When running with Docker Compose, use `docker compose kill <consumer-service>`; when running Java processes directly on Windows, use `Stop-Process -Id <pid> -Force`.
7. Correlate `eventId`, sequence, offset, `consumerId`, and committed offsets once the group stabilizes.

To create an intentional duplicate window, add a wait—only in the lab—after the business effect finishes and before the next offset commit. Kill the consumer during that window. When another consumer picks up the partition, the uncommitted record will be re-read. Never use this technique in production systems.

You can monitor the group during the experiment:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-lifecycle-audit
```

Once all consumers stabilize, wait for consumer lag to reach 0 and export processing logs for analysis. If using a console consumer, use a separate group ID for auditing so you do not alter committed offsets of the group under test.

## 10. Eager and Cooperative Rebalance

The two distribution styles affect how many partitions are revoked during a rebalance:

| Style | Behavior | Observed Impact |
|---|---|---|
| Eager | Revokes the entire current assignment then creates a new assignment | Can cause wider pauses because many partitions are revoked at once |
| Cooperative/incremental | Revokes only partitions needing transfer; unchanged partitions can remain held | Reduces disruption and the volume of partitions moved per round |

Cooperative rebalance does not eliminate replay or duplicates. Transferred partitions still require proper revocation, offset commits, and assignment handling. Applications must also never assume the revoke callback always contains all partitions; with an incremental cooperative assignor, only a subset may be revoked in a given round.

With supporting Kafka clients, you can configure the cooperative sticky assignor:

```java
properties.put(ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
        "org.apache.kafka.clients.consumer.CooperativeStickyAssignor");
```

Verify that all consumers in the group have compatible assignor configurations before deploying. Assignor changes should be rolled out methodically to avoid incompatible members causing repeated rebalances.

Static membership via `group.instance.id` can reduce rebalances when an instance restarts briefly and returns with the same identity. However, it does not guarantee zero duplicates; lost members may hold slots until the session timeout expires, and behavior varies by configuration. Never reuse the same `group.instance.id` across two concurrently running processes.

## 11. Preserving Order During Asynchronous Processing

Kafka delivers records in order within a partition, yet an application can break ordering if it dispatches each record to a worker pool without serialization guarantees. For example:

- Offset 10 starts processing and takes 2 seconds.
- Offset 11 starts afterward and takes only 100 ms.
- Workers complete offset 11 before offset 10.

Fetch order remains 10 then 11, yet side-effect order becomes 11 then 10. Rebalancing can worsen this if workers on the old consumer keep running after the partition has been assigned to a new consumer.

Guidelines:

- If strict per-partition ordering is required, process sequentially on the consumer thread or use one sequential queue/worker per partition.
- If processing in parallel by key, ensure the same key always routes to the same lane/worker and events per key execute in order.
- Never commit offsets past an unfinished earlier record in partition order.
- On revocation, stop accepting new work for the partition, wait for or cancel in-flight tasks with a timeout, then commit only safely completed records.
- If already-started side effects in old workers cannot be stopped, enforce idempotency keys and fencing/version checks at the target system so stale tasks cannot overwrite newer state.

With a worker pool, track individual records and advance the committed offset only to the position immediately following the contiguously completed sequence in delivery order. Never just commit the highest completed offset: if offset 11 finishes while offset 10 is still running, committing 12 will skip offset 10 upon restart. When logs have offset gaps due to compaction or control records, "contiguous" refers to the sequence of records delivered to the consumer, not every integer offset needing to exist.

## 12. Idempotency for Safe Replay Handling

For database side effects, a common pattern stores `eventId` in an inbox table with a unique constraint inside the same transaction as the business update:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Inside a database transaction:

1. Attempt to insert `eventId` into `processed_events`.
2. If insertion succeeds, perform the business update and commit the transaction.
3. If the unique constraint reports the event already exists, skip the duplicate mutation and treat the previous execution as completed.
4. After the database transaction succeeds, the consumer commits the Kafka offset.

If the process stops after the database commit but before the Kafka offset commit, Kafka redelivers the record; the unique constraint catches the already-processed `eventId` and prevents the side effect from applying twice. If the insert and side effect are not in the same database transaction, a failure window still exists and must be handled by proper design.

For sequence-based state updates, an optimistic condition can accept only newer versions:

```sql
UPDATE orders
SET status = :status,
    last_sequence = :sequence
WHERE order_id = :order_id
  AND last_sequence < :sequence;
```

The sequence condition prevents a late older event from overwriting newer state. However, check the updated row count and handle missing sequences according to business rules.

## 13. Exactly-Once and Limits with Systems Outside Kafka

Kafka transactions can support exactly-once consume-transform-produce flows when a consumer reads records, a producer writes outputs, and input offsets are included in the same transaction via `sendOffsetsToTransaction`. Downstream consumers set `isolation.level=read_committed` to read only committed transactions.

This protects the atomicity of Kafka-to-Kafka operations within the transaction scope. It does not automatically turn a database call, REST API call, or email send into part of a Kafka transaction. For systems outside Kafka, you still need inbox/outbox, idempotency keys, transactional integration, or compensating mechanisms.

Do not confuse these concepts:

| Mechanism | Problem Solved |
|---|---|
| Producer idempotence | Producer send retries do not create protocol duplicates within supported producer sessions |
| Consumer offset commit | Confirms group processing position; late commits can lead to replay |
| Consumer idempotent/business inbox | Prevents business side effects from applying multiple times when records are redelivered |
| Kafka transaction | Combines Kafka output and input offsets into one atomic commit unit in Kafka-to-Kafka pipelines |

## 14. Result Analysis Checklist

After each test run, compile a tracking table:

| Metric | Result to Record |
|---|---|
| Rebalance start/end | Start and completion timestamps of rebalances |
| Revoke/assign/lost | Consumer ID and corresponding partition sets |
| Assignment owner | Consumer owning each partition before/after rebalance |
| Last committed offset | Offset committed prior to partition handover |
| Last processed offset | Last offset that completed business processing |
| Duplicate processing count | Number of `eventId`s with multiple completed executions |
| Duplicate log count | Number of `eventId`s with multiple records/offsets in Kafka |
| Sequence violations | Number of per-`orderId` sequences completing out of order or with gaps needing investigation |
| Consumer lag | Lag during rebalance and after the group stabilizes |
| Recovery time | Time from member change until consumers process steadily |

Expected results for a consumer processing synchronously with post-processing commits:

- Offsets within the same partition are processed in ascending order.
- Graceful rebalances commit completed records prior to revocation; the new consumer resumes from the next offset.
- Killing a consumer after a side effect but before commit may yield duplicate processing for the same `eventId`.
- Once the group stabilizes and consumer lag hits 0, every producer-acknowledged event must be present in the processed dataset, possibly with duplicate executions depending on the commit window.
- There is no cross-partition global order; verify sequences only per key/partition.

## 15. Common Errors

| Symptom | Cause | Remediation |
|---|---|---|
| Duplicates appear after rebalance | Side effect succeeded but offset was uncommitted | Use idempotency keys/inbox and commit after processing |
| Events lost after restart | Offset committed before side effect finished | Commit only after processing succeeds |
| Sequences finish out of order | Worker pool processes same-partition records non-sequentially | Serialize by partition or key; commit only contiguous completions |
| Old and new consumers write DB together | Old workers did not stop after revocation | Drain/cancel in-flight tasks and enforce fencing/version checks |
| Commit fails inside revoke callback | Consumer lost ownership, coordinator bumped generation, or broker unavailable | Do not assume commit succeeded; let new consumer replay and process idempotently |
| Continuous rebalance loops | Slow polls, session timeouts, network errors, or flapping members | Check `max.poll.interval.ms`, heartbeats, logs, and deployments |
| Cooperative assignor still produces duplicates | Cooperative narrows partition moves without changing commit semantics | Keep proper revoke handling and idempotency as usual |
| Same key appears in multiple partitions | Key/partitioner changed or partition count expanded | Inspect partition mappings and migration plan |

## 16. Key Takeaways

| Concept | What to Remember |
|---|---|
| Ordering | Kafka preserves order by offset within each partition |
| Rebalance | Transfers partition ownership across consumer members |
| Duplicate processing | Uncommitted records can be redelivered after a partition moves consumers |
| `onPartitionsRevoked` | Opportunity to finish work and commit processed offsets for revoked partitions |
| `onPartitionsLost` | Partition ownership is already lost; do not commit old state |
| Cooperative rebalance | Transfers only necessary partitions, but does not eliminate replay/duplicates |
| Idempotency | Protects side effects when the same event is reprocessed |
| Contiguous commit | Commit only past records completed in partition order |

To verify behavior accurately during rebalances, log `eventId`, key, sequence, partition, offset, consumer ID, and committed offsets. Rebalances can cause uncommitted records to be redelivered; asynchronous processing or lingering old workers can produce out-of-order side effects. Keep processing sequential per partition/key when ordering is required, commit after completion, and make business mutations idempotent so the system tolerates replay.
