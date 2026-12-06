# `position`, Committed Offset, and the Next Record to Read

A Kafka consumer tracks reading progress using two related but distinct concepts: **position** and **committed offset**. Position is the current in-memory reading location of the consumer, representing the next offset the consumer will fetch when continuing to poll a partition. Committed offset is the checkpoint saved for the consumer group in Kafka; when a consumer restarts or a partition is assigned to another member, the group uses this checkpoint to resume.

Both values represent **the next offset to read**, not the offset of the last processed record. The difference lies in when and where they are stored: position changes during a running session as the consumer polls or seeks, whereas committed offset changes only when offsets are committed.

Understanding both values helps avoid two common mistakes: committing too early and losing records on failure, or committing too late and causing already processed records to be read again after a restart.

## 1. What Is Position?

Each consumer maintains its own position for every assigned partition. Position is the next offset the consumer will use to read when calling `poll`. When the consumer receives records from a partition, the position advances past the returned records.

Example partition with records:

| Offset | Content |
|---:|---|
| 10 | OrderCreated |
| 11 | PaymentConfirmed |
| 12 | OrderPacked |
| 13 | OrderShipped |

The consumer starts at position 10. After `poll` returns records at offsets 10, 11, and 12, the partition's position advances to 13. When the application polls again, the consumer starts from position 13.

Key point to remember: position can already advance right after `poll` returns records, while the application is still processing that batch. Therefore, position does not prove that every record before it has been processed successfully.

~~~mermaid
flowchart LR
    A["Partition log<br/>10  11  12  13  14"] --> B["poll() returns<br/>10, 11, 12"]
    B --> C["Position in consumer<br/>13"]
    C --> D["Application processes batch"]
    D --> E["Commit offset 13"]
    E --> F["Group checkpoint<br/>next offset = 13"]
~~~

In the diagram, position advances to 13 after `poll` returns records. Once the application finishes processing the batch, committing offset 13 saves the checkpoint so subsequent runs resume from this position.

## 2. What Is Committed Offset?

Committed offset is the reading progress saved for the consumer group in Kafka. This offset is managed by the group coordinator and stored in the internal **__consumer_offsets** topic.

Committed offset is used to recover progress when:

- A consumer restarts after a process or host failure.
- A partition is rebalanced and assigned to another consumer in the same group.
- An application is intentionally stopped and restarted.

Committed offset also represents **the next position to read**. For example, committing offset 13 means the consumer group has confirmed progress up to before position 13 and will start from offset 13 upon recovery.

Committed offsets are stored per consumer group and topic-partition pair. Two different consumer groups reading the same topic have independent checkpoints.

| Concept | Where Stored | When It Changes | Purpose |
|---|---|---|---|
| Position | Consumer runtime state | After `poll` or `seek` | Determines the next reading position in the current session |
| Committed offset | Kafka, `__consumer_offsets` topic | After a successful commit | Recovers progress for the consumer group |

A consumer may have a position of 20 while its committed offset is still 15. This means the consumer has polled past several records, but the durable checkpoint is only at 15. If the process stops before committing new progress, the group may read again starting from offset 15.

## 3. Committed Offset Is the Next Offset, Not the Just-Processed Record

This is the most important rule when working with the Kafka Consumer API:

**If a record with offset N has been successfully processed and you want the next run to read starting from the following record, commit N + 1.**

Example:

| Just-Processed Record | Record Offset | Offset to Commit |
|---|---:|---:|
| Record A | 10 | 11 |
| Record B | 11 | 12 |
| Record C | 12 | 13 |

If you commit the exact offset of the last processed record, the consumer may read that record again after a restart. If you commit past the processed position, the consumer may skip unprocessed records.

Offsets are increasing integers per partition, though not every integer value necessarily has a record visible to the consumer. Compaction, transaction control records, or records filtered out by isolation level can create gaps. Thus, "next offset" is a checkpoint in the log, not necessarily the offset of an existing record.

## 4. `position()`, `committed()`, and `commitSync()` in Java

`KafkaConsumer` provides APIs to read position, read committed offsets, and save checkpoints:

| API | Function |
|---|---|
| `position(partition)` | Returns current position, i.e., the next offset to read |
| `committed(partition)` | Returns the `OffsetAndMetadata` committed for the group on that partition |
| `commitSync()` | Commits current positions of assigned partitions |
| `commitSync(offsets)` | Commits the specified offsets |
| `commitAsync()` | Sends a commit request asynchronously |
| `seek(partition, offset)` | Changes position within the consumer session |
| `seekToBeginning(partitions)` | Sets position to the current log start offset of the partitions |
| `seekToEnd(partitions)` | Sets position to the log end offset of the partitions |

Example checking position and committed offset after polling:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "order-audit");
properties.put("key.deserializer", StringDeserializer.class.getName());
properties.put("value.deserializer", StringDeserializer.class.getName());
properties.put("enable.auto.commit", false);

try (KafkaConsumer<String, String> consumer =
         new KafkaConsumer<>(properties)) {
    consumer.subscribe(List.of("orders.events"));

    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofSeconds(1));

    for (ConsumerRecord<String, String> record : records) {
        TopicPartition partition =
            new TopicPartition(record.topic(), record.partition());

        long position = consumer.position(partition);
        var committed = consumer.committed(partition);

        System.out.printf(
            "recordOffset=%d, position=%d, committed=%s%n",
            record.offset(),
            position,
            committed == null ? "none" : committed.offset()
        );

        // Execute record business processing here.
    }

    consumer.commitSync();
}
~~~

This is an API illustration example. In a continuously running application, you need a poll loop, shutdown handling, and rebalance management. The snippet shows that `position` may already be past the polled batch while `committed` offset has not yet changed.

`committed(partition)` may return `null` if the group does not yet have a committed offset for that partition. In that case, the starting position is determined by `auto.offset.reset` or set by the application using `seek`.

## 5. Auto Commit and the Risk of Incomplete Processing

A Kafka consumer can commit offsets automatically when **enable.auto.commit=true**. The interval between commits is controlled by **auto.commit.interval.ms**.

~~~properties
enable.auto.commit=true
auto.commit.interval.ms=5000
~~~

Auto commit is convenient for simple processing cases, but remember it commits the progress the consumer has polled rather than knowing whether the application has finished business processing.

Example where an application dispatches records to asynchronous workers:

1. `poll()` returns records at offsets 10 through 19 and position advances to 20.
2. Application sends records to workers; workers have only finished offsets 10 through 14.
3. The poll loop continues running while workers are still processing offsets 15 through 19.
4. The next auto-commit cycle saves position 20.
5. Consumer restarts and the group resumes from 20.

In this situation, records 15 through 19 may be skipped even though workers never finished them. Risk also arises if the application catches a processing error and keeps polling, allowing auto commit to save a position that has moved past unfinished records. With synchronous processing, not calling `poll` again until the current batch finishes avoids this specific case; however, manual commit is still better suited when explicit control over business progress is required.

Auto commit does not mean Kafka commits immediately after each record. The consumer checks and executes auto commits during `poll` calls according to the configured interval. Therefore, the application must ensure records from the previous poll have finished processing before continuing to poll in a way that could commit a position past them.

For business logic requiring precise control, usually set `enable.auto.commit=false` and commit only after the corresponding work completes.

## 6. Manual Commit with `commitSync()`

`commitSync()` sends a commit request and waits for the result. Without arguments, the consumer commits the current positions of its assigned partitions. A common pattern is to process the entire polled batch and only then commit.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "billing-service");
properties.put("key.deserializer", StringDeserializer.class.getName());
properties.put("value.deserializer", StringDeserializer.class.getName());
properties.put("enable.auto.commit", false);

KafkaConsumer<String, String> consumer =
    new KafkaConsumer<>(properties);

try {
    consumer.subscribe(List.of("orders.events"));

    while (true) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrderEvent(record);
        }

        // Commit only after this entire polled batch succeeds.
        consumer.commitSync();
    }
} catch (WakeupException exception) {
    // WakeupException is used to wake up poll on shutdown.
} finally {
    consumer.close();
}
~~~

In the example, if `processOrderEvent` throws an error before committing, the batch offset is not committed at the end of the loop. After the consumer restarts or partitions are reassigned, uncommitted records may be read again. This provides at-least-once semantics if the application does not swallow errors and can reprocess safely.

`commitSync()` can throw an exception if the commit fails. Log and handle commit failures; never treat calling the method as proof that the checkpoint was saved.

## 7. Committing Specific Offsets After Processing Each Record

If per-partition control is needed, you can build a map of `TopicPartition` to `OffsetAndMetadata`. The committed offset must be the offset of the next record:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

for (ConsumerRecord<String, String> record : records) {
    processOrderEvent(record);

    TopicPartition partition =
        new TopicPartition(record.topic(), record.partition());

    offsets.put(
        partition,
        new OffsetAndMetadata(record.offset() + 1)
    );
}

consumer.commitSync(offsets);
~~~

This snippet is safe only when records in each partition are processed sequentially and every record prior to the committed offset has succeeded. If processing in parallel, do not commit the highest completed offset while a lower-offset record is still incomplete.

For example, partition 0 has records 10, 11, and 12. If record 12 finishes first while record 11 is still running, committing offset 13 could cause the next startup to skip record 11. With parallel processing, track contiguously completed offsets from the start and commit only after that contiguous point.

## 8. `commitAsync()` and Caveats

`commitAsync()` sends a commit request without blocking the consumer thread waiting for a response. A callback can be used to observe the result:

~~~java
consumer.commitAsync((offsets, exception) -> {
    if (exception != null) {
        // Record the commit failure and investigate the cause.
        return;
    }

    // Commit succeeded.
});
~~~

The advantage is reduced commit wait time on the poll thread. In exchange, the application must handle commit failures asynchronously and avoid retrying an older commit after a newer commit has already succeeded, as that could roll the checkpoint backward.

A common strategy is:

- Use `commitAsync()` in the normal processing loop to reduce latency.
- Use `commitSync()` at termination/shutdown or before yielding partitions when confirming the final checkpoint is needed.
- Never commit offsets past unprocessed records.

The specific choice depends on how the application handles batches, rebalances, and latency requirements.

## 9. `seek` Changes Position, Not the Committed Checkpoint

`seek()` allows the application to change the consumer's next reading position:

~~~java
TopicPartition partition = new TopicPartition("orders.events", 0);
consumer.assign(List.of(partition));

consumer.seek(partition, 100);
System.out.println(consumer.position(partition));
~~~

After `seek(partition, 100)`, position is set to 100 in the current session. This call does not automatically write a new committed offset for the group. If the consumer stops before committing, the next run may still recover from the old committed offset.

Common operations:

| API | Effect |
|---|---|
| `seek(partition, offset)` | Resume reading from the specified offset |
| `seekToBeginning(partitions)` | Set to the currently available log start offset |
| `seekToEnd(partitions)` | Set to the log end offset |
| `position(partition)` | View the next reading position in the session |
| `committed(partition)` | View the saved group checkpoint |

After rewinding with `seek`, if the application wants the next run to also continue from the new position, commit the appropriate offset. Conversely, if you only want a temporary replay within one session, you can seek without committing to preserve the old checkpoint.

## 10. `auto.offset.reset` Applies Only When No Valid Checkpoint Exists

`auto.offset.reset` determines how the consumer picks an initial position when the group has no committed offset or the committed offset is no longer valid because it falls outside the current log range.

| Value | Behavior |
|---|---|
| `earliest` | Start from the earliest offset still retained in the partition |
| `latest` | Start from the current end of the log; receive only new records after startup |
| `none` | Throw an error if no valid committed offset exists |

Example:

~~~properties
group.id=order-projection
enable.auto.commit=false
auto.offset.reset=earliest
~~~

If the group already has a valid committed offset, the consumer resumes from that checkpoint; `auto.offset.reset=earliest` does not rewind the group to the beginning on every restart. To replay, use `seek` or change the group/checkpoint via an explicit procedure.

If a committed offset is smaller than the log start offset because retention or compaction removed old data, that offset is no longer valid and the reset policy may apply. Therefore, `earliest` means the start of the remaining log, not necessarily the first record ever written to the topic.

## 11. Offsets and Rebalances in a Consumer Group

In a consumer group, partitions may be handed to another consumer when instances join/leave the group or when partition assignments change. The consumer must coordinate committing offsets before losing permission to process a partition.

With the Java Consumer API, you can register a `ConsumerRebalanceListener`:

~~~java
consumer.subscribe(
    List.of("orders.events"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(
            Collection<TopicPartition> partitions
        ) {
            // Finish in-flight work and commit offsets safely.
            consumer.commitSync();
        }

        @Override
        public void onPartitionsAssigned(
            Collection<TopicPartition> partitions
        ) {
            // Can check position/committed or seek as required.
        }
    }
);
~~~

This is an illustrative skeleton. In a real application, commit only partitions still owned and contiguously processed offsets. Never continue processing or commit arbitrarily after partitions have been revoked.

During a rebalance, the committed offset is the recovery point for the new consumer. If the old consumer finished processing without committing before losing the partition, the new consumer may read that record again. This is normal at-least-once behavior; the target system must process idempotently if repetition causes side effects.

## 12. Spring Kafka: `AckMode` and Commit Timing

In Spring Kafka, the listener container manages the poll loop and offset commits. The `AckMode` property determines when the container commits based on listener processing outcomes.

With container-managed offsets, usually set `enable.auto.commit=false` so Spring Kafka controls commits:

~~~yaml
spring:
  kafka:
    consumer:
      bootstrap-servers: localhost:9092
      group-id: billing-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: batch
~~~

Common `AckMode` values:

| AckMode | Commit Timing |
|---|---|
| `RECORD` | After the listener finishes processing each individual record |
| `BATCH` | After all records from a poll have been processed |
| `TIME` | When the configured interval has elapsed and the batch has been processed |
| `COUNT` | When the configured record count is reached and the batch has been processed |
| `COUNT_TIME` | When either time or count threshold is reached |
| `MANUAL` | Listener calls `acknowledge`; commit is executed per container batch semantics |
| `MANUAL_IMMEDIATE` | Listener calls `acknowledge` to request immediate commit if on the consumer thread; if called from another thread, commit is coordinated by the container |

`RECORD` fits when committing after each record and the listener processes sequentially. `BATCH` reduces commit calls, though if the last record in a batch fails, earlier records may be re-read depending on error handling. `MANUAL`/`MANUAL_IMMEDIATE` are for applications wanting to decide when to acknowledge.

Example listener using manual acknowledgment:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @KafkaListener(
        topics = "orders.events",
        groupId = "billing-service"
    )
    public void onMessage(
        String event,
        Acknowledgment acknowledgment
    ) {
        processBilling(event);
        acknowledgment.acknowledge();
    }
}
~~~

Acknowledge only after business processing has completed according to the semantics desired by the application. If you acknowledge first and processing fails afterward, the record may be skipped after a restart.

## 13. Choosing a Commit Strategy by Delivery Semantics

Commit timing defines the boundary between re-reading and the risk of skipping records:

| Strategy | Commit Timing | Consequence on Application Failure |
|---|---|---|
| Commit before processing | Before executing business logic | Processing may be lost if failure occurs after commit; close to at-most-once |
| Commit after processing | After business logic completes | Duplicate processing may occur if failure happens before commit; close to at-least-once |
| Kafka transactions with offsets | Writing output and offsets in the same Kafka transaction | Can achieve exactly-once semantics within Kafka transactions and matching consumer isolation |

Exactly-once in Kafka does not automatically extend to external databases or APIs. If a consumer updates a database and then commits a Kafka offset, the two operations are not atomic without a coordination mechanism. Use idempotent writes, inbox/deduplication, outbox, or transactions suitable for the target system.

## 14. Example: Reading State Before Deciding to Replay

When investigating a stopped consumer, compare `position` and `committed offset` captured while the consumer was running or from logs:

| Partition | Position | Committed Offset | Interpretation |
|---|---:|---:|---|
| 0 | 250 | 250 | Runtime position matches checkpoint |
| 1 | 420 | 415 | Polled further ahead; uncommitted records may remain |
| 2 | 800 | 790 | Larger gap between runtime and checkpoint |

Position exists only inside the running consumer session. After a consumer stops, its old position cannot be recovered from Kafka; the group only restores committed offsets. The table above is an illustrative snapshot, not state that can be queried again after the process has terminated.

To know the next record a consumer group will read after a restart, look at the committed offset of the group/partition. To know which record a currently running consumer will fetch on its next poll, look at `position` in that running session.

## 15. How Does Consumer Lag Relate to Committed Offset?

Consumer lag is typically calculated as the distance between the partition's log end offset and the consumer group's committed offset. It shows how many offsets behind the end of the log the group is according to its saved checkpoint.

Example:

| Partition | Log End Offset | Committed Offset | Illustrative Lag |
|---|---:|---:|---:|
| 0 | 300 | 250 | 50 |
| 1 | 500 | 490 | 10 |

Command to inspect a group:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group billing-service
~~~

On Windows, use `kafka-consumer-groups.bat` in `bin/windows`.

Lag based on committed offsets can differ from the amount of work still being processed in the application. If a consumer has polled many records without committing yet, committed lag may be larger than the unpolled portion. Conversely, if auto commit saves poll progress while asynchronous workers have not finished processing, lag can appear low even though actual work remains backlogged.

Therefore, dashboards should combine consumer lag with position/current offset if the application exports metrics, in-flight record counts, processing times, and business errors. Do not rely on a single lag number to conclude a consumer has finished all work.

## 16. Safe Offset Handling Checklist

- Set a stable `group.id` so checkpoints belong to the right consumer group.
- Understand that both `position` and `committed offset` represent the next position to read.
- Commit `record.offset() + 1`, not the offset of the last processed record.
- Disable auto commit if commits must align with business processing results.
- Commit only after all records before the checkpoint have succeeded.
- When processing in parallel, commit only contiguously completed offsets per partition.
- Handle commit exceptions and rebalances; do not treat calling commit as success without confirmation.
- Use `seek` intentionally; remember `seek` does not automatically update the committed offset.
- Configure `auto.offset.reset` for groups without a checkpoint or with an invalid checkpoint.
- Design idempotent processing if records can be re-read after a restart or rebalance.
- If updating systems outside Kafka, coordinate offsets with target system transactions/checkpoints.

## Conclusion

Position is the next offset the consumer will read in the current session; committed offset is the durable checkpoint of the consumer group, also indicating the next position to read. `poll` can advance position before the application finishes processing, so commits must be tied to completed work. When record at offset N is successfully processed, the checkpoint to resume at the next record is N+1.

The Java Consumer API provides `position()`, `committed()`, `commitSync()`, `commitAsync()`, and `seek()` to control progress. Spring Kafka provides `AckMode` so the container decides when to commit. Choosing the right commit strategy, coordinating with rebalances, and processing idempotently help consumers balance avoiding lost records and safely tolerating replays.
