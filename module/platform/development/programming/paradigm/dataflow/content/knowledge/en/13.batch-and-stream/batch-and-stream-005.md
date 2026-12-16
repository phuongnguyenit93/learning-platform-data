# Full-Input Blocking Operators and Early-Emitting Operators

In **batch** programming, a job typically receives a finite dataset, processes it, and returns results. In **stream processing**, data arrives over time and the pipeline tries to process each item or small group as soon as conditions allow. This distinction shows clearly in operators: some can emit output as soon as a single token arrives, while others must wait for more data—or even wait for **the entire input to end**—before emitting their first result.

For example, `map(x -> x * 2)` transforms each element independently; upon receiving `3`, it can emit `6` immediately. Conversely, `sorted()` cannot be certain of the smallest element without knowing whether smaller elements will arrive later. `count()` also cannot announce the final total before knowing the source has ended. Such operators introduce a **barrier** in the pipeline: upstream data may already have arrived, yet downstream has not received a complete result.

This lesson belongs to the **Batch and Stream** chapter of the `DATAFLOW_PROGRAMMING` module. We will distinguish early-emitting operators, operators waiting for sufficient data, and full-input blocking operators; examine time windows, watermarks, joins, memory, latency, and backpressure; and connect them to Java Streams, `CompletableFuture`, and Reactive Streams.

## Learning Objectives

After this lesson, you will be able to:

1. Classify operators by when they can emit their first result and their final result.
2. Explain why `map`, `filter`, and `flatMap` generally emit early, while `sort`, `count`, and global aggregations need more data.
3. Distinguish **streaming**, **blocking**, **stateful**, **terminal**, and **short-circuiting** operations.
4. Use windows and watermarks to turn unbounded-stream problems into finite scopes whose results can be finalized.
5. Estimate buffer costs, latency, and backpressure effects when placing a barrier in a graph.
6. Choose APIs suited for bounded or continuous data and understand each abstraction's limits.

## 1. Emission Timing Is an Operator Property

Consider a simple pipeline:

```mermaid
flowchart LR
    S["Data source"] --> M["map"]
    M --> F["filter"]
    F --> O["Sink"]
```

When the source emits a token `x`, `map` computes `f(x)` and forwards it immediately to `filter`; if the predicate holds, `filter` emits that token to the sink. Neither operator needs to know how many items remain in the source. They operate on a **prefix**: the portion of data already received suffices to decide that portion's output.

By contrast, placing `sort` between `filter` and the sink:

```mermaid
flowchart LR
    S["Source"] --> M["map / filter"]
    M --> B["Sort: buffer input"]
    B -.->|"Wait for end-of-stream"| E["Input ended"]
    E --> O["Emit sorted order"]
```

`sort` can continuously receive and store tokens, yet it cannot emit the first item of the globally sorted result until the input scope closes. Therefore, examine two separate questions:

- **First-result latency:** How long from first input data until downstream receives the first output?
- **Completion latency:** How long until the entire scope's results are known and emitted?

An operator may emit early yet still wait for EOS to know the stream is complete. `map` is an example: it emits each item early, but knows the pipeline is finished only when the source completes and all in-flight work finishes.

## 2. Classifying Operators by Early-Emission Capability

| Category | Examples | Can Emit Before EOS? | What State Must Be Kept? |
| --- | --- | --- | --- |
| **Per-item streaming** | `map`, `filter`, `peek` | Yes, after processing each token | Usually does not retain all input; small state possible per operator. |
| **Expansion / flattening** | `flatMap`, `concatMap` | Yes, as inner streams emit data | Tracks inner streams and their ordering/completion. |
| **Prefix / short-circuit** | `take(k)`, `limit(k)`, `findFirst` | Yes; may terminate early | Counts or holds current candidate. |
| **Incremental aggregation** | Accumulator-style `sum`, `count`, `average` | Can emit updated snapshots; final result needs EOS | Accumulator and aggregation state. |
| **Global blocking** | `sorted`, global `min/max` for final result, `toList` | Typically no complete output before EOS | Entire dataset or candidate structure sufficient to prove final result. |
| **Global join/grouping** | Joining two finite sets, global group-by | Usually waits for one/both inputs to close or clear boundary | Hash tables, per-key state, and group-closing rules. |
| **Windowed stateful** | Window aggregate, window sort, window join | Can emit once window is eligible to close | Per-window state, watermarks, and allowed lateness. |

This classification follows common semantics; frameworks may offer incremental, approximate, or materialized variants. Always inspect the specific operator contract, especially regarding ordering, buffering, and completion signals.

### Streaming Does Not Mean Stateless

`map` is usually stateless when output depends solely on the current token. `distinct`, `deduplicate`, `runningSum`, or `groupBy` can emit early yet still maintain state. A **stateful** operator is not necessarily full-blocking; it can update state and emit per token.

### Terminal Does Not Mean Blocking

In Java Streams, `collect`, `count`, and `toList` are terminal operations because they trigger and terminate pipeline traversal. Some terminal operations must traverse the entire source, whereas `findFirst`, `anyMatch`, or `limit` can short-circuit. Conversely, `sorted()` is an intermediate operation yet remains stateful and must buffer its input scope before emitting sorted output.

## 3. Operators Requiring the Full Input

An operator must wait for the entire input when **the correct result cannot be determined solely from the data received so far**. An EOS signal or equivalent boundary indicates that the dataset is complete.

### Global Sort

Given input `[8, 3, 9, 1, 5]`, ascending sort must return `[1, 3, 5, 8, 9]`. Upon seeing `8`, it cannot emit `8` because a smaller value may arrive later. Sort generally buffers the full scope, then sorts and emits results.

With `n` elements, comparison sort typically takes `O(n log n)` time and stores data or references requiring `O(n)` memory in-memory. If data exceeds RAM, the runtime can use external sort: sort chunks and merge runs on disk, lowering RAM usage at the cost of higher I/O and latency.

`sorted().limit(k)` usually still reads the full input to determine the k smallest elements. If only top-k is needed, a heap of size k can be kept during the scan: `O(k)` memory, typical `O(n log k)` time, though it still reads until EOS to ensure no better candidate arrives.

### Count and Global Aggregation

`count()` cannot know the final total before EOS. However, it can update an accumulator on each token:

```text
input:        4, 7, 2, 9, EOS
runningCount: 1, 2, 3, 4
finalCount:   4 (finalized only upon EOS)
```

Similarly, `sum` can maintain a *running sum* and emit updated snapshots if the protocol requires them. If a consumer needs an **exact final result**, it must know the input has ended. `average` needs only sum and count; it does not retain every element if only the final average is needed.

### Min and Max: Small State, Final Result Still Needs EOS

To find the minimum, you can keep a `currentMin` candidate and update it whenever a smaller token arrives. Memory is just `O(1)` for a scalar stream. However, emitting `currentMin` as final before EOS risks a smaller token arriving later and invalidating it. You can emit **provisional updates** with clear semantics, or wait for EOS to emit the final result.

### Global Group-By and Join

Global group-by must know which records share a key. An implementation can create and incrementally update groups, yet declaring a group complete requires knowing no more records for that key will arrive. For bounded sources this ties to EOS; for unbounded streams it requires timeouts, windows, watermarks, or state TTL policies.

Batch joins of two bounded sets typically store at least one side in a hash table or sort both sides to match. A stream join without time or key retention bounds may retain infinite state. Choosing the join algorithm therefore directly impacts memory and emission timing.

| Operator | Can Update Internally Early? | When Is Complete Result Finalized? |
| --- | --- | --- |
| `sort` | Can collect and build intermediate runs | When sort scope closes (EOS/window close). |
| `count` / `sum` | Yes, updates accumulator per token | When input ends or when emitting versioned snapshots. |
| `min` / `max` | Yes, updates current candidate | When input ends or scope closes. |
| `groupBy` | Yes, creates and updates groups | When key/window is deemed complete or state expires per contract. |
| Batch join | Yes, builds index/hash state | When sufficient data arrives from inputs per join semantics. |

## 4. Operators That Can Emit Early per Token

### Map

`map(f)` takes a token, applies `f`, and emits the result. If `f` is a finite synchronous computation requiring no other data, the operator does not wait for the next token.

```text
Input:  2  4  6  8
Map(x*2):
Output: 4  8 12 16
         ↑ each token emitted once processed
```

`map` can still introduce latency if `f` is slow, performs blocking I/O, or waits on external services. Streaming describes item-by-item emission capability, not instantaneous per-item completion.

### Filter

`filter(predicate)` decides immediately for each token: emit if true, drop if false. No need to wait for the full source. Output rate may be lower than input rate as some tokens are discarded.

### FlatMap

`flatMap(f)` turns one token into zero, one, or more tokens. It can emit elements from inner streams as they appear. However, with multiple concurrent inner streams, you must specify merge order, maximum active inner streams, prefetch, and error handling.

### Prefix and Short-Circuit

`take(k)`/`limit(k)` only needs the first k elements in defined order. Once k items arrive, the operator can cancel or stop requesting upstream data. `findFirst` stops after the first item; `anyMatch` stops when the predicate holds; `allMatch` stops immediately on the first false item.

If the source ends before k elements arrive, `limit(k)` returns however many existed. Short-circuiting works effectively when upstream supports cancellation/demand; if upstream pre-built large batches or already ran unstoppable side effects, some work may already have occurred.

## 5. Batch, Micro-Batch, and Continuous Streams

Three common processing modes:

| Mode | Processing Unit | Emission Timing | Trade-Off |
| --- | --- | --- | --- |
| **Batch** | Bounded dataset | After part or all of the batch is processed | Good throughput, easy global sort/join; typically higher latency. |
| **Micro-batch** | Small group by time or count | When the small batch closes | Balances overhead and latency; adds batch accumulation delay. |
| **Continuous stream** | Continuously arriving tokens | Emits per token or per state/window | Low latency; must manage state, backpressure, late events, and memory. |

```mermaid
flowchart TD
    I["Input events"] --> B["Batch: wait for bounded set"]
    I --> M["Micro-batch: accumulate by time/count"]
    I --> S["Stream: process token by token"]
    B --> O1["Batch result"]
    M --> O2["Small-batch results"]
    S --> O3["Incremental results"]
```

Batch does not imply every operator must wait for the entire batch: a batch can be partitioned and processed in parallel. Streaming does not imply zero buffering: operators doing state, reordering, windowing, or joins may buffer substantially.

## 6. Windows: Creating Finite Scopes on Unbounded Streams

A stream may never emit EOS. Requiring a global sort, aggregate, or join across the whole stream means a final result might never appear. **Windows** divide the stream into finite scopes by time, item count, or session condition; when a window closes per contract, the operator can finalize that scope's result.

| Window Type | Grouping Rule | Example |
| --- | --- | --- |
| **Tumbling** | Contiguous, non-overlapping windows | Total revenue per minute. |
| **Sliding** | Moving windows that can overlap | Average over the last 5 minutes, updated every minute. |
| **Session** | Groups activity, closes after an inactivity period | Visit session ending after 30 minutes of inactivity. |
| **Count window** | Collects N elements then closes | Average every 100 samples. |

```mermaid
flowchart LR
    S["Unbounded event stream"] --> W["Assign window"]
    W --> B["Buffer per window"]
    T["Window close / trigger"] --> B
    B --> A["Aggregate / sort / join"]
    A --> O["Emit window result"]
```

For example, a 1-minute tumbling window can emit an aggregate for `[10:00, 10:01)` once the runtime deems the window eligible to close. The pipeline does not wait for the entire stream; it waits only for **the current scope** to finish.

### Event Time and Processing Time

- **Event time:** When the event actually occurred, recorded in payload or metadata.
- **Processing time:** When the system processes the event.

These two timestamps can diverge due to network delays, retries, queues, or clock skew. If business windows reflect when events occurred, use event time; if only processing timing matters, processing time may suffice.

### Watermarks and Late Events

Watermarks represent event-time progress used by the runtime to infer that events before a threshold have sufficiently arrived under system policy. Watermarks enable closing windows or emitting results, though they do not guarantee zero late events. Define:

- **Allowed lateness:** How long late events are accepted after initial window finalization.
- **Late-event handling:** Update results, emit side outputs, quarantine, or drop excessively late events.
- **Early firing:** Whether provisional results emit before window closure; consumers must know results may be updated.
- **State retention:** Until when window state is kept before eviction.

Windowed operators can emit early multiple times (early updates), emit once on close, or re-emit on late events. "Early emission" here depends on framework triggers and semantics; it does not mean the result is final.

## 7. Stream Joins: Knowing When Matches Are Complete

Joining two streams can emit early as soon as a matching pair satisfies join conditions. Knowing that **no other matches can ever appear** is a separate issue.

For example, streams `Orders` and `Payments` join on `orderId`. Upon receiving `Order(42)`, the system holds it waiting for a payment. When `Payment(42)` arrives, the join emits the pair immediately. However, knowing an order will never receive a payment requires a timeout or another completion boundary.

### Join Types and State

| Type | When It Can Emit | State Required |
| --- | --- | --- |
| **Keyed inner stream join** | When matching pairs exist on both sides | Unmatched records per key. |
| **Left outer join** | Can emit matches; emitting `no match` requires knowing right side can no longer match | Pending left records and right-side progress/timeout. |
| **Window join** | When pairs match within the same window; finalized on window close per policy | Records from both sides within the window. |
| **Batch hash join** | Usually after required index/hash table is built | One or both input datasets. |

### Unbounded Joins Need Retention Policies

If a key can appear at any point in the future, state waiting for matches could live forever. Bound it using windows, TTL, watermarks, or unmatched-record policies. Evicting state too early drops late matches; keeping it too long causes continuous memory growth.

## 8. Barriers, Latency, and Memory in Pipelines

A **blocking barrier** splits a pipeline into two regions: upstream may process and hold data before the barrier, while downstream cannot yet receive the final result past the barrier. For global sort, the barrier typically holds all input in scope. For count, it may need only a tiny accumulator. Thus, **blocking on emission timing does not always mean buffering all payloads**.

| Operator | First-Result Latency | Typical Memory |
| --- | --- | --- |
| `map` / `filter` | Close to single-token processing time | `O(1)` state for stateless operator, excluding upstream/downstream queues. |
| Running `count` / `sum` | Can emit early snapshots | `O(1)` accumulator. |
| Final global `count` | Finalized only after EOS | `O(1)` accumulator. |
| Global `sort` | After scope closes and sort/merge completes | `O(n)` in-memory or chunks + disk spill. |
| Top-k | Final result after EOS; provisional updates possible | `O(k)` heap. |
| Window aggregate | After trigger or window close | State proportional to keys and data in open windows. |
| Stream join | Emits when match arrives | Unmatched records state by key/window/TTL. |

### Throughput Is Not Latency

A pipeline can achieve high throughput once a barrier starts emitting, yet the first token still waits a long time. For example, a batch sort of 1 million records can process in parallel and emit fast afterward, yet first-result latency still includes receiving the whole batch and sorting. Conversely, `map` can emit its first token very early while overall throughput is limited by a slow mapping function.

When measuring performance, separate:

- **Input-to-first-output latency:** From first input token to first output.
- **Per-item processing time:** Time spent processing each token.
- **Throughput:** Tokens processed/emitted per unit time.
- **Completion latency:** Time until the scope/batch/window finishes.
- **Queueing delay:** Time a token waits before an operator processes it.

### Backpressure and Queues Before Barriers

If upstream emits faster than a barrier accepts, queues before the barrier grow. If the barrier keeps the entire input in RAM, memory grows with batch size. Increasing capacity absorbs bursts only; if the long-term arrival rate exceeds processing rate or the source is unbounded, buffers still overflow.

For example, a producer emits `50,000 records/s` while an operator accepts `30,000 records/s`. Without backpressure or spilling, backlog grows by roughly `20,000 records/s`, reaching `1,200,000 records` after 60 seconds. At 1 KB per record, payload backlog alone is ~1.2 GB (excluding object overhead and queue metadata).

### Ways to Reduce Cost

1. Replace global sort with top-k if the business only needs the k best items.
2. Use windows to bound state scope and wait times.
3. Use external sort or spill-to-disk when sorting large full batches.
4. Use incremental aggregation rather than collecting all records when supported.
5. Bound concurrency, prefetch, and queue capacity.
6. Choose suitable micro-batch sizes to balance overhead and latency.

## 9. Java Example: Same Data, Different Barrier Placement

Java Streams have lazy pipelines: intermediate operations do not traverse data until a terminal operation runs. Still, an intermediate operation like `sorted()` must buffer its entire bounded input before emitting its first output.

```java
import java.util.List;

public class BatchAndStreamOperatorsDemo {
    public static void main(String[] args) {
        List<Integer> input = List.of(8, 3, 9, 1, 5);

        // Map/filter can process element by element as terminal operation iterates.
        List<Integer> streamed = input.stream()
                .filter(value -> value > 2)
                .map(value -> value * 2)
                .toList();
        System.out.println(streamed); // [16, 6, 18, 10]

        // Global sort needs full input before emitting complete sorted order.
        List<Integer> globallySortedPrefix = input.stream()
                .sorted()
                .limit(3)
                .toList();
        System.out.println(globallySortedPrefix); // [1, 3, 5]

        // Limit before sort sorts only the first three input items.
        List<Integer> sortedInputPrefix = input.stream()
                .limit(3)
                .sorted()
                .toList();
        System.out.println(sortedInputPrefix); // [3, 8, 9]
    }
}
```

The example demonstrates how operator position changes **semantics**: `sorted().limit(3)` returns the three smallest values across all input; `limit(3).sorted()` sorts only the first three elements. If the input is an unbounded source, `sorted()` can never complete and downstream receives nothing; `limit(3).sorted()` has a bounded 3-element scope and completes.

### `CompletableFuture`: Explicit Batch Boundaries

If a future returns a full bounded list, `thenApply` can run a sort once the batch finishes loading:

```java
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.CompletableFuture;

record Event(String id, long timestamp) {}

class BatchSort {
    static CompletableFuture<List<Event>> sortBatch(
            CompletableFuture<List<Event>> fetched) {
        return fetched.thenApply(events -> events.stream()
                .sorted(Comparator.comparingLong(Event::timestamp)
                        .thenComparing(Event::id))
                .toList());
    }
}
```

`CompletableFuture<List<Event>>` represents a batch result: the sort stage receives the list only after the source future completes normally. This is not a continuous stream; if the list is huge, the whole batch already sits in RAM before sorting starts. For many records arriving over time, use `Publisher`/`Subscriber` or another streaming abstraction.

## 10. Reactive Streams: Demand-Driven Emission

In Reactive Streams, a `Publisher` emits items to a `Subscriber` according to demand signaled via `Subscription.request(n)`. A subscriber can request the next item only after finishing the previous one, bounding items delivered to the consumer.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: request(1)
    P-->>S: onNext(A)
    Note over S: Process A
    S->>P: request(1)
    P-->>S: onNext(B)
    Note over S: Process B
    S->>P: request(1)
    P-->>S: onNext(C)
```

Java 17 example with `Flow.Subscriber` requesting one item at a time:

```java
import java.util.concurrent.Flow;
import java.util.function.Consumer;

public final class OneAtATimeSubscriber<T> implements Flow.Subscriber<T> {
    private final Consumer<T> processor;
    private Flow.Subscription subscription;

    public OneAtATimeSubscriber(Consumer<T> processor) {
        this.processor = processor;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            processor.accept(item);
            subscription.request(1); // Request next only after finishing.
        } catch (RuntimeException error) {
            subscription.cancel();
            onError(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

This subscriber processes synchronously in `onNext`, so it requests the next element only after current work completes. If `processor` merely submits an async task and returns immediately, demand increases before the task actually completes; in that case, track in-flight tasks and request more only when capacity is free. This demonstrates demand control, not a sort or aggregate operator.

### Demand Does Not Eliminate All Buffering

A Publisher or intermediate operator may prefetch data, maintain internal queues, or run tasks concurrently. `request(1)` at the subscriber does not mean the entire graph holds at most one token. Inspect prefetch, concurrency, buffer settings, and cancellation semantics for your specific library.

## 11. Selecting Operators Based on Data Requirements

| Requirement | Approach | Why |
| --- | --- | --- |
| Transform each record on arrival | `map` | Needs no future data. |
| Keep only matching records | `filter` | Independent decision per token. |
| Emit up to first N items | `limit` / `take` | Short-circuits after N tokens if upstream supports it. |
| Compute final sum of a file | Incremental accumulator + EOS | Needs not store all records, but must know source ended. |
| Get all records in sorted order | Global sort or external sort | Must know scope is closed. |
| Get k best values | Top-k heap | Reads full bounded scope while keeping only k candidates. |
| Per-minute aggregation on unbounded stream | Event-time window + watermark | Each window creates a finalizable scope. |
| Match orders with payments | Keyed stream join + timeout/window | Emits on match; needs unmatched policy and state retention. |

### Questions Before Placing an Operator in a Graph

1. Does the operator need future tokens to decide current output?
2. Can it emit provisional updates, or only final results?
3. What closes the scope: EOS, count, timer, watermark, or timeout?
4. How much state must it keep: one accumulator, k candidates, full batch, or keyed/windowed state?
5. If the source is unbounded or never sends EOS, will the operator still produce output?
6. How do backpressure, cancellation, and errors propagate through the operator?

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing global sort before `limit(k)` expecting only k reads | Sort still needs full scope to order items | Use top-k when only k best candidates are needed. |
| Using `count()` expecting continuous snapshots | Terminal result appears only when source ends | Use running count and emit versioned/timestamped snapshots. |
| Global group-by on unbounded stream without TTL/windows | Per-key state grows indefinitely | Windows, TTL, watermarks, or key caps. |
| Stream join without retention policy | Unmatched records retained forever | Windows/timeouts/TTL and unmatched branch. |
| Assuming all streaming operators are stateless | Ignores internal buffers/state | Evaluate state, prefetch, and concurrency per operator. |
| Treating `request(n)` as an absolute pipeline-wide cap | Operators may prefetch or buffer internally | Verify demand propagation and per-stage limits. |
| Emitting provisional results consumed as final | Updates corrupt downstream assumptions | Mark version/finality and define retraction/update semantics. |
| Ignoring late events past watermark | Window results miss data | Allowed lateness, side output, or correction policy. |

## 13. Design and Testing Workflow

When designing a batch/stream pipeline, follow this sequence:

1. **Identify the source:** Bounded or unbounded; does EOS exist; is event time reliable?
2. **Document output contract:** Per-token output, provisional snapshots, or final results?
3. **Classify operators:** Stateless streaming, stateful incremental, short-circuit, full-scope blocking, or windowed.
4. **Define boundaries:** Batch size, window, watermark, timeout, or EOS.
5. **Estimate state and buffers:** Record counts, key counts, payload size, concurrency, and prefetch.
6. **Choose backpressure/cancellation:** Can upstream slow down; can running tasks be cancelled?
7. **Measure both first-result latency and completion latency:** Do not measure throughput alone.

### Key Test Cases

- Slow token-by-token source: verify `map/filter` emit early.
- Bounded source: verify sort/count finalize results only after EOS.
- Unbounded source: verify global blocking operators are not placed without windows/boundaries.
- `limit(k)` satisfied: verify cancellation or stopped upstream demand.
- Window with late events: verify allowed lateness and corrections.
- Join missing one side: verify timeout, unmatched output, and state cleanup.
- Slow consumer: measure buffer occupancy, queueing delay, and backpressure.
- Pipeline cancellation: verify buffers/state release and no lingering unnecessary work.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| `operator_first_output_seconds{operator}` | Time from first input to first output. |
| `operator_completion_seconds{operator}` | Time to finalize scope/batch/window. |
| `operator_buffer_records{operator}` | Number of buffered records. |
| `operator_state_keys{operator}` | Number of keys holding state. |
| `operator_late_events_total{operator}` | Number of late events. |
| `operator_dropped_total{operator,reason}` | Dropped records by reason. |
| `operator_backpressure_seconds{operator}` | Time slowed by downstream demand/capacity. |

Do not use high-cardinality labels like `eventId`, `userId`, or data keys on metrics. Use operator names and bounded reason categories; detailed investigation data belongs in access-controlled logs/traces.

## 14. Self-Check Exercises

**Q1.** Why can `map(x -> x * 2)` emit output before EOS, whereas global `sorted()` typically cannot emit its first item before EOS?

**Answer:** `map` needs only the current token to compute its output. `sorted()` must know no remaining token can precede the next output; while the source is open, a smaller token could still arrive later.

**Q2.** Does `count()` need to retain all inputs to compute its final result? What must it wait for?

**Answer:** It does not need all records; it can maintain a `count` accumulator. However, the final result is finalized only upon receiving EOS or an equivalent scope-closing signal.

**Q3.** Given input `[8, 3, 9, 1, 5]`, compare `sorted().limit(3)` and `limit(3).sorted()`.

**Answer:** `sorted().limit(3)` returns `[1, 3, 5]`, the three smallest values in the whole input. `limit(3).sorted()` returns `[3, 8, 9]`, sorting the first three elements.

**Q4.** An unbounded stream needs per-minute sums. Why are windows better suited than global aggregation?

**Answer:** Final global aggregation lacks EOS and thus cannot finalize. Windows split the stream into finite scopes; each minute can finalize per event time/watermark and emit its own result.

**Q5.** A stream join on `orderId` holds orders lacking payments. What happens without a timeout, window, or TTL?

**Answer:** State for unmatched orders persists indefinitely, causing continuous memory growth. A retention policy and expiration handling for unmatched records are required.

**Q6.** A subscriber processes asynchronously in `onNext` but calls `request(1)` immediately upon submitting the task. Does demand accurately reflect active tasks?

**Answer:** No. Tasks may remain unfinished while the subscriber keeps requesting more; track in-flight count and increase demand only when capacity frees up.

**Q7.** An operator emits a running minimum whenever a smaller value appears. Can every emission be treated as the final minimum of the whole stream?

**Answer:** No. Those are provisional updates over the current prefix. A smaller value may arrive later; the final minimum can be locked in only when the scope closes.

## Key Takeaways

- **Early-emitting operators** like `map`, `filter`, and `flatMap` process token by token; this does not guarantee low latency if processing functions or upstream are slow.
- **Full-scope blocking operators** like global `sort` require EOS/window close before emitting complete order; `count` and aggregates can use small state yet finalize only when the scope closes.
- **Terminal and blocking are distinct concepts.** Java Streams have short-circuiting terminal operations; `sorted()` is intermediate yet stateful and buffering.
- **Top-k** reduces state from `O(n)` to `O(k)` when only k candidates are needed, though it still reads the full bounded scope to ensure the final result.
- **Windows and watermarks** establish boundaries on unbounded streams; late events and allowed lateness require explicit policies.
- **Streaming does not imply zero buffering.** Joins, grouping, reordering, prefetching, and windows all retain state.
- **Backpressure and cancellation** govern in-flight data volume; measure first-result latency, completion latency, throughput, and queueing delay separately.
- `CompletableFuture<List<T>>` typically represents a single-completion batch; Reactive Streams represent demand-driven multi-item streams where operators may still buffer or prefetch.

When placing an operator in a graph, ask **how much data it needs to decide output, what closes its scope, and where it keeps state**. Answering these three questions guides the choice among batch, streaming, micro-batch, and windowed processing, while letting you predict latency and memory cost before implementation.
