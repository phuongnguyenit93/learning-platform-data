# Batch Processing and Stream Processing

> **Key Takeaway:** Batch processing collects a dataset and processes it as a single unit of work; stream processing processes events as they arrive and keeps the pipeline running continuously. Batch typically favors large data scans, periodic aggregations, and reprocessing; streaming suits fast reactions, continuously updated state, and non-stop incoming data. Many systems combine both using **micro-batching** or hybrid architectures.

This lesson belongs to the **Batch and Stream** chapter of the **DATAFLOW_PROGRAMMING** module. It connects both processing models to data dependency graphs, pipelines, scheduling, stream merging, backpressure, distributed processing, and implementations using Java `CompletableFuture` or Reactive Streams. The focus is on choosing the right processing unit and understanding its impact on latency/throughput, time, state, recoverability, and result consistency.

## 1. One Problem, Two Processing Approaches

Suppose a system receives transaction data and needs to compute total revenue per store.

**Batch approach:** At the end of every hour, the system reads all transactions from that hour, validates the data, groups by store, and computes the totals.

~~~text
Transactions for 10:00–11:00
          |
          v
   Validate entire set
          |
          v
    Group by store
          |
          v
   Compute total revenue
          |
          v
   Write hourly report
~~~

**Streaming approach:** Each transaction is processed upon arrival. The system updates the store's total revenue state and emits updated results continuously.

~~~text
Transaction stream
   |       |       |
   v       v       v
Validate -> Enrich -> Update store state
                           |
                           v
                    Revenue updates
~~~

Both approaches can produce the same aggregated result if given identical data rules and time bounds. The differences lie in **when results are produced**, **what data is retained**, and **how the system recovers when a step fails**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain batch, streaming, and micro-batch processing.
2. Compare them across latency, throughput, memory, complexity, and recoverability.
3. Choose appropriate batch sizes, time windows, and state strategies.
4. Distinguish event time, processing time, watermarks, and late events.
5. Understand checkpoints, replay, idempotency, and the limits of exactly-once guarantees.
6. Write batch examples using `CompletableFuture` and streaming/micro-batch examples using Project Reactor.

## 2. Batch, Streaming, and Micro-Batch

### 2.1. Batch Processing

Batch processing collects a finite set of records and processes them through stages. The dataset can be defined by:

- A file or a group of files.
- A time range, such as yesterday's transactions.
- A partition or a set of keys.
- A run identified by a batch ID.
- A snapshot query from a database.

Common characteristics:

- Clear start and end points.
- Can read, sort, group, join, or aggregate the entire dataset.
- Can be re-run on the same inputs to reproduce results if source and logic are fixed.
- Typically tolerates latency from data arrival until batch completion.
- Easy to count total records and split work into partitions.

Batch does not necessarily keep all data in RAM. It can read by page, stream through files, or use external sort and distributed shuffle. The core property is that **the scope of work is defined as a discrete set/batch**, not that all data must be loaded into memory.

### 2.2. Stream Processing

Streaming processes data as a sequence of events arriving over time. The source can be continuous with no natural endpoint:

- Clicks, logs, and telemetry.
- Payment transactions.
- IoT device events.
- Order state changes.
- Market or sensor data.

Common characteristics:

- Results are updated as events arrive.
- Pipelines can run continuously for long periods.
- Aggregation state must be maintained across many events.
- Must handle late, duplicate, out-of-order data, and source failures.
- Must control pending data volume when upstream is faster than downstream.

Streaming does not mean every event is processed instantaneously. Schedulers, queues, windows, networks, and backpressure can still introduce latency.

### 2.3. Micro-Batch

Micro-batching splits a continuous stream into small groups by count or time, then processes each group as a batch:

~~~text
Event stream:
e1 e2 e3 e4 e5 e6 e7 e8 e9 ...

Micro-batch size = 3:
[e1 e2 e3] -> process
[e4 e5 e6] -> process
[e7 e8 e9] -> process
~~~

A batch can be emitted once 500 events accumulate or after waiting 1 second, whichever comes first. Micro-batching reduces per-event overhead while still producing results more frequently than large batches.

The trade-off is that each event may wait for the batch to fill or the flush timeout to expire. If the system requires responses within a few milliseconds, large micro-batches may be unsuitable.

## 3. Comparing Against System Requirements

| Criterion | Batch | Streaming | Micro-Batch |
| --- | --- | --- | --- |
| Processing unit | Finite dataset | Individual event/record | Small group from stream |
| Latency | Typically higher, depends on schedule | Can be low, depends on queues and processing | Usually between the two |
| Throughput | High when leveraging scans, vectorization, batch I/O | Good for continuous processing; per-event overhead can be high | Improves efficiency by batching operations |
| Memory | Can be large if materializing full set; can process by partition | Requires bounded queues and long-lived state management | Bounded by batch size and concurrency |
| Full-dataset analysis | Favorable | Requires state/windows or historical storage | Can aggregate per group |
| Recovery | Re-run batch/partition | Checkpoints, offsets, replay, and state recovery | Recovery per batch/checkpoint |
| Late data | Included in next run or backfill | Requires watermarks/windows and late-event policy | Depends on how windows and batches are defined |
| Examples | End-of-day reports, ETL | Fraud alerts, telemetry | Event sync every few seconds |

No single model is best for every problem. Start from business requirements: how fast results are needed, whether every event must be retained, whether full-dataset aggregation is required, and how much latency the system can tolerate.

## 4. Latency, Throughput, and Batch Size

Large batches typically amortize fixed per-record costs. For example, writing 1,000 records in one database call usually incurs far less overhead than 1,000 separate calls. However, large batches can:

- Wait longer to accumulate enough data.
- Increase memory usage and processing time per batch.
- Cause a single batch failure to affect more records.
- Increase retry duration and time-to-first-result.

Small batches reduce waiting time and limit data volume per run, but increase call counts, commit frequency, and coordination overhead.

### 4.1. Batch Accumulation Time Example

Suppose a source arrives steadily at 200 records/second and the batch size is 1,000 records. The ideal time to fill a batch is:

\[
T_{\text{fill}} = \frac{1000}{200} = 5\ \text{seconds}.
\]

The first record may wait nearly 5 seconds, while the last record barely waits to accumulate. Under steady arrival, average batching wait latency is roughly half this duration, excluding processing and commit time.

If the batch also has a 1-second timeout, it can flush early before reaching 1,000 records. This caps accumulation latency.

### 4.2. Throughput Does Not Depend Only on Batch Size

Larger batches can increase throughput up to a point, then degrade it due to:

- Memory pressure and garbage collection.
- Long-running transactions or prolonged locks.
- Oversized payloads slowing down network transfers.
- One slow record holding back the entire batch.
- Whole-batch retries duplicating large amounts of work.
- Downstream lacking capacity to absorb bursts.

Measure throughput and latency across multiple batch sizes under both normal and burst workloads. Choose a balance based on SLAs rather than assuming bigger batches are always better.

## 5. Dataflow Graphs for Batch and Streaming

The same processing graph can execute in different modes:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> G["Group / Aggregate"]
    G --> W["Sink"]
    B["Batch scheduler"] -. "triggers per dataset" .-> V
    R["Stream runtime"] -. "triggers per event" .-> V
~~~

The actors may be identical, while the runtime determines how data is fed and triggered:

- A batch scheduler may wait until a partition is ready, then execute one pass.
- A stream runtime may trigger an actor whenever a token arrives and demand allows.
- A micro-batch runtime may accumulate tokens by count/time and trigger group processing.

Some actors fit all three modes, such as pure validation or transformation. Others are context-dependent: global aggregation is straightforward in batch, whereas continuous aggregation requires state and update rules as new events arrive.

### 5.1. Batch Can Use Streaming Pipelines Internally

Reading a file chunk by chunk, transforming it, and writing to a new file is still a batch job if the entire file is a bounded unit of work. Using stream APIs or iterators does not automatically turn a problem into continuous stream processing.

Conversely, a streaming job can buffer events into groups for database writes. It remains a streaming pipeline because the source and processing lifecycle are continuous, even if one stage uses batch I/O.

## 6. Windows in Stream Processing

An unbounded stream cannot be aggregated "all the way from start to finish" without an endpoint. Instead, results are typically computed over **windows**.

### 6.1. Tumbling Window

Fixed-size, non-overlapping windows:

~~~text
Time:
0        10       20       30 seconds
|--------|--------|--------|
 Window 1 Window 2 Window 3
~~~

For example, total revenue every 10 minutes. Each event belongs to one window based on the selected timestamp.

### 6.2. Sliding Window

Sliding windows that can overlap:

~~~text
Time:
0        5        10       15       20
|----------------|
         |----------------|
                  |----------------|
~~~

For example, error counts over the last 10 minutes, updated every 5 minutes. An event may participate in multiple windows.

### 6.3. Session Window

Activity-based windows that close after a configured inactivity gap:

~~~text
Events:  x x x       x x          x x x x
         | Session A | Session B | Session C |
~~~

For example, grouping user actions into sessions ending after 30 minutes of inactivity. Session windows must handle cases where a late event bridges two seemingly separate groups.

### 6.4. Choosing a Window by Business Question

| Need | Typically Suitable Window |
| --- | --- |
| Total revenue per independent minute | Tumbling |
| Error count in the last 10 minutes, updated every minute | Sliding |
| Group actions into user sessions | Session |
| Aggregation from start of day to now | Scheduled window or state with reset point |

Windows must have state bounds and closing policies. Retaining every window and every key forever will exhaust a streaming job's memory even if individual events are processed quickly.

## 7. Event Time, Processing Time, and Ingestion Time

An event can carry multiple timestamps:

- **Event time:** When the event actually occurred at the source.
- **Ingestion time:** When the system received the event.
- **Processing time:** When the operator processed the event.

For example, a device generates an event at 10:00:00, loses connectivity, and delivers it at 10:00:20. Event time is 10:00:00; ingestion time is around 10:00:20; processing time may be 10:00:21.

If revenue is calculated by processing time, the delayed transaction is counted in the arrival minute. If calculated by event time, it may belong to an earlier window.

Choose timestamps by business meaning:

- Operational dashboards may care about processing time to see what the system is currently processing.
- Operational business reports usually need event time to reflect when events happened.
- Latency monitoring needs to compare event time against ingestion/processing time, accounting for source clock skew.

Do not mix timestamp types without explicitly documenting their semantics.

## 8. Watermarks and Late Events

In stream processing, a watermark is an estimate signal of event-time progress: the runtime indicates that it believes most events with timestamps earlier than a threshold have arrived.

For example, a watermark of 10:05 may be used to decide that the 10:00–10:05 window is eligible to emit results or close state per policy. A watermark is **not absolute proof** that no older late events remain.

When an event arrives after the watermark, the system can:

- Drop the event per policy.
- Route it to a side output for separate handling.
- Update earlier results if the engine supports late updates.
- Run a backfill/batch correction.
- Keep the window open for an allowed lateness period.

Select a policy based on network latency, clock skew, accuracy requirements, and state retention costs.

### 8.1. Window and Late Event Example

Suppose transactions are aggregated into the 10:00–10:05 window. A transaction has event time 10:03 but arrives at 10:07.

- If the window is closed and rejects late events, the transaction is excluded from real-time results.
- If a 5-minute late update is allowed, the window's result can be updated.
- If exact final reporting is required, events can be stored and reconciled via batch later.

Real-time results and final corrected results may be two separate outputs; clarify which one downstream consumes.

## 9. State, Checkpointing, and Recovery

Streaming often maintains state across many events, such as total revenue per store or error counts within a window.

Checkpoints save the state needed for a job to resume after failure. Depending on the runtime, a checkpoint may include:

- Operator state.
- Source read positions (offsets/sequences).
- Window and watermark metadata.
- Information required to coordinate with sinks.

During recovery, the runtime restores state and resumes reading from the appropriate position. Without coordinating offsets and side effects, events may be reprocessed.

### 9.1. Replay and Idempotency

Replay means re-reading stored events to recover, fix logic, or regenerate results. Replay is useful, though it can cause duplicate side effects if the sink is not idempotent.

Common safeguards:

- Use event IDs or idempotency keys to detect already-processed operations.
- Commit results and offsets in the same transaction when supported.
- Use upserts by key/version instead of blind appends.
- Design retries to be safe and observable.
- Separate non-repeatable side effects from pure computation steps.

**Exactly-once is an end-to-end property of how source, runtime, state, and sink coordinate.** An engine with checkpointing/exactly-once processing does not automatically guarantee that emails, HTTP calls, or external databases occur only once unless the sink supports matching transactions or idempotency.

## 10. Backpressure and Downstream Speed

In streaming, a source may emit faster than a consumer can process. Without control, queues grow, latency rises, and memory can be exhausted.

Backpressure allows downstream to signal demand so upstream throttles output. In Reactive Streams, `Subscription.request(n)` expresses how many more items may be sent, not a rate of n items per second.

If a push-only source cannot pause, adapters need explicit policies:

- Bounded buffers.
- Dropping or sampling when business rules permit.
- Durable queues.
- Rejection/admission control.
- Spill-to-disk.
- Alerting when queues exceed thresholds.

Batching in streaming also affects demand: buffering 1,000 events before processing can improve I/O efficiency but increases latency and in-flight item counts.

## 11. Choosing Batch, Streaming, or Micro-Batch

Use the following questions:

| Question | Recommendation |
| --- | --- |
| Does the data have a bounded scope and need single-pass completion? | Batch |
| Are near-real-time reactions needed as events arrive? | Streaming |
| Do you want lower overhead while still updating frequently? | Micro-batch |
| Are full-dataset sorts/joins or historical backfills needed? | Batch or batch side-input |
| Is continuously updated state by key/window required? | Streaming |
| Is the downstream service only efficient with bulk writes? | Streaming combined with micro-batch sink |
| Are very strict low-latency deadlines required? | Event-by-event streaming or tiny batches; measure actual latency |
| Is there a large periodic workload that can be re-run? | Partitioned batch job |

### 11.1. Hybrid Architecture

A common architecture:

~~~mermaid
flowchart LR
    E["Event source"] --> R["Streaming validation"]
    R --> S["Realtime state / alert"]
    E --> L["Durable event log"]
    L --> B["Batch backfill / reconciliation"]
    B --> C["Corrected warehouse"]
    S --> C
~~~

- Streaming triggers alerts and updates dashboards quickly.
- The event log stores data for replay.
- Batch jobs recompute history, fix late arrivals, or apply logic changes.
- The warehouse receives both real-time results and corrected results under an explicit contract.

Hybrid architectures balance latency and reprocessing capability, at the cost of added complexity: results must be identified, duplicates avoided, versions managed, and authoritative final sources defined.

## 12. Java: Bounded Batching with CompletableFuture

This Java 17 example splits input into batches, processes chunks of each batch in parallel, and waits for completion before moving to the next batch. This limits the number of concurrently submitted tasks.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class BatchWithCompletableFuture {
    record Event(long id) {}
    record Result(long id) {}

    static Result process(Event event) {
        return new Result(event.id());
    }

    public static void main(String[] args) throws InterruptedException {
        List<Event> input = new ArrayList<>();
        for (long i = 0; i < 1_000; i++) {
            input.add(new Event(i));
        }

        int batchSize = 100;
        int parallelism = 8;
        ExecutorService executor =
            Executors.newFixedThreadPool(parallelism);
        List<Result> output = new ArrayList<>();

        try {
            for (int start = 0; start < input.size(); start += batchSize) {
                int end = Math.min(start + batchSize, input.size());
                List<Event> batch = input.subList(start, end);
                List<CompletableFuture<List<Result>>> tasks =
                    new ArrayList<>();

                int partSize = Math.max(
                    1, (batch.size() + parallelism - 1) / parallelism);

                for (int offset = 0; offset < batch.size(); offset += partSize) {
                    int from = offset;
                    int to = Math.min(from + partSize, batch.size());
                    List<Event> part =
                        List.copyOf(batch.subList(from, to));

                    tasks.add(CompletableFuture.supplyAsync(
                        () -> part.stream()
                            .map(BatchWithCompletableFuture::process)
                            .toList(),
                        executor
                    ));
                }

                CompletableFuture.allOf(
                    tasks.toArray(CompletableFuture[]::new)
                ).join();

                for (CompletableFuture<List<Result>> task : tasks) {
                    output.addAll(task.join());
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        System.out.println("Processed: " + output.size());
    }
}
~~~

Key points:

- Each batch contains at most 100 events.
- Each batch is split into up to 8 parallel parts.
- The program waits for the current batch to finish before submitting the next one.
- `allOf` creates a synchronization point across tasks in the same batch.
- The example holds all inputs and outputs in RAM for readability; for very large datasets, read/write by partition and commit results per batch.

If a task fails, `join()` throws `CompletionException`; production code must decide whether to retry, log per-record errors, or abort the batch. Never silently ignore errors when batch completeness is required.

## 13. Project Reactor: Streaming Combined with Micro-Batching

Reactor can buffer events by count or duration and process each group:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

record Event(long id) {}
record Result(long id) {}

Flux<Event> source = obtainEvents();

Flux<Result> results = source
    .bufferTimeout(100, Duration.ofSeconds(1))
    .filter(batch -> !batch.isEmpty())
    .flatMap(
        batch -> Mono.fromCallable(() -> processBatch(batch))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(Flux::fromIterable),
        4
    );
~~~

`obtainEvents()` and `processBatch()` are application-defined functions. `bufferTimeout(100, 1 second)` emits a batch when 100 items are collected or the timeout expires. `flatMap` caps concurrency at 4 active inner Publishers through that operator.

Key considerations:

- `boundedElastic` fits blocking operations better; for pure CPU work, pick an appropriate scheduler such as `parallel`.
- `flatMap` may emit batch results in completion order rather than source order.
- If batch order must be preserved, consider `flatMapSequential` or `concatMap`, trading off buffering, concurrency, and latency.
- Concurrency 4 does not mean the entire pipeline holds at most 4 events; there are also accumulating batches, prefetch buffers, queues, and other state.
- Decide what happens when `processBatch` fails: fail the whole stream, perform bounded retries, or isolate per-record errors.

### 13.1. Event-by-Event Processing Instead of Batching

If per-event responsiveness is required, process events directly:

~~~java
Flux<Result> results = source.flatMap(
    event -> processAsync(event),
    32
);
~~~

This removes batching wait time but increases call/coordination overhead and may interleave order. `processAsync` must return a suitable Publisher, and the source/adapter itself must respect demand or enforce bounded buffering policies.

## 14. Testing and Observing Batch/Stream Pipelines

Do not measure only total runtime. Metrics to monitor:

| Metric | Batch | Streaming |
| --- | --- | --- |
| Throughput | Records/s or records/batch | Events/s per source and operator |
| Latency | Batch completion time | Event-to-result latency |
| Batch size | Record count and byte size | Events per micro-batch/window |
| Queue/backlog | Waiting partitions, pending tasks | Queue depth, lag, and demand |
| State size | Temporary data and shuffle | State per key/window |
| Failure | Failed batches/partitions, retries | Failed events, late events, retries |
| Recovery | Restart/re-run batch | Checkpoints, offsets, replay duration |
| Resource | CPU, RAM, disk, network | CPU, RAM, state store, queues, network |

Scenarios to test:

1. Empty batches, small batches, and maximum supported batches.
2. A failing record at the start, middle, and end of a batch.
3. Consumer slower than the source over a sustained period.
4. Large bursts and paused sources.
5. Duplicate, late, and out-of-order events.
6. Restarts during batch processing or while windows are open.
7. Replaying the same input to verify idempotency.
8. Varying batch size, timeout, concurrency, and prefetch.
9. Unreleased state growth across keys or windows.

## 15. Practice Exercise: Choosing a Model for a Transaction System

A platform receives 2,000 transactions/second. Requirements:

- Alert on suspicious transactions within 2 seconds.
- Generate store revenue reports every hour.
- Support recomputing reports when late transactions are discovered.
- Database writes are more efficient when batching 200 records per call.
- Zero lost transactions if the reporting service is temporarily down.

Design:

1. Which part should use streaming?
2. Which part should use batch?
3. Where should micro-batching be used, and with what flush conditions?
4. What needs to be stored to support replay or report recomputation?
5. How should late events be handled without corrupting final reports?
6. What policy protects data while the database is temporarily unavailable?
7. Which metrics indicate slow alerting or growing batch backlogs?

<details>
<summary>Suggested Solution</summary>

- Use streaming to evaluate risk and emit alerts within the 2-second deadline.
- Persist transactions to a durable event log to prevent data loss and allow replay.
- Use streaming state/windows to produce near-real-time revenue metrics if needed.
- Use hourly batch jobs to generate official reports and reconciliation; late events are included in recomputations or correction batches.
- Use micro-batching at the database sink, flushing at 200 records or after a short timeout to avoid waiting indefinitely during low traffic.
- When the database fails, retain data in a durable queue/log and bound the backlog; avoid unbounded RAM buffers.
- Monitor event-to-alert latency, source lag, queue depth, batch size, commit latency, retries/errors, and backlog recovery time.

The contract must distinguish provisional real-time figures from reconciled final reports.

</details>

### Self-Check Questions

1. **Must batch jobs hold all input in RAM?** No; they can process by partition, page, or chunk.
2. **Does streaming always emit results immediately when an event arrives?** No; queues, schedulers, windows, and backpressure can all add latency.
3. **How are micro-batches flushed?** By count, by time, or whichever condition triggers first.
4. **How does event time differ from processing time?** Event time is when the event happened; processing time is when the operator processes it.
5. **Do watermarks guarantee no more late events?** No; they are estimates of event-time progress under runtime policies.
6. **Do checkpoints automatically guarantee exactly-once side effects?** No; sinks require matching transactions or idempotency.
7. **Why does streaming still need batch?** Batch excels at backfills, reconciliation, full-dataset reporting, and historical reprocessing.

## 16. Key Terms

| Term | Meaning |
| --- | --- |
| **Batch processing** | Processing a bounded dataset as a unit of work |
| **Stream processing** | Processing a sequence of events as they arrive |
| **Micro-batch** | Grouping a stream into small batches by count or time |
| **Window** | A bounded scope of events used for aggregation in streaming |
| **Tumbling window** | Fixed-size, non-overlapping windows |
| **Sliding window** | Moving windows that may overlap |
| **Session window** | Windows grouping activity separated by inactivity gaps |
| **Event time** | When an event occurred |
| **Processing time** | When an operator processed an event |
| **Watermark** | An estimate of event-time progress |
| **Late event** | An event arriving past its expected processing/window boundary |
| **Checkpoint** | A saved point of state and progress for recovery |
| **Replay** | Re-reading stored events |
| **Idempotency** | Re-executing an operation without causing unintended extra effects |
| **Backpressure** | Regulating data emission according to downstream demand |

## 17. Conclusion

Batch processes bounded datasets and excels at scans, aggregations, backfills, and reprocessing. Streaming processes continuous events, fitting alerts and fast-updating state, while requiring management of windows, event time, late events, state, checkpoints, and backpressure. Micro-batching bridges both by grouping events into small batches to lower overhead with controllable latency.

The right choice depends not only on technology but also on business contracts: how fast results are required, whether data loss is tolerable, how late events are handled, how long state is retained, and how sinks recover. Many production systems use hybrid architectures: streaming for fast reactions, durable logs for replay, micro-batching for efficient I/O, and batch for final reconciliation.
