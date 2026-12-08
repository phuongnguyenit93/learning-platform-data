# Choosing Solutions When Data Does Not Fit in Memory

When data exceeds the RAM available to a process, the key question is not merely which algorithm has the best CPU complexity, but how to organize data access so the entire dataset does not have to reside in memory at once. An O(N log N) sort can be slow if it constantly performs random disk reads; a hash join is very fast if the build table fits in RAM yet fails when the hash table exceeds the limit; a single sequential scan sometimes beats building an index if a query runs only once.

This lesson belongs to **Integrated Practice**, focusing on choosing solutions based on data size, access patterns, exactness requirements, query count, available RAM, disk capacity, I/O, distribution skew, and latency. Key options include streaming, external merge sort, external hash partitioning, sort-merge join, indexes/databases, approximate algorithms, and distributed processing.

The lesson includes a **Java 17+ file-backed external merge sort** that reads and writes real files, builds sorted runs within bounded RAM, and merges across multiple passes with bounded fan-in. It verifies results against an independent oracle over 10,003 integers with negatives, duplicates, an empty file, and an invalid-width file. This is a file-backed example for fixed-width 32-bit integer records; it teaches design and memory bounds rather than serving as a production engine for arbitrary formats.

## 1. First, Define What "Does Not Fit in Memory" Means

Several distinct situations are often lumped together:

- Total input exceeds RAM, though it can be read sequentially in chunks.
- Input fits in RAM, yet auxiliary structures like a HashMap, sort buffer, or index do not.
- Data fits in Java heap yet exceeds actual memory budget after accounting for other processes, page cache, and native memory.
- Data fits on a machine's RAM physically yet exceeds the heap/container limit allocated to the app.
- Data exceeds RAM yet fits on local disk; or even local disk is insufficient.
- Data is not huge, yet dense random queries cause paging/thrashing.
- Current data fits in RAM, yet query frequency, updates, and concurrency favor a database or index.

**Never treat total physical RAM as your algorithm's budget.** Estimate the memory the process is actually permitted to use, leaving headroom for the JVM, OS, caches, thread stacks, buffers, object headers, GC, and other processes.

### 1.1. Quantities to Measure

| Symbol | Meaning | Example unit |
| --- | --- | --- |
| N | Total record count or total data size | records, bytes |
| s | Average size of one record after decoding | bytes/record |
| M | Number of records or bytes actually usable in RAM | records or bytes |
| B | Number of records or bytes read/written per block | records/block or bytes/block |
| C | Maximum records processed per chunk/run | records |
| R | Number of initial runs, roughly ceil(N/C) | runs |
| F | Fan-in: number of runs merged simultaneously | runs |
| P | Number of merge passes required | passes |
| Z | Output size, which may exceed input | bytes |
| H | Number of distinct keys or hash state size | keys/bytes |

If N=100 million and each decoded record takes 200 bytes, in-RAM data can need roughly 20 GB before object and structure overhead. A 3 GB compressed file **does not mean** decoded data takes only 3 GB.

### 1.2. Do Not Confuse File Size with Heap Footprint

An 80-byte CSV line parsed into Java `String`s, record objects, map entries, and references can consume several times the file size. A `HashMap` has its bucket array, node objects, and load-factor slack; each `String`/object also carries JVM header and alignment overhead. Measure footprint on representative workloads or use primitive/columnar representations where appropriate.

Example:

```text
Input file: 4 GB.
Decoded objects: can be substantially larger than 4 GB.
Temporary sort buffers: need additional RAM.
Output/index/merge buffers: need additional RAM or disk.
```

**Account for total peak memory**, not just the input array.

## 2. Choose by the Work Required

Before picking an algorithm, answer:

1. Is only a single scan needed, or repeated queries?
2. Is a globally exact sorted output required?
3. Is exact precision required, or is approximation acceptable?
4. Can records be grouped by key using an associative aggregate?
5. Do two large datasets need joining? Does the smaller side fit in RAM?
6. Are repeated random point/range lookups needed?
7. Are keys skewed, with hot keys or massive duplicates?
8. Can data be partitioned by key/range?
9. Are temporary disk space and file descriptors sufficient?
10. Do single-machine I/O and CPU suffice, or is distributed processing needed?

### 2.1. Quick Decision Table

| Need | Typically suitable solution | Conditions / checks |
| --- | --- | --- |
| Single scan computing sum/count/min/max | Streaming | Small aggregate state; no arithmetic overflow |
| Sequential filtering/transformation | Streaming pipeline | Backpressure, record size, output |
| Exact full sorting required | External merge sort | Scratch disk, block I/O, fan-in, chunk RAM |
| Exact GROUP BY, key partitions fit in RAM | External hash partition + aggregate | Hash distribution and skew |
| GROUP BY, sorted input or ordered output | Sort + streaming aggregation | Whether sort cost pays off for the query |
| Join, one side fits in RAM | Hash join | Estimate memory after building hash table |
| Join, both sides large | Grace hash join or sort-merge join | Partition fit, skew, existing ordering |
| Repeated point/range lookups | Database/index | Index build/update cost, selectivity |
| Analytical scans over many columns | Columnar storage, predicate pushdown | Read only needed columns/partitions |
| Cardinality/frequency estimates | HyperLogLog, Count-Min Sketch | Acceptable error; never replace exact answers |
| Representative sampling | Reservoir sampling | Statistical goals and data distribution |
| Single machine lacks CPU/I/O/capacity | Distributed processing | Network shuffle, skew, coordination |

This is a starting point, not a rigid rule. If data is already sorted and only needs aggregation, re-sorting everything is wasteful. If the build table fits in RAM, an in-memory hash join is simpler than an external join. If a query runs once, a sequential scan can beat building an index.

## 3. Streaming: The First Option to Consider

Streaming processes one record or small batch at a time, keeping only bounded state in RAM:

```text
read batch
    -> validate/filter
    -> transform
    -> update bounded state
    -> emit result
    -> discard batch
```

### 3.1. When Streaming Fits

- Computing aggregates like sum/count/min/max.
- Filtering records by a predicate.
- Format conversion, normalization, or encoding.
- Computing a stream checksum/hash.
- Computing statistics with small state.
- Independent per-record pipelines.
- Sequential reads from files, object storage, or message streams.

Aggregation example:

```java
long count = 0;
long sum = 0;
while (hasNextRecord()) {
    int value = readNextValue();
    count = Math.addExact(count, 1);
    sum = Math.addExact(sum, value);
}
```

This keeps O(1) state in record count, though `long` arithmetic bounds still apply. If totals can exceed `long`, use `BigInteger` or another bounded-range contract.

### 3.2. Streaming Cannot Solve Every Exact Problem

Some tasks require retaining substantial state:

- **Exact global sort:** ordering records globally; a one-pass bounded-memory stream cannot emit the next record while guaranteeing global order for arbitrary inputs.
- **Exact distinct count:** distinct key count can grow to O(N); a `HashSet` is no longer bounded when cardinality is huge.
- **Exact median/quantiles:** finding exact middle elements generally requires storing/partitioning/sorting or external selection.
- **General joins:** matching records across two streams may require buffering one side, spilling, or exploiting order/indexes.
- **GROUP BY on arbitrary keys:** state can scale with key count.
- **Random access:** already-consumed stream items cannot be queried again natively.

If an algorithm maintains a `HashMap` growing with distinct keys, reading input as a stream **does not automatically make the algorithm bounded-memory**.

### 3.3. Backpressure and Batch Size

In multi-stage pipelines, a fast reader stage can create unbounded queues if the writer/transformer stage is slower. Use bounded queues or backpressure to cap pending batches.

Too-small batches increase I/O calls, allocations, and scheduling overhead. Too-large batches increase peak memory and latency. Tune based on throughput, latency, and memory budget.

## 4. External Memory Model: Optimizing Block I/O

When data exceeds RAM, the cost of moving blocks between storage and RAM often outweighs CPU comparisons. A simple model:

- N: number of records.
- M: number of records fitting in RAM.
- B: number of records per block.
- Assume M is larger than B and block read/write I/O is the unit of cost.

A sequential scan takes roughly:

```text
scan I/O = ceil(N/B) block reads.
```

An algorithm performing millions of random single-record reads can be very slow even if it reads only N records total, due to per-read latency, seeks, and cache misses. Reading large sequential blocks with good locality is generally far faster.

### 4.1. RAM Must Hold Working State, Not Just Input

An external sort also needs a chunk sort buffer, merge input buffers, an output buffer, and a priority queue. Hash partitioning needs hash tables and metadata. Joins need partitions from both sides or block buffers. Reserve budget for all of these components.

### 4.2. Sequential I/O vs. Random I/O

**Sequential I/O:** reading/writing contiguous regions. External merge sort exploits this pattern.

**Random I/O:** jumping across offsets. B-tree indexes, lookups, and nested-loop joins can trigger many random reads; consider lookup counts, cache hit rates, and storage hardware.

SSDs reduce seek penalties compared to HDDs, yet do not make millions of random reads free. OS page cache helps repeated workloads, though you should not assume the entire dataset stays cached.

## 5. External Merge Sort: Choice for Exact Global Order

If N records do not fit in RAM, split them into **runs** small enough to sort in RAM, write each sorted run to disk, and merge the runs.

### 5.1. Two Main Phases

**Phase 1 — Run generation:**

```text
while input remains:
    read at most C records
    sort chunk in memory
    write one sorted run to disk
```

Initial run count:

```text
R = ceil(N/C).
```

Each chunk contains at most C records. The final chunk may be shorter.

**Phase 2 — Multi-way merge:**

Read a buffer/head from each run in a group of at most F runs. Use a min-heap to track the smallest current record. Each step:

1. Pop the smallest record from the heap.
2. Write the record to output.
3. Read the next record from that same run.
4. Push the new record into the heap if the run still has data.
5. Continue until all runs in the group are exhausted.

If R exceeds F, write the resulting merged runs to disk and repeat merging across multiple passes.

### 5.2. Why Must Fan-In Be Bounded?

Merging F runs simultaneously needs at least F input streams/buffers plus an output buffer. Each open file also consumes a file descriptor and OS metadata. Opening tens of thousands of runs at once can exhaust file descriptors or exceed RAM due to buffers.

Hence F must satisfy both:

```text
F * inputBufferBytes
    + outputBufferBytes
    + heap/metadata
    <= mergeMemoryBudget

F + otherOpenFiles <= fileDescriptorBudget.
```

In the classic external-memory model, F is roughly M/B; in practice, account for buffer sizes, JVM, OS, and file descriptor limits.

### 5.3. Number of Merge Passes

With R initial runs and fan-in F≥2:

```text
P = ceil(log_F(R))       if R>1
P = 0                    if R<=1.
```

Each pass reduces run count by roughly a factor of F:

```text
R_next = ceil(R/F).
```

Example R=79, F=3:

```text
79 -> 27 -> 9 -> 3 -> 1
```

Requires 4 merge passes.

### 5.4. I/O Cost

Run generation reads N input records and writes N records into runs. Each merge pass generally reads and writes all N records once more. With B records/block:

```text
Run generation: 2 * ceil(N/B) block transfers.
Each merge pass: about 2 * ceil(N/B) transfers.
```

**The Java implementation at the end** writes the final run in scratch and then copies it to the destination output, incurring one extra full read/write of the final run:

```text
I/O upper estimate for this demo:
    2 * (N/B) * (P + 2) block transfers.
```

This ignores partially filled final blocks, metadata, and singleton runs moved without reading/writing. An optimized engine can stream the final merge pass directly to output, saving one read/write pair:

```text
Typical direct-final-merge estimate:
    2 * (N/B) * (P + 1).
```

Do not cite the direct-final-merge formula as the exact pass count of this demo code.

### 5.5. Estimation Example

Suppose:

```text
N = 1,000,000,000 records
C = 10,000,000 records
R = ceil(N/C) = 100 runs
F = 64
P = ceil(log_64(100)) = 2 passes
B = 65,536 records per block
```

Input has one billion records; if each record is a 4-byte `int`, the file is roughly 4 GB. The demo code with a final copy requires roughly:

```text
2 * (N/B) * (P+2)
= 8 * N/B
≈ 122,100 block transfers.
```

This is a block-level estimate, not wall-clock seconds. Real runtime depends on storage speed, queue depth, caches, filesystem, block size, buffers, CPU sort/merge speed, and concurrent workloads.

### 5.6. CPU and RAM

Run generation sorts each chunk:

```text
CPU ≈ O(N log C) comparisons.
```

Each merge pass uses a heap of at most F items, costing roughly O(N log F) comparisons. Across P passes:

```text
CPU merge ≈ O(P * N log F).
```

Primary working memory of the demo:

```text
Run generation:
    4*C bytes for int[] chunk
    + input/output buffers.

Merge:
    F input buffers
    + 1 output buffer
    + O(F) heap heads and stream metadata.
```

This is a component-level model, excluding object headers, JVM overhead, filesystem cache, and native allocations. The program avoids keeping a list of all run paths in RAM; run names are generated from numeric indexes so path metadata does not grow O(R) on the heap.

### 5.7. Temporary Disk Space

Run generation produces sorted runs totaling roughly the input size. During merging, old and new run generations coexist; scratch can need nearly **2× input size**. Plus final output. Account separately for:

- Original input.
- Old and new scratch runs.
- Destination output.
- Headroom for filesystem, metadata, and other processes.

If input, scratch, and output share the same volume, a conservative budget for the demo is roughly **3× the input file size**, plus margin. Actual needs depend on passes, move vs. copy, input/output locations, and filesystem behavior.

## 6. External Hash Partitioning: For GROUP BY or Hash Join

If key-based aggregation or joining can be partitioned by hash, you can partition first and then process each partition in RAM.

### 6.1. Hash Aggregation

Suppose we need `GROUP BY key` and `SUM(value)`. A global HashMap does not fit when key count is huge. Partition the data:

```text
partition = hash(key) mod P
append record to partition file
```

All records with the same key land in the same partition. After partitioning, read one partition at a time, build a HashMap, and aggregate; if each partition is small enough, its map fits in RAM.

```text
Input scan:
    read records
    route each record to hash partition

Partition processing:
    read one partition
    aggregate by key
    emit grouped result
```

### 6.2. Correctness Conditions

The partition function must be consistent: identical keys must always map to the same partition. If using a hash seed, the seed must match across all records and all join sides of the same partitioning stage. Normalizing keys differently in two places splits logically identical keys apart.

Output must preserve `GROUP BY` semantics: key equality, null handling, case sensitivity, Unicode normalization, and aggregate arithmetic types must be well defined. For instance, `SUM(long)` can overflow even when the HashMap itself fits.

### 6.3. Skew and Heavy Hitters

Hash partitioning does not guarantee equal partition sizes. If one key accounts for 40% of the input, every record of that key goes to one partition. That partition can overflow RAM even while all others stay tiny.

Mitigations:

- Estimate key distribution beforehand via sampling or statistics.
- Dedicate separate handling to heavy hitters if the aggregate permits.
- Recursively repartition oversized partitions using a different hash seed.
- Fall back to external sort + streaming aggregation for skewed partitions.
- Enforce memory caps and spill rather than letting the process OOM.

**Changing the hash seed cannot split a single key across independent partitions** if the goal is an exact `GROUP BY`; records sharing a key must ultimately be combined. You can compute partial aggregates per subpartition and reduce per key afterward if the combine operation is associative/commutative and preserves semantics.

## 7. Choosing a Join Algorithm for Large Data

### 7.1. Hash Join When One Side Fits in RAM

If the smaller table fits in memory after decoding and building its hash table, build the hash table on the smaller side, then scan and probe from the larger side:

```text
build hash table from smaller side
for each row in larger side:
    probe matching key
    emit join result
```

Do not use compressed file size alone as the criterion. Hash tables take much more RAM than raw records. Account for keys, values, buckets/nodes, duplicates, and load factor.

### 7.2. Grace Hash Join When Both Sides Are Large

Partition both R and S using the same hash function:

```text
partition R by hash(key)
partition S by hash(key)

for each partition i:
    load smaller R_i or S_i into memory
    hash join against the other partition
    emit matches
```

Matching record pairs must land in the same partition because equal keys hash identically. If a partition pair still exceeds RAM, use recursive partitioning or a fallback.

A single-level Grace hash join I/O model is roughly:

```text
partition phase:
    read R and S, write partitions R and S

join phase:
    read partitions R and S

I/O ≈ 3*(|R|+|S|)/B block transfers,
excluding output, assuming one partitioning level.
```

Skew, recursive repartitioning, spilling, large outputs, or extra passes increase cost.

### 7.3. Sort-Merge Join

If both inputs are sorted by key (or external sort can produce them), scan with two pointers/streams to merge:

```text
read next key from R and S
advance the side with smaller key
when keys match:
    emit all matching combinations for that key
```

Pros: sequential reads, bounded memory for small duplicate groups; great when inputs are already sorted or sorted output is desired. Cons: requires sorting both sides if unsorted, and huge duplicate groups can generate a massive Cartesian product output.

### 7.4. Nested-Loop Join

Block nested-loop join makes sense when one side is very small or no hash/order is applicable. Load a block of the outer side into RAM, scan the inner side for matches, and repeat for the next outer block.

If the inner side is rescanned many times, I/O can be huge. Never use nested loops on two large tables without calculating total scan passes.

### 7.5. Output Can Exceed Input

If a key appears r times in R and s times in S, an equijoin emits r*s pairs. Even if inputs fit the partitioning strategy, output can explode. Estimate Z, stream output, manage backpressure, and check whether materializing the entire join result is truly necessary.

## 8. Databases and Indexes: When Queries Repeat

When repeated point lookups or range queries target the same dataset, a database or index usually beats rescanning raw files every time.

### 8.1. B-Tree

B-trees keep keys sorted across pages readable by block. They fit equality lookups, range scans, and ordered data. Indexes carry build, storage, update, and cache costs; every added index adds overhead to the write path.

### 8.2. LSM-Tree

Log-Structured Merge trees typically suit write-heavy workloads: append sequentially to a memtable/WAL, then flush/compact into sorted runs. They turn random writes into sequential writes at the cost of write amplification and compaction I/O. Reads may check multiple components/levels; Bloom filters and block indexes reduce unnecessary reads.

### 8.3. Columnar Storage and Predicate Pushdown

If an analytical query reads only 3 columns out of a 100-column table, columnar storage reads far less data than row-oriented scans. Partition pruning, column projection, and predicate pushdown cut I/O. Formats like Parquet store per-row-group metadata/statistics to skip non-matching regions.

### 8.4. Use a Database Engine Before Rolling Your Own Spill

If data lives in PostgreSQL, DuckDB, Spark SQL, or similar engines, the query planner can choose sort/hash/merge strategies, use temp files, and manage memory/spilling. Inspect execution plans and memory settings before building a custom engine.

Verify that the engine actually spills for that specific operator, how per-query/session memory limits work, where temp storage resides, and whether an operator can retain unexpectedly large state. "Using SQL" does not eliminate RAM limits; the execution engine still requires tuning and monitoring.

## 9. Approximate Algorithms When Error Is Acceptable

If estimates suffice, you may not need to store every key or record:

| Tool | Goal | Limits to note |
| --- | --- | --- |
| HyperLogLog | Estimate distinct element count | Statistical error; not an exact count |
| Bloom filter | Test possible set membership | False positives possible; standard has no false negatives if fully inserted |
| Count-Min Sketch | Estimate key frequencies | With non-negative updates, estimates can overestimate; depends on width/depth |
| Reservoir sampling | Uniform sample from unknown-length stream | Sample omits full data; save seed/size for reproducibility |
| Quantile sketch | Estimate percentiles | Error/rank guarantees depend on algorithm and parameters |

Never replace an exact distinct count with HyperLogLog without stating the error bounds. Never treat a Bloom filter as proof a key exists due to false positives. If a system deletes data based on a membership check, a false positive can cause data loss.

### 9.1. When Approximation Is Unsuitable

- Financial/legal reconciliation requiring exact results.
- Identifying exactly which records are missing or duplicated.
- Results governing access control or safety decisions.
- Problem statements specifying exact counts.
- Threshold decisions sensitive to small errors.

You can use an approximate sketch for initial estimation, followed by exact processing to confirm critical cases.

## 10. Distributed Processing: Scale Out Only When One Machine Is Not Enough

Spreading data across workers adds aggregate CPU, RAM, and disk bandwidth, at the cost of network transfer, serialization, shuffles, coordination, and retries.

### 10.1. Partition by Key or Range

Hash partitioning distributes keys evenly; range partitioning preserves key-domain order, useful for range queries or sorting. Hashing distributes easily without preserving global order; range partitioning preserves order yet skews easily if boundaries are unbalanced.

### 10.2. Shuffle Is a Major Cost

`GROUP BY`, joins, and global sorts typically shuffle data across workers. Calculate:

- How many bytes leave initial workers?
- How many records are serialized?
- Can filtering/pre-aggregation run before the shuffle?
- Will one worker receive too many hot keys?
- Should a small dimension table be broadcast/replicated?
- Are network bandwidth and concurrency sufficient?

Reducing data before shuffling usually beats blindly adding workers.

### 10.3. Distributed Is Not Automatically Faster

If input is only 2 GB and a single machine has fast SSD/RAM, spinning up a cluster can cost more time than processing takes. Under severe partition skew, one straggler worker stalls the whole stage. Choose distributed execution only with measurable justification in throughput, capacity, availability, or completion time.

## 11. RAM, Disk, File Descriptor Budgets, and Operational Safety

### 11.1. RAM Budget

Let:

```text
R_available =
    process memory limit
    - JVM/runtime baseline
    - safety margin
    - other concurrent work.
```

For int32 external sort, a chunk takes roughly `4*C` bytes. Merging uses F input buffers and one output buffer:

```text
run generation ≈ 4*C + 2*bufferBytes + runtime overhead.
merge           ≈ (F+1)*bufferBytes + O(F) metadata.
```

Choose C and F so peak usage in each phase stays below `R_available`. Never size solely by heap arrays while forgetting native buffers and OS needs.

In Java, `-Xmx` limits only the heap, not total process RSS. Direct buffers, thread stacks, metaspace, code cache, and native allocations also consume memory.

### 11.2. Disk Budget

For input size S:

- Initial runs take roughly S.
- During merging, old and new run generations can simultaneously occupy nearly 2S of scratch.
- Final output takes roughly S.
- Original input remains until the job finishes.

Reserve at least ~2S for scratch, plus input/output and margin. When everything sits on the same volume, a conservative budget around 3S total active space during peak phases of the demo makes sense; real workloads must add other files, block allocation, and output Z.

### 11.3. File Descriptors

With fan-in F, merging typically opens F input streams and one output stream, plus logs, sockets, and other files. Low file-descriptor limits can fail a merge even with ample RAM.

### 11.4. Temp Directory and Permissions

Pick a scratch location with sufficient capacity and throughput; verify quotas, write permissions, filesystem behavior, and file count limits. The demo code creates a temp directory beside the output so they share a filesystem; production may need a dedicated scratch volume.

### 11.5. Crashes, Retries, and Safe Output

The demo cleans its temp directory in `finally` on normal exit or exception. If killed (`SIGKILL`) or on power loss, temp directories can remain behind. Production should:

- Assign job/run IDs and manifests.
- Record pass status, input identity, and output checksums.
- Write output to a staging file, verify it, and atomically rename if supported.
- Clean up stale temp files safely by age/job state.
- Never delete original inputs before output is verified.
- Handle retries/idempotency and disk-full failures.

Never delete source data merely because one pass completed.

## 12. A Repeatable Solution-Selection Workflow

1. **Define output:** exact/approximate, order, duplicates, empty result, update semantics.
2. **Measure input:** bytes on disk, decoded footprint, N, key cardinality, distribution, record width.
3. **Measure resources:** real process/container memory limit, scratch space, IOPS/bandwidth, file descriptors, concurrent jobs.
4. **Identify access pattern:** scan, sort, group, join, point lookup, range lookup, repeated queries.
5. **Select algorithm:** streaming, external sort, hash partitioning, database index, sketch, or distributed.
6. **Compute peak resources:** RAM, temp disk, open files, output size, passes, network shuffle.
7. **State assumptions/skew:** key distribution, sortedness, non-negativity, exactness, immutable input.
8. **Test on adversarial distributions:** hot keys, heavy duplicates, long records, empty input, partial blocks, skewed partitions.
9. **Measure end-to-end:** wall time, bytes read/written, peak RSS, heap, GC, queue wait, spill, retries.
10. **Verify correctness:** independent oracle, count, checksum, sorted order, duplicate semantics.
11. **Test failure modes:** disk full, interrupted job, corrupt run, file descriptor limit, existing output.
12. **Document limits:** size thresholds, file formats, C/F settings, pass counts, storage assumptions, fallback.

### 12.1. Benchmarks Must Compare Fairly

Do not compare an in-memory sort on warm cache against an external sort on cold storage and declare one universally faster. Specify:

- Input size and decoded footprint.
- CPU, RAM/container limit, storage type, and filesystem.
- JVM, heap, GC, warm-up, and iteration counts.
- Buffer size, chunk capacity, fan-in.
- Warm/cold disk cache and concurrent I/O activity.
- Total bytes read/written, peak temp space, and output validation.
- Whether data preparation time is included.

The goal is not a pretty number; it is knowing whether the real workload is bottlenecked by CPU, memory bandwidth, storage I/O, network, or skew.

## 13. Java 17+: File-Backed External Merge Sort

`ExternalMemoryChoiceDemo.java` implements external merge sort for **fixed-width 4-byte signed 32-bit integer records**, using the big-endian binary format of `DataInputStream.readInt()`/`DataOutputStream.writeInt()`.

### 13.1. Program Contract and Limitations

**Preconditions:**

- Input file exists and is not modified during sorting.
- File size is a multiple of 4 bytes.
- Input and output are distinct files.
- `maxRecordsInMemory >= 1`, `fanIn >= 2`, `bufferBytes >= 4`.
- Output parent directory permits creating files/temp directories and has enough space.

**Postconditions on successful return:**

- Output contains the exact multiset of `int` records from input.
- Output is sorted ascending.
- Record count is unchanged.
- Empty input produces empty output.
- Existing output at destination is replaced.

**Invariants:**

- Every written run is sorted.
- Runs in a single generation partition the input without dropping or adding records.
- During merging, the heap holds the current minimum head of each non-exhausted run.
- Each time the smallest head is popped, the output prefix stays sorted and contains exactly the popped records.
- Each pass reduces run count by grouping up to `fanIn` runs; with `F>=2`, at most one run eventually remains.

**Limitations:**

- Reads binary int32 only; does not parse CSV/JSON/Parquet.
- Does not preserve original order of equal records; for primitive `int`, equal values are indistinguishable. Production records need a sequence ID tie-breaker if stability matters.
- No checksums, crash resume, or atomic publish.
- Concurrent input modification invalidates guarantees.
- Temp files consume disk; I/O errors can throw.
- `maxRecordsInMemory` bounds elements per chunk, not total JVM RSS; account for buffers and runtime.

### 13.2. Complete Java Code

```java
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public class ExternalMemoryChoiceDemo {
    record Head(int value, int run) {}
    record SortStats(long records, long initialRuns, int mergePasses) {}

    @FunctionalInterface
    interface IOAction {
        void run() throws Exception;
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static boolean expectFailure(
            Class<? extends Throwable> expected, IOAction action)
            throws Exception {
        try {
            action.run();
            return false;
        } catch (Throwable error) {
            if (expected.isInstance(error)) return true;
            throw new AssertionError("Unexpected exception: " + error);
        }
    }

    static String runName(long index) {
        return String.format(Locale.ROOT, "run-%020d.bin", index);
    }

    static void deleteTree(Path root) throws IOException {
        if (!Files.exists(root)) return;
        try (Stream<Path> paths = Files.walk(root)) {
            Iterator<Path> iterator =
                    paths.sorted(Comparator.reverseOrder()).iterator();
            while (iterator.hasNext()) {
                Files.deleteIfExists(iterator.next());
            }
        }
    }

    static void mergeRuns(Path inputDir, long firstRun, int runCount,
            Path output, int bufferBytes) throws IOException {
        DataInputStream[] inputs = new DataInputStream[runCount];
        long[] remaining = new long[runCount];
        PriorityQueue<Head> queue = new PriorityQueue<>(
                Comparator.comparingInt(Head::value)
                        .thenComparingInt(Head::run));
        try {
            for (int i = 0; i < runCount; i++) {
                Path path = inputDir.resolve(runName(firstRun + i));
                long bytes = Files.size(path);
                if (bytes % Integer.BYTES != 0) {
                    throw new IOException("Corrupt run file: " + path);
                }
                remaining[i] = bytes / Integer.BYTES;
                inputs[i] = new DataInputStream(new BufferedInputStream(
                        Files.newInputStream(path), bufferBytes));
                if (remaining[i] > 0) {
                    queue.add(new Head(inputs[i].readInt(), i));
                    remaining[i]--;
                }
            }
            try (DataOutputStream out = new DataOutputStream(
                    new BufferedOutputStream(
                            Files.newOutputStream(output), bufferBytes))) {
                while (!queue.isEmpty()) {
                    Head head = queue.remove();
                    out.writeInt(head.value());
                    int source = head.run();
                    if (remaining[source] > 0) {
                        queue.add(new Head(inputs[source].readInt(), source));
                        remaining[source]--;
                    }
                }
            }
        } finally {
            IOException closeFailure = null;
            for (DataInputStream input : inputs) {
                if (input != null) {
                    try {
                        input.close();
                    } catch (IOException error) {
                        if (closeFailure == null) closeFailure = error;
                        else closeFailure.addSuppressed(error);
                    }
                }
            }
            if (closeFailure != null) throw closeFailure;
        }
    }

    // File-backed external merge sort for fixed-width signed 32-bit records.
    // RAM is bounded by one chunk, fanIn input buffers, one output buffer,
    // and O(fanIn) merge heads; run-path metadata is generated by index.
    static SortStats sort(Path input, Path output, int maxRecordsInMemory,
            int fanIn, int bufferBytes) throws IOException {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(output, "output");
        if (maxRecordsInMemory < 1 || fanIn < 2 || bufferBytes < 4) {
            throw new IllegalArgumentException(
                    "Need chunk>=1, fanIn>=2 and buffer>=4");
        }
        Path source = input.toAbsolutePath().normalize();
        Path destination = output.toAbsolutePath().normalize();
        if (source.equals(destination)
                || (Files.exists(destination)
                    && Files.isSameFile(source, destination))) {
            throw new IllegalArgumentException(
                    "Input and output must be different files");
        }
        long bytes = Files.size(source);
        if (bytes % Integer.BYTES != 0) {
            throw new IOException(
                    "Input must contain complete 4-byte integer records");
        }
        long totalRecords = bytes / Integer.BYTES;
        Path parent = destination.getParent();
        Files.createDirectories(parent);
        Path work = Files.createTempDirectory(parent, ".external-sort-");
        try {
            Path currentDir = Files.createDirectory(work.resolve("runs-0000"));
            long runCount = 0;
            long remainingRecords = totalRecords;
            try (DataInputStream in = new DataInputStream(
                    new BufferedInputStream(
                            Files.newInputStream(source), bufferBytes))) {
                while (remainingRecords > 0) {
                    int count = (int) Math.min(
                            (long) maxRecordsInMemory, remainingRecords);
                    int[] chunk = new int[count];
                    for (int i = 0; i < count; i++) {
                        chunk[i] = in.readInt();
                    }
                    Arrays.sort(chunk);
                    Path run = currentDir.resolve(runName(runCount));
                    try (DataOutputStream out = new DataOutputStream(
                            new BufferedOutputStream(
                                    Files.newOutputStream(run), bufferBytes))) {
                        for (int value : chunk) out.writeInt(value);
                    }
                    runCount++;
                    remainingRecords -= count;
                }
            }

            long initialRuns = runCount;
            int mergePasses = 0;
            while (runCount > 1) {
                Path nextDir = Files.createDirectory(
                        work.resolve(String.format(
                                Locale.ROOT, "runs-%04d", mergePasses + 1)));
                long nextRunCount = runCount / fanIn
                        + (runCount % fanIn == 0 ? 0 : 1);
                long groupStart = 0;
                long outputIndex = 0;
                while (groupStart < runCount) {
                    int groupSize = (int) Math.min(
                            (long) fanIn, runCount - groupStart);
                    Path target = nextDir.resolve(runName(outputIndex++));
                    if (groupSize == 1) {
                        Files.move(currentDir.resolve(runName(groupStart)),
                                target);
                    } else {
                        mergeRuns(currentDir, groupStart, groupSize,
                                target, bufferBytes);
                    }
                    groupStart += groupSize;
                }
                deleteTree(currentDir);
                currentDir = nextDir;
                runCount = nextRunCount;
                mergePasses++;
            }

            if (runCount == 0) {
                try (OutputStream ignored = Files.newOutputStream(
                        destination, StandardOpenOption.CREATE,
                        StandardOpenOption.TRUNCATE_EXISTING,
                        StandardOpenOption.WRITE)) {
                    // Empty input has an empty output.
                }
            } else {
                Files.copy(currentDir.resolve(runName(0)), destination,
                        StandardCopyOption.REPLACE_EXISTING);
            }
            return new SortStats(totalRecords, initialRuns, mergePasses);
        } finally {
            deleteTree(work);
        }
    }

    static void writeInts(Path path, int[] values) throws IOException {
        try (DataOutputStream out = new DataOutputStream(
                new BufferedOutputStream(Files.newOutputStream(path)))) {
            for (int value : values) out.writeInt(value);
        }
    }

    static boolean equalsExpected(Path path, int[] expected)
            throws IOException {
        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(Files.newInputStream(path)))) {
            for (int value : expected) {
                if (in.readInt() != value) return false;
            }
            return in.read() == -1;
        }
    }

    static void examples() throws Exception {
        Path demo = Files.createTempDirectory("external-memory-choice-demo-");
        try {
            Path input = demo.resolve("input.bin");
            Path output = demo.resolve("sorted.bin");
            int[] values = new int[10_003];
            SplittableRandom random = new SplittableRandom(5592026L);
            for (int i = 0; i < values.length; i++) {
                values[i] = random.nextInt(-1001, 1002);
            }
            int[] expected = values.clone();
            Arrays.sort(expected);
            writeInts(input, values);

            SortStats stats = sort(input, output, 127, 3, 1024);
            check(stats.records() == values.length, "Record count mismatch");
            check(stats.initialRuns() == 79, "Initial run count mismatch");
            check(stats.mergePasses() == 4, "Merge pass count mismatch");
            check(equalsExpected(output, expected),
                    "External result differs from in-memory oracle");
            System.out.println("External sort: records=" + stats.records()
                    + ", initialRuns=" + stats.initialRuns()
                    + ", mergePasses=" + stats.mergePasses()
                    + ", fanIn=3");
            System.out.println("Output oracle: PASS, first=" + expected[0]
                    + ", last=" + expected[expected.length - 1]);

            Path emptyInput = demo.resolve("empty.bin");
            Path emptyOutput = demo.resolve("empty-sorted.bin");
            Files.createFile(emptyInput);
            SortStats emptyStats = sort(
                    emptyInput, emptyOutput, 8, 2, 128);
            check(emptyStats.records() == 0
                    && Files.size(emptyOutput) == 0,
                    "Empty input handling failed");
            System.out.println("Empty input: records=0, outputBytes=0");

            Path invalid = demo.resolve("invalid.bin");
            Files.write(invalid, new byte[] {1, 2, 3});
            boolean badWidthRejected = expectFailure(IOException.class,
                    () -> sort(invalid, demo.resolve("bad-out.bin"),
                            8, 2, 128));
            check(badWidthRejected, "Partial integer record not rejected");
            System.out.println("Invalid 3-byte input rejected: "
                    + badWidthRejected);

            boolean samePathRejected = expectFailure(
                    IllegalArgumentException.class,
                    () -> sort(input, input, 8, 2, 128));
            check(samePathRejected, "Same input/output must be rejected");
            System.out.println("Same input/output path rejected: "
                    + samePathRejected);
            System.out.println(
                    "Random oracle QA: PASS (10003 exact records; "
                    + "multi-pass merge; empty and invalid cases)");
        } finally {
            deleteTree(demo);
        }
    }

    public static void main(String[] args) throws Exception {
        examples();
    }
}
```

### 13.3. Compile and Run

Requires JDK 17 or higher. Save with the exact filename:

```bash
javac ExternalMemoryChoiceDemo.java
java ExternalMemoryChoiceDemo
```

**Exact stdout:**

```text
External sort: records=10003, initialRuns=79, mergePasses=4, fanIn=3
Output oracle: PASS, first=-1001, last=1001
Empty input: records=0, outputBytes=0
Invalid 3-byte input rejected: true
Same input/output path rejected: true
Random oracle QA: PASS (10003 exact records; multi-pass merge; empty and invalid cases)
```

### 13.4. Program Explanation

**Run generation:** Reads up to 127 ints per chunk, sorts in an `int[]`, and writes a binary run. 10,003 records yield:

```text
ceil(10003/127) = 79 initial runs.
```

**Multi-way merge:** Fan-in 3, each group opens at most 3 input runs. The heap holds the current head of each run. Passes:

```text
79 -> 27 -> 9 -> 3 -> 1
```

resulting in 4 merge passes. A lone run at the end of a generation is moved to the new generation without merging records.

**Not keeping a full list of paths:** Run paths are derived from a `long` index; memory never needs a `List<Path>` of size R. The directory still holds many filesystem entries, so file count limits and directory performance still warrant monitoring.

**Independent oracle:** The test harness holds a small 10,003-element array, clones it, and sorts via `Arrays.sort` for ground truth; it then reads the output file sequentially and compares every value. The oracle array lives only in the test, outside the external sort algorithm.

**Empty file:** Zero runs; the program writes a 0-byte output file.

**3-byte file:** Cannot contain a complete int32 record, so it is rejected with `IOException`.

**Same input/output path:** Rejected to prevent overwriting the source before processing completes.

### 13.5. Complexity and Code Budgets

Let N be record count, C be `maxRecordsInMemory`, F be fan-in, B be records per block, and R=ceil(N/C):

```text
Initial runs: R = ceil(N/C).
Merge passes: P = ceil(log_F R), for R>1.

Run generation CPU: O(N log C).
Each merge pass CPU: O(N log F).
All merge passes: O(P*N log F).

Run generation RAM:
    O(C + bufferBytes) records/bytes, plus output buffer.

Merge RAM:
    O(F*bufferBytes + F) plus output buffer.

Heap/path metadata:
    O(F) for a merge group; run index is scalar long.
```

For this implementation, the upper I/O estimate covers run generation, P merge passes, and the final copy:

```text
about 2*(N/B)*(P+2) block transfers.
```

This estimate assumes full-data reads and writes per pass; singleton run moves and partial blocks can make the real count lower. An engine writing the final merge pass directly to output saves the final-copy read/write pair.

## 14. Common Mistakes When Data Exceeds RAM

1. Comparing file size against RAM without accounting for decoded object footprint.
2. Using total machine RAM instead of actual process/container memory limits.
3. Forgetting heap overhead, native/direct buffers, thread stacks, GC, and page cache.
4. Parsing an entire file into an `ArrayList` and calling it streaming.
5. Reading a stream while keeping a `HashMap` whose key count grows unboundedly.
6. Assuming exact distinct count can always be computed in O(1) memory.
7. Using an approximate sketch without documenting error bounds and semantics.
8. Using a Bloom filter as definitive proof that a key exists.
9. Choosing external sort when data is already sorted and only needs one aggregation pass.
10. Choosing hash aggregation when output must be ordered by key.
11. Using hash join when the build-side hash table does not actually fit in RAM.
12. Estimating build-side size from compressed file size rather than decoded hash footprint.
13. Opening all runs simultaneously, exceeding the file descriptor limit.
14. Choosing a large fan-in while forgetting F input buffers.
15. Choosing chunks too large, triggering OOM or heavy GC pressure.
16. Choosing chunks too small, creating too many runs and merge passes.
17. Omitting the read/write cost of every merge pass.
18. Using an I/O formula that omits the implementation's final copy.
19. Assuming one block transfer takes a fixed millisecond across all storage media.
20. Doing dense random reads without accounting for latency and cache misses.
21. Assuming memory mapping (`mmap`) magically makes oversized data fit in RAM.
22. Failing to budget scratch space when old and new generations coexist.
23. Deleting old runs before the new generation is completely written.
24. Lacking temp file cleanup after crashes.
25. Overwriting input with output before processing completes.
26. Not checking whether file size is a multiple of record width.
27. Reading variable-length records without validating length or truncation.
28. Not verifying record counts or checksums after sort/merge.
29. Dropping duplicate records during merge.
30. Assuming stable tie ordering when the comparator lacks a sequence ID.
31. Hash partitioning with inconsistent hash seeds or key normalization.
32. Assuming hash partitioning guarantees equal partition sizes.
33. Ignoring heavy hitters/skew.
34. Repartitioning the same key without valid partial aggregation/reduce steps.
35. Running hash join on skewed keys producing huge Cartesian outputs without estimating Z.
36. Running nested-loop join on two large tables without counting scans.
37. Sorting both sides for sort-merge join even when one side already has a useful index/order.
38. Ignoring serialization and network shuffle when distributing.
39. Adding workers without measuring network and storage bottlenecks.
40. Not using predicate pushdown/partition pruning when scanning columnar data.
41. Building an index for a one-off query without weighing build cost.
42. Ignoring update/compaction/write amplification of indexes/LSM trees.
43. Missing bounded queues/backpressure in streaming pipelines.
44. Measuring only CPU time while ignoring bytes read/written and spill.
45. Benchmarking with inconsistent warm/cold caches.
46. Running an in-memory test oracle on massive production inputs.
47. Skipping empty files, partial blocks, duplicate-heavy, and skewed tests.
48. Not testing disk full, permissions, temp quotas, and interrupted I/O.
49. Treating a fixed-width int32 demo as a general CSV/JSON parser.
50. Claiming bounded RAM while storing a `List<Path>` for billions of runs.
51. Failing to specify whether input may mutate during execution.
52. Treating random test PASS as proof against all input/file corruption cases.
53. Confusing correctness limits with throughput/capacity limits.
54. Forgetting output Z can exceed input.
55. Failing to specify whether output overwrites or appends.
56. Having no retry/idempotency plan when a pass fails.
57. Deleting source data before output is verified/published.
58. Using approximate results where exact answers are required.
59. Choosing distributed processing when cluster overhead outweighs the workload.
60. Failing to document the assumptions, invariants, and limits of the implementation itself.

## 15. Self-Study Exercises with Answers

**Exercise 1.** Why can a 4 GB compressed file require far more than 4 GB of RAM when parsed?

**Answer:** Object/string/map representations carry overhead and decoded data can be much larger than the compressed file.

**Exercise 2.** What tasks fit streaming best?

**Answer:** Single-pass scans, filtering/transforms, or aggregations with bounded state.

**Exercise 3.** Why can streaming a file while keeping all keys in a `HashMap` still OOM?

**Answer:** `HashMap` state grows with key cardinality; streaming bounds only the input buffer, not state.

**Exercise 4.** When does exact sorting require external processing?

**Answer:** When the entire dataset to sort cannot be held simultaneously in available RAM.

**Exercise 5.** What does run generation in external merge sort do?

**Answer:** Reads RAM-sized chunks, sorts each chunk, and writes sorted runs to storage.

**Exercise 6.** N=10003, C=127, how many initial runs are created?

**Answer:** ceil(10003/127)=79.

**Exercise 7.** R=79, F=3 requires how many merge passes?

**Answer:** 4: 79→27→9→3→1.

**Exercise 8.** Why shouldn't fan-in be increased indefinitely?

**Answer:** Each run needs a buffer/stream and file descriptor; RAM and OS limits will be exceeded.

**Exercise 9.** How does each merge pass read and write data?

**Answer:** Typically reads all input runs and writes merged output runs, roughly 2N/B block transfers.

**Exercise 10.** Why does the demo code have P+2 instead of P+1 in its I/O formula?

**Answer:** It writes the final run in scratch and then copies it to output, adding one read/write pass.

**Exercise 11.** If the final merge writes directly to output, what is saved?

**Answer:** One full read and one full write of the final run.

**Exercise 12.** With C=10 million `int`s, roughly how much space does the chunk array alone take?

**Answer:** Roughly 40 million bytes (about 38.1 MiB), excluding JVM overhead.

**Exercise 13.** Merge fan-in 64 with 64 KiB buffer per input needs how much input buffer space?

**Answer:** 4 MiB for 64 input buffers, plus output buffer and metadata.

**Exercise 14.** Why must file descriptors be budgeted?

**Answer:** Each open input run being merged holds an open file stream; too many can exceed OS limits.

**Exercise 15.** What invariant does hash-partitioned `GROUP BY` require?

**Answer:** All records with the same key must land in the same partition.

**Exercise 16.** Does hash partitioning guarantee equal-sized partitions?

**Answer:** No; skew and heavy hitters can create oversized partitions.

**Exercise 17.** Can changing the hash seed always split a hot key into independent partitions?

**Answer:** No; records with the same key still must be merged properly. Partial aggregation followed by reduction works if the aggregate allows.

**Exercise 18.** When does Grace hash join fit?

**Answer:** Both sides are large, can be partitioned with the same key hash, and each partition pair fits in RAM or supports recursive spill.

**Exercise 19.** What is the partitioning condition for both join sides?

**Answer:** Same hash function, seed, and key normalization so matching keys land in matching partitions.

**Exercise 20.** Why can join output be larger than both inputs?

**Answer:** If a key appears r times in R and s times in S, the join can produce r*s pairs.

**Exercise 21.** When is sort-merge join worth considering?

**Answer:** When inputs are already sorted or sorted output is needed, and sequential scans of both sides are advantageous.

**Exercise 22.** When does in-memory hash join fit?

**Answer:** When the build side's hash table fits within the memory budget after accounting for object overhead.

**Exercise 23.** When can nested-loop join make sense?

**Answer:** When one side is very small or block nested-loop reuses blocks in RAM; total scan passes must be computed.

**Exercise 24.** When should a B-tree index be used?

**Answer:** Repeated point/range lookups where index build/update/storage costs are amortized by queries.

**Exercise 25.** Which workload do LSM-trees typically optimize for?

**Answer:** Write-heavy workloads, batching writes and flushing/compacting into sorted runs; at the cost of compaction/write amplification.

**Exercise 26.** What does predicate pushdown achieve?

**Answer:** Pushes filter conditions down to storage/scan layers to skip unnecessary records, partitions, or columns.

**Exercise 27.** Does HyperLogLog return an exact distinct count?

**Answer:** No, it estimates with statistical error.

**Exercise 28.** Can a Bloom filter have false positives?

**Answer:** Yes; membership can report "possibly present" even when a key was never added.

**Exercise 29.** What estimation property does Count-Min Sketch have with non-negative updates?

**Answer:** Frequency estimates are never lower than true frequencies, with error depending on parameters and assumptions.

**Exercise 30.** Why not use approximate counts for reconciliations requiring exactness?

**Answer:** Approximation error can alter decisions or violate exactness requirements.

**Exercise 31.** Is distributed processing always faster than a single machine?

**Answer:** No; network shuffle, serialization, skew, and coordination overhead can exceed the benefit.

**Exercise 32.** What should be measured besides CPU time during external sort?

**Answer:** Bytes read/written, pass count, peak scratch space, peak RSS, heap, GC, I/O wait, and storage throughput.

**Exercise 33.** Why doesn't memory mapping automatically solve data larger than RAM?

**Answer:** Pages are still paged in from storage; poor access patterns can trigger heavy page faults/thrashing.

**Exercise 34.** If old and new merge generations coexist, what must be budgeted?

**Answer:** Scratch can approach 2× dataset size, plus input, output, and safety margin.

**Exercise 35.** Why doesn't the demo code store a `List<Path>` of all runs?

**Answer:** Avoids heap metadata growing with R; paths are generated from run indexes.

**Exercise 36.** If records are variable-length CSV lines, can the int32 demo be used directly?

**Answer:** No; it needs parsing/record framing, length validation, and variable-length buffering.

**Exercise 37.** If stable sorting of equal-key records is required, what must be added?

**Answer:** A sequence ID or original position as a comparator tie-breaker stored with each record.

**Exercise 38.** If an input file has 3 bytes in int32 format, what is the right behavior?

**Answer:** Reject it because the file does not contain complete integer records.

**Exercise 39.** Why verify record count after sorting?

**Answer:** To catch lost/extra records during run generation or merging; checksums/multiset validation can be added too.

**Exercise 40.** Name three prerequisites before deploying an external algorithm to production.

**Answer:** Budgeted RAM/scratch/file descriptors, correctness verified against oracle/checksums, and explicit contracts for failure/retry/cleanup/output publishing.

## 16. Decision and Implementation Checklist

- [ ] Defined exactness, ordering, duplicates, and output semantics?
- [ ] Measured N, record width, decoded footprint, and key cardinality?
- [ ] Determined the actual process/container RAM budget?
- [ ] Accounted for object/HashMap/buffer/thread/native overhead?
- [ ] Can the work be solved in one pass with bounded streaming state?
- [ ] If sorting, calculated C, R, F, and merge pass count?
- [ ] Does fan-in respect RAM buffer and file descriptor limits?
- [ ] Does the I/O estimate include run generation, every merge pass, and final copy?
- [ ] Is scratch space sufficient for old/new generations, input, and output?
- [ ] Can output Z exceed input and is it budgeted?
- [ ] If hash partitioning, analyzed skew and heavy hitters?
- [ ] If joining, estimated build-side footprint and output cardinality?
- [ ] If repeated queries, compared scan cost against index/database build cost?
- [ ] If approximate, documented error bounds and false-positive/overestimate semantics?
- [ ] If distributed, accounted for network shuffle, serialization, and retries?
- [ ] Does the pipeline have bounded queues/backpressure?
- [ ] Are file format, encoding, record width/length, and checksums specified?
- [ ] Is input kept immutable during processing?
- [ ] Is there a plan for temp cleanup, crash recovery, and idempotent retries?
- [ ] Is output verified before publishing or deleting source data?
- [ ] Tested empty, duplicates, negative values, skew, partial records, and disk errors?
- [ ] Do the independent oracle and test sample stay within the test harness RAM budget?
- [ ] Do benchmarks record hardware, cache, buffers, heap, and I/O bytes?
- [ ] Are the limitations of sample code vs. a production engine explicitly stated?

## Conclusion

When data does not fit in memory, select the algorithm by access pattern and I/O model:

- **Streaming** for single scans with small state.
- **External merge sort** when exact global order is needed.
- **External hash partitioning** for GROUP BY/hash joins when partitions fit in RAM, while handling skew.
- **Sort-merge join** when order exists or sequential scans help.
- **Database/index/columnar storage** for repeated queries, point/range access, and analytical scans.
- **Approximate sketches** only when error is acceptable.
- **Distributed processing** when single-machine capacity/throughput is genuinely exceeded after accounting for network overhead.

Sound decisions rest on available RAM, decoded footprint, block size, pass counts, fan-in, file descriptors, scratch space, output size, and data distribution. The Java program in this lesson illustrates a **file-backed external merge sort**, bounding chunks and merge buffers within configured limits, verifying output against an independent oracle, and explicitly stating format and runtime limitations.
