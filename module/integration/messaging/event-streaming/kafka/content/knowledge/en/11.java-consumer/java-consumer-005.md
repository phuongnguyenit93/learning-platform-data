# The `poll` Loop and Responsibility Boundaries of the Consumer Thread

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson focuses on the **poll** loop of the Java Kafka Consumer and the responsibility boundaries of the thread that owns the consumer.

A consumer does more than just call a function to fetch records. The poll loop also participates in maintaining activity within the consumer group, receiving assignments, handling rebalances, and updating reading progress. Therefore, how record processing, offset commits, and background tasks are organized directly affects the ability to avoid data loss, duplicate processing, and ordering violations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the role of `poll` in the Java Kafka Consumer lifecycle.
- Explain why `KafkaConsumer` is not safe when called concurrently from multiple threads.
- Distinguish `poll` timeout, `max.poll.interval.ms`, and `session.timeout.ms`.
- Organize a poll loop with proper record processing, offset commits, and shutdown.
- Understand the role of `ConsumerRebalanceListener` when partitions are revoked or assigned.
- Use `pause`/`resume` to control backpressure while continuing to poll.
- Decide when to process synchronously on the consumer thread and when to hand off work to a worker pool.
- Avoid committing offsets past unfinished records.
- Recognize common mistakes when processing batches takes too long or sharing `KafkaConsumer` across multiple threads.

## 2. `poll` Is the Center of the Consumer Lifecycle

The Java Kafka Consumer API provides the **poll(Duration)** method to fetch records from the partitions currently assigned to the consumer.

A basic lifecycle consists of:

1. Creating `KafkaConsumer` with connection settings, group ID, and deserializers.
2. Calling `subscribe()` to register topics with the consumer group.
3. Repeatedly calling `poll()` to receive records and participate in group coordination.
4. Processing received records.
5. Committing offsets once processing satisfies safety conditions.
6. Continuing to poll until the application stops.
7. Closing the consumer to release network connections and resources.

~~~mermaid
flowchart TD
    A[Create KafkaConsumer] --> B[subscribe topics]
    B --> C["poll(Duration)"]
    C --> D{Records available?}
    D -->|Yes| E[Process batch]
    E --> F{Processing succeeded?}
    F -->|Yes| G[Commit offset]
    F -->|No| H[Do not commit failed batch]
    G --> C
    H --> I[Retry / stop / handle error]
    I --> C
    D -->|No| J[Check state and continue polling]
    J --> C
    C --> K[Shutdown]
    K --> L[close consumer]
~~~

If `poll` returns an empty batch, that is not necessarily an error. The consumer may be waiting for new records, not yet assigned partitions, or currently have no records ready to return.

### 2.1. `poll` Does More Than Fetch Data

When the application calls `poll()`, the Kafka client performs several essential tasks for the consumer group:

- Fetching records from assigned partitions.
- Joining or completing the join-group process when needed.
- Handling assignments and rebalances.
- Triggering `ConsumerRebalanceListener` callbacks in appropriate situations.
- Updating the consumer's internal state and metadata.
- Keeping the consumer group's active progress going.

Modern Kafka client versions have an internal heartbeat thread to send heartbeats independently. However, the application must still call `poll` regularly. If the time between two `poll` calls exceeds `max.poll.interval.ms`, the consumer may be considered to be making no progress and removed from the group, even if the heartbeat thread remained active for a period.

Therefore, `poll` should not be treated as a simple data fetch call. It is part of the consumer group coordination protocol.

## 3. `KafkaConsumer` Should Be Owned by Only One Thread

**KafkaConsumer is not thread-safe.** A single consumer instance must not have methods such as `poll()`, `commitSync()`, `subscribe()`, `pause()`, `resume()`, or `close()` called concurrently by multiple threads.

A single thread should hold sole responsibility for consumer operations:

- Calling `poll()`.
- Reading assignment and position state.
- Calling `commitSync()` or `commitAsync()`.
- Changing `pause`/`resume`.
- Handling rebalance callbacks.
- Closing the consumer.

Other threads can execute business work if the application explicitly hands off records to a worker pool. However, workers must not call `KafkaConsumer` methods directly. Completion results from workers should be sent back to the consumer-owning thread via a queue or thread-safe exchange mechanism.

There is one important exception: **`wakeup()` is designed to be safe to call from another thread** to wake up a waiting `poll` and help the application shut down. This is safe to use from a shutdown hook or control thread. This exception does not make `KafkaConsumer` thread-safe.

### 3.1. Consumer Ownership Model

~~~mermaid
flowchart TD
    subgraph Owner["Consumer owner thread"]
        P[poll]
        A[assignment / position]
        C[commit offsets]
        R[pause / resume]
        P --> A
        A --> C
        C --> R
    end

    P --> Q[Work queue]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    W1 --> D[Completion queue]
    W2 --> D
    W3 --> D
    D --> C
    S[Shutdown thread] -->|"wakeup()"| P
~~~

The consumer-owning thread controls fetching records and offset progress. Workers only process received data and return results. This organization avoids concurrent access to the consumer and provides a single clear place to control offset commits.

## 4. Configurations Affecting the Poll Loop

Several consumer configurations determine how many records are received per call, maximum processing time between two polls, and where reading starts.

| Configuration | Role |
|---|---|
| `group.id` | Identifies the consumer group. |
| `enable.auto.commit` | Enables or disables automatic offset commits. |
| `auto.commit.interval.ms` | Commit interval when auto commit is enabled. |
| `max.poll.records` | Maximum number of records the consumer returns in one poll. |
| `max.poll.interval.ms` | Maximum time between polls before the consumer is considered not making progress. |
| `session.timeout.ms` | Time the coordinator waits for a heartbeat before considering the consumer inactive. |
| `heartbeat.interval.ms` | Consumer group heartbeat interval; must align with session timeout. |
| `max.partition.fetch.bytes` | Fetch data limit per partition in a single request per client config. |
| `fetch.max.bytes` | Total fetch data limit in a single request per client config. |
| `auto.offset.reset` | Starting policy when the group has no valid offset or old offsets are no longer available. |

### 4.1. `max.poll.records`

`max.poll.records` limits the maximum number of records returned in a single `poll` call. It is not a limit on the total bytes the broker sends over the network; fetch size is also governed by other fetch configurations.

Example:

~~~properties
max.poll.records=100
~~~

The consumer receives at most 100 records in one poll. If processing each record takes an average of 50 ms and 100 records are processed sequentially, processing alone can take around 5 seconds, not counting database, network, and commit overhead.

When choosing `max.poll.records`, measure batch processing time under high load, not just the average time for a single record.

### 4.2. `max.poll.interval.ms`

`max.poll.interval.ms` limits the time between calls to `poll()`. If the application takes too long to process a batch before calling `poll` again, the consumer may exceed the threshold and leave the group. Partitions may then be assigned to another consumer.

Example:

~~~properties
max.poll.interval.ms=300000
max.poll.records=100
~~~

The value 300,000 ms corresponds to 5 minutes in this example. This is not a universal recommendation for all applications; tune it based on batch processing time and SLAs.

If processing time frequently approaches or exceeds the limit, you can:

- Reduce `max.poll.records` so each batch is smaller.
- Optimize record processing or reduce wait times on dependent services.
- Use a worker pool while continuing to poll and bounding the number of in-flight tasks.
- Adjust `max.poll.interval.ms` if long processing time is intentional and rebalance risks have been evaluated.

Simply increasing `max.poll.interval.ms` does not fix stuck workers, uncontrolled processing, or unbounded backlog growth.

### 4.3. `session.timeout.ms` Differs from `max.poll.interval.ms`

These two configurations address two different situations:

- **`session.timeout.ms`:** the coordinator uses heartbeats to detect a consumer that is no longer alive.
- **`max.poll.interval.ms`:** limits how long the application goes without calling `poll`, reflecting that the consumer is no longer making processing progress.

The internal heartbeat thread may continue sending heartbeats while the application is processing a batch. Yet if the application does not call `poll` for longer than `max.poll.interval.ms`, the consumer can still leave the group. Therefore, successful heartbeats do not mean the poll loop is healthy.

### 4.4. `enable.auto.commit`

With `enable.auto.commit=true`, the Kafka client automatically commits offsets on a configured interval. This approach is simple, but may be unsuitable when business processing takes significant time.

Example risk:

1. Consumer polls and receives a batch of records.
2. Application has processed only part of the batch.
3. The batch's offset gets committed by the auto-commit mechanism.
4. Application stops before processing the remaining records.
5. Upon restart, the consumer may resume after the committed records and skip the unfinished business work.

For applications that need to control commit timing based on processing outcomes, usually set:

~~~properties
enable.auto.commit=false
~~~

Then, the application explicitly commits once processing completes safely.

## 5. Building a Basic Poll Loop with Manual Commit

The example below processes records sequentially on the consumer thread. The consumer commits only after the entire batch has been processed successfully.

~~~java
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;

public class OrdersConsumer {

    public static void main(String[] args) {
        Properties properties = new Properties();

        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "orders-service"
        );
        properties.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );
        properties.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
            "earliest"
        );
        properties.put(
            ConsumerConfig.MAX_POLL_RECORDS_CONFIG,
            100
        );
        properties.put(
            ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG,
            300000
        );

        AtomicBoolean running = new AtomicBoolean(true);

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(properties)) {

            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                running.set(false);
                consumer.wakeup();
            }));

            consumer.subscribe(List.of("orders"));

            try {
                while (running.get()) {
                    ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofSeconds(1));

                    if (records.isEmpty()) {
                        continue;
                    }

                    for (ConsumerRecord<String, String> record : records) {
                        process(record);

                        System.out.printf(
                            "topic=%s partition=%d offset=%d key=%s%n",
                            record.topic(),
                            record.partition(),
                            record.offset(),
                            record.key()
                        );
                    }

                    // Commit only after the entire batch is processed successfully.
                    consumer.commitSync();
                }
            } catch (WakeupException exception) {
                if (running.get()) {
                    throw exception;
                }
            }
        } catch (Exception exception) {
            // Log and forward error to the application's monitoring mechanism.
            exception.printStackTrace();
        }
    }

    private static void process(ConsumerRecord<String, String> record) {
        // Execute business logic, e.g., update order status.
        // If processing fails, throw an exception so the batch is not committed.
    }
}
~~~

In this example:

- The consumer is created and used on the main thread.
- The shutdown hook only calls `wakeup()` and updates the stop flag.
- `poll()` fetches a batch of records.
- `process()` handles records sequentially.
- `commitSync()` is called only after the entire batch completes.
- If `process()` throws an exception, `commitSync()` does not run and uncommitted offsets can be read again after restart.
- `try-with-resources` closes the consumer when exiting the loop.

This is an at-least-once processing pattern at the consumer offset level. If a record updates the database successfully but the application stops before committing, the record may be redelivered. Therefore, business operations should be idempotent or have deduplication.

In a real application, replace exception handling with logging, retries, a dead-letter topic, or stopping the consumer per your designed policy. Do not catch and ignore an exception while still committing the whole batch if a faulty record was not processed.

## 6. Offset Commit: The Next Position to Read

When committing offsets, the consumer generally commits **the next position to read**, not the offset of the last processed record.

Example:

~~~text
Partition 0:
Offset 10 -> processed
Offset 11 -> processed
Offset 12 -> processed

Committed offset = 13
~~~

If committing per record using `OffsetAndMetadata`, the value to commit is typically `record.offset() + 1`.

~~~java
TopicPartition partition =
    new TopicPartition(record.topic(), record.partition());

OffsetAndMetadata nextOffset =
    new OffsetAndMetadata(record.offset() + 1);

consumer.commitSync(Map.of(partition, nextOffset));
~~~

This snippet requires importing `TopicPartition` and `OffsetAndMetadata`. Use per-record commits only when that record has been processed successfully and no earlier record in the same partition is still pending.

### 6.1. `commitSync` and `commitAsync`

| Method | Characteristics | When to Consider |
|---|---|---|
| `commitSync()` | Waits for broker confirmation; errors can be reported immediately at the call site. | When progress control and commit confirmation are needed before continuing. |
| `commitAsync()` | Sends commit asynchronously; callback receives the result later. | When reducing wait time in the poll loop and an appropriate error-handling strategy exists. |

`commitSync()` is simple to learn and makes commit points easy to identify. However, it can make the poll loop wait on the network. `commitAsync()` should not be used by firing arbitrary commits and ignoring errors; callbacks and commit ordering must be managed so an older commit does not overwrite newer progress.

A common pattern is using `commitAsync()` on the normal path and `commitSync()` during shutdown or before partitions are revoked. Ensure you do not commit offsets past processed records.

## 7. Rebalances and `ConsumerRebalanceListener`

Consumer groups divide partitions among consumers. When a consumer joins, leaves the group, or cluster assignments change, Kafka may perform a rebalance.

During a rebalance:

- A consumer may have some partitions revoked.
- Partitions may be assigned to another consumer.
- The consumer must stop processing work belonging to partitions it no longer owns.
- Offsets of processed records need to be committed at the right time if using manual commits.
- Partition-bound resources such as buffers or local state need to be released or handed off.

Kafka provides **ConsumerRebalanceListener** so applications can react when partitions are revoked or assigned.

### 7.1. Registering Callbacks

~~~java
consumer.subscribe(
    List.of("orders"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(
            Collection<TopicPartition> partitions
        ) {
            // Complete/commit safe progress before losing assignment.
            consumer.commitSync();
        }

        @Override
        public void onPartitionsAssigned(
            Collection<TopicPartition> partitions
        ) {
            for (TopicPartition partition : partitions) {
                System.out.printf(
                    "Assigned %s-%d%n",
                    partition.topic(),
                    partition.partition()
                );
            }
        }
    }
);
~~~

The example above assumes the application processes the entire batch synchronously before calling the next `poll`. In this model, when the revoke callback runs, records from the previous poll have already been processed and periodically committed.

If processing asynchronously, you cannot mechanically call `commitSync()` in the callback. You must commit only offsets whose processing is complete, wait for or cancel work belonging to revoked partitions, and prevent old workers from writing results after the partition has been handed to another consumer.

### 7.2. `onPartitionsRevoked` and `onPartitionsAssigned`

- **`onPartitionsRevoked`:** called when the consumer is about to lose some partitions during a rebalance. This is the appropriate time to commit safely processed progress and release partition-bound resources.
- **`onPartitionsAssigned`:** called when the consumer receives partitions. The application can initialize local state or restore needed data.

Callbacks are invoked on the thread performing `poll`. Do not spawn another thread to call the consumer from inside the callback.

### 7.3. Rebalances Can Cause Duplicate Processing

Suppose consumer A processes record offset 50 without committing yet. The partition is revoked and assigned to consumer B. Consumer B resumes from the previously committed offset and may read offset 50 again.

This is normal at-least-once behavior. The application must design processing to be idempotent and not assume `process()` is called only once per record.

## 8. Processing Time Limits in the Poll Loop

If processing synchronously on the consumer thread, total batch processing time must be short enough that the next poll occurs before `max.poll.interval.ms`.

Suppose:

- `max.poll.records` = 100.
- Average processing time per record = 100 ms.
- Sequential processing.

Batch processing time may take around 10 seconds, excluding database, API, commit, and other calls. If some records have unusually high latency, the batch can take significantly longer.

Measure these metrics:

- Records per poll.
- Poll duration.
- Processing time per record and per batch.
- Commit duration.
- Maximum time between two polls.
- Rebalance count and reasons.
- Consumer lag per partition.

If batches take too long, you can reduce `max.poll.records` or move heavy processing to a worker pool. However, moving work to a worker pool introduces the problem of controlling offsets and ordering.

## 9. When Should You Use a Worker Pool?

Sequential processing on the consumer thread makes ordering and safe commits easy, but may underutilize CPU or I/O when record processing takes time.

A worker pool can be useful when:

- Record processing is independent and can run in parallel.
- Tasks are mostly I/O-bound, such as service calls or data queries.
- Required throughput exceeds sequential processing capacity.
- The application can control the number of running tasks and completion progress.

However, do not push records into an unbounded executor and keep polling indefinitely. If workers process slower than records arrive, the queue will grow continuously, memory will be exhausted, and the consumer may commit incorrect progress.

### 9.1. Consumer Thread and Worker Pool Architecture

~~~mermaid
flowchart LR
    K[(Kafka partitions)] --> C[Consumer owner thread]
    C --> P[poll]
    P --> Q[Bounded work queue]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    W1 --> R[Completion queue]
    W2 --> R
    W3 --> R
    R --> C
    C --> O[Commit contiguous offsets]
~~~

Owner thread:

1. Polls records from Kafka.
2. Checks worker pool capacity.
3. Enqueues records with topic-partition-offset metadata into a bounded queue.
4. Continues polling at a proper pace to keep the group active.
5. Receives completion notifications from workers.
6. Updates processing progress per partition.
7. Commits only safe offsets.

Worker thread:

1. Receives an assigned record.
2. Executes business logic.
3. Returns success/failure result along with topic-partition-offset.
4. Does not call `KafkaConsumer`.

### 9.2. Commit by Completion Order, Not Highest Offset

Suppose a partition has three records:

~~~text
Offset 10 -> Worker A is processing
Offset 11 -> Worker B has finished
Offset 12 -> Worker C has finished
~~~

If the application commits offset 13 just because workers B and C finished, the consumer may skip offset 10 after a restart even though that record was never processed.

For each partition, commit only up to the position immediately following **the contiguous sequence of records that have completed from the start**.

In the example:

- Offsets 11 and 12 are done.
- Offset 10 is not done.
- The safe position still has not passed offset 10.

Once offset 10 completes, the application can commit offset 13 if 10, 11, and 12 are all complete.

This rule is critical when a worker pool processes in parallel. Committing the highest completed offset does not guarantee lower offsets have also finished.

### 9.3. Preserving Ordering per Partition

Kafka guarantees record order within a partition. However, if the application dispatches records of the same partition to multiple independent workers, completion times can invert the order.

Example:

~~~text
Partition 0:
Offset 20 -> UpdateBalance(account-1)
Offset 21 -> Withdraw(account-1)
~~~

If offset 21 finishes before offset 20, business state can become incorrect even though Kafka delivered the records in order.

Ways to handle this:

- Process sequentially per partition.
- Use a dedicated worker lane for each partition.
- Route records for the same entity by key to the same sequential processing stream.
- Manage completion order and commit only contiguous offset sequences.

Do not arbitrarily increase worker count when events have business ordering dependencies.

## 10. Backpressure Using `pause` and `resume`

If the worker pool is full, the consumer can pause receiving records from certain partitions with **pause()**. Once workers finish and the queue drains, the consumer calls **resume()** to resume fetching records.

Example:

~~~java
Set<TopicPartition> assigned =
    consumer.assignment();

if (workQueue.remainingCapacity() == 0) {
    consumer.pause(assigned);
} else if (!assigned.isEmpty()) {
    consumer.resume(assigned);
}

ConsumerRecords<String, String> records =
    consumer.poll(Duration.ofMillis(500));
~~~

This example illustrates the idea; in a real application, you must also account for records already received in the current poll, running tasks, and queue limits. Do not just check `remainingCapacity` and ignore that multiple records in one batch could overflow the queue.

Principles:

- The work queue should be bounded.
- `pause`/`resume` must be called on the consumer owner thread.
- Keep calling `poll()` even while partitions are paused so the consumer maintains group membership.
- Resume partitions only when processing capacity is ready.
- Do not pause indefinitely without timeout or monitoring mechanisms.
- When a rebalance revokes partitions, safely cancel or handle remaining work for those partitions.

`pause()` does not clear assignments and does not commit offsets. It only tells the consumer to temporarily stop receiving new records from the paused partitions.

## 11. `subscribe()` and `assign()`

Kafka Consumer has two ways to receive partitions:

| Approach | Mechanism | When to Use |
|---|---|---|
| `subscribe(topics)` | Consumer joins group coordination and Kafka distributes partitions | Most standard consumer group applications. |
| `assign(partitions)` | Application specifies partitions directly | Cases needing manual assignment control or deploying independent consumers. |

With `subscribe()`, the consumer must poll to complete group coordination and receive assignments. Rebalances can occur when group membership changes.

With `assign()`, the application manages partitions itself; there is no automatic group rebalance for that assignment. Understand the responsibility of managing progress and avoid having two consumers process the same partition without a coordination mechanism.

Do not interleave `subscribe()` and `assign()` arbitrarily on the same consumer. Choose one clear assignment model for the consumer lifecycle.

## 12. Shutting Down the Consumer Properly

When the application stops, the consumer must exit the poll loop and close resources.

A proper sequence:

1. Control thread updates the stop flag.
2. Call `consumer.wakeup()` to wake up a waiting poll.
3. Consumer owner thread catches `WakeupException`.
4. If the application is shutting down, exit the loop.
5. Close the consumer on the owner thread via `close(Duration)`.
6. Finalize other resources in the designed order.

Do not call `close()` concurrently from a shutdown hook while the owner thread is polling. Use `wakeup()` to signal, then let the owner thread close the consumer itself.

If a worker pool is present, shutdown also needs to specify:

- Stop accepting new records.
- Wait for already dispatched work to finish within a time limit.
- Commit safely processed offsets.
- Do not commit unfinished work.
- Shut down the executor and consumer in the right order.

## 13. The Poll Loop in Spring Kafka

When using Spring Kafka with **@KafkaListener**, the framework manages `KafkaConsumer` and the poll loop inside the listener container.

Example:

~~~java
@Component
public class OrderListener {

    @KafkaListener(
        topics = "orders",
        groupId = "orders-service"
    )
    public void onMessage(
        String message,
        @Header(KafkaHeaders.RECEIVED_PARTITION) int partition,
        @Header(KafkaHeaders.OFFSET) long offset
    ) {
        System.out.printf(
            "partition=%d offset=%d message=%s%n",
            partition,
            offset,
            message
        );

        // Execute business logic.
    }
}
~~~

In this model:

- The listener container creates and manages the consumer.
- The container calls `poll` according to configuration.
- The listener is invoked when a record or batch arrives.
- The container manages commits according to `AckMode` and listener configuration.
- The application must understand Spring Kafka's acknowledgement and error handler mechanisms.

Do not create another poll loop or directly call the listener container's internal consumer. When using `@KafkaListener`, configure concurrency, `AckMode`, error handlers, and retries through Spring Kafka's mechanisms.

If the listener hands off work to an asynchronous executor, use an appropriate acknowledgement mechanism and ensure commits do not happen before processing finishes. Never assume that returning immediately after submitting a task means the business operation has succeeded.

## 14. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer rebalances continuously | Batch processing too slow, consumer restarts, or heartbeat/session timeout. | Check `max.poll.interval.ms`, `session.timeout.ms`, poll duration, and broker/client logs. |
| `CommitFailedException` | Partition was revoked or group generation is no longer valid when committing. | Check rebalances, processing time, and commit on the owner thread. |
| `WakeupException` during shutdown | Another thread called `wakeup()` to wake poll. | Ignore only when the application is shutting down; otherwise handle as an error. |
| Duplicate records after restart | Records were processed but offsets were not committed. | Design idempotent consumers and commit after processing. |
| Records skipped after restart | Offsets were committed before processing completed. | Disable auto commit and control commits manually. |
| Consumer lag grows despite low CPU | Consumer waiting on database/API, polling too slowly, or partition bottleneck. | Measure processing time, check dependencies, worker queue, and partition assignments. |
| `OutOfMemoryError` with worker pool | Unbounded queue or fetching records faster than processing. | Use bounded queue, `pause`/`resume`, and limit in-flight tasks. |
| Incorrect business ordering | Workers processing in parallel finish same-partition records out of order. | Process sequentially per partition/key or track sequence and completed offsets. |

## 15. Poll Loop Design Checklist

Before deploying a consumer to production, verify:

1. Is `KafkaConsumer` owned by a single thread?
2. Are all `poll`, `commit`, `pause`, `resume`, and `close` calls on the owner thread?
3. Does `enable.auto.commit` match how records are processed?
4. Does `max.poll.records` fit the batch processing time?
5. Is the time between polls lower than `max.poll.interval.ms`?
6. Are `session.timeout.ms` and `heartbeat.interval.ms` appropriate for the group configuration?
7. Does `ConsumerRebalanceListener` handle partition revocation/assignment properly?
8. Are offsets committed only after their corresponding records succeed?
9. If a worker pool is used, are there a bounded queue and backpressure?
10. Do commits preserve contiguous order per partition?
11. Does the consumer handle duplicates via idempotency?
12. Does shutdown use `wakeup()` and `close()` on the proper thread?
13. Are there metrics for poll latency, processing latency, commit latency, rebalances, and consumer lag?

## 16. Practice Exercises

### Exercise 1: Write a Basic Consumer Poll Loop

Create topic **orders-lab** and write a Java consumer:

- `group.id` is `orders-lab-reader`.
- `enable.auto.commit=false`.
- `max.poll.records=20`.
- Poll each time with a 1-second timeout.
- Print topic, partition, offset, key, and value.
- Commit synchronously after the entire batch succeeds.
- Stop the application with Ctrl+C and close the consumer safely.

### Exercise 2: Observe `max.poll.interval.ms`

1. Configure a small `max.poll.interval.ms` in a lab environment.
2. Add a simulated wait inside `process()`.
3. Send a batch large enough for processing time to exceed the threshold.
4. Observe rebalances and commit failures.
5. Reduce `max.poll.records` or optimize processing.
6. Run again and compare.

Do not use this experimental configuration on production consumers.

### Exercise 3: Test Rebalance Callbacks

1. Run two consumers in the same group.
2. Observe `onPartitionsAssigned` and `onPartitionsRevoked`.
3. Stop one consumer.
4. Observe partitions being reassigned.
5. Check committed offsets and records that may be read again.
6. Explain why a rebalance can lead to duplicates if a batch has not been committed.

### Exercise 4: Organize a Safe Worker Pool

1. Create a bounded queue and a fixed-size worker pool.
2. Consumer owner thread polls and dispatches records to workers.
3. Workers only process data and send results back to a completion queue.
4. Consumer owner thread tracks completion progress per partition.
5. Commit offsets only when all preceding records in the partition are done.
6. Make a lower-offset record process slower than a higher-offset record and verify the consumer does not commit past the gap.

## 17. Self-Check Questions

1. Why must `poll()` be called regularly even when the consumer receives no records?
2. Is `KafkaConsumer` thread-safe? Which method is the exception allowed to be called from another thread?
3. What does `max.poll.records` limit?
4. How does `max.poll.interval.ms` differ from `session.timeout.ms`?
5. Why can auto commit lose business progress when batches take a long time to process?
6. Why is the committed offset typically the offset of the next record to read?
7. In what situations is `ConsumerRebalanceListener` called?
8. Why should worker threads not call `commitSync()` directly?
9. If offsets 11 and 12 are complete but offset 10 is not, can the consumer commit 13?
10. Does `pause()` replace calling `poll()`?
11. Why does a worker pool need a bounded queue?
12. How do you shut down a consumer without calling `close()` from another thread?
13. When using `@KafkaListener`, which component manages the poll loop?
14. How do you preserve business ordering during parallel processing?

## Conclusion

The poll loop is the control center of a Java Kafka Consumer. A consumer needs to call `poll` regularly to receive records and maintain consumer group progress. `KafkaConsumer` is not thread-safe, so a single owner thread must manage `poll`, `commit`, assignments, `pause`/`resume`, and `close`; other threads should only send `wakeup` signals or process handed-off work.

Sequential processing simplifies ordering and offset commits. When using a worker pool, the application needs a bounded queue, backpressure, and per-partition completion tracking. Commit only up to the next offset after a contiguously completed record sequence, never past unfinished records.

Mastering the responsibilities of the poll loop keeps consumers stable across rebalances, restarts, slow processing, and load spikes. It is the foundation for implementing retries, idempotency, manual commits, and asynchronous processing patterns in Java/Spring Kafka.

## Key Terms

| Term | Meaning |
|---|---|
| `poll()` | Fetches records and participates in consumer group coordination. |
| `KafkaConsumer` | Client that reads records from Kafka; not thread-safe. |
| Owner thread | Single thread managing `KafkaConsumer` operations. |
| `max.poll.records` | Maximum number of records returned in a single poll. |
| `max.poll.interval.ms` | Maximum time allowed between two polls. |
| `session.timeout.ms` | Time the coordinator waits for a heartbeat before considering the consumer inactive. |
| `commitSync()` | Commits offsets and waits for broker confirmation. |
| `commitAsync()` | Sends an offset commit request asynchronously. |
| `ConsumerRebalanceListener` | Callback handling partition revocation and assignment. |
| `pause()`/`resume()` | Temporarily pauses or resumes receiving records from partitions. |
| Backpressure | Throttling data intake rate to match processing capacity. |
| Bounded queue | Queue with a fixed capacity limit to control backlog. |
| `WakeupException` | Exception raised when `consumer.wakeup()` wakes a `poll` call. |
