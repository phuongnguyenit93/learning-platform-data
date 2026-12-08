# External Merge Sort

**External merge sort** is a sorting algorithm designed for datasets **larger than usable RAM**. Instead of attempting to load all data into an array and call `Arrays.sort`, the algorithm reads **a chunk that fits in memory**, sorts it, and writes it out as a **run** (a sorted file/segment). It then merges runs using a **multiway merge** (*k-way merge*) and, if there are too many runs for the memory budget or open-file limit, continues merging across **multiple passes** (*multi-pass merging*).

The distinguishing feature of this problem is that the primary cost is not only CPU comparisons, but also **the number of data blocks read/written between storage and RAM**. In the external-memory/I/O model, I/O is typically far more expensive than comparing data already in RAM, so the algorithm strives to read and write **sequentially and in blocks**, avoiding excessive random accesses.

This lesson explains in full:

- Why internal sorting is insufficient when data does not fit in RAM.
- The two phases: **initial run generation** and **merging multiple sorted runs**.
- K-way merging with a **min-heap** keeping only one head per run in the heap.
- Why **fan-in limits** and intermediate merge passes are necessary.
- Analysis in terms of N records, M records of RAM, and B records per I/O block; distinguishing I/O complexity from CPU complexity.
- Proofs of **correct ordering and preservation of all records, including duplicates**.
- Buffer limits, file descriptors, temporary files, stability, I/O errors, and recovery.
- A standalone **Java 17+ program** sorting 8-byte binary `long` records with bounded memory, cleaning up intermediate files, complete with examples and oracle tests against `Arrays.sort` on small data.

The goal is not to call every disk-using operation "external sorting," but to design a process that **does not require all N elements in RAM simultaneously** and has a clearly analyzed I/O cost.

## 1. When Is External Sorting Needed?

Suppose we must sort a file with:

\[
N=10^9\text{ records}.
\]

If each record is 8 bytes long, the data alone occupies:

\[
8N=8\cdot10^9\text{ bytes}\approx8\text{ GB (decimal)}.
\]

If the program has only 256 MiB of RAM allocated for sorting, the entire dataset certainly **cannot be held in a single RAM array simultaneously**.

Real-world scenarios include:

- Sorting months of logs prior to analysis.
- Sorting transactions by timestamp or customer ID.
- Preparing sorted key files for a merge join.
- Sorting intermediate data inside a database engine.
- Sorting key lists when building indexes or reorganizing files.
- Processing scientific datasets exceeding single-process memory limits.
- Distributed datasets whose shards are **locally sorted**, requiring a globally sorted output.

In these cases, the approach:

~~~java
long[] all = readEntireFileIntoArray();
Arrays.sort(all);
writeEntireArray(all);
~~~

is unsuitable if the memory required for `all` exceeds the limit. Reading the file via streams instead of `readAllBytes` is only the first step; the algorithm must also **avoid accumulating all data in another structure** such as `ArrayList<Long>`.

## 2. Two Types of Memory and Cost Differences

**RAM** has low access latency and suits internal sorting algorithms.

**External memory** consists of SSD/HDD or other storage devices, typically characterized by:

- Larger capacity than RAM available to one process.
- Higher efficiency when transferring data in blocks.
- Overhead for file opens, seeks, I/O waits, data transfer, and buffer flushes.
- Limits on concurrent read/write streams and open file descriptors.

Comparing two `long` values in RAM is typically negligible compared to performing a disk read when data is not already cached. Thus, in external sorting we care heavily about **sequential scan passes** and **number of merge passes**.

### Do Not Absolutize This

On modern SSDs, the random-vs.-sequential gap can be smaller than on HDDs; OS caches may retain most data; compression, network, and CPU can become bottlenecks. Still, the **block cost model** remains a useful tool for designing algorithms and avoiding unnecessary O(N²) disk operations.

## 3. Problem Parameters

Use the following notation:

| Symbol | Meaning |
|---|---|
| **N** | Total number of records to sort |
| **M** | Number of records holdable in RAM for run generation |
| **B** | Number of records in one effective I/O transfer block |
| **F** | Number of runs mergeable simultaneously (*fan-in*) |
| **R₀** | Number of initial runs |
| **P** | Number of merge passes after run generation |

Assume:

\[
N\ge0,\qquad M\ge1,\qquad B\ge1,\qquad F\ge2.
\]

If each initial run holds at most M records, the number of runs is:

\[
\boxed{R_0=\left\lceil\frac{N}{M}\right\rceil.}
\]

For N=0, by convention R₀=0.

In each merge pass with fan-in F, the run count decreases approximately as:

\[
R_{t+1}=\left\lceil\frac{R_t}{F}\right\rceil.
\]

If \(R_0>1\), the number of merge passes needed until one run remains is:

\[
\boxed{P=\left\lceil\log_F R_0\right\rceil.}
\]

If \(R_0\in\{0,1\}\), P=0: no merging is needed.

### M Is a Data Budget, Not Necessarily Total RAM

In the Java demonstration code, the parameter `chunkRecords` corresponds to M **records per initial run**. However, the process also needs read/write buffers, counters, a priority queue, stream objects, and JVM memory.

Therefore, never set:

~~~text
M = 100 million long records
~~~

just because RAM is 800 MB while ignoring all auxiliary overhead. Calculate a **realistic budget with headroom**.

## 4. Two Main Phases of External Merge Sort

A clear architecture consists of:

**Phase 1 — Run generation:**

1. Read at most M records from the input file.
2. Sort them in RAM.
3. Write them to a run on disk.
4. Repeat until input is exhausted.

Each run is sorted, though runs are **not necessarily sorted relative to one another**.

**Phase 2 — Merge passes:**

1. Select up to F sorted runs.
2. Open a buffered reader for each run.
3. Use a min-heap holding the **first unconsumed record** of each run.
4. Repeatedly remove the smallest record and write it to the output run.
5. Whenever a run still has elements, pull the next element from that same run into the heap.
6. Repeat for remaining groups of runs.
7. If multiple runs still remain after a pass, perform another pass.

The key idea is: **merge already-ordered runs**, rather than re-sorting all data with an in-RAM sort.

~~~text
Unsorted input file
       |
       v
[Read RAM-sized chunk] -> [Sort in RAM] -> run_0
[Read RAM-sized chunk] -> [Sort in RAM] -> run_1
[Read RAM-sized chunk] -> [Sort in RAM] -> run_2
...
       |
       v
Merge groups of up to F runs -> larger runs
       |
       v
If multiple runs remain, repeat across passes
       |
       v
One globally sorted run -> output file
~~~

## 5. How Are Initial Runs Generated?

Suppose data has 17 numbers and RAM can hold at most 4 records in an array for sorting:

~~~text
12, -3, 7, 7,
0, 18, -10, 4,
4, 99, 1, -1,
5, 3, 8, -10,
2
~~~

Read 4 records at a time, sort, and write:

| Run | Original records | Run contents after sorting |
|---|---|---|
| R0 | [12,-3,7,7] | [-3,7,7,12] |
| R1 | [0,18,-10,4] | [-10,0,4,18] |
| R2 | [4,99,1,-1] | [-1,1,4,99] |
| R3 | [5,3,8,-10] | [-10,3,5,8] |
| R4 | [2] | [2] |

Number of runs:

\[
\boxed{R_0=\lceil17/4\rceil=5.}
\]

Each run is **in nondecreasing order**. Yet we cannot simply concatenate:

~~~text
R0 + R1 + R2 + R3 + R4
~~~

because -10 in R1 must precede many elements in R0.

### Final Run With Fewer Than M Elements

This is completely normal. If N is not divisible by M, the final run holds only:

\[
N\bmod M
\]

elements (when the remainder is nonzero). Never pad the final run with dummy values like 0, `Long.MAX_VALUE`, or negative numbers and forget to remove them; those values would become real records in the result.

### What Is a Run on Disk?

A run can be:

- A separate temporary file containing sorted records.
- A segment with an offset and length inside a larger file.
- A data object on distributed storage.

The Java code chooses the simplest approach: **each run is a separate binary file**, accompanied by its record `count`, and intermediate files are deleted once no longer needed.

## 6. Merging Two Sorted Runs

Before k-way merge, consider merging two sequences:

~~~text
A = [-3,  7, 7, 12]
B = [-10, 0, 4, 18]
~~~

Maintain a **pointer** at the front of each run:

1. Compare -3 and -10; take -10 from B.
2. Compare -3 and 0; take -3 from A.
3. Compare 7 and 0; take 0 from B.
4. Compare 7 and 4; take 4 from B.
5. Compare 7 and 18; take 7 from A.
6. Continue until one run is exhausted.
7. Copy the remainder of the other run.

Result:

~~~text
[-10, -3, 0, 4, 7, 7, 12, 18]
~~~

From start to finish, we **never need to read both entire runs into RAM**. Only the head pointer/buffer of each run and an output buffer are needed.

### Two-Way vs. Multiway Merge

A *2-way merge* opens only two input runs at a time. With thousands of runs, the number of passes can be high:

\[
P\approx\lceil\log_2 R_0\rceil.
\]

If RAM and file limits allow opening F runs simultaneously, F-way merging reduces passes to:

\[
P\approx\lceil\log_F R_0\rceil.
\]

This is why **multiway merge** is a crucial optimization of external merge sort.

## 7. Merging F Runs with a Min-Heap

Suppose there are F sorted runs. Each run has a reader head, with unused records behind it.

We only need to store in the min-heap:

\[
(value,\ runId)
\]

corresponding to the **current head record** of each non-exhausted run.

Procedure:

~~~text
for each run i:
    read its first record if present
    put (value, i) into minHeap

while minHeap not empty:
    (value, i) = removeMin()
    write value to output

    if run i still has records:
        next = read next record from run i
        put (next, i) into minHeap
~~~

Heap size:

\[
\boxed{\le F.}
\]

Each record is **removed once** and, unless the run is empty, the source just popped supplies **at most one new element**.

### Why Is the Next Smallest Pending Element Always in the Heap?

Each run is sorted in nondecreasing order. For run i, its **first unemitted** record is never larger than any remaining unemitted record in that run.

Since the heap holds the exact current head of every non-empty run, the smallest element across **all unused data** must be one of those heads. The min-heap selects the smallest among them, so the record just written is **no greater than** any record written afterward.

### CPU Cost

With T records across the group of F runs:

- T `removeMin` extractions.
- T insertions of next elements into the heap, except when runs exhaust.
- Each heap operation takes O(log F).

Hence:

\[
\boxed{O(T\log F)\text{ heap operations}}
\]

for one F-way merge.

The heap holds at most F elements, **not all T elements**.

## 8. Why Does Each Run Need a Buffer?

If every `readLong()` call triggers a separate 8-byte disk I/O, the program will issue vast numbers of tiny requests. Proper design allocates:

- **One input buffer** for each run being merged.
- **One output buffer** for the result run.
- **A min-heap** holding each run's head.

With F input streams, each buffer of length \(B_{\text{bytes}}\) bytes:

\[
\boxed{\text{Merge buffer RAM}\approx(F+1)B_{\text{bytes}}}
\]

plus heap and stream object overhead.

In the record-based model, if one block holds B records, merge buffer memory scales as:

\[
\boxed{O(FB+F).}
\]

### A Practical Fan-In Constraint

If the RAM budget for merging is \(M_{\text{bytes}}\), F cannot be chosen arbitrarily large. At least one buffer per input and one output buffer are required, so roughly:

\[
(F+1)B_{\text{bytes}}+\text{overhead}
\le M_{\text{bytes}}.
\]

Beyond memory, the OS limits the **number of simultaneously open files**, because each input run needs a file descriptor.

Thus F is usually chosen from **both RAM budget and file descriptors**. Setting F too high can cause `Too many open files`, exhaust buffer memory, or hurt performance via I/O contention.

### The Limit Does Not Scale with Record Count N

A file with 1 billion records does not mean opening 1 billion readers. We open only F runs per group and merge them into larger runs. Hence open descriptors remain O(F), not O(R₀) or O(N).

## 9. Multiple Merge Passes When Too Many Runs Exist

Returning to the example N=17, M=4:

\[
R_0=5.
\]

Suppose fan-in F=3. We cannot merge all 5 runs in one group because the design cap allows only 3 inputs.

**First merge pass:**

- Group 1: merge R0, R1, R2 → run T0 containing 12 records.
- Group 2: merge R3, R4 → run T1 containing 5 records.

Two runs after pass 1:

~~~text
T0 = [-10, -3, -1, 0, 1, 4, 4, 7, 7, 12, 18, 99]
T1 = [-10, 2, 3, 5, 8]
~~~

Remaining:

\[
R_1=\lceil5/3\rceil=2.
\]

**Second merge pass:**

- Merge T0 and T1 → a single run containing 17 records.

Result:

~~~text
[-10, -10, -3, -1, 0, 1, 2, 3, 4,
  4, 5, 7, 7, 8, 12, 18, 99]
~~~

Number of merge passes:

\[
\boxed{P=\lceil\log_3 5\rceil=2.}
\]

The number of **groups actually merged** is 3: two groups in the first pass and one group in the second pass.

### What About a Group with Only One Run?

If a pass has a run count not divisible by F, the final group may hold only 1 run.

For example, F=3 with 7 runs:

~~~text
7 -> 3 -> 1
      ^
      third group in pass 1 has only 1 run
~~~

A singleton run is already sorted and can be **carried straight to the next pass** without reading or rewriting it. The Java demonstration uses this to avoid unnecessary I/O.

However, groups with more than one run must be genuinely merged; never concatenate their files and claim to have a sorted run.

## 10. I/O Passes: The N–M–B Model

In the external-memory model, suppose:

- N records to sort.
- RAM allows processing M records during run generation.
- One transfer between disk and memory moves B records.
- Fan-in F fits the buffer/file-descriptor budget.

### A. Initial Run Generation

Reads the entire input once and writes all runs once:

\[
\boxed{\text{I/O generation}=O(N/B)}
\]

in block order, since both reads and writes are around N/B (a constant factor of 2).

### B. Each Merge Pass

When a pass merges all runs into a new generation of runs, each record is essentially:

- Read from an old run.
- Written to a new run.

Hence each pass incurs:

\[
\boxed{O(N/B)\text{ block I/Os}.}
\]

If singleton runs carry forward without rewriting, actual I/O can be slightly below the upper bound.

### C. Total Passes

With:

\[
R_0=\lceil N/M\rceil,\quad
P=\lceil\log_F R_0\rceil
\]

(for R₀>1), we obtain:

\[
\boxed{\text{I/O}=O\left(\frac NB(1+P)\right).}
\]

A common equivalent expression:

\[
\boxed{O\left(
\frac NB
\left[1+\log_F\left(\frac NM\right)\right]
\right)}
\]

with N≤M handled separately and block counts rounded appropriately.

If F can be chosen around \(M/B\) in an ideal model, the bound is often written:

\[
\boxed{O\left(
\frac NB \log_{M/B}\frac NB
\right)}
\]

for the appropriate external-memory sorting regime, omitting constants, the base scan, and rounding.

### D. The Java Version Adds One Final Copy

For clarity and guaranteed cleanup of all temporary files, the Java code:

1. Generates temporary runs.
2. Merges down to **one final temporary run**.
3. Calls `Files.copy` to copy that temporary run to the caller's chosen output path.

This final step **reads and writes all N records once more**, adding O(N/B) block I/Os. Thus:

\[
\boxed{\text{Demo I/O}=O\left(\frac NB(2+P)\right)}
\]

including generation, merge passes, and final copy; this has the **same asymptotic order** as writing the final merge pass directly to output, though the actual read/write count differs.

Do not ignore final copy cost when planning for a file of hundreds of GB.

## 11. Analyzing CPU Separately from I/O

**Run generation:** R₀ calls to in-RAM sort, each run up to length M. Total comparison cost is typically:

\[
O(N\log M).
\]

**One merge pass:** every record passes through the heap at O(log F) per operation, so:

\[
O(N\log F)
\]

for one full pass.

**P merge passes:**

\[
\boxed{O(N\log M+PN\log F)}
\]

operations/comparisons at a simple model level.

If F is constant and P grows, CPU time scales with merge passes. Increasing F makes each heap operation costlier while potentially reducing passes. Tuning must balance **passes**, **open files**, **buffers**, and real I/O efficiency.

### Do Not Confuse CPU and I/O Complexity

Two algorithms can both perform O(N log N) comparisons yet differ dramatically in disk reads/writes. When data is many times larger than RAM, the I/O difference usually dictates performance.

The N–M–B model focuses on **block transfers**, without promising a wall-clock runtime in seconds across all SSDs, HDDs, or cloud storage.

## 12. Run Generation Invariants

After generating a run containing m records:

1. The run is sorted in nondecreasing order.
2. The run contains **the exact m records** read from the corresponding input slice, with none added or dropped.
3. Across all runs, every input record is written **exactly once**.

**Reasoning:**

- The chunk array read is passed to `Arrays.sort`, placing chunk values in nondecreasing order.
- In-RAM sorting is a **permutation**, altering neither element count nor values.
- Chunks are contiguous and non-overlapping, and each chunk's record count is tracked explicitly, including a final chunk smaller than M.

Therefore, the union of all runs forms the **exact same multiset** as the input file.

Merely "having each run sorted" is insufficient for a **globally sorted file**; the merge phase must preserve this invariant while combining runs.

## 13. K-Way Merge Invariants and Proof of Correctness

Assume each input run is sorted in nondecreasing order.

Loop invariant during merge:

- The heap contains the **exact first unemitted record** of every run that still has records.
- Records emitted to the output form a **nondecreasing sequence**.
- Every read record is written once; unwritten records remain either in the heap or further back in their respective runs.

**Base case:** no record has been emitted yet, so the empty output is trivially sorted. The heap is initialized with the head of each non-empty run.

**Inductive step:** let h be the smallest element in the heap. Because each run is sorted, the head of a run is no larger than any unemitted element in that run; and h is the smallest among all heads. Therefore h is the smallest element **across all unemitted data**. Writing h to output preserves nondecreasing order. Loading the next head from that exact run restores the heap invariant.

**Termination:** when the heap is empty, no run has remaining records. Every record passed through the heap once (or equivalent read/write), so the output holds the **exact input multiset**, sorted nondecreasingly.

By induction, every run produced by a merge pass is also sorted and preserves the multiset of its source runs. After P passes leave one run, it is the **exact globally sorted file**.

### Two Independent Verification Criteria

A correct sorting result requires:

1. **Sortedness:** every adjacent pair satisfies \(b[i]\le b[i+1]\).
2. **Permutation/multiset:** every value appears **the exact number of times as in the input**, with no missing or extra entries.

Checking sortedness alone is insufficient: a file of all zeros is "sorted" yet wrong. Checking only record count or sum is also insufficient: two distinct multisets can share count and sum.

In small tests, `Arrays.sort` provides an oracle for **element-by-element** comparison, simultaneously verifying order and multiset.

## 14. Duplicate Records and Stability

### Data Consisting Only of Long Integers

If two records both have value 7, we must still write 7 **twice**. The priority queue must not use a `Set` or deduplicating structure.

In the Java code, the heap stores:

~~~text
(value, runIndex)
~~~

and compares `value` first, then `runIndex` for a deterministic choice when two run heads tie.

With **only a single long** per record, *stability* is unobservable: equal records carry no payload to distinguish them.

### If Each Record Has a Key and Payload

For example:

~~~text
(key=7, event="A")
(key=7, event="B")
~~~

A **stable** sort must keep A before B because they share the key and A appeared earlier in the input.

To guarantee stability across multiple runs and merge passes, there are two approaches:

1. Attach an **initial global position** `originalOrdinal` and compare by the composite key `(key, originalOrdinal)`.
2. Use a stable local sort, keep runs ordered by source position, and preserve tie-breaking by earlier run index across all merge passes.

Attaching an ordinal is generally easier to reason about, at the cost of larger records and extra I/O. The Java code here sorts **plain longs**, carries no payload, and does not claim to be a stable-sorting example for records with duplicate keys.

## 15. File Format: Fixed Binary or Text?

External merge sort can handle CSV, JSON Lines, TSV, binary records, or database pages. However, format choice affects parsing, memory, and I/O cost.

### Text Format Example

~~~text
12
-3
7
7
0
~~~

Pros: human-readable, easy to construct manually.

Cons: variable line lengths; requires parsing numbers; if a line is huge or malformed, `BufferedReader.readLine()` can allocate a giant string before detecting an error unless line length is bounded.

### 8-Byte Fixed Binary Long Example

The Java code uses **exactly 8 bytes per record** via `DataOutputStream.writeLong` / `DataInputStream.readLong`, big-endian per Java Data Streams.

Pros:

- Fixed length per record.
- No numeric string parsing.
- Record count computable via `Files.size(file)/8`.
- Buffered record-by-record reading without loading the whole file.
- Supports `Long.MIN_VALUE`, `Long.MAX_VALUE`, negative values, and duplicates.

A valid file must have a byte length divisible by 8. If 1..7 trailing bytes remain, data may be truncated mid-record; the program **fails with an error** instead of silently ignoring the final record.

### Format Warning

A file containing UTF-8 text integers is **not** an 8-byte binary file. Do not feed CSV or text files directly into this lesson's Java function expecting sorted numbers; a validated parsing/conversion stage is needed first.

In the automated example, `main` creates a sample binary file using `writeLong` before calling external sort.

## 16. Standalone Java 17+ Program

Save the program as **ExternalMergeSortDemo.java**. It uses standard library components:

- `Arrays.sort(long[])` to build runs in RAM.
- `BufferedInputStream`, `BufferedOutputStream`, and `DataInputStream`/`DataOutputStream` for buffered sequential I/O.
- `PriorityQueue` as a min-heap holding only one head per run.
- `Path` / `Files` to create, merge, and delete temporary files.
- `Run(path,count)` tracking how many records each run contains.
- `SortStats(records,initialRuns,mergePasses,mergeGroups)` reporting pass and run counts.

**API Contract:**

- `input`: valid binary file of N 8-byte signed `long` records, not modified concurrently during sorting.
- `output`: destination path **distinct from** input; output's parent directory already exists. If output already exists and differs from input, the code may overwrite it.
- `chunkRecords>=1` is the maximum RAM records per run generation batch.
- `fanIn>=2` is the maximum runs merged in one group.
- Temporary files are placed in an OS-managed temp directory and cleaned up on success or normal exceptions.
- Empty input is supported; output is also an empty file.
- **Does not guarantee atomic output** on mid-flight I/O errors; no resume or checkpointing is designed in this educational version.

~~~java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Random;

public class ExternalMergeSortDemo {
    private static final int BUFFER_BYTES = 8 * 1024;

    record Run(Path path, long count) {}

    record Head(long value, int runIndex) {}

    record SortStats(
        long records, int initialRuns,
        int mergePasses, long mergeGroups
    ) {}

    // A group of open inputs that are all closed even if one
    // reader or the output writer fails.
    static final class Readers implements AutoCloseable {
        private final List<DataInputStream> opened =
            new ArrayList<>();

        DataInputStream open(Path path) throws IOException {
            DataInputStream stream = new DataInputStream(
                new BufferedInputStream(
                    Files.newInputStream(path), BUFFER_BYTES
                )
            );
            opened.add(stream);
            return stream;
        }

        @Override
        public void close() throws IOException {
            IOException problem = null;
            for (DataInputStream stream : opened) {
                try {
                    stream.close();
                } catch (IOException e) {
                    if (problem == null) {
                        problem = e;
                    } else {
                        problem.addSuppressed(e);
                    }
                }
            }
            if (problem != null) {
                throw problem;
            }
        }
    }

    static DataOutputStream openOutput(Path path)
            throws IOException {
        return new DataOutputStream(
            new BufferedOutputStream(
                Files.newOutputStream(path), BUFFER_BYTES
            )
        );
    }

    // Phase 1: load at most chunkRecords longs into one array.
    static List<Run> generateRuns(
        Path input, long recordCount, int chunkRecords,
        Path tempDir, List<Path> allTempFiles
    ) throws IOException {
        List<Run> runs = new ArrayList<>();

        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(
                    Files.newInputStream(input), BUFFER_BYTES
                ))) {

            long remaining = recordCount;
            while (remaining > 0L) {
                int take = (int) Math.min(
                    remaining, (long) chunkRecords
                );
                long[] chunk = new long[take];
                for (int i = 0; i < take; i++) {
                    chunk[i] = in.readLong();
                }

                Arrays.sort(chunk);

                Path runPath = Files.createTempFile(
                    tempDir, "run-", ".bin"
                );
                allTempFiles.add(runPath);

                try (DataOutputStream out =
                        openOutput(runPath)) {
                    for (long value : chunk) {
                        out.writeLong(value);
                    }
                }

                runs.add(new Run(runPath, take));
                remaining -= take;
            }
        }
        return runs;
    }

    // Merge between 2 and fanIn sorted runs.
    // Only one current head per input run is in the heap.
    static Run mergeGroup(List<Run> group, Path target)
            throws IOException {
        int f = group.size();
        long[] remaining = new long[f];
        DataInputStream[] inputStreams =
            new DataInputStream[f];

        long totalRecords = 0L;
        for (Run run : group) {
            totalRecords = Math.addExact(
                totalRecords, run.count()
            );
        }

        PriorityQueue<Head> heap = new PriorityQueue<>(
            Comparator.comparingLong(Head::value)
                .thenComparingInt(Head::runIndex)
        );

        try (Readers readers = new Readers();
                DataOutputStream out = openOutput(target)) {

            for (int i = 0; i < f; i++) {
                inputStreams[i] = readers.open(group.get(i).path());
                remaining[i] = group.get(i).count();

                if (remaining[i] > 0L) {
                    long first = inputStreams[i].readLong();
                    remaining[i]--;
                    heap.add(new Head(first, i));
                }
            }

            while (!heap.isEmpty()) {
                Head head = heap.remove();
                out.writeLong(head.value());

                int source = head.runIndex();
                if (remaining[source] > 0L) {
                    long next = inputStreams[source].readLong();
                    remaining[source]--;
                    heap.add(new Head(next, source));
                }
            }
        }
        return new Run(target, totalRecords);
    }

    // Called when temporary runs are no longer needed.
    static void cleanTemp(List<Path> paths, Path dir)
            throws IOException {
        IOException problem = null;

        for (int i = paths.size() - 1; i >= 0; i--) {
            try {
                Files.deleteIfExists(paths.get(i));
            } catch (IOException e) {
                if (problem == null) {
                    problem = e;
                } else {
                    problem.addSuppressed(e);
                }
            }
        }

        try {
            Files.deleteIfExists(dir);
        } catch (IOException e) {
            if (problem == null) {
                problem = e;
            } else {
                problem.addSuppressed(e);
            }
        }

        if (problem != null) {
            throw problem;
        }
    }

    // External merge sort for a binary long file (8 bytes/record).
    static SortStats externalSort(
        Path input, Path output,
        int chunkRecords, int fanIn
    ) throws IOException {
        if (chunkRecords < 1) {
            throw new IllegalArgumentException(
                "chunkRecords must be positive"
            );
        }
        if (fanIn < 2) {
            throw new IllegalArgumentException(
                "fanIn must be at least 2"
            );
        }
        if (!Files.isRegularFile(input)) {
            throw new IOException(
                "input must be an existing regular file"
            );
        }

        Path absoluteInput = input.toAbsolutePath().normalize();
        Path absoluteOutput = output.toAbsolutePath().normalize();
        if (absoluteInput.equals(absoluteOutput)
                || (Files.exists(output)
                    && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "input and output must be different files"
            );
        }

        long inputBytes = Files.size(input);
        if (inputBytes % Long.BYTES != 0L) {
            throw new IOException(
                "binary file length must be a multiple of 8"
            );
        }

        long records = inputBytes / Long.BYTES;
        Path scratch = Files.createTempDirectory(
            "external-merge-"
        );
        List<Path> allTempFiles = new ArrayList<>();

        try {
            List<Run> runs = generateRuns(
                input, records, chunkRecords,
                scratch, allTempFiles
            );
            int initialRuns = runs.size();
            int passes = 0;
            long mergedGroups = 0L;

            while (runs.size() > 1) {
                List<Run> nextRuns = new ArrayList<>();

                for (int first = 0; first < runs.size();) {
                    // Difference first..end <= fanIn.
                    // This formulation avoids first+fanIn overflow.
                    int end = first + Math.min(
                        fanIn, runs.size() - first
                    );
                    List<Run> group = runs.subList(first, end);

                    if (group.size() == 1) {
                        // Already sorted: carry without rereading.
                        nextRuns.add(group.get(0));
                    } else {
                        Path mergedFile = Files.createTempFile(
                            scratch, "merged-", ".bin"
                        );
                        allTempFiles.add(mergedFile);

                        Run merged = mergeGroup(
                            group, mergedFile
                        );
                        nextRuns.add(merged);
                        mergedGroups++;

                        // Their data is already in mergedFile.
                        for (Run old : group) {
                            Files.deleteIfExists(old.path());
                        }
                    }

                    first = end;
                }

                runs = nextRuns;
                passes++;
            }

            if (runs.isEmpty()) {
                // A valid empty input produces an empty output.
                Files.write(output, new byte[0]);
            } else {
                // Simple final copy adds one sequential I/O pass.
                Files.copy(
                    runs.get(0).path(), output,
                    StandardCopyOption.REPLACE_EXISTING
                );
            }

            return new SortStats(
                records, initialRuns, passes, mergedGroups
            );
        } finally {
            // Successful and failed operations both clean scratch.
            // A cleanup exception can replace the original exception.
            cleanTemp(allTempFiles, scratch);
        }
    }

    // DEMO/TEST ONLY: materializes a small array to make an oracle.
    // Never use this helper to load a truly huge output file.
    static long[] readSmallForDemo(Path file)
            throws IOException {
        long bytes = Files.size(file);
        if (bytes % Long.BYTES != 0L
                || bytes / Long.BYTES > 2000L) {
            throw new IOException(
                "demo reader only accepts <=2000 long records"
            );
        }

        long[] result = new long[(int) (bytes / Long.BYTES)];
        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(
                    Files.newInputStream(file), BUFFER_BYTES
                ))) {
            for (int i = 0; i < result.length; i++) {
                result[i] = in.readLong();
            }
        }
        return result;
    }

    // DEMO/TEST ONLY: create small, known binary inputs.
    static void writeSmallForDemo(Path file, long[] values)
            throws IOException {
        try (DataOutputStream out = openOutput(file)) {
            for (long value : values) {
                out.writeLong(value);
            }
        }
    }

    // Compare actual external sort to independent in-memory
    // Arrays.sort, on SMALL inputs only.
    static void verifyRandomCases() throws IOException {
        Random random = new Random(513L);
        Path dir = Files.createTempDirectory("merge-test-");
        Path input = dir.resolve("input.bin");
        Path output = dir.resolve("output.bin");

        try {
            for (int test = 0; test < 200; test++) {
                int n = random.nextInt(120);
                long[] values = new long[n];

                for (int i = 0; i < n; i++) {
                    int type = random.nextInt(8);
                    if (type == 0) {
                        values[i] = Long.MIN_VALUE;
                    } else if (type == 1) {
                        values[i] = Long.MAX_VALUE;
                    } else {
                        values[i] = random.nextInt(301) - 150;
                    }
                }

                int chunk = 1 + random.nextInt(17);
                int fanIn = 2 + random.nextInt(6);
                writeSmallForDemo(input, values);

                SortStats stats = externalSort(
                    input, output, chunk, fanIn
                );
                long[] expected = values.clone();
                Arrays.sort(expected);
                long[] actual = readSmallForDemo(output);

                if (!Arrays.equals(actual, expected)) {
                    throw new AssertionError(
                        "sorted output differs on test " + test
                    );
                }
                int expectedRuns =
                    (n + chunk - 1) / chunk;
                if (stats.records() != n
                        || stats.initialRuns() != expectedRuns
                        || Files.size(output)
                            != (long) n * Long.BYTES) {
                    throw new AssertionError(
                        "record/run count differs on test " + test
                    );
                }

                int expectedPasses = 0;
                int countRuns = expectedRuns;
                while (countRuns > 1) {
                    countRuns = (countRuns + fanIn - 1)
                        / fanIn;
                    expectedPasses++;
                }
                if (stats.mergePasses() != expectedPasses) {
                    throw new AssertionError(
                        "merge passes differ on test " + test
                    );
                }
            }
            System.out.println(
                "Random file-sorting checks: PASS (200 cases)"
            );
        } finally {
            Files.deleteIfExists(input);
            Files.deleteIfExists(output);
            Files.deleteIfExists(dir);
        }
    }

    public static void main(String[] args) throws IOException {
        long[] sample = {
            12, -3, 7, 7, 0, 18, -10, 4, 4,
            99, 1, -1, 5, 3, 8, -10, 2
        };
        Path dir = Files.createTempDirectory(
            "merge-demo-"
        );
        Path input = dir.resolve("input.bin");
        Path output = dir.resolve("sorted.bin");
        Path emptyInput = dir.resolve("empty.bin");
        Path emptyOutput = dir.resolve("empty-sorted.bin");
        Path singleInput = dir.resolve("single.bin");
        Path singleOutput = dir.resolve("single-sorted.bin");
        Path truncated = dir.resolve("truncated.bin");

        try {
            writeSmallForDemo(input, sample);

            SortStats stats = externalSort(
                input, output, 4, 3
            );
            long[] sorted = readSmallForDemo(output);
            long[] reference = sample.clone();
            Arrays.sort(reference);

            System.out.println(
                "Source: " + Arrays.toString(sample)
            );
            System.out.println(
                "Sorted: " + Arrays.toString(sorted)
            );
            System.out.println("Records: " + stats.records());
            System.out.println(
                "Initial runs: " + stats.initialRuns()
            );
            System.out.println(
                "Merge passes: " + stats.mergePasses()
            );
            System.out.println(
                "Merge groups: " + stats.mergeGroups()
            );
            System.out.println(
                "Matches Arrays.sort: "
                + Arrays.equals(sorted, reference)
            );

            writeSmallForDemo(emptyInput, new long[0]);
            SortStats emptyStats = externalSort(
                emptyInput, emptyOutput, 4, 3
            );
            System.out.println(
                "Empty input: records=" + emptyStats.records()
                + ", runs=" + emptyStats.initialRuns()
                + ", passes=" + emptyStats.mergePasses()
                + ", bytes=" + Files.size(emptyOutput)
            );

            writeSmallForDemo(
                singleInput, new long[] {11, -2, 5}
            );
            SortStats singleStats = externalSort(
                singleInput, singleOutput, 4, 3
            );
            System.out.println(
                "Single run: records=" + singleStats.records()
                + ", runs=" + singleStats.initialRuns()
                + ", passes=" + singleStats.mergePasses()
                + ", result="
                + Arrays.toString(readSmallForDemo(singleOutput))
            );

            try {
                externalSort(
                    input, dir.resolve("rejected.bin"), 4, 1
                );
            } catch (IllegalArgumentException e) {
                System.out.println(
                    "Invalid fan-in rejected: " + e.getMessage()
                );
            }

            Files.write(truncated, new byte[] {1, 2, 3});
            try {
                externalSort(
                    truncated, dir.resolve("broken-output.bin"),
                    4, 3
                );
            } catch (IOException e) {
                System.out.println(
                    "Truncated record rejected: " + e.getMessage()
                );
            }
        } finally {
            Files.deleteIfExists(input);
            Files.deleteIfExists(output);
            Files.deleteIfExists(emptyInput);
            Files.deleteIfExists(emptyOutput);
            Files.deleteIfExists(singleInput);
            Files.deleteIfExists(singleOutput);
            Files.deleteIfExists(truncated);
            Files.deleteIfExists(dir);
        }

        verifyRandomCases();
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 ExternalMergeSortDemo.java
java ExternalMergeSortDemo
~~~

**Exact expected stdout:**

~~~text
Source: [12, -3, 7, 7, 0, 18, -10, 4, 4, 99, 1, -1, 5, 3, 8, -10, 2]
Sorted: [-10, -10, -3, -1, 0, 1, 2, 3, 4, 4, 5, 7, 7, 8, 12, 18, 99]
Records: 17
Initial runs: 5
Merge passes: 2
Merge groups: 3
Matches Arrays.sort: true
Empty input: records=0, runs=0, passes=0, bytes=0
Single run: records=3, runs=1, passes=0, result=[-2, 5, 11]
Invalid fan-in rejected: fanIn must be at least 2
Truncated record rejected: binary file length must be a multiple of 8
Random file-sorting checks: PASS (200 cases)
~~~

**Distinguishing sample files from true external-memory files:** `readSmallForDemo` intentionally allocates an array to check results **on at most 2,000 records**. This helper is **not on the main sorting path** and must never be used to inspect a multi-GB file. In real applications, verifying large outputs requires **streaming** passes checking adjacent pairs plus reliable multiset/checksum checks as appropriate.

## 17. Detailed Explanation of the Java Design

### A. Fixed 8-Byte Long Records

`DataOutputStream.writeLong` and `DataInputStream.readLong` use the same Java Data Streams format. This avoids text-parsing dependencies and lets record count be computed from file size.

If a source has 3 bytes, then:

\[
3\bmod8\ne0.
\]

The program throws `IOException` with a size message instead of reading "half a record." If the file is altered after the size check, `readLong` can still throw `EOFException`; that is a valid I/O failure to propagate to the caller.

### B. Run Record Holding Path and Element Count

`Run(Path path,long count)` bounds the number of `readLong` calls per run, even when a run is empty or at the tail.

For an initial run, `count` is the records read from the chunk; for a merged run, `count` equals the sum of its source runs' counts.

Do not rely on a sentinel `Long.MAX_VALUE` to mark "end of run," because `Long.MAX_VALUE` can be a **valid input value**.

### C. Heap Holding One Head per Run

`Head(value,runIndex)` identifies the current record and its source. When the heap removes a `Head`, we load **exactly one next value from that same `runIndex`**, if available.

Loading all records of all runs into the heap reverts to O(N) memory, defeating the purpose of external sort.

### D. Comparing Signed Longs Properly

`Comparator.comparingLong(Head::value)` compares `long` values accurately.

Never write:

~~~java
(a, b) -> (int) (a.value() - b.value())
~~~

because subtracting two `long`s can overflow, and casting to `int` can also discard high bits. A broken comparator violates min-heap invariants, especially with `Long.MIN_VALUE` and `Long.MAX_VALUE`.

### E. Carrying Forward Singleton Runs

If a pass leaves only one run in the last group, it is already sorted and moves directly into `nextRuns`. No pointless read-and-write copy is made.

This is a small I/O optimization that matters when N is large. The loop still shrinks the run count every pass because `fanIn>=2` and at least two runs exist at the start of any pass.

### F. Deleting Source Runs After Merging

Once `mergeGroup` finishes writing and closing the new run file, the old runs in that group are deleted. Without deleting them, temporary disk usage would grow across passes.

All paths are recorded in `allTempFiles` so `finally` attempts cleanup on both success and failure. Calling `deleteIfExists` on a run already deleted in an earlier pass is safe.

### G. Ensuring Input and Output Differ

Avoid reading from a file while simultaneously overwriting that same file, because writing output can corrupt unread input data.

The code compares normalized absolute paths and uses `Files.isSameFile` when output already exists to catch two paths pointing to the same file. Production applications must also account for symlinks, hard links, write permissions, and atomic output publishing.

### H. Simultaneously Open Files

During a merge group of f runs:

- f `DataInputStream` instances.
- One `DataOutputStream`.

At most roughly f+1 group streams plus internal resources are open. The program opens **one group** at a time, never all initial runs at once.

### I. The Final Copy Step

When one run remains, `Files.copy` copies it to `output`. This is simple, yet adds **one extra N-record transfer** and provides no atomic output guarantee on failure. In a real product, write the final run directly to a temporary file alongside `output` and perform a **rename/atomic move** when supported by the filesystem, or design a two-phase commit.

## 18. Independent Oracle Testing

The program runs 200 tests with seed `513L`:

- n chosen in \([0,119]\).
- Values sampled from a small range with negative numbers, duplicates, and occasional `Long.MIN_VALUE` or `Long.MAX_VALUE`.
- `chunkRecords` from 1 to 17.
- `fanIn` from 2 to 7.
- Writes each test to a small binary file.
- Runs **the actual `externalSort` function** (genuinely creating and merging run files).
- Reads the small output and compares against `Arrays.sort(values.clone())`.
- Checks record count, initial run count, merge pass count, and output byte size.

The `Arrays.sort` oracle on small arrays is **independent of the k-way merge structure**. Element-by-element equality verifies both ordering and multiset preservation.

### Why Include Long Min/Max Extremes?

A subtraction-based comparator can overflow when comparing two distant numbers. `Long.MIN_VALUE` and `Long.MAX_VALUE` expose such bugs far faster than values in 1..100.

### Why Include chunkRecords=1?

With one element per chunk, the initial run count equals n, forcing many merge passes. This thoroughly exercises:

- Computing R₀ and P.
- Trailing groups with one run.
- Merging very short runs.
- Multi-pass temp file cleanup.

### Why Include fanIn=2?

The smallest valid fan-in produces the maximum merge passes for a given input, testing **multi-pass** logic. If code accidentally performs only **one merge pass**, this test catches the bug.

### Why Not Just Check That Output Is Sorted?

An output can be nondecreasing yet missing or duplicating records. Comparing against `Arrays.sort` verifies **every output position**, not merely `a[i]\le a[i+1]`.

### Additional Tests Needed in Real Systems

- Files of tens or hundreds of GB genuinely exceeding RAM.
- Low open-file-descriptor limits and large fan-in.
- Nearly full disk, read/write failures, and storage disconnects.
- Source file modified while sorting is in progress.
- Truncated run file mid-merge.
- Existing output locked by another process.
- Files with heavy duplicate keys or all identical values.
- Minimal buffers, slow disks, and very high run counts.
- Interruption between passes to test restart/cleanup.
- Permissions, symlinks, and colliding input/output paths.
- Multiset verification on large data using sufficiently strong hashing/checksums and verification protocols.

**Note:** 200 small tests check logic and local I/O, **without proving** performance or reliability on arbitrary giant datasets. General correctness stems from the run and merge invariants.

## 19. Exhaustive Small-Combination Algorithmic Model Testing

To thoroughly check the **merge rules**, one can also independently verify the **mathematical model** of runs by enumerating all short sequences from a small value alphabet.

For example, take the alphabet:

\[
\{-2,-1,0,1,2\}
\]

and all lengths n from 0 to 5; the number of sequences is:

\[
\sum_{n=0}^{5}5^n
=1+5+25+125+625+3125
=\boxed{3906}.
\]

Testing `chunkRecords` from 1 to 4 (4 choices) and fan-in from 2 to 4 (3 choices) yields:

\[
3906\cdot4\cdot3=\boxed{46872}
\]

combinations to verify.

For each combination:

1. Split input into chunks within the limit.
2. Sort each chunk.
3. Merge in groups of fan-in, carrying singleton groups forward.
4. Repeat until one run remains.
5. Compare against `Arrays.sort` on the small input.

This **algorithmic model testing** avoids creating 46,872 groups of real files. It excels at catching bugs in trailing groups, duplicates, and pass counts, though it replaces neither real-I/O Java tests nor invariant proofs.

## 20. Read/Write Performance Optimization

### A. Sequential Block-Buffered Reads and Writes

Prefer `BufferedInputStream`/`BufferedOutputStream` or suitable page-based I/O. In the ideal model, processing a block of B records at once drastically lowers I/O count compared to issuing 8-byte requests.

### B. Size M to Fit Available RAM

Larger M yields fewer initial runs R₀, typically reducing merge passes. Yet M too large causes swapping, heavy GC, or `OutOfMemoryError`, worsening total time.

Choose M based on **RAM reliably available** to chunks, not total machine RAM.

### C. Size F from Total Buffer Memory

Large fan-in reduces passes but consumes input buffers, heap, and file descriptors. If F is too large, each buffer becomes tiny or the OS runs out of descriptors.

### D. Separate Temp Area and Output Area

If the system has a fast scratch SSD with sufficient space, intermediate runs can reside there. If output resides on another storage system, the final copy/commit carries its own cost.

### E. Use Binary Files When Possible

Fixed-size records give parsing and size advantages. When inputs/outputs must be CSV/JSON or formats like Parquet, account for transcoding, serialization, and codec costs.

### F. Balance CPU Against I/O Bandwidth

Each merge pass performs roughly O(log F) heap work per record. If storage is very fast and CPU becomes the bottleneck, optimized merge structures like **loser trees / tournament trees** or buffer tuning may help. Always benchmark choices on real workloads.

## 21. Replacement Selection and Extensions

For initial run generation, the simplest method reads M records and sorts them. Runs have length at most M.

An advanced technique is **replacement selection**:

- Maintain a heap of pending records.
- Write the smallest eligible element to the current run.
- When a newly read record is too small to preserve the current run's order, mark it for the next run.
- Continue until the current run ends.

For independent near-random inputs under suitable assumptions, average run length can approach **2M**, reducing R₀ and merge passes. However:

- That is an **expectation under a data model**, not a guarantee for every input.
- On descending inputs, runs can be shorter than expected.
- Implementation is more complex than sorting chunks.

The Java code uses **fixed-size chunk sorting** for simple RAM bounds, run counts, and correctness proofs.

### Balanced Merge and Polyphase Merge

Merge passes can be scheduled across tapes/files/drives in various ways, such as balanced multiway merge or polyphase merge. These determine how **run storage is distributed and reused**. This lesson focuses on **fan-in F grouping down to one run**, rather than polyphase tape schedules.

## 22. Temporary Disk Space and Failure Modes

External sort needs space to hold intermediate runs. Because runs store all records, temporary space scales as:

\[
\boxed{O(N)\text{ records}}
\]

and in practice can require **one or multiple times the input size**, depending on merge layout, retaining old runs alongside new ones, output, and checkpoint policies.

### Disk-Full Scenarios

If the temp drive runs out of space while creating a run, opening/writing the file can throw `IOException`.

If disk space runs out mid-merge, the partial temporary output may be incomplete; never treat it as a complete sorted run.

In the demo code, an exception aborts sorting and `finally` attempts to delete temp files. Final output is written only after one valid run exists, though a failed `Files.copy` can leave partial or stale output depending on the OS/implementation.

### What Production Architectures May Require

- Write output to a **staging file** and commit via rename when appropriate.
- Maintain a **manifest** for runs: path, record count, byte size, checksum, merge level.
- Verify checksum or count before marking a run valid.
- Write checkpoints after completed merge groups.
- Recover from crashes without double-merging or losing runs.
- Manage temp space quotas and file descriptor budgets.
- Garbage-collect unreferenced temporary files.

The Java code here **does not provide transactions, resume, or crash recovery**; those are advanced production engineering concerns.

## 23. Edge Cases to Consider

| Case | Correct behavior |
|---|---|
| N=0 | Zero runs; produce empty output |
| N=1 | One run; no merge needed |
| N≤M | One sorted run, P=0 |
| N=M+1 | Two runs; at least one merge pass if F≥2 |
| N not divisible by M | Final run holds only remaining records |
| F=1 | Does not reduce runs; must be rejected |
| F≥R₀ | Merges into one run in one pass if R₀>1 |
| All numbers equal | Output contains all N equal records |
| Many negative numbers | Sort by signed long; never treat negatives as sentinels |
| Contains Long.MIN_VALUE | Valid value and smallest of the type |
| Contains Long.MAX_VALUE | Valid value and largest of the type |
| File byte size not divisible by 8 | Report mid-record truncation error |
| Input modified during sort | Outside contract; may fail or produce inconsistent results |
| Output equals input | Must reject or use safe staging |
| M too large for RAM | May OOM when allocating chunk |
| F too large | May exhaust buffers or file descriptors |
| Error writing run | Never use incomplete run as valid source |
| Group with 1 run | Carry forward without copying |
| Final group with < F runs | Merge the exact remaining runs |
| Very large N | Use `long` counts; never cast N to `int` |
| Records with payloads | Require comparator/key format and consider stability |
| Text file instead of binary | Must parse/convert; do not read directly via `readLong` |

### What About Already-Ascending Input?

Fixed-size chunk sorting still creates R₀ runs and merges them. The algorithm remains correct, though it may perform unnecessary I/O compared to an algorithm detecting globally sorted data.

In a heavily optimized system, one can detect natural runs or use replacement selection. That is an optimization opportunity, **not a bug** in basic external merge sort.

### What About Reversed Input?

Each chunk is sorted, so runs remain valid. K-way merge does not depend on ascending input. It still produces the exact sorted output, though run generation does not exploit existing order.

## 24. Comparison with Other Sorting Approaches

| Approach | RAM required | I/O / large data | Best fit |
|---|---|---|---|
| Full-array `Arrays.sort` | O(N) | Must load entire input | N fits in RAM |
| Internal merge sort | O(N) auxiliary in standard form | Does not handle large files alone | Data already in RAM |
| External merge sort | Bounded RAM per chunk and fan-in | Sequential run scans, logarithmic passes in R₀ | N exceeds RAM |
| Record-by-record heap sort | O(N) if holding full heap | Does not solve RAM limits alone | Data in RAM |
| Merge two sorted files | O(B) buffers | One sequential pass | Two runs only |
| K-way merge of F existing runs | O(FB) buffers | One sequential pass | Data already split into runs |
| External radix sort | Depends on alphabet, passes, buffers | Effective for fixed-length keys | Matching key types/formats |
| Distributed sort | Local node memory, network | Adds shuffle/network cost | Distributed, very large scale |

External merge sort is a general solution well suited whenever keys can be compared and runs can be read/written sequentially. For fixed-length integer keys, external radix sort can compete, carrying different assumptions and data-movement costs.

### Connection to Database ORDER BY

DBMS engines frequently sort for `ORDER BY`, `GROUP BY`, merge joins, or index builds. When a memory grant is insufficient, an operator can **spill to disk** using a form of external merge.

However, do not assume every `ORDER BY` executes this exact Java program: databases have specialized sort operators, page buffers, transaction management, compression, and parallelism.

## 25. Common Mistakes

1. **Reading the whole file into an ArrayList before sorting**, which is no longer external sort.
2. **Using BufferedReader while still storing every record in a Map/List**, keeping memory O(N).
3. **Concatenating sorted runs instead of merging**, leaving global output unsorted.
4. **Inserting all records of all runs into the heap**, inflating the heap to O(N).
5. **Assuming the heap holds up to N elements**, when proper k-way merge needs at most F run heads.
6. **Failing to track which run supplied the popped element**, losing track of which run to refill from.
7. **Forgetting to read the next element after popping from the heap**, dropping records.
8. **Loading the same record twice from a run**, creating duplicates.
9. **Using sentinel Long.MAX_VALUE for EOF**, colliding with valid data.
10. **Subtracting longs and casting to int in a comparator**, causing overflow.
11. **Using a Set to deduplicate output**, breaking multiset sorting.
12. **Dropping the final run because it has fewer than M records**, losing data.
13. **Buffering too many runs past RAM/file descriptor limits**, failing during merge.
14. **Assuming F always equals R₀**, whereas in practice not all runs can open simultaneously.
15. **Failing to run subsequent merge passes when multiple runs remain**, producing non-globally-sorted output.
16. **Setting fanIn=1**, creating a loop that never reduces runs.
17. **Using integer floor division N/M instead of ceil**, undercounting the final run.
18. **Computing merge passes via log without ceiling**, wrong when R₀ is not a power of F.
19. **Confusing number of merged groups with number of passes**, which are distinct metrics.
20. **Omitting the final copy in practical I/O**, underestimating data movement.
21. **Claiming heap cost is O(log N)** when only F heads reside in it; the tighter bound is O(log F).
22. **Omitting in-RAM sorting of each chunk**, ignoring O(N log M) CPU cost.
23. **Optimizing only comparisons while ignoring multi-pass I/O**, failing to use buffers.
24. **Using tiny buffers**, generating excessive small read/write calls.
25. **Using huge buffers for thousands of runs**, blowing past the total buffer budget.
26. **Failing to delete temp files after merging**, growing disk usage across passes.
27. **Deleting source runs before the target run succeeds**, risking data loss.
28. **Overwriting the input file while still reading it**, corrupting unread data.
29. **Reading text with `DataInputStream.readLong`**, misinterpreting format.
30. **Not checking that binary file length is a multiple of 8**, ignoring truncated trailing bytes.
31. **Assuming output writes are atomic**, even though copying can fail partway through.
32. **Assuming `finally` survives crashes or power loss**, which it does not.
33. **Checking only sortedness without verifying count/multiset**, missing dropped or duplicated records.
34. **Thinking duplicate records break the algorithm**, when duplicates are normal data.
35. **Treating payloadless long sorting as proof of stable record sorting**, lacking source ordinals to verify.
36. **Calling a two-run merge a complete external merge sort**, ignoring run generation and multi-pass merging for large R₀.
37. **Confusing N records with N bytes**, breaking M/B and file-length math.
38. **Ignoring record length**, confusing 8 bytes with 8 bits.
39. **Forgetting file descriptors are finite**, so O(F) RAM alone does not guarantee execution.
40. **Leaving file readers open after a group finishes merging**, hitting descriptor caps in later passes.
41. **Claiming external sort always beats internal sort**, even when data fits in RAM.
42. **Ignoring serialization/parsing overhead** when converting CSV to binary runs.
43. **Drawing timing conclusions from a 17-element sample**, which reflects neither SSD nor HDD timing.
44. **Mismatching endianness between producer and consumer**, corrupting binary values.
45. **Counting records with `int`** on files that can exceed 2³¹ records.
46. **Lacking a caller-specified chunk memory limit**, risking oversized array allocations.
47. **Confusing stability with nondecreasing order**, which are distinct properties.
48. **Unnecessarily copying singleton runs in every pass**, wasting I/O.
49. **Skipping tests for N=0, N=1, negatives, duplicates, and fanIn=2**, leaving boundary bugs.
50. **Failing to document recovery limits on disk errors**, making production use risky.

## 26. Questions and Practice Exercises

**Exercise 1.** When is external merge sort used?

*Answer:* When data exceeds available RAM and must be sorted by generating runs in external memory and merging them.

**Exercise 2.** What are the two main phases?

*Answer:* **Generating sorted runs in RAM**, then **merging those runs** into a single final run.

**Exercise 3.** If N=17 and M=4, how many initial runs are produced?

*Answer:* \(\lceil17/4\rceil=5\).

**Exercise 4.** How many records does the final run in that example contain?

*Answer:* 1 record.

**Exercise 5.** Can two sorted runs simply be concatenated to yield one sorted run?

*Answer:* Not in general; they must be merged in value order.

**Exercise 6.** When merging F runs, how many run heads does the min-heap hold at most?

*Answer:* At most **F**.

**Exercise 7.** Each time the heap pops a record from run i, what happens next?

*Answer:* Write that record and, if run i still has data, read the next head from **that same run i** and push it into the heap.

**Exercise 8.** With 5 runs and fan-in 3, how many merge passes are required?

*Answer:* **2** passes.

**Exercise 9.** How is the run count after one pass with fan-in F computed?

*Answer:* \(\lceil R/F\rceil\).

**Exercise 10.** Why is F≥2 required?

*Answer:* If F=1, run count never decreases, so multiple runs cannot merge into one.

**Exercise 11.** What is the I/O order of reading and writing data in one merge pass?

*Answer:* \(O(N/B)\) block I/Os in the sequential scan model.

**Exercise 12.** What is the order of total I/O for generation and P merge passes?

*Answer:* \(O((N/B)(1+P))\).

**Exercise 13.** If the program copies the final run to output, how much extra I/O is added?

*Answer:* An extra \(O(N/B)\) block I/Os for one read and write pass.

**Exercise 14.** What is the CPU cost of merging a group of T records across F runs?

*Answer:* \(O(T\log F)\).

**Exercise 15.** What is the CPU bound for creating runs in RAM?

*Answer:* \(O(N\log M)\) under standard chunk sorting.

**Exercise 16.** Why can we not open arbitrarily many runs simultaneously?

*Answer:* Due to limits on open file descriptors and RAM for input/output buffers.

**Exercise 17.** If a merge group has only one run, what should be done?

*Answer:* Carry it forward to the next pass without copying, since it is already sorted.

**Exercise 18.** What heap invariant proves the merged output is sorted?

*Answer:* The heap holds the first unemitted element of every non-exhausted run; the heap minimum is the minimum across all unemitted data.

**Exercise 19.** What guarantees no records are lost?

*Answer:* Each input record is written into exactly one initial run, and each merge pass reads and writes each record once.

**Exercise 20.** If input contains two 7s, how many 7s must appear in output?

*Answer:* **Two**; sorting does not deduplicate.

**Exercise 21.** What does stable sorting mean?

*Answer:* Records with equal keys retain their original relative order from the input.

**Exercise 22.** Why is `originalOrdinal` needed for stable sorting of key/payload records across multiple runs?

*Answer:* It provides a global tie-breaker among records with equal keys.

**Exercise 23.** How many bytes per record does the lesson's binary `long` format use?

*Answer:* **8 bytes**, big-endian per Java Data Streams.

**Exercise 24.** Why can we not read a CSV file directly with `readLong`?

*Answer:* `readLong` decodes 8 binary bytes rather than parsing CSV digits and commas.

**Exercise 25.** If an input is 19 bytes long, can it contain only valid 8-byte `long` records?

*Answer:* No, because 19 is not divisible by 8; the file is truncated mid-record or malformed.

**Exercise 26.** For N=0, what are the run count and merge pass count?

*Answer:* R₀=0, P=0; output is an empty file.

**Exercise 27.** If N≤M, how many merge passes are needed?

*Answer:* P=0; a single sorted run suffices for all non-empty data.

**Exercise 28.** Why does external merge sort not require holding N records in RAM?

*Answer:* It holds at most M records during run generation, and only buffers plus at most F run heads in the heap during merging.

**Exercise 29.** How much temporary disk space can temp files occupy in asymptotic order?

*Answer:* O(N) records, with the constant factor depending on how old runs, new runs, and output are retained.

**Exercise 30.** If output is sorted nondecreasingly yet missing a record, is the algorithm correct?

*Answer:* No; it must preserve the multiset and exact record count.

**Exercise 31.** Which Java oracle is appropriate for verifying small inputs?

*Answer:* `Arrays.sort` on a copy of the small array, followed by element-by-element comparison with output.

**Exercise 32.** When N actually exceeds RAM, should `readSmallForDemo` be called on the output?

*Answer:* No; use appropriate streaming verification, because that helper loads data into RAM and is for small tests only.

**Exercise 33.** To reduce merge passes, what is the effect of increasing M vs. increasing F?

*Answer:* Increasing M lowers R₀, while increasing F reduces the passes needed; both are constrained by RAM and I/O resources.

**Exercise 34.** Why is increasing F not always beneficial?

*Answer:* It increases input buffers, file descriptors, and heap cost; it can exceed budgets or degrade performance.

**Exercise 35.** If power fails mid-merge, does `finally` guarantee recovery?

*Answer:* No; recovery requires manifests/checkpoints and an explicit commit strategy.

**Exercise 36.** Is an application that uses external merge for `ORDER BY` on every query optimal?

*Answer:* Not necessarily; consider data size, indexes, pre-sortedness, memory grants, and workload I/O costs.

**Summary:** External merge sort solves sorting datasets **larger than RAM** in two steps: creating **sorted runs** from chunks of at most M records, then **k-way merging** runs with a min-heap of at most F heads and sequential buffers. When \(R_0=\lceil N/M\rceil\) runs exceed fan-in, merging takes \(P=\lceil\log_F R_0\rceil\) passes for R₀>1. In a model transferring B records per I/O, total cost scales as \(O((N/B)(1+P))\), plus one final copy pass in the Java demonstration; CPU work has \(O(N\log M+PN\log F)\). Run-generation and k-way merge invariants guarantee output is **nondecreasing and multiset-preserving**, including duplicates and negatives. Java 17 demonstrates 8-byte `long` files, buffering, `PriorityQueue`, chunk/fan-in limits, temp cleanup, and an `Arrays.sort` oracle on small data; production use further requires tuning memory, file descriptors, scratch storage, file formats, error handling, and commit/recovery mechanisms.
