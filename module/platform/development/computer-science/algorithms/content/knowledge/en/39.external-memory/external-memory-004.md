# K-Way Merging and Heap-Based Selection

**Topic:** Computer Science Algorithms · External Memory

## 1. Lesson Objectives

A log dataset or transaction table can contain billions of records, exceeding a single machine's RAM. We need to sort, merge, and select the smallest elements **without reading all data into memory**. This is a classic setting for **external-memory algorithms**.

**Multiway merging (k-way merge)** combines multiple **already-sorted** data streams. A **min-heap** holds only the first unused element from each source. After removing the minimum element, the algorithm reads the next element solely from the source that just emitted an item.

Three key capabilities:
1. **Merge:** produce one sorted stream from k sorted input streams.
2. **External merge sort:** split large data into RAM-sized **sorted runs**, then merge across passes until one run remains.
3. **Selection:** select the **Top K smallest** or **r-th element** from sorted runs, stopping early before reading all data.

This lesson covers correctness proofs, comparison counts, block I/O cost, fan-in and memory budgets, duplicate/EOF handling, the difference between Top K on sorted vs. unsorted streams, and provides **a complete Java 17 program using real file I/O**.

## 2. Basic Terminology

| Term | Meaning |
|---|---|
| Record | An entry carrying a comparable key |
| Sorted run | A file/sequence of records sorted by a consistent comparator |
| Head | The first unemitted element of a run |
| k-way merge | Merging k sorted runs simultaneously |
| Fan-in | Maximum number of runs opened as inputs in one merge group |
| Initial run | A run sorted from a RAM-sized input chunk |
| Merge pass | A pass reducing many runs into fewer runs |
| Input buffer | RAM region prefetching from one source |
| Output buffer | RAM region accumulating records before writing |
| Min-heap | Data structure to locate and extract the smallest head |
| EOF | End of file; no further head exists |
| Top K | First K records in global order |
| Rank r | The r-th record, **1-based** in this lesson |

Having **sorted runs** is a strict precondition. If a source still holds a smaller value behind its current head, a heap holding one head per source cannot select the global minimum.

### 2.1. Three-Source Sorted Example

~~~text
Run 0: [1, 4, 7]
Run 1: [2, 5, 8]
Run 2: [1, 3, 9]
~~~

Correct output in ascending key order:

~~~text
[1, 1, 2, 3, 4, 5, 7, 8, 9]
~~~

Equal elements require a tie-breaking rule if the application needs a **stable sort**.

## 3. K-Way Merge Algorithm with a Min-Heap

Let k be the number of open runs and N the total records across those runs.

**Initialization:**
- Open a reader for each run, within the allowed fan-in.
- Read the first record from each non-empty run.
- Insert **Head(record,runId)** into the min-heap.

**Loop:**
1. Extract the head with the smallest key from the heap.
2. Write that record to output or pass it to the consumer.
3. Read the next record from **that same runId only**.
4. If not EOF, push that run's new head onto the heap.
5. If EOF, push nothing.
6. Stop when the heap is empty or the requested output limit is reached.

Pseudocode:

~~~text
heap = empty min-heap
for runId in 0 .. k-1:
    head = readNext(runId)
    if head exists:
        heap.push(head, runId)

while heap not empty and have not reached output limit:
    (record, runId) = heap.popMin()
    emit(record)
    next = readNext(runId)
    if next exists:
        heap.push(next, runId)
~~~

The heap holds **at most one head per run**. Never load an entire run into the heap.

### 3.1. Correctness Proof via Invariant

Invariant before each pop:

> For each non-exhausted run, the heap contains its exact first unemitted element, and no other record from that run is in the heap.

Each run is sorted, so every record behind the head is **no smaller than** that head. Thus the minimum among all unemitted records must lie among **the current heads**. The heap picks the minimum head, which is the next smallest record across the entire union of runs.

After popping the head from run j, only run j changes its first unemitted element. Reading `next` from j and pushing it restores the invariant; all other heads are unchanged. When the heap empties, all runs are exhausted and output contains all records in order.

This proof does not depend on run sizes, duplicate counts, or whether storage is in RAM or on disk; it requires only that **every run is sorted under the same comparator**.

### 3.2. Handling Empty Runs and EOF

Never use special numbers like -1 or `Long.MAX_VALUE` to represent EOF: they may be **real data values**. The read helper should return an explicit no-record state, such as `null` when `reader.readLine()` returns `null`. If a run is initially empty, skip it without pushing a dummy node.

When only one non-empty run remains, the heap holds its single head and continues streaming sequentially. For k=0, output is empty. For k=1, one could theoretically stream-copy without a heap.

## 4. Computational Complexity of the Heap

For k≥2:
- Initializing k heads with k insertions takes **O(k log k)**; O(k) is possible via one-shot heapify.
- Each of the N records is polled once.
- After each poll, at most one new head is added.
- Each poll/add takes O(log k).

Hence:

\[
T_{\mathrm{CPU}}=O(k\log k+N\log k).
\]

When N≥k, this simplifies to **O(N log k)**. If k is a small constant, one merge pass is nearly linear in N for comparisons.

Compared to linearly scanning k heads each step at O(Nk), a heap helps when fan-in is large. Some libraries use a **loser tree / tournament tree** to reduce comparison constants; asymptotic complexity is the same and it is not automatically faster than `PriorityQueue` on every runtime.

**Do not confuse:** O(N log k) is the heap work for **one merge pass**, not the entire external sort across multiple disk read/write passes.

## 5. Why Fan-In and I/O Buffers Are Necessary

In external memory, data lives on SSD/HDD. Reading single bytes billions of times is generally far less efficient than reading contiguous blocks. A k-way merge uses:
- k **input buffers**, typically one buffer of roughly B bytes per run.
- One **output buffer** for sequential writes.
- A min-heap of at most k heads.
- Reader metadata and file descriptors.
- Runtime memory for parsers/records.

If merge RAM is M bytes, a simple budgeting condition is:

\[
kB+B+\operatorname{heapBytes}(k)+\operatorname{overhead}\le M.
\]

This is a **design-guiding inequality**: one cannot set k=M/B while ignoring the output buffer, heap, and overhead.

The OS also caps **open file descriptors**. If configured fan-in is 3 yet the program opens 4 input runs, it may return the right answer on small data while **violating operational constraints**.

### 5.1. Memory That Must Not Be Overlooked

An O(k)-head heap does not imply **the entire program uses O(k) RAM**:
- The list of R run paths occupies **O(R)** metadata if kept in RAM.
- A Top K API returning a list of K records adds **O(K)**.
- `BufferedReader` prefetches one buffer per file.
- Initial chunk sorting requires **O(C)** records if each chunk holds C records.
- Concurrent merge jobs multiply reader/heap/buffer budgets.

The demo keeps the run `Path` list in RAM for clarity; with millions of runs, use an **on-disk manifest** or process metadata in batches. Run length does not bound heap size, but run count affects metadata and pass planning.

## 6. External Merge Sort: Creating and Merging Runs

### 6.1. Initial Run Generation Phase

Given an input file of N records and RAM allowing at most **C records sorted at once**:

1. Read up to C records.
2. Sort the chunk in RAM.
3. Write the sorted chunk to a run on disk.
4. Clear the chunk from RAM and continue.
5. If the final chunk has fewer than C records, still sort and write it.

The number of initial runs is:

\[
\boxed{R_0=\lceil N/C\rceil}.
\]

If N=0, R0=0 and final output is empty. If N≤C and N>0, only one run exists and **no merge pass is needed**.

### 6.2. Multi-Pass Run Merging Phase

In a pass with R runs:
- Partition runs into groups of at most k runs.
- Merge each group into a new sorted run.
- The last group may have fewer than k runs; it is still handled properly.
- Once all output runs finish, proceed to the next pass.

The run count after one pass cannot exceed:

\[
R_{\rm next}=\lceil R/k\rceil.
\]

With k≥2 and R>1, run count drops; when one run remains, terminate. Fan-in=1 fails to shrink run count, so code must **reject** it when merging multiple runs.

If R0>1, the number of passes grouping up to k runs is:

\[
\boxed{P=\lceil\log_k R_0\rceil}.
\]

For R0≤1, set P=0. This formula assumes each pass groups runs by maximum fan-in; a singleton trailing group still counts as one output of that pass.

### 6.3. Example: Four Runs, Fan-In Three

Given N=14 records and chunk C=4:

\[
R_0=\lceil14/4\rceil=4.
\]

The runs have sizes 4, 4, 4, 2. With fan-in k=3:
- **Pass 1:** group the first three runs into one run, and the final run into its own run → **2 runs**.
- **Pass 2:** merge the remaining 2 runs → **1 run**.
- Total merge passes = **2**.

\[
\lceil\log_3 4\rceil=2.
\]

With enough RAM and file descriptors for k=4, all four runs could merge in **one pass**. Higher fan-in cuts passes at the expense of more buffers and descriptors. This is a core trade-off in external-memory algorithms.

## 7. Block-Based I/O Analysis

Distinguish **bytes** from **records** in formulas:
- N is record count.
- B in this section is **records per block**.
- C is **records sortable in RAM**.
- R0=ceil(N/C), and k is fan-in.

Run generation reads N records and writes N records, roughly **2N/B block I/Os** in the ideal model. Each full merge pass reads and writes every record once, adding roughly **2N/B block I/Os**.

Thus block I/O grows as:

\[
\boxed{
O\left(\frac NB\left(1+\lceil\log_k R_0\rceil\right)\right)
}
\]

for R₀>1 under block/buffer and fan-in assumptions; if R₀≤1, there are no merge passes.

The constant factor 2 from read+write is dropped in O-notation. Actual runtime also depends on filesystem, SSD throughput, page cache, threads, parsing constants, and memory state.

In the standard external-memory model with M records in RAM and B records/block, fan-in can be proportional to roughly M/B (less output buffer and overhead). External merge sort achieves the familiar bound:

\[
O\left(\frac NB
\left(1+\log_{M/B}\frac NB\right)\right)
\]

over the appropriate parameter regime.

**Do not conflate three distinct bounds:**
- **O(N log k):** comparisons/heap operations in one merge pass.
- **O(N/B):** block reads/writes in one pass.
- **O((N/B)(1+P)):** total I/O including run generation and P merge passes.

### 7.1. I/O Calculation for Top K

Given k sorted runs openable within fan-in, selecting Top K does not require reading all N. With block reads, one must account for **at least the initial blocks of opened sources**, plus further blocks read while emitting K records.

An idealized reference bound is **O(k+K/B)** block reads, though filesystems may prefetch further; there is no guarantee that K records equal K/B physical blocks in all environments. If intermediate passes are needed first to reduce too many runs, include those passes' I/O too.

## 8. Stability with Equal Keys

In many applications, a record consists of **key and payload**. In a stable sort, equal-key records must keep their relative order **from the original input**.

The demo stores each record as:

~~~text
key@originalIndex
7@0, 1@1, 4@2, 1@3, 9@4, 2@5, 6@6,
2@7, 5@8, 8@9, 3@10, 1@11, 0@12, 5@13
~~~

Global comparator:
1. Compare **key ascending**.
2. If keys tie, compare **originalIndex ascending**.
3. If completely equal, use `runId` as a deterministic tie-breaker; with unique ordinals, this case never arises.

Thus records with key=1 emerge in ordinal order **1, 3, 11**, even though they resided in different initial runs.

### 8.1. Why Store the Ordinal?

Comparing only keys in `PriorityQueue` does not guarantee order among equal-key records. A design can use run order to preserve stability if runs always map to contiguous input slices and ordering is maintained consistently, yet multi-pass regrouping complicates that reasoning.

Persisting **original ordinal** across every run and pass establishes a clear, easily verifiable total order, at the cost of extra per-record metadata on disk.

### 8.2. Comparator Bug When Using Long

Avoid:

~~~java
return (int) (a.value() - b.value());
~~~

Subtracting `long`s can overflow; casting to `int` truncates bits. Use **Long.compare** or **Comparator.comparingLong**.

For example, if input includes both `Long.MIN_VALUE` and `Long.MAX_VALUE`, subtraction-based comparators can flip sign wrongly, yielding unsorted output even with a correct heap implementation.

## 9. Selecting Top K and the r-th Element

### 9.1. Top K Smallest

Given k sorted runs:
- Initialize the min-heap with heads.
- Pop min K times or until data ends.
- After each pop, refill the head from that same run.
- Return a result list or stream directly.

CPU:

\[
O(k\log k+K\log k)
\]

using k individual additions at startup. Heap memory is O(k); if returning a **list of K records**, add O(K). Streaming/printing directly avoids keeping K records in RAM.

Top K edge semantics:
- K=0 → empty list.
- K>N → return all N records.
- Negative K → reject.

### 9.2. The r-th Element (1-Based Rank)

To find the record at rank r:
1. Verify r>0.
2. Pop r records in order.
3. Retain only the **last popped record**.
4. If the heap empties before step r, report non-existent.

No list of r records needs to be stored. CPU is O(k log k+r log k), and state memory is O(k) heads + I/O buffers plus one result record.

With output:

~~~text
[0, 1, 1, 1, 2, 2, 3, 4, 5, 5, 6, 7, 8, 9]
~~~

- Rank 1 = 0.
- Ranks 2, 3, 4 all have key=1, yet are **three distinct records**.
- Rank 7 = 3.
- Rank 15 does not exist because N=14.

### 9.3. Distinct Rank Differs from Record Rank

When asked for the **r-th distinct element**, duplicate keys must be skipped post-merge. With many duplicates, finding r distinct values can require popping **far more than r records**. Hence the O(r log k) bound for record rank does not automatically apply to distinct rank.

Similarly, **Top K largest** from ascending runs cannot be solved simply by flipping the min-heap to a max-heap while still reading from the **front** of each run. Finding the largest elements requires descending streams, backward reading where supported, or another algorithm.

## 10. Selecting Elements When Too Many Runs Exist

Suppose there are **4 initial runs yet at most 3 input files may open simultaneously**. To get Top 5 across all runs, you must not open four readers and pretend fan-in is still 3.

Two valid approaches:
- Run one or more merge passes until ≤3 runs remain, then use the heap directly for Top K.
- Use a multi-level merge tree with buffers, analyzing total memory, file descriptors, and I/O across all levels.

The Java demo takes the first approach:
1. Four initial runs.
2. Merge pass 1 reduces to **two runs**.
3. Select Top 5 and rank 7 using **two input readers**.
4. Merge pass 2 produces final output.

Selection returns accurate results while **respecting the fan-in constraint**.

## 11. Java PriorityQueue and File Streams

Java 17 provides **java.util.PriorityQueue**:
- `poll` removes the smallest record by comparator.
- `add`/`poll` are typically O(log k).
- `peek` is O(1).
- Not automatically stable for equal-key elements unless the comparator distinguishes them.
- Its iterator does not guarantee sorted traversal.
- Never mutate a node's key inside the heap without removing and reinserting it.

Each node in the demo is **Head(Entry,runId)**, where `Entry` holds `value` and `ordinal`. When popping a `Head` of run j, code reads next from **reader j**, never another run's reader.

The input file has one `long` per line. Intermediate run files have lines of the form:

~~~text
value,originalIndex
~~~

Example:

~~~text
1,1
1,3
4,2
7,0
~~~

These lines are sorted by `(value,originalIndex)`. Each run's reader reads **one next line whenever the heap requests it**, while `BufferedReader` manages buffering automatically.

### 11.1. Demo Limitations vs. Production

The program:
- Uses real file I/O, never calling `Files.readAllLines` in the pipeline.
- Sorts chunks of size C and reads in streaming fashion.
- Keeps at most `fanIn` readers open per group.
- Holds the list of run `Path`s in RAM, suitable for demos and moderate datasets.
- Uses UTF-8 text format, carrying higher parsing overhead and space than binary.
- Uses an in-memory oracle only in **small tests**, never in production external sort.
- Creates a temporary directory and deletes it after the demo.

Production systems additionally need manifests, crash recovery, checksums, atomic commit/staging, concurrency control across parallel merge jobs, and file-descriptor budgeting. This demo must **not** be described as a production-ready external sorting service.

## 12. Complete Java 17: File-Based K-Way Merge and Selection

Save as **ExternalKWayMergeDemo.java**. All code is standalone and uses only the Java standard library.

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Random;
import java.util.stream.Stream;

public final class ExternalKWayMergeDemo {
    private ExternalKWayMergeDemo() {
    }

    // Original ordinal maintains stable order across all passes.
    public record Entry(long value, long ordinal) {
        @Override
        public String toString() {
            return value + "@" + ordinal;
        }
    }

    private record Head(Entry record, int runId) {
    }

    private static final Comparator<Entry> ENTRY_ORDER =
            Comparator.comparingLong(Entry::value)
                    .thenComparingLong(Entry::ordinal);

    private static final Comparator<Head> HEAD_ORDER =
            Comparator.comparingLong(
                    (Head h) -> h.record().value())
                    .thenComparingLong(
                    h -> h.record().ordinal())
                    .thenComparingInt(Head::runId);

    @FunctionalInterface
    private interface EntrySink {
        void accept(Entry entry) throws IOException;
    }

    // Own and close all readers, including on partial open errors.
    private static final class ReaderGroup implements AutoCloseable {
        final List<BufferedReader> readers = new ArrayList<>();

        ReaderGroup(List<Path> files) throws IOException {
            try {
                for (Path file : files) {
                    readers.add(Files.newBufferedReader(
                            file, StandardCharsets.UTF_8));
                }
            } catch (IOException | RuntimeException failure) {
                try {
                    close();
                } catch (IOException closing) {
                    failure.addSuppressed(closing);
                }
                throw failure;
            }
        }

        @Override
        public void close() throws IOException {
            IOException first = null;
            for (BufferedReader reader : readers) {
                try {
                    reader.close();
                } catch (IOException failure) {
                    if (first == null) {
                        first = failure;
                    } else {
                        first.addSuppressed(failure);
                    }
                }
            }
            if (first != null) {
                throw first;
            }
        }
    }

    private static Entry readEntry(BufferedReader reader)
            throws IOException {
        String line = reader.readLine();
        if (line == null) {
            return null;
        }

        int comma = line.indexOf(',');
        if (comma <= 0 || comma == line.length() - 1
                || line.indexOf(',', comma + 1) >= 0) {
            throw new IOException("Malformed sorted-run record");
        }

        try {
            long value = Long.parseLong(
                    line.substring(0, comma));
            long ordinal = Long.parseLong(
                    line.substring(comma + 1));
            return new Entry(value, ordinal);
        } catch (NumberFormatException malformed) {
            throw new IOException(
                    "Invalid numeric sorted-run record", malformed);
        }
    }

    private static void writeEntry(
            BufferedWriter writer, Entry entry)
            throws IOException {
        writer.write(Long.toString(entry.value()));
        writer.write(',');
        writer.write(Long.toString(entry.ordinal()));
        writer.newLine();
    }

    // Shared streaming logic: merge all, Top K, or rank r.
    // Only one heap head per nonempty run.
    private static long consumeMerged(
            List<Path> runs, long limit, EntrySink sink)
            throws IOException {
        Objects.requireNonNull(runs, "runs");
        Objects.requireNonNull(sink, "sink");
        if (limit < 0) {
            throw new IllegalArgumentException(
                    "Limit must be nonnegative");
        }
        if (limit == 0 || runs.isEmpty()) {
            return 0;
        }

        try (ReaderGroup group = new ReaderGroup(runs)) {
            PriorityQueue<Head> heap =
                    new PriorityQueue<>(HEAD_ORDER);

            for (int i = 0; i < group.readers.size(); i++) {
                Entry first = readEntry(group.readers.get(i));
                if (first != null) {
                    heap.add(new Head(first, i));
                }
            }

            long emitted = 0;
            while (emitted < limit && !heap.isEmpty()) {
                Head head = heap.poll();
                sink.accept(head.record());
                emitted++;

                Entry next = readEntry(
                        group.readers.get(head.runId()));
                if (next != null) {
                    heap.add(new Head(next, head.runId()));
                }
            }
            return emitted;
        }
    }

    // K=0 -> empty; K>N -> all N records.
    public static List<Entry> firstK(
            List<Path> sortedRuns, int k) throws IOException {
        if (k < 0) {
            throw new IllegalArgumentException(
                    "K must be nonnegative");
        }
        List<Entry> result = new ArrayList<>();
        consumeMerged(sortedRuns, k, result::add);
        return result;
    }

    // 1-based rank, duplicates count as separate records.
    // No list of rank entries is retained in RAM.
    public static Entry selectRank(
            List<Path> sortedRuns, long rank)
            throws IOException {
        if (rank <= 0) {
            throw new IllegalArgumentException(
                    "Rank must be positive and 1-based");
        }

        Entry[] last = new Entry[1];
        long emitted = consumeMerged(
                sortedRuns, rank, entry -> last[0] = entry);

        if (emitted < rank) {
            throw new NoSuchElementException(
                    "Rank exceeds record count");
        }
        return last[0];
    }

    private static Path writeSortedChunk(
            List<Entry> chunk, Path work, int runId)
            throws IOException {
        chunk.sort(ENTRY_ORDER);
        Path run = work.resolve("run-" + runId + ".txt");

        try (BufferedWriter writer = Files.newBufferedWriter(
                run, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            for (Entry entry : chunk) {
                writeEntry(writer, entry);
            }
        }
        return run;
    }

    // Input: exactly one long integer per line.
    // Pipeline only retains chunkRecords entries here.
    public static List<Path> createInitialRuns(
            Path input, Path work, int chunkRecords)
            throws IOException {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(work, "work");
        if (chunkRecords <= 0) {
            throw new IllegalArgumentException(
                    "Chunk size must be positive");
        }

        List<Path> runs = new ArrayList<>();
        List<Entry> chunk = new ArrayList<>(chunkRecords);
        long ordinal = 0;

        try (BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                long value = Long.parseLong(line.trim());
                chunk.add(new Entry(value, ordinal));
                ordinal = Math.addExact(ordinal, 1);

                if (chunk.size() == chunkRecords) {
                    runs.add(writeSortedChunk(
                            chunk, work, runs.size()));
                    chunk.clear();
                }
            }
        }

        if (!chunk.isEmpty()) {
            runs.add(writeSortedChunk(
                    chunk, work, runs.size()));
        }
        return runs;
    }

    private static void mergeGroup(
            List<Path> group, Path output)
            throws IOException {
        try (BufferedWriter writer = Files.newBufferedWriter(
                output, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            consumeMerged(group, Long.MAX_VALUE,
                    entry -> writeEntry(writer, entry));
        }
    }

    // At most fanIn input readers in any merge group.
    public static List<Path> mergeOnePass(
            List<Path> runs, Path work,
            int fanIn, int passNo) throws IOException {
        Objects.requireNonNull(runs, "runs");
        Objects.requireNonNull(work, "work");
        if (fanIn < 2 || passNo <= 0) {
            throw new IllegalArgumentException(
                    "fanIn >= 2 and passNo >= 1 required");
        }

        List<Path> next = new ArrayList<>();
        for (int start = 0;
                start < runs.size(); start += fanIn) {
            int end = Math.min(start + fanIn, runs.size());
            Path output = work.resolve(
                    "pass-" + passNo
                    + "-group-" + next.size() + ".txt");
            mergeGroup(runs.subList(start, end), output);
            next.add(output);
        }

        // Only delete old run files after the new pass is built.
        for (Path previous : runs) {
            Files.delete(previous);
        }
        return next;
    }

    // Loads demo-sized output for testing ONLY, not sorting.
    private static List<Entry> readSmallDemoOutput(Path file)
            throws IOException {
        List<Entry> result = new ArrayList<>();
        try (BufferedReader reader = Files.newBufferedReader(
                file, StandardCharsets.UTF_8)) {
            Entry entry;
            while ((entry = readEntry(reader)) != null) {
                result.add(entry);
            }
        }
        return result;
    }

    private static List<Entry> inMemoryOracle(long[] source) {
        List<Entry> result = new ArrayList<>();
        for (int i = 0; i < source.length; i++) {
            result.add(new Entry(source[i], i));
        }
        result.sort(ENTRY_ORDER);
        return result;
    }

    private static void writeInput(Path input, long[] source)
            throws IOException {
        List<String> lines = new ArrayList<>();
        for (long value : source) {
            lines.add(Long.toString(value));
        }
        Files.write(input, lines, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
    }

    private static void require(boolean ok, String reason) {
        if (!ok) {
            throw new AssertionError(reason);
        }
    }

    // 60 tiny file-based regression cases with a RAM oracle.
    private static int selfTest(Path root) throws IOException {
        Random random = new Random(5142026L);

        for (int test = 0; test < 60; test++) {
            Path work = Files.createDirectory(
                    root.resolve("case-" + test));
            Path input = work.resolve("input.txt");
            Path output = work.resolve("output.txt");

            int n = random.nextInt(21);
            long[] a = new long[n];
            for (int i = 0; i < n; i++) {
                a[i] = random.nextInt(21) - 10;
            }
            int chunk = 1 + random.nextInt(6);
            int fanIn = 2 + random.nextInt(4);

            writeInput(input, a);
            List<Path> runs = createInitialRuns(
                    input, work, chunk);
            List<Entry> expected = inMemoryOracle(a);
            int pass = 0;

            while (runs.size() > fanIn) {
                runs = mergeOnePass(
                        runs, work, fanIn, ++pass);
            }

            int k = Math.min(n, 3);
            require(
                    firstK(runs, k).equals(
                            expected.subList(0, k)),
                    "Top K mismatch");

            if (n > 0) {
                require(
                        selectRank(runs, n).equals(
                                expected.get(n - 1)),
                        "Rank mismatch");
            }

            while (runs.size() > 1) {
                runs = mergeOnePass(
                        runs, work, fanIn, ++pass);
            }

            if (runs.isEmpty()) {
                Files.writeString(
                        output, "",
                        StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE);
            } else {
                Files.move(runs.get(0), output);
            }

            require(
                    readSmallDemoOutput(output).equals(expected),
                    "Stable external sort mismatch");
        }
        return 60;
    }

    private static void deleteTree(Path root)
            throws IOException {
        try (Stream<Path> paths = Files.walk(root)) {
            for (Path path : paths.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(path);
            }
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path work = Files.createTempDirectory(
                "external-kway-");

        try {
            long[] inputValues = {
                7, 1, 4, 1, 9, 2, 6,
                2, 5, 8, 3, 1, 0, 5
            };
            Path input = work.resolve("input.txt");
            Path output = work.resolve("sorted.txt");
            writeInput(input, inputValues);

            int chunkSize = 4;
            int fanIn = 3;
            List<Path> runs = createInitialRuns(
                    input, work, chunkSize);

            int initialRuns = runs.size();
            int mergePasses = 0;

            // Selection may open at most fanIn readers.
            while (runs.size() > fanIn) {
                runs = mergeOnePass(
                        runs, work, fanIn, ++mergePasses);
            }

            System.out.println(
                    "Records: " + inputValues.length);
            System.out.println(
                    "Initial runs: " + initialRuns);
            System.out.println(
                    "Runs within fan-in: " + runs.size());

            System.out.println(
                    "Top 5: " + firstK(runs, 5));
            System.out.println(
                    "Rank 7: " + selectRank(runs, 7));
            System.out.println(
                    "Rank 1: " + selectRank(runs, 1));
            System.out.println(
                    "Top 0: " + firstK(runs, 0));

            try {
                selectRank(runs, 15);
                System.out.println(
                        "Rank 15 rejected: false");
            } catch (NoSuchElementException expected) {
                System.out.println(
                        "Rank 15 rejected: true");
            }

            while (runs.size() > 1) {
                runs = mergeOnePass(
                        runs, work, fanIn, ++mergePasses);
            }
            if (runs.isEmpty()) {
                Files.writeString(
                        output, "",
                        StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE);
            } else {
                Files.move(runs.get(0), output);
            }

            List<Entry> sorted = readSmallDemoOutput(output);
            List<Long> keys = new ArrayList<>();
            List<Long> origins = new ArrayList<>();
            for (Entry entry : sorted) {
                keys.add(entry.value());
                origins.add(entry.ordinal());
            }

            System.out.println(
                    "Merge passes: " + mergePasses);
            System.out.println("Sorted values: " + keys);
            System.out.println(
                    "Original indices: " + origins);
            System.out.println(
                    "Stable output matches oracle: "
                    + sorted.equals(
                            inMemoryOracle(inputValues)));

            Path empty = work.resolve("empty.txt");
            Files.writeString(
                    empty, "",
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);
            System.out.println(
                    "Empty input runs: "
                    + createInitialRuns(
                        empty, work, chunkSize).size());

            try {
                mergeOnePass(
                        List.of(), work, 1, 1);
                System.out.println(
                        "Fan-in 1 rejected: false");
            } catch (IllegalArgumentException expected) {
                System.out.println(
                        "Fan-in 1 rejected: true");
            }

            try {
                selectRank(List.of(), 0);
                System.out.println(
                        "Rank 0 rejected: false");
            } catch (IllegalArgumentException expected) {
                System.out.println(
                        "Rank 0 rejected: true");
            }

            System.out.println(
                    "Self-test: " + selfTest(work)
                    + " cases PASS");
        } finally {
            deleteTree(work);
        }
    }
}
~~~

### 12.1. Compile and Run

Use **JDK 17 or newer**. Save with the exact filename **ExternalKWayMergeDemo.java**, then run:

~~~bash
javac -encoding UTF-8 ExternalKWayMergeDemo.java
java ExternalKWayMergeDemo
~~~

**Expected stdout:**

~~~text
Records: 14
Initial runs: 4
Runs within fan-in: 2
Top 5: [0@12, 1@1, 1@3, 1@11, 2@5]
Rank 7: 3@10
Rank 1: 0@12
Top 0: []
Rank 15 rejected: true
Merge passes: 2
Sorted values: [0, 1, 1, 1, 2, 2, 3, 4, 5, 5, 6, 7, 8, 9]
Original indices: [12, 1, 3, 11, 5, 7, 10, 2, 8, 13, 6, 0, 9, 4]
Stable output matches oracle: true
Empty input runs: 0
Fan-in 1 rejected: true
Rank 0 rejected: true
Self-test: 60 cases PASS
~~~

### 12.2. Output Breakdown

**Records 14 / initial runs 4:** input has 14 lines; `chunkSize=4` creates 4 runs of lengths 4, 4, 4, 2.

**Runs within fan-in 2:** after pass 1 reduces 4→2, Top 5 and rank 7 open only two readers, staying within `fan-in=3`.

**Top 5:** takes the first five records in ascending order, yielding `0@12, 1@1, 1@3, 1@11, 2@5`; the three key-1 records preserve ordinal order 1, 3, 11.

**Rank 7:** the first seven elements have keys 0, 1, 1, 1, 2, 2, 3; the seventh record is `3@10`. Rank counts **duplicates as well**.

**Rank 15 rejected:** only 14 records exist. `selectRank` throws `NoSuchElementException` per contract rather than returning a dummy value.

**Merge passes 2:** pass 1 reduces 4→2, pass 2 reduces 2→1. Final output contains all 14 records.

**Original indices:** ordinals for equal-key records increase strictly; output matches the `(value,ordinal)` oracle.

**Empty input runs 0:** an empty file generates zero runs.

**Fan-in 1 rejected / Rank 0 rejected:** validates input preconditions, preventing non-shrinking merge loops or invalid 1-based ranks.

**Self-test 60 cases PASS:** small cases covering empty data, negatives, duplicates, and varying chunk/fan-in settings; each checks full output, Top K, and final rank against an in-RAM sort oracle. The oracle **serves testing only**, not the external sort pipeline.

### 12.3. Why Is This Code a Real External-Memory Demo?

**createInitialRuns** reads the input line by line via `BufferedReader`, retaining at most `chunkRecords` records before sorting and writing a run. It never calls `Files.readAllLines` on large inputs.

**consumeMerged** opens one group's readers, pushes one head per run into `PriorityQueue`, and reads incrementally on each pop. No entire run is held in the heap.

**mergeOnePass** groups at most `fanIn` input runs and writes new runs before deleting old ones. Each new run is itself sorted.

**firstK / selectRank** share this exact heap logic. `firstK` returns a list costing up to O(K) RAM; `selectRank` holds only a single `last` variable outside the heap.

**ReaderGroup** closes files even if opening a reader group fails halfway through, preventing file-descriptor leaks.

**readSmallDemoOutput / inMemoryOracle** run only after sorting on tiny datasets for testing. Calling them on multi-terabyte files would break RAM limits, yet the file-processing pipeline does not depend on them.

**deleteTree** cleans up only the temporary directory created by the demo itself. In production, output must reside in a durable location after completion, accompanied by appropriate manifests, checksums, and recovery mechanisms.

## 13. A Critical Bug: Unsorted Input Sources

K-way merge assumes every source is sorted. If sources are:

~~~text
Run 0: [10, 1]
Run 1: [2, 3]
~~~

The initial heap heads hold 10 and 2, so 2 is chosen first even though **1** sits deeper in Run 0. The algorithm has no way to see 1 before reading past 10. Output starting with 2 is **wrong** for ascending order.

Therefore:
- Sorted runs must be created first.
- Or choose another algorithm suitable for unsorted data.

### 13.1. Top K from an Unsorted Stream

A standard way to find the **K smallest** from an unsorted stream:
1. Scan all N records.
2. Maintain a **max-heap of size K**.
3. While heap size < K, add the record.
4. If the new record is smaller than the heap maximum, replace the maximum.
5. After reading the entire stream, the heap holds the K smallest records (sort/pop to emit in order).

Time is typically O(N log K), memory O(K). It must inspect all N input records unless side information allows early termination.

This is the **unsorted-stream heap Top K** problem, **distinct** from k-way selection over sorted runs: the latter can stop after K pops once all sources are sorted and fit within fan-in.

### 13.2. Top K Largest

To find the **K largest** elements from runs sorted in **descending** order, a max-heap over heads works. If runs are sorted **ascending** and read only from the front, swapping min-heap to max-heap over heads does not find the global largest; you must read from the back or change representation/algorithm.

## 14. Very Large Data and Real-World Environments

### 14.1. Block I/O, Format, and Parsing

The demo uses text records, easy to read yet requiring string-to-number parsing. For large datasets:
- Use binary files with explicit record framing.
- Use `BufferedInputStream`/`FileChannel` with appropriately sized buffers.
- Write output in blocks.
- Account for SSD throughput, OS page cache, and CPU parsing constants.

Tiny buffers cause many small I/Os. Huge buffers across k sources consume excessive RAM since total buffer size scales as k×B.

### 14.2. Replacement Selection

To reduce initial runs, **replacement selection** uses a heap to generate runs longer than C records when input distribution is favorable. On random inputs under certain models, expected run length approaches 2C, though **this is not guaranteed on all inputs**.

Fewer initial runs R0 can reduce merge passes and thus I/O. In exchange, run generation becomes more complex and must separate records for the current vs. next run.

### 14.3. Loser Trees and Tournament Trees

When fan-in is large, `PriorityQueue` can be replaced by a **tournament tree / loser tree**:
- Still selects the smallest element among heads.
- Updates in O(log k) per pop.
- Can reduce comparison constants and improve locality in some implementations.

Benchmark across comparators, run counts, and runtimes; never claim winner/loser trees always beat `PriorityQueue`.

### 14.4. Pipelining and Parallelism

One can read the next chunk while sorting the current chunk, write runs concurrently, or merge independent groups within a pass in parallel. However, running multiple merge groups concurrently **multiplies readers, buffers, and output files**, risking descriptor/RAM exhaustion or I/O contention.

Optimal concurrency requires measuring real throughput and latency; never raise fan-in or threads blindly.

### 14.5. I/O Errors and Durability

If power fails or disk fills while writing a new run:
- The output file may be incomplete.
- Old runs must never be deleted until the new output is safely confirmed.
- Manifests, checksums/record counts, temp staging, atomic renames, or filesystem-appropriate transactions are required.
- Partial outputs must never be treated as valid sorted runs after a restart.

The demo deletes old run files after writing the new pass, yet lacks crash-safe manifests, `fsync`, or resume. Do not deploy the demo directly as a durable sorting service.

## 15. Independent Oracle Testing

A plausible-looking sorted output can still:
- Drop records at run boundaries.
- Duplicate a head.
- Skip the final run.
- Invert relative order of equal keys.
- Miscount ranks under duplicates.
- Open more readers than allowed by fan-in.

Check these properties:

### 15.1. Data and Order Preservation

1. Output record count equals N.
2. Each input pair `(value,originalOrdinal)` appears once.
3. Output is nondecreasing under the **global comparator**.
4. For equal keys, ordinals strictly increase.
5. No fake EOF sentinels exist.

When n is small, an oracle can sort a full in-RAM copy using the identical comparator and compare record-for-record.

### 15.2. Top K and Rank

Given a sorted oracle:
- `firstK(0)` returns `[]`.
- `firstK(K)` for K≤N equals the first K elements.
- `firstK(N+1)` equals all N elements.
- `rank 1` equals the first record.
- `rank N` equals the last record.
- `rank N+1` is rejected.
- `rank 0` is rejected.
- Duplicates still count once per record.

### 15.3. Passes and Fan-In

Given R input runs:
- Each group opens at most k runs.
- After a pass, run count is `ceil(R/k)`.
- Multiset of output runs equals multiset of input runs.
- Every output run is sorted.
- If R>1 and k≥2, run count decreases.
- R=0 produces empty output; R=1 needs zero merge passes.

### 15.4. Boundary Cases to Test Intentionally

- N=0, 1, 2.
- N=C−1, C, C+1.
- Heavy duplicates; each record has a distinct ordinal.
- Already ascending or descending input.
- Negative values, 0, `Long.MIN_VALUE`, and `Long.MAX_VALUE`.
- Fan-in=2, fan-in greater than run count, invalid fan-in=1.
- Short final run; final merge group with a single run.
- Empty run, malformed input data.
- File permission errors, disk full, missing intermediate files.
- For production: crash/restart mid-pass.

Random testing does not replace heap invariant proofs; both complement each other.

## 16. Common Mistakes

1. **Putting all N records into the heap** instead of one head per run, breaking the RAM budget.
2. **Not sorting each run before merging**, so heap heads do not represent the global minimum.
3. **Popping from one run and refilling from another**, dropping or duplicating records.
4. **Forgetting to push the next head into the heap** when a run still has data.
5. **Using sentinel -1 or `Long.MAX_VALUE` for EOF**, colliding with valid keys.
6. **Failing to close readers**, hitting open-file limits.
7. **Opening four runs when configured fan-in is three**, even if output still comes out sorted.
8. **Ignoring output buffer/heap overhead** when deriving k from RAM.
9. **Setting fanIn=1 while looping until one run remains**, causing an infinite non-reducing loop.
10. **Forgetting to handle a final run shorter than chunk size**.
11. **Forgetting a final merge group with fewer than `fanIn` runs**.
12. **Assuming the heap iterator yields sorted order**, which Java does not guarantee.
13. **Mutating a `PriorityQueue` node's key without reheapifying**, corrupting the heap.
14. **Subtracting longs inside a comparator**, where overflow reverses order.
15. **Omitting tie-breaking**, breaking stable sorting.
16. **Losing original ordinals after a pass**, losing the proof of stability.
17. **Input runs sorted with different comparators**, breaking the heap contract.
18. **Using 0-based rank in a 1-based API**, off-by-one error.
19. **Returning the last record when rank > N**, hiding out-of-bounds errors.
20. **Confusing K-th record with K-th distinct value**, especially with duplicates.
21. **Using a min-heap on heads of ascending runs to find largest values**, wrong direction.
22. **Treating O(N log k) heap operations as total external-sort I/O**, ignoring passes.
23. **Omitting initial run read/write phase** from I/O complexity.
24. **Mixing N in bytes and B in records in one formula**, mismatched units.
25. **Ignoring block prefetch when selecting small K**, giving overly optimistic I/O estimates.
26. **Retaining all K output records while claiming O(k) memory**, omitting O(K).
27. **Keeping R run metadata entries in RAM while ignoring O(R)**.
28. **Reading whole files via `Files.readAllLines` in an external pipeline**, breaking chunk limits.
29. **Using small tests to claim sustained terabyte speed**, lacking block I/O benchmarks.
30. **Skipping multiset/ordinal checks**, missing dropped records that look sorted.
31. **Deleting input runs before new output finishes writing**, risking data loss.
32. **Using uncommitted post-crash output as a valid run**, corrupting data.
33. **Setting fan-in too high**, exceeding RAM or file descriptors.
34. **Running concurrent merge jobs without multiplying buffer budgets**, exceeding RAM.
35. **Confusing sorted-run rank with unsorted Top K**, applying the wrong heap.

## 17. Self-Check Questions

**Question 1.** What is a sorted run?

**Answer:** A file or segment already sorted according to the comparator used throughout the merge.

**Question 2.** In k-way merge, at most how many elements reside in the heap?

**Answer:** At most k heads, one per non-exhausted run.

**Question 3.** Why is the minimum of the heads the global remaining minimum?

**Answer:** Each run is sorted, so every unused element of a run is no smaller than that run's own head.

**Question 4.** After popping the head from run j, what is the next step?

**Answer:** Read `next` from run j; if not EOF, push run j's new head.

**Question 5.** What is the CPU bound for k-way merging N records across k runs?

**Answer:** O(k log k+N log k) with individual heap insertions; typically written O(N log k) when N≥k.

**Question 6.** How do I/O and CPU differ?

**Answer:** CPU counts comparisons/heap operations, while I/O counts block reads/writes; external sort spans multiple merge passes.

**Question 7.** With N=14 and C=4, how many initial runs are created?

**Answer:** 4 runs of lengths 4, 4, 4, 2.

**Question 8.** With R0=4 and fan-in=3, how many passes are needed?

**Answer:** 2 passes: 4→2→1.

**Question 9.** What can increasing fan-in help with, and what does it cost?

**Answer:** It can reduce passes/I/O, at the cost of more buffers, heap entries, and open file descriptors.

**Question 10.** Why is an ordinal needed when duplicates exist?

**Answer:** To preserve stable ordering of equal-key records across all runs and passes.

**Question 11.** Why not subtract two longs to compare them?

**Answer:** Subtraction can overflow; use `comparingLong` or `Long.compare`.

**Question 12.** Must all N records be merged to obtain Top K from sorted runs?

**Answer:** No; pop K smallest records and stop once K items or end of data is reached.

**Question 13.** Does rank r count duplicates?

**Answer:** Yes, under this lesson's 1-based record-rank contract.

**Question 14.** How does K-th distinct differ?

**Answer:** Duplicate keys must be skipped post-merge, so more than K records may need to be popped.

**Question 15.** Does selecting rank r via a heap require keeping r records in RAM?

**Answer:** No, only a single `last` variable outside the heap heads/buffers.

**Question 16.** What if k=4 sources exist under a fan-in=3 limit?

**Answer:** Reduce the source count via merge passes or use a properly budgeted multi-level merge tree.

**Question 17.** With unsorted sources, is one heap head per source still valid?

**Answer:** No; the true minimum may sit behind a head.

**Question 18.** For an unsorted stream, how is Top K smallest solved with a heap?

**Answer:** Maintain a max-heap of size K, scanning all N records in O(N log K).

**Question 19.** What number should represent file EOF?

**Answer:** Never use a data number; use `null`/`Optional` or a separate EOF state.

**Question 20.** What should be done for an empty run?

**Answer:** Do not insert a dummy head into the heap; skip the EOF reader.

**Question 21.** Why verify record count after sorting?

**Answer:** To detect lost or duplicated records even if output order looks valid.

**Question 22.** Does the Java implementation automatically recover after a crash?

**Answer:** No; it is a demo and needs manifests plus a commit/restart protocol for crash-safe production.

**Question 23.** When should external merge sort not be chosen?

**Answer:** When data fits comfortably in RAM, or when random access / problem structure favors another method.

**Question 24.** What should an external-memory benchmark measure?

**Answer:** CPU time, blocks/bytes read and written, RAM, file descriptors, passes, throughput, and failure resilience.

## 18. Practice Exercises

**Exercise 1 — Fan-in:** Re-run the same input with k=2, 3, 4; record passes, output, and peak open readers.

**Exercise 2 — Stability:** Add duplicates across multiple runs and verify ordinals for equal keys strictly increase.

**Exercise 3 — Top K:** Test K=0, 1, 5, N, N+1 and rank=1, N, N+1; compare against the oracle.

**Exercise 4 — Top K distinct:** On each pop, increment count only when key changes; report the difference in scanned records.

**Exercise 5 — Binary format:** Use `BufferedInputStream`/`FileChannel` to write `long`+ordinal; measure I/O and verify correctness.

**Exercise 6 — Large file:** Create an input larger than RAM, prove the pipeline never calls `readAllLines`, and measure peak heap/buffers.

**Exercise 7 — Mid-pass failure:** Design a manifest and atomic swap so old runs are not lost if a new output fails.

**Exercise 8 — Unsorted Top K:** Implement a size-K max-heap over an unsorted stream and contrast complexity with k-way heap selection.

**Exercise 9 — Loser tree:** Replace `PriorityQueue` with a tournament tree for large k and measure comparator call counts.

## 19. Takeaways

**K-way merge** combines sorted runs using a **min-heap of heads**, without holding all data in RAM. Each record is emitted once, refilling solely from the popped run; one merge pass takes O(N log k) CPU in the standard model.

**External merge sort** sorts RAM-sized chunks into initial runs, then merges by fan-in across passes. With R0 initial runs and k≥2, passes scale as \(\lceil\log_kR_0\rceil\), with total block I/O near O((N/B)(1+P)) in an ideal model. Fan-in depends on RAM, buffers, heap, and file descriptors.

**Selection** on sorted runs can stop after K records for Top K or r records for rank r, while ensuring open sources never exceed fan-in. When duplicates exist, rank here counts **every record**, and stable output preserves **original ordinal** order.

A correct implementation must verify **heap invariants, EOF handling, run sortedness, record conservation, resource bounds, and intermediate-file durability**.
