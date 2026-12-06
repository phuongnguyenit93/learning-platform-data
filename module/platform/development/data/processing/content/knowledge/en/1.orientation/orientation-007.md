# Batch, micro-batch, and event streaming processing

> **Chapter:** Orientation  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation, using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while addressing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences between **batch processing**, **micro-batch processing**, and **continuous event streaming** in terms of input data, triggering, latency, and recovery.
2. Identify the common stages of a pipeline: ingestion, normalization, validation, filtering, deduplication, transformation, joining, grouping, aggregation, and writing results.
3. Understand why **event time**, **processing time**, time windows, state, checkpoints, and backpressure directly affect correctness.
4. Select a model suited to business requirements; design checks for duplicate, late-arriving, erroneous, or reprocessed records.

## 2. One Problem, Three Processing Approaches

Suppose a payment system emits `PaymentSucceeded` events. A report must compute **total successful payment amount per account for each minute**, based on when the transaction actually occurred.

An illustrative event sequence (times in UTC):

| Event | Occurrence time (`eventTime`) | System ingestion time | Account | Amount (thousands VND) | Notes |
| --- | --- | --- | --- | ---: | --- |
| E01 | 10:00:05 | 10:00:06 | A | 100 | Valid |
| E02 | 10:00:40 | 10:00:42 | A | 200 | Valid |
| E03 | 10:01:10 | 10:01:11 | A | 50 | Valid |
| E02 | 10:00:40 | 10:01:13 | A | 200 | Redelivery of E02 |
| E04 | 10:00:55 | 10:02:15 | A | 80 | Late arrival |

If each `eventId` uniquely identifies one transaction and all valid records are counted by **event time**, the final result is:

- Account A, window **[10:00, 10:01)**: `100 + 200 + 80 = 380` thousand VND.
- Account A, window **[10:01, 10:02)**: `50` thousand VND.
- The resent E02 **is not counted twice**.

All three models can produce this result. The difference lies in **when** the system has data to compute, **when** results are published, and **how** correctness is preserved when data arrives out of order.

A business pipeline can be visualized as follows:

~~~mermaid
flowchart LR
    S["Input data"] --> N["Read and normalize"]
    N --> V["Validate and filter"]
    V --> D["Deduplicate"]
    D --> J["Join reference data"]
    J --> A["Group and aggregate"]
    A --> O["Write results"]
~~~

The order above represents **business logic**. In practice, some filter or join operations may be reordered for optimization, provided data semantics do not change. Batch, micro-batch, and streaming can all use these steps.

## 3. Batch Processing

### 3.1. Principles

Batch processes **a dataset with defined boundaries**: a CSV file, a database table at a cutoff timestamp, or transactions within a day before a cutoff hour. Jobs are triggered on a schedule, on demand, or once a dataset is ready.

The typical workflow is:

1. Define input scope: e.g., transactions from 00:00 to before 24:00 on day D.
2. Read all required partitions/files; normalize and remove invalid records.
3. Deduplicate by business key, join reference data if needed, then aggregate.
4. Write to output tables/files; record job version, scope, and completion status.
5. If errors or supplemental data are found, rerun the affected scope (`backfill`).

**Strengths:** easy reconciliation against a fixed input set; convenient to rerun and compute large volumes on schedule; often uses resources efficiently when instant results are unnecessary.

**Limitations:** new data may have to wait until the next batch; large batches require sufficient memory, disk, and processing time; data changes after batch cutoff require a recomputation policy.

### 3.2. Java Collections and Stream API Example

The Java 17 snippet below simulates a batch of five records from the table above. The program deduplicates by `eventId` and sums by account and event-occurrence minute.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class BatchProcessingExample {
    record Payment(String eventId, String accountId,
                   Instant eventTime, long amountThousands) {}

    record WindowKey(String accountId, Instant minuteStart) {}

    public static void main(String[] args) {
        List<Payment> input = List.of(
            new Payment("E01", "A", Instant.parse("2026-11-29T10:00:05Z"), 100),
            new Payment("E02", "A", Instant.parse("2026-11-29T10:00:40Z"), 200),
            new Payment("E03", "A", Instant.parse("2026-11-29T10:01:10Z"), 50),
            new Payment("E02", "A", Instant.parse("2026-11-29T10:00:40Z"), 200),
            new Payment("E04", "A", Instant.parse("2026-11-29T10:00:55Z"), 80)
        );

        // Example assumption: same eventId means the exact same transaction.
        Map<String, Payment> unique = input.stream()
            .filter(p -> p.amountThousands() > 0)
            .collect(Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, duplicate) -> first,
                LinkedHashMap::new
            ));

        Map<WindowKey, Long> totals = unique.values().stream()
            .collect(Collectors.groupingBy(
                p -> new WindowKey(
                    p.accountId(),
                    p.eventTime().truncatedTo(ChronoUnit.MINUTES)
                ),
                Collectors.summingLong(Payment::amountThousands)
            ));

        totals.entrySet().stream()
            .sorted(Comparator.comparing(e -> e.getKey().minuteStart()))
            .forEach(e -> System.out.printf(
                "%s | %s | %d%n",
                e.getKey().accountId(),
                e.getKey().minuteStart(),
                e.getValue()
            ));
    }
}
~~~

Output:

~~~text
A | 2026-11-29T10:00:00Z | 380
A | 2026-11-29T10:01:00Z | 50
~~~

**Important details:**

- `filter` excludes ineligible transactions; `toMap` uses `eventId` as key to deduplicate; `groupingBy` and `summingLong` perform aggregation.
- `Instant.truncatedTo(ChronoUnit.MINUTES)` creates **fixed one-minute UTC windows** for this example. In practice, specify the time zone, window boundaries, and business time type clearly.
- The code uses only **one Java process's memory**, suitable for learning collection operations. `java.util.stream.Stream` iterates over and transforms data within the program; the name **Stream API** does not imply a continuous or distributed event streaming system.
- When two records have the same `eventId` but **different payloads**, do not silently keep the first one as in the example: define conflict rules, validate, or route the data for investigation.
- Large input sets may require partitioned reads, local pre-aggregation, and result merging via distributed processing tools or suitable data queries instead of loading everything into a `List`.

## 4. Micro-Batch Processing

### 4.1. Principles

Micro-batch splits continuously arriving data into **a series of small consecutive batches**. Each batch has clear bounds, such as "at most 500 events or wait at most 2 seconds", and executes as a short processing pass.

Example:

~~~text
Incoming event stream:
[E01, E02] ---- [E03, E02 resent] ---- [E04] ---- ...

Batch #1       Batch #2                Batch #3
read -> proc   read -> proc            read -> proc
write/checkpoint then move to next batch
~~~

Unlike daily scheduled batch jobs, micro-batch can run continuously while the service is active. Unlike event-by-event processing, it **batches multiple events into a single execution unit** to reduce scheduling overhead, network exchange, or sink write costs.

Observed latency typically comprises: **batch collection wait time + processing time + write time**. A 2-second interval is only a batching configuration, **not a guarantee that every result is ready in exactly 2 seconds**: heavy load, errors, or backlog can still delay results.

### 4.2. Checkpoints, Offsets, and Safe Idempotency

A micro-batch typically needs to remember **how far it has read** in the source and **aggregation state up to that point**. Pseudocode outline:

~~~text
while (serviceIsRunning) {
    batch = source.poll(maxRecords = 500, maxWait = 2 seconds)
    if (batch.isEmpty()) continue

    validated = normalizeValidateAndFilter(batch)
    changes = deduplicateAndAggregate(validated, persistentState)
    sink.upsertByBusinessKeyAndVersion(changes)

    checkpoint.commitStateAndSourceOffsets(batch.lastOffsets)
}
~~~

This is **illustrative pseudocode**, not Java syntax or any specific framework's API. Actual write/commit ordering must be designed around the transactional capabilities of the source, state store, and sink.

Scenario: the system **finishes writing results but crashes before saving the checkpoint**. On restart, the batch may be re-read. If the sink blindly adds again, totals will be wrong. A safe design can use **upserts by stable key and version**, combined with consistent state/offset checkpoints; or a transaction spanning steps if the infrastructure supports it. Committing offsets before a successful write is also risky: a crash after commit can lose results.

**Do not confuse two types of windows:**

- **Execution batch:** the group of records processed in one run, e.g., records received within 2 seconds.
- **Business window:** the group of transactions with `eventTime` in `[10:00, 10:01)`, regardless of which execution batch they arrived in.

A business window can **span multiple micro-batches**. Hence aggregation state typically must persist across batches, alongside mechanisms to wait for late data.

### 4.3. When Is Micro-Batch Appropriate?

Micro-batch is useful when a system needs reports updated every few seconds or minutes, data arrives continuously yet group processing is convenient, and the sink writes batches more efficiently than single records. However, if a batch consistently takes longer to process than the arrival rate of new data, backlog will grow; backpressure and monitoring batch completion times are necessary.

## 5. Continuous Event Streaming

### 5.1. Principles

Event streaming consumes a **potentially unbounded data stream**. Processors stay running and react to each event as it appears. They can filter, transform, route, join, or update stateful aggregations without waiting for a scheduled batch cutoff.

For example: when E01 is processed, A's provisional total for minute 10:00 is 100; receiving E02 makes it 300; resent E02 is ignored; receiving E04 (even late) can raise the total to 380, **if time policy allows window updates**.

Continuous processing often fits fraud alerts, behavioral monitoring, device telemetry, and near-real-time operational dashboards. Despite per-event processing, actual latency still depends on networks, queues, state, checkpoints, and sinks; **event streaming does not automatically guarantee millisecond latency**.

### 5.2. Event Time, Processing Time, and Watermarks

Three easily confused concepts:

| Concept | Meaning | In the E04 example |
| --- | --- | --- |
| **Event time** | When the event actually occurred, usually from source payload | 10:00:55 |
| **Processing time** | When the processor receives/processes the event | Around 10:02:15 or later |
| **Watermark** | Timestamp used by the system to estimate that most events earlier than it have arrived | Helps decide when to publish/close windows per rules |

If grouped by processing time, E04 would be counted in minute 10:02 instead of 10:00. That violates the requirement for "revenue by the minute the transaction actually occurred".

A one-minute **tumbling window** partitions time into non-overlapping intervals:

~~~text
[10:00:00, 10:01:00) -> E01, E02, E04
[10:01:00, 10:02:00) -> E03
~~~

The bracket `[` means inclusive start, `)` means **exclusive** end. Besides tumbling windows, there are **sliding windows** (overlapping windows) and **session windows** (grouping activity periods separated by inactivity gaps).

Watermarks **do not guarantee with certainty** that all older events have arrived. They reflect the system's time-progression policy. For late data arriving after publication, pick one clear approach:

- **Allow result updates/revisions** within an allowed-lateness window; the sink must accept revisions or upserts.
- **Finalize results and route overly late events to a separate stream** for reconciliation/backfill.
- **Drop overly late events** if permitted by business requirements and the impact has been measured.

"Allow 2 minutes lateness" must be defined against actual watermark/retention mechanics; do not naively assume every event received within 2 minutes is guaranteed to be counted.

### 5.3. State and Window Lifecycle

Summing per account per minute requires maintaining state like:

~~~text
(accountId = A, windowStart = 10:00) -> sum = 300
(accountId = A, windowStart = 10:01) -> sum = 50
seenEventIds -> {E01, E02, E03, ...}
~~~

A processor typically executes this logical cycle (pseudocode):

~~~text
onEvent(raw):
    event = normalizeAndValidate(raw)
    if event is invalid: sendToErrorStream(raw); return
    if alreadyProcessed(event.eventId): return

    window = minuteWindowOf(event.eventTime)
    if windowIsTooLate(window, currentWatermark):
        sendToLateEventStream(event); return

    atomicallyUpdateState:
        markProcessed(event.eventId)
        windowSum[event.accountId, window] += event.amount

onWatermarkAdvance(watermark):
    for each window eligibleForEmission(watermark):
        sink.upsert(window.key, windowSum[window.key], revision)
    evictStateOnlyWhenLateEventPolicyAllows()
~~~

**Crucial point:** marking an event as processed and updating the sum must be **consistent under failures and recovery**. Marking E02 processed first and then crashing before adding the amount causes data loss; adding the amount but failing to record deduplication causes double-counting.

State must have bounded lifecycles: completed windows, old deduplication keys, and lookup reference data must be evicted by rule. Keeping every `eventId` in memory forever will exhaust resources. Deduplication key retention must align with how far back events can be replayed.

### 5.4. Partitioning and Distributed Processing

When running multiple parallel processors, systems typically **partition by key** (`accountId`, or a key matching the aggregation) so events for the same account meet where that account's state is managed. This reduces synchronization overhead between accumulators, though a very "hot" account can still become a bottleneck.

Do not assume global ordering across all events. A data source may preserve order **within a partition** without guaranteeing order across partitions. When joining time-varying data, decide whether to use **current value**, **processing-time snapshot**, or **version effective at event time**; the three approaches can yield different results.

## 6. Comparing the Three Models

| Criterion | Batch | Micro-batch | Continuous event streaming |
| --- | --- | --- | --- |
| **Input** | Bounded dataset | Stream divided into small execution batches | Potentially unbounded event stream |
| **Trigger** | Scheduled, manual, or when data is ready | Short intervals, size, or batching criteria | Per event / stream progression |
| **Typical latency** | Job cadence: minutes to hours or longer | Batch wait time plus processing time | Can be low, depending on architecture and load |
| **Execution unit** | Job over a large scope | One processing pass for a group of events | Events and stateful operators |
| **State storage** | Intermediate job results; external storage for reruns | Multi-batch state, checkpoints/offsets | Continuous state, checkpoints, watermarks |
| **Late data** | Rerun or amend finalized batch | Apply event-time windows and update across batches | Late-event policies and result updates |
| **Recovery** | Deterministically rerun partitions/job | Replay batches from checkpoint | Replay source and restore state/checkpoints |
| **Example** | End-of-day reconciliation, historical reports | Dashboards updated every few seconds/minutes | Instant alerts on anomalous transactions |

These are **execution models**, not three completely separate systems. One platform can support multiple models; a practical architecture can also use streaming for alerts and batch for end-of-day reconciliation.

## 7. Common Factors Determining Correctness

### 7.1. Data Quality and Transformations

Regardless of model, clearly define the input data contract and error handling:

- **Normalization:** timestamp types, currency codes, monetary units, key casing, `accountId` format.
- **Validation:** non-empty `eventId`; amounts with valid types, value ranges, and rounding rules; events conforming to schema version.
- **Filtering:** count only succeeded statuses; exclude or route cancelled/refund records per business rules.
- **Deduplication:** transaction identifying keys stable across retries, restarts, and partitions.
- **Joining:** check records missing reference data and how version changes are handled.
- **Aggregation:** define grouping keys, windows, currency units, and whether published results can be updated.

For instance, `amount = 100` is meaningless without a unit; adding VND directly to USD produces wrong numbers even though code throws no error.

### 7.2. Errors, Replays, and "Exactly Once"

In data transport systems, events may be resent or re-read on timeouts, restarts, or network interruptions. Distinguish:

- **At-most-once:** events may be lost, minimal risk of duplicate processing from replays.
- **At-least-once:** prioritizes no data loss via replay, but duplicates can occur.
- **Exactly-once:** achieving an observed business effect exactly once requires coordinating **source, state, and sink**, or designing idempotent operations. A framework supporting exactly-once for internal state **is not enough on its own to guarantee** every external API and system is also once-only.

In payment aggregation, an `upsert` keyed by `(accountId, windowStart)` and result version can be safer than "add 200" every time a message is redelivered. Rerunnability on the same inputs yielding the same outputs (**determinism/idempotency**) must be designed from the start.

For record errors (bad schema, missing fields), route to a **dead-letter queue** or quarantine store with the reason. For transient errors (network, overloaded sink), use **bounded retries with backoff**. Infinite retries on a permanently malformed record can stall the entire pipeline.

### 7.3. Backpressure and Processing Capacity

Suppose input arrives at 10,000 events/second while the pipeline only sustains 7,000 events/second. Backlog grows at roughly **3,000 events/second** if rates stay constant. Splitting into micro-batches does not eliminate this capacity gap.

Depending on infrastructure, responses include: scaling processors or partitions, reducing work/optimizing joins, rate-limiting the source, using bounded buffers, redistributing hot keys, or applying drop/shed policies **when business rules permit**. Monitor **input rate, processing rate, consumer lag, batch duration, end-to-end latency, state size, errors, and overly late events**.

### 7.4. Result Verification

A pipeline that "runs without errors" can still compute wrong numbers. Test both metrics and recovery:

| Test scenario | Expectation |
| --- | --- |
| Valid inputs E01, E02, E03, E04 | Minute 10:00 = 380; minute 10:01 = 50 |
| E02 is resent | Total does not rise to 580 |
| E04 arrives late before window closes | Counted in minute 10:00 by event time |
| E04 arrives past late-event policy | Updated, quarantined, or dropped per defined contract; tracked in metrics |
| Restart after sink write but before checkpoint | Rerun neither double-counts nor loses data |
| Bad schema, invalid negative amount, missing key | Does not silently corrupt totals; logged/routed to error stream |
| Input rate exceeds processing capacity | Backlog/latency measured, backpressure works as designed |
| Rerun batch on the same snapshot | Final result matches the previous run |

Useful invariants: **sum of valid deduplicated inputs = sum of output groups** when no other value filtering applies; **each window key yields consistent results across retries**; and **error/duplicate/late record counts are tracked separately**. When handling money, choose appropriate data types and rounding rules rather than arbitrarily summing `double`.

## 8. Choosing a Processing Approach from Business Requirements

Answer four questions before choosing tools:

1. **When are results needed?** Daily reconciliation can use batch; multi-second reports can use micro-batch; immediate fraud detection typically requires continuous streaming.
2. **Can data arrive late, be resent, or change state?** If yes, design deduplication, event time, result amendments, and backfill regardless of model.
3. **How much data and state must be handled?** A small set can use Java Collections/Stream API; large or unbounded streams require durable state storage, partitioning, and recovery.
4. **Can the output tolerate rewrites?** Define idempotency keys, commits/checkpoints, versions, and merge rules for reruns.

A practical payment architecture may combine **streaming** to detect suspicious transactions, **micro-batch** to update dashboards, and **batch** to reconcile finalized numbers. All results must share the same definitions of "valid transaction", "unique event", time zone, and adjustment policies so they can be compared.

## 9. Self-Check

**Question 1.** A micro-batch collects records every 5 seconds. Must a 1-minute event-time window report wait for exactly 12 batches before closing the window?

**Answer:** No. Late events can belong to an earlier window, and window closing time depends on watermarks/late-event policies, not simply batch count or wall-clock time.

**Question 2.** A consumer processes E02, writes the total to the database, and then loses connection before committing the offset. Upon restart, E02 is re-read. What property must the sink operation have?

**Answer:** It needs **idempotent** writes or consistent transactional/checkpoint coordination so re-reading does not increment the total a second time. Relying solely on an ordered source does not solve this.

**Question 3.** Why does `List<Payment>.stream()` in Java not automatically turn a program into event streaming?

**Answer:** It is an API operating on a finite dataset within a running process. By itself it provides no unbounded event source, offset tracking, durable checkpoints, watermarks, or distributed recovery.

**Question 4.** Two systems both report "total transactions for minute 10:00", but system A uses ingestion time and system B uses event time. What happens with E04?

**Answer:** A may place E04 in minute 10:02; B places E04 in minute 10:00 if its late-event policy permits. Before comparing reports, align on **time semantics**.

---

**Key takeaways:** Batch, micro-batch, and event streaming differ primarily in **how work is partitioned and triggered**, **result latency**, and **how state is maintained/recovered**. Pipeline correctness must still be safeguarded end-to-end: normalize → validate → deduplicate → join → aggregate → write and verify results.
