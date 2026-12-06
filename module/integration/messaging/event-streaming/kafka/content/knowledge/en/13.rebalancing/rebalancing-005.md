# ConsumerRebalanceListener and Revocation/Assignment Callbacks

In Kafka, a consumer group divides read ownership of topic partitions among active consumers. When members join or leave the group, subscriptions change, or the coordinator needs to redistribute partitions, Kafka performs a **rebalance**. During that time, partition ownership can change. If an application maintains in-memory state, processes asynchronously, or manages offsets manually, it needs to know which partitions are about to leave the consumer and which partitions were just assigned.

`ConsumerRebalanceListener` is the Kafka Java Consumer hook allowing applications to handle these moments. The listener is typically used to finish in-progress work, save checkpoints, and release local state before yielding partitions, then restore state when receiving new partitions. Understanding each callback accurately helps avoid committing offsets under wrong ownership, losing state, and creating unexpected duplicate records.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role of `ConsumerRebalanceListener` in the consumer group lifecycle.
- Distinguish between `onPartitionsRevoked`, `onPartitionsAssigned`, and `onPartitionsLost`.
- Register a listener when calling `subscribe()` and implement per-partition offset commits.
- Restore state or adjust read positions when partitions are assigned.
- Handle rebalances in a way compatible with cooperative assignment and asynchronous processing.
- Integrate callbacks into Spring Kafka without conflicting with the listener container's commit mechanism.

## 1. Why Does an Application Need to Know When a Rebalance Occurs?

Suppose topic `orders` has six partitions and consumer group `order-workers` has two consumers. Each consumer owns a subset of partitions. The application might hold counters, caches, aggregation state, or separate checkpoints for those partitions. When a new consumer joins, Kafka may redistribute ownership. A partition previously handled by consumer A may be assigned to consumer B.

If A continues writing state after losing ownership, A and B could concurrently update the same logical data. If A commits offsets after the partition has already been assigned to B, A could overwrite B's progress. Conversely, if A stops without saving processed progress, B may re-read some records. Re-reading is normal behavior under at-least-once semantics; applications must design idempotent processing to tolerate it.

The listener lets the application react at lifecycle points provided by Kafka. The listener does not automatically make processing exactly-once, nor does it automatically persist business state. The application must still decide which data has succeeded, when to commit, and which state must be durably stored.

## 2. The Three Callbacks and Their Meanings

`ConsumerRebalanceListener` has three callbacks that must be clearly understood. The first two have existed since early Kafka client versions; `onPartitionsLost` was added in Kafka client 2.4.0.

| Callback | Timing and Meaning | Suitable Actions to Take |
|---|---|---|
| `onPartitionsRevoked(partitions)` | Kafka notifies that partitions are about to be revoked in a rebalance. The consumer usually still has an opportunity to finish operations on these partitions. | Stop accepting new work for departing partitions, wait for in-flight work to finish within a reasonable limit, save state, and commit offsets of successfully processed records. Then clear local state for only the passed-in partitions. |
| `onPartitionsAssigned(partitions)` | Kafka has finished assigning partitions to the consumer. The callback runs before the consumer resumes fetching data from newly assigned partitions. | Initialize per-partition resources, load checkpoints or state stores, and call `seek()` if the application explicitly recovers from a custom read position. |
| `onPartitionsLost(partitions)` | The consumer has already lost ownership of the listed partitions, e.g., due to session expiration or failing to complete a rebalance on time. The consumer can no longer assume valid ownership. | Clean up temporary state and stop acting on lost partitions. Do not commit offsets for these partitions because another consumer may already have taken over. |

### 2.1. `onPartitionsRevoked`: Finalize Before Yielding Partitions

This is typically where checkpoints are saved and final offsets are committed for partitions about to be revoked. When the callback runs, handle only the `partitions` list passed in by Kafka. With eager assignors, a rebalance usually revokes the entire current assignment. With cooperative assignors, the callback may receive only a subset; remaining partitions continue to belong to the current consumer.

Committed offsets must represent the **next position to read**, not the offset of the last processed record. If the record at offset `41` was processed successfully, the offset to commit is `42`. Update only offsets whose business processing is complete. If the application processes in parallel, never commit past an older record that has not yet finished within the same partition.

For example, the consumer has processed through offset `41` of partition `orders-2`. Inside the callback, the application can commit `42` for that specific partition. If processing of record `42` is still running, committing `43` would cause the next read to skip the unfinished record.

### 2.2. `onPartitionsAssigned`: Prepare Before Reading

This callback indicates which partitions were just assigned to the consumer. The application can open state stores, load local data, or restore checkpoints. If a checkpoint external to Kafka determines the read position, the application can call `consumer.seek(partition, nextOffset)`.

The assigned list does not always contain every partition the consumer owns. With cooperative assignment, the callback focuses on newly assigned partitions; partitions retained by the consumer may not appear in the list. Therefore, do not wipe or reinitialize all consumer state simply because the callback was invoked. Initialize per partition in the list.

If the application has no custom checkpoint, let Kafka use the consumer group's committed offset along with `auto.offset.reset` when no valid offset exists. Only call `seek()` when there is an explicit recovery policy; `seek()` alters the current read position of the partition.

### 2.3. `onPartitionsLost`: Handle When Ownership Is Already Lost

`onPartitionsLost` differs from `onPartitionsRevoked` in ownership status. For lost partitions, the consumer should not attempt to commit offsets or keep writing data under the assumption that it still owns the partition. Another consumer may have already received the partition and begun processing.

This callback is appropriate for discarding in-memory state, canceling unstarted work if possible, and marking in-flight tasks as no longer authorized to write results. External tasks require fencing, time-bounded leases, or version checks to prevent an old consumer from overwriting a new consumer's results. If using a Kafka client older than 2.4.0, the interface lacks this callback; check your client version before implementing the method.

In Kafka clients that include `onPartitionsLost`, its default implementation delegates to `onPartitionsRevoked` for backward compatibility with older listeners. Therefore, if your `onPartitionsRevoked` logic commits offsets, the application must override `onPartitionsLost` to cleanly separate lost-ownership handling and only clean up state without committing. The example later in this article overrides both callbacks to preserve this boundary.

## 3. Callback Sequence During a Rebalance

In a normal rebalance, the consumer handles partitions being revoked, after which Kafka completes the assignment and notifies the consumer of assigned partitions. If partitions lost ownership before the consumer could revoke them normally, the lost-partition callback reports that situation.

```mermaid
flowchart TD
    A[consumer.poll] --> B{Rebalance?}
    B -- No --> C[Continue receiving and processing records]
    C --> A
    B -- Yes --> D{Partitions still owned for graceful revocation?}
    D -- Yes --> E[onPartitionsRevoked]
    E --> F[Save state and commit valid offsets]
    F --> G[Kafka completes assignment]
    D -- No --> H[onPartitionsLost]
    H --> I[Clean up state, do not commit]
    I --> G
    G --> J[onPartitionsAssigned]
    J --> K[Restore state and read position]
    K --> A
```

Callbacks execute on the thread calling `poll()`. Registering a listener does not make callbacks run immediately; the consumer must join the group and call `poll()` for group progress to occur. Callbacks must finish quickly enough for the consumer to continue group progress on time.

## 4. Registering the Listener in Java Kafka Consumer

Register the listener using the `subscribe()` overload that accepts a topic collection and a `ConsumerRebalanceListener`:

```java
KafkaConsumer<String, String> consumer = new KafkaConsumer<>(properties);

Map<TopicPartition, OffsetAndMetadata> processedOffsets = new HashMap<>();
PartitionStateStore stateStore = createStateStore();

ConsumerRebalanceListener rebalanceListener = new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        Map<TopicPartition, OffsetAndMetadata> offsetsToCommit = new HashMap<>();

        for (TopicPartition partition : partitions) {
            // Flush business state before confirming read progress.
            stateStore.flush(partition);

            OffsetAndMetadata nextOffset = processedOffsets.get(partition);
            if (nextOffset != null) {
                offsetsToCommit.put(partition, nextOffset);
            }
        }

        // Only commit partitions about to be revoked.
        if (!offsetsToCommit.isEmpty()) {
            consumer.commitSync(offsetsToCommit);
        }

        for (TopicPartition partition : partitions) {
            processedOffsets.remove(partition);
            stateStore.closePartition(partition);
        }
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        for (TopicPartition partition : partitions) {
            Long nextOffset = stateStore.loadNextOffset(partition);
            if (nextOffset != null) {
                consumer.seek(partition, nextOffset);
            }
        }
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        for (TopicPartition partition : partitions) {
            // Ownership lost: discard volatile state only, do not commit.
            processedOffsets.remove(partition);
            stateStore.discardVolatileState(partition);
        }
    }
};

consumer.subscribe(Collections.singleton("orders"), rebalanceListener);
```

`PartitionStateStore` in the example is an application-provided abstraction, not a built-in Kafka class. It represents per-partition state storage. The `flush`, `loadNextOffset`, `closePartition`, and `discardVolatileState` methods must be implemented according to the type of state store your application uses.

In the processing loop, record the offset only after business processing succeeds:

```java
ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, String> record : records) {
    processOrder(record); // Returns only when processing succeeds.

    TopicPartition partition = new TopicPartition(
        record.topic(), record.partition());

    // Kafka requires the next offset to read.
    processedOffsets.put(
        partition,
        new OffsetAndMetadata(record.offset() + 1));
}
```

This example assumes processing and updating `processedOffsets` happen sequentially on the consumer thread. If the application delegates processing to worker threads, you must add mechanisms to track in-flight work and contiguously completed offsets per partition. You cannot take the highest completed offset and commit it immediately if a lower offset is still unfinished.

### 4.1. Why Commit Using a Partition-Offset Map?

`commitSync(Map<TopicPartition, OffsetAndMetadata>)` lets you specify offsets for only the target partitions to commit. Inside `onPartitionsRevoked`, this restricts commits to partitions leaving the consumer. Calling no-argument `commitSync()` may commit progress for other partitions that the consumer continues to own; that widens the callback's impact and easily causes confusion when using cooperative assignment.

The order in the example is to persist business state first, then commit the Kafka offset. If the application stops between the two steps, records may be re-read; state writes must be idempotent or appropriately coordinated transactionally. If offsets are committed before persisting state, the new consumer may start after an offset whose corresponding state was never saved, resulting in missed business effects.

When there is no separate state store, you can omit `PartitionStateStore` operations and simply commit successfully processed offsets in the revocation callback. Do not add `seek()` if there is no checkpoint source to restore.

## 5. Rebalancing with Eager and Cooperative Assignors

The two assignment strategies directly affect how the partition lists passed into callbacks should be interpreted.

| Characteristic | Eager Assignment | Cooperative Assignment |
|---|---|---|
| Redistribution behavior | Revokes current assignments then reassigns new ones. | Transfers incrementally, retaining partitions that do not need to move. |
| `onPartitionsRevoked` | Typically receives all current partitions of the consumer. | Receives only partitions actually needing revocation; may be a subset. |
| `onPartitionsAssigned` | Receives the new assignment after rebalance finishes. | Receives newly assigned partitions; retained partitions may not appear. |
| State management | May have to close and reinitialize many partitions in one rebalance. | Must update state per partition, preserving state for unrevoked partitions. |

With a cooperative assignor, do not write callbacks assuming each rebalance wipes the current assignment clean. Iterate strictly over the passed-in collection and operate independently on each partition. This practice also helps the listener withstand consumer count changes and consecutive rebalances.

## 6. Integrating Callbacks in Spring Kafka

Spring Kafka provides `ConsumerAwareRebalanceListener`, extending the Kafka `ConsumerRebalanceListener` concept and giving callbacks access to the `Consumer` object. The listener is configured on the listener container's `ContainerProperties`:

```java
container.getContainerProperties().setConsumerRebalanceListener(
    new ConsumerAwareRebalanceListener() {
        @Override
        public void onPartitionsRevokedBeforeCommit(
                Consumer<?, ?> consumer,
                Collection<TopicPartition> partitions) {
            // Stop new work and flush state before container commit.
            flushPartitionState(partitions);
        }

        @Override
        public void onPartitionsRevokedAfterCommit(
                Consumer<?, ?> consumer,
                Collection<TopicPartition> partitions) {
            // Clean up resources after container finishes commit.
            closePartitionState(partitions);
        }

        @Override
        public void onPartitionsAssigned(
                Consumer<?, ?> consumer,
                Collection<TopicPartition> partitions) {
            // Restore state for newly assigned partitions.
            restorePartitionState(consumer, partitions);
        }

        @Override
        public void onPartitionsLost(
                Consumer<?, ?> consumer,
                Collection<TopicPartition> partitions) {
            // Clean up state for lost partitions; do not commit here.
            discardPartitionState(partitions);
        }
    });
```

The methods `flushPartitionState`, `closePartitionState`, `restorePartitionState`, and `discardPartitionState` are application logic. `onPartitionsRevokedBeforeCommit` and `onPartitionsRevokedAfterCommit` separate actions before and after the container-managed commit. When using Spring Kafka's acknowledgment and commit modes, let the listener container manage offsets per that configuration; only call commit manually from callbacks once you fully understand how it interacts with the active commit mechanism. Exact APIs may vary by Spring Kafka version, so verify against your project's dependencies before implementing.

Do not simultaneously register multiple listeners responsible for committing the same partitions without clearly establishing commit order and ownership. If a listener only needs to manage state, let the container perform commits and use the before/after-commit callbacks for their intended purpose.

## 7. Asynchronous Work and Preserving Order

Kafka Java Consumer is not thread-safe when multiple threads invoke methods on the same consumer instance. Callbacks run on the `poll()` thread, so worker threads must not directly call `commitSync`, `seek`, or other consumer control methods. Workers can report processing outcomes back to the consumer thread via an application-managed queue or synchronization structure.

When receiving `onPartitionsRevoked`, a safe flow for applications processing asynchronously typically consists of:

1. Marking partitions in the revoked list as accepting no further new work.
2. Waiting for in-flight tasks for those partitions to finish within a bounded timeout.
3. Computing the highest contiguously processed offset for each partition.
4. Persisting necessary state and committing exactly those offsets.
5. Releasing resources and removing state tied to revoked partitions.

If the timeout expires with tasks still incomplete, the application must have a clear policy: cancel cancelable tasks, let tasks finish without committing uncertain progress, or rely on idempotency to tolerate reprocessing. Never commit past unfinished data just to shorten a rebalance.

With `onPartitionsLost`, the normal final-commit flow cannot be used as in regular revocation. Mark old tasks as no longer authorized to write. If a worker thread might still write to the database after the partition has been handed to another consumer, enforce fencing tokens, generations, or record version checks at the data store. Callbacks only provide lifecycle signals; they cannot automatically halt side effects already executing outside Kafka.

## 8. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Committing the offset of the last record instead of the next offset. | Consumer may re-read the last processed record. | Commit `record.offset() + 1` after successful processing. |
| Committing offsets for all partitions in the revoke callback. | May affect progress of still-retained partitions, especially with cooperative assignment. | Build a map containing only the partitions from the callback parameter. |
| Committing in `onPartitionsLost`. | Commit may come from a consumer that lost ownership and conflict with the new consumer. | Do not commit; discard volatile state and rely on idempotent processing. |
| Clearing the entire cache upon receiving `onPartitionsRevoked`. | Loses state of unrevoked partitions in cooperative rebalance. | Flush and remove state only for passed-in partitions. |
| Making network queries or waiting indefinitely for workers inside callbacks. | `poll()` is blocked, rebalances drag out, and the consumer may keep losing ownership. | Bound callback execution time, optimize state persistence, and implement worker shutdown with timeouts. |
| Calling `seek()` for every partition on assignment. | Overwrites committed read positions and can replay or skip data. | Only seek when a valid checkpoint exists and a recovery policy is defined. |
| Expecting the listener to run when using `assign()`. | Callbacks are not triggered under manual assignment instead of group subscription. | Use `subscribe()` if group-managed rebalancing is desired; with `assign()`, manage partition lifecycle manually. |

Another note: do not rely on callbacks to guarantee state persistence on every application shutdown. Process crashes, machine failures, or network drops can prevent the consumer from running revocation callbacks. Critical data must be persisted durably during processing or backed by an independent recovery strategy.

## 9. Testing Rebalance Behavior

Test listeners in a consumer group with multiple partitions and multiple consumers. A basic scenario is creating a topic with six partitions, starting two consumers in the same group, and then starting a third consumer. Observe callbacks and verify that each partition is managed only by the consumer currently owning it.

Scenarios to include in testing:

- **New consumer joins:** verify revoke/assign callbacks fire and state initializes for new partitions.
- **Graceful consumer shutdown:** verify processed offsets are committed in the revoke callback.
- **Abrupt consumer stop:** simulate session loss to test the lost-partition path and record replay handling.
- **Cooperative rebalance:** verify callbacks update only transferred partitions, while state for retained partitions remains intact.
- **Parallel processing:** create a slow task at a lower offset and a fast task at a higher offset; verify the consumer does not commit past the incomplete offset.
- **Checkpoint recovery:** verify `seek()` positions the consumer at the right next offset and does not override committed offsets when no checkpoint exists.

When inspecting logs, record the consumer group, member/client ID, topic, partition, list of partitions per callback, and committed offsets. Do not log sensitive payloads merely to trace rebalances. This data helps distinguish a normal rebalance from scenarios where a consumer lost ownership or a callback took too long.

## 10. Checklist When Writing a Listener

- [ ] Registered the listener on the appropriate `subscribe()` overload.
- [ ] Each callback operates only on the partitions passed into it.
- [ ] Offsets are updated after successful processing and committed as the next offset.
- [ ] `onPartitionsRevoked` finalizes state and commits within a reasonable timeframe.
- [ ] `onPartitionsAssigned` restores state per partition and calls `seek()` only with valid checkpoints.
- [ ] `onPartitionsLost` does not commit and prevents old tasks from writing further data.
- [ ] Callbacks do not invoke nested `poll()` calls or block indefinitely.
- [ ] Asynchronous processing commits only contiguously completed offsets.
- [ ] Listener is compatible with the configured eager or cooperative assignor.
- [ ] Spring Kafka's commit mechanism does not conflict with manual commits.
- [ ] The application can still recover when the process dies without running callbacks.

## 11. Self-Check Questions

1. Why is `onPartitionsRevoked` the right place to commit final offsets for partitions about to be transferred?
2. If record offset `108` processed successfully, which offset should the application commit? Why?
3. How does `onPartitionsLost` differ from `onPartitionsRevoked` regarding partition ownership?
4. Why should you not delete state for all partitions during every cooperative rebalance?
5. When processing asynchronously, what condition must hold before committing an offset for a partition?
6. What happens if an application uses `assign()` but expects `ConsumerRebalanceListener` to manage callbacks?
7. In Spring Kafka, why is it important to distinguish between the listener container's pre-commit and post-commit callbacks?

## Conclusion

`ConsumerRebalanceListener` informs the application when to yield and when to begin owning partitions. `onPartitionsRevoked` is for finalizing state and committing valid offsets; `onPartitionsAssigned` is for initialization or recovery; `onPartitionsLost` is for cleanup when ownership is already lost. By managing state per partition, committing the proper next offset, and controlling asynchronous work, consumers can undergo rebalances while preserving recoverable processing progress.
