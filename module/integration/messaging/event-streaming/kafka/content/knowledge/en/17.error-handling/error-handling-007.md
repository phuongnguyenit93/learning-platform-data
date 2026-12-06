# Offset Commits When Skipping, Failing Over, or Partially Processing a Batch

## Objectives

Consumers do not always process every polled record successfully. Some records hit transient errors needing retries, some are invalid and must move to a dead-letter topic (DLT), some can be intentionally skipped after auditing, and some batches succeed only partially. In these scenarios, committing the wrong offset can drop unprocessed records, while failing to commit at the right boundary can cause already processed records to be re-read.

The core rule is that Kafka stores the **next position to read** for each partition. An application may only commit past a record once a final processing decision has been reached for that record and every preceding record in the same partition has completed. For partial batch processing, progress must be tracked independently per partition rather than committing a single highest offset across the entire batch.

After this lesson, you will be able to:

- Distinguish retries, intentional skips, DLT recovery, and partial batch processing.
- Explain why the committed offset is the next offset rather than the last processed record's offset.
- Commit safely when a record is skipped or moved to a DLT.
- Track contiguous completed offsets per partition under parallel processing.
- Choose suitable `AckMode` settings and error handlers in Spring Kafka.
- Handle batch listener failures at a specific record.
- Design DLT publication, auditing, and offset commits to prevent data loss or duplication.
- Test failure windows between business processing and offset commits.

## 1. Offset Commits Store the Next Position to Read

Suppose a consumer reads partition `orders-0` and receives offsets 40, 41, and 42. After successfully processing record 40, the next position to read is 41. Therefore, the application commits `OffsetAndMetadata(41)`, not 40.

| Completed Record | Offset to Commit | Behavior After Restart |
|---:|---:|---|
| 40 | 41 | Resumes reading from record 41 |
| 41 | 42 | Resumes reading from record 42 |
| 42 | 43 | Resumes reading from record 43 |

Committing offset 42 after completing record 41 is correct. Committing offset 41 after completing record 41 causes record 41 to be re-read. Committing offset 43 before record 42 finishes can skip record 42 after a restart.

```mermaid
flowchart LR
    A[Offset 40] --> B[Offset 41] --> C[Offset 42] --> D[Offset 43]
    B -. Commit 41 after processing 40 .-> E[Next position = 41]
    C -. Commit 42 after processing 41 .-> F[Next position = 42]
```

Offsets represent log positions, not the count of records seen by the application. Under `read_committed`, aborted records and control records can create gaps. When processing one record sequentially, `record.offset() + 1` is the position following that record. When processing an entire poll result for a partition, `consumer.position(partition)` reflects the next position even past filtered offsets; use it only once every visible record prior to that position has reached a safe final outcome.

## 2. Classifying Error-Handling Decisions

Before committing, the consumer must determine which outcome applies to each record. Never lump every exception into a single `catch` block and skip it.

| Outcome | Action | May Offset Advance Past Record? |
|---|---|---|
| Processing succeeded | Persist business outcome | Yes |
| Transient error | Retry with backoff or leave record for re-delivery | Not until processing succeeds or a final recovery decision is made |
| Unrecoverable data error | Publish to DLT with payload and exception metadata | Only after DLT write succeeds and recovery policy permits |
| Intentional skip | Record audit/metrics and apply skip policy | Yes, once the skip decision is durably audited if business requires |
| Partial batch completion | Commit completed prefix per partition | Only past the contiguous completed prefix |
| Ambiguous outcome | Reconcile or perform idempotent retry | Never commit blindly to hide errors |

### 2.1. Retrying Does Not Mean Skipping

Transient database timeouts or broker disconnects usually call for retries. Committing offsets right after a failure skips the record permanently for that consumer group. Leaving it uncommitted lets the record be re-read after restart or rebalance.

Bounded retries require backoff, attempt or deadline caps, metrics, and a terminal policy. Once retries exhaust, the application must decide to halt the partition, move to a DLT, or skip per business rules. Never automatically skip merely to lower consumer lag.

### 2.2. Skipping Is an Audited Business Decision

Skipping is only valid when a record is confirmed unnecessary or already superseded—for instance, a duplicate event whose event ID already exists in an inbox, or a record filtered under an approved business rule.

For schema-invalid or corrupt data records, route to a DLT so they can be investigated and fixed later. When skipping, log at least topic, partition, offset, key, event ID, reason, and timestamp. If auditing is a business requirement, persist the audit record durably before committing the offset.

## 3. Committing When Skipping a Record

Suppose partition `orders-0` contains offsets 40, 41, and 42. Record 40 succeeds, record 41 is identified as a duplicate by event ID and allowed to skip, and record 42 succeeds.

Once record 41 is skipped after recording the decision, the consumer may advance past 41. However, do not commit 43 before record 42 finishes. In a sequential batch loop, you can commit per record or commit once after all three records reach final outcomes.

### 3.1. Java Example: Audited Skip Followed by Commit

```java
ConsumerRecord<String, String> record = records.iterator().next();

try {
    process(record);
} catch (DuplicateEventException duplicate) {
    auditSkippedEvent(
            record.topic(),
            record.partition(),
            record.offset(),
            record.key(),
            "duplicate-event-id");

    TopicPartition tp = new TopicPartition(
            record.topic(), record.partition());
    consumer.commitSync(Map.of(
            tp, new OffsetAndMetadata(record.offset() + 1)));
}
```

This example assumes a single record is being processed on that partition and `auditSkippedEvent()` completed durably. If the consumer already polled later records, committing `record.offset() + 1` still keeps the position at the next record; never commit `consumer.position(tp)` while later records remain pending.

If audits are written to a database or external system outside Kafka, the offset commit and audit do not automatically share a transaction. Crashing after the audit but before committing causes the record to be re-read; keep audits idempotent by event ID or topic-partition-offset.

### 3.2. Never Use `seek()` Instead of Commit

`consumer.seek(tp, offset)` only changes the read cursor within the current consumer session. It does not persist committed offsets for the consumer group. Upon restart or rebalance, the group can revert to the old committed offset.

For durable skips, commit the next offset per policy. If combining `seek()` and commits, ensure the seek position and committed offset align. Consumer APIs must only be called on the owning/poll thread.

## 4. Committing When Routing Records to a Dead Letter Topic

A DLT retains unprocessable records for investigation or redrive after fixing the cause. A DLT record should contain sufficient traceability:

- Original payload and key.
- Original topic, partition, and offset.
- Event ID and original timestamp if present.
- Exception class, message, and failure timestamp.
- Delivery/retry count and consumer group.
- Correlation ID or trace ID.

Crucial rule: **advance the input offset only after the DLT publish is confirmed successful**. If DLT publishing fails, never consider the record recovered.

### 4.1. Failure Window When DLT Publish and Offset Commit Are Separate

If publishing to the DLT and committing the input offset are two separate operations, two failure modes arise:

1. DLT publish succeeds, process crashes before input offset commit: the source record is re-read and can create another DLT entry.
2. Input offset commits first, DLT publish fails: the source record is skipped with no copy in the DLT.

The safe order for at-least-once guarantees is confirming the DLT publish first, then committing the input offset. This accepts potential DLT duplicates in the first crash window, so DLT consumers or operational processes must deduplicate by source topic-partition-offset or event ID.

When both the DLT record and input offset live in Kafka, a Kafka transaction can publish to the DLT and commit input offsets atomically. When the transaction commits, both take effect together; on abort, neither commits. DLT consumers should use `read_committed` when DLTs are written transactionally.

### 4.2. Java Example: Publish to DLT First, Then Commit

```java
ProducerRecord<String, String> dltRecord = new ProducerRecord<>(
        "orders.DLT", record.key(), record.value());
dltRecord.headers().add("original-topic",
        record.topic().getBytes(StandardCharsets.UTF_8));
dltRecord.headers().add("original-partition",
        Integer.toString(record.partition()).getBytes(StandardCharsets.UTF_8));
dltRecord.headers().add("original-offset",
        Long.toString(record.offset()).getBytes(StandardCharsets.UTF_8));
dltRecord.headers().add("error-class",
        exception.getClass().getName().getBytes(StandardCharsets.UTF_8));

// Wait for broker acknowledgment per configured acks before committing.
dltProducer.send(dltRecord).get();

TopicPartition tp = new TopicPartition(record.topic(), record.partition());
consumer.commitSync(Map.of(
        tp, new OffsetAndMetadata(record.offset() + 1)));
```

This skeleton handles sequential single-record processing. Production code must properly handle `InterruptedException`, `ExecutionException`, timeouts, and shutdown. If `send().get()` fails, never commit the input offset. If the broker appended the DLT record yet the response was lost, retries can create DLT duplicates; retain source identity for deduplication.

### 4.3. Atomic DLT and Offsets with Kafka Transactions

When no gap between DLT publishing and input offset commit is acceptable, use a transactional producer:

```java
dltProducer.beginTransaction();
try {
    dltProducer.send(dltRecord);

    Map<TopicPartition, OffsetAndMetadata> offsets = Map.of(
            tp, new OffsetAndMetadata(record.offset() + 1));
    dltProducer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());

    dltProducer.commitTransaction();
} catch (Exception e) {
    dltProducer.abortTransaction();
    throw e;
}
```

This requires a producer initialized via `initTransactions()`, a unique `transactional.id` per active instance, disabled consumer auto-commit, and valid consumer group metadata. Transactions cover only Kafka DLT records and Kafka offsets; they do not cover external audits, databases, or APIs. DLT consumers should configure `isolation.level=read_committed` to ignore records from aborted transactions.

## 5. Committing During Partial Batch Processing

A single `poll()` can return records from multiple partitions. A batch does not share a single global offset sequence; each partition tracks its own position independently.

Suppose a poll returns:

| Partition | Records in Order | Processing Result |
|---|---|---|
| `orders-0` | 40, 41, 42 | 40 succeeded, 41 failed, 42 unprocessed |
| `orders-1` | 70, 71 | 70 and 71 succeeded |

Safe commits:

- `orders-0`: commit offset 41 so failing record 41 is re-read. Never commit 43 because records 41 and 42 are unfinished.
- `orders-1`: commit offset 72 because both records completed.

```mermaid
flowchart TD
    subgraph P0[orders-0]
        A40[40: success] --> A41[41: failed]
        A41 --> A42[42: pending]
        A41 -. commit next=41 .-> C0[Retry from 41]
    end
    subgraph P1[orders-1]
        B70[70: success] --> B71[71: success]
        B71 -. commit next=72 .-> C1[Continue from 72]
    end
```

### 5.1. Example: Per-Partition Offset Commit Map

```java
Map<TopicPartition, OffsetAndMetadata> safeOffsets = new HashMap<>();

// Partition 0: record 40 succeeded; record 41 failed.
safeOffsets.put(new TopicPartition("orders", 0),
        new OffsetAndMetadata(41));

// Partition 1: records 70 and 71 both succeeded.
safeOffsets.put(new TopicPartition("orders", 1),
        new OffsetAndMetadata(72));

consumer.commitSync(safeOffsets);
```

Never call zero-argument `consumer.commitSync()` after partially processing a batch. It commits the consumer's current fetch position, which may already sit past unfinished records. Always commit an explicit offset map computed from actual outcomes.

### 5.2. Parallel Processing: Commit Only the Contiguous Prefix

When worker threads process records concurrently, offset 42 can finish before offset 41. Never commit 43 while 41 remains pending. Each partition needs a completion tracker preserving the order of dispatched records:

| Offset | Status | Commit Candidate |
|---:|---|---|
| 40 | Completed | Can advance past 40 |
| 41 | In progress | Stops at 41 |
| 42 | Completed | Cannot advance past 41 yet |

Once 41 completes or is intentionally recovered/skipped, the tracker can advance past 41 and 42. The commit candidate is the next offset after the last record of the contiguous prefix that has reached a final outcome.

Do not assume offsets must increment by consecutive integers when `read_committed` skips aborted or control records. Track records in the order delivered to the application per partition and identify the completed prefix within that sequence.

### 5.3. Do Not Let Later Records Overtake Failures When Ordering Matters

Even with safe offset commits, a worker might already apply side effects for offset 42 ahead of offset 41. A completion tracker protects offset commits; it does not enforce business ordering. When per-partition ordering matters, process sequentially per partition or use a serial executor per partition. Run concurrently only across partitions or keys allowed to execute independently.

## 6. Java Consumer: Explicit Error Handling and Commits

The following example processes records sequentially with three outcomes: success, duplicate skipped after audit, or another error thrown for retry/stop. Auto-commit is disabled and the next offset commits after a final outcome.

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-worker");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(250));

        for (ConsumerRecord<String, String> record : records) {
            try {
                process(record);
            } catch (DuplicateEventException duplicate) {
                auditSkip(record, duplicate);
                // Skip is a final audited outcome.
            } catch (PermanentDataException invalid) {
                publishToDltAndWait(record, invalid);
                // Proceed only after DLT publish is acknowledged.
            }

            TopicPartition tp = new TopicPartition(
                    record.topic(), record.partition());
            consumer.commitSync(Map.of(
                    tp, new OffsetAndMetadata(record.offset() + 1)));
        }
    }
}
```

This example assumes sequential processing without concurrent workers on the same partition. If `process()` throws a transient or unclassified exception, it escapes and the record's offset stays uncommitted. To keep polling after errors, establish clear retry/DLT policies and ensure offsets never advance past failing records.

In high-throughput multi-partition batches, committing after every record adds round-trip overhead. Accumulate a safe offset map and commit per batch after each partition's prefix completes.

## 7. Spring Kafka: `AckMode` and Offset Commits

Spring Kafka listener containers manage the poll loop and offset commits according to `AckMode`. Select the mode matching the required level of control.

| AckMode | Commit Timing (When Auto-Commit Disabled) | Best Fit |
|---|---|---|
| `RECORD` | After the listener processes each record cleanly | Sequential record listeners |
| `BATCH` | After all records in the polled batch succeed | Batch listeners or atomic batch processing |
| `TIME` | When configured interval elapses and batch completes | Time-based commit batching |
| `COUNT` | When configured record count is reached and batch completes | Count-based commit batching |
| `COUNT_TIME` | When either count or time triggers and batch completes | Combining both conditions |
| `MANUAL` | Listener calls acknowledge; container commits per manual semantics after batch | Application controls acknowledgment timing |
| `MANUAL_IMMEDIATE` | Commits immediately when acknowledge is called on consumer thread; calling from other threads varies by container version | Explicit commit control |

`AckMode` does not replace an error handler. When a listener throws an exception, the container and error handler decide how retries, recovery, seeks, and commits behave. Never assume catching and logging an exception inside the listener lets the container know the record failed.

### 7.1. Record Listener Configuration

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
    listener:
      ack-mode: record
```

With `RECORD`, returning normally lets the container commit per container semantics. Throwing an exception delegates retry or recovery to the error handler without committing the failed record until recovery succeeds.

### 7.2. Manual Acknowledgment

```java
@KafkaListener(topics = "orders", groupId = "orders-worker")
public void onMessage(ConsumerRecord<String, String> record,
                      Acknowledgment acknowledgment) {
    try {
        process(record);
        acknowledgment.acknowledge();
    } catch (DuplicateEventException duplicate) {
        auditSkip(record, duplicate);
        acknowledgment.acknowledge();
    } catch (PermanentDataException invalid) {
        publishToDltAndWait(record, invalid);
        acknowledgment.acknowledge();
    }
}
```

Acknowledge only after successful processing, audited skip, or confirmed DLT publish. If DLT publishing fails, allow the exception to propagate so the error handler retries or halts per policy; do not acknowledge that record.

This pattern requires configuring `AckMode.MANUAL` or `MANUAL_IMMEDIATE` and understanding their commit timing. Never call `acknowledge()` after catching generic exceptions; doing so turns unhandled errors into silent skips.

## 8. Spring Kafka: `DefaultErrorHandler` and `DeadLetterPublishingRecoverer`

For record listeners, `DefaultErrorHandler` provides backoff retries and invokes a recoverer upon exhaustion. `DeadLetterPublishingRecoverer` publishes failing records to a DLT. Configure the producer/template, destination topics, and DLT publish error handling.

Illustrative configuration:

```java
@Bean
DefaultErrorHandler kafkaErrorHandler(KafkaTemplate<Object, Object> template) {
    DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(template);

    FixedBackOff backOff = new FixedBackOff(1_000L, 2L);
    DefaultErrorHandler handler =
            new DefaultErrorHandler(recoverer, backOff);

    handler.addNotRetryableExceptions(
            InvalidEventSchemaException.class,
            UnsupportedEventTypeException.class);

    return handler;
}
```

Here, `FixedBackOff(1000, 2)` configures two retries after the initial attempt, spaced one second apart. Non-retryable exceptions go straight to recovery. Ensure DLT topics exist or are provisioned; by default `DeadLetterPublishingRecoverer` targets `<topic>.DLT` on the matching partition if enough partitions exist. Configure an explicit destination resolver if naming or partitioning differs.

Do not treat merely invoking the recoverer as proof of DLT publication if sending fails. Verify send outcomes and configure `failIfSendResultIsError` per your Spring Kafka version so send failures propagate instead of being treated as recovered.

### 8.1. Committing After Recovery

For record listeners, the container/error handler can commit offsets once a record recovers cleanly. With `MANUAL_IMMEDIATE`, configure `commitRecovered` as needed and in line with your Spring Kafka version. `ackAfterHandle` also influences whether the container commits after the error handler completes.

Never copy-paste these flags without checking `AckMode`, transactional vs. non-transactional containers, and framework version. The critical ordering invariant remains: recovery must complete before the input offset is acknowledged.

## 9. Batch Listeners: Handling Failure at a Single Element

Batch listeners receive multiple records per call. If a record mid-batch fails, the container needs to know which record failed to commit the preceding slice and retry the remainder.

Spring Kafka supports `BatchListenerFailedException` so the listener can indicate the failing index or record. With `DefaultErrorHandler`, records before the failure index can be committed while the failing record and following records are sought/retried per policy. If the recoverer successfully routes the failing record to a DLT, the container can advance per handler semantics.

Listener example:

```java
@KafkaListener(topics = "orders", groupId = "orders-batch")
public void onBatch(List<ConsumerRecord<String, String>> records) {
    for (int index = 0; index < records.size(); index++) {
        ConsumerRecord<String, String> record = records.get(index);
        try {
            process(record);
        } catch (Exception ex) {
            throw new BatchListenerFailedException(
                    "Unable to process record at index " + index,
                    ex,
                    index);
        }
    }
}
```

`BatchListenerFailedException` constructor overloads can differ across Spring Kafka versions; use the overload accepting index or record matching your dependency API. Never catch an exception and continue the loop without an explicit policy for the failed record.

### 9.1. Commit Preceding Slice, Retry Failed and Later Records

Suppose a batch from partition `orders-0` contains offsets 100, 101, 102, and 103, and offset 102 fails:

| Offset | Outcome | Behavior |
|---:|---|---|
| 100 | Succeeded | Safe to commit past this record |
| 101 | Succeeded | Safe to commit past this record |
| 102 | Failed | Retry or recover via error handler |
| 103 | Unprocessed | Wait until failing record is resolved |

After the first two records finish, the safe next offset is 102. Never commit 104. Once 102 recovers and 103 succeeds, offsets can advance.

If a batch spans multiple partitions, the preceding commit slice is calculated independently per partition. Never equate a list index with a Kafka offset—an index is a position in the batch, whereas an offset is a position in a partition log.

### 9.2. When a Batch Listener Fails Without Identifying the Index

If a listener throws an ordinary exception without pinpointing the failing record, the container cannot tell what succeeded. For batch listeners, fallback behavior may retry the entire batch. Earlier successful records can then be re-invoked, requiring idempotent business logic.

If the batch is processed concurrently, a single failing index cannot describe scattered completions. Use a per-partition completion tracker or switch to a record listener/worker architecture with explicit offset tracking.

## 10. Partial Batch Acknowledgment

Starting in Spring Kafka 3.0.10, batch listeners can call `Acknowledgment.acknowledge(index)` to acknowledge a prefix of a batch. This requires `AckMode.MANUAL_IMMEDIATE`, must be called on the listener thread, and requires indices within the batch to increase monotonically across calls. Consult documentation for your exact version before adopting it.

Matching listener container setup, e.g., in Spring Boot:

```yaml
spring:
  kafka:
    listener:
      type: batch
      ack-mode: manual_immediate
```

Conceptual example:

```java
// Container configured with: AckMode.MANUAL_IMMEDIATE
@KafkaListener(topics = "orders", groupId = "orders-batch")
public void onBatch(List<ConsumerRecord<String, String>> records,
                    Acknowledgment ack) {
    for (int i = 0; i < records.size(); i++) {
        process(records.get(i));

        if (i == 4 && i < records.size() - 1) {
            // Acknowledge prefix from start of batch up to index 4.
            ack.acknowledge(i);
        }
    }
    // Acknowledge remainder; this index is always greater if partial ack ran.
    ack.acknowledge(records.size() - 1);
}
```

Partial acknowledgment commits a batch prefix via container API—it does not allow committing arbitrary non-contiguous indices. If a later slice fails, the acknowledged prefix may not be re-read; unacknowledged records retry per container semantics.

Do not confuse `acknowledge(index)` with arbitrary out-of-order worker completions. Enabling `asyncAcks` for out-of-order acknowledgments causes the container to defer commits until gaps fill and may pause the consumer; it cannot be freely combined with `nack()`. Verify Spring Kafka version details before enabling async acknowledgments.

## 11. Partial Batch Processing with Plain Java Consumer

With the plain Kafka Java client, the application tracks safe offsets directly. Example poll handling records from two partitions:

```java
Map<TopicPartition, Long> nextOffsets = new HashMap<>();
Map<TopicPartition, Boolean> partitionBlocked = new HashMap<>();

for (TopicPartition tp : records.partitions()) {
    for (ConsumerRecord<String, String> record : records.records(tp)) {
        if (Boolean.TRUE.equals(partitionBlocked.get(tp))) {
            continue;
        }

        try {
            process(record);
            nextOffsets.put(tp, record.offset() + 1);
        } catch (PermanentDataException invalid) {
            publishToDltAndWait(record, invalid);
            nextOffsets.put(tp, record.offset() + 1);
        } catch (Exception retryable) {
            // Do not commit past the failing record or later records in this partition.
            partitionBlocked.put(tp, true);
        }
    }
}

Map<TopicPartition, OffsetAndMetadata> commitMap = new HashMap<>();
nextOffsets.forEach((tp, offset) ->
        commitMap.put(tp, new OffsetAndMetadata(offset)));

if (!commitMap.isEmpty()) {
    consumer.commitSync(commitMap);
}
```

This skeleton handles sequential per-partition processing within a batch. Once a retryable failure hits, the loop skips later records on that partition and stops advancing its commit candidate, while other partitions keep progressing.

Under `read_committed`, if a poll traverses aborted or control offsets, `record.offset() + 1` after the last processed record might not reflect the current position past filtered trailing offsets. When committing an entire partition poll result where every visible record reached a final outcome, `consumer.position(tp)` can be used. When a partition stalls mid-batch, commit the next offset of the failing record so it re-reads from there; never use the final poll position or you will skip unprocessed records.

## 12. Commit Failures and Ambiguous Outcomes

`commitSync()` can throw exceptions or time out. Sometimes the broker persisted the commit yet the response never reached the client, leaving the application unsure whether the commit succeeded.

Design for at-least-once processing:

- Make consumer side effects idempotent by event ID or business key.
- Never mark a record done before durable side effects finish.
- When a commit outcome is ambiguous, tolerate record re-delivery.
- Log topic, partition, offset, group ID, and event ID for reconciliation.
- Never commit a higher offset solely to prevent re-reads while records remain unprocessed.

`commitAsync()` avoids blocking on responses and can improve throughput, but callbacks must monitor failures. Avoid firing overlapping out-of-order async commits where an older commit completes after a newer one and regresses the offset; if strict commit order is needed, serialize commits or use `commitSync()` at safe boundaries.

## 13. Testing Failure Windows

Thorough testing should intentionally stop consumers at different points:

| Crash Point | State After Restart | Safe Expectation |
|---|---|---|
| Before processing record | Offset uncommitted | Record is re-read |
| After side effect, before commit | Side effect may have occurred | Record is re-read; idempotency prevents duplicate impact |
| After DLT publish, before input commit | DLT may already contain record | Input re-reads; DLT may get a duplicate, dedupe via source identity |
| After input commit, before DLT publish | Unsafe if ordering inverted | Record can be lost from main flow and absent from DLT; never commit before publish |
| Using transactional DLT + offset commit | Both commit or both abort | No split window within the Kafka transaction |
| Partial batch failure | Prefix committed, remainder uncommitted | Restart resumes at failing offset |

### 13.1. Hands-On Lab

1. Create topic `orders-lab` with two partitions and send at least 10 records per partition.
2. Run a consumer with `enable.auto.commit=false`, printing topic/partition/offset.
3. Configure a key or payload that triggers `PermanentDataException` at a mid-batch offset.
4. Test the DLT policy: publish the failing record to `orders-lab.DLT`, await acknowledgment, then commit the next offset.
5. Kill the consumer right after DLT publish yet before commit; restart and observe potential DLT duplicates.
6. Add a dedup key from original topic-partition-offset or event ID, rerun, and verify side effects do not repeat.
7. Inject a retryable failure on partition 0 alongside valid records on partition 1; confirm partition 1 commits independently while partition 0 stops at the failing offset.
8. With a Spring batch listener, throw `BatchListenerFailedException` at a mid-batch index and observe the preceding slice committing while the failure retries/recovers.

Check committed offsets before and after each run using `kafka-consumer-groups.sh --describe --group <group-id>`. Cross-check DLT logs against original topic-partition-offset to confirm zero missing records and verify duplicate windows.

## 14. Monitoring and Troubleshooting

| Metric/Symptom | Meaning | Action |
|---|---|---|
| Rising commit failure rate | Coordinator, network, or rebalance issues | Check group state, generation, and broker/network health |
| DLT publish errors | Topic/ACL/broker/serializer or producer issues | Do not commit input; repair DLT path and retry |
| Rising DLT duplicates | Crash after publish before commit, or non-idempotent send retries | Deduplicate via event ID/source identity |
| Consumer lag stuck at one offset | Poison record or blocked partition | Inspect exception, retry policy, and DLT recoverer |
| Lag drops while data is missing | Commits may advance before processing finishes | Audit commit maps and side-effect logs |
| Batch listener reprocesses many records | Failing index not reported or whole batch retried | Use `BatchListenerFailedException` or idempotent handling |
| Offset jumps over failing records | Commit used poll end position instead of contiguous prefix | Compute safe next offset per partition |
| Duplicate side effects after restart | Crash after side effect before commit | Use inbox/deduplication and appropriate DB transactions |
| Async commit rolls offset backward | Concurrent commit callbacks finish out of order | Serialize commits or use `commitSync` at boundaries |

Track commit latency/errors, retry counts, DLT send success/errors, recovered record counts, batch sizes, per-partition lag, processing latency, in-flight counts, and audited skip counts.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Committing the processed record's own offset | That record gets re-read | Commit `record.offset() + 1` |
| Committing after catching every exception | Failing records get silently skipped | Classify exceptions and commit only after final outcomes |
| Committing before DLT publish | Records can be lost from both main stream and DLT | Confirm DLT publish first, or use Kafka transactions |
| Crashing after DLT publish before commit | Duplicate in DLT | Deduplicate by source topic-partition-offset/event ID |
| Calling zero-arg `commitSync()` after partial batch | May commit past unprocessed records | Commit an explicit per-partition offset map |
| Committing highest completed offset in a worker pool | Skips earlier pending records | Commit only the contiguous completed prefix |
| Using batch list index as Kafka offset | Commits wrong partition position | Use record offset and `TopicPartition` |
| Catching errors in Spring listener and returning normally | Container assumes record succeeded | Return only once processed/recovered; rethrow unfinished failures |
| Assuming `AckMode` handles retries | `AckMode` only governs commit timing | Configure error handlers/backoff/recoverers separately |
| Parallelizing with only a completion tracker | Offsets stay safe, yet side effects reorder | Use a serial executor per partition when ordering matters |

## 16. Commit and Recovery Design Checklist

- [ ] `enable.auto.commit=false` when the application controls offsets by processing outcomes.
- [ ] Commit the next offset, not the offset of the last processed record.
- [ ] All commit maps are computed independently per `TopicPartition`.
- [ ] Retryable errors never advance offsets past the failing record.
- [ ] Skips carry reasons, audits, and idempotency as needed.
- [ ] DLT publishes are confirmed successful before committing input offsets.
- [ ] Deduplication handles DLT duplicates across crash windows.
- [ ] Kafka transactions are evaluated when DLT records and input offsets must be atomic.
- [ ] Batch listeners commit only completed prefixes and report failing indices/records.
- [ ] Worker pools use contiguous completion trackers and backpressure.
- [ ] Per-partition side-effect ordering is preserved when business logic requires it.
- [ ] Spring Kafka `AckMode`, `DefaultErrorHandler`, and recoverers align with framework version.
- [ ] Metrics cover retries, DLTs, skips, commits, and per-partition lag.
- [ ] Crashes are tested between side effects, DLT publishes, and offset commits.

## 17. Self-Check Questions

1. Why does Kafka commit the next offset instead of the last processed record's offset?
2. If offset 41 is skipped after auditing, what next offset should be committed?
3. Why must DLT publishing succeed before committing the input offset?
4. What can happen after a crash between DLT publish and input offset commit?
5. When do Kafka transactions make DLT publish and input offset commits atomic?
6. For a batch with offsets 40, 41, and 42 where 41 fails, what is the safe next offset?
7. Why must offsets be committed independently per partition?
8. What does a completion tracker protect, and what does it not protect regarding ordering?
9. How does `AckMode.RECORD` differ from `AckMode.BATCH`?
10. How does `BatchListenerFailedException` help a container handle partial batches?
11. Why should a listener not catch exceptions and return normally?
12. When is `consumer.position(tp)` safe to commit, and when can it lose records?

## References

- [Apache Kafka — Consumer API](https://kafka.apache.org/documentation/#consumerapi): `commitSync`, `commitAsync`, `seek`, position, and offset management.
- [Apache Kafka — Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs): `enable.auto.commit`, auto-commit interval, and consumer settings.
- [Apache Kafka — Transactions](https://kafka.apache.org/documentation/#transactions): transactional producers and atomic commits of input offsets with output records.
- [Spring for Apache Kafka — Annotation Error Handling](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html): `DefaultErrorHandler`, recoverers, retries, and batch listener failures.
- [Spring for Apache Kafka — Message Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html): `AckMode`, manual acknowledgment, and listener container commit behavior.

> An offset may only advance past a record once that record has reached a final outcome: succeeded, recovered, or skipped per policy. For batches and parallel workers, commit per-partition contiguous prefixes; for DLTs, ensure failing copies are durably written before acknowledging input records.
