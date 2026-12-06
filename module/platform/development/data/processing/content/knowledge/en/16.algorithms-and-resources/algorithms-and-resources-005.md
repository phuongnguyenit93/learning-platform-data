# Spilling Intermediate Data to Disk When Exceeding Memory

> **Chapter:** Algorithms and Resources  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **spill** as moving intermediate data/state from RAM to external storage—typically disk—so a stage can keep processing within a defined memory budget.
2. Distinguish **input data**, **JVM heap memory**, **coordination buffers**, **temporary disk data**, and **committed results**; avoid treating spill as a silver bullet for every out-of-memory failure.
3. Describe the **external merge sort** algorithm: generating sorted runs, writing runs, performing multi-pass k-way merges, and bounding open file handles.
4. Implement Java 17 code to read files line-by-line, sort bounded chunks, write temporary runs, and merge in order without loading the whole input into a `List`.
5. Choose spill strategies for `groupBy`/aggregation, hash joins, or sort-merge joins; recognize when small-heap top-K avoids external sorting.
6. Design RAM/disk/I/O quotas, temporary file cleanup, backpressure, retries, data security, and correctness checks comparing in-memory vs spilled execution.

## 2. Where Does Spill Appear in a Pipeline?

Suppose a `DATA_PROCESSING` job reads 50 million transactions, filters `PAID`, groups by `customerId`, and sorts by total revenue. If written as:

```java
List<Payment> all = sourceStream.toList();
List<Payment> sorted = all.stream()
    .sorted(comparator)
    .toList();
```

memory scales with source record count, on top of intermediate objects and JVM buffers. If memory runs short, the process can suffer prolonged GC pauses or throw `OutOfMemoryError` before completing.

**Spill** offloads intermediate storage work to disk, for example:

- Sorting RAM-sized chunks, writing sorted **runs**, and merging those runs.
- When a `groupBy` state map grows too large, flushing partitions or local partial aggregates to disk for further processing or merging.
- In joins, hash-partitioning both sides into smaller partitions processed sequentially.
- In streaming engines, storing certain state via disk-capable state backends rather than keeping all keys on heap.

```mermaid
flowchart LR
    I[(Input)] --> P["Parse / validate / filter"]
    P --> M{"Intermediate data fits RAM budget?"}
    M -->|Yes| A["Process in RAM"]
    M -->|No| B["Chunk / partition / flush"]
    B --> T[(Temporary spill files)]
    T --> R["Merge / reduce / join"]
    A --> O["Finalize + reconcile"]
    R --> O
    O --> S[(Committed output)]
```

**A spill file is not final output**, nor is it automatically a recovery backup. It is intermediate data with its own lifecycle, format, resource budget, and cleanup policy.

## 3. Why "Exceeding Memory" Must Be Understood Accurately

A pipeline consumes memory in multiple areas:

| Resource Area | Examples | Solved by Spill Alone? |
|---|---|---|
| Java Heap | `ArrayList`, `HashMap`, record objects, strings, `BigDecimal` | **Can be reduced** by replacing full-retention structures with external algorithms |
| Input/output buffers | `BufferedReader`, decoders, page/batch buffers | Requires appropriate caps; huge single records remain dangerous |
| Group/join state | `Map<Key, Stats>`, build-side hash table | Can partition/spill; depends on algorithm properties |
| Async/I/O-waiting queues | Many requests/futures, queued write batches | Requires **backpressure and queue limits**, not just spill |
| Native/off-heap memory | Direct buffers, native libs, thread stacks | Heap spill does not guarantee resolution |
| Temp disk data | Run files, hash partitions, intermediate shuffle | Requires disk quotas, IOPS, and cleanup |
| OS cache | Page cache from file reads/writes | Can affect I/O; distinct from JVM heap |

For example, setting `-Xmx4g` does not mean the process uses only 4 GB of physical RAM. Total process memory includes thread stacks, direct buffers, metaspace, and more. Conversely, raising `-Xmx` will not fix a pipeline requiring `O(N)` state for N records when N keeps growing.

### Spill Should Trigger Before RAM Is Exhausted

In a healthy design, a stage **flushes proactively before hitting danger thresholds**, such as when:

- Estimated buffer bytes reach `memoryBudgetBytes`.
- Buffered rows reach `maxBufferedRows` **and** individual record sizes are bounded.
- Allocation metrics approach high-water marks, leaving headroom for merges, GC, and other tasks.

Waiting until `OutOfMemoryError` fires to try writing spill files is usually too late: creating objects, buffers, or error messages may fail for lack of memory.

## 4. Choose the Right Algorithm Before Deciding to Spill

| Processing Need | In-RAM Approach | Out-of-Core / Bounded-State Approach |
|---|---|---|
| Sort all N records | `List.sort` or `Stream.sorted` | **External merge sort** |
| Select top K with small K | `PriorityQueue` heap of size K | Usually no spill needed if K and elements are small |
| Group by key | `HashMap<Key, Stats>` | Partial aggregation, hash partition spill, or sort-based aggregation |
| Join two sets | Hash join with build side in RAM | Partitioned hash join, sort-merge join, batched lookup |
| Exact deduplication | `HashSet`/`LinkedHashMap` of seen keys | Hash partitioning, sort by key, disk/state store |
| Unbounded stream, growing state | Heap map | Bounded state backend, TTL, windows; optionally disk-backed state |

Do not use external sort on large data if you only need the **top 10** under a stable comparator: a top-K heap holds `O(K)` candidates while still scanning N records. Conversely, if a report requires **all N records ordered**, a size-K heap is insufficient.

**Spill never alters business definitions:** `filter`, `dedup`, `groupBy`, `join`, aggregation, and sorting must preserve identical input sets, comparators, tie-breakers, and states regardless of whether records live in RAM or temporary files.

## 5. External Merge Sort: Three Core Phases

A standard external sort algorithm has three phases:

1. **Run generation:** read up to B elements fitting RAM, sort them, and write them out as a sorted run.
2. **Multi-way merge:** open up to F runs simultaneously, use a min-heap holding the head element of each run, repeatedly extract the smallest element, and pull the next element from that same run.
3. **Multi-pass merge:** if initial runs exceed F, merge across multiple passes until one final run remains, then publish the output.

```mermaid
flowchart TD
    A[(Sequential input)] --> B["Chunk 1: sort in RAM"]
    A --> C["Chunk 2: sort in RAM"]
    A --> D["Chunk 3: sort in RAM"]
    B --> R1[(Run 1)]
    C --> R2[(Run 2)]
    D --> R3[(Run 3)]
    R1 --> M["Merge at most F runs"]
    R2 --> M
    M --> R12[(Run 1+2)]
    R12 --> M2["Merge next with Run 3"]
    R3 --> M2
    M2 --> O[(Sorted output)]
```

**Critical invariant:** every run must be sorted using **the exact same comparator**; merging by picking the smallest run head produces an ordered output sequence. When sorting on scores with many ties, include a **stable tie-breaker** so final order never depends on how chunks were split.

### Algorithmic Complexity

Let:

- `N`: record count;
- `B`: maximum records per chunk, paired with a per-record size cap;
- `R = ceil(N/B)`: number of initial runs;
- `F`: maximum runs opened simultaneously per merge (`F ≥ 2`).

Comparison time to build initial runs is roughly `O(N log B)`. Each merge pass takes roughly `O(N log F)` comparisons; merge pass count is roughly `ceil(log_F R)` when R > 1 and groups merge at full fan-in. Disk reads/writes occur across passes, so **I/O** typically dominates at large N.

Merge selector memory is roughly `O(F)` run heads plus I/O buffers, while chunk sorting holds `O(B)` records **by element count**. This alone is not a hard byte limit if record lengths can grow without bound.

## 6. Hand-Traced Multi-Run Example

A source has seven payment records in order:

```text
p-01|c-02|11.00
p-02|c-01|20.00
p-03|c-02|15.00
p-04|c-03|7.00
p-05|c-01|9.00
p-06|c-02|2.00
p-07|c-01|5.00
```

Requirement: **sort by `customerId` ascending; payments for the same customer preserve source encounter order**. To preserve order across chunks, each record is tagged with `ordinal`, its 0-based source position. The effective comparator is:

```text
ORDER BY customerId ASC, ordinal ASC
```

With a max chunk size of **3 records**, three runs are produced:

| Run | Data After In-Chunk Sort |
|---|---|
| 1 (ordinal 0–2) | `p-02@1(c-01)`, `p-01@0(c-02)`, `p-03@2(c-02)` |
| 2 (ordinal 3–5) | `p-05@4(c-01)`, `p-06@5(c-02)`, `p-04@3(c-03)` |
| 3 (ordinal 6) | `p-07@6(c-01)` |

If at most **F = 2 runs may merge at once**, pass 1 merges runs 1 and 2, carrying run 3 forward; pass 2 merges them into the final result:

```text
p-02@1(c-01), p-05@4(c-01), p-07@6(c-01),
p-01@0(c-02), p-03@2(c-02), p-06@5(c-02),
p-04@3(c-03)
```

Notice that within each customer group, order is **source-wide** `ordinal ASC`, not per-chunk order or thread write order. Sorting solely by `customerId` and breaking ties arbitrarily between runs could vary output across different chunking and merge schedules.

## 7. Complete Java 17 Example: Bounded Run Splitting and K-Way Merge

The program below demonstrates **external merge sort** over a UTF-8 file in simple `paymentId|customerId|amountUsd` format. It never loads the entire input into a `List`: it holds at most `maxRows` records per chunk and at most `fanIn` run heads in the min-heap on each merge pass.

**Simplified contract to focus on spill:** each line is at most 128 UTF-16 chars, with no `|` or newlines inside fields; `paymentId` matches `p-NN`, `customerId` matches `c-NN`; amount is a non-negative decimal with two fractional digits. This is **not** quoted/escaped CSV. Invalid records fail the stage rather than being silently dropped. `ordinal` is internal metadata solely to preserve order.

Save as `SpillMergeSortExample.java` and run on Java 17. `main` creates a small sample input; in real deployments, pass the actual source path and explicit resource budgets.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class SpillMergeSortExample {
    record Row(
        long ordinal,
        String paymentId,
        String customerId,
        BigDecimal amountUsd
    ) {}

    record Head(int readerIndex, Row row) {}

    private static final Comparator<Row> ORDER =
        Comparator.comparing(Row::customerId)
            .thenComparingLong(Row::ordinal);

    private static final Comparator<Head> HEAD_ORDER =
        Comparator.comparing(Head::row, ORDER)
            .thenComparingInt(Head::readerIndex);

    // Read at most maxChars per line to avoid unbounded line allocation.
    static String boundedLine(BufferedReader reader, int maxChars)
            throws IOException {
        StringBuilder text = new StringBuilder();
        int ch;
        while ((ch = reader.read()) != -1) {
            if (ch == '\n') {
                break;
            }
            if (text.length() >= maxChars) {
                throw new IOException("LINE_TOO_LONG");
            }
            text.append((char) ch);
        }
        if (ch == -1 && text.length() == 0) {
            return null;
        }
        if (text.length() > 0
                && text.charAt(text.length() - 1) == '\r') {
            text.setLength(text.length() - 1);
        }
        return text.toString();
    }

    static Row sourceRow(String line, long ordinal) {
        String[] fields = line.split("\\|", -1);
        if (fields.length != 3
                || !fields[0].matches("p-[0-9]{2}")
                || !fields[1].matches("c-[0-9]{2}")
                || !fields[2].matches(
                    "(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}")) {
            throw new IllegalArgumentException(
                "BAD_PAYMENT_AT_ORDINAL_" + ordinal
            );
        }
        return new Row(
            ordinal, fields[0], fields[1],
            new BigDecimal(fields[2])
        );
    }

    // Temp runs store ordinal so cross-chunk tie-breaking is preserved.
    static String encode(Row row) {
        return row.ordinal() + "|"
            + row.paymentId() + "|"
            + row.customerId() + "|"
            + row.amountUsd().toPlainString();
    }

    static Row decodeRun(String encoded) {
        int firstPipe = encoded.indexOf('|');
        if (firstPipe <= 0) {
            throw new IllegalArgumentException("INVALID_RUN_ROW");
        }
        long ordinal = Long.parseLong(
            encoded.substring(0, firstPipe)
        );
        return sourceRow(encoded.substring(firstPipe + 1), ordinal);
    }

    static Path flushRun(Path tempDir, List<Row> buffer)
            throws IOException {
        buffer.sort(ORDER);
        Path run = Files.createTempFile(
            tempDir, "run-", ".txt"
        );
        try (BufferedWriter writer = Files.newBufferedWriter(
                run, StandardCharsets.UTF_8)) {
            for (Row row : buffer) {
                writer.write(encode(row));
                writer.newLine();
            }
        }
        return run;
    }

    static void mergeRuns(List<Path> inputs, Path destination)
            throws IOException {
        List<BufferedReader> readers = new ArrayList<>();
        PriorityQueue<Head> heap =
            new PriorityQueue<>(HEAD_ORDER);
        try {
            for (Path input : inputs) {
                readers.add(Files.newBufferedReader(
                    input, StandardCharsets.UTF_8));
            }
            for (int i = 0; i < readers.size(); i++) {
                String line = boundedLine(readers.get(i), 128);
                if (line != null) {
                    heap.offer(new Head(i, decodeRun(line)));
                }
            }
            try (BufferedWriter writer = Files.newBufferedWriter(
                    destination, StandardCharsets.UTF_8)) {
                while (!heap.isEmpty()) {
                    Head head = heap.poll();
                    writer.write(encode(head.row()));
                    writer.newLine();
                    String nextLine = boundedLine(
                        readers.get(head.readerIndex()), 128);
                    if (nextLine != null) {
                        heap.offer(new Head(
                            head.readerIndex(), decodeRun(nextLine)
                        ));
                    }
                }
            }
        } finally {
            // Readers opened in a loop are closed in finally.
            for (BufferedReader reader : readers) {
                reader.close();
            }
        }
    }

    static void externalSort(
            Path input, Path output, int maxRows, int fanIn)
            throws IOException {
        if (maxRows < 1 || fanIn < 2) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }
        if (Files.exists(output)) {
            throw new IOException("OUTPUT_ALREADY_EXISTS");
        }
        Path tempDir = Files.createTempDirectory(
            output.toAbsolutePath().getParent(), "spill-"
        );
        try {
            List<Path> runs = new ArrayList<>();
            List<Row> buffer = new ArrayList<>(maxRows);
            try (BufferedReader reader = Files.newBufferedReader(
                    input, StandardCharsets.UTF_8)) {
                long ordinal = 0;
                String line;
                while ((line = boundedLine(reader, 128)) != null) {
                    buffer.add(sourceRow(line, ordinal));
                    ordinal = Math.incrementExact(ordinal);
                    if (buffer.size() == maxRows) {
                        runs.add(flushRun(tempDir, buffer));
                        buffer.clear();
                    }
                }
                if (!buffer.isEmpty()) {
                    runs.add(flushRun(tempDir, buffer));
                }
            }

            // Never open more than fanIn runs in any merge pass.
            while (runs.size() > 1) {
                List<Path> next = new ArrayList<>();
                for (int i = 0; i < runs.size(); i += fanIn) {
                    List<Path> group = runs.subList(
                        i, Math.min(i + fanIn, runs.size()));
                    if (group.size() == 1) {
                        next.add(group.get(0));
                        continue;
                    }
                    Path merged = Files.createTempFile(
                        tempDir, "merged-", ".txt");
                    mergeRuns(group, merged);
                    next.add(merged);
                    for (Path oldRun : group) {
                        Files.delete(oldRun);
                    }
                }
                runs = next;
            }

            Path finalRun = runs.isEmpty()
                ? Files.createTempFile(tempDir, "empty-", ".txt")
                : runs.get(0);
            Files.move(finalRun, output); // New output, does not yet exist.
        } finally {
            // Clean only the dedicated spill directory created by this call.
            try (DirectoryStream<Path> entries =
                    Files.newDirectoryStream(tempDir)) {
                for (Path entry : entries) {
                    Files.deleteIfExists(entry);
                }
            }
            Files.deleteIfExists(tempDir);
        }
    }

    public static void main(String[] args) throws IOException {
        Path demoDir = Files.createTempDirectory("spill-demo-");
        Path input = demoDir.resolve("input.txt");
        Path output = demoDir.resolve("sorted.txt");
        try {
            // Only main uses a small List to generate sample input.
            Files.write(input, List.of(
                "p-01|c-02|11.00",
                "p-02|c-01|20.00",
                "p-03|c-02|15.00",
                "p-04|c-03|7.00",
                "p-05|c-01|9.00",
                "p-06|c-02|2.00",
                "p-07|c-01|5.00"
            ), StandardCharsets.UTF_8);

            externalSort(input, output, 3, 2);
            try (BufferedReader reader = Files.newBufferedReader(
                    output, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println(line);
                }
            }
        } finally {
            Files.deleteIfExists(output);
            Files.deleteIfExists(input);
            Files.deleteIfExists(demoDir);
        }
    }
}
```

Expected output (first column is 0-based ordinal):

```text
1|p-02|c-01|20.00
4|p-05|c-01|9.00
6|p-07|c-01|5.00
0|p-01|c-02|11.00
2|p-03|c-02|15.00
5|p-06|c-02|2.00
3|p-04|c-03|7.00
```

### Limitations and Exact Meaning of the Example

- `boundedLine` bounds line length before allocating huge strings; `maxRows` bounds the number of `Row` objects in a chunk. Real applications still need a **byte budget** accounting for objects, strings, buffers, merge heaps, and JVM overhead, not just row counts.
- `ordinal` is a source-wide tie-breaker. Because of it, two records with the same `customerId` preserve exact encounter order across multiple merge passes.
- Each pass opens at most `fanIn` input files and one output file. `PriorityQueue` holds at most one `Head` per open run, never full run contents.
- Intermediate run files use their own `ordinal|paymentId|customerId|amount` format, so the decoder must not read them as the 3-column source format.
- Output is moved to the destination path **only after** merging completes. `Files.move` in this demo does not promise atomic publishing across all filesystems; production systems need atomic move/commit protocols or versioned output paths when consistency is required.
- Upon hitting `LINE_TOO_LONG`, malformed records, or disk errors, the example **fails the job** and cleans temp files. Real systems may quarantine bad rows with error codes while preserving reconciliation; never silently drop invalid lines and report success.
- The run path list (`List<Path>`) still grows with the number of runs, even though **records** are not kept in RAM. At extreme scale, a disk-backed manifest or tiered run-creation/merge strategy may be needed to bound metadata.
- This is a single-threaded example to illustrate correctness, not a production library complete with recovery journals, checksums, disk quotas, encryption, and exhaustive close-error handling.

## 8. Invariants Proving External Sort Is Correct

External sort may change **where records are stored**, yet must never alter their contents or multiplicities.

| Invariant | How to Check |
|---|---|
| **No lost records** | `recordsRead == recordsWritten` when all records are valid |
| **No duplicates** | Each ordinal appears exactly once in output |
| **Correct order** | Every adjacent output pair satisfies `ORDER.compare(a,b) <= 0` |
| **Stable tie-breaking** | Within the same customerId, ordinals strictly increase |
| **Unchanged values** | IDs, amounts, and source fields serialize/parse consistently |
| **Chunk-independent** | Varying `maxRows` and `fanIn` produces identical canonical output |
| **No corrupted publish on error** | New output is published only on success; temp files are reclaimed |

On small test sets, use `List.sort(ORDER)` as an **oracle** and compare every row and position against the external sort output. Also test datasets with many duplicate keys, empty data, a partial final chunk smaller than B, a single run, and multi-pass merges.

**Do not check only a checksum of total money**: losing a `+10` payment while duplicating another `+10` payment leaves the grand total unchanged. Verify row counts, IDs/ordinals, groups, and per-record values.

## 9. Spill for GroupBy and Aggregate: Partitioning by Key

Standard hash aggregation holds a `Map<Key, Stats>` in RAM. If distinct key count `U` is huge, state grows roughly `O(U)`, even when reading record-by-record.

One spill option is **partitioned aggregation**:

1. Choose partition count P and a stable hash function over the **normalized key**.
2. Scan the source, routing each record to a temp file for partition `hash(key) mod P` (or updating partials and flushing on threshold).
3. Process each partition separately in RAM: every record for **one key** must land in the same partition.
4. Aggregate `(sum,count)` per partition, emitting completed groups or partials for higher-level merging.
5. Reconcile all records and delete spill files once results commit.

```mermaid
flowchart LR
    S[(Source)] --> H["Hash partition by customerId"]
    H --> P0[(Spill partition 0)]
    H --> P1[(Spill partition 1)]
    H --> P2[(Spill partition 2)]
    P0 --> A0["groupBy + sum"]
    P1 --> A1["groupBy + sum"]
    P2 --> A2["groupBy + sum"]
    A0 --> O[(Keyed results)]
    A1 --> O
    A2 --> O
```

Suppose `customerId=c-01` appears 10 million times. Hash-partitioning by `customerId` sends all 10 million records into **the same partition**; this preserves correctness by co-locating matching keys, yet **does not cure skew**. You can apply partial aggregation before spilling, or split contributions across sub-shards and merge when the aggregation is associative.

### When One Partition Still Exceeds RAM

Never silently load that oversized partition onto the heap. Options:

- **Recursive partitioning:** split the partition further using another hash or level, ensuring identical keys eventually merge properly.
- **Sort-based aggregation:** external-sort records by key, then scan once to sum consecutive matching rows.
- **Disk-backed state:** use a memory-bounded structure/key-value store capable of spilling to disk.
- **Combiner:** collapse multiple records of the same key into partial `(sum,count)` early when operator semantics allow.

For `AVG`, each partial must hold `sum` and `count`, never just a rounded `avg`. For `COUNT(DISTINCT id)`, you cannot sum per-partition distinct counts if IDs can appear across partitions; partition by ID, union sets, or retain sufficient state.

## 10. Sort-Based Aggregation: Why a Sorted Run Shrinks State

If a large file has been external-sorted by `customerId`, all records for the same customer lie **contiguously**. A sequential aggregation then only holds state for the **current group**:

```text
currentCustomer = null
sum = 0; count = 0

for each row in sortedFile:
    if row.customerId != currentCustomer:
        emit(previousGroup) if present
        currentCustomer = row.customerId
        sum = 0; count = 0
    sum += row.amount
    count += 1

emit(lastGroup) if present
```

For `SUM/COUNT`, computation state needs just one key, one sum, and one counter, plus read/write buffers. However, **disk sorting cost still exists**, and an aggregate like `COUNT(DISTINCT otherField)` may require additional state depending on sort order and output requirements.

Do not confuse **sorting by customerId** with **sorting by amount**. Only when all records sharing the grouping key sit adjacent can the scan finalize and free state upon key transitions.

If the requirement is **revenue by day and customer**, the comparator must include both the **normalized day** and `customerId`; after sorting, the scan groups by that key pair. Never sort by locale-formatted date strings, which easily misorders dates.

## 11. Spill in Joins: Partitioning or Sort-Merge

For `orders JOIN customers` on `customerId`, a hash join builds a `HashMap` from the smaller side. If the build side is too large:

- **Partitioned hash join (grace hash join):** hash-partition **both sides** using the same key hash, then join each matching pair of partitions. If a pair is still too large, sub-partition or switch algorithms.
- **Sort-merge join:** external-sort both sides on the join key, then scan both sorted streams together to emit matches.
- **Batch/index lookup:** when the reference side has an index or batch lookup API, bound requests and buffers rather than forcing a full in-heap hash join.

```mermaid
flowchart LR
    O[(Orders)] --> HO["Partition by customerId"]
    C[(Customers)] --> HC["Partition by customerId"]
    HO --> O0[(Orders P0)]
    HC --> C0[(Customers P0)]
    O0 --> J["Join P0 in RAM or spill further"]
    C0 --> J
    J --> R[(Join output)]
```

**Join cardinality matters:** if one customer has 1,000 orders and the reference source has 10 profile rows for that key, an inner join can emit 10,000 rows. Spill handles intermediate data size; **it does not fix unintended one-to-many multiplication**. Join output can be many times larger than inputs; enforce matching rules and downstream resource limits.

**Sort-merge joins can also need large buffers** when both sides contain many rows sharing the same key (*duplicate-key group*). If that group does not fit in RAM, you must spill the active join group itself or pick another technique. Never claim "once external-sorted, joins always use O(1) RAM."

For `LEFT JOIN`, ordering and non-matching row emission must preserve `NULL` semantics; never filter prematurely and accidentally drop unmatched left rows.

## 12. Do Top-K and Deduplication Need Spill?

### Top-K

If you only need the **K largest elements** and K is tiny relative to N, you can keep a size-K `PriorityQueue` min-heap:

```java
// Idea: heap always holds at most the K best candidates.
// peek() is the weakest candidate currently in top K.
if (heap.size() < k) {
    heap.offer(item);
} else if (betterThan(item, heap.peek())) {
    heap.poll();
    heap.offer(item);
}
```

This is Java-style pseudocode with application-defined `heap`, `k`, and `betterThan`. When exactly K rows are required, K-sized memory is far smaller than external sorting. Yet if you need **full global ordering**, **top K across millions of groups**, or **top K over sliding windows with expiring candidates**, state can again become huge and require external storage.

### Exact Deduplication

To deduplicate exactly by `eventId`, a `HashSet` holding every seen ID can exceed RAM. Options:

- Hash-partition by ID and deduplicate each partition.
- External-sort by `eventId`, keeping one representative per duplicate group while scanning.
- Disk-backed key-value state with TTL/checkpoints.

If business logic requires **keeping the first record in encounter order**, temp files must carry `ordinal` or a sequence number to pick the right representative. Sorting by ID and emitting directly will not preserve **first-appearance order across IDs**; you must re-sort representatives by ordinal or design order-preserving state.

## 13. Temporary Memory, Disk Quotas, and I/O Strategy

Choosing a spill algorithm is not enough; you need an enforceable **resource budget**:

| Resource | What to Bound/Measure | Why |
|---|---|---|
| Chunk RAM | Estimated bytes and max records | Prevent OOM before flush |
| Reader/writer buffers | Buffer size per file | F concurrent readers multiply total buffer memory |
| File descriptors | `fanIn` + output + other files | OS limits open file handles |
| Temp disk space | Peak spill bytes, including old runs and new run during merge | Can exceed a single input copy |
| Throughput/IOPS | Disk write/read bytes/s, wait time | Spilling can severely slow the job |
| Concurrent tasks | Combined quota across jobs on a node | Multiple concurrent spilling tasks can fill the disk |
| Queues and retries | Pending chunks, queued write requests | If producer outpaces disk, RAM queue grows |
| File lifecycle | Paths, versions, TTL, cleanup | Prevent orphan files after crashes |

### Budgeting Disk Space

During a merge pass, **input runs** and the **merged output run** coexist until the merge completes. Thus peak disk usage is not just `size(input)`; it depends on pass count, when old runs are deleted, intermediate format, compression ratio, and final output.

For example, if input runs total 100 GB and you are writing a ~100 GB merged file before old runs can be deleted, peak space can be around **200 GB just for that pass's runs**, excluding source, final output, and overhead. This is a **budgeting model**, not a fixed limit across every engine.

Place temp directories on monitored, quota-enforced filesystems. Fast disks cut latency yet do not make disk I/O free; multiple merge passes read and write the same records repeatedly.

### Compression and Binary Formats

UTF-8 text is easy to inspect, yet incurs parse overhead and repeats field formatting. Binary or compressed temp files cut bytes written at the expense of CPU; design explicit schemas/versions, checksums, and retry compatibility. Never alter serialization across passes without round-trip verification.

**Do not casually use `ObjectOutputStream`/Java serialization** as a long-lived temp format or on untrusted files: it binds tightly to class versions and introduces untrusted-deserialization risks. Production engines should use controlled internal codecs or formats.

## 14. Disk-Full Errors, Crashes, and Temp File Cleanup

Real-world failure modes:

| Failure | Consequence | Proper Response |
|---|---|---|
| `No space left on device` | Cannot finish writing run or output | Fail job safely, preserve prior committed output, free unused temp files |
| Truncated temp file | Merge reads incomplete records | Verify length/checksums/counts, never report success |
| Permission denied | Cannot create/run/read files | Report configuration error; never "fall back" to unbounded memory |
| Process killed mid-merge | Incomplete input/output runs left behind | Remove orphan temp files or recover via manifest/commit protocol |
| Unclosed readers/writers | Exhausted file descriptors, locked files | `try-with-resources`, `finally`, open-file metrics |
| Task retry creates duplicate run | Two copies of data get merged | Track task attempts, consume only committed runs once |
| Slow disk or multi-job spill | Backlog grows, timeouts | Cap concurrency, apply backpressure, I/O quotas |

**A temp file that "finished writing" is not "durably committed"** in the face of crashes or power loss. Depending on required durability, you may need flushes, fsync, stateful manifests, same-filesystem atomic renames, and explicit recovery protocols. The Java example earlier illustrates only single-run read/write on the success path.

### File Naming and Deletion Rules

- Create isolated spill directories per `jobId/taskId/attemptId` with restricted permissions.
- Never delete a shared temp directory actively used by other tasks.
- Delete old runs only after the new merged run is fully written and validated per policy.
- For crashes bypassing `finally`, run manifest/TTL-based orphan cleanup targeting only attempts guaranteed no longer active.
- If a job resumes from checkpoints, never delete spill files referenced by active checkpoints; conversely, if spill is recomputable scratch, deleting and regenerating is simpler.

## 15. Security and Privacy of Spilled Data

Temp contents may hold `customerId`, amounts, reference records, or sensitive fields. Spilling data to disk can extend retention exposure compared to transient RAM.

Consider these requirements:

1. Use directories with permissions restricted to the job service account.
2. Apply disk or file encryption per organizational data policy.
3. Never write secrets, API tokens, or unneeded payloads into run files.
4. Set retention bounds and cleanup hooks for success, failure, and crash paths.
5. Avoid dumping full records with personal data into error logs needlessly.
6. When spill resides on shared volumes or object storage, define access controls, region, backup exclusions, and retention.

Never treat leftover spill files as a trusted source dataset without schema, version, checksum, and authorization checks.

## 16. Batch, Streaming, and Distributed: How Spill Behaves Differently

| Environment | Temp Data Form | What Must Be Managed |
|---|---|---|
| **Bounded batch** | Sort runs, hash partitions, join buffers, shuffle intermediates | Peak disk, multi-pass merges, checkpoints, file cleanup |
| **Streaming** | Keyed/window state, queues, durable/disk-backed state | Backpressure, watermarks, TTL, latency, state size, recovery |
| **Distributed** | Per-executor/task spill, shuffle spill, partial results | Skew, shared node disks, task retries, locality, cluster quotas |

### Streaming Cannot Simply "Sort All Then Merge"

An endless stream has no "EOF" moment to emit globally sorted results. Streaming sorting needs **bounded scopes** such as windows, watermark boundaries, or bounded batch ordering.

If `(customerId, windowId)` state grows too large, use a disk-backed state store with policy-driven TTL. Yet state spilling does not fix premature window closing, late events, or unbounded key growth.

### Backpressure Before Memory Runs Out

Suppose the source pushes 100,000 records/sec while spill writes handle 60,000 records/sec. Buffering the 40,000 records/sec gap in an unbounded queue exhausts memory until failure. Bound queues and throttle/pause upstream, shard load, or scale I/O; **never** use spill as an excuse for unbounded queues.

### Cluster Skew and Retries

A task handling a hot key can spill far more than peers, lengthening total job runtime regardless of worker count. Monitor `spillBytes` per task/partition and merge pass counts. When a task fails and retries, consume only one **committed** partial/output set—never merge both the failed attempt and the retried attempt. For `SUM`, doing so double-counts even when each run file is internally valid.

## 17. Verifying Correctness and Measuring Performance

### Minimum Invariants

1. `recordsInput = recordsRejected + recordsAccepted` per parse/validation scope.
2. For external sort over valid records, `recordsAccepted = recordsOutput`; no lost, duplicated, or fabricated records.
3. Output is sorted by the **exact same comparator** as the in-RAM plan, including tie-breakers.
4. Given identical inputs and contract, running with `maxRows = 2, 3, 10...` and `fanIn = 2, 3...` must emit identical canonical output.
5. A group aggregate produced via external sort or spill-hash must match a direct in-memory aggregate on small test sets.
6. Mid-run disk-full, codec, or chunk failures must never leave a report **marked or exposed as complete**.
7. After successful commit, unused spill files are cleaned; after crashes, an orphan cleanup policy exists.

### Test Matrix

| Test Case | Expectation |
|---|---|
| Empty input file | Produces empty output, no bogus runs or unexpected exceptions |
| Fewer rows than chunk size | Single run, properly ordered |
| Row count exact multiple of chunk | No superfluous empty runs |
| Final chunk has 1 row | That row still appears exactly once |
| Tied keys spanning multiple runs | `ordinal` preserves source encounter order |
| More runs than `fanIn` | Multi-pass merges execute without exceeding open-file limit |
| Oversized line or invalid amount | Rejected per contract; no published output |
| Very low disk space | Controlled failure; prior published output untouched |
| Truncated/corrupted run file | Caught via parser/count/checksum/verification |
| Task retry after writing partials | No duplicate aggregate contributions |
| Hash partition with extreme hot key | No OOM; switches to skew mitigation |
| Join with duplicate keys on both sides | Cardinality reconciled; spill drops no rows |
| Spill containing sensitive data | Permissions/retention/encryption enforced |

### Metrics to Collect

| Metric | What It Reveals |
|---|---|
| `inputRows`, `outputRows`, `rejectedRows` | Completeness and data quality |
| `spillBytesWritten`, `spillBytesRead` | Out-of-RAM I/O volume |
| `spillFileCount`, `mergePassCount` | Run/pass counts and file descriptor pressure |
| `peakChunkBytes`, `heapUsed`, `gcPause` | Whether RAM budgets are respected |
| `spillLatency`, `diskThroughput`, `diskFreeBytes` | Whether disk is the bottleneck |
| `openFileCount`, `taskConcurrency` | Risk of hitting OS/node limits |
| `queueDepth`, `upstreamLag`, `backpressureTime` | Whether source outpaces processing |
| `retries`, `orphanFiles`, `cleanupFailures` | Recovery health and file lifecycle |
| `resultChecksum`/`groupMismatchCount` | Equivalence against reference baseline |

Measure **total end-to-end runtime to final output**, not just memory. An algorithm that avoids OOM yet takes 24 hours of disk I/O may miss SLAs. For small sources, in-memory execution is simpler and faster; spill is a tool trading **memory cost** for **I/O and operational complexity** when needed.

## 18. Safe Spill Design Process

1. **Define required output:** full order, top K, groupBy, exact distinct, or join; specify comparators, keys, and error rules.
2. **Measure baseline:** heap, GC, key counts, intermediate sizes, skew, disk I/O, and record lengths.
3. **Select suitable algorithm:** external merge sort, partitioned aggregation/join, top-K heap, or disk-backed state; never spill out of habit.
4. **Set budgets:** chunk RAM bytes/rows, merge buffers, `fanIn`, max open files, temp disk quota, and task concurrency.
5. **Specify intermediate format:** schema/version, encoding, ordering/ordinal, CRC/checksum/count checks, and access permissions.
6. **Design failure handling:** disk full, truncated files, bad codecs, crashes, retries, and cleanup; never publish incomplete outputs as success.
7. **Preserve semantics:** valid inputs, no lost/dup rows, ordering/tie-breaking, group keys, sums/counts, and join cardinality.
8. **Implement publish/recovery:** versioned outputs, manifests/checkpoints, atomic commits where supported, temp file TTLs.
9. **Verify:** compare against in-RAM oracle on small sets; vary chunk/fan-in, inject faults, and observe metrics.
10. **Benchmark to tune:** steady RAM usage, spill bytes, merge passes, throughput, and latency; tune fan-in/chunk size to real hardware.

A complete design must answer: **"Which data gets spilled, when does it spill, how much stays in memory at once, how does merging remain accurate, and after failure can committed outputs still be served cleanly?"**

## 19. Applied Exercises

**Exercise 1 — Trace external sort.** Given 11 records with repeated `customerId` values, max chunk size 4 rows, and `fanIn = 2`, list the initial runs, merge passes, and open file counts per pass. Explain the tie-breaker needed to preserve source order within each customer.

**Exercise 2 — Java 17 verification.** Extend `SpillMergeSortExample` to run on the same input with `(maxRows, fanIn) = (2,2), (3,2), (4,3)`. Compare full outputs against `List.sort(ORDER)` on a small test set and verify each ordinal appears once. Add empty input and over-length line tests.

**Exercise 3 — Spill for groupBy.** A 20-million transaction source has 4 million distinct `customerId` values, while the aggregate map fits roughly 200,000 keys. Design hash partitioning and handling for an oversized partition. Explain why enlarging read chunks alone does not solve `groupBy` memory.

**Exercise 4 — Hash join vs sort-merge join.** `orders` is 100 GB and `customers` is 30 GB; worker memory is smaller than the build side. Compare partitioned hash join with external sort-merge join, focusing on fan-out when customers have multiple profile versions, temp disk space, and row-count reconciliation.

**Exercise 5 — Disk-full failure and retry.** During merge pass 2, disk runs out of space before writing a new run finishes. Describe which files must be kept, which deleted, and when output may be published. How do you ensure a retry does not merge both old and new task runs?

**Exercise 6 — Streaming/backpressure.** Source runs at 100,000 events/sec while spill sink writes 60,000 events/sec. Compute queue growth rate if unbounded, and design a bounded queue with backpressure. If the pipeline uses keyed state with TTL, why can TTL eviction alter deduplication outcomes?

**Exercise 7 — Security.** Design a spill directory for a pipeline holding `customerId` and payment data: permissions, encryption, max quota, success/crash cleanup, and orphan-file alerts. Explain why spill files must not serve as long-term source data.

### Key Takeaways

**Spill handles intermediate data exceeding RAM budgets via external storage, not every kind of system overload.** External merge sort writes memory-sized runs and merges across passes with bounded open files; groupBy/joins can partition or use disk-backed state; small top-K sometimes needs only a heap. Always enforce RAM/disk bounds, preserve keys and order, reconcile counts across passes, secure temp files, and design clean publish/recovery so pipeline results remain accurate and auditable.
