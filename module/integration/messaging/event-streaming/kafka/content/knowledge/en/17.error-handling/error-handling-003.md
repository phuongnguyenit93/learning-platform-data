# In-Place Retries and Their Impact on Polling, Ordering, and Consumer Lag

Kafka consumers typically process records inside a loop calling `poll()`. When a record hits a transient error, the application may reprocess it directly on the consumer thread before moving to the next record. This approach is called in-place retry or blocking retry.

In-place retries are straightforward and can preserve per-partition processing order, but waiting and reprocessing keep the consumer thread busy. If the total elapsed time between two `poll()` calls exceeds `max.poll.interval.ms`, the consumer may lose membership and trigger a rebalance. Meanwhile, subsequent records are blocked, offsets remain uncommitted, and consumer lag can grow.

This lesson analyzes the impact of in-place retries on the poll loop, ordering, offsets, and lag, then compares them with pause/resume, retry topics, and dead-letter topics to help choose the right approach.

## 1. Where Do In-Place Retries Occur?

In a standard Java consumer, a single thread owns `KafkaConsumer` and performs `poll()`, record processing, offset commits, and partition control. In-place retries typically run directly on this thread:

1. The consumer calls `poll()` and receives a batch.
2. The application processes the first record.
3. If the handler hits a transient error, the application waits for backoff and invokes the handler again.
4. Only after the record succeeds or is resolved per the error policy does the application move to the next record.
5. After finishing the batch, the application commits offsets and calls `poll()` again.

~~~mermaid
flowchart TD
    A["poll() receives batch"] --> B["Process current record"]
    B --> C{"Processing succeeded?"}
    C -->|Yes| D["Move to next record"]
    C -->|No| E{"Retries remaining?"}
    E -->|Yes| F["Backoff on consumer thread"]
    F --> B
    E -->|No| G["Stop batch / DLT / error handling"]
    D --> H{"More records in batch?"}
    H -->|Yes| B
    H -->|No| I["Commit processed offsets"]
    I --> J["Next poll()"]
~~~

The defining characteristic is that the consumer does not fetch the next batch while waiting to retry. The next `poll()` occurs only after current processing finishes.

## 2. Why Can In-Place Retries Affect `max.poll.interval.ms`?

`max.poll.interval.ms` caps the maximum time between two `poll()` calls. It detects consumers that are no longer making processing progress, distinct from heartbeat/session timeouts.

For a batch, the interval between polls may consist of:

`T_poll_gap = T_process_batch + T_retry_backoff + T_commit + T_application_overhead`

Where:

- `T_process_batch`: total time spent processing records in the batch.
- `T_retry_backoff`: total wait time between retry attempts.
- `T_commit`: time to commit offsets or complete transactions.
- `T_application_overhead`: serialization, logging, GC, and auxiliary work.

Suppose:

| Component | Duration |
|---|---:|
| Processing normal records | 18 seconds |
| One failing record, retries, and backoff | 75 seconds |
| Offset commit | 2 seconds |
| Total gap between polls | 95 seconds |

If `max.poll.interval.ms=60000`, the 95-second gap exceeds the limit. The consumer may be considered stalled and leave the group. Partitions can then be reassigned to another consumer while the old thread is still executing the handler or retrying.

### 2.1. Heartbeats Do Not Substitute for Poll Progress

Kafka consumers use heartbeats so the coordinator knows members remain active in the group. Under the classic protocol, heartbeats are normally sent by a background client thread. However, active heartbeats do not allow a consumer to skip `poll()` indefinitely.

`max.poll.interval.ms` tracks poll loop progress. If the application holds the thread in retries for too long, the consumer can lose membership even though heartbeats were previously healthy.

With static membership (`group.instance.id`), exceeding the max poll interval causes the client to stop sending heartbeats; partition revocation may wait until the session timeout. This can keep partitions held longer if an instance has genuinely hung. Exact details depend on the protocol and client/broker versions.

### 2.2. Tuning `max.poll.records` Alongside `max.poll.interval.ms`

`max.poll.records` limits how many records a single poll returns. Lowering this value reduces batch processing time and the number of records reprocessed on failure. However, setting it too low can hurt throughput by increasing poll/request overhead.

Do not rely solely on average processing times. Use p95/p99 latencies and worst-case retry scenarios to set limits with a safety margin.

## 3. How Do In-Place Retries Affect Ordering?

In-place retries provide a major benefit: if the consumer only advances after the current record succeeds, per-partition processing order is preserved.

For example, partition `orders-0` contains these records:

| Offset | Event | Outcome |
|---:|---|---|
| 100 | OrderCreated | Succeeded |
| 101 | PaymentAuthorized | Transient error, retrying |
| 102 | OrderPacked | Pending |
| 103 | OrderShipped | Pending |

The consumer retries offset 101 first. Once offset 101 succeeds, it processes 102 and then 103. Thus, later events in the same partition never overtake the failing event.

### 3.1. Head-of-Line Blocking

Preserving order comes with a cost: one failing record can block all subsequent records in the same partition. This is known as head-of-line blocking.

If a single consumer thread processes multiple partitions sequentially, synchronous retries can also stall other partitions assigned to that consumer, even when only one partition has a failing record.

Suppose a consumer owns three partitions:

~~~text
orders-0: offset 100 failed and retrying
orders-1: offset 220 ready to process
orders-2: offset 310 ready to process
~~~

If the handler retries offset 100 by sleeping on the consumer thread, offsets 220 and 310 must wait too. This is the difference between blocking the entire consumer thread and pausing only a single partition.

### 3.2. Skipping the Failing Record and Processing Later Ones

If the application exhausts retries yet proceeds to process offsets 102 and 103, business ordering can break. For example, `OrderShipped` might be processed before `PaymentAuthorized` succeeds.

If offset 104 is committed after processing 102 and 103, the consumer will skip offset 101 on restart. Therefore, never commit past an unresolved record if ordering and zero data loss are required.

When retries are exhausted, explicitly choose one policy:

- Stop partition processing so the record can be re-read.
- Publish the record to a DLT successfully and treat it as resolved under business policy.
- Move the record to a dedicated retry workflow while protecting ordering if required.
- Record a permanent error and commit only when business rules allow skipping that event.

Never merely log an error and continue as if the record succeeded.

## 4. How Do In-Place Retries Impact Consumer Lag?

Consumer lag is typically tracked as the gap between the log end offset and the group's committed offset per partition. During in-place retries:

- Producers may continue appending new records.
- The consumer has not processed the current or subsequent records.
- Offset commits usually stop advancing.
- The gap between end offset and committed offset widens.

Example:

| Time | Log End Offset | Committed Offset | Offset Lag |
|---|---:|---:|---:|
| Before failure | 1000 | 950 | 50 |
| After 30s of retries | 1120 | 950 | 170 |
| Retry succeeds and resumes | 1150 | 1080 | 70 |

Rising lag does not necessarily mean a consumer has died. It may be waiting on retries, processing a slow record, or awaiting a batch commit.

Offset lag also does not always equal the exact count of readable records: log compaction, transactions, and offset gaps can make offset distance differ from actual record counts. Track record lag, oldest unprocessed record age, processing duration, and commit latency as well.

### 4.1. Distinguishing Types of Delay

| Metric | What Does It Indicate? |
|---|---|
| Consumer lag | Consumer progress relative to log end |
| Processing duration | Time taken by handler to process a record/batch |
| Retry count/rate | How often records require retries |
| Oldest unprocessed record age | How long the oldest pending record has waited |
| Commit latency | Time for offset commit to complete |
| Poll interval | Elapsed time between polls |

Combining these metrics distinguishes lag caused by retries from low throughput, slow brokers, or overloaded downstreams.

## 5. Designing Bounded In-Place Retries

In-place retries suit fast-recovering transient failures, such as:

- Brief database connection resets.
- Downstream API returning transient 503 errors.
- Rate limits requiring a short wait.
- Lock contention likely to clear quickly.

Do not retry in-place endlessly for data or configuration errors such as invalid schemas, missing permissions, or unmet business preconditions. Those errors usually do not resolve by waiting.

A retry policy should include:

1. Classification of retryable vs. non-retryable errors.
2. Cap on total attempts.
3. Capped exponential backoff.
4. Jitter to prevent multiple consumers from retrying simultaneously.
5. Timeouts for each downstream call.
6. Metrics and logs for each retry attempt.
7. Explicit terminal action upon exhaustion: DLT, pause, stop consumer, or manual handling.

Example backoff schedule:

| Attempt | Base Wait Interval |
|---:|---:|
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1 second |
| 4 | 2 seconds |
| 5 | 4 seconds |

Jitter adds random variation within the selected interval. Cap the maximum wait time so retries cannot grow indefinitely.

Total retry time must fit within the budget between polls. The schedule above is illustrative; actual values must align with downstream SLAs and `max.poll.interval.ms`.

## 6. Java Example: Synchronous Retry on the Consumer Thread

The following example processes records sequentially and retries certain transient failures. When retries are exhausted, the batch is not committed; the application stops so unresolved records can be re-read after the service recovers.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public class InPlaceRetryConsumer {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "orders-in-place-retry"
        );
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 20);
        props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, 120000);

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(props)) {

            consumer.subscribe(List.of("orders"));

            while (true) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(500));

                try {
                    for (ConsumerRecord<String, String> record : records) {
                        processWithRetry(record, 4);
                    }

                    if (!records.isEmpty()) {
                        // Commit after the entire batch succeeds.
                        consumer.commitSync();
                    }

                } catch (RetryExhaustedException exception) {
                    // Do not commit a batch containing unresolved records.
                    // Stop so a supervisor can restart the consumer.
                    throw exception;
                }
            }
        }
    }

    private static void processWithRetry(
            ConsumerRecord<String, String> record,
            int maxAttempts) {

        long delayMs = 250;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                processOrder(record.key(), record.value());
                return;

            } catch (RetryableProcessingException exception) {
                if (attempt == maxAttempts) {
                    throw new RetryExhaustedException(
                        "Retry exhausted at "
                            + record.topic() + "-"
                            + record.partition() + "@"
                            + record.offset(),
                        exception
                    );
                }

                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new RetryExhaustedException(
                        "Retry interrupted",
                        interrupted
                    );
                }

                delayMs = Math.min(delayMs * 2, 4000);

            } catch (PermanentProcessingException exception) {
                throw new RetryExhaustedException(
                    "Non-retryable event",
                    exception
                );
            }
        }
    }

    private static void processOrder(String key, String value) {
        // Invoke business logic; throw RetryableProcessingException
        // only for identified transient errors.
    }

    static class RetryableProcessingException extends RuntimeException {
        RetryableProcessingException(String message) {
            super(message);
        }
    }

    static class PermanentProcessingException extends RuntimeException {
        PermanentProcessingException(String message) {
            super(message);
        }
    }

    static class RetryExhaustedException extends RuntimeException {
        RetryExhaustedException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

This example focuses on semantics rather than a complete production consumer. Add graceful shutdown, logging, metrics, DLT handling, and a restart policy. `Thread.sleep()` intentionally illustrates blocking retry here: while sleeping, the thread does not call `poll()`.

If earlier records in the batch succeeded before a later record exhausted retries, the entire batch may be re-read because the offset was not committed. Handlers must be idempotent so previously successful records do not repeat side effects.

### 6.1. Calculating the Poll Budget

With the example setting `max.poll.interval.ms=120000`, ensure total batch processing, retry, and commit times stay well below 120 seconds with headroom.

Do not count only four retries of a single record. A batch may contain multiple failing records, each consuming retry time. You can reduce `max.poll.records`, limit retry counts, or switch to a mechanism that does not block the poll thread.

## 7. Preserving Order and Managing Offsets on Error

Kafka guarantees ordering within a partition log. Applications must avoid committing offsets past unresolved records.

Suppose a consumer poll receives:

| Partition | Offset | Status |
|---|---:|---|
| orders-0 | 100 | Succeeded |
| orders-0 | 101 | Retrying |
| orders-0 | 102 | Unprocessed |
| orders-1 | 220 | Succeeded |

If offset 101 is unresolved, do not commit offset 103 for partition `orders-0`. Doing so could cause the consumer to skip offsets 101 and 102 upon restart.

With multiple partitions, progress can be committed per partition once records are processed contiguously up to a given offset. For instance, `orders-1` can be committed at 221 while `orders-0` does not advance beyond 101, provided you build an accurate offset map and ensure no prior record remains incomplete in that partition.

Processing an entire batch sequentially and calling `commitSync()` only after all records succeed is simpler, though one failing record forces other records in the batch to be reprocessed. This is a trade-off between simplicity and independent per-partition progress.

## 8. When to Use `pause`/`resume` Instead of `sleep`?

If only one partition has a failing record, you may want to pause that partition while continuing to poll others. `KafkaConsumer` provides `pause()` and `resume()`.

General pattern:

1. The consumer thread detects a failing record in partition P.
2. Record the failing record and its next retry timestamp.
3. Call `pause(P)` to stop `poll()` from returning more records from that partition.
4. Keep calling `poll()` periodically to maintain group membership and process other partitions.
5. When retry is due, reprocess the pending record.
6. Only after the record succeeds or is handled per error policy, resume partition P.

Advantages:

- A failing partition does not necessarily stall other partitions.
- The consumer keeps polling, reducing the risk of exceeding `max.poll.interval.ms`.
- Individual partitions can be throttled when a downstream fails.

Trade-offs:

- Must manage retry state per partition.
- Must ensure subsequent records on the paused partition do not overtake the failing record.
- Must compute contiguous commit offsets per partition.
- All `KafkaConsumer` operations must still execute on the owning consumer thread.
- If retry state lives only in memory, process restarts lose the retry schedule; uncommitted offsets enable re-reading, but the application must restore state properly.

Never call `pause()`, `resume()`, `poll()`, or commit from a worker thread that does not own the `KafkaConsumer`. Workers can send results back to the consumer thread via a queue; the owner thread performs Kafka operations.

## 9. Retry Topics and Dead-Letter Topics

Retry topics move failing records to another topic to be retried after a wait period. Dead-letter topics (DLTs) store records that have exhausted retries or encountered non-automatically-recoverable errors.

Example:

~~~mermaid
flowchart LR
    A["orders"] --> B["Consumer"]
    B -->|Success| C["Output / Database"]
    B -->|Transient error| D["orders-retry"]
    D --> E["Retry consumer"]
    E -->|Success| C
    E -->|Retries exhausted| F["orders.DLT"]
~~~

Advantages:

- The main consumer avoids long sleeps.
- Different delays can be configured per retry count.
- Retry processing capacity can be scaled separately from the main flow.
- DLTs isolate poison messages for investigation.

A major drawback is that retry topics can alter ordering. When offset 101 is routed to a retry topic, the main consumer can proceed with offsets 102 and 103. When retried event 101 returns later, the later events have already been processed.

If per-aggregate ordering is mandatory, use safeguards such as pausing the partition, sequence/version checks, or per-partition/per-key retry coordination so later events do not overtake earlier ones. Simply using the same Kafka key on a retry topic does not enforce ordering across separate topics.

### 9.1. DLT Publishing and Offset Commits Must Be Reliable

If an application publishes a record to a DLT and then commits the input offset as two separate operations, the process may crash after the DLT publish but before the offset commit. Upon restart, the input record is re-read and can create a duplicate DLT entry.

Ways to mitigate this risk:

- Retain the original event ID so DLT consumers can deduplicate.
- Use Kafka transactions to write to DLT/output and commit input offsets atomically when both reside in Kafka.
- If the DLT target is external to Kafka, use an outbox/inbox or matching idempotency mechanism.

DLTs must not silently drop events. Include error metadata, attempt count, timestamp, consumer group, and source topic/partition/offset.

## 10. Comparing Retry Strategies

| Strategy | Poll Thread | Partition Ordering | Consumer Lag | Complexity |
|---|---|---|---|---|
| In-place retry with sleep | Blocked during retry | Preserved if later records are not processed | Can spike quickly | Low |
| Pause one partition and keep polling | Continues polling other partitions | Preserved if failing partition does not advance | Lag concentrates on paused partition | Medium/High |
| Retry topic | Main consumer continues | May reorder when later events bypass | Main topic lag drops; retry lag rises | Medium |
| DLT after retry exhaustion | Main consumer continues after DLT handoff | May skip failing event per policy | Reduces main flow lag | Medium |
| Stop consumer and re-read on restart | Consumer stops or rebalances | Never skips uncommitted records | Lag grows while stopped | Low to Medium |

No single strategy fits every system. Choose based on ordering requirements, SLAs, failure modes, recovery times, and lag tolerance.

## 11. Spring Kafka: Blocking Retry vs. Non-Blocking Retry

Spring Kafka provides error-handling mechanisms at the listener container level. Depending on version, common choices include:

- `DefaultErrorHandler` with `BackOff` for blocking retries, followed by recovery or DLT routing.
- `@RetryableTopic` to set up retry topics and non-blocking retry flows.
- `DeadLetterPublishingRecoverer` to publish unprocessable records to a DLT.

Conceptual blocking retry configuration example:

~~~java
@Bean
DefaultErrorHandler errorHandler(
        DeadLetterPublishingRecoverer recoverer) {

    FixedBackOff backOff = new FixedBackOff(
        1000L,
        3L
    );

    return new DefaultErrorHandler(recoverer, backOff);
}
~~~

This example retries with a fixed delay before invoking the recoverer. Configure matching serializers, DLT destinations, acknowledgment modes, and transaction semantics for your application. Exact APIs and how containers execute backoff can differ across Spring Kafka versions.

Non-blocking retry example:

~~~java
@RetryableTopic(
    attempts = "4",
    backoff = @Backoff(
        delay = 1000,
        multiplier = 2.0
    )
)
@KafkaListener(
    topics = "orders",
    groupId = "orders-service"
)
public void onOrder(OrderEvent event) {
    orderService.process(event);
}
~~~

Non-blocking retry routes records through scheduled retry topics. It lets the main consumer keep processing other records, though it can alter ordering. Do not use it for flows requiring strict ordering without sequence guards or proper coordination.

With Spring Kafka, verify the exact version to understand retry handlers, container pausing backoff, transactions, and DLT behavior. Do not mix settings from different versions.

## 12. Classify Errors Before Retrying

Not every error resolves by trying again.

| Error Type | Examples | Handling Approach |
|---|---|---|
| Transient | Short timeout, HTTP 503, connection reset | Bounded retry with backoff |
| Rate limit | HTTP 429 | Honor `Retry-After` if available, add jitter |
| Data error | Malformed JSON, invalid schema | Do not retry endlessly; DLT or fix data |
| Config/permission error | Authorization failure, missing topic due to misconfiguration | Fix configuration or permissions |
| Permanent business error | Ineligible order | Record business outcome or DLT per policy |
| Ambiguous error | Timeout after downstream may have applied side effect | Retry only if handler is idempotent or uses an idempotency key |

If downstream already applied the side effect but the response was lost, a retry could repeat the side effect. Protect with stable event IDs, unique constraints, or idempotency keys.

## 13. Monitoring Retries and Consumer Lag

Useful metrics:

- Retry attempts by topic, partition, and exception type.
- Retry exhausted count.
- Per-partition consumer lag.
- Oldest unprocessed record age.
- Poll interval and batch processing duration.
- Processing duration p95/p99.
- Commit latency.
- Pause duration and number of paused partitions.
- Retry topic lag and DLT ingress rate.
- Rebalance count and member departure reasons.

Some diagnostic interpretations:

| Observation | Likely Cause |
|---|---|
| Lag rises while retry count rises | Downstream or a specific event type is failing |
| Lag rises with low retries and high processing duration | Slow handler or oversized batches |
| Rebalances increase after retry bursts | Poll gap may exceed `max.poll.interval.ms` |
| Main topic lag drops while retry topic lag grows | Work shifted to the retry pipeline |
| DLT spikes suddenly | Data errors, config errors, or unrecovered downstream outage |
| One partition lags far more than others | Hot key, poison message, or partition-specific bottleneck |

Do not alert on absolute lag alone. Combine lag growth rate, oldest record age, and business processing SLAs.

## 14. Process for Selecting a Retry Strategy

Follow this decision process:

1. Determine whether the error is retryable.
2. Estimate expected downstream recovery duration.
3. Define ordering requirements per partition/key.
4. Compare batch processing plus retry time against `max.poll.interval.ms`.
5. If errors are brief and ordering is critical, consider bounded in-place retries.
6. If only one partition fails while others must continue, consider pausing that partition and continuing to poll.
7. If long delays are needed and global ordering loss is acceptable, consider retry topics.
8. Upon retry exhaustion, route to a DLT or manual handling; never silently drop records.
9. Ensure handlers are idempotent and offsets advance only after successful processing or recovery.
10. Test crashes, rebalances, downstream outages, and replays before deploying.

## 15. In-Place Retry Operational Checklist

- [ ] Retry only transient errors; data/configuration errors have separate policies.
- [ ] Retry count is bounded.
- [ ] Backoff is capped and uses jitter when multiple consumers exist.
- [ ] Downstream timeouts fit inside the poll time budget.
- [ ] Total batch processing time plus retries and commits is accounted for.
- [ ] `max.poll.interval.ms` includes headroom over p95/p99.
- [ ] `max.poll.records` matches actual processing times.
- [ ] Later records are not processed past an unresolved earlier record if ordering is needed.
- [ ] Offsets are never committed past unresolved records.
- [ ] Handlers are idempotent to tolerate batch re-reads.
- [ ] Clear exhaustion policy exists: pause, DLT, or stop.
- [ ] Retry counts, poll intervals, lag, and oldest record age are monitored.
- [ ] Downstream outages and rebalances during retries have been tested.

In-place retries keep a failing record within the current processing thread, preserving per-partition order as long as the consumer does not advance past it. In return, retry wait times occupy the poll thread, slow down other partitions on the same consumer, increase lag, and risk exceeding `max.poll.interval.ms`. Use bounded in-place retries for fast-recovering failures; for long waits or single-partition stalls, consider `pause`/`resume` or retry topics while protecting offsets, ordering, and side effects through idempotent design.
