# Reducing Intermediate Data Passes and Unnecessary Copying

When processing large datasets, cost does not lie solely in filtering, transforming, joining, or aggregating operations. Every time you build an intermediate list, copy an array, convert objects, or re-serialize data, you can increase memory allocations, garbage collector (GC) pressure, memory bandwidth usage, and latency. In multi-step pipelines, these costs compound—especially when data crosses processes or runs continuously.

This lesson belongs to the **Performance** chapter of the **DATA_PROCESSING** module. We use Java Collections and the Stream API to learn how to reduce intermediate data passes while distinguishing the specific needs of **batch, streaming, and distributed processing**: bounded state, time windows, backpressure, error handling, and result verification. The goal is to eliminate unnecessary work **while preserving exact pipeline semantics**.

## 1. What are intermediate data and copying?

Suppose a pipeline reads orders, discards malformed records, converts amounts for billing, joins with a product catalog, and aggregates revenue by region.

```mermaid
flowchart LR
    A[Input orders] --> B[Normalize and filter]
    B --> C[Join catalog]
    C --> D[Group and aggregate]
    D --> E[Results]
```

A straightforward version might store the entire result after **every step**:

```text
input List<Order>
  -> validOrders List<Order>
  -> normalizedOrders List<NormalizedOrder>
  -> joinedOrders List<JoinedOrder>
  -> grouped Map<Region, List<JoinedOrder>>
  -> summary List<RegionRevenue>
```

If these collections remain referenced together, peak memory can vastly exceed the final result size. Even if they turn into garbage one by one, the allocator and GC still pay to allocate and reclaim those objects.

| Concept | Nature | Example |
|---|---|---|
| **Single pass** | Scanning elements of a source once | `for` over a `List`, one terminal operation consuming a `Stream` |
| **Materialization** | Storing intermediate elements into an in-memory or on-disk structure | `stream().filter(...).toList()` |
| **Temporary object allocation** | Creating objects during traversal without necessarily storing all of them | `map(x -> new Row(...))` |
| **Shallow copy** | Creating a new collection/array usually reusing references to existing objects | `new ArrayList<>(orders)` |
| **Deep copy** | Creating new inner data objects | Cloning each record into a separate object |
| **Serialization/deserialization** | Converting representations between objects and bytes/strings | JSON → object → JSON repeatedly |
| **Required state** | Data that must be retained to compute the operation accurately | Hash tables for joins, aggregation maps, streaming windows |

**Note on the Stream API:** intermediate operations like `filter`, `map`, and `flatMap` are typically **lazy**. Writing `orders.stream().filter(...).map(...)` does not automatically create two lists. Once a terminal operation runs, steps typically execute in a fused per-element pipeline. Redundant lists arise when terminal operations like `toList()` or `collect(...)` materialize intermediate sets only to open a new stream immediately afterward.

Not every Stream operation uses constant memory. `sorted`, `distinct`, some grouping collectors, and stateful operations must buffer data. `map` can allocate a new object per element even without creating a collection; the JVM can sometimes eliminate certain allocations via escape analysis, though you must measure to confirm.

## 2. Why can a small copy become a big problem?

We can estimate peak memory using a mental formula:

```text
memory_peak ≈
    retained input data
  + live intermediate collections
  + join/aggregate indexes and state
  + read, write, and transport buffers
  + temporary objects, metadata, and JVM overhead
```

For instance, an array holding one million references consumes roughly **4 MB** with 4-byte compressed references or **8 MB** with 8-byte references, excluding array headers, spare capacity, and the referenced objects themselves. Creating multiple intermediate `ArrayList`s multiplies held references; constructing one million new DTOs in `map` adds per-object and GC costs. Exact footprints depend on object layout, JVM, and compressed-oops settings.

Beyond footprint, three often-overlooked costs exist:

- **Memory bandwidth:** extra passes and copies read/write additional cache lines; CPUs may stall waiting for memory.
- **GC and latency:** short-lived allocations are generally cheap on the JVM, yet at high throughput they still raise collection frequency and tail latency.
- **Backpressure:** if every stage holds an unbounded queue or list, a slow downstream stage piles up data in RAM, inflating latency and risking `OutOfMemoryError`.

Even so, **fewer allocations do not guarantee faster execution**. A poorly optimized manual loop can be slower than a JVM-optimized Stream; an intentional index map turns a quadratic join into near-linear time. Final choices must rely on measurements with realistic inputs.

## 3. Eliminating intermediate lists between filter, map, and aggregate

### 3.1. Readable approach with multiple materializations

The example below keeps valid orders, maps them to a DTO with only region and amount, then sums by region.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Order(String id, String region, long amountCents, boolean valid) {}
record RegionAmount(String region, long amountCents) {}

class MultipleLists {
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        List<Order> valid = orders.stream()
                .filter(o -> o != null && o.valid()
                        && o.region() != null && o.amountCents() >= 0)
                .toList();

        List<RegionAmount> mapped = valid.stream()
                .map(o -> new RegionAmount(o.region(), o.amountCents()))
                .toList();

        return mapped.stream().collect(Collectors.groupingBy(
                RegionAmount::region,
                Collectors.summingLong(RegionAmount::amountCents)));
    }
}
```

Here `valid` and `mapped` are two materialized collections, and new `RegionAmount` objects are allocated. `Stream.toList()` returns an unmodifiable list. When only aggregation is needed, creating both intermediate lists serves no purpose in the final output.

### 3.2. Fusing operations in a single Stream

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class FusedStream {
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        return orders.stream()
                .filter(o -> o != null && o.valid()
                        && o.region() != null && o.amountCents() >= 0)
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.summingLong(Order::amountCents)));
    }
}
```

This stream allocates neither intermediate `List<Order>` nor `List<RegionAmount>`. Grouping still requires a `Map` to hold regional totals; that is **necessary state** for the problem.

The data path now runs as:

```text
Order -> predicate -> update accumulator by region
Order -> predicate -> update accumulator by region
...
Map<region, total>
```

If key normalization is needed, apply it in the `groupingBy` classifier rather than building an intermediate DTO. Still, extract normalization into a **pure helper function** for testability and to avoid duplicating logic.

### 3.3. Accumulating directly in a single loop

When profiling reveals collector overhead or when stricter overflow checks are required, a loop can be used:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

class SinglePassAggregate {
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        Map<String, Long> totals = new HashMap<>();

        for (Order order : orders) {
            if (order == null || !order.valid()
                    || order.region() == null || order.amountCents() < 0) {
                continue;
            }
            totals.merge(order.region(), order.amountCents(), Math::addExact);
        }
        return totals;
    }
}
```

This is also a single pass retaining only the result `Map`. `Math.addExact` throws `ArithmeticException` if a sum overflows `long`; that is an intentional difference from standard `long` addition (which silently wraps on overflow). If inputs can exceed `long`, pick a type or arithmetic strategy meeting requirements, such as `BigDecimal` or wider integer types.

The loop still incurs boxing/unboxing since `Map<String, Long>` holds `Long` objects. Only switch to primitive-holding structures or specialized accumulators if profiling confirms boxing is a real hotspot. Never assume every `for` loop beats `Stream`.

**Fair-comparison prerequisites:** input datasets must match; null checks, negative values, empty keys, overflow behavior, and output ordering must agree. `HashMap` does not guarantee iteration order; if output requires ordering, sort at the publication boundary or use an appropriate structure.

## 4. Avoiding repeated conversions across representations

A common resource drain looks like:

```text
CSV text -> Map<String, String> -> JSON string
         -> JSON object -> Domain DTO -> JSON string -> Database
```

Each transition can allocate new maps, strings, byte arrays, or objects. Design data representations around where boundaries genuinely require format changes:

1. **Parse once** from the source into a structure suited for computation.
2. **Normalize, filter, and compute** on that structure wherever possible.
3. **Serialize once** at the target boundary requiring another format (file, HTTP, broker, or database).

For example, if you only need total revenue per region, parse each line into `region` and `amountCents` and accumulate directly into a map rather than instantiating a full DTO holding every unused field.

Still, keeping a strongly typed DTO can remain preferable when data undergoes complex transformations, schema validation, or reuse across components. Purposeful conversion reduction differs from avoiding all abstractions. Prioritize verifiability and measure actual costs.

### Avoid building strings just for logging

```java
// Burns CPU and memory even when DEBUG is disabled:
logger.debug("processed=" + largeObject.toString());

// Parameterized logging defers formatting when DEBUG is off:
logger.debug("stage={}, processedCount={}", stage, count);
```

Even with parameterized logging, avoid passing objects with expensive `toString()` methods or sensitive fields. In batch/streaming pipelines, log **per-stage or per-window counts** rather than individual records; this reduces allocations, avoids latency spikes, and prevents data exposure.

## 5. Distinguishing necessary copies from redundant copies

`new ArrayList<>(source)` typically creates a new list pointing to the same elements (**shallow copy**). If elements are mutable, mutating an object's internal state remains visible through both lists. `List.copyOf(source)` returns an unmodifiable list rejecting `null` elements, yet **does not deep-copy elements**; in some cases it can reuse an already unmodifiable backing structure.

| Technique | Benefit | What to verify |
|---|---|---|
| Pass a read-only `Collection` across synchronous stages | Avoids creating new lists | Could the owner mutate the collection during use? |
| Reuse immutable DTOs | No defensive copying needed against mutation | Are any nested fields actually mutable? |
| Use `List.subList(from, to)` as a temporary slice view | Avoids copying slice elements | The view pins the backing list in memory and breaks on structural modifications |
| Use `ByteBuffer.slice()` for byte ranges | View over underlying data, avoids copy while slicing | Shares backing storage and data visibility; lifetime and mutation must stay safe |
| Batch reads/writes | Reduces call and protocol overhead | Keep batch sizes bounded; handle flushing and retries |
| Intentional copy at async boundaries | Ensures ownership and consistent snapshots | Copy only needed fields; avoid cloning whole object graphs unnecessarily |

**Do not chase "zero-copy" at all costs.** If a worker passes a buffer reference to another thread and immediately overwrites the buffer, downstream reads corrupted data. Defensive copies or explicit buffer ownership transfer are required there. With `subList`, holding a tiny slice long-term pins the entire backing list in memory; making a small copy in that case actually lowers peak heap.

In Java, buffer/array view APIs avoid copies at the application layer without automatically guaranteeing **zero-copy at the kernel, network, or storage layers**. Specify exact boundaries rather than labeling every transfer zero-copy.

## 6. Joins: cutting copies while keeping necessary indexes

A join between `orders` and `products` is often written with nested loops:

```java
for (Order order : orders) {
    for (Product product : products) {
        if (product.id().equals(order.productId())) {
            // process matching pair
        }
    }
}
```

With `N` orders and `M` products, this can perform up to `O(N × M)` comparisons. Building **one hash index** `Map<productId, Product>` uses `O(M)` extra memory yet gives near-`O(1)` expected lookups per order, dropping total time toward `O(N + M)` (assuming normal hashing and well-behaved keys).

Self-contained example:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.BiConsumer;

record Product(String id, String category) {}
record OrderLine(String productId, long amountCents) {}

class IndexedJoin {
    static void joinAndConsume(
            List<OrderLine> orders,
            List<Product> products,
            BiConsumer<OrderLine, Product> receiver) {

        Objects.requireNonNull(receiver);
        Map<String, Product> byId = new HashMap<>();
        for (Product product : products) {
            if (product == null || product.id() == null) continue;
            Product previous = byId.putIfAbsent(product.id(), product);
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Duplicate product ID in dimension data");
            }
        }

        for (OrderLine order : orders) {
            if (order == null || order.productId() == null) continue;
            Product match = byId.get(order.productId());
            if (match != null) receiver.accept(order, match);
        }
    }
}
```

This method avoids creating an intermediate `List<JoinedRow>`; matched pairs stream straight into `receiver` (such as an aggregation accumulator). The `byId` table is **intentional memory** traded for speed. If the receiver buffers pairs asynchronously, it must enforce data lifetime safety and backpressure, potentially needing copies or a bounded queue.

This example assumes **unique products per ID**. If multiple dimension rows per key are valid, use `Map<String, List<Product>>` or another join strategy; never arbitrarily pick the first row, as that changes results. When the dimension table exceeds RAM, consider sort-merge joins, partitioned joins, or disk/distributed storage; avoiding materialization does not mean stuffing everything into an in-memory hash map.

## 7. Batch: streaming I/O and bounded batching

A large batch rarely needs the entire file held in RAM. The code below loads every line into a list:

```java
List<String> allLines = Files.readAllLines(path);
for (String line : allLines) {
    process(line);
}
```

Instead, stream line by line with `BufferedReader`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

class StreamingFileReader {
    static void processLines(Path path, Consumer<String> consumer)
            throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                consumer.accept(line);
            }
        }
    }
}
```

Alternatively, use `try (Stream<String> lines = Files.lines(path, UTF_8))`; remember to **close the stream** since it holds an OS I/O handle. Reading line by line does not automatically guarantee constant memory if `process()` still appends every record into a `List` or populates an unbounded-key map.

When writing to a database or broker, row-by-row writes inflate round-trips. A common pattern is **bounded micro-batching**, e.g., up to 500–2,000 rows per flush depending on measurements and sink limits:

```text
Read one element
  -> validate + transform
  -> append to buffer of max capacity B
  -> reach B elements: flush to sink, await contract ack
  -> clear buffer and continue
End of source: flush remainder
```

Buffering cuts I/O calls while bounding buffer memory to `O(B)`. Handle flush failures, partial batch commits, and duplicate writes on retry explicitly. Never clear the buffer or advance progress markers before required records are durable per contract.

## 8. Streaming and distributed processing: state, windows, and backpressure

In streaming, events may never end. Writing `events.collect(toList())` or buffering all raw records in an unbounded window grows state indefinitely.

### 8.1. Incremental aggregation by key

Instead of storing every transaction in a window before summing, maintain an accumulator per `(windowId, key)`:

```text
state[(window=10:00-10:05, region=HN)] = {count=127, sum=...}
state[(window=10:00-10:05, region=HCM)] = {count=85, sum=...}
```

Once a window closes per **watermark** and late-event policy, emit the result and evict or finalize state. Define how late events behave: drop with reporting, emit updates, or keep state longer. If late events revise emitted outputs, sinks must support upserts/versioning or duplicate suppression.

Not every aggregation updates incrementally in tiny memory. For example:

- `count`, `sum`, `min`, `max` usually update incrementally.
- `average` can store `sum` and `count` and divide at the end.
- Exact `median` generally requires far more state; approximate algorithms shrink state at the cost of accuracy bounds.
- Exact `distinct` needs the set of seen keys within scope; sketches like HyperLogLog shrink memory in exchange for estimation error.

### 8.2. Bounded queues and backpressure

Between asynchronous readers, processors, and writers, use **bounded** queues with explicit wait/throttling policies. Unbounded queues appear to decouple stages, yet when a sink slows down they become uncontrolled memory buffers.

Parameters to balance:

| Parameter | Benefit | Risk if set too high |
|---|---|---|
| Elements per micro-batch | Cuts send/write overhead | Raises wait latency, buffer size, retry blast radius |
| Inter-stage queue capacity | Absorbs brief rate mismatches | Raises memory footprint, delays surfacing failures |
| Concurrent open windows | Accommodates late events | State grows with key count and open windows |
| State TTL duration | Caps stale data retention | Too short drops valid late events |
| Checkpoint size | Governs state save/restore cost | Oversized snapshots inflate I/O and recovery time |

Backpressure must not degrade into silent drops when zero data loss is required. When queues fill, block/wait, throttle the source, persist durably, or route per pipeline error policy.

### 8.3. In distributed processing

Every `shuffle` or partition transfer triggers serialization, network transfer, buffering, and data copies. Therefore:

- Push filters and column projections early, **provided join and aggregation semantics remain intact**.
- Perform **partial aggregation** where data resides and ship compact intermediates when operations are associative and ordering/numeric rules are preserved.
- Partition intentionally by key to avoid pointless shuffles; avoid funneling everything onto one overloaded worker.
- For small, heavily reused dimension tables, broadcasting/indexing a copy can beat shuffling both sides; calculate total memory across all replicated workers.

In distributed setups, certain data copies exist for **fault tolerance, checkpoints, replay, or consistency**. Do not strip those away just to save bytes; separate valuable operational replication from redundant transformation copies.

## 9. Selecting optimizations by problem pattern

| Observed issue | Action to consider | When NOT to apply mechanically |
|---|---|---|
| Chained `toList()` between `filter/map` | Fuse into one Stream ending at the terminal operation | Intermediate snapshot is genuinely needed for reuse or controlled debugging |
| `List<DTO>` built solely for `groupingBy` | Aggregate directly from existing input records | DTO also handles validation/formatting for multiple outputs |
| Nested-loop join rescanning dimension | Build a one-time key index | Dimension does not fit in RAM or requires many-to-one handling |
| Loading entire file into a list | Stream incrementally and batch within bounds | Random multi-pass access is needed and file is tiny |
| Copying objects at every stage | Pass immutable references or safe views | Another thread/process may mutate or retain data long-term |
| Growing queues and window state | Bound queues, apply TTL/windows, partial aggregation | Dropping data violates correctness or SLAs |
| Sending excessive records over network | Project needed columns, partial aggregate, batch appropriately | Improperly reorders or breaks non-associative operations |
| Switching to `parallelStream()` to "go faster" | Measure workload, contention, and overhead; test under control | Small inputs, trivial work, side effects, or shared mutable state |

Some operations **must materialize**: full sorting, top-k without bounded heaps, full outer joins, whole-dataset checks, or final formats requiring random access. There, choose fitting data structures, limit scope, spill to disk, or change the algorithm; simply rewriting a `Stream` as a loop will not fix the root cost.

## 10. Measuring to confirm improvements

Test against the same data source at 10 thousand, 100 thousand, and 1 million records; vary filter selectivity, group key counts, join match rates, and dimension sizes. These variables can flip which optimization wins.

### Metrics to track

| Metric | Meaning | How to interpret |
|---|---|---|
| Throughput (records/s) | Processing capacity | Higher for identical inputs and valid outputs generally indicates improvement |
| Processing time and p95/p99 latency | Batch/streaming experience | Optimizing throughput can worsen tail latency |
| Allocation rate (bytes/record) | Object creation load | Lower allocation reduces GC pressure yet does not guarantee lower CPU |
| GC count and duration | Collection overhead | Compare under identical heap/JVM settings |
| Peak heap / RSS | Peak memory footprint | Assess risk of hitting container memory limits |
| CPU usage and CPU time | Compute cost | Verify CPU-bound vs. memory-bound hypotheses |
| Network / storage bytes | Distributed and I/O cost | Cutting conversions/shuffles often beats micro-optimizing loops |
| Result reconciliation diff | Post-optimization correctness | Must be zero per contract and chosen arithmetic rules |

For Java microbenchmarks, use **JMH** rather than timing a short loop once with `System.nanoTime()`. Include warm-up, multiple iterations/forks, blackhole consumption, and allocation profiling. For real applications, pair Java Flight Recorder (JFR), GC logs, and end-to-end runs on representative data.

Keep experimental conditions comparable: JVM version, heap, GC, hardware, background load, input size, and cache warmth. When changing algorithms, include index construction, serialization, checkpointing, and flushing costs—not just an isolated `map` or `filter`.

### Illustrative hypothetical comparison for interpretation

| Version | Throughput | Allocation/record | Peak heap | Notes |
|---|---:|---:|---:|---|
| Three pipelines and two intermediate lists | 180,000 rows/s | 160 B | 620 MB | Hypothetical baseline |
| Single Stream `filter → groupingBy` | 260,000 rows/s | 96 B | 430 MB | Reduced materialization |
| Loop with accumulator | 275,000 rows/s | 88 B | 400 MB | Modest improvement over Stream |

**These are illustrative numbers, not executed benchmarks or universal Java guarantees.** With tiny datasets, few keys, or different JVM optimizations, results can invert. The goal is to form hypotheses, measure, reconcile, and pick an implementation balancing speed with clarity.

## 11. Testing so optimizations do not corrupt results

After removing intermediate passes, an earlier filter, conversion, or copy might have been accidentally guarding input invariants. Tests must verify:

1. **Preserved semantics:** nulls, malformed rows, duplicate keys, negatives, zeros, overflows, and empty inputs.
2. **Preserved join rules:** matched/unmatched counts, duplicate key handling, and one-to-many cases.
3. **Preserved ordering when required:** is the output list ordered or just a set/map? Never assert `HashMap` iteration order when unordered.
4. **No unintended mutations:** replacing copies with views/references requires clear ownership and immutability contracts.
5. **Correctness across restarts/retries:** in streaming or checkpointed batches, flush failures must neither drop records nor double-apply business effects.
6. **Event-time accuracy:** windows, watermarks, late events, and state TTL must remain unchanged by optimizations.
7. **Behavior at scale:** no unbounded growth in buffers, keyed maps, or unfreed lists.

A practical regression check runs the **clear original implementation** and the **optimized implementation** side by side over shared datasets, comparing full outputs per contract. With floating-point math or distributed aggregation, specify error tolerances and associativity rules because reordering floating-point additions can alter low-order bits.

## 12. Practice exercise

You receive 1 million transaction records with fields `orderId`, `productId`, `region`, `amountCents`, and `valid`. The product table has 30 thousand rows. Currently the pipeline executes:

```text
loadAll
  -> filter(...).toList()
  -> map(toNewDTO).toList()
  -> joinWithProductsByNestedLoop().toList()
  -> groupByRegionAndCategory()
  -> saveResults()
```

Refactor it along these steps:

1. Read in bounded chunks or stream incrementally; validate/filter before expensive transformations.
2. Build a `productId → Product` index for the dimension table when memory and key uniqueness allow.
3. Join each order and **accumulate directly** into a `(region, category)` accumulator without materializing a joined-rows list.
4. Define a bounded write batch boundary and describe retry/reconciliation handling to prevent lost or double-counted results.
5. Measure peak heap, allocation, throughput, and p95 latency, comparing business outputs against the original implementation across varied dataset sizes.

**Extension question:** if `(region, category)` keys grow to tens of millions, should the full map remain in RAM? Weigh partitioning, spill-to-disk, database aggregation, or distributed processing, explaining tradeoffs across state size, I/O, latency, and replayability.

**Completion criteria:** remove only unnecessary materializations/copies; preserve all filtering, joining, aggregation, and checkpoint semantics; provide measurements and reconciliation proving improvement on the target workload.
