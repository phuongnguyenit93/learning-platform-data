# `commitSync`, `commitAsync`, and Handling Commit Errors

A Kafka Consumer reads records by offset and persists consumer group progress via an **offset commit** operation. Committing tells the coordinator where the group will resume reading when a consumer restarts or a partition is assigned to another member. The Kafka Java Consumer provides two common manual commit methods: **`commitSync()`** and **`commitAsync()`**.

`commitSync()` waits for the commit result before returning, which fits when the application needs to confirm the commit finished before proceeding. `commitAsync()` sends the commit request and returns immediately, reducing wait time in the poll loop, but the application must handle errors in a callback and watch the ordering between commits. Choosing the wrong commit timing can cause duplicate processing or skipped data.

## 1. What Does an Offset Commit Actually Store?

Consumers read records within each partition. A record's offset is its position inside that partition. When committing, the consumer group stores **the next offset to read**, not the offset of the last processed record.

For example, the consumer has successfully processed the record at offset 10. The value to commit is 11:

```text
Partition 0:
  record offset:  8   9   10  11  12
  processed:      ✓   ✓   ✓
  commit:                     11
  resume reading from:        11
```

Kafka stores group progress via the group coordinator, typically persisted in the internal `__consumer_offsets` topic. Offsets are managed independently per topic-partition pair. One group might have committed offset 11 on partition 0 while committing offset 25 on partition 1.

In Java:

```java
TopicPartition partition = new TopicPartition("orders.events", 0);
OffsetAndMetadata nextOffset = new OffsetAndMetadata(11L);

consumer.commitSync(Map.of(partition, nextOffset));
```

The value 11 means the consumer will resume reading from offset 11 if that record still exists and the offset reset policy does not intervene. Do not commit 10 after finishing offset 10, because on the next startup the consumer may read record 10 again.

## 2. Disabling Auto Commit When You Need Direct Control

The Kafka Java Consumer has an auto-commit mechanism. When `enable.auto.commit=true`, the consumer automatically commits progress at the `auto.commit.interval.ms` interval. This is convenient for simple applications, but it does not know whether business logic has finished processing records.

Example risk: a consumer polls a batch containing offsets 10–19, auto commit persists progress 20, yet the application only finishes up to offset 14 before hitting an error. If the process stops, the next run may start at 20 and skip records 15–19.

For processing that needs control over commit timing, configure:

```java
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
```

Then the application takes responsibility for committing after safely processing records. Note that a consumer can poll a batch larger than it can process within the allowed time; consider `max.poll.records`, `max.poll.interval.ms`, and per-batch processing time to avoid being evicted from the group.

## 3. `commitSync()`: Synchronous Commit

`commitSync()` sends offsets to the group coordinator and blocks the calling thread until the commit completes or an unrecoverable error is reported. For retriable transient errors, the client can retry within the API timeout limit.

Two common call forms:

```java
// Commit current offsets managed by the consumer from the most recent poll.
consumer.commitSync();

// Commit exact next offsets for each partition.
consumer.commitSync(offsets);
```

The overload taking `Map<TopicPartition, OffsetAndMetadata>` lets you specify the exact partition and offset to commit. This is useful when the application wants to commit only successfully processed records, especially across multiple partitions or with custom batching logic.

### Advantages

- Knows the commit completed before proceeding past the call.
- Easy to write sequential logic: poll, process, commit.
- Fits batches requiring offsets not to advance until the entire batch finishes.
- When finalizing progress, a `commitSync()` call waits for prior async commits to complete before committing synchronously.

### Trade-offs

- The consumer thread must wait on the coordinator and network response.
- Frequent commits can reduce throughput and lengthen poll loop cycles.
- If a rebalance occurs, the commit may fail because the consumer no longer owns the lost partitions.

`commitSync()` does not make business processing and offset commit an atomic transaction. If the application has written to the database successfully but the offset commit fails, the record may be read and processed again.

## 4. `commitAsync()`: Asynchronous Commit

`commitAsync()` sends the commit request and returns immediately without waiting for the broker response. A callback can be passed to receive the result:

```java
consumer.commitAsync((offsets, exception) -> {
    if (exception == null) {
        log.info("Committed offsets: {}", offsets);
    } else {
        log.error("Offset commit failed: {}", offsets, exception);
    }
});
```

A specific offset map can be passed:

```java
consumer.commitAsync(offsets, (committed, exception) -> {
    if (exception != null) {
        log.error("Could not commit offsets: {}", committed, exception);
    }
});
```

### Advantages

- Does not block the poll loop waiting for commit responses.
- Fits periodic commits in high-throughput consumption flows.
- Callbacks allow logging results or raising alerts when commits fail.

### Trade-offs

- The application does not know the outcome immediately at the call site.
- Commit errors must be handled inside the callback.
- Manually retrying an old commit after a newer commit has already succeeded can roll offsets backward.

Kafka guarantees that callbacks of `commitAsync()` calls are invoked in the order of their corresponding commit calls. However, async commits do not automatically retry errors the way sync commits do: retrying an old offset after a newer commit can overwrite newer progress. Therefore, the usual approach is to log/alert when an async commit fails and let the next, newer commit update progress.

## 5. Comparing `commitSync()` and `commitAsync()`

| Criterion | `commitSync()` | `commitAsync()` |
|---|---|---|
| Waits for result | Yes, blocks until completion or error reported | No, returns immediately after sending request |
| Error reporting | Via exception | Via callback |
| Transient error retry | Client can retry within API timeout | Does not auto-retry in a way that could reorder commits |
| Throughput | May decrease if committing frequently | Typically blocks the poll loop less |
| Suitable for | Post-batch commits, finalizing offsets before stopping, or when result must be known | Periodic commits in continuous consumption loops |
| Risks to watch | Long blocking, failures during rebalance or timeout | Must not retry old commits after newer commits |

A common pattern is calling `commitAsync()` after each batch to avoid blocking the poll loop, and then calling `commitSync()` when stopping the consumer or before leaving the group if partitions are still owned. Calling `commitSync()` after async commits waits for those earlier async commits to finish in API order.

## 6. Committing the Right Offsets After Processing a Batch

With manual commits, commit only records that have been processed successfully. The example below processes records synchronously and saves the next offset per partition:

```java
Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

for (ConsumerRecord<String, String> record : records) {
    process(record); // Returns only when business processing succeeds

    TopicPartition tp = new TopicPartition(
            record.topic(), record.partition());
    offsets.put(tp, new OffsetAndMetadata(record.offset() + 1));
}

if (!offsets.isEmpty()) {
    consumer.commitSync(offsets);
}
```

If processing fails mid-batch and an exception exits the loop, the commit at the end does not run. Records already processed prior to the error may be read again after consumer restart or rebalance; therefore `process()` should be idempotent or have deduplication.

### Why Commit the Next Offset After What Was Processed?

Suppose partition 0 has offsets 20, 21, and 22. The application succeeds on 20 and 21, then fails on 22. The safe commit value is 22, the position immediately following the last contiguously processed record. Do not commit 23, because doing so would skip record 22.

If processing records in parallel, do not commit the highest offset simply because that record finished first. Commit only up to the offset after **a contiguous sequence of successfully processed records** per partition. For example, if offset 22 finishes first while offset 21 is still pending, you cannot safely commit 23 yet.

## 7. Handling Common Commit Errors

Commits can fail due to group membership changes, timeouts, authorization errors, or the consumer no longer owning a partition.

| Exception / Symptom | Common Meaning | How to Handle |
|---|---|---|
| `CommitFailedException` | Consumer is no longer a valid member or partition was moved to another member when committing | Do not try to commit offsets for lost partitions; let the consumer finish rebalancing and reprocess from the previously committed offset |
| `RebalanceInProgressException` | Group is currently rebalancing so commit cannot complete yet | Keep calling `poll()` to finish the rebalance; afterward commit only still-assigned partitions and still-valid offsets |
| `TimeoutException` | Commit result not received within timeout | Check coordinator/network; outcome may be unknown to the application, do not resend old offsets if newer commits already exist |
| `FencedInstanceIdException` | Static member fenced by another instance using the same `group.instance.id` | Ensure unique instance IDs and cleanly handle old member lifecycle before starting a new member |
| `GroupAuthorizationException` | Principal lacks permission to operate on the consumer group | Check ACLs/`READ` or appropriate group permissions on the cluster |
| Callback receives exception in `commitAsync()` | Async commit request did not succeed | Log, record metrics, and let the next newer commit update progress; avoid retrying an old offset after a newer commit |

Exact exception names and when they arise can vary by Kafka client version, group state, and commit API type. Handle errors by exception type rather than catching everything and retrying infinitely.

### `CommitFailedException` After Rebalance

A common scenario:

1. Consumer A polls records from partition 0.
2. A takes too long processing the batch or fails to poll within the allowed interval.
3. The group rebalances and partition 0 is assigned to consumer B.
4. A calls `commitSync()` with partition 0's offset.
5. The coordinator rejects the commit because A no longer owns the partition.

Consumer A should not keep trying to commit partition 0's offset. If the records A processed were not committed, consumer B may read them again. This is why business processing must be idempotent.

## 8. Committing During Rebalance and Consumer Shutdown

A consumer can receive the `onPartitionsRevoked` callback when partitions are about to be revoked. If the application manages offsets manually, this is the right place to commit safely processed offsets for partitions about to leave the consumer.

Listener skeleton example:

```java
consumer.subscribe(List.of("orders.events"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        Map<TopicPartition, OffsetAndMetadata> safeOffsets =
                offsetsProcessedFor(partitions);
        if (!safeOffsets.isEmpty()) {
            consumer.commitSync(safeOffsets);
        }
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        // Initialize state or prepare to process newly assigned partitions.
    }
});
```

`offsetsProcessedFor(...)` is an application-implemented function returning the next offset after contiguously processed records for only the revoked partitions. Do not use the current poll position if the application has not finished all records.

In client versions that have the `onPartitionsLost` callback, partition ownership has already been lost; do not attempt to commit in that callback because another consumer may have already taken over. Commit only when still valid and at permitted lifecycle points.

During a normal shutdown, stop accepting new records, finish or safely stop in-flight work, perform a final safe offset commit using `commitSync()` if partitions are still assigned, and then call `consumer.close()`. If a process is killed abruptly, there is no chance for a final commit; the consumer will resume from the previously committed offset.

## 9. Example Poll Loop with Manual Commit

The following example illustrates a synchronous consumption flow: poll, process records, and commit the next offset per partition. Business processing is assumed synchronous and returns upon completion.

```java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-processor");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders.events"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

        for (ConsumerRecord<String, String> record : records) {
            processOrderEvent(record); // Throws if business logic did not complete

            TopicPartition tp = new TopicPartition(
                    record.topic(), record.partition());
            offsets.put(tp, new OffsetAndMetadata(record.offset() + 1));
        }

        if (!offsets.isEmpty()) {
            consumer.commitSync(offsets);
        }
    }
}
```

This snippet illustrates the core logic; `running` and `processOrderEvent` are application-defined. In a real service, add shutdown handling, rebalance handling, business exception handling, logging, and metrics. Do not let a synchronous task run past `max.poll.interval.ms`; if long processing is required, reduce `max.poll.records`, break work down, or design controlled worker/partition assignment.

## 10. Example Async Commit per Batch

In a continuous poll loop, the application can commit asynchronously after finishing a batch:

```java
if (!offsets.isEmpty()) {
    consumer.commitAsync(offsets, (committed, exception) -> {
        if (exception != null) {
            log.warn("Async commit failed for {}", committed, exception);
            metrics.increment("kafka.consumer.commit.failure");
        }
    });
}
```

The callback should be lightweight and must not call `KafkaConsumer` APIs from another thread. `KafkaConsumer` is not thread-safe; `poll`, `commit`, `pause`/`resume`, and `subscribe` operations must be coordinated on the consumer-owning thread.

During normal shutdown, after stopping polling and safely finishing record processing, you can call `commitSync(latestSafeOffsets)` and then close the consumer. The final sync call locks in the latest offsets and waits for earlier async commits to finish. Do not take an old offset in an error callback and retry it after a newer offset has already committed successfully.

## 11. At-Least-Once, At-Most-Once, and Duplicates

Commit timing relative to processing timing determines the possibility of lost or duplicate records:

| Operation Order | Consequence if Process Stops Between Steps | Typical Semantics Achieved |
|---|---|---|
| Process then commit | If stopped after processing but before commit, record may be read again | At-least-once; duplicates possible |
| Commit then process | If stopped after commit but before processing, record is skipped on restart | At-most-once; processing loss possible |
| Process and commit in an appropriate Kafka transaction | Kafka output and offsets can be committed atomically | Exactly-once processing within Kafka transaction scope |

For most applications integrating external databases/APIs, the common pattern is process then commit, accepting the possibility of duplicates and making business operations idempotent. For example, use `eventId` as a unique key in the database, upsert by version, or maintain an inbox table to detect already-processed events.

`commitSync()` and `commitAsync()` differ only in how offset confirmations are sent and awaited. Neither API by itself provides exactly-once for database side effects.

## 12. When Are Kafka Transactions Needed?

If a consumer reads from Kafka, processes records, writes results to another Kafka topic, and wants both the output and the input offsets committed atomically, you can use Kafka transactions with a transactional producer:

1. Consumer reads records and obtains the processed next offsets.
2. Producer begins a transaction.
3. Producer sends output records.
4. Producer calls `sendOffsetsToTransaction(offsets, consumer.groupMetadata())`.
5. Producer commits the transaction.

If the transaction commits, output and offsets are persisted together; if it aborts, neither is considered committed. Downstream consumers must configure `isolation.level=read_committed` to read only committed transactional data.

In this model, do not call `consumer.commitSync()` or `commitAsync()` for the same input offsets as an independent step outside the transaction, as that breaks the desired atomicity. Kafka transactions also do not automatically cover writes to databases outside Kafka; use outbox, inbox, or distributed transactions appropriate for those systems.

## 13. Spring Kafka: Acknowledgments and Commits

When using a Spring Kafka listener container, the container typically manages polling and offset commits based on `AckMode`. The application does not necessarily call `KafkaConsumer.commitSync()` directly inside the listener.

Common modes:

| AckMode | Commit Timing |
|---|---|
| `RECORD` | After the listener processes each record successfully |
| `BATCH` | After all records in the poll batch are processed successfully |
| `MANUAL` | Listener calls `Acknowledgment.acknowledge()`; container completes commits per mode semantics |
| `MANUAL_IMMEDIATE` | Commit is requested immediately when acknowledged on the consumer thread; behavior also depends on the calling thread and container config |

Manual acknowledgment example:

```java
@KafkaListener(topics = "orders.events", groupId = "order-processor")
public void listen(ConsumerRecord<String, String> record,
                   Acknowledgment acknowledgment) {
    processOrderEvent(record);
    acknowledgment.acknowledge();
}
```

Acknowledge only after successful processing. If a listener runs asynchronously or hands work off to another thread, configure the ack mode and manage acknowledgement timing according to the actual work lifecycle; do not acknowledge right after merely submitting a task to an executor if business logic has not completed.

## 14. Production Commit Checklist

- Disable `enable.auto.commit` if the application needs to control commits after processing.
- Commit the next offset after the last contiguously processed record in each partition.
- Never commit offsets past in-flight or failed records.
- Use `commitSync()` when needing confirmation before continuing or locking in final offsets.
- Use `commitAsync()` in continuous consumption loops to reduce wait time; handle callbacks and never retry old offsets after newer commits.
- Handle `CommitFailedException`, rebalances, timeouts, and authorization failures by root cause.
- Keep the poll loop active within `max.poll.interval.ms`.
- Safely commit partitions about to be revoked if ownership still holds; do not commit lost partitions.
- Make side effects idempotent because succeeding at processing before a failed commit can lead to replay.
- Use Kafka transactions when atomic commits of output topics and input offsets are required.
- With Spring Kafka, choose the proper `AckMode` and error handler rather than mixing in uncontrolled manual commits.

## 15. Summary

An offset commit is the next position the consumer group will read. `commitSync()` waits for the result and fits when saved progress needs confirmation; `commitAsync()` returns immediately and suits periodic commits, provided callback errors are logged and old offsets are never retried after newer commits.

To avoid data loss, process records successfully before committing the next offset. This can produce duplicates if the process stops before committing, so consumers must be idempotent. During rebalances, commit only partitions you still own; when atomic Kafka output and input offsets are needed, use Kafka transactions. Proper commit choices enable consumers to recover safely and maintain consistent processing progress.
