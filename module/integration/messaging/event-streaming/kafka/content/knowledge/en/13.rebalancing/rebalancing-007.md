# Handling Lost Partitions and Preventing Stale-Owner Writes

In a consumer group, Kafka can move partitions from one consumer to another when members join, leave the group, disconnect, or fail to call `poll()` on time. Sometimes an old consumer loses ownership of a partition before the application finishes processing. Background workers on the old consumer may still write to the database or call APIs after the new consumer has already taken over the same partition.

This is a **stale owner** scenario: a process that has lost ownership still attempts to write results. Simply canceling threads or checking an application-level `isRunning` flag is insufficient to prevent every late write. You must distinguish partition revocation callbacks from lost-partition callbacks, stop old work, manage offsets safely, and apply fencing at the system receiving side effects.

## 1. Why Can Partitions Be Lost?

Kafka assigns partitions to consumer members within a consumer group. Assignments can change when:

- A new consumer joins the group or an existing consumer leaves the group.
- A consumer stops abruptly, disconnects, or fails to send heartbeats within the timeout.
- The application fails to call `poll()` within `max.poll.interval.ms`.
- Partitions are added to a topic or metadata/assignments change.
- The group transitions to a new assignment protocol or rebalance state.

With synchronous processing on the consumer thread, rebalance callbacks can typically coordinate stopping work before the consumer proceeds. With a poll-thread plus worker-pool model, workers can run independently beyond the assignment lifecycle. Once a partition has been assigned to another consumer, old workers may still complete in-flight tasks unless the application stops or fences them.

Example scenario:

1. Consumer A receives record offset 120 from partition 2 and dispatches it to worker A1.
2. Worker A1 calls a payment service that takes 40 seconds to complete.
3. Consumer A undergoes a rebalance and partition 2 is assigned to consumer B.
4. Consumer B re-reads offset 120 because A's progress was not committed.
5. B processes it and writes the new result to the database.
6. Worker A1 finishes late and overwrites B's result with stale data.

Even if events are processed idempotently by `eventId`, a stale write can overwrite newer state if the system only deduplicates without checking ordering or ownership.

## 2. Distinguishing `onPartitionsRevoked` and `onPartitionsLost`

`ConsumerRebalanceListener` provides key callbacks to handle the partition lifecycle:

| Callback | Meaning | What to Do |
|---|---|---|
| `onPartitionsRevoked` | Partitions are about to be revoked during a rebalance; the consumer has an opportunity to handle handover | Stop accepting new work for departing partitions, wait safely for work within a deadline, commit contiguously processed offsets if still valid, and release resources/leases |
| `onPartitionsLost` | Partitions have already lost ownership; another member may have taken over | Stop generating new side effects, cancel or mark old workers, invalidate ownership tokens, and never attempt to commit offsets for lost partitions |
| `onPartitionsAssigned` | The consumer is assigned partitions | Create new processing state, acquire a fencing token/lease if the system uses ownership tracking, and start accepting work when ready |

`onPartitionsLost` is present in modern Kafka Java Consumer versions; if using an older client without this callback, check your API version and design safe cleanup for other exit paths. Never treat `onPartitionsRevoked` and `onPartitionsLost` as the same event.

### Orderly Revocation

In `onPartitionsRevoked`, partitions are being revoked, yet the consumer is notified to complete handover. This is the appropriate place to:

- Stop dispatching new records for revoked partitions.
- Wait for active workers to complete within a bounded deadline.
- Compute contiguously succeeded offsets per partition.
- Commit safe offsets if the consumer still holds ownership.
- Release leases/resources conditionally matching the current token.

With eager rebalance, old assignments may be revoked more broadly. With cooperative rebalance, only partitions needing transfer are revoked; retained partitions stay with the consumer. Only stop and delete state for partitions listed in the callback—never blindly wipe the entire assignment.

### Lost Partitions

In `onPartitionsLost`, the consumer has already lost partition ownership. Do not commit offsets in this callback because the new consumer may already have begun processing. This callback is primarily for stopping old workers from producing further side effects, canceling tasks if possible, and invalidating old ownership metadata.

Canceling a `Future` or sending an interrupt does not guarantee an external task stops immediately. An HTTP request already dispatched, an executing database statement, or an interrupt-unaware library can still complete. Therefore, callback cleanup reduces in-flight work, while fencing at the write target serves as the final line of defense.

## 3. Why Flag Checks or Worker Cancellation Are Not Enough

A common implementation sets a `cancelled=true` flag when a partition is revoked. This helps, but still leaves a race window:

1. Worker checks the flag and sees `false`.
2. Partition is lost; the poll thread sets the flag to `true`.
3. Worker proceeds with a database write statement that had already started.
4. The stale write completes after the new consumer has already processed the record.

Similarly, `Future.cancel(true)` only requests cancellation and interrupts the thread. It does not automatically roll back a side effect already accepted by an external system. `Thread.interrupt()` also works only if the running code checks or responds to interrupts.

Consumer-side measures remain necessary:

- Use bounded queues and track tasks by `TopicPartition`.
- Stop dispatching further records for revoking/lost partitions.
- Cancel or drain tasks within a deadline; never wait indefinitely in callbacks.
- Attach an ownership token to each task at dispatch time.
- Never allow workers to call `KafkaConsumer` APIs; the consumer must be controlled solely by the poll thread.

However, to truly prevent late writes, the target data store must verify ownership or version before applying changes.

## 4. Fencing Tokens: Preventing Stale Owners from Writing Data

A **fencing token** is a value that increases monotonically on each ownership grant. When a new consumer receives a partition, the ownership system issues a new token. Every consumer task must carry its assigned token; the data store accepts operations only with the current valid token.

Example:

```text
Partition 2
  Consumer A is granted epoch 41
  Consumer A loses partition
  Consumer B is granted epoch 42

  Old worker from A sends write(epoch=41) -> rejected
  Worker from B sends write(epoch=42)     -> accepted
```

Tokens must be issued and checked at a point capable of serializing ownership transfers—for example, the database holding business data or a lease service with fencing semantics. An `AtomicLong` inside each JVM is insufficient because consumers A and B have separate memory spaces, can restart, and do not share token ordering.

### What Should a Token Be Tied To?

Typically, ownership is tracked per `groupId + topic + partition`. If multiple consumer groups process the same topic, each group holds independent ownership. Tokens must be scoped by group so one group does not accidentally fence another.

Owner identifiers should uniquely identify a specific process incarnation, such as `instanceId` plus a startup UUID. Do not rely solely on hostnames or reusable pod names, because old and new processes can share the same name during transitions.

## 5. Storing Fencing Epochs in the Database

One implementation maintains an ownership table per partition:

```sql
CREATE TABLE kafka_partition_lease (
    group_id      VARCHAR(200) NOT NULL,
    topic_name    VARCHAR(200) NOT NULL,
    partition_id  INTEGER NOT NULL,
    owner_id      VARCHAR(200) NOT NULL,
    epoch         BIGINT NOT NULL,
    updated_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (group_id, topic_name, partition_id)
);
```

When a consumer is assigned a partition, the ownership service atomically updates the owner and increments the epoch. Conceptual SQL example (exact syntax varies by database):

```sql
UPDATE kafka_partition_lease
SET owner_id = :new_owner_id,
    epoch = epoch + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE group_id = :group_id
  AND topic_name = :topic
  AND partition_id = :partition
RETURNING epoch;
```

If no row exists yet, the application must insert one in a way that handles concurrent insert conflicts. In practice, wrap acquisition in a stored procedure or locked transaction so two consumers cannot simultaneously receive the same active epoch.

The consumer holds the returned epoch and attaches it to every task:

```java
public record OwnershipToken(
        String groupId,
        TopicPartition partition,
        String ownerId,
        long epoch
) {}

public record WorkItem(
        ConsumerRecord<String, String> record,
        OwnershipToken ownership
) {}
```

Workers must not read the current token from a global variable when starting to write. They must use the token attached to the `WorkItem` at dispatch time. If an old worker fetches the new token after partition transfer, fencing loses its effect.

### Checking Tokens in the Same Transaction as Side Effects

Token verification and business data updates must occur atomically within the same transaction or via a conditional statement. Example flow:

```sql
BEGIN;

SELECT epoch, owner_id
FROM kafka_partition_lease
WHERE group_id = :group_id
  AND topic_name = :topic
  AND partition_id = :partition
FOR UPDATE;

-- Application verifies epoch = :task_epoch and owner_id = :task_owner.
-- If mismatched: ROLLBACK and reject the stale write.

UPDATE order_projection
SET status = :new_status,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id;

COMMIT;
```

Locking the ownership row in the same transaction serializes issuing new epochs with applying side effects. If an older transaction already locked the row, acquiring new ownership must wait for that transaction to finish; once a new epoch is granted, any transaction starting with the old token will be rejected. Simply reading the epoch, closing the transaction, and then writing to the business table still leaves a race between checking and writing.

In systems spanning multiple tables or multiple side effects, every mutation must be guarded by the same fencing rule. Any unguarded write can still be executed late by a stale worker.

## 6. Combining Fencing with Event ID and Entity Version

Fencing tokens, event IDs, and entity versions solve distinct problems:

| Mechanism | What Problem Does It Prevent? | Scope |
|---|---|---|
| Fencing epoch | Stale partition owner writing after ownership transferred | Write authorization of an owner for a partition/group |
| Unique `eventId` | Same event applied multiple times | Per-event deduplication |
| Entity version/sequence | Older update overwriting newer state | Change ordering for a single business entity |
| Idempotent operation | Repeating the same operation creates no extra effect | Specific business operation or API |

Example of version-guarded projection update:

```sql
UPDATE order_projection
SET status = :status,
    version = :event_version
WHERE order_id = :order_id
  AND version < :event_version;
```

The version condition prevents an older event from overwriting a newer version of the same order. However, it does not replace fencing when preventing an old owner from writing across multiple entities. Conversely, fencing does not replace event IDs because the same owner can still re-receive the same event after an uncommitted offset.

A robust design often combines all three: ownership epoch to authenticate the writer, event ID to deduplicate, and entity version to reject out-of-order business updates.

## 7. Handling Tasks When Partitions Are Revoked or Lost

The poll thread should maintain a state per partition, such as `ACTIVE`, `REVOKING`, `LOST`, or `PAUSED`. Workers accept tasks only when the partition is `ACTIVE` and the token is valid.

Recommended flow:

1. On `onPartitionsAssigned`, acquire a new ownership epoch and dispatch only after acquisition succeeds.
2. On `onPartitionsRevoked`, transition the partition to `REVOKING`, stop dispatching, and wait for tasks to finish within a deadline.
3. Commit offsets after the contiguously succeeded sequence of records, if still owning the partition.
4. Release the lease conditionally matching exact `ownerId` and `epoch`; never delete a new owner's lease.
5. On `onPartitionsLost`, immediately transition to `LOST`, invalidate the token on the poll thread, cancel cancelable tasks, and do not commit offsets.
6. When an old task completes late, the data-writing system must reject the old token.

Condensed callback example:

```java
consumer.subscribe(List.of("orders.events"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        for (TopicPartition tp : partitions) {
            partitionWorkers.stopDispatch(tp);
        }

        // Wait within bounds and collect contiguously safe offsets.
        Map<TopicPartition, OffsetAndMetadata> safeOffsets =
                partitionWorkers.drainAndGetSafeOffsets(partitions, revokeDeadline);

        if (!safeOffsets.isEmpty()) {
            consumer.commitSync(safeOffsets);
        }

        for (TopicPartition tp : partitions) {
            ownership.releaseIfCurrent(activeTokens.remove(tp));
        }
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        for (TopicPartition tp : partitions) {
            OwnershipToken oldToken = activeTokens.remove(tp);
            partitionWorkers.markLostAndCancel(tp);
            ownership.invalidateLocal(oldToken);
        }
        // Do not commit here: partition ownership is already lost.
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        for (TopicPartition tp : partitions) {
            // Acquire a new epoch before allowing workers to write data.
            activeTokens.put(tp, ownership.acquire(tp, processIncarnationId));
            partitionWorkers.activate(tp);
        }
    }
});
```

This is an illustrative skeleton; `partitionWorkers`, `ownership`, `activeTokens`, `revokeDeadline`, and `processIncarnationId` are application-implemented components. Never invoke `KafkaConsumer` operations from worker threads. In production, acquiring/releasing leases in callbacks must have short timeouts; if ownership operations can be slow, pause the partitions, keep polling, and complete acquisition via a completion queue before dispatching.

`releaseIfCurrent` must require both `ownerId` and `epoch` to match. If an old consumer calls release late after the new consumer has already acquired a new epoch, the release operation must not affect the new lease.

## 8. Do Not Commit Offsets When Partitions Are Lost

Offset commits reflect consumer group progress, not proof that side effects occurred exactly once. When a partition is lost, the old consumer must not commit offsets for that partition. The new consumer will start from the previously committed offset and may re-read records.

In `onPartitionsRevoked`, commit only the next offset after contiguously succeeded records. If records 101 and 103 finished while 102 has not finished, do not commit 104. With parallel processing, track completion per partition and advance offsets only across the contiguous completed prefix.

In `onPartitionsLost`, do not attempt to call `commitSync()` to "preserve" progress. The commit may be rejected by the coordinator because the generation/member changed; more importantly, the partition now belongs to a new owner and further processing must rely on previously committed progress. If old side effects already succeeded, deduplication/fencing must make re-reads safe.

## 9. Kafka Transactions Protect Kafka-to-Kafka Pipelines

If a consumer reads records and writes results to another Kafka topic, Kafka transactions can bundle output records and input offsets into a single atomic transaction:

1. Consumer reads input records.
2. Transactional producer sends output records.
3. Producer calls `sendOffsetsToTransaction(offsets, consumer.groupMetadata())`.
4. Producer commits the transaction.

When the group generation changes, the coordinator can reject the old consumer's offset commit. The transaction will not commit as a completed unit; downstream consumers configured with `isolation.level=read_committed` see only committed output.

Kafka transactions are suitable for Kafka-to-Kafka pipelines. They do not automatically cover database writes, sending emails, or external API calls. Those side effects still require fencing/idempotency at the destination system. Do not call `consumer.commitSync()` separately for input offsets if using `sendOffsetsToTransaction` to guarantee atomicity.

## 10. Do Static Membership and Cooperative Rebalance Replace Fencing?

`group.instance.id` enables static membership and helps an instance maintain a stable identity across some restarts. Cooperative assignors transfer partitions incrementally rather than revoking the entire assignment, reducing disruption and duplicated work.

These two mechanisms improve group stability, yet **do not protect systems outside Kafka from stale running workers**:

- Static membership does not stop an old thread that already sent a request to the database.
- Cooperative rebalance does not guarantee old tasks finish before partition reassignment in every lost-ownership scenario.
- A stable instance ID is not a fencing token for databases/APIs.
- Heartbeat and poll timeouts manage membership; they do not roll back side effects that already occurred.

Use static membership/cooperative assignors to reduce unnecessary rebalances, while using fencing and idempotency to protect business data.

## 11. Common Mistakes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Old worker writes after new consumer processes | Off-poll-thread task keeps running after revoke/lost | Attach ownership token to tasks and enforce fencing at the write target |
| `onPartitionsRevoked` not called before losing partition | Consumer already lost ownership before receiving revoke callback | Use `onPartitionsLost` if supported by client; clean up tasks and do not commit |
| `Future.cancel(true)` called yet side effect still happens | Task ignores interrupts or request was already sent | Do not rely on cancel as a guarantee; enforce fencing in database/API |
| Old consumer releases new consumer's lease | Release does not check epoch/owner | Use conditional release matching the exact issued token |
| Old event overwrites newer state | Event dedup exists but lacks entity version or owner epoch check | Combine fencing, event ID, and version conditions |
| Offset commit fails after rebalance | Consumer is no longer a valid owner | Do not blindly retry; let the new consumer read from committed offset and process idempotently |
| Rebalance callback blocks too long | Draining workers or calling ownership service without deadline | Set deadlines, cap task counts, and continue cleanup outside callback if needed |
| Two consumers receive the same epoch | Non-atomic lease acquisition or unlocked ownership storage | Use transactions/atomic updates to increment epoch and assign a single owner |
| Using generation ID as a durable token across systems | Generation is scoped to group lifecycle and coordinator state | Use epochs durably persisted by an ownership system; use group metadata only as extra context |

## 12. Verification Procedure in Staging

You can construct a test to verify fencing:

1. Run consumer A and assign a partition to A.
2. A acquires epoch 41 and starts a long-running task.
3. Trigger a controlled rebalance so the partition is assigned to consumer B.
4. B acquires epoch 42 and reprocesses the uncommitted record.
5. Let A's worker finish late after B has already acquired epoch 42.
6. Verify the database/API rejects the write carrying epoch 41.
7. Verify the write with epoch 42 is accepted and state is not overwritten by the stale owner.
8. Repeat with a failure between processing and commit to verify event ID deduplication.

Record the group ID, topic-partition, owner ID, epoch, event ID, offset, revoke/lost timestamps, and write outcomes. Do not inspect only consumer logs; verify the final state in the system receiving side effects.

## 13. Production Checklist

- Clearly distinguish `onPartitionsRevoked` and `onPartitionsLost` per Kafka client version.
- Track in-flight tasks per topic-partition.
- Stop dispatching immediately once a partition begins revoking/lost.
- Use a deadline to drain workers; never block callbacks indefinitely.
- Commit only contiguously succeeded offsets in the revoke callback while still owning partitions.
- Never commit offsets in the lost callback.
- Attach ownership tokens to tasks at dispatch time.
- Atomically issue a new fencing epoch whenever a partition is assigned.
- Verify epoch/owner in the same transaction as side effects.
- Conditionally release leases so an old owner cannot delete a new owner's lease.
- Combine event ID deduplication and entity versioning to prevent duplicates/stale overwrites.
- For Kafka-to-Kafka pipelines, consider transactions to commit output and input offsets atomically.
- Test stale workers completing after a partition has been handed to a new owner.
- Monitor rebalance rate, lost partitions, active worker tasks, commit failures, and stale-write rejections.

## 14. Key Takeaways

`onPartitionsRevoked` is the opportunity for an orderly handover: stop dispatching, drain within a deadline, and commit safe offsets if still holding ownership. `onPartitionsLost` signals that partitions are already lost; do not commit here and prevent old workers from generating new side effects.

Canceling tasks and checking flags reduces in-flight work, but cannot reliably stop an already-started external request from finishing late. To protect data, issue a new fencing epoch on each ownership transfer and enforce atomic token verification at the side-effect target. Combining fencing with event IDs, entity versions, and properly scoped Kafka transactions helps consumer groups survive rebalances without letting stale owners overwrite newer results.
