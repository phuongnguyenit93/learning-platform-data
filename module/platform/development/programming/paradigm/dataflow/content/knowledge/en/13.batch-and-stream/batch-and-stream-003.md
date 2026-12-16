# Record-at-a-Time and Micro-Batch Processing

## Lesson Objectives

In **Dataflow Programming**, data can be processed immediately as each record arrives or accumulated into small batches and processed together. These two organization models are commonly called **record-at-a-time** and **micro-batch**.

Record-at-a-time pushes each event through the pipeline as soon as possible, fitting applications that need low latency and continuous feedback. Micro-batching collects multiple events over a short duration or until a configured count is reached, then processes them as a group. The latter typically leverages batch operations, vectorization, and more efficient I/O, at the cost of waiting to accumulate data.

After this lesson, learners will be able to:

- Distinguish record-at-a-time, micro-batch, and traditional batch processing.
- Analyze trade-offs across latency, throughput, coordination overhead, and memory.
- Choose triggers by batch size, time, or a hybrid of both.
- Distinguish processing-time micro-batching from event-time windowing.
- Design checkpoints, retries, idempotency, and error handling at record or batch granularity.
- Combine micro-batching with backpressure and bounded buffering.
- Implement a micro-batch worker in Java 17 and evaluate the example's limitations.

## 1. Two Ways to Process Continuous Data

Suppose a source emits order events:

~~~mermaid
flowchart LR
    S["Source"] --> D["Deserialize"]
    D --> V["Validate"]
    V --> E["Enrich"]
    E --> K["Sink"]
~~~

In **record-at-a-time** mode, each event passes through the stages immediately upon arrival:

~~~text
event-1 -> validate -> enrich -> write
event-2 -> validate -> enrich -> write
event-3 -> validate -> enrich -> write
~~~

In **micro-batch** mode, the source or a stage collects a group of events first:

~~~text
Batch 1: [event-1, event-2, event-3, event-4]
          -> validate batch
          -> enrich batch
          -> write batch

Batch 2: [event-5, event-6, event-7, event-8]
          -> validate batch
          -> enrich batch
          -> write batch
~~~

Micro-batching is still streaming data processing over time: batches continue to form as new data arrives. It is not synonymous with traditional batch processing, which typically runs on a previously prepared bounded dataset.

### Record-at-a-Time

An event can be processed independently as soon as data and resources are ready:

~~~java
for (OrderEvent event : incomingEvents) {
    ValidatedOrder order = validate(event);
    sink.write(order);
}
~~~

This is a simple sequential example. A record-at-a-time system can still process multiple events concurrently or asynchronously; the distinction is that each event enters processing logic individually rather than waiting to be grouped into a batch before processing begins.

### Micro-Batch

A stage collects events and emits a batch when a condition is met:

~~~text
flush when:
  batch.size >= maxBatchSize
  OR wait time since first event >= maxBatchAge
~~~

These two conditions are commonly combined. The size limit bounds memory usage and sink operation size; the time limit prevents waiting too long during low traffic.

## 2. Comparing Record-at-a-Time and Micro-Batch

| Criterion | Record-at-a-Time | Micro-Batch |
|---|---|---|
| Processing unit | One event | A group of events |
| Execution timing | When event and dependencies are ready | When batch hits a trigger |
| Latency | Typically lower | Adds batch accumulation wait time |
| Throughput | Depends on per-event overhead | Can be higher by amortizing overhead |
| I/O | Many small operations unless batched at sink | Can use bulk inserts/batch APIs |
| Memory | Less data held before a step | Must retain events in the batch and buffers |
| Errors | Easy to isolate per event | Must define partial vs. whole-batch failure |
| Retries | Retry individual event or operation | Can retry whole batch or failed subset |
| Ordering | Can preserve per-event order | Must define intra-batch and inter-batch ordering |
| Best suited for | Alerts, interactive flows, rapid updates | ETL, bulk writes, vectorized processing |

Neither approach is universally superior. A pipeline can process event-by-event at ingestion, micro-batch at the database write stage, and emit results event-by-event downstream.

### Why Can Micro-Batching Increase Throughput?

Suppose each sink call has a fixed overhead of 4 ms and a per-record cost of 0.2 ms:

~~~text
Record-at-a-time:
  100 calls × (4 ms + 0.2 ms)
  = 420 ms

Micro-batch of 20 records:
  5 calls × (4 ms + 20 × 0.2 ms)
  = 40 ms
~~~

This is a simplified illustrative model. In real systems, network transit, transactions, locks, serialization, API limits, and parallelism can alter results. Gains appear when batch operations reduce fixed overhead per record.

### Why Can Micro-Batching Increase Latency?

The first event in a batch may have to wait for subsequent events to arrive. If the batch size is 100 but the source emits only 10 events/second, a count-only trigger can force the first event to wait around 10 seconds to fill the batch. Time triggers cap accumulation delay, at the cost of producing smaller batches.

## 3. Choosing Triggers: Count, Time, or Hybrid

Three common trigger types:

| Trigger | Emission Condition | Pros | Cons |
|---|---|---|---|
| **Count-based** | N records accumulated | Predictable batch size | Low traffic can wait indefinitely |
| **Time-based** | Interval T elapsed | Regular processing cadence | Batch size fluctuates with load |
| **Hybrid** | N records or T elapsed | Balances throughput and wait time | Must manage timers/deadlines and final flush |

Hybrid example:

~~~text
maxBatchSize = 500 records
maxBatchAge  = 200 milliseconds

If 500 records arrive first:
  flush immediately.

If fewer than 500 records arrived but batch has waited 200 ms:
  flush current batch.
~~~

### Accumulation Time and End-to-End Latency

`maxBatchAge` only bounds **accumulation time** per the chosen trigger. It does not guarantee end-to-end latency is at or below that exact value. After flushing, events still wait on workers, networks, sinks, retries, and other dependencies.

~~~text
end_to_end_latency =
    batching_wait
  + queue_wait
  + processing_time
  + sink_commit_time
  + downstream_wait
~~~

To meet SLAs, measure each component rather than tuning only the batch interval.

### Batch Size and Memory

If average record size is S bytes and a batch holds at most N records:

\[
batchPayload \approx N \times S
\]

For example, 500 records averaging 4 KiB each:

~~~text
500 × 4 KiB = 2,000 KiB ≈ 1.95 MiB
~~~

This covers payload only. You must add object overhead, collection backing arrays, serialization copies, network buffers, and other in-flight batches. If payload sizes vary widely, a count limit alone may not suffice; consider adding a byte-size limit.

## 4. Micro-Batch Differs from Event-Time Windows

These are two related ways of grouping data that answer different questions.

**Micro-batch triggers by processing time or count** decide when the runtime pulls pending data for processing. They typically rely on the processing system's clock or count thresholds.

**Event-time windows** group events by the business timestamp inside each event, such as all events with event time from 10:00 up to 10:05.

~~~mermaid
flowchart TD
    E["Events with eventTime"] --> W["Assign event-time window"]
    W --> M["Processing-time micro-batch trigger"]
    M --> P["Process available events/window state"]
    P --> K["Sink / checkpoint"]
~~~

A single micro-batch can contain events belonging to multiple event-time windows. Conversely, a single event-time window can receive data across multiple micro-batches if events arrive late or triggers fire repeatedly before the window is finalized.

### Example

Suppose the system processes one micro-batch every 1 second:

| Event | Event time | Processing time at arrival |
|---|---|---|
| e1 | 10:00:10 | 10:00:11 |
| e2 | 10:00:45 | 10:00:11 |
| e3 | 10:00:50 | 10:00:12 |
| e4 | 09:59:58 | 10:00:12 |

If the event-time window is 10:00–10:01:

- e1, e2, e3 belong to window 10:00–10:01.
- e4 belongs to the previous window even though it arrived in the current micro-batch.

Grouping strictly by arrival time would assign e4 to the wrong business window. Therefore, do not substitute processing-time batch boundaries for event-time semantics.

### Watermarks and Late Data

With event-time windows, a system can use **watermarks** to estimate when most data prior to a given event time has arrived. Watermarks help decide when to emit window results, though they do not prove no late events remain.

Late-event policies must be explicitly specified:

- Update previously emitted window results.
- Emit corrections/retractions.
- Route late events to a separate branch.
- Drop after allowed lateness and record metrics/audit logs.

Micro-batch triggers themselves do not define this event-time policy.

## 5. Micro-Batch Architecture in Dataflow

A graph can be structured as follows:

~~~mermaid
flowchart LR
    S["Source"] --> Q["Bounded input queue"]
    Q --> A["Batch accumulator"]
    A --> T["Batch transform"]
    T --> V["Validate results"]
    V --> K["Bulk sink"]
    K --> C["Checkpoint / commit"]
~~~

Stages:

1. **Source** reads data from files, brokers, sockets, or APIs.
2. **Bounded input queue** holds data awaiting batching within resource limits.
3. **Batch accumulator** collects events until count or time triggers fire.
4. **Batch transform** runs operations that benefit from group optimization.
5. **Validate results** classifies successful outcomes, business rejections, and technical errors.
6. **Bulk sink** writes multiple results in an appropriate single operation or transaction.
7. **Checkpoint/commit** records the processed boundary according to source and sink contracts.

Stages may run on separate workers. When batch transform slows down, the input queue needs backpressure to slow the source or an explicit overflow policy.

### Not Every Step Needs the Same Batch Size

For example:

- Deserialization may process event-by-event to catch malformed data early.
- Enrichment may batch IDs to call a bulk API.
- Validation may inspect each record within a batch to isolate errors.
- A database sink may write in batches of 200 records.
- Alerting may fire immediately upon hitting a critical error.

Batch boundaries should be placed where clear benefits exist, such as reducing round trips or exploiting vectorized operations. Grouping the entire pipeline into one giant batch increases latency and makes failures harder to isolate.

## 6. Record-Level and Batch-Level Error Handling

In a batch of 100 records, failures can occur at multiple scopes:

| Error Type | Example | Handling to Consider |
|---|---|---|
| Record-level validation | One record misses `customerId` | Route that record alone to rejected/error output |
| Record-level business rejection | Order exceeds limit | Return business rejection outcome |
| Batch-level transient failure | Bulk API timeout | Retry the batch or split into smaller batches |
| Batch-level schema/config error | Invalid table schema | Stop/reject batch and alert |
| Partial write | 70/100 records committed, 30 failed | Define commit semantics and reconciliation |
| Process crash | Crash between sink write and checkpoint | Replay possible; requires idempotency/transactions |

### Three Handling Strategies

**Fail batch:** If any record or operation fails, mark the entire batch as failed. This is straightforward if the sink supports atomic transactions; otherwise, partial side effects may already have occurred.

**Partial success:** Track success/failure per record. Requires granular result reporting and matching ACK/commit mechanisms; never mark the whole batch complete just because part of it succeeded.

**Split and retry:** If a batch fails due to specific bad records or request size limits, split it into smaller chunks to isolate the failure. Bound the number of splits/retries to avoid infinite retry storms.

### Example: Splitting a Batch on Bulk Write Failure

~~~text
Batch [1..8] -> write failed

Split:
  [1..4] -> succeeded
  [5..8] -> failed

Split further:
  [5..6] -> succeeded
  [7..8] -> one bad record

Result:
  accepted: committed records
  rejected: identified bad record
  pending/failed: portion without final outcome
~~~

This is an illustrative strategy and does not fit every failure. If the root cause is a database outage, splitting batches will not restore service health; retry budgets and circuit breakers are more appropriate.

## 7. Retries, Idempotency, and Checkpointing

Micro-batching provides a convenient boundary for checkpointing, but **batch boundaries do not automatically create exactly-once processing**.

Example:

~~~text
1. Source reads offsets 100..199
2. Sink writes batch successfully
3. Worker crashes before committing source offset
4. Runtime re-runs batch 100..199
~~~

If the sink re-writes without idempotency, data can be duplicated.

### Concepts to Keep Distinct

- **At-most-once:** Events may be lost if acknowledgments/offsets advance before data is durably persisted.
- **At-least-once:** Events may be reprocessed if unacknowledged; sinks must tolerate duplicates or deduplicate.
- **Exactly-once effect:** Observable outcomes behave as if each event took effect once; requires coordinating checkpoints, transactions, and compatible sinks/sources.

### Common Safeguards

- Attach a stable `eventId` or idempotency key to each record.
- Use upserts, unique constraints, or transactional writes per contract.
- Commit source offsets and sink outputs in a single transaction if supported.
- Use the transactional outbox pattern or a commit protocol across multiple systems.
- Record batch IDs, partitions, and offset ranges for reconciliation/replay.
- Only ACK/commit the source after the sink satisfies defined durability guarantees.

A batch may contain records from multiple partitions. Checkpoints must then track progress per partition/offset; never use a single global offset if it risks skipping uncommitted records in another partition.

### Retry Whole Batch or Individual Records?

| Retry Approach | When Appropriate | Risk |
|---|---|---|
| Retry whole batch | Transient errors with idempotent/transactional sink | Re-writes already succeeded records on partial commit |
| Retry failed records | Per-record outcomes are clearly identified | Many small requests and complex reconciliation |
| Retry uncommitted subset | Sink reports detailed commit status | Requires tracking exact subset |
| Replay from checkpoint | Crash recovery | May reprocess duplicates if sink is non-idempotent |

## 8. Backpressure and Batch Bounds

Micro-batching reduces overhead, yet it can also hold large volumes of data prior to flushing. Bound the following:

- Maximum records per batch.
- Maximum bytes per batch.
- Maximum wait age before flushing a batch.
- Maximum concurrent in-flight batches.
- Maximum batches queued at the sink.
- Retry queues and data awaiting commit.

~~~mermaid
flowchart LR
    S["Source"] --> Q["Bounded queue"]
    Q --> A["Batch builder"]
    A --> W["Batch workers"]
    W --> K["Sink"]
    K -.->|"demand / available capacity"| W
    W -.->|"queue full: backpressure"| Q
    Q -.->|"slow down or wait"| S
~~~

### Computing Backlog When the Sink Is Slow

If the source feeds λ records/second and the sink completes μ records/second:

\[
\Delta backlog \approx \max(0,\lambda-\mu)\times t
\]

For example, source at 2,000 records/second and sink at 1,500 records/second for 30 seconds:

~~~text
backlog growth = (2,000 - 1,500) × 30
               = 15,000 records
~~~

A batch size of 500 does not eliminate the backlog. It only determines how those 15,000 records are grouped into processing units. You need demand propagation, bounded queues, increased sink capacity, or an overload policy to keep it under control.

### Concurrent In-Flight Batches

If each batch holds up to B records and W workers process concurrently, the number of records in active batches is up to:

\[
inFlightRecords \leq B \times W
\]

This is a simple bound for active batches; it excludes input queues, output buffers, retries, and payload copies. If batch sizes or payloads vary, add a byte budget.

## 9. Java 17: Building a Count-and-Time Micro-Batch Worker

The following example uses `ArrayBlockingQueue` to bound input. The worker accumulates up to 4 records or flushes when the first item in a batch has waited 250 ms. A `Stop` signal flushes any remaining partial batch before exiting.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class MicroBatchDemo {
    private sealed interface Message permits Data, Stop {}
    private record Data(long id, String payload) implements Message {}
    private enum Stop implements Message { INSTANCE }

    private static final int QUEUE_CAPACITY = 8;
    private static final int MAX_BATCH_SIZE = 4;
    private static final long MAX_BATCH_AGE_MS = 250;

    private static void flush(List<Data> batch) {
        if (batch.isEmpty()) {
            return;
        }

        // Illustrate a bulk sink operation.
        List<Long> ids = batch.stream().map(Data::id).toList();
        System.out.println("Flush " + batch.size() + " records: " + ids);
        batch.clear();
    }

    private static void consume(BlockingQueue<Message> queue) {
        List<Data> batch = new ArrayList<>(MAX_BATCH_SIZE);
        long deadlineNanos = 0;

        try {
            while (true) {
                long waitNanos = batch.isEmpty()
                    ? TimeUnit.MILLISECONDS.toNanos(MAX_BATCH_AGE_MS)
                    : Math.max(0, deadlineNanos - System.nanoTime());

                Message message = queue.poll(waitNanos, TimeUnit.NANOSECONDS);

                if (message == null) {
                    // Accumulation timeout elapsed; flush if data is held.
                    flush(batch);
                    deadlineNanos = 0;
                    continue;
                }

                if (message == Stop.INSTANCE) {
                    flush(batch); // Flush remaining partial batch.
                    break;
                }

                Data data = (Data) message;
                if (batch.isEmpty()) {
                    deadlineNanos = System.nanoTime()
                        + TimeUnit.MILLISECONDS.toNanos(MAX_BATCH_AGE_MS);
                }

                batch.add(data);
                if (batch.size() >= MAX_BATCH_SIZE) {
                    flush(batch);
                    deadlineNanos = 0;
                }
            }
        } catch (InterruptedException ex) {
            // Example chooses to flush held items before exiting.
            flush(batch);
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue =
            new ArrayBlockingQueue<>(QUEUE_CAPACITY);

        Thread worker = new Thread(() -> consume(queue), "batch-worker");
        worker.start();

        // put() blocks if input queue is full: producer-side backpressure.
        for (int id = 1; id <= 10; id++) {
            queue.put(new Data(id, "order-" + id));
        }

        queue.put(Stop.INSTANCE);
        worker.join();
    }
}
~~~

Run with Java 17:

~~~text
javac MicroBatchDemo.java
java MicroBatchDemo
~~~

Output will show batches of at most 4 records; the final partial batch flushes upon receiving `Stop` or on timeout. Actual batch boundaries depend on producer speed and worker polling timing, so do not expect identical batch splits across runs.

### What Does This Example Simulate?

- `ArrayBlockingQueue(8)` bounds the input backlog.
- `put()` makes the producer wait when the queue is full.
- `MAX_BATCH_SIZE` caps records per batch.
- `MAX_BATCH_AGE_MS` caps accumulation wait measured from the first record in the batch.
- `poll(timeout)` lets the worker flush an under-filled batch when the deadline arrives.
- `Stop` ensures the last batch is processed before the worker terminates.

In this example, `flush()` only prints IDs to the console rather than persisting data durably. In production, you must define commit/ACK handling, bulk sink error handling, retries, and idempotency. If `flush()` fails, never simply call `clear()` and treat the batch as processed.

## 10. Measuring Effectiveness and Tuning Batch Size

Metrics to track:

| Metric | Meaning |
|---|---|
| `records_in_total` | Total records received by source |
| `records_processed_total` | Total records processed successfully |
| `batch_size` | Records per batch |
| `batch_bytes` | Payload size per batch |
| `batch_wait_seconds` | Accumulation wait before flush |
| `batch_processing_seconds` | Processing time per batch |
| `sink_commit_seconds` | Sink commit duration |
| `queue_depth` | Number of queued records |
| `in_flight_batches` | Number of active batches |
| `retry_total` | Retry count |
| `partial_failure_total` | Count of batches with mixed success and failure |
| `oldest_pending_age` | Age of the oldest pending record |

### Tuning Procedure

1. Start with moderate batch size and interval fitting your memory budget and SLA.
2. Measure throughput, p95/p99 latency, actual batch sizes, and queue depth.
3. Increment batch size gradually to see whether the sink utilizes bulk operations better.
4. Track accumulation wait and latency of the first record in each batch.
5. Cap in-flight batch count and total retained bytes.
6. Test under low load, average load, bursts, and slow sinks.
7. Choose the balance based on SLA and cost rather than blindly maximizing throughput.

### Trade-Off Curve

~~~text
Small batch size:
  short wait time, more sink calls,
  higher per-record overhead.

Large batch size:
  fewer sink calls, potential higher throughput,
  more memory consumed and longer waits for early batch items.
~~~

Optimal batch size depends on the sink, payload, transaction limits, network latency, concurrency, and arrival rate distribution. Do not apply one fixed number to every pipeline.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Flushing by batch size only | Low traffic can wait indefinitely | Combine with max age/time trigger |
| Flushing by timer only with no size cap | Bursts create oversized batches | Set max batch size and byte limit |
| Assuming micro-batching creates backpressure | Queues can still grow without bound | Bounded queues and demand/credit |
| Treating a batch as an atomic transaction | Sink may partially commit | Define partial failure and commit boundaries |
| Retrying whole batch after partial commit | Duplicates already-written records | Idempotency or retry failed subset only |
| ACKing source before sink commit | Crashes can lose data | Advance checkpoint after durability condition |
| Using processing time instead of event time | Late events assigned to wrong window | Preserve event timestamps and watermark policy |
| Increasing batch size solely for throughput | Latency and memory spike unexpectedly | Measure p95/p99 and in-flight bytes |
| Not flushing final batch on shutdown | Remaining under-sized records are lost | Graceful shutdown and final flush |
| Leaving batch concurrency unbounded | Multiple large batches hold excessive RAM | Bound workers and in-flight batches |

## 12. Practice Exercises

### Exercise 1 — Backlog Calculation

A source emits 2,400 records/second, and the sink processes 1,800 records/second. If this rate gap persists for 25 seconds, how many records does the backlog grow by?

**Hint:** (2,400 - 1,800) × 25 = 15,000 records.

### Exercise 2 — Trigger Selection

A source averages 20 records/second, and maximum batch size is 500 records. With a count-only trigger, roughly how long might the first event wait under steady arrival? Propose a max batch age if the SLA requires accumulation time under 300 ms.

**Hint:** It takes ~25 seconds to collect 500 records; count-only violates the SLA. Use a hybrid trigger with max age ≤ 300 ms, then measure actual end-to-end latency.

### Exercise 3 — Memory Estimation

Max batch size is 250 records, average payload is 12 KiB, and there are 6 batch workers. Estimate payload memory held in active batches if all are full. List memory regions not included in this estimate.

**Hint:** 250 × 12 KiB × 6 = 18,000 KiB ≈ 17.6 MiB, excluding input queues, object overhead, serialization copies, and retry buffers.

### Exercise 4 — Event Time vs. Micro-Batch Time

An event has event time 09:59:58 and arrives at 10:00:12, while micro-batches run every second. If the business window is 10:00–10:05, which window does the event belong to? What policy is needed if the previous window has already emitted results?

### Exercise 5 — Partial Failure

A bulk sink receives 100 records, commits 80, and then times out. How do you identify the remaining 20 records, retry them, and choose keys to avoid duplicating the 80 committed records?

**Hint:** Requires granular commit status or idempotency keys per `eventId`; if the committed subset cannot be identified, whole-batch retry is safe only when the sink supports transactions/idempotent writes.

### Exercise 6 — Hybrid Pipeline Design

Design a pipeline that reads events record-by-record, batches customer IDs into micro-batches for a bulk API call, validates each result individually, and writes to a database in batches. Indicate where to place buffers, batch sizes, max ages, concurrency limits, and checkpoints.

### Pre-Deployment Checklist

- Which steps need per-record processing to reduce latency, and which benefit from batching?
- Is the batch trigger count-based, time-based, or hybrid?
- Are record count, byte size, and accumulation time all bounded?
- Does the batch size fit transaction/API/sink limits?
- Is processing time confused with event time or windowing?
- Can validation errors be isolated per record?
- Can the sink partially commit; will whole-batch retries cause duplicates?
- Which commit boundary precedes checkpoints/ACKs?
- Are queues, prefetch, and in-flight batches bounded?
- Does shutdown flush the final batch and preserve in-progress state?
- Do metrics separate batch wait, queue wait, processing, and commit latency?

Record-at-a-time fits scenarios where events must be processed promptly and independently. Micro-batching fits when grouping amortizes overhead or leverages bulk operations, provided accumulation time and memory are bounded. A real-world dataflow can combine both: processing promptly where low latency matters, batching at boundaries that boost throughput, and preserving checkpoints and idempotency to recover accurately on failure.
