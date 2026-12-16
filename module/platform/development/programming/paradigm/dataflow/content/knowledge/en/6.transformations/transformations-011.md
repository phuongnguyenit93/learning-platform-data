# Sorting, Limiting, and End-of-Stream-Dependent Operations

In **dataflow** programming, transformations receive data from upstream, process it, and forward results downstream. Some transformations can process each element as soon as it arrives; others must hold data back until they have enough information to emit results. **Sorting**, **limiting element counts**, and aggregations exemplify this distinction.

Global sorting requires knowing whether any remaining elements might precede the element under consideration. Thus, on a finite source, a `sort` node normally must wait for the **end-of-input signal** before emitting the complete ordered sequence. `limit(k)` can stop early once `k` elements have been received, yet if placed after a `sort` node that must read the entire source, it does not allow `sort` to skip the remaining data. On unbounded streams, global sorting cannot finish without partitioning data into windows or imposing an explicit bound.

This lesson belongs to the **Transformations** chapter of the `DATAFLOW_PROGRAMMING` module, focusing on the semantics and operational consequences of `sort`, `limit`, `top-k`, and end-of-stream-dependent operations. Examples use Java Stream, `CompletableFuture`, and Reactive Streams to connect graph concepts with implementation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why global sorting is typically a stateful transformation requiring the source's end signal.
2. Distinguish `limit(k)` before vs. after `sorted()`, as well as the meaning of `top-k`.
3. Choose comparators that are stable, deterministic, and appropriate for the data types.
4. Identify which operations can emit element-by-element vs. which must wait for end-of-stream.
5. Design sorting strategies for finite data, distributed data, and windowed streaming data.
6. Estimate memory cost, latency, shuffle, backpressure, and cancellation control when using `sort`/`limit`.

## 1. Why Does Sorting Need More Than One Element?

Suppose a source emits values in arrival order:

```text
Source: [8, 3, 9, 1, 5]
```

If ascending output is required, the result must be:

```text
Sort:  [1, 3, 5, 8, 9]
```

Right after receiving `8`, the sort node cannot safely emit `8`: `1` may arrive later and must come first. Even after receiving `8, 3, 9, 1`, the node cannot know whether `5` is the last element or if a smaller value has yet to arrive.

With finite input, the runtime typically executes as follows:

```mermaid
flowchart LR
    S["Finite source"] -->|"items arrive over time"| B["Sort: hold items in buffer"]
    S -.->|"end-of-stream"| B
    B -->|"once input is known complete"| O["Emit items in order"]
    O --> L["Limit / Sink"]
```

Sort is a **stateful operation**: it must retain state—typically the set of received elements—to compare and order them. It usually creates a **barrier** in the pipeline: downstream transformations cannot receive sorted elements until sort has sufficient data.

### Sorting Does Not Mean Sequential Processing

A sorting algorithm may use multiple threads, split data into chunks and merge, or use external-memory sorting. Yet even when executed in parallel, global sorting still needs enough information to establish final order. **Parallelization reduces computation time; it does not eliminate dependency on unarrived data.**

### When Can Outputs Be Emitted Early?

Certain cases do not require waiting for the entire source:

- Data is already committed in order from upstream and the contract guarantees no late element precedes already-emitted ones.
- Only **top-k** is needed using a structure holding the `k` best candidates; the full finite source must still be scanned to ensure no better candidate remains, without storing every element.
- Sorting within a **finite window** with a watermark/window-close signal confirming no earlier valid events remain under the lateness policy.
- Only the next element in a source-guaranteed order is needed, rather than global sorting.

These cases reduce how much data must be held or narrow the scope of guaranteed order. They do not remove the need for **a clear contract regarding data that may still arrive**.

## 2. Comparators and Ordering Contracts

Sorting must know how to compare two elements. A comparator must define a consistent order so the algorithm can sort and other nodes can interpret results identically.

Given two elements `a` and `b`, a comparator returns:

- A negative number if `a` precedes `b`.
- `0` if they are equivalent by the comparison key.
- A positive number if `a` follows `b`.

A valid comparator must uphold the ordering properties required by the API, particularly transitivity. Never write comparators relying on values mutating during sorting, system clocks, or external state; results can become inconsistent across comparisons.

### Example: Sorting Orders by Timestamp and ID

Consider these records:

```text
OrderEvent(orderId="ORD-12", occurredAt="10:05:00Z", amount=90000)
OrderEvent(orderId="ORD-10", occurredAt="10:03:00Z", amount=50000)
OrderEvent(orderId="ORD-11", occurredAt="10:05:00Z", amount=70000)
```

Comparing only `occurredAt` makes `ORD-12` and `ORD-11` tie. For reproducible ordering, add `orderId` as a secondary key:

\[
order = (occurredAt, orderId)
\]

| Case | Rule to Specify |
| --- | --- |
| Equal timestamps | Add a secondary key, e.g., `orderId` or `eventId`. |
| Sort field may be `null` | Choose `nullsFirst` or `nullsLast`, or reject on input. |
| Vietnamese / multilingual strings | Specify collation/locale when linguistic ordering matters. |
| Money and measurements | Compare with exact numeric types and uniform units, not strings. |
| Multiple elements share key | Specify whether to preserve input order or add a unique tie-breaker. |

### Stable Sort and Deterministic Order

**Stable sort** preserves the relative order of elements with equal comparison keys. This is helpful when input order carries meaning. However, stable sort alone cannot produce deterministic global order if upstream emitted data in nondeterministic order or parallel processing changed arrival order.

In Java Stream, `sorted()` on a stream with encounter order must keep equal elements stable; for streams without encounter order, no matching stability guarantee holds. When identical results across distributed runs are needed, add a unique tie-breaker instead of relying on incidental arrival order.

## 3. `limit(k)`: Capping Output Element Count

`limit(k)` keeps at most the first `k` elements according to the stream's encounter order and discards the rest. This can **short-circuit**: once `k` elements have been received, it needs no further upstream elements if preceding operators support stopping on demand.

Example:

```text
Input:        [8, 3, 9, 1, 5]
limit(3):     [8, 3, 9]
```

### Position of `limit` Changes the Result

```mermaid
flowchart TD
    S["Source: 8, 3, 9, 1, 5"] --> A["Sort ascending"]
    A --> B["Limit 3"]
    B --> C["Result: 1, 3, 5"]
    S --> D["Limit 3"]
    D --> E["Sort ascending"]
    E --> F["Result: 3, 8, 9"]
```

| Expression | Meaning | Result |
| --- | --- | --- |
| `sort(input).limit(3)` | Three smallest elements across the entire input | `[1, 3, 5]` |
| `limit(3).sort()` | Sort the first three arriving elements | `[3, 8, 9]` |

This is a difference in **semantics**, not merely performance optimization. Moving `limit` before `sort` saves memory and time, yet is valid only when business logic asks to "sort the first three input elements", not "find the three smallest elements in the dataset".

### Offset Pagination and Cursor Pagination

A common pagination pattern skips `offset` elements and takes `pageSize` elements. This becomes costly at large offsets, and if data changes between queries, records may duplicate or be skipped.

For large or continuously changing datasets, **cursor/keyset pagination** is usually more stable: use the last sort key of the previous page as the anchor for the next page. For example, sorting by `(occurredAt, orderId)`, the next page queries only tuples greater than the previous page's last tuple. Ensure comparator and cursor keys match identically, and define snapshot/freshness semantics.

## 4. Top-k: Selecting the Best `k` Elements Without Full Sorting

If only the `k` smallest/largest elements are needed, use a top-k algorithm instead of full sorting.

Suppose we need the 10 largest transactions out of 10 million records. Full sorting sorts all records; top-k can maintain a heap of at most 10 elements:

```text
for each item x:
    if heap.size < k:
        heap.add(x)
    else if x better than heap.worst:
        heap.replaceWorst(x)

sort(heap)  // Sort only the final k candidates.
```

With an appropriately chosen min-heap or max-heap, typical costs are:

| Approach | Typical Time | Extra Memory |
| --- | --- | --- |
| Full sort of `n` elements | `O(n log n)` | `O(n)` if retaining full dataset |
| Top-k using a heap | `O(n log k + k log k)` | `O(k)` |

These estimates assume one pass and constant-time comparisons. If `k` approaches `n`, gains shrink. If the source is unbounded, top-k can maintain a running candidate list yet **cannot know it is the final top-k** while better elements may still arrive; a deadline, window, or snapshot boundary is needed.

### Distributed Top-k

Across `P` partitions, compute local top-k per partition, merge at most `P × k` candidates, and select the global top-k. This is exact under the same comparator: any element outside its own partition's top-k already has at least `k` better elements in that partition, so it cannot belong to the global top-k.

```mermaid
flowchart TD
    S["Dataset"] --> P1["Partition 1: local top-k"]
    S --> P2["Partition 2: local top-k"]
    S --> P3["Partition P: local top-k"]
    P1 --> M["Merge at most P × k candidates"]
    P2 --> M
    P3 --> M
    M --> G["Select global top-k"]
```

Local top-k does not replace full sorting when **all elements in sorted order** are required. It is the right optimization for "the `k` best elements", not for "every element sorted".

## 5. Operations Dependent on End-of-Stream

In dataflow, **end-of-stream (EOS)** is a control signal indicating the source has finished and no more data tokens will arrive on that stream. EOS is not an ordinary data value, and `null` should not be used as an end marker when `null` could be valid data.

A finite source signals EOS when reaching end-of-file, closing a cursor, or exhausting a list. In Reactive Streams, `onComplete()` signals normal completion; `onError(error)` signals failure termination. Those two terminal signals carry different semantics.

### Classifying by Ability to Emit Before EOS

| Operation | Can Process Element-by-Element as Data Arrives? | When Is the Final Result Ready? |
| --- | --- | --- |
| `map`, `filter` | Yes | Each input yields an output decision; stream completes when source ends. |
| `flatMap` | Yes, depending on inner flows | Emits 0..n elements per input; completes when source and inner flows complete. |
| `limit(k)` | Yes | Can complete early once `k` elements arrive; returns fewer than `k` if source ends sooner. |
| `findFirst`, `anyMatch` | Can short-circuit | Once a qualifying match is found or source exhaustion is known. |
| `count`, `toList` | Can accumulate incrementally | Normally needs EOS to finalize total count or full element list. |
| `reduce` | Can update accumulator incrementally | Final result requires EOS, unless a separate stopping condition exists. |
| `min`, `max` | Can track current best candidate | Needs EOS to guarantee no better element remains. |
| Global `sorted` | Usually must collect/buffer all input | Needs EOS to emit complete sorted order. |
| Global `groupBy` / grouping | Can build groups incrementally | Finalizing full groups requires knowing no more elements remain; unbounded streams need windows/TTL or another policy. |

Some terminal operations may be optimized by runtimes knowing source size without iterating every item. The table describes **usual full-result semantics**, not a guarantee every implementation executes identical steps.

### Normal Completion, Error Termination, and Cancellation

- **Normal EOS:** source has emitted all data; `sort` can finalize order and emit results.
- **Error:** source did not finish normally. Pipelines need policies for failing, retrying, recovering, or emitting partial results; errors must never be treated as successful EOS.
- **Cancellation:** consumer no longer needs results. Runtime can stop requesting further data, though already-running tasks or completed side effects do not roll back automatically.

For global sort, if the consumer cancels before EOS, most buffering/sorting work may go unused. Runtimes should propagate cancellation upstream where possible and release memory/temporary files.

## 6. Unbounded Streams and Windowed Sorting

A sensor stream may continue indefinitely:

```text
sensor-1: 21.4, 21.6, 21.5, 21.7, ... (no expected EOS)
```

If a `sort` node waits for the entire source, it will **never emit a complete result**. The standard approach is bounding sort scope:

- **Tumbling window:** divides time into disjoint windows, e.g., every minute.
- **Sliding window:** sliding intervals, e.g., last 5 minutes updated every 1 minute.
- **Session window:** groups events around inactivity gaps for an entity.

Each window yields a finite dataset or closing rule. When a window closes, events inside can be sorted by `eventTime`.

### Watermarks and Late Data

In event-time processing, a watermark is a system-semantic estimate/assertion of event-time progress: the system assumes events before a timestamp threshold have arrived per its lateness policy. Watermarks let windows close and emit results, yet **do not mean late events can never arrive**. Systems must define allowed lateness, result revisions, side outputs, or dropping overly late data.

```mermaid
flowchart LR
    E["Continuous events"] --> W["Assign window by eventTime"]
    W --> B["Buffer events in window"]
    WM["Watermark passes window end"] --> B
    B --> S["Sort within window"]
    S --> O["Emit window results"]
    B --> L["Late-event policy"]
```

Never apply global sort to an unbounded source when the real goal is sorting within each window. Clarify **event time**, **processing time**, **allowed lateness**, and **late-event handling** before implementing.

## 7. Sorting in Distributed Systems

Global sorting across multiple partitions typically requires network data exchange. A common workflow is:

1. Read data from source partitions.
2. Sort locally to reduce merge cost.
3. Redistribute data (*shuffle*) by range or key so target partitions receive ordered value ranges.
4. Sort/merge at target partitions and ensure cross-partition ordering.
5. Concatenate results or read partitions in established range order.

| Method | Characteristics | Suitable When |
| --- | --- | --- |
| **Range partitioning** | Splits key space into ordered intervals | Global output ordered by key is needed. |
| **Local sort + k-way merge** | Each partition produces sorted runs; coordinator/merge layer merges runs | Runs can be read sequentially and global order is needed. |
| **Local top-k + global merge** | Each partition keeps only `k` best candidates | Only the `k` best elements are needed, not the whole output. |

### Costs to Account For

- **Network shuffle:** moving data across machines; often the dominant cost.
- **Data skew:** one key range holds far more data than others, making some partitions bottlenecks.
- **Spill to disk:** when data exceeds RAM, runtimes write temporary sorted runs to disk and merge; requires disk capacity and proper cleanup.
- **Global ordering:** sorting each partition locally does not make the combined output globally sorted.
- **Tie-breaking:** if the comparator uses a non-unique field, cross-partition ordering can vary; add secondary keys for deterministic order.

### Distributed `limit(k)` Is Not Just Limiting Each Partition

With `P` partitions, taking the first `k` elements per partition still leaves up to `P × k` elements. To get the **global first `k` elements**, a coordinator must merge candidates under the same comparator. With global sort, either distribute/merge to establish global order and take prefix `k`, or use local top-k + merge when only top-k is needed.

For `offset + limit` queries, when offset is large, each partition may have to retain more than `k` candidates; exact allocation depends on the query planner. Never take independent `limit(k)` per partition and concatenate arbitrarily.

## 8. Java Examples: `sort`, `limit`, and Terminal Operations

### Java Stream on Finite Collections

Example using Java 17 and in-memory data:

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

public class SortLimitDemo {
    record Event(String id, Instant occurredAt, long amountVnd) {}

    public static void main(String[] args) {
        List<Event> events = List.of(
                new Event("EV-3", Instant.parse("2026-12-06T10:05:00Z"), 90_000),
                new Event("EV-1", Instant.parse("2026-12-06T10:03:00Z"), 50_000),
                new Event("EV-2", Instant.parse("2026-12-06T10:05:00Z"), 70_000),
                new Event("EV-4", Instant.parse("2026-12-06T10:02:00Z"), 40_000));

        Comparator<Event> order = Comparator
                .comparing(Event::occurredAt)
                .thenComparing(Event::id);

        List<Event> earliestThree = events.stream()
                .sorted(order)
                .limit(3)
                .toList();

        earliestThree.forEach(System.out::println);
    }
}
```

`sorted(order)` defines order by timestamp then event ID; `limit(3)` takes the first three elements of **the entire sorted list**; `toList()` collects an unmodifiable list per API contract. Because `events` is finite, the source has a deterministic end.

`sorted()` is a **stateful intermediate operation**. Even though Java Stream evaluates pipelines lazily, once a terminal operation triggers execution, sort normally collects sufficient input data before emitting the first sorted element. Hence `sorted().limit(3)` still reads the entire source; `limit(3).sorted()` reads only the first three elements, but has different semantics.

### `CompletableFuture`: Wait for Source Completion Then Sort

If an async task loads a finite list, sorting can happen once the future finishes:

```java
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.CompletableFuture;

record Product(String id, long priceVnd) {}

CompletableFuture<List<Product>> fetched = fetchProducts();

CompletableFuture<List<Product>> cheapestFive = fetched.thenApply(products ->
        products.stream()
                .sorted(Comparator.comparingLong(Product::priceVnd)
                        .thenComparing(Product::id))
                .limit(5)
                .toList());
```

`fetchProducts()` is a placeholder returning `CompletableFuture<List<Product>>`. The `thenApply` stage receives the list only after the source future finishes normally, and Stream sorts afterward. `CompletableFuture` represents **one list result**, not an unbounded stream of products. If the list is huge, materializing everything in RAM before sorting may be unsuitable; use a streaming API or top-k/external-memory algorithms.

### Top-k Using a Heap When Only `k` Elements Are Needed

The example below keeps at most `k` cheapest products using a `PriorityQueue` ordered with the most expensive item at the head for easy eviction:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKDemo {
    record Product(String id, long priceVnd) {}

    static List<Product> cheapest(List<Product> input, int k) {
        if (k < 0) throw new IllegalArgumentException("k must be >= 0");
        if (k == 0) return List.of();

        Comparator<Product> bestFirst = Comparator
                .comparingLong(Product::priceVnd)
                .thenComparing(Product::id);
        PriorityQueue<Product> heap = new PriorityQueue<>(bestFirst.reversed());

        for (Product product : input) {
            if (heap.size() < k) {
                heap.add(product);
            } else if (bestFirst.compare(product, heap.peek()) < 0) {
                heap.poll();
                heap.add(product);
            }
        }

        List<Product> result = new ArrayList<>(heap);
        result.sort(bestFirst);
        return List.copyOf(result);
    }
}
```

The algorithm still scans **every element of the finite source** to ensure no cheaper product exists, yet keeps at most `k` candidates in the heap. When `input` is already a large in-RAM list, this example does not eliminate the initial materialization cost; for streaming sources, the same principle applies element by element during ingestion.

### Reactive Streams and Limits of Sorting

A subscriber may call `request(n)` to receive at most `n` items on demand. However, a **global sort** operator must inspect every item in the sort scope before emitting the first item. Thus, a subscriber requesting `request(1)` does not cause global sort to read only one upstream item; the operator may have to keep buffering until EOS or a window boundary.

For unbounded streams, replace global sort with a finite scope: windowed sorting, periodic top-k, or an approximate structure if business rules allow. Check your specific library for prefetch, buffering, spilling, cancellation, and demand propagation; `request(n)` alone does not guarantee bounded memory across the entire pipeline.

## 9. Operational Costs and Risk Mitigation

### Memory and External Sort

Sorting all `n` elements generally requires holding data or at least sort keys/records in memory. If RAM is insufficient, use **external merge sort**:

1. Read a chunk that fits in memory.
2. Sort the chunk and write a sorted run to disk.
3. Repeat until EOS.
4. K-way merge the runs, holding only one head element per run in a heap.

This reduces RAM usage at the cost of disk I/O, latency, and temporary storage. Clean up temp files on failure/cancellation and protect access permissions on spilled files.

### Backpressure and Buffers

Suppose a source emits `50,000 items/s`, while a sort node sustainably ingests and prepares only `30,000 items/s`. Unthrottled, the `20,000 items/s` gap grows buffers by about **1,200,000 items in 60 seconds**. When sort must wait for EOS, unbounded buffering can exhaust memory before any output is emitted.

Options include:

- Bounding input size or sort time scope.
- Using windows and watermarks to close datasets by event time.
- Using top-k if only the best items are required.
- Using external sort/spill when full sorting of large datasets is mandatory.
- Propagating backpressure or throttling the source when supported by the runtime.
- Rejecting or quarantining oversized batches instead of silently exhausting RAM.

**Placing `limit(k)` after `sort` does not bound memory for `sort`.** If `sort` must read all inputs, it still processes the full scope before knowing the first `k` items. When the real requirement is top-k, use an appropriate algorithm rather than hoping `limit`'s position saves resources.

### Timeouts, Cancellation, and Errors

Sorting can drag on due to non-terminating sources, slow partitions, or huge data volumes. Designs should define batch/window timeouts, failing-partition policies, whether partial results or full failure apply, and cancellation mechanics. If part of the data is missing yet the pipeline emits "fully sorted results", consumers can draw wrong conclusions.

## 10. Choosing the Right Transformation for Requirements

| Business Requirement | Appropriate Transformation | Notes |
| --- | --- | --- |
| Retrieve all records ordered by ascending time | Full sort | Needs finite scope/EOS or windowed sort. |
| Retrieve 20 lowest prices | Top-k | Reads entire scope but stores only 20 candidates via heap. |
| Retrieve first 20 arriving events | `limit(20)` | No sort needed; arrival order must be the desired business order. |
| Sort first 20 input events then return | `limit(20).sorted(...)` | Differs from 20 globally smallest events. |
| Sort events within each minute | Window + sort | Needs event time, watermarks, and late-event policy. |
| Fetch next item from an already-ordered source | Pull/iterator or ordered stream | No global sort needed if source contract guarantees order. |
| Count all records | `count`/aggregate | Final total usually known only after EOS; can maintain live counter if final total is not required. |

Before adding `sort` to a graph, ask **whether ordering is genuinely needed**, **what the sort scope is**, **whether early stopping is possible**, and **whether consumers need all data or only top-k**. These questions often prevent an unnecessary, expensive barrier.

## 11. Self-Check Exercises

**Question 1.** Given `[8, 3, 9, 1, 5]`, how do the outputs of `sorted().limit(3)` and `limit(3).sorted()` differ?

**Answer:** `sorted().limit(3)` yields `[1, 3, 5]`, the three smallest elements overall. `limit(3).sorted()` yields `[3, 8, 9]`, sorting the first three arriving elements.

**Question 2.** Why can `sorted().limit(5)` on a large finite source still have to read the entire source?

**Answer:** Global sort cannot know whether the first five elements are finalized until it knows no later element can precede them. `limit` comes after sort, so it cannot remove that dependency.

**Question 3.** A consumer calls `request(1)` on a pipeline with global sort. Can we conclude upstream only needs to emit one item and sort emits immediately?

**Answer:** **No.** Sort needs the entire dataset scope or closed window before emitting its first item. Downstream demand of one item does not remove sort's buffering requirement.

**Question 4.** An event stream never terminates. Events must be sorted by occurrence time. Can a single global sort wait for completion?

**Answer:** A complete global sort result cannot be produced without an end boundary. Define windows, watermarks/lateness, or another finite scope.

**Question 5.** There are 8 partitions and only the 10 globally smallest values are needed. Is keeping local top-10 per partition and merging sufficient?

**Answer:** Yes, provided every partition applies the same comparator over a consistent snapshot/scope. Every global top-10 item must lie in its own partition's top-10; then merge at most 80 candidates to pick the final 10.

**Question 6.** A comparator compares only `occurredAt`; multiple events share timestamps. If identical output order across distributed runs is required, what must be added?

**Answer:** Add a stable, sufficiently unique secondary key such as `eventId` or `(partitionId, sequenceNumber)` to enforce deterministic ordering.

## Key Takeaways

- **Global sorting is stateful and normally requires EOS** to finalize order; it can act as a pipeline barrier.
- **`limit(k)` depends on position:** after sort it takes the first `k` of global order; before sort it takes the first `k` arriving inputs.
- **Top-k** fits when only the `k` best elements are needed: it can scan the whole source while holding only `O(k)` candidates in a heap.
- **EOS is a control signal**, distinct from data values; normal completion, errors, and cancellation need explicit policies.
- **Unbounded sources require finite scopes** such as windows or timed top-k; watermarks must be paired with late-data policies.
- **Distributed sorting needs global ordering**, not arbitrary concatenation of locally sorted partitions; global limit also requires coordination.
- **Backpressure and buffer bounds** must be designed into the runtime; `limit` after sort does not make sort read less data.

When placing `sort` or `limit` in a dataflow graph, specify **what ordering is promised, what scope data belongs to, where completion signals originate, and how many elements consumers actually need**. Those decisions govern both correctness and operational cost.
