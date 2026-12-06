# Bounding Memory When Input Exceeds Available Capacity

> **Chapter:** Data Reading  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while solving state, time windows, load control, failures, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input data size**, **heap memory**, **off-heap memory**, and **actual process memory**; explain why reading a large file does not necessarily require memory equal to the file size.
2. Recognize Java operations that cause data to accumulate in memory: `readAllLines`, `toList`, `sorted`, `distinct`, `groupingBy`, certain join types, and unbounded buffers.
3. Design sequential reading, chunked processing, incremental aggregation, and immediate output writing with **provable memory bounds**.
4. Identify when **external sort**, **partition/spill**, or durable state is needed rather than merely increasing heap size.
5. Explain how **backpressure, time windows, checkpoints, partitioning**, and **cardinality control** impact memory in streaming or distributed processing.
6. Verify using datasets exceeding heap size, GC/heap/RSS metrics, record counts, reconciliation checks, and failure/recovery test cases.

## 2. The Problem: Can a File Larger Than RAM Be Read?

Suppose a system receives daily transaction data. The input file or file set is **80 GiB**, while the processing machine is allocated only **4 GiB of Java heap**. The task is to normalize records, filter out bad rows, group by account and transaction minute, and then write total amounts.

This **is entirely possible** if the pipeline does not have to hold the entire dataset simultaneously. A process reads small chunks from the file, updates required state, writes completed results, and continues reading.

However, one cannot conclude "line-by-line reading is always safe" because downstream steps might retain millions of keys, buffer all data to sort, load an entire join table, or spawn thousands of concurrent processing threads.

### 2.1. Distinguishing input size from retained memory

| Quantity | Meaning | Notes |
| --- | --- | --- |
| **File size** | Bytes on disk or object storage | Compressed CSV files can be much smaller than uncompressed data |
| **Decoded data size** | Strings, numbers, parsed structures | JSON/text creates many intermediate objects |
| **Heap** | Java object area managed by GC, capped via `-Xmx` | `-Xmx4g` does not mean the whole process uses at most 4 GiB |
| **Off-heap / native** | Direct buffers, thread stacks, JVM metadata, native libraries | Still counts toward total process memory |
| **RSS / container memory** | Actual memory the process/container consumes in its environment | May be capped lower than expected configuration totals |
| **Algorithmic state** | Data that must be remembered to solve the problem | A map of all unique keys can grow without bound |
| **Execution buffers** | Rows being read, batches, queues, write buffers, and partitions | Must have a maximum capacity or throttling mechanism |

An 80 GiB file read with a buffer of a few tens of KiB can flow through a pipeline using very little heap **if** the computation requires only bounded state. Conversely, a file of just a few hundred MiB can trigger `OutOfMemoryError` if converted into huge numbers of Java objects retained in maps or collectors.

**Why:** Java object sizes usually differ from on-disk representations. Numbers, timestamps, string keys, object headers, references, `HashMap` buckets, arrays, and intermediate objects all occupy space. Never treat "CSV file size" as a direct measure of required heap capacity.

### 2.2. The "memory depends on retained state" principle

Let:

- \(N\): number of input records.
- \(B\): maximum records held in one batch.
- \(K\): number of distinct group keys retained concurrently.
- \(W\): number of open time windows or processing sessions.
- \(Q\): number of records waiting in queues.
- \(C\): number of concurrent execution workers.

A conceptual estimate:

\[
M_{\text{heap}} \approx M_{\text{fixed}}+
M_{\text{batch}}(B,C)+M_{\text{state}}(K,W)+M_{\text{queue}}(Q)+M_{\text{transient}}.
\]

This is **not an exact byte-prediction formula**; individual object sizes and GC behavior depend on the JVM, data, and design. It simply emphasizes that total memory generally depends on **the number of items still retained**, not the number of records read from the start.

Examples:

- Computing **total record count**: updates a single counter, \(O(1)\) state.
- Computing **overall monetary sum**: a single accumulator, \(O(1)\), if records do not need to be retained for re-inspection.
- Computing **sums for 10 fixed accounts**: \(O(K)\), with \(K\le 10\).
- Computing **sums across all customer IDs** with no cap on customer count: \(O(K)\), where \(K\) can grow toward \(N\).
- **Exact deduplication of all `eventId`s** across arbitrary history: requires remembering encountered identifiers or relying on an out-of-memory store/state; does not become \(O(1)\) merely by using `forEach`.

## 3. APIs That Easily Fill the Heap

### 3.1. Reading the entire file before processing

Example unsuitable for inputs larger than heap:

~~~java
List<String> lines = Files.readAllLines(path);
long count = lines.stream().filter(line -> !line.isBlank()).count();
~~~

`Files.readAllLines` loads every line into a `List`; by the time `count()` runs, memory must already hold the entire input as strings.

For large data, prefer **incremental** reading:

~~~java
try (var reader = Files.newBufferedReader(path)) {
    String line;
    long count = 0;
    while ((line = reader.readLine()) != null) {
        if (!line.isBlank()) {
            count = Math.addExact(count, 1L);
        }
    }
    System.out.println(count);
}
~~~

This example keeps a single line per iteration, so business state is roughly \(O(1)\). However, `readLine()` **reads an entire line into a `String`**. If a source contains an abnormally long or corrupted line, that single line can still be huge. For untrusted data, bound record size or use a parser that rejects records exceeding a threshold.

### 3.2. `Files.lines` does not guarantee low memory for the entire pipeline

~~~java
// Usually incremental if downstream does not accumulate all records:
try (var lines = Files.lines(path)) {
    long count = lines.filter(s -> !s.isBlank()).count();
}

// The following operation can retain vast amounts of data:
try (var lines = Files.lines(path)) {
    List<String> all = lines.toList(); // holds entire input
}
~~~

`Files.lines` provides a `Stream<String>` backed by the file and must be closed with `try-with-resources`. It enables **lazy reading**, yet **source laziness does not dictate the memory footprint of the whole pipeline**.

| Stream API operation | How much must typically be kept? | Conditions to watch |
| --- | --- | --- |
| `filter`, `map`, `peek` | Usually element-by-element | Invoked functions must not accumulate or build unbounded caches |
| `forEach`, `count`, `reduce` with small accumulator | Can be near \(O(1)\) | Depends on accumulator type and side effects |
| `limit(n)` | Bounds output element count | Does not bound memory of blocking operations before it |
| `sorted()` | May need to retain elements to sort | Large sorts require external sort |
| `distinct()` | Usually retains set of seen values | Distinct count can approach input count |
| `collect(toList())`, `toList()` | Retains all output elements | Large outputs still fill heap |
| `collect(groupingBy(...))` | Retains structure across group keys | Total keys/groups and grouped values can be huge |
| `Collectors.joining` | Accumulates result string | Final string can be gigantic |
| `parallel()` | Multiple tasks, buffers, intermediate copies | Does not reduce memory; must control worker count and state |

The key test is **whether elements, keys, or buffers are retained until the end**. For example, `Files.lines(path).sorted().limit(10)` may still process and sort huge numbers of elements; do not expect `limit(10)` after `sorted` to protect the heap.

### 3.3. `flatMap`, joins, and data amplification

Suppose one order has 100 line items. `flatMap(order -> order.items().stream())` can generate 100 rows from one order. If joining each row against 20 reference records due to missing key or version predicates, the output can explode to 2,000 rows.

The data rate **after transformation** is what governs downstream buffer limits. Therefore, measure the ratio:

\[
\text{amplification}=\frac{\text{output records of stage}}{\text{input records of stage}}
\]

A pipeline that reads sequentially can still accumulate millions of records downstream if a join or explode operation multiplies record counts too rapidly.

## 4. Choosing Algorithms Within Memory Bounds

A useful classification is **streaming algorithms** (updating results record by record) versus **blocking algorithms** (requiring all or most of the data before emitting results).

| Task | Memory-bounded approach | Conditions / limitations |
| --- | --- | --- |
| Filter, normalize, cast types | Parse one record → validate → emit record | Must cap record size and queue counts |
| Global count / sum | `long` or overflow-checked accumulator | Do not retain all records |
| Average | Track sum and count | Handle overflow, precision, or exact numeric types |
| Min/max | Track a few values | If all tied records are needed, state can grow |
| Sum by key on **pre-sorted** data | Hold current group, flush on key change | Must guarantee ordering and data semantics |
| Sum by key on **unsorted** data | Partition/spill or external sort | In-heap `HashMap` is not inherently bounded |
| Exact distinct over full history | External sort, indexed key store, or durable state | Cannot track every seen key using just a counter |
| Join large table with small table | Streaming probe + hash of small table | Valid only if the small table truly fits in budget |
| Join two large tables | Sort-merge join or partitioned hash join | Needs disk and potentially multiple passes |
| Top-K | Priority heap of size K | Exact Top-K for a strictly ordered metric; K must be bounded |
| Exact median/quantile on unsorted data | External sort / out-of-core algorithm | Streaming approximations have declared error bounds |
| Time-windowed grouping | State for open windows, emit/evict per policy | Window/key cardinality and late events determine size |

**Caution with "approximate" results:** Bloom filters can test membership with less memory than a full key set, but they typically exhibit **false positives**; using one directly to drop transactions can discard legitimate transactions. HyperLogLog estimates distinct key counts without enumerating exact keys. Choose approximations only when the business permits them and error bounds are quantified.

## 5. Java 17 Example: Group-By Aggregation in Near-Constant Memory

### 5.1. Input data contract

We need to sum amounts by `accountId` and **transaction minute (UTC)**. A simple CSV file set has structure:

~~~csv
accountId,occurredAt,amountVnd
A,2026-11-29T10:00:05Z,100000
A,2026-11-29T10:00:59Z,150000
A,2026-11-29T10:01:06Z,70000
B,2026-11-29T10:00:10Z,40000
~~~

Example contract:

- Rows are **already sorted ascending by `(accountId, minuteStartUtc)`**; within the same group, seconds may vary.
- `accountId` is non-blank; `occurredAt` is an ISO-8601 timestamp with offset parsed as `Instant`; `amountVnd` is a non-negative integer VND amount. This learning example illustrates confirmed amounts without refunds.
- Each row represents a contribution **already deduplicated and version-resolved upstream**. The program does not resolve duplicate `eventId`s or mutated records on its own.
- This is simple CSV whose three fields contain no commas and no embedded newlines; it is **not a full CSV parser**. If the source supports quoted or multi-line fields, use a streaming CSV parser library with record-size limits.

### 5.2. Complete code

The program reads line by line with `BufferedReader` and holds only **the current group key + current group sum**. When the key changes, it writes the completed group to the output file immediately; if order decreases, the program halts to prevent incorrect results.

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;

public class BoundedGroupBy {
    record GroupKey(String accountId, Instant minuteStartUtc) {}

    record Row(GroupKey key, long amountVnd) {}

    private static final Comparator<GroupKey> KEY_ORDER =
        Comparator.comparing(GroupKey::accountId)
                  .thenComparing(GroupKey::minuteStartUtc);

    static Row parse(String line, long lineNo) {
        String[] fields = line.split(",", -1);
        if (fields.length != 3 || fields[0].isBlank()
                || fields[1].isBlank() || fields[2].isBlank()) {
            throw new IllegalArgumentException(
                "Invalid row at line " + lineNo
            );
        }

        Instant occurredAt = Instant.parse(fields[1]);
        long amount = Long.parseLong(fields[2]);
        if (amount < 0) {
            throw new IllegalArgumentException(
                "Negative amount at line " + lineNo
            );
        }

        return new Row(
            new GroupKey(
                fields[0],
                occurredAt.truncatedTo(ChronoUnit.MINUTES)
            ),
            amount
        );
    }

    static void writeGroup(
        BufferedWriter writer, GroupKey key, long sum
    ) throws IOException {
        writer.write(key.accountId()
                     + "," + key.minuteStartUtc() + "," + sum);
        writer.newLine();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: BoundedGroupBy <input.csv> <output.csv>"
            );
        }

        // Prevent overwriting the input file when opening writer.
        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);
        if (input.toAbsolutePath().normalize()
                 .equals(output.toAbsolutePath().normalize())
                || (Files.exists(output) && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "Input and output must be different files"
            );
        }

        try (
            BufferedReader reader =
                Files.newBufferedReader(input, StandardCharsets.UTF_8);
            BufferedWriter writer =
                Files.newBufferedWriter(output, StandardCharsets.UTF_8)
        ) {
            String header = reader.readLine();
            if (!"accountId,occurredAt,amountVnd".equals(header)) {
                throw new IllegalArgumentException("Unexpected CSV header");
            }

            writer.write("accountId,minuteStartUtc,totalVnd");
            writer.newLine();

            GroupKey current = null;
            long sum = 0L;
            long lineNo = 1L;
            String line;

            while ((line = reader.readLine()) != null) {
                lineNo = Math.addExact(lineNo, 1L);
                Row row = parse(line, lineNo);

                if (current != null
                        && KEY_ORDER.compare(row.key(), current) < 0) {
                    throw new IllegalArgumentException(
                        "Input is not sorted at line " + lineNo
                    );
                }

                if (current != null && !current.equals(row.key())) {
                    writeGroup(writer, current, sum);
                    sum = 0L;
                }

                current = row.key();
                sum = Math.addExact(sum, row.amountVnd());
            }

            if (current != null) {
                writeGroup(writer, current, sum);
            }
        }
    }
}
~~~

Output data:

~~~csv
accountId,minuteStartUtc,totalVnd
A,2026-11-29T10:00:00Z,250000
A,2026-11-29T10:01:00Z,70000
B,2026-11-29T10:00:00Z,40000
~~~

With this implementation, the program retains only:

- One read buffer and one write buffer; sizes are managed by the library and configuration.
- Small strings and arrays for the **currently parsed line**.
- One `GroupKey` and a `sum` variable for the **current group**.

Business memory is nearly \(O(1)\) with respect to input record count, **provided individual record sizes are bounded**. Execution time is roughly \(O(N)\), excluding the cost of producing sorted input. Reading 100 million lines does not cause `current` to grow into 100 million objects.

**Important:** the reader cannot sort input on its own. If data arrives in another order, run external sort or partition beforehand. Never remove the sort-order check and assume results are correct; a key reappearing after being flushed produces duplicate output rows for the same key.

### 5.3. Production hardening additions

The example is designed to highlight the algorithm, so production pipelines need additional safeguards:

1. **Record length limits:** `readLine()` can allocate a massive string for an abnormal line. Use a bounded record reader/parser with byte or character caps.
2. **Atomic output publishing:** the sample code could leave a partial output file if a parse error occurs midway. Write to a temporary file on the same filesystem, close/verify, and publish via an appropriate rename/move operation; handle environments lacking atomic move.
3. **Contextual error reporting:** depending on the contract, malformed records should be quarantined with line, source, and reason rather than aborting the whole job. If bad records are skipped, count and reconcile them.
4. **Monetary amounts and overflow:** `Math.addExact` catches `long` overflow; other domains may need `BigDecimal`/`BigInteger` or unit scaling per contract. Never sum money using `double` without controlling rounding error.
5. **Deduplicated source:** adding the same `eventId` twice double-counts. This algorithm solves **summing by pre-sorted keys**, not **cross-history uniqueness**.
6. **Multi-partition file sets:** ensure each key belongs to only one sorted stream, or add a key-merging pass across local outputs. You cannot arbitrarily concatenate independently sorted files and assume global order.
7. **Security and resource hygiene:** restrict accessible paths, write permissions, temp file retention, and disk consumption. Low heap usage does not mean a process cannot fill the disk.

## 6. When Data Is Unsorted: Chunk, Spill, and External Sort

A dataset of "transactions arriving over time" is rarely sorted by `(accountId, minuteStartUtc)`. In that case, grouping with an in-memory `HashMap` does not guarantee bounded memory because **the number of distinct keys can grow indefinitely**.

### 6.1. Chunking

A batch can be bounded to, say, **at most 10,000 records**, then read incrementally:

~~~text
read <= 10,000 records
    -> normalize, filter, transform within batch
    -> write intermediate results / update durable state
    -> release batch references
    -> read next batch
~~~

Memory is roughly \(O(B \cdot \text{recordSize})\) **if other steps do not retain records**. However, if each batch builds `Map<accountId, total>` and writes final output immediately, the same account may appear across multiple batches → **each batch emits a separate partial total**.

To produce accurate final totals, there must be a **key-merging phase**, an updatable state store, or pre-grouped/pre-sorted data as in Section 5.

Some systems size batches by **bytes** rather than record count when record sizes vary widely. Regardless of unit, cap maximum single-record size and concurrent batches.

### 6.2. External merge sort

For sorting datasets larger than RAM, a standard algorithm is **external merge sort**:

1. Read up to a budgeted amount of data (e.g., a few tens of MiB after parsing).
2. Sort the chunk in memory by `(accountId, minuteStartUtc)` and write it as a sorted **run** to disk.
3. Repeat until EOF; this may produce hundreds or thousands of runs.
4. **K-way merge:** open up to an allowed number of runs, keep the head element of each run in a priority queue, and repeatedly emit the smallest element.
5. You can **merge and group-by in one pass**: whenever the key changes, flush the completed group total.

~~~mermaid
flowchart LR
    I["Large input"] --> C["Split chunks within budget"]
    C --> S["Sort each chunk"]
    S --> R["Sorted runs on disk"]
    R --> M["K-way merge\nbounded buffers and heap"]
    M --> A["Aggregate by key"]
    A --> O["Output"]
~~~

Merge memory roughly depends on **chunk size, concurrently open runs, and buffers**, not total \(N\). If too many runs exist, merge across multiple passes; cap open file descriptors and provision temporary I/O capacity.

**Trade-off:** consumes extra disk space and read/write passes, yet avoids accumulating every record in heap. Sorting merely establishes ordering for the algorithm; temporary files must be cleaned up cleanly upon completion or failure.

### 6.3. Hash partitioning and spill to disk

To aggregate by `accountId`, input can be partitioned using a stable hash function on the key:

~~~text
partition = stableHash(accountId) mod P

input -> P partition files on disk
      -> read one partition
      -> group by accountId and minute
      -> write partition result
      -> merge / publish
~~~

Because the same `accountId` routes to the same partition (given the same hash version and P), the grouping scope per pass is reduced. However, **picking P=64 does not guarantee every partition fits in RAM**. If one partition remains too large or holds too many keys, use recursive partitioning, external sort, or a spill-capable state store.

Factors to check:

- **Skew / hot keys:** one ultra-high-frequency key can make a single partition slow even if total key count is low.
- **File handles and buffers:** never open unbounded output streams; use bounded handles or multi-pass writes.
- **Stable hashing:** changing the hash function or partition count across runs shifts data placement; keep versioned manifests for consistent backfills.
- **Temp disk:** normalized data can exceed compressed input sizes; verify quotas and headroom.
- **Oversized records:** even with partitioning, a single record exceeding the budget still needs special handling.

### 6.4. When to use an out-of-memory state store?

If a pipeline must track **tens of millions of `eventId`s**, an in-heap `HashSet<String>` can blow the budget. Options include:

- A **database with a unique key index** or idempotent upsert.
- An **embedded key-value store** supporting disk-backed large state and checkpoints, if permitted by the platform.
- Partition + sort followed by key-ordered deduplication.
- **TTL / dedup horizon** if the contract allows bounding the duplicate-detection window.

TTL is valid only when it is acceptable for events replayed past the retention horizon to appear as new or be caught elsewhere. Never silently turn an "exact all-history deduplication" requirement into "remember 24 hours" just to save RAM.

## 7. Joining Large Datasets Without Loading Both Sides

Joins are a common source of memory spikes, particularly when the **build side** of a hash join has too many keys or a many-to-many join causes output explosion.

### 7.1. Hash join when one side is small

Suppose a **50,000-product mapping table** fits in a map while the transaction file has 500 million rows. The mapping table can be loaded into memory, followed by a single streaming scan over transactions looking up by `sku`.

Memory is near \(O(M)\), where \(M\) is the mapping row count, **plus processing buffers**. Still, measure actual parsed heap size and guard against duplicate mapping keys; "50,000 rows" does not automatically fit in heap if each row holds a large payload.

### 7.2. When both sides are large

Two common families of techniques apply:

- **Sort-merge join:** both datasets are sorted by the join key, then traversed in lockstep; external sort can precede the join.
- **Partitioned hash join:** both sides are hash-partitioned on the same key, then each pair of partitions is joined; oversized partitions still require spilling or recursive partitioning.

If a key has 1 million rows on the left and 2 million rows on the right, a full many-to-many join produces **2 trillion pairs** for that key alone. No sequential reading trick eliminates the cost of writing all that output. Check **cardinality** and verify whether business logic truly needs every pair or only an aggregation.

### 7.3. Streaming joins and time-bounded state

In streaming, the two sides of a join may arrive at different times. To match corresponding events, the engine needs **pending state** for one or both sides. Without join window bounds, TTLs, or late-data policies, pending events can accumulate endlessly.

For example, joining `OrderCreated` with `PaymentCaptured` by `orderId` within 30 minutes of order creation requires defining **event time**, handling late payments, cancellations/adjustments, and state eviction timing. Watermarks measure event-time progress per policy; they **do not mathematically prove no older event will ever arrive**.

## 8. Backpressure: Preventing Queues from Growing Unboundedly

Memory can run out even with tiny records if **the source produces faster than downstream processes** and all waiting records sit in RAM.

Suppose a source delivers **10,000 records/second**, while downstream handles only **7,000 records/second**. An unbounded queue grows backlog at roughly **3,000 records/second**. After one minute, roughly **180,000 records** wait in memory, excluding processing state.

**Backpressure** is the mechanism of propagating slowdown signals upstream so the source does not emit data faster than downstream capacity over sustained periods.

### 8.1. Bounded queues in Java

Conceptual example for a producer-consumer pipeline:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

// Every worker shares a queue with an explicit max capacity.
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2_000);

// Producer: put() blocks when the queue is full.
// Appropriate only if the source can pause/slow down.
queue.put(record);

// Consumer: pulls when ready.
String nextRecord = queue.take();
process(nextRecord);
~~~

This is an **illustrative snippet**, not a complete program: `process`, error handling, worker shutdown, and `InterruptedException` handling are omitted.

A queue capacity of 2,000 only **bounds item count**, not byte consumption if individual items can be hundreds of MiB. Cap record sizes and account for total queues across workers; many small queues can still blow the budget when multiplied.

When a queue is full, choose behavior matching source semantics: block the producer, slow down `read`/`poll`, pause partitions, buffer durably to disk, or reject per contract. **Never silently drop financial events** just to relieve memory pressure.

### 8.2. Micro-batching does not cure throughput bottlenecks by itself

Micro-batching sets record-count or time thresholds for grouping batches. It only bounds **the size of a single execution** when configured properly. If processing one batch takes 10 seconds while the next batch fills in 5 seconds, backlog still grows.

For **batch**, limit concurrent jobs and partitions. For **streaming**, combine bounded buffers, checkpoints/state backends, source pausing, and consumer lag monitoring. For **distributed systems**, a single node can still OOM due to skew even when cluster resources sit idle elsewhere.

### 8.3. Time windows and state cleanup

Aggregating by `(accountId, minuteWindow)` holds state for active windows. With millions of accounts, failing to evict old windows causes unbounded state growth.

A clear policy must specify:

1. Whether **event time** or processing time assigns windows.
2. When preliminary vs. finalized results are emitted.
3. How long late data is accepted; which watermark or condition triggers eviction.
4. How updates arriving after eviction are handled: corrections, backfills, quarantine, or policy-driven drops.
5. Caps on key count, window count, state size, and how they are measured.

**Evicting too early** corrupts results; **retaining forever** exhausts resources. Rules must balance business requirements and observed latency distributions.

## 9. Memory in Distributed Pipelines

When data exceeds a single machine's capacity, it can be partitioned across workers. However, "20 workers with 4 GiB each" does not grant every operation a unified 80 GiB memory pool.

Each worker has its own heap, buffers, transient objects, caches, network buffers, and state. One worker may receive most hot keys while others sit nearly idle.

### 9.1. Data-exchange patterns that create memory pressure

| Stage | Risk | Control |
| --- | --- | --- |
| **Keyed shuffle** | Large network buffers, skewed partitions | Stable partitioning, spilling, skew mitigation |
| **High-cardinality group-by** | Group count scales with cardinality | Local pre-aggregation (combiners), partitioning, state backends |
| **Two-large-dataset join** | Copies of build table or result explosion | Cardinality checks, partitioned/sort-merge joins |
| **Window aggregation** | Many active windows and late arrivals | Watermarks, TTLs, and correction policies |
| **Checkpointing** | Large state snapshots, I/O and memory spikes | Incremental checkpoints where supported, tuned intervals |
| **High parallelism** | Each task maintains buffers, parsers, and queues | Budget per node rather than per task |

**Distribution does not replace proper algorithms.** Calling `collect(toList())` over the entire output back to a driver can still OOM the driver even when workers stay healthy.

### 9.2. Data correctness across spill, retry, and checkpoint

Spilling state to disk solves only part of the resource problem; the pipeline must still guarantee:

- **No lost records** across transfers between RAM, temp files, and sinks.
- **No double-counting** on retries or replays from prior offsets/checkpoints.
- **No unlawful overwrites** when overlapping batches/partitions emit results.
- **State recovery** before considering an offset processed.
- **Controlled temp-file cleanup** on job completion or failure.

Specifically, if outputs are written before the checkpoint commits, a batch may be reprocessed. Sinks need **idempotent** operations or transactions aligned with checkpoints so final totals do not double. "Exactly-once" internal engine state alone does not mean external APIs receive events once.

## 10. Setting a Realistic Memory Budget

A reliable design establishes a **budget** for the entire process instead of setting `-Xmx` equal to the container memory limit.

As an *illustration*, suppose a container has a **6 GiB** limit. Optimal settings cannot be deduced blindly; an initial plan might reserve space for:

| Component | Example budget | Rationale |
| --- | ---: | --- |
| Java heap | 3 GiB | Objects, state, collections, GC |
| Native/direct buffers, metaspace, thread stacks | 1 GiB | JVM and native library overhead |
| Caches, buffers, burst spikes, estimation error | 1 GiB | Headroom to absorb variance |
| Remaining operational headroom | 1 GiB | Avoid hitting hard container limits |
| **Total** | **6 GiB** | Budgeting illustration, **not a universal formula** |

**Note:** These figures merely illustrate leaving headroom; they are not ready-made production values. OS memory, page cache accounting, container limits, JVM versions, and workloads vary by environment. Temp disk, open file limits, and I/O capacity must also be provisioned separately.

Budget each component explicitly:

~~~text
heapBudget
  = parserBuffers
  + batchBuffersPerWorker * activeWorkers
  + queueBuffers
  + keyedState
  + joinState
  + outputBuffers
  + GC/temporary headroom
~~~

Measure using proper instrumentation: heap usage, GC logs/JFR, RSS/container memory, state size, queued record counts, spill size, and latency. Never rely solely on input file size or the JVM's "free memory" metric.

### 10.1. Worst-case estimation

Suppose a buffered parsed record averages **600 bytes**, with at most **10,000 records/batch**, running **8 concurrent batches**. Just the objects retained by those batches alone require roughly:

\[
600 \times 10{,}000 \times 8 = 48{,}000{,}000\ \text{bytes}
\]

That is about **45.8 MiB**, *excluding* list/queue structures, intermediate objects, state maps, shared strings, and GC overhead. If record sizes have a heavy tail, averages do not prove safety; measure **p95/p99, max allowed size**, and test adverse inputs.

Scaling from 8 workers to 64 while keeping the same batch settings multiplies this portion roughly eightfold. Consequently, **increasing parallelism can sometimes worsen out-of-memory failures**.

## 11. Testing and Verifying Memory Bounds

Never sign off based solely on a small test file succeeding. Prove both **data correctness** and **resource bounds** under realistic conditions.

| Scenario | Data correctness check | Resource check |
| --- | --- | --- |
| Sorted input many times larger than `-Xmx` | Exact groups and sums | Heap does not scale linearly with row count |
| Many rows sharing one key | Accurate cumulative sum | Does not buffer all rows for that key |
| Millions of distinct unsorted keys | Out-of-core partition/sort yields exact results | State/heap within budget; disk does not fill |
| Abnormally long line (hundreds of MiB) | Rejected/quarantined per contract | Parser does not allocate unboundedly |
| Invalid `amountVnd`, missing column, bad timestamp | Clear error, never silently miscalculated | Error queue does not grow unboundedly |
| Duplicate `eventId` or version updates | Exact dedup/correction policy applied | Bounded TTL state or out-of-heap store |
| Valid many-to-one vs. accidental many-to-many join | Totals not inflated by join | Amplification and buffers measured |
| Consumer crash after sink write, before checkpoint | Replay does not double-count | State recovered, temp files handled |
| Source rate exceeds processing rate | No data loss outside policy | Queues bounded, lag monitored |
| Hot key, one abnormally huge partition | Complete results | Skew detected and mitigated |
| Late data arriving after window closure | Corrected/quarantined per policy | State not retained forever |

### 11.1. Sample numbers for self-reconciliation

Using the four CSV rows from Section 5:

~~~text
Input: 4 data rows, all valid
A minute 10:00: 100000 + 150000 = 250000 VND
A minute 10:01: 70000 VND
B minute 10:00: 40000 VND

Input total  = 360000 VND
Output total = 250000 + 70000 + 40000 = 360000 VND
Output group count = 3
~~~

An important invariant:

\[
\sum_{\text{valid deduplicated records}}\text{amountVnd}
=
\sum_{\text{groups}}\text{totalVnd},
\]

provided **input and output share the same unit, event set, and no additional business filtering/adjustments occur**. If refunds or deltas exist, rewrite the invariant to match the KPI definition.

### 11.2. Meaningful benchmarking steps

1. Measure **heap/RSS before, during, and after the job**, including high-cardinality workloads.
2. Measure records/second, read/parse/transform/write times, inter-stage latency, and **GC pauses**.
3. Measure key/group/window counts in state, each queue's depth, temp file counts, and spill volume.
4. Repeat tests with sharply scaled input sizes **while keeping batch/queue/parallelism configs constant** to verify whether memory truly stays near constant in \(N\).
5. Inspect output files both on successful runs and mid-run failures; never publish an incomplete file as a completed result.

If the problem requires exact global sorting/joining/grouping without temp storage or off-heap state, **merely increasing buffer sizes will not solve the root cause**. Change the algorithm, narrow the business scope, or provision appropriate resources.

## 12. Self-Check Exercises

**Question 1.** A 40 GiB CSV file, 512 MiB heap. The program calls `Files.lines` followed by `collect(toList())`. Is it guaranteed not to exhaust heap?

**Answer:** No. `Files.lines` reads line by line, but the collector retains every line in a list. To bound memory, process incrementally without accumulating the entire dataset, or use out-of-core storage.

**Question 2.** A program reads 1,000-row batches, computes `Map<String, Long>` per-customer sums for each batch, and appends the map to an output file. Customer A appears in 20 batches. Is that file the final total yet?

**Answer:** Not necessarily. Up to 20 partial-sum rows for A may exist in the file. A key-merging step, state-store upsert, or pre-sorting is required to finalize each key.

**Question 3.** Why does `distinct()` on a virtually unbounded `Stream` not equate to a bounded-memory algorithm?

**Answer:** Exact deduplication typically requires remembering seen keys. If distinct keys are unbounded, state grows continuously. An external store, a dedup horizon, or an approved approximation is needed.

**Question 4.** Queue capacity is set to 2,000, yet the producer can push strings up to 50 MiB long. How much payload data can the queue theoretically hold?

**Answer:** Roughly **100,000 MiB** of payload if every element is 50 MiB, far exceeding typical heaps; in practice it fails long before filling. Counting elements is insufficient—bound bytes/record and total queues.

**Question 5.** A stream processor must retain both `OrderCreated` and `PaymentCaptured` to join on `orderId`. What must be decided so state does not grow forever?

**Hints:** Join key, wait timeout, event time, watermarks, late-event policy, TTL/eviction, checkpoints, unmatched record handling, and maximum state size.

**Question 6.** You externally sorted a file into small runs. Can you simultaneously open 5,000 runs to merge in a process with tight file-descriptor and RAM limits?

**Answer:** Never assume so. Each run needs file handles/buffers and corresponding priority queue entries. A **multi-pass merge** capping concurrently open runs may be required.

**Question 7.** A distributed processor has ample total cluster RAM, yet one partition receives 80% of events. Why can that node still run out of memory?

**Answer:** Node memory is not automatically pooled into one shared heap. The hot partition concentrates large state/queues on one worker; skew must be detected and mitigated via partitioning or aggregation strategies.

---

**Key Takeaway:** Inputs larger than RAM **are not** a blocker when implemented with **incremental reading, bounded state, partitioning, or disk spilling where required**. Evaluate the **entire pipeline** from read → normalize → filter → join → group → aggregate → write; a single unbounded collector, queue, or window can erase every benefit of sequential reading. Results are trustworthy only when **memory bounds, data correctness, and recoverability** are verified together.
