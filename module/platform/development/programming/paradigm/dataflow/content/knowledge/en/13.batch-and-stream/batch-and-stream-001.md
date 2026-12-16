# Bounded Data and Unbounded Data

In dataflow programming, data flows through sources, operators, and sinks along a dependency graph. A critical characteristic of a source is **whether the dataset is finite or has no natural endpoint**. A CSV file with a fixed number of lines is bounded data; a stream of events from sensors or online transactions can continue to arrive without the system knowing in advance when it will stop.

This difference shapes how a pipeline is designed. With bounded data, the system can wait for the source to finish, process all data, and compute an overall result. With unbounded data, it is impossible to wait for the "last element" to complete a global aggregation; instead, you need time windows, incremental state, checkpoints, or point-in-time queries.

This lesson belongs to the **Batch and Stream** chapter of the DATAFLOW_PROGRAMMING module. We will distinguish the nature of data from batch/stream execution modes, explore event time, windows, watermarks, late data, and see how to implement them using Java 17 and Reactive Streams.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish bounded data from unbounded data based on whether an endpoint can be determined.
2. Explain the relationship between bounded/unbounded data and batch/stream processing without conflating the two pairs of concepts.
3. Choose a processing strategy based on latency, volume, completion requirements, and result mutability.
4. Distinguish event time, processing time, and ingestion time.
5. Design tumbling windows, sliding windows, and session windows.
6. Explain watermarks, late events, triggers, state retention, and checkpoints.
7. Write Java 17 examples for bounded data and Reactor examples for continuous cancellable streams.
8. Identify risks related to memory, backpressure, duplicate data, retries, and result completeness.

## 2. Bounded Data and Unbounded Data

### 2.1. Bounded Data

A data source is considered **bounded** when the set of elements to be processed has a well-defined endpoint. The system may know the number of elements before running, or there is a reliable signal/boundary indicating that the source has finished.

Examples:

- A closed log file after export completes.
- A database table captured at a specific snapshot.
- The list of orders for a closed business day.
- A set of images to process in a directory.
- A batch of messages with defined start and end offsets.

~~~mermaid
flowchart LR
    S["Finite source"] --> A["Process item 1"]
    A --> B["Process item 2"]
    B --> C["..."]
    C --> D["Last item"]
    D --> E["Completion"]
~~~

Once the bounded source finishes emitting and the pipeline processes all accepted data, the system can mark the batch as complete. At that point, aggregations such as total revenue, order count, or maximum value can be finalized for the entire dataset.

### 2.2. Unbounded Data

A source is considered **unbounded** when it has no known natural endpoint in advance. It can continue producing data over a long period or continuously.

Examples:

- Clickstream from a live website.
- Transaction events from a payment system.
- Telemetry from thousands of devices.
- Logs from a running service.
- Market data or system state updated continuously.

~~~mermaid
flowchart LR
    S["Unbounded source"] --> A["Event 1"]
    A --> B["Event 2"]
    B --> C["Event 3"]
    C --> D["Event 4"]
    D --> E["..."]
    E -.-> D
~~~

The system cannot rely on a final element to know the eventual total number of events. It must process items individually or in groups while the source remains active, while defining how results are updated and how state is managed.

### 2.3. Bounded Does Not Mean Small

A dataset can be bounded yet massive, such as tens of terabytes of archived logs. Conversely, an unbounded stream can have a very low rate, such as one event per hour.

Two questions must be separated:

- **Boundedness:** Does the data have an endpoint?
- **Volume/rate:** How much data is there, and how fast does it arrive?

Boundedness determines natural completion capability and the types of aggregations that can be finalized. Volume/rate determines resources, partitioning, parallelization, and load-control strategies.

## 3. Bounded/Unbounded Data vs. Batch/Stream Processing

These two pairs of concepts are related but not synonymous:

- **Bounded/unbounded** describes characteristics of the dataset.
- **Batch/stream** describes how execution and result observation are organized.

| Data | Execution Mode | Example |
| --- | --- | --- |
| Bounded | Batch | Computing total revenue from a closed orders file |
| Bounded | Stream-style | Reading a large file record by record, processing continuously, and terminating at EOF |
| Unbounded | Streaming | Processing clickstreams while a website is live |
| Unbounded | Micro-batch | Grouping events into small batches periodically and processing repeatedly |

A bounded file can still be processed using a streaming pipeline to avoid loading everything into RAM. An unbounded source can still be processed via micro-batching, for instance collecting new data every few seconds and running a processing pass.

### 3.1. Batch Processing

Batch processing typically collects a bounded dataset, processes it on a schedule or on demand, and produces a result for that dataset.

~~~mermaid
flowchart LR
    I["Input snapshot"] --> R["Read batch"]
    R --> T["Transform"]
    T --> A["Aggregate"]
    A --> O["Output result"]
~~~

Its advantage is that data scope and completion conditions are easy to define; it suits overall reporting, reconciliation, ETL, and periodic jobs. Throughput can be optimized, and jobs can be re-run on the same snapshot to reproduce results if source, logic, and configuration remain fixed. In return, results may only appear after the batch completes, resulting in higher latency.

### 3.2. Stream Processing

Streaming processes data as events arrive. The pipeline can emit results continuously, update state, and react to new events without waiting for the entire source to end.

~~~mermaid
flowchart LR
    S["Event source"] --> V["Validate"]
    V --> M["Transform"]
    M --> W["Window / state"]
    W --> O["Continuous result"]
~~~

Streaming fits alerting, monitoring, fraud detection, and near-real-time dashboards. In return, the system must manage long-lived state, late data, duplicates, checkpoints, backpressure, and termination conditions.

### 3.3. Micro-Batch and Hybrid Architectures

Micro-batching collects data over a short interval or up to a count threshold and processes it as a small batch:

~~~text
Event source
    → buffer for 2 seconds or up to 10,000 events
    → process batch
    → commit offsets and results
    → start next batch
~~~

A practical architecture can combine both: streaming detects alerts immediately, while batch runs end-of-day reconciliation and corrects figures using more complete data.

## 4. Aggregations on Bounded vs. Unbounded Data

### 4.1. Global Aggregation on Bounded Data

For a finite set `X = [x₁, x₂, ..., xₙ]`, the sum can be determined after processing the last element:

\[
total(X)=\sum_{i=1}^{n}x_i
\]

Once the source finishes and all elements are processed, the result can be finalized:

~~~text
Orders: 10, 20, 30
Total: 60
Source completed → final result = 60
~~~

### 4.2. Global Aggregation on Unbounded Data

For a continuously emitting stream, the current sum is only a **provisional result at the time of observation**:

\[
total(t)=\sum_{event\ received\ by\ time\ t}value(event)
\]

If the source continues to emit new events, the total can keep changing. You cannot declare it the final sum without a boundary such as a closed business day, a snapshot, or a termination signal.

### 4.3. Turning Global Aggregation into Scoped Aggregation

Instead of asking "what is the total revenue of all time?", the system can ask for total revenue per minute, number of transactions per account in the last 15 minutes, or error counts per service per hour.

Windowing creates finite scopes that allow aggregation over unbounded sources.

## 5. Event Time, Processing Time, and Ingestion Time

When processing streams, "the time of an event" can have multiple meanings.

| Time Type | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred according to the source's timestamp | Device records temperature at 10:00:02 |
| **Ingestion time** | When the system receives the event into the pipeline/broker | Broker receives the event at 10:00:05 |
| **Processing time** | When the operator actually processes the event | Worker processes the event at 10:00:08 |

For example, a device loses network connectivity and resends data recorded at 10:00:02 at 10:05:00. Event time is 10:00:02, ingestion time is near 10:05:00, and processing time might be 10:05:01.

If reports are computed by event time, the measurement belongs to the 10:00 window. If computed by processing time, it might be added to the 10:05 window. The choice depends on business semantics.

### 5.1. Event Time Suits Data That Can Arrive Late

Event time usually suits logs, telemetry, or events from distributed devices, where the occurrence time matters more than when a worker receives the data. However, source timestamps can drift due to clock skew, timezones, or unsynchronized clocks. The system needs to normalize timestamps and handle data with anomalous times.

### 5.2. Processing Time Is Simple but Load-Sensitive

Processing time is easy to measure and does not require trusting source timestamps. However, if the pipeline backs up, old events may be processed late and counted into the current window. Results reflect when the system processed them, not necessarily when the events happened.

## 6. Windowing: Partitioning Unbounded Sources into Finite Scopes

Windows group events into bounded buckets, enabling aggregation or analysis per scope.

### 6.1. Tumbling Window

Tumbling windows have a fixed length and do not overlap. For example, 5-minute windows:

~~~mermaid
flowchart LR
    A["10:00–10:05"] --> B["10:05–10:10"]
    B --> C["10:10–10:15"]
    C --> D["..."]
~~~

Each event by event time typically belongs to exactly one window within the same windowing scheme. This type suits per-minute/hourly reporting, counting transactions per interval, or periodic error statistics.

### 6.2. Sliding Window

Sliding windows have a separate length and slide step. For example, a 10-minute window updated every minute:

~~~mermaid
flowchart LR
    W1["10:00–10:10"]
    W2["10:01–10:11"]
    W3["10:02–10:12"]
    W4["..."]
~~~

An event can belong to multiple windows. Therefore, computation and state storage costs can be higher than with tumbling windows.

### 6.3. Session Window

Session windows group events of the same key based on inactivity gaps. If a user stops interacting long enough, the current session ends; the next event can open a new session.

~~~text
User A:
10:00 click ─ 10:04 view ─ 10:20 purchase
                           |
                     gap < 30m → same session

10:55 click
     gap > 30m → new session
~~~

Session windows suit user behavior analysis, gaming sessions, work sessions, or activity sequences per entity.

### 6.4. Choosing a Window Based on Business Questions

| Question | Typically Suitable Window |
| --- | --- |
| How many transactions in each 5-minute block? | Tumbling |
| Revenue over the last 10 minutes, updated every minute? | Sliding |
| How long does a user visit last? | Session |
| Average of the latest 100 samples? | Count-based window/buffer |
| Total for a closed business day? | Event-time tumbling or batch snapshot |

You must define boundaries, timezones, keys, late-event policies, and finalization timing.

## 7. Watermarks and Late Data

### 7.1. Why Are Watermarks Needed?

Event time may not increase in arrival order. An event occurring at 10:02 might arrive before an event occurring at 10:01. If the system closes a window as soon as processing time passes the window end, late-arriving events could be excluded from the result.

A **watermark** is a system-policy estimate or assertion of event-time progress: the system assumes that events with timestamps earlier than a threshold have likely been fully observed, within the source's assumed lateness bounds.

A watermark of 10:05 indicates the system is progressing past event time 10:05; it is not absolute proof that no event older than 10:05 will ever arrive again.

~~~mermaid
flowchart LR
    E["Events by event time"] --> W["Watermark advances"]
    W --> C["Window becomes eligible to close"]
    C --> R["Emit result"]
    L["Late event"] --> P["Late-data policy"]
    P --> U["Update / side output / drop"]
~~~

### 7.2. Late Events

An event is considered late under framework-specific rules when it arrives after a window becomes eligible to close per the watermark/trigger. The system can:

- Drop the event and increment a late-data metric.
- Route the event to a side output or dead-letter stream.
- Allow updating previously emitted window results.
- Keep the window open for an allowed lateness period.
- Emit a correction/retraction so downstream updates its figures.

Financial reports may require updates and reconciliation; near-real-time dashboards may accept provisional results and revise them; operational alerts may prioritize fast emission.

### 7.3. Watermarks Depend on Sources and Partitions

In multi-partition systems, the global watermark is often governed by the slowest partition or the runtime's watermark-combining policy. An idle partition can delay window closure; a partition emitting erroneous timestamps can push the watermark forward too quickly or hold it back.

You should monitor watermark lag, idle partitions, timestamp skew, and late-event counts per source/partition. Mechanisms for marking partitions idle or aligning watermarks must follow the framework's semantics.

## 8. State, Retention, and Result Updates

### 8.1. Unbounded Streams Require Bounded State or Retention Policies

A keyed counter may store one counter per key. If new keys appear continuously and are never evicted, state grows forever.

Common strategies:

- Window state: retain data only within active windows.
- TTL/retention: delete state after a period of time or inactivity.
- Approximate aggregation: use probabilistic structures such as sketches when bounded error is acceptable.
- Compaction: retain only the latest state rather than full history.
- External state store: store state outside workers and manage checkpoints.
- Snapshots: take periodic state snapshots for recovery.

State TTL can cause the loss of ability to join very late events. Therefore, retention must align with allowed lateness, replay windows, and audit requirements.

### 8.2. Provisional Results and Final Window Results

A window can emit multiple results:

- **Early/firing result:** a provisional result emitted while receiving events.
- **On-time result:** the result emitted when the watermark crosses the closing threshold per policy.
- **Late update:** a revised result when an accepted late event arrives.

Downstream consumers need to know whether an emission is an update or a new record. You can use a result key `(windowStart, windowEnd, groupKey)` along with a version/update ID to overwrite the correct window, or use a changelog with upsert/retraction semantics.

### 8.3. Checkpointing and Recovery

Checkpoints typically save operator state along with source read positions or processed offsets so the graph can recover after failure. Consistency depends on how the runtime coordinates state snapshots with sources and sinks.

Checkpoints alone do not automatically make every side effect exactly-once. If a sink does not participate in transactions or is not idempotent, replays after recovery can still produce duplicate records. You must design appropriate commit protocols, idempotency keys, or transactional sinks.

## 9. Java 17: Batch Processing of Bounded Data

Java Streams are well-suited for illustrating in-memory processing of bounded collections. The example below calculates total revenue per customer from a list of orders:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class BoundedBatch {
    record Order(String customerId, BigDecimal amount) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("C-01", new BigDecimal("120.00")),
            new Order("C-02", new BigDecimal("80.00")),
            new Order("C-01", new BigDecimal("35.50"))
        );

        Map<String, BigDecimal> totals = orders.stream()
            .collect(Collectors.groupingBy(
                Order::customerId,
                Collectors.mapping(
                    Order::amount,
                    Collectors.reducing(
                        BigDecimal.ZERO,
                        BigDecimal::add
                    )
                )
            ));

        totals.forEach((customer, total) ->
            System.out.println(customer + " = " + total)
        );
    }
}
~~~

Logical output:

~~~text
C-01 = 155.50
C-02 = 80.00
~~~

This example uses a `List`, so the entire input is already in memory. For bounded datasets larger than RAM, do not collect everything into a `List`; read by partition/chunk, stream from files or databases, and write results incrementally. Bounded data does not have to be loaded entirely into memory at once.

### 9.1. Streaming a Bounded File

`Files.lines(path)` creates a lazy stream of lines, allowing line-by-line processing and closing the resource via try-with-resources:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

public class ReadFiniteFile {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("orders.txt");

        try (var lines = Files.lines(path)) {
            long validRows = lines
                .filter(line -> !line.isBlank())
                .filter(line -> line.contains(","))
                .count();

            System.out.println("Valid rows: " + validRows);
        }
    }
}
~~~

This stream is still bounded data: at EOF, the terminal operation completes. Processing line by line reduces memory usage, but it does not turn the source into an unbounded stream.

## 10. Java 17 and Reactive Streams: Processing Unbounded Data

Java 17 provides `java.util.concurrent.Flow` to define Publisher/Subscriber/Subscription, though the JDK does not bundle full map, window, or broker connector pipelines out of the box. The following example uses Project Reactor to illustrate a continuously emitting stream; `Flux` and `Disposable` require the Reactor dependency.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.Disposable;
import java.time.Duration;

public class UnboundedStream {
    public static void main(String[] args) throws InterruptedException {
        Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));

        Flux<String> events = ticks
            .map(tick -> "event-" + tick);

        Disposable subscription =
            events.subscribe(System.out::println);

        // Illustrate a consumer running for 5 seconds.
        Thread.sleep(5_000);
        subscription.dispose();
    }
}
~~~

`Flux.interval` continues emitting ticks until the subscription is cancelled. In real applications, you should not use `Thread.sleep` to control service lifecycle; the example uses it solely to bound the demonstration runtime. The runtime should manage lifecycle, cancellation, and schedulers.

### 10.1. Windowing on a Stream

With Reactor, events can be grouped by time windows:

~~~java
import reactor.core.publisher.Flux;
import java.time.Duration;

Flux<Long> values = Flux.interval(Duration.ofMillis(100));

Flux<Flux<Long>> windows = values.window(Duration.ofSeconds(1));

windows.subscribe(window ->
    window.collectList().subscribe(batch ->
        System.out.println("Window size = " + batch.size())
    )
);
~~~

This example illustrates windowing based on Reactor's processing/runtime clock. It is **not an event-time window with watermarks**. Handling event time, late events, and watermarks requires a framework that supports event-time semantics or building a complete timestamp/trigger policy yourself.

### 10.2. Backpressure and Fast Producers

If a producer is faster than a consumer, queues/buffers can grow. Reactive Streams allow a subscriber to request a number of items via `request(n)` and require the publisher to respect demand per contract. However, external sources such as sockets or brokers may need adapters to translate demand into pause/resume, prefetch, or poll limits.

Backpressure does not replace windowing:
- Windowing bounds **the scope of data being aggregated**.
- Backpressure throttles **the volume of data in transit/being consumed**.
- Retention bounds **how long state is kept**.

All three are needed if a pipeline processes a stateful continuous source.

## 11. Choosing an Architecture Based on Requirements

| Criterion | Batch on Bounded Data | Streaming on Unbounded Data |
| --- | --- | --- |
| Input boundary | Snapshot, file, batch ID, offset range | Source keeps emitting; requires explicit stop condition |
| Results | Typically finalized after batch | Continuously updated or emitted per event/window |
| Latency | Depends on schedule and batch duration | Can be low, close to event arrival time |
| Aggregation | Can aggregate the entire dataset | Typically requires windows/state/snapshots |
| State | May exist for the duration of the batch | Long-lived; requires retention/checkpointing |
| Late data | Handled via snapshot boundaries or re-runs | Requires watermarks/allowed lateness/corrections |
| Operations | Retry batch/partition | Backpressure, checkpoints, replay, state recovery |
| Best suited for | ETL, reporting, reconciliation | Monitoring, alerting, event-driven services |

Questions to answer before choosing:

1. Are results needed within milliseconds/seconds, or can they wait for a batch?
2. Does the source have reliable boundaries?
3. Can events arrive late or out of order?
4. Are provisional results allowed to be corrected later?
5. How long must state be retained?
6. When a worker fails, from where can it replay?
7. Does the sink require deduplication, or are at-least-once results acceptable?

A hybrid architecture is often sensible: streaming generates fast results, while scheduled batch snapshots reconcile and correct them.

## 12. Common Design Pitfalls

| Symptom | Root Cause | Mitigation |
| --- | --- | --- |
| Waiting forever to compute final sum | Unbounded source lacks termination signal | Use windows, snapshots, or point-in-time queries |
| RAM grows over time | Retaining all events or keyed state without TTL | Windows, retention, compaction, external state |
| Events counted in wrong interval | Unintentionally using processing time instead of event time | Define time semantics and normalize timestamps |
| Reports missing late events | Closing windows too early | Watermarks, allowed lateness, corrections |
| Duplicate results after recovery | Replay with non-idempotent sink | Consistent checkpoints, idempotency, or transactions |
| Continuously growing queues | Producer faster than consumer | Backpressure, concurrency limits, consumer scaling |
| Large file causes OOM | Loading entire dataset into a collection | Stream by line/partition/chunk |
| Batch results differ across runs | Mutating snapshot or non-deterministic logic | Pin input snapshot, version logic and configuration |
| Windows never close | Watermark stalls or idle partition | Monitor watermark lag and idle-partition policies |

## 13. Practice Exercise

A system receives purchase events:

| Event ID | Event time | Customer | Amount |
| --- | --- | --- | ---: |
| E-01 | 10:00:10 | C-01 | 100 |
| E-02 | 10:01:20 | C-02 | 50 |
| E-03 | 10:00:40 | C-01 | 25 |
| E-04 | 10:02:10 | C-01 | 75 |
| E-05 | 10:00:55 | C-02 | 30 |

Events arrive in the table's row order, though the system may receive late events from offline devices.

Tasks:

1. Explain whether this source is bounded or unbounded if the system continues receiving events daily with no predetermined end date.
2. If you export a snapshot of yesterday's events, what is the boundedness of that snapshot?
3. Compute revenue per customer across the current five events.
4. Using 1-minute event-time tumbling windows, assign each event to its appropriate window.
5. If E-03 arrives after the watermark has passed the end of the 10:00 window, name three late-event handling policies.
6. Explain why processing time could place E-03 in a different window than event time.
7. Propose state retention for customer revenue totals and justify it.
8. If the consumer is slower than the producer, distinguish the roles of backpressure and windowing.
9. Write a Java Stream snippet to compute totals per customer on a bounded snapshot.
10. State the conditions required for a snapshot report to be finalized and reproducible.

### Reference Solutions

- The live event stream is unbounded if there is no ending boundary; yesterday's snapshot is bounded by its closed scope.
- Totals per customer across the five events: C-01 = 200; C-02 = 80.
- Event-time tumbling windows: 10:00–10:01 includes E-01, E-03, E-05; 10:01–10:02 includes E-02; 10:02–10:03 includes E-04. E-05 belongs to 10:00–10:01 despite appearing last in the table.
- Late events can be dropped, routed to a side output/DLQ, or trigger result updates within allowed lateness.
- Backpressure limits rate/queue growth; windowing defines the scope of aggregated data.
- Reproducible snapshots require explicit data/offset bounds, fixed schema version, logic, and configuration.

## 14. Key Takeaways

- **Bounded data** has an ending boundary; **unbounded data** has no known natural endpoint in advance.
- **Batch/stream** describes execution style; bounded data can still be processed in streaming style, and unbounded sources can still use micro-batching.
- With unbounded sources, global aggregations have no final result without snapshots, windows, or business boundaries.
- Event time reflects when an event occurred; processing time reflects when an operator processes it; ingestion time reflects when the system receives it.
- Windows create finite scopes; watermarks drive event-time progress and window-closing policies, though they do not guarantee no late events will arrive.
- State retention, checkpoints, replay, idempotency, and backpressure are essential parts of operating streaming pipelines.
- Large bounded datasets should still be read line by line or by partition to bound memory usage.

When designing a pipeline, determine **whether the source is bounded, when results must be finalized, which time semantics matter to the business, and how late data is handled**. These decisions lead to the right choice among batch, streaming, or a hybrid architecture.
