# AckMode, Manual Acknowledgment, and Offset Commit Boundaries

## Objectives

The Spring Kafka listener container manages `KafkaConsumer`, the `poll()` loop, and offset commits. The listener only needs to process records or batches; the container decides when to persist the read position based on `AckMode`, acknowledgments, and the error handler. Choosing the wrong commit boundary can cause an application to skip unprocessed records, replay completed side effects, or trigger unintended retries.

This lesson focuses on how Spring Kafka confirms processed records, the differences among `AckMode` options, how to use `Acknowledgment`, and how to coordinate offset commits with transactions, retries, batches, and rebalances.

After this lesson, you will be able to:

- Explain why the committed offset is the next position to read, not the offset of the last record.
- Compare `RECORD`, `BATCH`, `TIME`, `COUNT`, `COUNT_TIME`, `MANUAL`, and `MANUAL_IMMEDIATE`.
- Choose acknowledgment boundaries for record listeners and batch listeners.
- Call `Acknowledgment.acknowledge()` after business processing finishes.
- Understand partial batch acknowledgment, `nack()`, and `asyncAcks`.
- Configure Spring Boot and `ConcurrentKafkaListenerContainerFactory`.
- Coordinate acknowledgments with retries, DLT, and transactional listener containers.
- Design idempotency to handle the crash window between side effects and offset commits.

## 1. Acknowledgment and Offset Commit Are Related Concepts

Kafka consumers store committed offsets per partition within a consumer group. The committed value is the **next offset**: the next position the group needs to read upon startup or when reassigned a partition.

For example, a consumer successfully processes record offset 40. The next position to read is 41, so the committed offset must be 41. If 40 were committed, record 40 could be read again after a restart.

| Processed Record | Committed Offset | Meaning |
|---:|---:|---|
| 40 | 41 | Next read starts at 41 |
| 41 | 42 | Next read starts at 42 |
| 42 | 43 | Next read starts at 43 |

In Spring Kafka, listeners do not necessarily call the commit API directly. The container tracks processing results and commits according to `AckMode`. When a listener calls `acknowledge()`, it signals the container that the corresponding data has been processed; actual commit timing depends on the mode and container configuration.

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Spring listener container
    participant L as @KafkaListener
    C->>K: poll()
    K-->>C: record offset 40
    C->>L: invoke listener(record)
    L-->>C: processed successfully / acknowledge
    C->>K: commit next offset = 41
    Note over K,C: Group continues from offset 41
```

Acknowledgment does not mean side effects and offsets were committed in the same transaction. If the database commits yet the Kafka offset commit fails, the record may be redelivered. Consumers therefore usually need idempotency or inbox/deduplication by event ID.

## 2. `AckMode` Controls Commit Timing

`AckMode` is configured on the listener container. When not using Kafka transactions, common modes behave as follows:

| AckMode | Commit Boundary | Best Suited For |
|---|---|---|
| `RECORD` | After the listener successfully processes each record | Record listeners needing commits close to each record |
| `BATCH` | After all records returned from a `poll()` are successfully processed | Common default; good throughput when batch processing is safe |
| `TIME` | When elapsed time since the previous commit hits the threshold and pending records are finished | Coalescing commits by time |
| `COUNT` | When the number of records since the previous commit hits the threshold | Coalescing commits by record count |
| `COUNT_TIME` | When either the count or time threshold is reached first | Balancing commit frequency and load |
| `MANUAL` | Listener calls `acknowledge()`; container gathers acknowledgments and commits once related poll records finish | Application decides which records are finished |
| `MANUAL_IMMEDIATE` | Commits immediately when `acknowledge()` is called on the consumer thread | Explicit immediate commits from the listener thread |

`RECORD` applies to record listeners. For batch listeners, the container only sees the outcome of the entire batch; to confirm part of a batch, use the partial batch acknowledgment mechanism supported in compatible Spring Kafka versions.

`TIME`, `COUNT`, and `COUNT_TIME` do not replace error handling. They only adjust when the container commits successfully processed records. If a listener throws an exception, the error handler governs retries/recovery; the container must not advance offsets past records without a final outcome.

### 2.1. `RECORD`

The container commits after each record listener invocation returns normally. If a poll returns multiple records, commits can happen multiple times for that poll batch. This is easy to reason about when per-record boundaries are desired, at the cost of potentially more commits compared to `BATCH`.

### 2.2. `BATCH`

The container commits after all records returned by a `poll()` have been processed successfully. For record listeners, the container invokes the listener sequentially for each record and then commits the batch. For batch listeners, the listener receives the list of records and when the method returns normally, the batch is considered successful.

If the listener processes part of the batch and throws an exception, an error handler or batch failure API is needed to pinpoint the failing record. If the container cannot locate the failure point, it may have to retry more records, including previously executed ones. Side effects must be idempotent.

### 2.3. `TIME`, `COUNT`, and `COUNT_TIME`

These modes batch commits to reduce overhead:

- `TIME`: commits once `ackTime` has elapsed since the previous commit.
- `COUNT`: commits once the record count since the previous commit reaches `ackCount`.
- `COUNT_TIME`: commits when either condition is met.

For example, configuring `COUNT_TIME` with count 500 and time 2 seconds: if 500 records arrive first, the container commits on count; if fewer arrive but 2 seconds pass, the container commits on time. Records must finish processing before being included in a commit.

Do not raise thresholds excessively just to reduce commit requests. If the process crashes before the next commit, records processed since the last committed offset can be redelivered.

### 2.4. `MANUAL`

The listener explicitly calls `Acknowledgment.acknowledge()` after processing succeeds. The container records the acknowledgment and commits once the records from the associated poll finish according to container semantics. Thus `MANUAL` does not necessarily commit immediately on the `acknowledge()` line.

### 2.5. `MANUAL_IMMEDIATE`

If the listener calls `acknowledge()` directly on the consumer thread, the container commits immediately. If called from another thread, it is coordinated via the container's mechanism and may be queued; avoid mixing both invocation styles in the same listener when deterministic commit timing is needed.

With `MANUAL_IMMEDIATE`, invoke acknowledgment on the listener/consumer thread unless you have explicitly designed an asynchronous acknowledgment flow and understand the semantics of your Spring Kafka version.

## 3. Spring Boot Configuration

Example configuration for a record listener using manual acknowledgment:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: orders-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      properties:
        isolation.level: read_committed
    listener:
      type: single
      ack-mode: manual
```

Spring Kafka listener containers generally disable Kafka auto-commit if the application does not configure `enable.auto.commit` explicitly. Even so, set it to `false` explicitly to make clear that the container manages offset commits.

`isolation.level` is shown as an example when topics have transactional producers; it is independent of `AckMode`. `read_committed` controls which records the consumer can see, whereas `AckMode` controls when read positions are committed.

Switching to immediate commit after each acknowledgment on the listener thread:

```yaml
spring:
  kafka:
    listener:
      ack-mode: manual_immediate
```

Do not choose `MANUAL_IMMEDIATE` simply because its name sounds faster. Choose the mode based on business boundaries and duplicate tolerance during failures.

## 4. Configuring `ConcurrentKafkaListenerContainerFactory`

When configuring a dedicated container factory, set `AckMode` via `ContainerProperties`:

```java
@Configuration
public class KafkaListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, OrderEvent>
    manualAckListenerFactory(
            ConsumerFactory<String, OrderEvent> consumerFactory) {

        var factory =
                new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();
        factory.setConsumerFactory(consumerFactory);
        factory.setConcurrency(3);
        factory.getContainerProperties()
                .setAckMode(ContainerProperties.AckMode.MANUAL);
        factory.getContainerProperties().setSyncCommits(true);
        return factory;
    }
}
```

Listener using the factory:

```java
@KafkaListener(
        topics = "orders.events",
        groupId = "orders-service",
        containerFactory = "manualAckListenerFactory"
)
public void onOrder(OrderEvent event, Acknowledgment acknowledgment) {
    orderService.apply(event);
    acknowledgment.acknowledge();
}
```

`concurrency=3` creates separate child consumers inside the listener container; each consumer has its own dedicated thread. It does not share one `KafkaConsumer` across three threads. Partition counts and group assignments still bound how many consumers actively receive data.

`setSyncCommits(true)` instructs the container to use `commitSync()` for regular commits. Synchronous commits block until the broker responds or times out; `syncCommitTimeout` can be adjusted. If using async commits, monitor callbacks/error handling and understand commit ordering.

## 5. Manual Acknowledgment for Record Listeners

Manual acknowledgment fits cases where the listener performs business work or checks before confirming the record.

```java
@KafkaListener(topics = "orders.events", groupId = "orders-service")
public void onOrder(
        ConsumerRecord<String, OrderEvent> record,
        Acknowledgment acknowledgment) {

    orderService.apply(record.value());

    // Acknowledge only after business processing succeeds.
    acknowledgment.acknowledge();
}
```

If `orderService.apply()` throws an exception, `acknowledge()` is not reached. The exception passes to the container's error handler for retry/recovery as configured. Do not catch exceptions and still acknowledge unless the application made an intentional skip/recovery decision.

### 5.1. Committing After a Database Transaction

When a listener updates a database, ensure the database transaction finishes before sending the acknowledgment. A clean pattern is calling another `@Transactional` service bean; once the proxied method returns normally, the database transaction has committed and the listener can acknowledge.

```java
@Service
public class OrderProjectionService {

    @Transactional
    public void apply(OrderEvent event) {
        // Update projection and inbox/event ID in the same DB transaction.
        inboxRepository.insertIfAbsent(event.eventId());
        orderRepository.apply(event);
    }
}

@Component
public class OrderListener {
    private final OrderProjectionService projectionService;

    public OrderListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @KafkaListener(topics = "orders.events", groupId = "orders-service")
    public void onOrder(OrderEvent event, Acknowledgment acknowledgment) {
        projectionService.apply(event); // DB transaction commits upon method return
        acknowledgment.acknowledge();  // Then acknowledge the Kafka offset
    }
}
```

This assumes `OrderProjectionService` is a Spring-proxied bean and `inboxRepository.insertIfAbsent()` enforces a unique constraint on event ID. If the database commit succeeds while the Kafka commit fails, the record can be redelivered; inbox/idempotency ensures redelivery does not duplicate side effects.

Do not call `acknowledge()` before the database transaction commits. If the offset commits first and the database transaction rolls back, the record can be permanently skipped by the consumer group.

### 5.2. Intentional Skips

If a record is a duplicate already recorded by the inbox, the listener can skip new side effects and acknowledge. If a record is dropped due to business rules, write an audit log or metric before acknowledging when operations require traceability.

```java
@KafkaListener(topics = "orders.events", groupId = "orders-service")
public void onOrder(OrderEvent event, Acknowledgment acknowledgment) {
    if (inboxRepository.wasProcessed(event.eventId())) {
        metrics.incrementDuplicateEvents();
        acknowledgment.acknowledge();
        return;
    }

    projectionService.apply(event);
    acknowledgment.acknowledge();
}
```

This snippet illustrates the flow; checking `wasProcessed()` before writing can suffer from race conditions. Production code should perform insert-if-absent and update the projection in the same database transaction, as shown earlier. Acknowledgment happens only after the transaction returns.

### 5.3. Never Acknowledge Inside `finally`

The following pattern is unsafe:

```java
try {
    process(record);
} finally {
    acknowledgment.acknowledge(); // Wrong: errors still advance the offset
}
```

`finally` runs on both success and failure. Acknowledging in this block can confirm a record whose side effects never completed. Acknowledge only on branches with a finalized outcome.

## 6. Manual Acknowledgment and Asynchronous Processing

By default, listeners process records on the consumer thread and acknowledge before returning. Offloading work to an executor and returning immediately can cause the container to treat the listener as complete depending on mode, while the worker has not yet finished. This is an easy way to lose data.

Unsafe example:

```java
@KafkaListener(topics = "orders.events")
public void onOrder(OrderEvent event, Acknowledgment ack) {
    executor.submit(() -> projectionService.apply(event));
    ack.acknowledge(); // Worker might still be running
}
```

Only use asynchronous acknowledgments when `asyncAcks` is configured and understood, or when using an async listener return type supported by your Spring Kafka version. Never pass `KafkaConsumer` or consumer APIs to worker threads.

### 6.1. `asyncAcks`

Since Spring Kafka 2.8, containers support out-of-order acknowledgments with `asyncAcks=true` in manual ack modes. The container records out-of-order acknowledgments and delays commits until any missing offsets in the poll have been acknowledged. While gaps exist, the consumer is paused to avoid fetching further data past unfinished boundaries.

Example configuration:

```java
factory.getContainerProperties().setAckMode(ContainerProperties.AckMode.MANUAL);
factory.getContainerProperties().setAsyncAcks(true);
```

When using `asyncAcks`:

- Workers can acknowledge completions out of poll order.
- The container commits only once earlier gaps are filled.
- If the process crashes before the entire poll batch is acknowledged/committed, some already-processed records may be redelivered.
- `nack()` is incompatible with `asyncAcks`.
- A bounded worker pool and backpressure are required; do not dispatch unboundedly.

`asyncAcks` does not provide exactly-once side effects on its own. Databases/APIs still require idempotency. If business ordering within a partition matters, do not process events for the same aggregate concurrently just because the container supports out-of-order acknowledgments.

### 6.2. When Not to Use `asyncAcks`

If a listener runs fast and sequentially, standard manual acknowledgment is easier to operate. Use `asyncAcks` when the workload genuinely requires worker concurrency and can accept pause/commit-gap mechanics. Measure queue depth, processing latency, pause duration, and post-restart duplicates before rolling out broadly.

## 7. `nack()` and Reprocessing Unfinished Portions

`Acknowledgment.nack()` lets a listener report that a record or part of a batch could not be processed and ask the container to redeliver from that position after a wait period. For record listeners, records prior to the failure point in the poll may be committed; the failed record and subsequent records are sought to be read again.

For batch listeners, `nack(index, sleep)` specifies the first index that failed; items before the index are acknowledged, while the failing item and later ones are re-read according to container semantics. Overload parameter types vary by Spring Kafka version (`long` or `Duration`); use the API provided by your runtime dependency.

Key constraints:

- Call `nack()` on the listener/consumer thread.
- Call it at most once per delivery, and do not also acknowledge the same record after nacking.
- Sleep duration must align with `max.poll.interval.ms` and container configuration.
- `nack()` cannot be used with `asyncAcks`.
- If side effects occurred before nacking, redelivery can repeat side effects; idempotency is required.

Do not use `nack()` as a general substitute for retry topics or DLTs. For brief transient failures, short backoff may fit; for poison records or prolonged failures, use bounded retries and recover to a DLT so partitions are not blocked indefinitely.

## 8. Batch Listeners and Acknowledgment Boundaries

Batch listeners receive multiple records in one invocation. With `AckMode.BATCH`, the container commits only when the listener succeeds across the entire batch. If the listener processes 99 records and fails on the 100th, the batch may be redelivered per the error handler; those first 99 records may run again.

```java
@KafkaListener(topics = "orders.events", groupId = "orders-batch")
public void onBatch(List<ConsumerRecord<String, OrderEvent>> records) {
    for (ConsumerRecord<String, OrderEvent> record : records) {
        projectionService.apply(record.value());
    }
}
```

If the method returns normally, the container considers the batch finished per AckMode. If an exception escapes, the error handler manages retry/recovery. Do not catch exceptions inside the loop and return normally if failing records remain unresolved.

### 8.1. Manual Ack for an Entire Batch

With `AckMode.MANUAL`, the listener can acknowledge after the whole batch finishes successfully:

```java
@KafkaListener(topics = "orders.events", groupId = "orders-batch")
public void onBatch(
        List<ConsumerRecord<String, OrderEvent>> records,
        Acknowledgment acknowledgment) {

    for (ConsumerRecord<String, OrderEvent> record : records) {
        projectionService.apply(record.value());
    }

    acknowledgment.acknowledge();
}
```

If a record throws an exception, `acknowledge()` is skipped and the error handler governs retry/recovery. Side effects prior to the failing record may execute again; protect them using event IDs/inbox.

### 8.2. Partial Batch Acknowledgment

Since Spring Kafka 3.0.10, batch listeners can call `Acknowledgment.acknowledge(index)` to confirm a prefix of the batch. This requires `AckMode.MANUAL_IMMEDIATE`, must be called on the listener thread, and the index must lie within the batch and increase monotonically across acknowledgments.

Example configuration:

```yaml
spring:
  kafka:
    listener:
      type: batch
      ack-mode: manual_immediate
```

Example listener:

```java
@KafkaListener(topics = "orders.events", groupId = "orders-batch")
public void onBatch(
        List<ConsumerRecord<String, OrderEvent>> records,
        Acknowledgment acknowledgment) {

    for (int index = 0; index < records.size(); index++) {
        projectionService.apply(records.get(index).value());

        if (index == 4 && index < records.size() - 1) {
            // Confirm prefix from start of batch through index 4 (inclusive).
            acknowledgment.acknowledge(index);
        }
    }

    // Confirm remaining records after all have succeeded.
    acknowledgment.acknowledge(records.size() - 1);
}
```

Partial acknowledgment confirms prefixes in batch order, not arbitrary out-of-order indexes. If an error occurs after a partial ack, the confirmed prefix may not be redelivered; the remainder is handled by the container/error handler. Side effects before an ack boundary still require idempotency in case of crashes before commit.

### 8.3. Batch Listeners and `BatchListenerFailedException`

When the listener knows which record failed, it can throw `BatchListenerFailedException` with the corresponding index or record. `DefaultErrorHandler` uses this information to handle prior records and retry/recover from the failure point rather than blindly retrying the entire batch.

```java
@KafkaListener(topics = "orders.events", groupId = "orders-batch")
public void onBatch(List<ConsumerRecord<String, OrderEvent>> records) {
    for (int index = 0; index < records.size(); index++) {
        try {
            projectionService.apply(records.get(index).value());
        } catch (Exception ex) {
            throw new BatchListenerFailedException(
                    "Failed to process batch record at index " + index,
                    ex,
                    index);
        }
    }
}
```

Constructor overloads vary by version; use the overload accepting index or record available in your API. If the failing index is not specified, the container may retry the entire batch, so batch handlers should be idempotent.

## 9. Error Handler Governs Retries and Recovery

`AckMode` governs commit timing for completed work. `CommonErrorHandler`/`DefaultErrorHandler` governs what happens when a listener throws an exception: retries, backoff, recovery, seeks, and how the container proceeds.

Example configuring `DefaultErrorHandler` with bounded retries and a DLT recoverer:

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

Here, `FixedBackOff(1000, 2)` configures two retries after the initial delivery, spaced one second apart. Non-retryable exceptions go straight to the recoverer. Consider a record recovered only when DLT publishing succeeds; if sending to the DLT fails, do not advance the input offset as if recovery succeeded. Check `failIfSendResultIsError`, `ackAfterHandle`, and `commitRecovered` for your AckMode and Spring Kafka version.

### 9.1. Committing After Recovery

With error handlers, clarify what component confirms the offset after recovery:

- `ackAfterHandle` controls whether the container commits after the error handler processes an exception and returns normally.
- `commitRecovered` enables committing offsets of recovered records in supported setups; with manual acknowledgment, this often requires `MANUAL_IMMEDIATE`.
- When using Kafka transactions, recovery and offsets may need to participate in the transaction per transactional container configuration.

Do not copy-paste these flags blindly. Check your AckMode, transactional/non-transactional container settings, and exact version documentation. The general rule remains: recovery must succeed before the input offset is confirmed.

## 10. Kafka Transactions and Listener Acknowledgment

When a listener container is configured with a Kafka transaction manager, the container can include output records and input offsets in the same Kafka transaction. If the listener succeeds, the transaction commits; if the listener throws an exception, the transaction aborts and input offsets are not committed in that transaction.

```mermaid
sequenceDiagram
    participant C as Listener container
    participant L as Listener
    participant P as Transactional Kafka producer
    participant K as Kafka coordinator
    C->>P: Begin transaction
    C->>L: Deliver input record
    L->>P: Send output record(s)
    L-->>C: Listener returns successfully
    C->>P: Send input offsets to transaction
    C->>K: Commit transaction
    K-->>C: Commit success
```

This underpins Kafka-to-Kafka exactly-once processing when the producer is transactional, offsets commit within the transaction, and downstream consumers use `read_committed`. `AckMode` does not create transactions by itself; you must configure `KafkaTransactionManager`/a producer factory with `transactional.id` and the corresponding listener container.

Kafka transactions do not automatically encompass PostgreSQL transactions, HTTP requests, emails, or other external systems. If a listener updates a database and the Kafka transaction aborts, the database side effect may remain while the record is redelivered. Use inbox/outbox, idempotency, or reconciliation for anything outside Kafka.

## 11. Rebalances and Uncommitted Acknowledgments

Partitions can be revoked when a consumer leaves the group, misses heartbeats, exceeds `max.poll.interval.ms`, or when group membership changes. During a rebalance, uncommitted offsets are not durably recorded. The new owner may receive records starting from the last committed offset.

With manual acknowledgment:

- If the listener has not acknowledged a record, it may be redelivered after a rebalance.
- If side effects completed before the commit finished, side effects may run again.
- If the listener acknowledged but the commit failed or the response was lost, the commit outcome may be ambiguous.
- If acknowledgments arrive from worker threads, `asyncAcks` and proper lifecycle handling are needed; late worker completions after revocation must remain idempotent.

Keep per-poll processing within `max.poll.interval.ms`. Manual acknowledgment does not permit blocking the listener indefinitely without polling. For long-running work, consider retry topics, bounded worker pools, and proper async acknowledgments.

## 12. Sync Commits, Async Commits, and Ambiguous Outcomes

Containers can commit via `commitSync()` or `commitAsync()` depending on `syncCommits`.

| Commit Style | Characteristics | Considerations |
|---|---|---|
| Sync commit | Waits for broker response | Easy to detect commit errors at the commit point, but blocks the listener thread |
| Async commit | Sends request and receives callback | Reduces wait time; must monitor callbacks and avoid out-of-order commits |

A timeout does not always mean the broker failed to store the offset. The broker may have committed while the response was lost. Applications should tolerate redelivery and protect side effects with idempotency.

If committing asynchronously multiple times, an older commit completing after a newer one could roll offsets backward unless commits are serialized/coordinated. Spring Kafka containers manage commits according to their own semantics; when using the consumer API directly, never fire uncoordinated async commit maps out of order.

## 13. Choosing AckMode by Scenario

| Requirement | Recommendation | Reason |
|---|---|---|
| Fast, sequential record listener | `RECORD` or `BATCH` | Choose between per-record commits and poll-batch commits |
| Listener confirms only after business service succeeds | `MANUAL` | Ack boundary lives in listener code |
| Immediate commit on listener thread per record | `MANUAL_IMMEDIATE` | Commits when ack is called on the consumer thread |
| Batch listener processing whole batches | `BATCH` or `MANUAL` | Commits only when the batch/ack boundary completes |
| Batch listener confirming finished prefixes | `MANUAL_IMMEDIATE` + partial batch ack (Spring Kafka 3.0.10+) | Commits contiguous processed prefixes |
| Parallel worker processing with out-of-order acks | Manual mode + `asyncAcks` | Container waits for gaps to close; requires idempotency and backpressure |
| Short retries for failing records | Error handler/backoff, optionally with `nack()` | Avoids committing past failing records |
| Kafka-to-Kafka consume-transform-produce exactly-once | Transactional listener container | Output and input offsets share a transaction |
| Write DB then ack Kafka | DB transaction completes before ack, plus inbox/idempotency | DB and Kafka are not automatically atomic |

No single AckMode is optimal for every workload. Choose based on commit cost, poll batch size, ordering requirements, retry policy, and how much duplicate execution side effects can tolerate.

## 14. Lab: Observing AckModes

This lab uses topic `orders-lab`, consumer group `ack-lab`, and a Spring Kafka listener. Send at least 20 records so each poll can return multiple records.

### 14.1. Testing `BATCH`

Set:

```yaml
spring:
  kafka:
    consumer:
      group-id: ack-lab
      enable-auto-commit: false
      max-poll-records: 10
    listener:
      ack-mode: batch
```

Log topic, partition, and offset in the listener. Inspect committed offsets using:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group ack-lab
```

Confirm offsets advance only after all records in the poll batch succeed.

### 14.2. Testing `RECORD`

Switch to `ack-mode: record`. Add a brief delay between records and observe committed offsets advancing after each listener completion. Compare commit counts and throughput against `BATCH`.

### 14.3. Testing `MANUAL`

Switch to `ack-mode: manual` and add an `Acknowledgment` parameter. Call `acknowledge()` only after processing. Throw an exception before the ack line to observe retries per the error handler; then let processing succeed and confirm the offset advances.

### 14.4. Testing a Crash After Side Effect Before Ack

Have the listener update a database table, then pause before `acknowledge()`. Kill the process during this window and restart it in the same group. The record may be redelivered. Add an inbox table with a unique constraint on event ID and repeat the test to verify side effects are not duplicated.

### 14.5. Testing Partial Batch Acknowledgment

Use a batch listener, `AckMode.MANUAL_IMMEDIATE`, and Spring Kafka 3.0.10 or newer. Confirm a prefix via `acknowledge(index)`, then trigger an error in the remaining items. Observe committed offsets and redelivered records. Repeat with a crash right after partial ack to see the distinct boundary between confirmed and unconfirmed records.

Record results for each mode: commit count, committed offset, redelivered records on crash, and batch processing duration.

## 15. Monitoring and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Offset does not advance despite listener success | Manual mode missed acknowledge or commit failed | Check ack code, commit callbacks, and container logs |
| Offset advances while business data is missing | Ack happened before DB transaction commit or exception was swallowed | Move ack after transaction; never acknowledge in `finally` |
| Records processed repeatedly after restart | Crash after side effect before commit | Inbox/deduplication and idempotent handlers |
| `MANUAL_IMMEDIATE` does not commit immediately as expected | Ack called from another thread or mixed threads | Call on listener thread or design `asyncAcks` properly |
| Consumer pauses after async ack | Unfilled acknowledgment gap exists | Inspect failed workers/lost callbacks and in-flight tasks |
| Batch redelivered repeatedly | Listener fails to identify failing record or retries entire batch | Use `BatchListenerFailedException`/partial batch ack |
| Record appears in DLT while input still re-reads | Crash after DLT publish before input commit | Dedupe DLT by source identity or use Kafka transactions |
| Frequent rebalances | Listener takes too long, poll interval exceeded | Reduce batch size, optimize processing, or offload to bounded workers |
| Commit timeout yet offset advanced | Response lost after broker commit | Tolerate redelivery with idempotency |
| Out-of-order side effects within the same partition | Parallel workers finish out of order | Serialize per partition/aggregate |

Metrics to monitor:

- Listener processing latency and batch size.
- Commit latency, commit failures, and commit frequency.
- Consumer lag per partition and oldest record age.
- Retry count, recover/DLT count, and error handler invocations.
- Pending acknowledgments, async ack gaps, and pause duration.
- Rebalance count/duration and `max.poll.interval` violations.
- Duplicate event count and idempotency conflicts.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `acknowledge()` always commits immediately | Offsets may simply be queued under `MANUAL` | Choose correctly between `MANUAL` and `MANUAL_IMMEDIATE` |
| Acknowledging before DB commit | Records can be skipped even though DB rolled back | Finish the transactional service call before acking |
| Catching all exceptions and returning | Container treats listener as successful and may commit | Return only on intentional recovery/skip; rethrow unhandled errors |
| Acknowledging inside `finally` | Commits even failed records | Ack only in success/recovery branches |
| Calling `MANUAL_IMMEDIATE` from arbitrary workers | Commit timing depends on thread/container | Ack on listener thread or configure `asyncAcks` properly |
| Using `asyncAcks` without monitoring gaps | Prolonged consumer pauses and rising lag | Monitor worker completion and handle callback errors |
| Combining `nack()` with `asyncAcks` | Unsupported configuration | Pick one compatible mechanism |
| Expecting batch listeners to commit per record with `RECORD` | Ack boundary does not match listener type | Use BATCH/manual/partial batch ack |
| Confusing AckMode with error handler | Errors fail to retry or recover as expected | Configure error handler/backoff/DLT separately |
| Thinking Kafka transactions cover databases | Non-Kafka side effects may not roll back | Use inbox/outbox/idempotency or sagas |

## 17. Production Checklist

- [ ] `enable.auto.commit=false` so the container manages commits.
- [ ] AckMode matches record vs. batch listener.
- [ ] Listener acknowledges only after durable side effects complete.
- [ ] Database transactions commit before Kafka acknowledgment.
- [ ] Side effects are idempotent by event ID to survive redelivery.
- [ ] Manual ack is never called in `finally` or after swallowing exceptions.
- [ ] `MANUAL_IMMEDIATE` is called on the listener thread if immediate commit is required.
- [ ] `asyncAcks` has a bounded worker pool, gap tracking, and backpressure.
- [ ] `nack()` is not combined with `asyncAcks`.
- [ ] Batch listeners have error handling that identifies failing records/indexes.
- [ ] Partial batch ack is only used on supported versions and conditions.
- [ ] DLT publishing succeeds before input offsets are confirmed.
- [ ] Transactional containers have proper producer/transaction manager configuration.
- [ ] Commit failures, lag, retries, DLT, rebalances, and duplicates are monitored.
- [ ] Crashes before/after side effects, acks, and commits have been tested.

## 18. Self-Check Questions

1. Why is the committed offset the next position to read?
2. How do `RECORD` and `BATCH` differ in commit boundaries?
3. Why does `MANUAL` not mean committing immediately upon calling `acknowledge()`?
4. Under what condition does `MANUAL_IMMEDIATE` commit immediately?
5. Why must acknowledgment happen after the database transaction finishes?
6. If the DB commit succeeds but the Kafka commit fails, what can happen?
7. How does `asyncAcks` handle out-of-order acknowledgments?
8. Why is `nack()` incompatible with `asyncAcks`?
9. Which API lets a batch listener pinpoint the failing record?
10. Which AckMode and version does partial batch acknowledgment require?
11. How do Kafka transactions protect input offsets and output records?
12. Which metrics help detect acknowledgment gaps or commit failures?

## References

- [Spring for Apache Kafka — Message Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html): AckMode, commit timing, manual acknowledgment, asyncAcks, and container properties.
- [Spring for Apache Kafka — Annotation Error Handling](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html): DefaultErrorHandler, retries, recovery, and batch listener failures.
- [Spring for Apache Kafka — Transactions](https://docs.spring.io/spring-kafka/reference/kafka/transactions.html): transactional listener containers, KafkaTransactionManager, and transactional offset commits.
- [Spring for Apache Kafka — Batch Listeners](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/listener-annotation.html): record/batch listeners and acknowledgment APIs.
- [Apache Kafka — Consumer API](https://kafka.apache.org/documentation/#consumerapi): committed offsets, commitSync/commitAsync, and consumer positions.

> AckMode defines the commit boundary managed by the container; manual acknowledgment gives the listener control over when processing is complete. Place acknowledgments after durable side effects, commit at appropriate batch/partition boundaries, and design idempotency for every redelivery window.
