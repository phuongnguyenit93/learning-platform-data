# Reusing Graph Models Between Batch and Streaming

## 1. One Processing Graph Can Serve Both Batch and Continuous Data

In **Dataflow Programming**, a program is described as a graph of data sources, transformations, and output sinks. The graph expresses which stages data passes through and which stages depend on others. The same business logic often needs to run on two types of data:

- **Batch processing:** The input is a finite dataset that already exists or is defined for a single run. The system processes that set and terminates.
- **Stream processing:** The input is a sequence of events arriving over time, potentially continuing indefinitely. The system processes items or windows as data arrives.

For example, a sales system needs to compute revenue per customer. During the day, it updates total revenue as new orders appear. At the end of the day, it re-runs the full dataset to reconcile or correct results affected by late events. Both jobs can share validation, normalization, key extraction, and revenue addition rules; however, how time, state, and completion are organized will differ.

```mermaid
flowchart LR
    S1["Batch source<br/>finite dataset"] --> G["Shared graph logic"]
    S2["Stream source<br/>continuous events"] --> G
    G --> B["Batch runner"]
    G --> R["Streaming runner"]
    B --> O1["Batch result"]
    R --> O2["Continuously updated result"]
```

The idea of **graph reuse** is to keep shared processing rules and dependency relationships with identical meaning, while supplying execution modes suited to each source's characteristics. It does not mean simply renaming a batch source to a stream makes all behavior equivalent.

To reuse safely, you must identify which parts are pure data logic and which depend on time, state, triggers, checkpoints, retries, and sinks. These differences determine whether batch and streaming results can be compared directly.

## 2. Bounded and Unbounded Data

A foundational distinction is whether **the dataset is bounded** or **has no known endpoint in advance**.

| Characteristic | Batch / Bounded | Streaming / Unbounded |
| --- | --- | --- |
| Input scope | A finite set, potentially with known size or endpoint. | Events continue arriving; cannot wait for the entire source to finish. |
| Execution timing | Typically processed after collection or on a schedule. | Processed as data arrives, continuously or via micro-batches. |
| Completion | Can terminate after reading the whole input set. | Usually terminates only when stopped, source closes, or job drains. |
| Global aggregation | Can wait for all input and compute one final result. | Must use state/windows/triggers or a business termination condition. |
| Time | Can use event timestamps for historical analysis. | Must handle event time, processing time, watermarks, and late data. |
| Recovery | Can re-run the entire set or partition. | Typically requires checkpoints, offsets, state recovery, and replay. |
| Resources | Can plan capacity from total data size, though memory bounds remain needed. | Requires bounded state, bounded queues, and retention policies. |

A batch dataset can also be read in multiple chunks or partitions; that does not turn it into an unbounded stream. Conversely, a streaming engine can execute in micro-batches while the logical source remains unbounded.

### 2.1. Batch Can Be Viewed as a Finite Stream

Conceptually, a bounded dataset can be represented as a sequence of elements ending with a completion signal. This enables reusing item-by-item transformations such as:

- Record parsing.
- Schema validation.
- Field normalization.
- Reference data enrichment.
- Key extraction.
- Derived value computation.

These transformations can share identical semantics across batch and stream if they are deterministic functions, have no ordering dependencies outside the contract, and do not mutate shared state.

### 2.2. Streaming Is Not an Endless Batch

A stream can contain late, duplicate, out-of-order events, or experience fluctuating arrival rates. It may also never complete. Therefore, computations like "total revenue across the entire stream" cannot wait for the end of the source to return a result if no endpoint exists.

Streaming typically answers a more specific question: "What is the total revenue per customer per hour, by event time, and how late can data arrive?" This question introduces time windows, watermarks, and late-event policies to the graph.

## 3. Which Parts of a Graph Should Be Shared?

A graph can be divided into three logical layers:

1. **Domain transformations:** Runtime-independent business rules, such as parsing, validation, normalization, tax calculation, and unit conversion.
2. **Execution semantics:** How data is grouped, how time is tracked, and how state, windows, triggers, ordering, retries, and backpressure are managed.
3. **I/O adapters:** Reading files or brokers, writing databases or object storage, and managing offsets and checkpoints.

```mermaid
flowchart TB
    subgraph sources["Data sources"]
        BF["File / table"]
        ST["Broker / event source"]
    end
    subgraph shared["Shared logic"]
        P["Parse + validate"]
        N["Normalize + enrich"]
        K["Key selector"]
        A["Business aggregate function"]
    end
    subgraph runtime["Execution semantics"]
        BR["Batch grouping / finalization"]
        SR["Window / watermark / trigger / state"]
    end
    subgraph sinks["Sinks"]
        BO["Batch table / file"]
        SO["Streaming sink / serving store"]
    end
    BF --> P
    ST --> P
    P --> N --> K --> A
    A --> BR --> BO
    A --> SR --> SO
```

**Can be shared:**

- Event data types and schemas.
- Parse/validate/normalize rules.
- Business key extraction functions.
- Functions updating an aggregate from a single event.
- Validation and data-error handling rules.
- Pure computations independent of execution schedule.

**Must be configured or implemented per runtime:**

- Source reading, partitioning, and data distribution.
- Windows, watermarks, triggers, and allowed lateness.
- State backends, checkpointing, and recovery.
- Ordering, deduplication, retry, and late-data policies.
- Output write modes: append, upsert, changelog, or snapshot.
- Concurrency, queue, and backpressure bounds.

Forcing all differences into a single handler full of `if (isStreaming)` branches mixes business logic and runtime logic. Define a shared transformation contract and let each runner manage execution semantics separately.

## 4. Conditions for Safe Shared Transformations

A transformation shared across batch and streaming should satisfy well-defined properties.

### 4.1. Deterministic and Repeatable

Given the same inputs and business parameters, the transformation should produce the same output. For example:

```java
static long lineTotalCents(int quantity, long unitPriceCents) {
    return Math.multiplyExact(quantity, unitPriceCents);
}
```

This function reads no system clock, accesses no global variables, and produces no side effects. Therefore, it can re-run during batch backfills or stream replays regardless of execution time.

Conversely, if a transformation calls `Instant.now()` internally, replaying the same event the next day can yield a different output. When time is needed, pass the timestamp or clock abstraction as an explicit input so the contract remains controlled.

### 4.2. Never Mutate Shared Payloads

An event may fan out to both a storage branch and an aggregation branch. If one branch mutates a mutable object, the other branch may observe altered data. Using immutable value objects or snapshots at fan-out boundaries makes shared logic safer to reuse.

### 4.3. Separate State Updates from State Storage

Instead of letting business functions directly read/write Redis or a database, express updates as:

```text
newState = update(oldState, event)
```

A batch runner can group events and fold them into a final state. A stream runner can invoke the same function per incoming event and persist state into a checkpointed state backend. Sharing the update function does not imply both runtimes share the same commit or recovery mechanism.

### 4.4. Specify Ordering and Associativity of Merges

Aggregations like sum/count can be partially computed across partitions and merged if the combine operation is associative and matches the data type. Other computations are order-sensitive, such as taking the "latest value" without an explicit sequence or timestamp.

With floating-point numbers, addition order can alter results due to rounding. For currency, prefer integer minor units or `BigDecimal` with explicit scale and rounding rules.

## 5. A Shared Business Graph: Order Processing

Consider the graph:

```mermaid
flowchart LR
    S["OrderEvent"] --> P["Parse"]
    P --> V["Validate"]
    V --> N["Normalize"]
    N --> K["Key by customerId"]
    K --> A["Update revenue aggregate"]
    A --> O["Output"]
```

The graph describes identical business steps for both modes:

- Batch: read all orders of the day, process, group by `customerId`, and produce end-of-day revenue totals.
- Streaming: receive each `OrderEvent`, update the aggregate by `customerId` and time window, and emit results per trigger.

The difference does not lie in `amount × quantity`, but in **when the aggregate is considered complete** and **whether results may change after emission**.

## 6. Windows: Turning Unbounded Streams into Finite Sets

To aggregate an endless stream, data is typically divided into **windows**. Each window is a finite subset governed by a time or count rule.

### 6.1. Tumbling Window

Fixed-size, non-overlapping windows:

```mermaid
flowchart LR
    subgraph W1["10:00–10:05"]
        A["e1"] --- B["e2"]
    end
    subgraph W2["10:05–10:10"]
        C["e3"] --- D["e4"]
    end
    subgraph W3["10:10–10:15"]
        E["e5"]
    end
```

Example: total revenue every 5 minutes. Each event belongs to one window based on the chosen timestamp. Tumbling windows suit hourly/daily reports and periodic metrics.

### 6.2. Sliding Window

Windows of size `W` sliding by step `S`, where `S < W` so windows overlap:

```text
Window size = 10 minutes
Slide       =  5 minutes

10:00–10:10
10:05–10:15
10:10–10:20
```

An event can belong to multiple windows. Sliding windows are useful for "rolling 10-minute totals updated every 5 minutes," though you must account for increased state and per-event processing cost.

### 6.3. Session Window

Session windows group events for a key as long as gaps between events do not exceed an inactivity threshold. When a user stops interacting long enough, the session ends; subsequent events start a new session.

```mermaid
flowchart LR
    A["event"] --> B["event"]
    B --> C["short gap"]
    C --> D["event"]
    D --> E["long gap"]
    E --> F["new session"]
```

Session windows suit user visit analysis, gaming sessions, or user action sequences. A late event can merge two previously separate sessions; the runtime must support window merging and corresponding result updates if required.

## 7. Event Time and Processing Time

Batch and streaming can read the same timestamp field, provided both agree on what that timestamp means.

- **Event time:** When the event occurred in the business domain, recorded in the event.
- **Processing time:** When the system processes the event.
- **Ingestion time:** When the system receives the event at the source or broker.

For instance, a sensor records temperature at 10:00, loses connectivity, and transmits at 10:07. Event time is 10:00; processing time is 10:07. Computing averages by processing time puts the event into 10:05–10:10. Computing by event time puts it into 10:00–10:05.

```mermaid
sequenceDiagram
    participant D as Device
    participant B as Broker
    participant P as Processor
    D->>B: Event timestamp=10:00
    Note over D,B: Network outage
    B->>P: Event arrives=10:07
    Note over P: Event time 10:00; processing time 10:07
```

If batch and stream use different timestamps, the same data lands in different windows and yields mismatched results. For reconciliation, align on:

- Which source timestamp field is used.
- Timezone and UTC normalization rules.
- Handling missing or malformed timestamps.
- Window rules, boundaries, and precision.
- Late-event policies.

## 8. Watermarks, Triggers, and Late Data

A stream cannot be certain that "no more events for 10:00–10:05 remain" purely from wall-clock time. Older events can arrive late. A **watermark** is an estimate of event-time progress indicating the system believes events earlier than that mark have arrived, under source/runtime assumptions and policies.

For example, a watermark at 10:06 allows the system to treat the 10:00–10:05 window as eligible to emit its primary result. A watermark is not an absolute guarantee that no older events exist; late events may still appear.

### 8.1. Triggers

A **trigger** decides when a window emits results:

- Watermark trigger: emits when the watermark passes the window end.
- Early trigger: emits provisional results before the window is deemed complete.
- Late trigger: emits updates when an event arrives past the watermark but within allowed lateness.
- Count or processing-time trigger: emits periodically when enough items arrive or intervals elapse.

### 8.2. Allowed Lateness

**Allowed lateness** defines how long a window retains state after the watermark passes window end to accept late events. Once expired, overly late events can be dropped, routed to a side output, or handled via a separate correction branch.

```mermaid
flowchart LR
    E["Event time in window"] --> W["Watermark passes end"]
    W --> T["Emit main result"]
    T --> L["Retain state during allowed lateness"]
    L -->|"Late event arrives"| U["Update / emit revised result"]
    L -->|"Expired"| C["Close and purge state"]
```

Batch can typically read the entire historical dataset before computing final results. Streaming needs watermarks/triggers to decide when to emit provisional outputs and reclaim state. If batch applies identical event-time windows and aggregation rules, it can recompute final results once late data has arrived.

## 9. State: Batch Fold vs. Streaming Keyed State

Many computations cannot process an event in isolation and must remember prior results. For instance, total revenue per customer requires state:

```text
state[customerId] = {
  orderCount,
  totalRevenueCents
}
```

Batch can group data by key and fold from initial state to final state. Streaming can maintain per-key state, updating as each event arrives.

| Aspect | Batch | Streaming |
| --- | --- | --- |
| State lifecycle | Usually scoped to one job or partition; ends when job finishes. | Spans many events and potentially multiple checkpoints/restarts. |
| Updates | Fold/reduce over a bounded dataset. | Incremental update per event or micro-batch. |
| State cleanup | Reclaimed after job completion. | Requires TTL, window expiration, or cleanup rules. |
| Recovery | Re-run partition/job from input. | Restore state and source offsets consistently. |
| Duplicates | Can deduplicate across the dataset. | Requires event IDs, idempotency, or source/runtime semantics. |

### 9.1. Sharing the Same State Update Function

Logic can be isolated into a function:

```java
record RevenueState(long orderCount, long totalCents) {}
record OrderEvent(String eventId, String customerId, long amountCents) {}

static RevenueState addOrder(
        RevenueState oldState, OrderEvent event) {
    return new RevenueState(
            Math.addExact(oldState.orderCount(), 1),
            Math.addExact(oldState.totalCents(), event.amountCents()));
}
```

Batch can invoke this inside `reduce`/`fold`. Streaming invokes the same function when a valid event reaches the state owner for `customerId`. The update function is identical, while the runner ensures each event applies the right number of times per source and checkpoint semantics.

### 9.2. TTL and Bounding State Growth

Retaining state forever for every customer ever seen allows key counts to grow without bound. Streaming requires eviction rules: inactivity TTL, window expiration, business retention, or snapshots to external storage. State eviction must account for late events and replay requirements.

## 10. Output Semantics: Append, Upsert, and Changelog

Batch usually emits one final result per key or window. Streaming may emit multiple updates for the same key/window.

Example window revenue total:

```text
10:00: event +100     -> total=100
10:01: event +50      -> total=150
10:03: late event +20 -> total=170
```

If the sink only appends every emission, downstream sees three rows (`100`, `150`, `170`) and must know which is latest. If the sink uses upserts keyed by `(customerId, windowStart)`, newer results overwrite older snapshots. If auditing is needed, use a changelog with versions/sequences.

| Output Mode | Meaning | Best Fit |
| --- | --- | --- |
| **Append** | Inserts new records only; never mutates prior outputs. | Events needing no updates or windows emitting only on close. |
| **Upsert** | Inserts or replaces by identifier key. | Current-state tables, aggregates with late updates. |
| **Changelog** | Emits ordered/versioned insert/update/delete changes. | Downstream systems synchronizing continuous state. |
| **Snapshot** | Writes entire state at a point in time. | Reconciliation, checkpoints, or read serving. |

To ensure batch and stream produce reconcilable results, compare using matching **output keys, windows, event-time policies, deduplication, and version selection rules**. Comparing only row counts or global sums can mask discrepancies.

## 11. Replay, Backfill, and Batch/Stream Reconciliation

A major benefit of shared logic is re-running historical data:

- **Replay:** Re-reading events from offsets or logs to recover or verify a pipeline.
- **Backfill:** Processing historical data to populate results for a past time range or partition set.
- **Reconciliation:** Comparing streaming outputs against authoritative batch computations to spot drift.

```mermaid
flowchart TB
    log["Event log / immutable source"] --> live["Streaming graph"]
    log --> backfill["Batch graph"]
    live --> current["Serving state"]
    backfill --> expected["Recomputed result"]
    current --> compare["Reconciliation"]
    expected --> compare
    compare --> repair["Repair / alert"]
```

For safe replay:

1. Events have stable IDs or a reliable deduplication mechanism.
2. Schemas/versions are managed so old events remain readable.
3. Business logic has explicit versions or parameters.
4. Side effects are idempotent or isolated from computation steps.
5. Offsets/checkpoints and state restore consistently.
6. Outputs carry keys and versions so stale runs do not overwrite newer results.

### 11.1. Batch Is a Reconciliation Baseline, Not Inherently Truth

Batch is authoritative only when it uses the agreed-upon data, schema, timestamps, deduplication rules, and logic version. If batch ignores late events or uses a different timezone, batch results can also be wrong relative to requirements.

Record metadata for every run: data cutoff time, source offsets or snapshot ID, schema version, code/config version, event-time range, and deduplication rules. This explains why two backfills for the same period might differ.

## 12. Exactly-Once and Side Effects

A graph can share identical transformations while differing in execution and output behavior:

- A batch job may retry a failed partition.
- A streaming job may replay events from the last checkpoint.
- A sink may receive a record again if failure happens after writing but before committing the checkpoint.

**Exactly-once processing** is a runtime guarantee scoped to the sources, state, and sinks it integrates with. It does not automatically turn arbitrary HTTP calls, emails, or payments into exactly-once actions.

Common safeguards:

- Use stable event IDs and idempotency keys.
- Use upserts keyed by business key and event version.
- Commit outputs alongside checkpoints/offsets in a single transaction if supported.
- Separate pure computations from side effects.
- Use outbox/inbox patterns or sink-side deduplication where needed.

If an event is applied twice to revenue addition, totals double. Track processed event IDs to deduplicate, or use transactional semantics ensuring each event applies once within the defined scope.

## 13. Java 17 Example: Sharing Logic Across Batch and Stream

The following example separates **business functions** from execution runners. The same `normalize` and `addOrder` functions are called in the batch fold and in a streaming per-event state update function.

Java 17+ code, saved as `SharedBatchStreamLogic.java`:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class SharedBatchStreamLogic {
    record RawOrder(
            String eventId, String customerId, long amountCents) {}

    record OrderEvent(
            String eventId, String customerId, long amountCents) {}

    record RevenueState(long orderCount, long totalCents) {
        static RevenueState empty() {
            return new RevenueState(0, 0);
        }
    }

    // Pure transformation: shared by batch and stream.
    static OrderEvent normalize(RawOrder raw) {
        Objects.requireNonNull(raw, "raw");
        Objects.requireNonNull(raw.eventId(), "eventId");
        Objects.requireNonNull(raw.customerId(), "customerId");
        if (raw.eventId().isBlank() || raw.customerId().isBlank()
                || raw.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        return new OrderEvent(
                raw.eventId(), raw.customerId(), raw.amountCents());
    }

    // Pure aggregate update: touches no storage or clock.
    static RevenueState addOrder(
            RevenueState oldState, OrderEvent event) {
        return new RevenueState(
                Math.addExact(oldState.orderCount(), 1),
                Math.addExact(oldState.totalCents(), event.amountCents()));
    }

    // Batch runner: processes finite input and returns final per-key snapshot.
    static Map<String, RevenueState> runBatch(List<RawOrder> input) {
        Map<String, RevenueState> state = new HashMap<>();
        for (RawOrder raw : input) {
            OrderEvent event = normalize(raw);
            state.compute(
                    event.customerId(),
                    (key, old) -> addOrder(
                            old == null ? RevenueState.empty() : old, event));
        }
        return Map.copyOf(state);
    }

    // Stream runner: updates one key's state per incoming event.
    // Real runtimes must guarantee key ownership, ordering, checkpointing,
    // and deduplication by eventId.
    static RevenueState applyStreamingEvent(
            RevenueState oldState, RawOrder raw) {
        return addOrder(oldState, normalize(raw));
    }

    public static void main(String[] args) {
        List<RawOrder> orders = List.of(
                new RawOrder("e1", "C-1", 1000),
                new RawOrder("e2", "C-2", 2500),
                new RawOrder("e3", "C-1", 500));

        Map<String, RevenueState> batch = runBatch(orders);
        System.out.println("batch=" + new TreeMap<>(batch));

        RevenueState streamState = RevenueState.empty();
        streamState = applyStreamingEvent(streamState, orders.get(0));
        streamState = applyStreamingEvent(streamState, orders.get(2));
        System.out.println("stream C-1=" + streamState);
    }
}
```

Sample output:

```text
batch={C-1=RevenueState[orderCount=2, totalCents=1500], C-2=RevenueState[orderCount=1, totalCents=2500]}
stream C-1=RevenueState[orderCount=2, totalCents=1500]
```

Here, batch processes all three orders and produces snapshots for both customers. The streaming section illustrates two events for customer C-1 arriving over time and updating state incrementally. Both execution modes reuse the exact same normalization and aggregate update rules.

**Limitations of the example:** `applyStreamingEvent` is only a state update function, not a streaming engine. It does not handle duplicate events, windows, watermarks, state backends, concurrent updates, or checkpoints. In production, the runtime must route the same `customerId` to its state owner, define event ordering, and ensure event replays do not double-count.

## 14. Operator Example on a Stream Framework

Frameworks like Apache Beam, Flink, or Kafka Streams provide APIs to define graphs and execution semantics. API names and settings vary, yet the structure typically includes:

```text
source
  -> parse
  -> validate
  -> normalize
  -> keyBy(customerId)
  -> window(eventTime)
  -> aggregate(addOrder)
  -> sink
```

A graph can be configured with a bounded source for batch or an unbounded source for streaming. Parse/validate/normalize/aggregate steps can be shared if the framework allows identical transformation types. Windows and triggers are typically configured per execution mode.

Conceptual pseudocode example:

```java
// Pseudocode: concrete API names depend on the framework.
PipelineGraph graph = source
    .map(this::parse)
    .filter(this::isValid)
    .map(this::normalize)
    .keyBy(OrderEvent::customerId)
    .aggregate(this::addOrder);

// Batch runner: bounded input, finalizes after reading all data.
runBatch(graph, boundedSource, batchSink);

// Streaming runner: unbounded input, adds window/time/trigger.
runStream(
    graph,
    unboundedSource,
    eventTimeWindows,
    watermarkPolicy,
    lateDataPolicy,
    streamingSink);
```

This is **architectural pseudocode**, not compilable Java API code. With a specific framework, verify whether the graph/transforms can be reused verbatim or whether you construct two pipeline graphs sharing the same function objects with distinct window/source/sink configurations.

## 15. Differences to Control When Moving from Batch to Streaming

| Aspect | Question to Answer |
| --- | --- |
| Schema | Do batch and stream share the same schema/version or need migration? |
| Ordering | Is ordering required by key, sequence, or event time? |
| Time semantics | Use event time, processing time, or ingestion time? |
| Window | Aggregate whole dataset or tumbling/sliding/session windows? |
| Late data | Are late events updated, sent to side output, or dropped? |
| State | How long does keyed state live and how is it recovered? |
| Deduplication | Which event ID identifies duplicate records? |
| Trigger | When are provisional and final results emitted? |
| Sink | Append, upsert, changelog, or snapshot? |
| Delivery | At-most-once, at-least-once, or exactly-once within what scope? |
| Backpressure | When source outpaces sink, how are demand/queues/overflow handled? |
| Replay | Can the same data and same logic version be re-run? |

Do not assume batch and stream must produce identical outputs at every moment in time. A stream may emit provisional results before late events arrive; a batch job running later with complete data may compute a different final figure. What you compare are results after applying identical event-time windows, late-data policies, and data cutoffs.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reusing the same graph without defining windows for streaming | Global aggregates retain unbounded state or never finish. | Define windows, triggers, or state retention. |
| Using processing time in streaming and event time in batch | Identical events land in different intervals. | Align timestamp fields and semantics. |
| Treating watermarks as guarantees against late events | Late historical events get dropped or misprocessed. | Define allowed lateness and late-data paths. |
| Shared functions reading system clock or global state | Replays yield different outputs or activations contend. | Pass time and state as explicit inputs. |
| Batch and stream using different dedup rules | Aggregations diverge on duplicates. | Share event IDs and deduplication policies. |
| Stream emitting updates to an append-only sink without versions | Downstream cannot tell which snapshot is newest. | Use upserts/changelogs or emit final-only. |
| Assuming checkpoints make external side effects exactly-once | External APIs receive duplicate calls on retry. | Idempotency keys, transactions, or outbox/inbox. |
| Unbounded keyed state | State grows with key count and time. | TTL, window expiration, cleanup, and capacity caps. |
| Testing only batch outputs | Late events, triggers, and stream recovery bugs go unseen. | Test streaming with simulated clocks, watermarks, and restarts. |

## 17. Workflow for Reusing Graphs

### Step 1 — Define a Shared Data Contract

Define event schemas, keys, timestamps, event IDs, versions, and validation rules. Ensure batch and stream interpret fields identically.

### Step 2 — Extract Domain Transformations

Place parse/normalize/business calculations into deterministic, side-effect-free functions. Use immutable inputs/outputs so branches can safely share data.

### Step 3 — Define State and Aggregates

Write state update functions decoupled from storage. Check whether merges are associative, commutative, or order-sensitive; select numeric types and rounding rules carefully.

### Step 4 — Choose Batch Semantics

Define input snapshots, partitions, error handling, grouping/reduction, and finalization timing. To reconcile with streaming, use matching event-time windows.

### Step 5 — Choose Streaming Semantics

Define key ownership, windows, watermarks, triggers, allowed lateness, TTL, checkpoints, backpressure, and sink output modes.

### Step 6 — Define Replay and Reconciliation

Retain event IDs, schema versions, logic versions, and replayable sources. Choose output keys and idempotency so backfills do not overwrite newer results.

### Step 7 — Test Both Runners on Identical Data

Run batch and stream on the same event set, including in-order, out-of-order, duplicate, late, and boundary data. Compare final results under matching windows and policies.

### Step 8 — Instrument and Operate

Monitor throughput, latency, watermark lag, late event counts, state size, checkpoint duration, queue depth, retries, and output corrections. Ensure streaming does not accumulate unbounded state or backlogs.

## 18. Self-Assessment Exercises

**Exercise A — Shared Parts.** A graph includes parse, validate, normalize product codes, compute tax, and write results. Which parts can be shared between batch and stream? Which depend on the runner?

**Hint:** Parse/validate/normalize/tax calculation can be shared if deterministic. Sources/sinks, windows, watermarks, triggers, checkpoints, state, and backpressure depend on execution mode.

**Exercise B — Event Time.** An event occurs at 09:58 and arrives at 10:04. Is a 5-minute window from 09:55 to 10:00 evaluated by event time or processing time?

**Hint:** Event time places it in 09:55–10:00; processing time could place it in 10:00–10:05. Batch and stream must standardize timestamps.

**Exercise C — Late Events.** The watermark has passed window end, yet an event arrives within allowed lateness. What can the system do?

**Hint:** Update state and emit a correction/upsert/changelog; or route to a side output per policy. Once allowed lateness expires, state closes and overly late events are handled separately.

**Exercise D — Batch/Stream Mismatch.** Streaming emitted a total of 1,000, then a late event worth 50 arrived. Batch re-runs on the full dataset and outputs 1,050. Is the shared graph necessarily wrong?

**Hint:** No. Streaming may have emitted a provisional result; if the late-data policy permits updates, the final result should converge to 1,050. Verify that the sink supports upsert/changelog.

**Exercise E — Replay.** A revenue event is replayed after a checkpoint. If the aggregate function only adds `amount`, what happens and what mechanism is needed?

**Hint:** Revenue is double-counted. Deduplication by event ID, transaction/checkpoint semantics, or idempotent sinks/state are required.

**Exercise F — Window Selection.** You need total revenue over 15-minute intervals updated every 5 minutes. Is a tumbling or sliding window appropriate?

**Hint:** A 15-minute sliding window with a 5-minute slide. An event can belong to multiple windows, so account for increased state and processing cost.

## 19. Key Takeaways

**Reusing graphs between batch and streaming** means reusing schemas, transformation rules, and business computations that share identical meaning. Batch operates on bounded data and can generally finalize upon reaching input end. Streaming processes unbounded data, requiring windows, event time, watermarks, triggers, state retention, checkpoints, and backpressure.

For both modes to produce reconcilable results, unify **keys, timestamps, windows, deduplication, business logic, and versions**. Streaming outputs may be provisional snapshots updated by late events; batch backfills can recompute final results from historical sources. Separating domain transformations from execution semantics allows graphs to be reused while keeping real runtime differences explicit.
