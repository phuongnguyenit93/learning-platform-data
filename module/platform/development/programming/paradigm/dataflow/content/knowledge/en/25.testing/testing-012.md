# Testing Finite Boundaries, Empty Streams, and Very Large Data

## Learning objectives

After this lesson, learners will be able to:

- Distinguish finite streams, empty streams, absent data, and streams terminating in error.
- Build a test matrix for cardinalities 0, 1, exact limits, and above limits.
- Test batches, chunks, pages, partitions, and windows at boundary points.
- Catch off-by-one bugs, dropped trailing elements, duplicates, and skipped elements.
- Check overflow in counts, offsets, sequences, and aggregations.
- Design large-data tests without materializing the entire dataset on the heap.
- Measure and bound memory, queues, in-flight items, and backpressure.
- Verify publisher behavior on empty sources and normal completion.
- Use property-based and metamorphic testing to verify pipelines across varied data sizes.
- Distinguish correctness testing, load resilience, and performance benchmarking.

In **Dataflow Programming**, a pipeline is modeled as streams of elements passing through sources, transformations, aggregations, and sinks. Subtle bugs cluster at boundaries: sources with zero items, a single item, exact-fit batches, a one-item trailing batch, values exceeding numeric bounds, or datasets far larger than available memory.

A pipeline working for 100 records is not guaranteed to work for 100 million records. Code may accidentally buffer everything into a `List`, use `int` counters, forget to flush the final batch, or assume publishers always emit at least one item. At scale, those assumptions turn into lost data, duplicates, overflow, memory pressure, or pipelines that never terminate.

This lesson focuses on three test groups:

1. **Boundary correctness:** verifying behavior at 0, 1, limits, just below, and just above limits.
2. **Finite/empty semantics:** verifying how pipelines represent empty sources, normal completion, and errors.
3. **Large-data behavior:** verifying memory, buffering, backpressure, partitioning, and streaming execution at scale.

## 1. Distinguishing empty, null, absent, and error

These states have distinct meanings:

| State | Meaning | Common representation |
| --- | --- | --- |
| Empty collection/stream | Valid source with zero items | `List.of()`, stream completing with zero items |
| Null value | Value omitted or contract violation | `null` |
| Absent/optional | Valid outcome with no value | `Optional.empty()` or Result type |
| Error | Cannot produce outcome per contract | Exception, `onError` |
| Filtered to empty | Inputs existed but transformations dropped all | Empty output stream |
| Incomplete/pending | No result yet, source still active | Uncompleted future or non-terminal subscription |

Never collapse all of these into `null` or empty lists. For example, "customer not found" may be `Optional.empty`; "database unreachable" is an error; "valid query returned zero rows" is an empty result.

### 1.1. An empty stream is still a valid stream

An empty finite stream can complete normally without calling `onNext`:

```text
onSubscribe(subscription)
onComplete()
```

Zero items does not mean the pipeline hangs or skips subscription. In `Flow`/Reactive Streams, subscribers must still receive `onSubscribe` followed by a terminal signal.

### 1.2. Never use `null` as a stream item

The Reactive Streams protocol forbids emitting `null` via `onNext`. In Java collections or internal APIs, `null` also muddies contracts. Use `Optional`, status-bearing records, or explicit result types.

### 1.3. Empty does not always mean zero

An aggregate over an empty source may have an identity value:

- empty sum is typically `0`.
- empty count is `0`.
- empty min/max has no value unless a default is defined.
- empty average has no valid numeric value.

Tests must verify each aggregation's exact semantics instead of assuming everything returns `0`.

## 2. Cardinality and limit test matrix

For a limit `N`, test at minimum:

| Element count | Goal |
| --- | --- |
| 0 | Empty input, zero items emitted, clean completion |
| 1 | Single element, not dropped |
| N-1 | Just below limit |
| N | Exact limit |
| N+1 | One element above limit |
| 2N-1 | Two batches, final batch short by one |
| 2N | Two full batches |
| 2N+1 | Two full batches plus a one-element final batch |

If `N` can be 1, 0, or huge, test input validation separately. Batch sizes of 0 or negative must normally be rejected early.

### 2.1. Batch boundaries

For batch size `B`, test sizes:

\[
0,\ 1,\ B-1,\ B,\ B+1,\ 2B-1,\ 2B,\ 2B+1
\]

These cases catch:

- Unflushed final batches.
- Elements at index `B` skipped or duplicated.
- Unnecessary empty batches emitted.
- Off-by-one index updates.
- Bugs when input size is an exact multiple of `B`.

### 2.2. Page boundaries

For page size `P`, test:

- Total records = 0.
- Total records < `P`.
- Total records = `P`.
- Total records = `P+1`.
- Multiple pages with a short final page.
- Page tokens/offsets at start, middle, and end.
- New records inserted between reads if the source lacks snapshot consistency.

With offset pagination, check overflow when computing `page * pageSize` and shifting rows across pages. For continuously mutating datasets, cursor/keyset pagination usually has cleaner semantics than offsets.

### 2.3. Partition boundaries

Test:

- Fewer records than partitions.
- Records equal to partition count.
- One partition receiving nearly all records due to skew.
- Empty partitions.
- Final partition having just one record.
- Varying partition counts while keeping logical results invariant.

### 2.4. Window boundaries

For time windows `[start, end)`, test events exactly at:

- `start`: usually included in the window.
- `end`: usually belongs to the next window.
- just before `end`.
- late events arriving after watermark.
- identical timestamps.
- out-of-range timestamps or wrong timezones.

State clearly whether windows are inclusive/exclusive per contract. Never infer from operator names alone.

## 3. Testing finite sources and empty streams

### 3.1. Empty source

Empty-source tests must verify:

- Zero `onNext` calls.
- `onSubscribe` called if it is a `Publisher`.
- `onComplete` called on normal completion.
- No `onError` if empty is valid.
- No empty batches written to sinks unless required by contract.
- Aggregates return the right identity/empty result.

### 3.2. Empty after filtering

A source with items that are all filtered out differs in cause from an initially empty source, though downstream may see an identical empty stream. If business metrics distinguish them, track both input count and post-filter count.

### 3.3. Single element

Singletons are critical because many bugs assume at least two elements exist:

- Accessing first and last items.
- Pairwise comparisons.
- Computing deltas between consecutive events.
- Splitting into multiple chunks.
- Initializing accumulators from the first item.

Test singletons to ensure code never reads index 1, emits spurious empty chunks, or drops the sole item.

### 3.4. Completion and final flush

For batch/window operators, `onComplete` is often when an under-sized trailing batch must flush. Test:

- Full batches emit before completion.
- Non-empty trailing batches flush exactly once.
- No empty batch emits after a full final batch.
- Completion signals only after the final output is dispatched per contract.
- Errors are never disguised as normal completions.

### 3.5. Empty futures vs. empty streams

A `CompletableFuture` completed with an empty collection is a normally completed future with a value. An empty `Publisher` is a stream emitting zero items followed by a terminal signal. An uncompleted future is pending, not empty.

## 4. Testing batches, chunks, and pages

A chunking algorithm must guarantee:

1. Every input appears once in the output.
2. Element order is preserved if required by contract.
3. No chunk exceeds batch size.
4. Zero empty chunks exist.
5. Total output items equal total input items.
6. The final batch emits when the source completes.

For `N` inputs and batch size `B > 0`:

\[
chunkCount=\left\lceil\frac{N}{B}\right\rceil
\]

For `N = 0`, `chunkCount = 0`.

### 4.1. Preventing index arithmetic overflow

`start + batchSize` can overflow `int` at extreme sizes. Compute based on remaining elements:

```java
int remaining = input.size() - start;
int length = Math.min(batchSize, remaining);
int end = start + length;
```

For pages/offsets that can exceed `int`, use `long` and guard overflow with `Math.addExact`/`Math.multiplyExact`.

### 4.2. Testing completeness and uniqueness

Counting chunks is insufficient. An implementation might return the right chunk count while duplicating one record and dropping another. Compare the entire sequence or multiset by record identity.

If inputs legitimately contain duplicate values, track record IDs or occurrence indices to tell two identical values apart.

### 4.3. Testing ordering

If the pipeline requires ordering:

- Output sequences must match input order.
- Chunk `i` must precede chunk `i+1`.
- Merges must restore order by offset/sequence number.

If the contract does not require global ordering, test per partition/key and verify sets/multisets instead of asserting arbitrary ordering.

## 5. Testing large data and memory bounds

Large data must be processed without holding all inputs and outputs on the heap unnecessarily.

### 5.1. Materialization vs. streaming

Materialization:

```java
List<Record> all = source.collect(Collectors.toList());
process(all);
```

Streaming:

```java
source.forEach(this::processOne);
```

Materialization is convenient for small inputs and logic tests, yet memory scales with total records. Streaming processes element by element or batch by batch, bounding memory by buffers, batches, and in-flight operations.

### 5.2. Estimating memory

A rough model:

\[
M \approx S \times (Q + I + B) + O
\]

Where:

- `S`: average in-memory size of one item.
- `Q`: items in queues/buffers.
- `I`: items currently in flight.
- `B`: items held in batches.
- `O`: object, reference, collection, and runtime overhead.

This is only an approximation. Object graphs, string encodings, alignment, copies, compression, and GC make real memory vary significantly. Measure heap/allocations directly instead of treating formulas as exact guarantees.

### 5.3. Bounded memory is a testable property

Given queue limit `Q` and batch size `B`, tests should verify pending items never grow unboundedly when consumers are slow. Drive a fast source into a controlled slow consumer and observe:

- queue depth.
- in-flight count.
- remaining demand/requests.
- producer blocked/paused duration.
- overflows/drops/rejections.
- heap and allocation rates.

### 5.4. Never `collect` in large-scale tests

If a test generates millions of records and `collect`s them into a `List` to assert, it tests the JVM's capacity to hold the entire dataset rather than the pipeline. In large-data tests, use counters, checksums, digests, or streaming sinks to verify results without retaining every record.

### 5.5. Choosing dataset scales

Include multiple tiers:

- Small: enough to test logic and debug quickly.
- Medium: enough to span multiple partitions/batches.
- Large: enough to trigger spilling, queue pressure, or GC behavior.
- Stress: raise rate, duration, and concurrency within test environment limits.

Sizes must fit CI/cluster resources and test goals. Never pick an arbitrary huge number that destabilizes builds.

## 6. Overflow in counts, offsets, and aggregates

Large datasets can overflow arithmetic even when collections handle the volume.

### 6.1. `int` vs. `long`

`int` has a far smaller range than `long`. Using `int` for record counts, byte offsets, or global sequences can overflow in long-running systems.

```java
int count = Integer.MAX_VALUE;
count++; // Wraps around to negative value
```

### 6.2. `Math.addExact` and `multiplyExact`

When overflow must be caught:

```java
long nextOffset = Math.addExact(currentOffset, pageSize);
long bytePosition = Math.multiplyExact(recordIndex, bytesPerRecord);
```

`Math.addExact`/`multiplyExact` throw `ArithmeticException` if the result does not fit in the numeric type.

### 6.3. `BigInteger` for sums exceeding `long`

If totals can exceed `Long.MAX_VALUE` and exactness is required, use `BigInteger`:

```java
BigInteger total = values.stream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);
```

In massive pipelines, weigh `BigInteger` object and arithmetic costs. When domains have sensible bounds, range validation and rejecting out-of-bounds inputs may be preferable.

### 6.4. Floating-point aggregation

Floating-point addition is not strictly associative:

\[
(a+b)+c \neq a+(b+c)
\]

due to rounding errors. When parallel aggregation changes association order, results can drift slightly. Tests should apply tolerances, decimals, or integer minor units when business logic requires exactness.

## 7. Testing partitioning, skew, and data distributions

Large datasets are typically partitioned. Tests should check both total counts and distribution shape.

### 7.1. Empty partitions

Empty partitions must not fail tasks if empty is valid. Aggregators should emit identity values or empty results per contract.

### 7.2. One very large partition

Direct most records to a single key/partition to test skew. Verify the pipeline does not assume equal partition sizes and that straggler tasks do not stall indefinitely.

### 7.3. Varying partition counts

Run the same data across 1, 2, and many partitions and verify logically equivalent results. Where order or floating-point applies, define tolerance/ordering contracts.

### 7.4. Duplicates and missing records

Generate inputs with unique IDs, then compare:

- input ID set/multiset.
- output ID set/multiset.
- duplicate count.
- missing count.
- rejected/dropped counts per policy.

Never compare total counts alone, as one duplicated record and one dropped record cancel out in counts.

### 7.5. Chunk retries

If a batch retries, verify the sink is idempotent by batch ID or record ID. Short trailing batches must also carry stable identities so retries never create duplicates.

## 8. Property-based and metamorphic testing

Fixed boundary tests are crucial, yet cannot enumerate every possible size and payload. Property-based testing generates varied inputs to verify invariants.

### 8.1. Chunking properties

For every list `L` and batch size `B > 0`:

- `Flatten(chunks(L, B))` equals `L`.
- Every chunk has size in `[1, B]`.
- Chunk count equals `ceil(L.size / B)`.
- Empty list produces zero chunks.
- Order is preserved.

### 8.2. Aggregation properties

For integer sums without overflow:

- Total after partitioning and merging equals sequential sum.
- Changing partition counts does not change the result.
- Permuting inputs does not change the result if the operation is commutative.

### 8.3. Metamorphic relations

Metamorphic tests compare equivalent executions:

- Processing all inputs at once vs. chunking and merging.
- One partition vs. many partitions.
- Sequential execution vs. parallel execution.
- Batch size `B` vs. another batch size.
- Source with extra filtered-out records vs. original source.

Results must be equivalent under the defined semantics.

### 8.4. Deterministic data generators

Use fixed seeds to generate reproducible records. Log seeds, sizes, partition counts, batch sizes, and key distributions on failure. Never rely on unseeded randomness.

## 9. Testing Reactive Streams with empty and large sources

### 9.1. Empty publisher

A finite empty `Publisher` must:

- Call `onSubscribe`.
- Never call `onNext`.
- Call `onComplete` exactly once on normal completion.
- Retain no subscriptions/resources after termination.

If initialization fails, the contract may require `onSubscribe` then `onError`. Never turn initialization errors into empty completions unless business rules specify an explicit fallback.

### 9.2. Small demand

Request one item at a time to verify publishers never exceed demand. After receiving the final item, a subscriber may request no more; the publisher must still send the terminal signal when the source ends per protocol.

### 9.3. Slow subscribers

Create slow subscribers via latches or controlled executors, never using `sleep` to guess ordering. Verify bounded buffers, blocking submits, or overflow policies work.

### 9.4. Cancellation at boundaries

Cancel:

- Before the first item.
- After the first item.
- Right after a full batch.
- While a trailing batch is processing.
- After the source has completed.

Verify no post-cancellation items are processed per contract, buffers are freed, and in-flight side effects follow explicit policies.

### 9.5. Terminal signals and flushing

Verify `onComplete` never fires before flushing a trailing batch. Never emit `onNext` after `onComplete` or `onError`. On source error, define whether buffered batches are dropped, flushed, or saved per policy.

## 10. Java 17: testing batch boundaries

JUnit 5 example testing empty, singleton, exact-multiple, and partial trailing batches:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ChunkingTest {
    static <T> List<List<T>> chunks(List<T> input, int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        List<List<T>> result = new ArrayList<>();
        int start = 0;
        while (start < input.size()) {
            int remaining = input.size() - start;
            int length = Math.min(batchSize, remaining);
            int end = start + length;
            result.add(List.copyOf(input.subList(start, end)));
            start = end;
        }
        return List.copyOf(result);
    }

    @Test
    void emptyInputProducesNoChunks() {
        assertEquals(List.of(), chunks(List.of(), 3));
    }

    @Test
    void singletonProducesOneSingleItemChunk() {
        assertEquals(List.of(List.of(7)), chunks(List.of(7), 3));
    }

    @Test
    void exactMultipleProducesFullChunks() {
        assertEquals(
            List.of(List.of(1, 2), List.of(3, 4)),
            chunks(List.of(1, 2, 3, 4), 2)
        );
    }

    @Test
    void finalPartialChunkIsPreserved() {
        assertEquals(
            List.of(List.of(1, 2), List.of(3, 4), List.of(5)),
            chunks(List.of(1, 2, 3, 4, 5), 2)
        );
    }

    @Test
    void invalidBatchSizeIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> chunks(List.of(1), 0)
        );
    }
}
```

Run in a JUnit 5-configured project:

```bash
mvn test -Dtest=ChunkingTest
```

These tests verify chunking logic on small inputs. They do not prove streaming implementations keep memory bounded; that requires large-source tests with resource monitoring.

## 11. Java 17: batch-streaming large files with bounded memory

The example below streams a file, builds bounded batches, and sends each batch to a sink without allocating a list for the whole file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Stream;

public class BoundedFilePipeline {
    private static final int BATCH_SIZE = 500;

    interface BatchSink {
        void write(List<String> batch) throws IOException;
    }

    static long process(Path path, BatchSink sink) throws IOException {
        AtomicLong processed = new AtomicLong();

        try (Stream<String> lines = Files.lines(path)) {
            var iterator = lines.iterator();

            while (iterator.hasNext()) {
                List<String> batch = new ArrayList<>(BATCH_SIZE);
                while (batch.size() < BATCH_SIZE && iterator.hasNext()) {
                    batch.add(iterator.next());
                }

                List<String> immutableBatch = List.copyOf(batch);
                sink.write(immutableBatch);
                processed.updateAndGet(
                    current -> Math.addExact(current, immutableBatch.size())
                );
            }
        }

        return processed.get();
    }
}
```

Cases to test:

- Empty file returns count `0` and never calls the sink.
- 1-line file creates one 1-item batch.
- 500-line file creates one full batch.
- 501-line file creates a batch of 500 and a trailing batch of 1.
- A sink error on a middle batch propagates as a failure rather than reporting success.
- File streams always close on both success and failure.
- Batch counts and processed counts match inputs.

Memory here stays bounded near one batch plus internal file-stream buffers and object overhead. If the sink itself collects every batch into a list, the memory bound breaks at the sink; tests must inspect the entire pipeline, not just the source.

## 12. Java 17: testing overflow and offsets

```java
public class BoundaryArithmetic {
    static long nextOffset(long current, long pageSize) {
        if (current < 0 || pageSize <= 0) {
            throw new IllegalArgumentException("Invalid pagination values");
        }
        return Math.addExact(current, pageSize);
    }

    static long pageOffset(long pageNumber, long pageSize) {
        if (pageNumber < 0 || pageSize <= 0) {
            throw new IllegalArgumentException("Invalid page values");
        }
        return Math.multiplyExact(pageNumber, pageSize);
    }

    public static void main(String[] args) {
        System.out.println(nextOffset(100, 50)); // 150
        System.out.println(pageOffset(3, 50));  // 150

        try {
            nextOffset(Long.MAX_VALUE - 2, 10);
        } catch (ArithmeticException error) {
            System.out.println("Offset overflow detected");
        }
    }
}
```

Never let overflow silently wrap large offsets into negative numbers or back to the start of the dataset. If domains permit values beyond `long`, use `BigInteger` or an appropriate representation; otherwise reject early with structured errors.

## 13. Testing large data and backpressure

### 13.1. Do not increase record counts alone

Large data stresses systems along multiple dimensions:

- Many small records.
- Fewer records with huge payloads.
- Many distinct keys.
- One key dominating traffic.
- Bursty arrivals.
- Slow consumers or paused sinks.

Each data shape stresses different bottlenecks.

### 13.2. Testing bounded in-flight counts

If a pipeline caps concurrent operations at `C`, monitor active counts and assert:

\[
0 \leq active \leq C
\]

Make the source faster than the consumer to verify queues never exceed capacity. When full, verify pause, block, reject, or drop matches policy.

### 13.3. Testing backpressure at every boundary

A pipeline can contain multiple queues:

```mermaid
flowchart LR
    SRC["Source"] --> Q1["Ingress buffer"]
    Q1 --> OP1["Transform"]
    OP1 --> Q2["Async boundary"]
    Q2 --> OP2["Aggregate"]
    OP2 --> Q3["Sink buffer"]
    Q3 --> SINK["Sink"]
```

Checking only the ingress buffer is not enough. An async operator may introduce an unbounded internal queue. Measure total in-flight items and capacities at every boundary.

### 13.4. Testing slow sinks

Use a latch-controlled sink to dictate when writes proceed. Verify the source throttles, queues stay within bounds, and timeouts/cancellations operate cleanly.

### 13.5. Testing sink failures

Sinks can fail:

- Before writing a batch.
- After partially writing a batch.
- After commit yet before acknowledgement.

Verify retries avoid duplicates, batch IDs stay stable, and the pipeline reconciles ambiguous outcomes.

## 14. Reading metrics to catch scale bugs

| Metric | Signals to watch |
| --- | --- |
| `input_records_total` | Total records received by source |
| `output_records_total` | Total records written by sink |
| `dropped_records_total` | Records dropped per policy |
| `duplicate_records_total` | Records processed more than once |
| `batch_size` | Actual batch sizes |
| `partial_batch_total` | Trailing/partial batch count |
| `queue_depth` | Current backlog |
| `in_flight` | Active operations |
| `buffer_bytes` | Payload memory currently buffered |
| `processing_duration` | Batch/item processing time |
| `sink_latency` | Output write latency |
| `backpressured_time` | Time upstream spent throttled |
| `spill_bytes` | Data spilled to disk |
| `gc_pause` | JVM pause time from GC |
| `partition_input_size` | Data distribution across partitions |

Never put record IDs, user IDs, or high-cardinality keys into metric labels. Use controlled traces/logs to inspect specific batches/partitions.

### 14.1. Conservation reconciliation

For a pipeline with no drops and no duplicates:

\[
inputCount = outputCount
\]

With filtering:

\[
inputCount = outputCount + filteredCount
\]

With drops/rejections:

\[
inputCount = outputCount + filteredCount + droppedCount + rejectedCount
\]

These equations must be evaluated over the exact same scope and point in time. In async pipelines, wait for all in-flight work to finish before reconciling.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Skipping empty-input tests | NPEs, missing completions, or wrong outputs | Test 0 items and terminal signals |
| Conflating `null` with empty | Loses business meaning | Use `Optional`/Result and explicit contracts |
| Testing only exact-multiple batches | Misses trailing batches | Test `B-1`, `B`, `B+1`, and `2B+1` |
| Forgetting to flush final batch | Drops trailing records | Flush on completion and test partial batches |
| Emitting empty batches | Wasted sink work or errors | Emit batches only when non-empty |
| Using `int` for global offsets/counts | Overflow | Use `long`, `addExact`, or `BigInteger` |
| Calling `collect` on large datasets | Driver/heap OOM | Streaming, bounded batches, and aggregates |
| Unbounded queues | Memory grows without limit | Bounded buffers and overflow policies |
| Checking total counts alone | Duplicates and drops cancel out | Compare IDs/multisets/checksums |
| Assuming balanced partitions | Skew causes stragglers | Test key distributions and hot partitions |
| Failing to close file streams | File descriptor leaks | `try-with-resources` |
| Testing only the source, not sink | Sinks may materialize everything | Measure end-to-end memory and in-flight counts |
| Using `sleep` to simulate slow consumers | Flaky tests | Latches or controlled executors |
| Skipping batch retry tests | Duplicate writes | Stable batch IDs and idempotent sinks |
| Benchmarking with unit tests | Noisy, non-representative results | Dedicated JMH/load tests |

## 16. Workflow for testing boundaries and large data

1. **Read the contract:** define empty, null, absent, error, and completion semantics.
2. **Identify limits:** batch size, page size, partition count, window boundaries, and numeric ranges.
3. **Build the test matrix:** `0`, `1`, `N-1`, `N`, `N+1`, `2N-1`, `2N`, `2N+1`.
4. **Test empty:** zero items, completion, aggregate identities, and resource cleanup.
5. **Test partial endings:** trailing batches/windows/pages flush exactly once.
6. **Test completeness:** zero missing, duplicated, or out-of-contract reordered items.
7. **Test arithmetic:** counts, offsets, sequences, multiplication, and aggregate overflow.
8. **Test partitions:** empty, skewed, single hot partition, and multiple partitions.
9. **Test streaming:** never materialize full inputs/outputs.
10. **Test memory:** queues, batches, in-flight items, byte budgets, and GC.
11. **Test backpressure:** slow consumers, full buffers, reject/drop/spill.
12. **Test failures:** partial sink commits, retries, cancellations, and unknown outcomes.
13. **Run property/metamorphic tests:** vary batch sizes, partition counts, and input orderings.
14. **Benchmark separately:** throughput, p95/p99 latency, memory, and spilling on representative workloads.

## 17. Practice exercises

### Exercise 1: batch boundaries

Batch size `B = 4`. Test inputs with `0`, `1`, `3`, `4`, `5`, `7`, `8`, and `9` items.

1. How many batches does each input produce?
2. Which cases have a partial trailing batch?
3. Why must both `8` and `9` be tested?

### Exercise 2: empty semantics

One source query validly returns zero rows; another source fails to connect to the database.

1. Are both cases "empty"?
2. Which result should be represented by an empty stream?
3. Which case must emit an error?

### Exercise 3: final flush

A batch operator with batch size 100 receives 237 records and then the source completes.

1. How many full batches are emitted?
2. How many records are in the final batch?
3. What happens if `onComplete` fails to flush the trailing batch?

### Exercise 4: overflow

Page offset is computed as `pageNumber * pageSize` using `int`.

1. What is the risk when `pageNumber` is large?
2. Which API detects overflow?
3. When should `BigInteger` be used?

### Exercise 5: large-data memory

A pipeline holds 10,000 items in queues, 500 items in flight, and a batch size of 200. Average in-heap item size is 2 KB.

1. Estimate payload memory using the simplified model.
2. Why is actual memory higher?
3. Name two ways to reduce memory usage.

### Exercise 6: conservation

Source receives 10,000 records; filter drops 1,000; sink writes 8,990; drop counter is 10.

1. Does the conservation equation hold?
2. If the sink writes 8,980, what must be investigated?
3. Why is inspecting output count alone insufficient?

### Exercise 7: partition skew

One partition holds 60% of the data while other partitions are nearly empty.

1. Which runtime symptoms might appear?
2. How should key distribution be tested?
3. Name two mitigations for skew.

### Exercise 8: reactive empty publisher

A publisher has zero items and completes normally.

1. Which signals must the subscriber receive?
2. Are there any `onNext` calls?
3. Why does empty completion differ from a pending subscription?

### Reference answers

- **Exercise 1:** Batch counts are `0, 1, 1, 1, 2, 2, 2, 3`. Partial trailing batches occur at `1, 3, 5, 7`, and `9` items. `8` tests exact divisibility; `9` tests adding one item beyond two full batches.
- **Exercise 2:** No. A query returning zero rows is a valid empty result; an unreachable database is an error. Emit an empty stream for zero rows; emit an error for connection failures.
- **Exercise 3:** Two full batches of 100 and one trailing batch of 37. Without flushing, the last 37 records are lost despite source completion.
- **Exercise 4:** `int` multiplication can overflow into negative/wrong offsets. Use `long` with `Math.multiplyExact`. Use `BigInteger` when domains genuinely exceed `Long.MAX_VALUE`.
- **Exercise 5:** Total retained items = 10,700; payload memory is roughly `10,700 × 2 KB = 21,400 KB`, about `20.9 MiB` (`1 MiB = 1,024 KiB`). Real memory is higher due to object headers, references, collections, buffers, allocator overhead, and copies. Shrink queues/batches, cap in-flight items, stream instead of buffering, or use more compact payload representations.
- **Exercise 6:** `10,000 = 8,990 + 1,000 + 10`, holds. If the sink writes 8,980, investigate the missing 10 records across pending items, rejections, failures, or mismatched metric snapshots. Output count alone misses duplicates offsetting missing records.
- **Exercise 7:** Straggler tasks, prolonged stages, and CPU/network/disk imbalance. Write key-skew tests and collect partition-size histograms. Mitigate via hot-key salting, pre-aggregation, or changing the partitioning strategy.
- **Exercise 8:** `onSubscribe` followed by `onComplete`; zero `onNext` calls. Empty completion is terminal success; a pending subscription has not terminated and may still emit items later.

## Summary

Boundary testing must include empty, singleton, just-below, exact-limit, and over-limit cases; for batches/pages, it must also cover multiple cycles and partial trailing batches. Empty, null, absent, error, and pending are distinct states requiring distinct contracts. Finite streams must flush trailing data and emit terminal signals exactly once. For large datasets, scaling record counts alone is not enough: verify streaming execution, bounded queues, batches, in-flight limits, byte budgets, partition skew, overflow, and sink behavior. Use `Math.addExact`/`multiplyExact` or `BigInteger` where numeric ranges demand it. Property-based and metamorphic tests compare outcomes across varying batch sizes, partition counts, and execution modes. Finally, reconcile inputs/outputs/filters/drops/rejections against conservation equations and measure memory/latency on representative workloads. Together, these checks catch off-by-one errors, dropped trailing data, duplicates, overflow, and unbounded memory growth before running at production scale.
