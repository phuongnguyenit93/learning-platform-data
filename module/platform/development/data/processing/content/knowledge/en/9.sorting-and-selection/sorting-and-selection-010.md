# Sorting Data Exceeding Memory via Partitioning and Merging

Suppose a pipeline must sort **300 million events** by occurrence timestamp before exporting a report or feeding a downstream stage. If the program loads every record into a `List` and calls `sort`, required RAM can far exceed a single machine's capacity. Buying more RAM is not the only answer: you can **split the data into memory-sized chunks, sort each chunk, and merge the sorted chunks**. This is the core idea behind **external merge sort**.

This lesson belongs to the **Sorting and Selection** chapter of the **DATA_PROCESSING** module. Within pipelines spanning normalization, filtering, transformation, grouping, joining, and aggregation, sorting supports ordered outputs, latest-record selection, data reconciliation, or preparing inputs for a **sort-merge join**. We will build a Java 17 example using Collections, `Comparator`, `PriorityQueue`, and the Stream API, then examine batch, streaming, and distributed applications—including state, time windows, backpressure, failures, and result verification.

## 1. Why Does In-RAM Sorting Have Limits?

In Java, sorting a finite in-memory list normally looks like:

```java
List<Event> events = loadAllEvents(); // Assumes everything fits in RAM.
events.sort(
    Comparator.comparing(Event::eventTime)
              .thenComparing(Event::eventId)
);
```

This makes sense **when the full dataset and sorting overhead fit in RAM**. With large datasets, however:

- Every record occupies not just raw file bytes, but Java object headers, `String`, `BigDecimal`, lists, references, and metadata.
- The garbage collector must track many objects; usable memory is also shared with buffers, join/group state, runtime structures, and concurrent tasks.
- Input data can be many times larger than RAM; even when it barely fits, buffering everything increases output latency and weakens crash recovery.

**Finite data can still be huge.** Conversely, continuous data—even at low throughput—has no natural end; you cannot wait to "read all events" before producing a global order.

Let:

- `N`: total number of records to sort in a finite job;
- `B`: maximum number of records that fit **safely** in one in-RAM chunk (illustrative; production budgets in bytes);
- `R = ceil(N / B)`: number of initial sorted chunks (*sorted runs*);
- `F`: maximum number of runs merged simultaneously (*merge fan-in*).

When `N > B`, we cannot hold all records in memory at once. We can, however, sort `B` records at a time and spill sorted runs to disk.

## 2. The External Merge Sort Algorithm

The algorithm has two main phases and may execute multiple merge passes.

### Phase A — Run Generation

1. Open the data source as a sequential stream; never call `readAllLines()` on large files.
2. Read up to the RAM budget; parse and normalize sort keys per contract.
3. Sort records in RAM using the shared `Comparator`.
4. Write sorted records to a **temporary run file** and release the chunk's memory.
5. Repeat until the bounded input finishes.

Example with `N=10` and RAM holding at most `B=4` records:

```text
Input:     8  3  9  1 | 7  2  5  6 | 4  0
Chunk 1:   8  3  9  1    -> run-1: 1  3  8  9
Chunk 2:   7  2  5  6    -> run-2: 2  5  6  7
Chunk 3:   4  0          -> run-3: 0  4
```

Each run is **internally sorted**, yet concatenating the runs does not yield global order. Run 3 still holds `0` despite sitting last in the input file.

### Phase B — Merging Sorted Runs (*k-way merge*)

Keep one current head record from each run. At each step:

1. Pick the smallest head record under `Comparator`.
2. Write that record to the output.
3. Read the next record **from the exact run just consumed**.
4. Repeat until all runs are exhausted.

We typically use a `PriorityQueue` (min-heap) to retrieve the smallest head in `O(log F)` operations instead of scanning all `F` runs every step.

```mermaid
flowchart TB
    I["Very large input file"] --> S["Read RAM-sized chunks"]
    S --> A["Sort in RAM, write run A"]
    S --> B["Sort in RAM, write run B"]
    S --> C["Sort in RAM, write run C"]
    A --> Q["PriorityQueue holds each run's head"]
    B --> Q
    C --> Q
    Q --> M["Emit smallest, refill from that run"]
    M --> O["Globally sorted output file"]
```

With the three example runs, merging produces:

```text
run-1: 1 3 8 9
run-2: 2 5 6 7
run-3: 0 4

Output: 0 1 2 3 4 5 6 7 8 9
```

**Keep only one head per run in RAM**, never loading entire runs. If `F` is smaller than total run count `R`, merge in grouped passes.

## 3. When Run Count Exceeds Open-File Limits

A machine cannot arbitrarily open thousands or millions of files at once: **file descriptors/handles**, buffers, bandwidth, and I/O operations are bounded. Choose `F` to cap how many runs merge per pass.

Suppose `R=9`, `F=3`:

```text
Pass 0 (sorted runs):
   r1 r2 r3 | r4 r5 r6 | r7 r8 r9

Pass 1:
   merge(r1,r2,r3) -> m1
   merge(r4,r5,r6) -> m2
   merge(r7,r8,r9) -> m3

Pass 2:
   merge(m1,m2,m3) -> sorted-output
```

For `R > 1`, the number of merge passes in the balanced case is roughly:

\[
P = \left\lceil \log_F(R) \right\rceil, \qquad F \ge 2.
\]

In each merge pass, data is typically **read once and written once**; initial run generation also reads the source and writes runs. Assuming roughly uniform record sizes, total data transferred through storage is approximately `2N(1+P)` record transfers (excluding metadata, caching, compression, and final file move/rename). If some groups contain only one run, actual writes can be slightly lower.

| Factor | Impact |
| --- | --- |
| **Chunk size `B`** | Larger `B` reduces run count, but increases RAM demand |
| **Fan-in `F`** | Larger `F` reduces merge passes, but needs more open files, buffers, and heap entries |
| **Sequential I/O** | Generally utilizes disks better than random access on large volumes |
| **Run format** | Compression cuts I/O at higher CPU cost; binary formats reduce parsing overhead |
| **Record size** | Large records make "at most X records" budgets unstable |
| **Free memory** | Must leave headroom for JVM, GC, page cache, heap, and pipeline state |

**Note:** defining `B` by record count aids teaching. In production, one record can be thousands of times larger than another; size chunks by **actual or safely estimated bytes**, capping single-record and buffer sizes.

### Complexity

- **Run generation:** `R` in-RAM sorts, totaling roughly `O(N log B)` comparisons when each run holds at most `B` records.
- **Merging:** each pass performs `O(N log F)` comparisons via heap; total merge comparison cost is `O(P N log F)`.
- **RAM:** roughly `O(B + F)` records plus read/write buffers, heap, objects, and metadata—**does not grow linearly with `N`** once chunk size is bounded.
- **Temp storage:** needs space for runs and intermediate outputs; during multi-pass merges, peak space reaches roughly the sum of input runs **plus** output runs. Never assume temporary disk needs only a tiny fraction of input size.

Real-world optimization usually targets **disk I/O passes and memory layout**, not just comparison counts.

## 4. Define the Ordering Before Writing Code

Sorting algorithmically right with the **wrong keys** produces business-wrong data. For payment events, requirements might specify:

```text
ORDER BY eventTime ASC, eventId ASC, originalSequence ASC
```

Where:

- `eventTime` is an `Instant` parsed from offset timestamps. Sorting raw timestamp strings can misorder `2026-11-29T00:05:00+07:00` relative to UTC strings of the same instant.
- `eventId` acts as a secondary key for deterministic total order under code conventions.
- `originalSequence` is the record's position in the **pinned input snapshot**, preserving original order when both preceding keys tie.

| Data | Canonical UTC `eventTime` | `eventId` | Final key |
| --- | --- | --- | --- |
| `2026-11-29T00:01:00+07:00` | `2026-11-28T17:01:00Z` | `E2` | `seq=2` |
| `2026-11-28T17:01:00Z` | `2026-11-28T17:01:00Z` | `E1` | `seq=4` |
| `2026-11-29T00:01:00+07:00` | `2026-11-28T17:01:00Z` | `E2` | `seq=9` |

Sorting by `Instant` then `eventId` yields **`E1(seq=4)`, `E2(seq=2)`, `E2(seq=9)`**. The `seq` field ensures the later arrival remains after the earlier one when both business keys match.

### Comparator Must Be Consistent Across Both Phases

A critical requirement:

> Every run and every merge pass must use the **exact same comparison order**, including rules for `null`, casing, locale, numeric types, timezones, and tie-breaking.

If runs are sorted by timestamp yet merged by `eventId`, the precondition "every run is sorted under the same comparator" breaks and merge output **is no longer guaranteed sorted**.

Comparators must be transitive and data-consistent. Never subtract `long` values like `a.timestamp - b.timestamp` due to overflow; use `Long.compare`, `Instant.compareTo`, or type-safe comparator chains. Never rely on `HashMap` iteration order or thread progress to determine business order.

### Stable Sorting and Duplicate Records

**Stable sorting** preserves relative order of records with equal comparison keys. If runs are stably sorted yet merging picks arbitrarily among tied runs, the overall pipeline still loses stability. A simple batch solution is adding **`originalSequence`** to the comparator, making order deterministic across multiple runs.

**Sorting is not deduplication.** Two deliveries of the same `eventId` remain present after sorting. To deduplicate by `eventId`, establish a dedicated contract for ID scope, same-ID conflicts, record revisions, and survivor selection. When the primary sort key is time, **two records with the same `eventId` and different timestamps may not sit adjacent**; checking only the previous record will not deduplicate safely.

## 5. Java 17: Multi-Pass External Merge Sort Program

The standalone example below:

1. Creates a sample TSV file with **9 unsorted records**.
2. Reads line by line, holding at most **3 records** per run.
3. Writes sorted runs to temporary UTF-8 files.
4. Merges at most **2 runs at a time** via `PriorityQueue`, forcing multiple merge passes.
5. Prints sorted output and cleans up generated demo files.

Here the input file has three tab-separated columns:

```text
eventId<TAB>eventTimeISOWithOffset<TAB>amountVnd
```

This illustrative format **forbids tabs/newlines inside fields** and requires `eventId` to be alphanumeric/hyphenated. For real CSV/JSON/Avro/Parquet, use proper parsers; never split on commas if fields can be quoted. Temporary runs also persist source sequence numbers to maintain a total order:

```text
sequence<TAB>eventId<TAB>canonicalInstant<TAB>amountVnd
```

### Complete Source Code

Save as `ExternalMergeSortDemo.java` to run:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.stream.Stream;

public class ExternalMergeSortDemo {
    record Event(long sequence, String eventId,
                 Instant eventTime, BigDecimal amountVnd) {}
    record Head(Event event, int readerIndex) {}

    static final Comparator<Event> ORDER =
        Comparator.comparing(Event::eventTime)
            .thenComparing(Event::eventId)
            .thenComparingLong(Event::sequence);

    static Event parseInput(String line, long sequence) {
        String[] fields = line.split("\t", -1);
        if (fields.length != 3
                || !fields[0].matches("[A-Za-z0-9-]+")
                || !fields[2].matches("[0-9]+")) {
            throw new IllegalArgumentException(
                "INVALID_INPUT at line " + sequence);
        }
        try {
            return new Event(
                sequence,
                fields[0],
                OffsetDateTime.parse(fields[1]).toInstant(),
                new BigDecimal(fields[2])
            );
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "INVALID_TIMESTAMP_OR_AMOUNT at line " + sequence, ex);
        }
    }

    // Runs store UTC timestamps and sequence so order never relies on filenames.
    static String encode(Event event) {
        return event.sequence() + "\t" + event.eventId() + "\t"
            + event.eventTime() + "\t" + event.amountVnd().toPlainString();
    }

    static Event decode(String line) {
        String[] fields = line.split("\t", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("CORRUPT_RUN_RECORD");
        }
        return new Event(
            Long.parseLong(fields[0]), fields[1],
            Instant.parse(fields[2]), new BigDecimal(fields[3])
        );
    }

    // Step 1: sort up to maxRecordsPerRun records at a time and spill to disk.
    static Path writeSortedRun(List<Event> chunk, Path tempDir)
            throws IOException {
        chunk.sort(ORDER);
        Path run = Files.createTempFile(tempDir, "run-", ".tsv");
        try (BufferedWriter out =
                Files.newBufferedWriter(run, StandardCharsets.UTF_8)) {
            for (Event event : chunk) {
                out.write(encode(event));
                out.newLine();
            }
        }
        return run;
    }

    static List<Path> createRuns(
            Path input, Path tempDir, int maxRecordsPerRun)
            throws IOException {
        List<Path> runs = new ArrayList<>();
        List<Event> chunk = new ArrayList<>(maxRecordsPerRun);
        long sequence = 0;

        try (BufferedReader in =
                Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = in.readLine()) != null) {
                sequence++;
                chunk.add(parseInput(line, sequence));
                if (chunk.size() >= maxRecordsPerRun) {
                    runs.add(writeSortedRun(chunk, tempDir));
                    chunk.clear();
                }
            }
        }

        if (!chunk.isEmpty()) {
            runs.add(writeSortedRun(chunk, tempDir));
        }
        return runs;
    }

    // Step 2: keep only each run's head in a min-heap; never load whole runs into RAM.
    static Path mergeRuns(List<Path> group, Path tempDir)
            throws IOException {
        Path merged = Files.createTempFile(tempDir, "merged-", ".tsv");
        List<BufferedReader> readers = new ArrayList<>();
        PriorityQueue<Head> heap = new PriorityQueue<>(
            Comparator.comparing(Head::event, ORDER)
                      .thenComparingInt(Head::readerIndex)
        );

        try (BufferedWriter out =
                Files.newBufferedWriter(merged, StandardCharsets.UTF_8)) {
            for (int index = 0; index < group.size(); index++) {
                BufferedReader reader = Files.newBufferedReader(
                    group.get(index), StandardCharsets.UTF_8);
                readers.add(reader);
                String first = reader.readLine();
                if (first != null) {
                    heap.add(new Head(decode(first), index));
                }
            }

            while (!heap.isEmpty()) {
                Head smallest = heap.remove();
                out.write(encode(smallest.event()));
                out.newLine();

                BufferedReader source = readers.get(smallest.readerIndex());
                String next = source.readLine();
                if (next != null) {
                    heap.add(new Head(
                        decode(next), smallest.readerIndex()));
                }
            }
        } finally {
            for (BufferedReader reader : readers) {
                reader.close();
            }
        }
        return merged;
    }

    static void externalSort(Path input, Path output, Path tempDir,
                             int maxRecordsPerRun, int fanIn)
            throws IOException {
        if (maxRecordsPerRun < 1 || fanIn < 2) {
            throw new IllegalArgumentException("INVALID_LIMITS");
        }
        List<Path> runs = createRuns(input, tempDir, maxRecordsPerRun);

        if (runs.isEmpty()) {
            try (BufferedWriter out =
                    Files.newBufferedWriter(output, StandardCharsets.UTF_8)) {
                // Empty source -> empty output.
            }
            return;
        }

        while (runs.size() > 1) {
            List<Path> nextPass = new ArrayList<>();
            for (int start = 0; start < runs.size(); start += fanIn) {
                int end = Math.min(start + fanIn, runs.size());
                List<Path> group = runs.subList(start, end);
                if (group.size() == 1) {
                    nextPass.add(group.get(0)); // No need to copy.
                } else {
                    Path merged = mergeRuns(group, tempDir);
                    nextPass.add(merged);
                    for (Path oldRun : group) {
                        Files.delete(oldRun); // Delete only after merge succeeds.
                    }
                }
            }
            runs = nextPass;
        }
        Files.move(runs.get(0), output,
            StandardCopyOption.REPLACE_EXISTING);
    }

    public static void main(String[] args) throws IOException {
        Path tempDir = Files.createTempDirectory("sort-demo-");
        try {
            Path input = tempDir.resolve("input.tsv");
            Path output = tempDir.resolve("sorted.tsv");
            Files.write(input, List.of(
                "E7\t2026-11-28T17:09:00Z\t70000",
                "E2\t2026-11-29T00:01:00+07:00\t20000",
                "E4\t2026-11-28T17:05:00Z\t40000",
                "E1\t2026-11-29T00:01:00+07:00\t10000",
                "E6\t2026-11-28T16:59:00Z\t60000",
                "E3\t2026-11-28T17:05:00Z\t30000",
                "E5\t2026-11-28T17:07:00Z\t50000",
                "E8\t2026-11-28T17:09:00Z\t80000",
                "E2\t2026-11-29T00:01:00+07:00\t20000"
            ), StandardCharsets.UTF_8);

            // 9 records, each run <= 3; merge only two runs at a time.
            externalSort(input, output, tempDir, 3, 2);
            try (BufferedReader in =
                    Files.newBufferedReader(output, StandardCharsets.UTF_8)) {
                String line;
                while ((line = in.readLine()) != null) {
                    System.out.println(line);
                }
            }
        } finally {
            // Delete only files inside the demo's own directory.
            try (Stream<Path> files = Files.list(tempDir)) {
                for (Path file : files.toList()) {
                    Files.deleteIfExists(file);
                }
            }
            Files.deleteIfExists(tempDir);
        }
    }
}
```

Run with Java 17:

```text
javac ExternalMergeSortDemo.java
java ExternalMergeSortDemo
```

Expected output; the first column is `originalSequence`, and all timestamps are normalized to UTC:

```text
5	E6	2026-11-28T16:59:00Z	60000
4	E1	2026-11-28T17:01:00Z	10000
2	E2	2026-11-28T17:01:00Z	20000
9	E2	2026-11-28T17:01:00Z	20000
6	E3	2026-11-28T17:05:00Z	30000
3	E4	2026-11-28T17:05:00Z	40000
7	E5	2026-11-28T17:07:00Z	50000
1	E7	2026-11-28T17:09:00Z	70000
8	E8	2026-11-28T17:09:00Z	80000
```

Because `maxRecordsPerRun=3`, the program creates three initial runs; because `fanIn=2`, the first merge pass leaves two runs, and the next pass produces one final file. **No matter how large the input grows**, the read loop never holds the entire source in RAM. Still, this remains a simplified example: bounded by **record count** rather than bytes, and temporary TSV files re-parse into objects on each merge.

### Limitations of the Demo Program

- **Bad records:** the example halts on invalid schema/timestamp/amount input. Production can route malformed records to quarantine with `sourceRef`/reason codes, while reconciling rejected counts; never silently `continue`.
- **Durability:** the example omits checkpoints, run manifests, `fsync`, checksums, atomic publishing, and crash recovery. On failure, partial runs are temporary artifacts needing orchestrator cleanup or recovery.
- **Output:** `Files.move(..., REPLACE_EXISTING)` is **not inherently atomic across all filesystems**. Production should write to staging, verify fully, publish via atomic rename or supported manifest/transaction, and only then mark the job complete.
- **RAM management:** `new ArrayList<>(maxRecordsPerRun)` can over-allocate if misconfigured; enforce byte limits, max line size, record caps, and heap budgets in real applications.
- **Resource management:** closing multiple readers and deleting temp files here is instructional; production needs safe close-error handling, temp-file cleanup policies, disk-quota limits, `fanIn` sizing against free file handles, and I/O telemetry.
- **Format and encoding:** the example handles only simple TSV without quoting/escaping, schema versions, compression, or wide schemas. `originalSequence` applies to a single snapshot; across multiple partitions, design a deterministic tie key from source/partition/offset if needed.

## 6. Verifying Order and Data Conservation

"Threw no exception" does not prove an external sort is right. A sort must conserve the **record multiset (including multiplicities)** and satisfy ordering.

### Run-Generation Invariants

In every written run, records must be non-decreasing under `Comparator`:

```text
for every adjacent pair (run[i-1], run[i]):
    comparator(run[i-1], run[i]) <= 0
```

Total records across all runs must equal the number of **accepted** input records:

```text
inputReceived = accepted + rejected + duplicateDelivery
sum(count(run)) = accepted
```

That equation holds only if the pipeline deduplicates before sorting and the three branches are mutually exclusive. **For the example code**, there is no deduplication or quarantine step, so `sum(count(run)) = inputReceived = 9`; both deliveries of `E2` appear in the output.

### Merge Invariants

Every merge of `F` runs must:

- Preserve the **exact record counts and values** of the input runs; drop none, invent none.
- Guarantee non-decreasing order under the **same `Comparator`** used in run generation.
- Never consume a run's second element ahead of its first element.
- Never use key equality to **drop records** unless the contract specifies distinct/dedup semantics.

For the final output, assert:

```text
count(sortedOutput) = count(acceptedInput)
isNonDecreasing(sortedOutput, comparator) = true
multiset(sortedOutput) = multiset(acceptedInput)
```

Here *multiset* is a collection preserving **multiplicity**, unlike a standard `Set`. Checking counts and order alone is insufficient: a buggy implementation can drop one record and duplicate another while keeping total count unchanged. Use set checksums or full multiset comparisons in finite test suites, bearing in mind hashes are not absolute proof against every form of corruption or tampering.

### Recommended Edge-Case Tests

| Scenario | What must hold |
| --- | --- |
| Empty input | Empty output, no errors from zero runs |
| Single record | Output matches input per serialization rules |
| Record count equal to `B`, `B+1`, `F*B+1` | No trailing lines lost; right number of merge passes |
| All records share same timestamp | Tie-breaker ensures deterministic output |
| Timestamps with differing offsets for same `Instant` | Sorted by normalized instant, not raw string |
| Exact duplicate records | Both kept unless contract specifies deduplication |
| Same ID events with differing timestamps | Never assume the two records sit adjacent |
| Truncated or corrupt temp file | Detected via parse/checksum/count; never publish incomplete output |
| Disk full, write error, or power loss | Never mark job succeeded before output is verified |
| Config `fanIn=1` or `B=0` | Reject configuration instead of looping forever |

## 7. Placing External Sort in a Data Processing Pipeline

External sort rarely stands alone. Many systems combine it with other stages:

```mermaid
flowchart LR
    A["Finite raw input"] --> B["Normalize and validate"]
    B -->|Valid| C["Filter / map / join per contract"]
    B -->|Invalid| Q["Quarantine + audit"]
    C --> D["Generate sorted runs on disk"]
    D --> E["K-way merge"]
    E --> F["Group, select, reconcile, or export"]
```

### 7.1. Filter Before or After Sorting?

If a simple filter does not alter sort keys and can run safely before sorting (such as taking only `PAID` transactions), **filtering first** reduces bytes written to disk. Still, separate:

- **Malformed records:** invalid schema or unparseable time; need reason codes and quarantine.
- **Valid records excluded by business rule:** e.g., `CANCELLED`, tracked separately.
- **Included records:** enter runs and merges.

Never use `filter` to drop hard-to-parse rows silently and treat the remaining runs as "the whole source." Reconcile:

```text
received = includedByRule + excludedByRule + rejected + duplicateDeliveries
```

This holds only when branches are **mutually exclusive over the same scope** and deduplication is counted properly. If a `PENDING` branch exists, include it in the equation.

### 7.2. Sorting Before Join or Group Can Pay Off

Several operations leverage pre-sorted data:

- **Sort-merge join:** sort both inputs on the same **join key**, then scan conditionally to match. When keys are non-unique, handle **multiplicity** properly; joins can emit multiple rows per input record.
- **Streaming aggregation on group-key-sorted input:** whenever the group key changes, finalize the prior group and emit without keeping a `Map` of all groups—provided input is finite and group order is guaranteed.
- **Key-based deduplication:** when sorted by the dedup key, matching-key records sit adjacent; when sorted by another key, adjacency does not hold.
- **Top-K:** if only the K largest records by a metric are needed, a K-sized heap can beat full sorting with `O(K)` memory and `O(N log K)` time when `K` is small. Top-K does not replace outputting **all** records in order.

This Stream API snippet suits only small datasets or already-bounded scopes:

```java
List<String> ids = List.of("E3", "E1", "E2");
List<String> sortedIds = ids.stream()
    .sorted()
    .toList();
// ["E1", "E2", "E3"]
```

`Stream.sorted()` is a **stateful operation**; on large inputs, it typically buffers substantially to establish total order. Nor does `parallelStream().sorted()` create a disk-based external sort or distributed execution engine. To sort beyond RAM, build disk-spilling runs and merges or use an engine built for out-of-core data processing.

## 8. How Do Batch, Streaming, and Distributed Differ?

### Batch: Suited for Global Sort Over Finite Sets

Batch jobs have clear input boundaries such as finalized files, snapshot versions, or fixed offset ranges. You can external-sort the full dataset, verify completeness, and publish the sorted file. On task failure, use input manifests and run metadata to recover or rerun.

Record `inputSnapshot`, comparator/`ruleVersion`, input/output counts, hashes/checksums, run list, and commit status. If timezone normalization or comparator versions change, **older runs may no longer be valid** because they might not be sorted under the new rules.

### Streaming: No Complete Global Sort for Unbounded Streams

An endless event stream cannot tell us whether a future arrival will carry a smaller timestamp than any event seen so far. Thus, you **cannot continuously emit while guaranteeing a completely sorted global list for the entire unbounded source** without extra assumptions and boundaries.

Viable options:

1. **Sort within bounded windows:** use tumbling windows such as `[10:00, 10:05)` in event time, then sort events inside each window.
2. **Use watermarks and allowed lateness:** the engine decides when a window can emit, revise, or close; watermarks estimate progress per contract rather than proving zero older events remain.
3. **Preserve local order:** some brokers guarantee order within a partition, without guaranteeing event-time order across partitions.
4. **Micro-batch:** slice offset intervals or ingestion intervals and external-sort each slice; concatenating sorted slices **does not automatically guarantee** global order.

Late events require a policy: update past windows, emit versioned corrections, or quarantine if past cutoff. Never evict window state before the allowed-lateness horizon ends. When a daily sorted export is needed after data settles, run a **batch backfill/reconciliation** job for trustworthy output.

### Distributed: Local Sort Is Not Global Sort

If each worker processes one partition and runs local `sort`, each worker's output is **sorted only within its partition**. For global order, you typically need:

1. Sample or estimate key distribution to determine **key ranges (range partitioning)**.
2. Route records to partitions by key range so earlier ranges hold strictly smaller keys than later ranges.
3. Run external sort locally per partition if data exceeds RAM.
4. Verify range boundaries and emit partitions in order, or merge partition heads if needed.

```mermaid
flowchart TB
    S["Very large dataset"] --> P["Distribute by key range"]
    P --> A["Worker A: low range -> external sort"]
    P --> B["Worker B: mid range -> external sort"]
    P --> C["Worker C: high range -> external sort"]
    A --> O["Concatenate ranges in order + verify"]
    B --> O
    C --> O
```

If partitioned by hash of `eventId`, both early and late timestamps appear in every partition; simply concatenating partition-sorted files is **globally unsorted**. Under range partitioning, skewed key distributions cause *skew*: one worker receives most events. Recompute split points, adjust partition count, monitor run sizes, and balance resources.

### Backpressure and I/O Failures

External sort generates heavy I/O. If the source feeds faster than run generation or merging can keep up, cap buffer counts, apply backpressure, pause ingestion, or buffer through durable queues. **Never use unbounded memory to buffer records "waiting to sort."**

Common failures include running out of temp disk space, corrupt run files, lost permissions, storage disconnects, worker crashes, and uncommitted outputs. If a run is corrupted, never silently skip it and publish anyway. Validate inputs/runs, rerun failed units, and publish only once **every required partition is complete**.

## 9. Production Design: Checkpoints, Manifests, and Safe Publishing

An implementation may maintain a manifest per phase:

```yaml
jobId: sort-payments-20261129
inputSnapshot: payments-2026-11-28-v3
comparatorVersion: event-time-id-sequence-v1
schemaVersion: payments.v2
phase: RUN_GENERATION
completedRuns:
  - path: run-0001.bin
    count: 100000
    minKey: "2026-11-28T00:00:00Z"
    maxKey: "2026-11-28T02:59:59Z"
  - path: run-0002.bin
    count: 100000
    minKey: "2026-11-28T00:00:01Z"
    maxKey: "2026-11-28T04:59:59Z"
acceptedCount: 200000
rejectedCount: 0
```

This is an **illustrative specification**, not a file auto-generated by the lesson. In production, `minKey/maxKey` must match the full comparator structure (including tie-breakers if needed), and manifests must stay consistent with committed runs. `acceptedCount=200000` here represents only the count across the two sample runs, **not that the entire input has been processed** while `phase` is still `RUN_GENERATION`.

A lifecycle might look like:

- **Input frozen:** pin source, version, schema, and comparator.
- **Runs created:** record a run in the manifest only after the file is written and verified complete.
- **Merge pass committed:** verify each merged file, record metadata, and only then clean up unneeded input runs.
- **Output verified:** validate counts, order, checksum/multiset, or appropriate reconciliation.
- **Published:** expose the versioned output path/manifest so consumers never read partially written files.

Batch jobs can rerun from snapshots; streaming jobs may checkpoint by offset/window. Retries must be **idempotent**, avoiding duplicate "official" outputs from retried task attempts. Apply TTL/cleanup to temp runs based on job state without deleting runs still needed for recovery.

## 10. Self-Practice Exercises

**Exercise 1 — Splitting Runs and Merging.** Given input `[11, 4, 8, 2, 9, 1, 7, 5, 6, 3, 10, 0]`, RAM holding `B=4` items, and fan-in `F=2`, write each initial run, the merge groups per pass, and the final output. How many initial runs and at most how many merge passes occur?

**Exercise 2 — I/O Estimation.** A dataset has `N=1,000,000` records, `B=100,000` records/run, `F=4`. Estimate `R`, merge passes `P`, and total record read+write transfers in the ideal model presented. Name at least two reasons real-world I/O differs from the estimate.

**Exercise 3 — Comparator and Timestamps.** Two records have `eventTime` values `2026-11-28T17:10:00Z` and `2026-11-29T00:05:00+07:00`. Which comes first when sorting ascending by `Instant`? Why is sorting raw strings dangerous?

**Exercise 4 — Full Sort or Top-K?** A dashboard needs only the 100 highest-amount orders of the day out of hundreds of millions of orders. Should you run a full external sort or maintain a heap of size 100? What changes if the requirement is to export **all orders** by descending amount?

**Exercise 5 — Late Streaming Data.** Event-time window `[10:00,10:05)` was sorted and published at 10:08; an event with `eventTime=10:03` arrives at 10:12. Propose how to update/republish the window so consumers do not treat the old and new versions as two independent datasets to sum together.

**Exercise 6 — Distributed.** Two workers both sort by `eventTime`, yet data was partitioned by hash of `eventId`. Why might concatenating file A then B not be globally sorted? Propose a repartitioning strategy and boundary check.

**Self-check hints:** Exercise 1 creates three initial runs and requires two merge passes when `F=2`; Exercise 2 has `R=10`, `P=ceil(log_4(10))=2`, estimating near `2N(1+P)=6,000,000` record read/write transfers; Exercise 3 `00:05+07` equals `17:05Z`, so it precedes `17:10Z`; Exercise 4 an `O(K)` heap fits small Top-K, yet cannot provide a full sort; Exercise 5 requires a late-event policy and upsert/versioning; Exercise 6 requires range partitioning or a global merge pass.

### Key Takeaways

- **External merge sort** sorts datasets exceeding RAM by generating **memory-bounded sorted runs** and **merging sorted runs** via `PriorityQueue` across passes as needed.
- **The comparator is a data contract:** align keys, timezones, tie-breakers, versions, and `null` handling across all runs and merges.
- **Sorting does not equal deduplication, grouping, or joining.** Those operations can exploit sorted order, yet still require their own business keys, multiplicity checks, state, and reconciliation.
- **Finite inputs** can be globally external-sorted; **continuous streams** require windows, watermarks, or provisional cutoff boundaries. Local partition sorting does not guarantee global order.
- **Backpressure, durable run storage, checkpoints, retries, temp-file lifecycle, and versioned output publishing** are essential when moving from Java Collections/Stream API examples to reliable batch or distributed pipelines.
