# Completing Work and Committing Safely Before Losing Partitions

When a Kafka consumer group rebalances, a consumer may have its assigned partitions revoked and reassigned to another consumer. If the application has already produced side effects without committing offsets, the new consumer may re-read the records. If the application commits offsets before side effects complete, records may be skipped. Therefore, the consumer needs a clear handover procedure: stop accepting new work for departing partitions, finish whatever work can be completed within the allowed deadline, commit the contiguously processed offsets, and only then yield ownership.

This is a critical part of **at-least-once** delivery semantics. Kafka manages group assignments and offsets, while the application must ensure side effects can tolerate record replay. A rebalance callback does not automatically make database transactions, HTTP requests, or external worker threads atomic with Kafka.

## 1. Why Must Work Be Completed Before Losing Partitions?

A consumer group divides partitions among its members. During a rebalance, old assignments are revoked and new assignments are created. A consumer may receive `onPartitionsRevoked()` before partitions are handed over; in some scenarios, it may receive `onPartitionsLost()` when partition ownership has already been lost.

Suppose consumer A is processing partition `orders-2`:

1. A reads record offset 100.
2. A updates the database successfully.
3. A has not yet committed offset 101.
4. A rebalance occurs and the partition is assigned to consumer B.
5. B starts from the previously committed offset and re-reads record offset 100.

If the database operation is not idempotent, the order may be updated twice or incur duplicate side effects. Conversely, if A commits offset 101 before updating the database and stops between the two steps, B resumes from 101 and record 100 is never processed. This is the risk of losing processing due to premature commits.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant K as Kafka group coordinator
    participant DB as Database
    participant B as Consumer B

    A->>K: Owns orders-2
    A->>DB: Process record offset 100
    DB-->>A: Side effect succeeds
    K-->>A: Rebalance, revoke orders-2
    A->>K: Commit next offset = 101
    A-->>K: Yield partition
    K->>B: Assign orders-2
    Note over A,B: B resumes from offset 101
```

If A cannot commit before yielding the partition, B may re-read offset 100. That is normal at-least-once behavior; the application needs idempotency to handle it safely.

## 2. Distinguishing Revoked and Lost

The Kafka client provides `ConsumerRebalanceListener` so applications can participate in partition handovers. The two most important callbacks are `onPartitionsRevoked()` and `onPartitionsLost()`.

| Callback | Ownership Status | What to Do |
|---|---|---|
| `onPartitionsRevoked(partitions)` | Partitions are being revoked; the consumer still has an opportunity to perform handover steps | Stop dispatching new work for these partitions, wait for in-flight work within a bounded deadline, commit safe offsets, release per-partition state |
| `onPartitionsLost(partitions)` | Partitions are already lost; another member may already have processing ownership | Do not commit offsets for lost partitions; stop/cancel old workers, delete local state, and let the new member resume from the committed offset |
| `onPartitionsAssigned(partitions)` | The consumer is assigned partitions | Initialize required state/workers and resume from the position the consumer is allowed to read |

`onPartitionsLost()` is supported in newer Kafka client versions (from the 2.4 line onward). With older clients lacking this callback, understand the API limitation and rely on commit/ownership errors to avoid assuming the consumer still owns the partitions.

**Do not commit in `onPartitionsLost()`.** When this callback runs, the consumer no longer has guaranteed partition ownership. Commits from the old member may fail or overwrite progress inconsistent with the new member. Discard uncommitted state and accept replay from the previously saved offset.

In `onPartitionsRevoked()`, synchronous commits are an easy-to-control choice because the callback must finish the handover before the consumer yields the partitions. The callback executes inside the `poll()` lifecycle, so drain and commit time also count toward the interval between polls; waiting too long can cause the consumer to exceed `max.poll.interval.ms`. Never wait indefinitely on an external service outside Kafka.

## 3. Committed Offsets Are the Next Position to Read

Committed offsets store the next position a consumer group will read, not the last processed offset. If record offset 100 succeeded, the offset to commit is 101.

```java
TopicPartition partition = new TopicPartition("orders", 2);
OffsetAndMetadata nextOffset = new OffsetAndMetadata(101L);

consumer.commitSync(Map.of(partition, nextOffset));
```

When committing multiple partitions, each partition has its own progress offset. Do not use a single shared offset across the entire topic or group.

With log compaction, offsets may contain gaps because older records were removed from the log. A gap does not mean the consumer must wait for a deleted offset; commits still use the next position after the processed record in the log offset sequence.

### Commit Contiguous Progress, Never Commit Past Unfinished Records

Suppose a partition has records at offsets 10, 11, and 12. If the application finishes processing 10 and 12 while 11 is still running, do not commit 13. Offset 13 would cause the group to skip record 11 on restart.

In parallel processing, the application must maintain a contiguous completion watermark per partition. Only when every record prior to a position has completed may the watermark advance. Distinguish between:

- **Consumer position:** the position the consumer has fetched/returned from `poll()`.
- **Processed position:** the next position after contiguously succeeded records.
- **Committed position:** the position successfully stored by the group coordinator.

These three positions can differ. Only the `processed position` is suitable for offset commits in a manual processing model; the `committed position` is updated only after the broker confirms the commit succeeded.

## 4. `commitSync()` and `commitAsync()` Before Rebalance

`commitSync()` waits for the commit result and raises an error if it cannot complete. In a revoke callback, it is usually easier to reason about because the application needs to know whether the final commit succeeded before finishing the handover.

`commitAsync()` returns immediately and delivers results via a callback. It is useful for periodic commits where blocking the poll loop is undesirable, but carries several risks during rebalance:

- Error callbacks may arrive after partitions have already been revoked.
- The Kafka client sends async commits in call order on the same consumer, yet callbacks can arrive late relative to business logic.
- Calling `commitAsync()` must not be treated as proof that offsets were saved.
- If a callback retries an old offset after a newer commit has already succeeded, the application can regress progress if ordering is not controlled.

A common strategy is to use async commits during normal processing if throughput requires it, while using `commitSync()` with safe offsets inside `onPartitionsRevoked()`. Verify the exact semantics and API version of your Kafka client; do not carelessly mix old callback retries with newer commits.

## 5. Tracking Processed Offsets per Partition

With synchronous processing, you can record the next offset after each successful record. When committing, build a map containing only partitions with new progress.

Example of a progress-tracking helper class:

```java
final class ProcessedOffsetTracker {
    private final Map<TopicPartition, OffsetAndMetadata> processedOffsets =
            new HashMap<>();

    void processRecord(ConsumerRecord<String, String> record) {
        handleBusiness(record); // Returns only when the side effect succeeds.

        TopicPartition tp = new TopicPartition(record.topic(), record.partition());
        processedOffsets.put(tp, new OffsetAndMetadata(record.offset() + 1));
    }

    private void handleBusiness(ConsumerRecord<String, String> record) {
        // Perform side effect; throw an exception if business processing fails.
    }
}
```

If `handleBusiness()` throws an error, the map is not updated for that record. The application must not commit past the failed record. With a synchronously processing consumer, record order within each partition is preserved while iterating over the batch; thus the next offset after the last successful record is a safe watermark for that partition.

With parallel processing, the helper above is insufficient: two workers may finish out of order. In that case, you must track completion status per offset and advance the watermark only across a contiguous sequence with no gaps.

## 6. Attaching ConsumerRebalanceListener and Committing Revoked Partitions

When subscribing, pass a listener to handle callbacks. The example below demonstrates a synchronous consumer that stores the next successfully processed offset in a map and commits only the relevant partitions on revocation.

```java
Map<TopicPartition, OffsetAndMetadata> processedOffsets = new HashMap<>();

ConsumerRebalanceListener listener = new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        Map<TopicPartition, OffsetAndMetadata> offsetsToCommit = new HashMap<>();

        for (TopicPartition partition : partitions) {
            OffsetAndMetadata next = processedOffsets.get(partition);
            if (next != null) {
                offsetsToCommit.put(partition, next);
            }
        }

        if (!offsetsToCommit.isEmpty()) {
            try {
                consumer.commitSync(offsetsToCommit, Duration.ofSeconds(5));
            } catch (CommitFailedException e) {
                // Do not treat offsets as committed; the new member will replay unsaved parts.
                logger.warn("Commit before revoke failed: {}", offsetsToCommit, e);
            }
        }

        // After the callback, the consumer no longer owns these partitions.
        partitions.forEach(processedOffsets::remove);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        logger.info("Partitions assigned: {}", partitions);
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        // Ownership lost: never commit from the old member.
        partitions.forEach(processedOffsets::remove);
    }
};

consumer.subscribe(List.of("orders"), listener);
```

This code snippet is the listener integration part; `consumer` and `logger` are created in the consumer management layer. On older Kafka clients lacking `onPartitionsLost()`, omit that override and design compatibly with your version's API.

In the revoke callback, commit only the offset map of partitions about to be revoked. Do not use no-argument `consumer.commitSync()` if the application processes asynchronously or manages offsets separately, because the consumer position may already be far ahead of actually completed business work.

If a commit fails, do not record progress as saved. Once the partition moves to a new member, records after the old committed offset may be replayed. Side effects must be idempotent so this does not corrupt data.

## 7. Handover Procedure When Using a Worker Pool

A consumer thread may hand records to a worker pool for parallel processing. In that case, rebalancing is more complex because a partition may have multiple tasks running across workers.

Upon receiving `onPartitionsRevoked(partitions)`, the procedure should be:

1. Mark revoked partitions as **closing** so the poll loop stops dispatching additional records for them.
2. Pause partitions or stop pushing new records into worker queues per your management mechanism.
3. Wait for in-flight tasks for those partitions to finish within a short, bounded deadline.
4. Update the contiguously completed offset watermark per partition.
5. Commit exactly those watermarks using `commitSync(Map, Duration)`.
6. Release local state, queues, and partition ownership.

If the deadline expires while tasks are still running, do not commit past in-flight tasks. You may cancel tasks if downstreams support safe cancellation; otherwise, allow records to replay and guarantee idempotent side effects. Callbacks must not wait indefinitely because doing so prolongs rebalances and can trigger additional timeouts.

```mermaid
flowchart TD
    A["onPartitionsRevoked(partitions)"] --> B["Mark partitions closing"]
    B --> C["Stop dispatching new tasks"]
    C --> D["Wait for in-flight tasks within deadline"]
    D --> E{"All related tasks finished?"}
    E -->|Yes| F["Compute contiguous processed offset"]
    E -->|No| G["Do not commit past unfinished tasks"]
    G --> H["Cancel / allow replay per policy"]
    H --> F
    F --> I["commitSync(offset map)"]
    I --> J["Release partition state"]
```

A partition can have non-contiguously completed records. For example, offsets 20 and 22 finished while 21 is still running; the safe watermark remains 21, i.e., the position immediately after offset 20. Only when 21 completes can the watermark advance past 22.

### Preserving Ordering and Contiguous Watermarks

If business logic requires per-partition ordering, the worker pool needs one of these mechanisms:

- Allow only one in-flight task at a time per partition.
- Shard workers by key/partition so related records are processed sequentially.
- Maintain a completion tracker capable of finding the first incomplete offset and refusing to commit past it.

Do not simply take `max(offset)` of finished tasks. The maximum value does not represent a contiguously processed sequence.

## 8. Distinguishing Cooperative and Eager Rebalance

With eager rebalance, the group may revoke all current assignments and then redistribute them. The revoke callback may receive many or all partitions owned by the consumer.

With cooperative (incremental) rebalance, only partitions needing transfer are revoked; unchanged partitions can remain held. This reduces full-group pause time, yet the application must still handle the exact `partitions` collection passed into the callback.

In both modes:

- Stop workers and commit state only for partitions actually revoked.
- Do not delete state for partitions that remain assigned.
- Do not assume a fixed callback order or fixed number of revoked partitions.
- Keep callbacks short and idempotent so they can handle multiple handovers.

Cooperative rebalance does not eliminate the need for safe commits; it only narrows the scope of partitions that must stop during a handover.

## 9. Example Poll Loop with Post-Processing Commits

A minimal loop can update offsets after each record succeeds and commit known watermarks:

```java
while (running) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        handleBusiness(record);

        TopicPartition tp = new TopicPartition(record.topic(), record.partition());
        processedOffsets.put(tp, new OffsetAndMetadata(record.offset() + 1));
    }

    if (!processedOffsets.isEmpty()) {
        Map<TopicPartition, OffsetAndMetadata> snapshot =
                new HashMap<>(processedOffsets);
        consumer.commitSync(snapshot, Duration.ofSeconds(5));
        snapshot.keySet().forEach(processedOffsets::remove);
    }
}
```

This example assumes synchronous processing, a single thread owning the consumer, and no asynchronous workers. If `handleBusiness()` throws an exception, the loop stops before committing; uncommitted records may be re-read. Real applications need service-level exception handling, logging/metrics, and retry or shutdown decisions.

In a production implementation, coordinate periodic commit logic with revoke callbacks so two places do not inconsistently mutate the offset map. Because callbacks execute on the poll thread, local state can be shared safely if all consumer operations and the offset tracker are controlled sequentially by this thread.

## 10. External Side Effects and Idempotency

Committing Kafka offsets and writing to a database are two separate operations. There is no default transaction spanning both systems. There are two fundamental orderings:

| Order | Possible Failure | Consequence |
|---|---|---|
| Commit offset then write database | Process dies after commit but before DB write | Record is skipped on re-read; side effect never happens |
| Write database then commit offset | Process dies after DB write but before commit | Record is re-read; DB write may repeat |

For typical consumers, the second option is used to achieve at-least-once delivery, combined with database idempotency. For instance, use `eventId` as a unique key, upsert by aggregate version, or store an inbox table to detect previously processed events.

If a consumer writes output back to Kafka and needs atomicity between output records and input offsets, you can use Kafka transactions and `sendOffsetsToTransaction()` per the corresponding API. Kafka transactions do not automatically cover external databases or HTTP APIs. For databases, consider inbox/outbox patterns, unique constraints, local transactions, and reconciliation processes.

## 11. Common Partition Handover Mistakes

**Committing the entire current position.** The consumer position may already be ahead of records still being processed by workers. Commit the business watermark offset; do not assume committing position is safe.

**Calling `commitAsync()` and immediately yielding partitions.** An async request may not have finished yet. Use synchronous commits during revocation if you need to know the final outcome before ending the callback.

**Committing in `onPartitionsLost()`.** Partition ownership is already lost; do not attempt to write offsets from the old member.

**Waiting indefinitely for workers in a callback.** Rebalances stall, members may exceed timeouts, and the group continues churning. Use a deadline and accept replay if work cannot finish in time.

**Taking the highest offset of completed workers.** This can skip an earlier record still in progress. Use a contiguous watermark per partition.

**Failing to stop old workers after revocation.** Workers may keep writing to the database after a new member starts processing the same records. You need worker cancellation/handover, fencing, or destination idempotency.

**Assuming rebalances always revoke every partition.** With cooperative rebalance, only part of the assignment is revoked; preserve state for partitions still owned.

## 12. Monitoring and Diagnostics

Useful metrics and logs:

| Metric | Meaning |
|---|---|
| Rebalance count/rate | Whether the group is rebalancing too frequently |
| Rebalance duration | How long callbacks and assignment transitions take |
| Commit latency/failure | Whether commits are slow or failing during revocation |
| Consumer lag per partition | Which partitions are falling behind |
| Processing in-flight count | How many tasks remain running when revocation arrives |
| Oldest in-flight task age | Which task is blocking the watermark from advancing |
| Duplicated event/idempotency conflict | Whether replays are producing duplicate side effects |
| Lost partition callback count | Whether consumers lose ownership before finishing revocation |

Logs should include `group.id`, `client.id`, topic, partition, offset, event ID, callback type, and processing duration. Avoid logging full payloads if they contain sensitive data.

When rebalances happen frequently, check `max.poll.interval.ms`, batch processing time, GC pauses, downstream latency, worker queues, and group membership. When revoke commits fail, check the coordinator, request timeouts, assignment epochs, and group coordinator logs; never blindly retry an old offset after the partition has moved to another member.

## 13. Implementation Checklist

- [ ] `enable.auto.commit=false` when the application manages commits manually.
- [ ] Committed offsets represent the next position to read and are computed independently per partition.
- [ ] Commit only contiguously succeeded records; never commit past in-flight tasks.
- [ ] `onPartitionsRevoked()` stops dispatching, drains tasks with a deadline, and commits safe offsets.
- [ ] `onPartitionsLost()` only cleans up state/cancels workers; never commits from a member that lost partitions.
- [ ] `onPartitionsAssigned()` initializes state for new partitions without disturbing retained partitions.
- [ ] Old workers cannot continue side effects after handover; proper idempotency/fencing is in place.
- [ ] Rebalance callbacks are short, never wait indefinitely, and emit logs/metrics.
- [ ] Failed commits are treated as unsaved; records may replay.
- [ ] Cooperative rebalance cleans up state only for partitions actually revoked.
- [ ] Tests cover rebalances while workers are active, commit timeouts, and process termination.

Completing work and committing safely before losing partitions requires coordination across the poll thread, workers, offset tracker, and rebalance callbacks. Stop accepting new work for revoked partitions, wait for running tasks within bounds, commit contiguously processed watermarks using `commitSync()`, and release state only after handover. If partition ownership is already lost, do not commit from the old member; allow uncommitted records to replay and protect side effects with idempotency.
