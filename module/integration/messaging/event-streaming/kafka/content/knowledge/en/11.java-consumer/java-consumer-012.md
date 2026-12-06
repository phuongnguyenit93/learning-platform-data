# Multi-Threading Models and Thread-Safety Boundaries of KafkaConsumer

## Objectives

`KafkaConsumer` in the Kafka Java client is not designed for multiple threads to call APIs concurrently on a single instance. If multiple threads simultaneously call `poll()`, `commitSync()`, `seek()`, or modify subscriptions, the consumer can enter an undefined state and the application becomes prone to hard-to-reproduce bugs. To scale parallel processing, you must choose a clear consumer ownership model and coordinate offsets, partitions, and thread lifecycles.

After this lesson, you will be able to:

- Explain the thread-safety limits of `KafkaConsumer` and the `wakeup()` exception.
- Compare the consumer-per-thread model with the single-poll-thread plus worker-pool model.
- Design backpressure using bounded queues, `pause()`, and `resume()`.
- Ensure offsets are committed only for completed records in safe per-partition order.
- Handle rebalances while workers still have running tasks.
- Configure `max.poll.records`, `max.poll.interval.ms`, and consumer counts appropriately.
- Understand how Spring Kafka manages concurrency and consumer threads.

## 1. Why Is `KafkaConsumer` Not Thread-Safe?

A `KafkaConsumer` instance manages tightly coupled internal state: subscriptions, partition assignments, per-partition reading positions, heartbeat/group membership, network client, fetch buffers, and commit state. APIs such as `poll()`, `subscribe()`, `seek()`, and `commitSync()` concurrently read and mutate this state.

`KafkaConsumer` is therefore designed around a single-owner-thread model. Throughout its lifetime, only the consumer-owning thread may call standard APIs on that instance. Kafka documentation notes one important exception: `wakeup()` can be called from another thread to wake up a consumer waiting inside `poll()`.

APIs that must be called from the owning thread include:

- `poll()` and `subscribe()`.
- `assign()`, `unsubscribe()`, and `assignment()`.
- `commitSync()`, `commitAsync()`, and committed-offset lookup operations.
- `seek()`, `position()`, `pause()`, and `resume()`.
- `close()` and consumer lifecycle management calls.

Do not share one `KafkaConsumer` across multiple threads and wrap calls in `synchronized` as a default workaround. Locking serializes calls yet still makes architecture hard to reason about, risks deadlocks, and fails to clarify which thread owns polling, rebalancing, or committing.

```mermaid
flowchart TD
    A[KafkaConsumer instance] --> B[Subscription and assignment]
    A --> C[Position and offset]
    A --> D[Network / fetch state]
    A --> E[Group membership]
    T[Single owner thread] -->|poll / commit / seek / pause / resume| A
    X[Shutdown thread] -->|"wakeup() - thread-safe exception"| A
```

### 1.1. The `wakeup()` Exception

`wakeup()` is designed so another thread can request the consumer to exit a blocking operation, usually `poll()`. When awakened, the waiting call throws `WakeupException`. The consumer-owning thread catches the exception and decides whether to stop the loop or continue running.

`wakeup()` is not a way for another thread to arbitrarily issue `commit`, `seek`, or `close`. It only wakes up the consumer. After the poll thread wakes, the poll thread itself performs the remaining operations.

### 1.2. Why Does Concurrent Calling Easily Cause Errors?

For instance, one thread calls `poll()` and updates reading positions while another thread calls `seek()` to rewind a partition or `commitSync()` to confirm offsets. Both operations may observe state at inconsistent moments. During a rebalance, assignments can also shift while another thread is operating on stale state.

Common consequences:

- Exceptions stating the consumer is already in use by another thread.
- Committing offsets that do not match actually processed records.
- Losing processing order within a partition.
- Old-partition tasks continuing to run after the partition was assigned to another consumer.
- Hung shutdowns due to one thread waiting on another thread holding consumer state.

## 2. Two Common Multi-Threading Models

There are two common approaches. Both preserve the principle that each consumer has only one owning thread.

| Criterion | One Consumer per Thread | One Poll Thread + Worker Pool |
|---|---|---|
| Consumer instance | Each thread owns its own instance | One poll thread owns the consumer; workers never call consumer APIs |
| Parallelism | Kafka distributes partitions across consumers in the group | Application distributes polled records to workers |
| Ordering | Easy to preserve order if each consumer processes sequentially | Must coordinate completion order per partition |
| Offset commit | Can commit after processing on the consumer thread | Poll thread commits based on completion notifications from workers |
| Backpressure | Often natural via poll/processing speed | Must bound queues and `pause`/`resume` partitions |
| Rebalance | Consumer handles it within its own poll lifecycle | Must coordinate partition revocation with running workers |
| Complexity | Lower | Higher, though decouples polling from processing |
| Suitable for | Tasks processed sequentially per partition | Work needing a worker pool and uneven processing times |

Neither model is automatically faster in every situation. Choose based on ordering requirements, task duration, partition count, offset control needs, and the operational complexity your team can maintain.

## 3. One-Consumer-per-Thread Model

This is the straightforward way to scale consumers: create a dedicated `KafkaConsumer` per thread. Consumers share the same `group.id`, so the Kafka group coordinator distributes topic partitions across consumer members. Each thread interacts only with the consumer it owns.

```mermaid
flowchart TB
    G[Consumer group: order-workers]
    G --> C1[Thread 1\nKafkaConsumer 1]
    G --> C2[Thread 2\nKafkaConsumer 2]
    G --> C3[Thread 3\nKafkaConsumer 3]
    C1 --> P0[Partition 0, 3]
    C2 --> P1[Partition 1, 4]
    C3 --> P2[Partition 2, 5]
```

Each consumer polls, processes records, and commits offsets independently. If one consumer thread stops, a group rebalance hands its partitions to remaining or new members.

### 3.1. Example Creating a Consumer per Thread

```java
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

public final class ConsumerWorker implements Runnable {
    private final KafkaConsumer<String, String> consumer;
    private final AtomicBoolean running = new AtomicBoolean(true);

    public ConsumerWorker(String bootstrapServers, String groupId) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        this.consumer = new KafkaConsumer<>(props);
    }

    @Override
    public void run() {
        try (consumer) {
            consumer.subscribe(List.of("orders"));

            while (running.get()) {
                try {
                    ConsumerRecords<String, String> records =
                            consumer.poll(Duration.ofMillis(250));

                    for (ConsumerRecord<String, String> record : records) {
                        process(record);
                    }

                    // Commit after all records of this poll succeed.
                    consumer.commitSync();
                } catch (WakeupException e) {
                    if (running.get()) {
                        throw e;
                    }
                    // Shutdown requested wakeup: exit loop cleanly.
                }
            }
        }
    }

    public void shutdown() {
        running.set(false);
        consumer.wakeup(); // Safe to call from shutdown thread.
    }

    private void process(ConsumerRecord<String, String> record) {
        System.out.printf("topic=%s partition=%d offset=%d key=%s value=%s%n",
                record.topic(), record.partition(), record.offset(),
                record.key(), record.value());
        // Execute business processing here.
    }
}
```

In this example, `shutdown()` only flips the flag and calls `wakeup()`. The consumer is still closed inside `run()` via `try-with-resources`, meaning the owning thread executes `close()`. If `process()` throws an error, the loop stops before `commitSync()`; uncommitted records can be re-read when the application recovers.

### 3.2. Starting Multiple Workers

```java
int workerCount = 3;
ExecutorService executor = Executors.newFixedThreadPool(workerCount);
List<ConsumerWorker> workers = new ArrayList<>();

for (int i = 0; i < workerCount; i++) {
    ConsumerWorker worker = new ConsumerWorker(
            "localhost:9092,localhost:9093,localhost:9094",
            "order-workers");
    workers.add(worker);
    executor.submit(worker);
}
```

When the application shuts down, call `shutdown()` on each worker to wake polling, then wait for the executor to terminate within an appropriate timeout. Lifecycle management should retain `Future` handles or use shutdown coordination to detect workers that fail to stop on time.

### 3.3. Thread Count Limit

Do not create more consumer threads than partition capacity arbitrarily. Within a group, each partition is assigned to at most one member at a time. If a topic has six partitions and you start ten consumers, at least four consumers will receive no partitions.

Having more consumers than partitions adds connections, heartbeats, and management overhead without increasing topic read parallelism. When higher throughput is needed, evaluate partition count, processing time, and broker resources before adding more consumers.

## 4. Single-Poll-Thread and Worker-Pool Model

In this model, only one thread calls `KafkaConsumer` APIs. That thread polls records and dispatches tasks to a worker pool for parallel processing. Workers receive record data and execute business logic, but must never call `poll()`, `commitSync()`, `seek()`, `pause()`, or any standard consumer API.

```mermaid
flowchart TB
    C[Poll thread\nSingle KafkaConsumer]
    C -->|Poll records| R[Group by partition]
    R --> Q[Bounded work queue]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    W1 --> D[Completion queue]
    W2 --> D
    W3 --> D
    D -->|Completion results| C
    C -->|Safe offset commit| K[Kafka coordinator]
```

This model leverages a worker pool to process different partitions concurrently. However, the application must solve three harder problems:

1. Prevent the worker queue from growing unboundedly when poll speed exceeds processing speed.
2. Commit offsets only when all preceding records in the partition have finished successfully.
3. When partitions are revoked, stop accepting new work and handle running tasks before losing partition ownership.

## 5. Backpressure Using Bounded Queues and `pause`/`resume`

If the poll thread keeps fetching records and pushing them into an unbounded queue, slow workers will cause the queue to grow forever. This leads to heap exhaustion, long GC pauses, increased processing latency, and eventually exceeding `max.poll.interval.ms`.

Use a bounded queue or semaphore to cap the number of pending records. When a partition has too many in-flight records, the poll thread calls `pause()` for that partition. Once workers finish and the queue drops below a low threshold, the poll thread calls `resume()`.

```mermaid
flowchart TD
    A[Poll records] --> B{Worker queue has capacity?}
    B -->|Yes| C[Dispatch record]
    B -->|No| D[Pause corresponding partition]
    C --> E[Worker processes]
    E --> F[Completion event]
    F --> G{Queue below resume threshold?}
    G -->|Not yet| H[Keep partition paused]
    G -->|Yes| I[Resume partition]
    H --> G
    I --> A
    D --> A
```

`pause()` and `resume()` must be called on the poll thread. A paused partition remains part of the consumer's assignment, only temporarily halting fetching new records from that partition. The poll thread must still keep calling `poll()` to handle heartbeats, rebalance callbacks, and other group events.

Never stop polling completely while workers process. If the interval between two `poll()` calls exceeds `max.poll.interval.ms`, the consumer may be considered stalled and the group will rebalance.

### 5.1. Pause/Resume Thresholds

Example threshold settings:

```text
MAX_IN_FLIGHT_PER_PARTITION = 100
RESUME_BELOW_PER_PARTITION = 40
```

When pending tasks for a partition reach 100, the poll thread pauses the partition. When pending tasks drop below 40, the poll thread resumes the partition. Using two distinct thresholds provides hysteresis, preventing rapid pause/resume oscillation around a single threshold.

Actual thresholds must reflect payload size, processing time, worker count, and heap budget. Do not count records alone if a single record can occupy significant memory.

## 6. Committing Offsets Safely During Parallel Processing

This is the easiest place to get the worker-pool pattern wrong.

Suppose a partition has records at offsets 10, 11, and 12. The poll thread dispatches all three records to three workers. The worker handling offset 12 finishes first, followed by offset 10, while offset 11 is still running.

If the application commits offset 13 as soon as worker 12 completes, Kafka may resume from offset 13 after a restart. Records 10 and 11 would be skipped despite not having finished. Therefore, never commit the highest completed offset while earlier records remain pending.

Commit only the position immediately after **the last contiguously completed record** in the partition's delivered order. Suppose the reading position before the batch was offset 10. When offset 12 finishes first, keep the commit at 10; do not commit 13. When offset 10 finishes, you can commit 11. When offset 11 finishes, you can advance the commit to 13 because 10, 11, and 12 are all complete.

Kafka offsets can have gaps due to control records, transaction filtering, or log compaction. Thus, a practical tracker should track the sequence of records delivered to the application per partition rather than assuming every integer offset appears. Once a prefix of delivered records completes, commit `offset + 1` of the last record in that prefix.

### 6.1. Completion Tracker Model

The poll thread can maintain an ordered queue per `TopicPartition`:

| Record | Worker Status | Can Commit Advance Past Record? |
|---|---|---|
| offset 10 | Completed | Yes |
| offset 11 | Processing | Not yet |
| offset 12 | Completed | Not yet, because preceding offset 11 is still pending |

When offset 11 finishes, the tracker removes consecutive completed entries from the head of the queue and updates the commit candidate to offset 13. Only then does the poll thread call `commitSync()` or `commitAsync()` with the per-partition offset map.

Note that **safe offset commits do not mean side-effect order was preserved**. If a worker processes offset 12 before offset 10, business state at the target system can still be corrupted out of order even though the tracker did not commit past offset 10. If event ordering within a partition matters, allow only one in-flight task per partition (or use a dedicated serial executor/queue per partition). Run in parallel only across partitions or across keys where business logic permits independent execution.

### 6.2. Explicit Offset Commit

```java
Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
offsets.put(partition, new OffsetAndMetadata(lastContiguousOffset + 1));

// Only the poll thread calls this API after receiving completion events.
consumer.commitSync(offsets);
```

This illustrates the commit operation; `lastContiguousOffset` must be determined by the completion tracker according to the order of delivered and completed records. Never take the highest offset across all workers and commit it directly.

### 6.3. At-Least-Once and Idempotency

If a worker updates the database but the application stops before committing the Kafka offset, the record may be read again. This is standard at-least-once behavior. The consumer must be idempotent, such as using a unique constraint on event ID or a transaction storing processed markers alongside business updates.

Committing offsets after processing prevents skipping unfinished records, but does not create exactly-once between Kafka and an arbitrary database. If tight coordination is needed, use Kafka transactions for Kafka-to-Kafka flows or design database transactions/idempotency.

## 7. Rebalances While Workers Still Have Running Tasks

With `subscribe()`, a Kafka group can rebalance when consumers join, leave, lose heartbeats, exceed `max.poll.interval.ms`, or partition topology changes. In the worker-pool pattern, rebalances require coordinating the poll thread with the worker pool.

When partitions are revoked, the poll thread must:

1. Stop dispatching new records for partitions about to be revoked.
2. Pause or mark those partitions as no longer accepting new work in application state.
3. Wait for running tasks to complete within a bounded timeout if policy allows.
4. Commit only offsets with a contiguously completed prefix while ownership still holds.
5. Clean up completion trackers, queues, and in-flight state for revoked partitions.

If workers cannot drain before the callback finishes, do not commit offsets for incomplete tasks. After the rebalance, the new consumer will re-read those records. Old tasks might still complete late, so business processing must be idempotent.

For partitions whose ownership is already lost (`onPartitionsLost` in supporting API versions), do not attempt to commit offsets as if ownership still held. Stop dispatching and handle late completions using idempotency policies.

### 7.1. `ConsumerRebalanceListener`

```java
consumer.subscribe(List.of("orders"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Invoked on the poll thread.
        // Stop dispatch, bounded-drain tasks, and commit completed prefixes.
        stopDispatch(partitions);
        drainCompletedTasks(partitions);
        commitCompletedOffsets(partitions);
        clearPartitionState(partitions);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        // Initialize trackers/queues for new assignment.
        initializePartitionState(partitions);
    }
});
```

`stopDispatch`, `drainCompletedTasks`, `commitCompletedOffsets`, `clearPartitionState`, and `initializePartitionState` are application logic, not Kafka APIs. Do not wait indefinitely for workers inside a rebalance callback because the callback runs on the poll thread and can stall the entire group during assignment transitions.

## 8. Tuning `max.poll.records` and `max.poll.interval.ms`

These two configurations directly affect consumers with slow processing or worker-pool dispatching.

| Configuration | Role | Impact |
|---|---|---|
| `max.poll.records` | Max records returned in one `poll()` | Caps batch size received by the application each call; does not limit total records stored by broker |
| `max.poll.interval.ms` | Max time between `poll()` calls before member is deemed stalled | If synchronous processing takes too long or poll thread blocks, group may rebalance |
| `session.timeout.ms` | Time coordinator waits for heartbeat before deeming member disconnected | Relates to liveness detection; distinct from poll-interval progress limit |
| `heartbeat.interval.ms` | Heartbeat cadence when client uses background heartbeat mechanism | Typically configured smaller than session timeout per version guidelines |

With synchronous processing on the consumer thread, estimate maximum processing time for the entire batch:

\[
T_{batch} \approx N_{records} \times T_{process,max}
\]

If batch time could exceed `max.poll.interval.ms`, reduce `max.poll.records`, optimize processing, or switch to a worker-pool model where the poll thread keeps polling. The formula is only a conservative estimate for sequential processing; actual load also depends on processing time distribution and I/O.

In the worker-pool pattern, the poll thread can continue calling `poll()` while workers execute. However, if the poll thread blocks pushing tasks into a full queue or waits too long draining workers, it still risks exceeding the poll interval. Therefore, queues must be bounded and dispatch blocking time must be controlled.

## 9. Spring Kafka and Concurrency

A Spring Kafka listener container manages `KafkaConsumer` lifecycles and poll loops. When `concurrency` is configured, the container creates multiple child consumers, each owning its own `KafkaConsumer`. These consumers join the group under `group.id` and receive partition assignments from Kafka.

Example:

```yaml
spring:
  kafka:
    consumer:
      bootstrap-servers: localhost:9092,localhost:9093,localhost:9094
      group-id: order-service
      enable-auto-commit: false
      auto-offset-reset: earliest
    listener:
      concurrency: 3
      ack-mode: record
```

Or via annotation:

```java
@KafkaListener(
        topics = "orders",
        groupId = "order-service",
        concurrency = "3"
)
public void handle(ConsumerRecord<String, String> record) {
    processOrder(record.value());
}
```

`concurrency=3` instructs the container to create three child consumers for that listener. It does not mean Spring shares one `KafkaConsumer` across three threads. How many children actually receive partitions depends on partition counts, subscriptions, and other members in the group.

### 9.1. Do Not Move `KafkaConsumer` Out of the Container

Inside `@KafkaListener`, process records in the listener or use the async listener mechanisms supported by your Spring Kafka version. Do not extract the `Consumer` from the listener and pass it to an arbitrary executor to call `poll`, `commit`, `seek`, or `pause` on another thread.

If using manual acknowledgment or asynchronous processing, understand container ack semantics, `AckMode`, `asyncAcks`, and commit ordering. With async listeners, Spring Kafka supports asynchronous return types in newer versions, but commit/retry and rebalance behavior must follow documentation for your exact version. Never assume calling `Acknowledgment.acknowledge()` arbitrarily from any thread is safe in all configurations.

### 9.2. When to Use Spring Concurrency?

Prefer listener container concurrency when the goal is increasing consumer members and distributing partitions across threads. Build a custom worker pool only when parallel processing inside a single consumer or specialized resource coordination is required; in that case, carefully design acks, offsets, and rebalances.

## 10. Example: Poll Thread Receiving Completions from Workers

The sample below illustrates ownership boundaries: only the poll thread calls consumer APIs; workers only process records and send completion events back. The tracker must be implemented according to the contiguous completion rule described above.

```java
record WorkItem(TopicPartition partition, long offset,
                String key, String value) {}

record WorkCompleted(TopicPartition partition, long offset,
                     Throwable error) {}

// Illustrative skeleton. Bound in-flight tasks and use bounded queues
// in real implementations.
BlockingQueue<WorkCompleted> completed = new LinkedBlockingQueue<>();
ThreadPoolExecutor workers = new ThreadPoolExecutor(
        4, 4, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(512));

// This loop runs exclusively on the poll thread.
while (running) {
    drainCompletionsAndAdvanceTrackers(completed);

    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(100));

    for (ConsumerRecord<String, String> record : records) {
        WorkItem item = new WorkItem(
                new TopicPartition(record.topic(), record.partition()),
                record.offset(), record.key(), record.value());

        // registerDispatched must record the item in partition order
        // before submit so completion cannot arrive before tracker state.
        registerDispatched(item);
        workers.submit(() -> {
            Throwable failure = null;
            try {
                processBusiness(item);
            } catch (Throwable t) {
                failure = t;
            }
            completed.offer(new WorkCompleted(
                    item.partition(), item.offset(), failure));
        });
    }

    drainCompletionsAndAdvanceTrackers(completed);
    commitOnlyContiguousCompletedOffsets(consumer);
}
```

`registerDispatched`, `drainCompletionsAndAdvanceTrackers`, `commitOnlyContiguousCompletedOffsets`, and `processBusiness` are illustrative logic that must be implemented. In production code:

- Cap total in-flight tasks; the completion queue above grows at most to the number of running/queued tasks if this limit is enforced. You can replace it with a bounded queue of capacity at least equal to the in-flight limit.
- Before polling/dispatching, track worker queue capacity and fetched-but-undispatched records. Pause partitions when capacity nears exhaustion; if a single poll returns more records than free slots, hold them in a bounded pending buffer rather than dropping records or submitting unboundedly.
- Handle `RejectedExecutionException` by keeping the record in a pending buffer and pausing the partition; never mark the record processed or drop it from the tracker.
- Do not catch `Throwable` and ignore it; classify business errors, system errors, and fatal errors according to policy.
- When a worker fails, do not mark the record as successfully completed. Use retries, partition pauses, or dead-letter flows per design.
- Only the poll thread calls commit and `pause`/`resume`.
- If side-effect ordering must be preserved, use a serial executor/queue per partition; the completion tracker only protects offset commits and does not serialize processing by itself.
- On shutdown/rebalance, stop submitting new tasks and perform bounded completion handling for running tasks.

## 11. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `KafkaConsumer is not safe for multi-threaded access` | Multiple threads calling APIs on the same consumer | One thread owns the consumer; other threads only signal via queues or `wakeup()` |
| Consumer rebalances during slow processing | Time between polls exceeds `max.poll.interval.ms` | Shrink batches, optimize processing, or separate poll thread from workers |
| Heap grows continuously | Polling faster than workers, unbounded queue | Use bounded queues, limit in-flight tasks, and `pause`/`resume` |
| Offsets skip unfinished records | Committing highest completed offset instead of completed prefix | Track completion per partition and commit contiguous prefix |
| Records in same partition processed out of order | Multiple workers processing the same partition concurrently | Serialize per partition or use completion tracker and enforce business order |
| Duplicate processing after rebalance | Worker caused side effect before offset was committed | Design idempotent consumers and commit after successful processing |
| Old worker keeps writing after partition revoked | Tasks not drained/fenced on rebalance | Stop dispatch, bounded-drain, use idempotency or fencing at target system |
| Shutdown hangs in poll | Poll thread not woken up | Call `wakeup()` from shutdown thread and let owner thread close consumer |
| Spring listener shares `Consumer` across executor | Passing `Consumer` object off the container thread | Use listener container concurrency or supported async listeners |

## 12. Multi-Threading Design Checklist

- [ ] Each `KafkaConsumer` has exactly one owning thread.
- [ ] Only the owning thread calls `poll`, commit, `seek`, `pause`, `resume`, `subscribe`, and `close`.
- [ ] Other threads only use `wakeup()` to wake the poll thread on shutdown.
- [ ] Consumer thread count matches partition counts and cluster resources.
- [ ] `max.poll.records` and `max.poll.interval.ms` fit processing durations.
- [ ] Worker queues are bounded and have backpressure.
- [ ] Poll thread continues polling while partitions are paused.
- [ ] Offsets commit by contiguously completed prefix per partition.
- [ ] Rebalances stop dispatch, bounded-drain tasks, and clean partition state.
- [ ] Workers may finish late after revocation; side effects must be idempotent/fenced.
- [ ] Spring Kafka concurrency uses separate container-managed consumer instances.
- [ ] Metrics exist for poll latency, processing time, in-flight count, queue depth, rebalances, and commit failures.

## 13. Self-Check Questions

1. Why is `KafkaConsumer` not thread-safe? Which APIs may only be called from the owner thread?
2. Why is `wakeup()` an exception, and why is `close()` not the way to shut down from another thread?
3. How does the one-consumer-per-thread model preserve thread safety?
4. In the poll-thread/worker-pool pattern, why must workers never call `commitSync()`?
5. If offset 12 finishes before offsets 10 and 11, can the consumer commit 13 immediately? Why or why not?
6. Why must a completion tracker follow the order of delivered records instead of assuming every consecutive offset integer appears?
7. How does `pause()` differ from `unsubscribe()`? Why must you keep calling `poll()` while partitions are paused?
8. What happens if the poll thread blocks for longer than `max.poll.interval.ms`?
9. When a partition is revoked while workers are still processing, what must the application do regarding offsets and side effects?
10. Does Spring Kafka `concurrency=3` create three threads sharing one consumer or three separate consumer instances?

## References

- [Apache Kafka — KafkaConsumer API](https://kafka.apache.org/documentation/#consumerapi): thread safety, `wakeup()`, poll, `pause`/`resume`, commits, and rebalance listeners.
- [Apache Kafka — Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs): `max.poll.records`, `max.poll.interval.ms`, heartbeats, and session timeouts.
- [Apache Kafka — Consumer Design](https://kafka.apache.org/documentation/#design_consumerposition): reading positions, committed offsets, and reprocessing semantics.
- [Spring for Apache Kafka — Message Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html): listener concurrency, child containers, acknowledgments, and consumer management.
- [Spring for Apache Kafka — Asynchronous Listener Return Types](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/async-returns.html): support for async listener processing and how containers coordinate acknowledgments.

> Increasing thread count helps only when partitions, worker capacity, and offset commit logic are designed accordingly. Keeping one owner thread per `KafkaConsumer` is the most important safety boundary; all parallel processing must be coordinated outside the consumer instance.
