# Choosing Batch Size Based on Available Memory

## 1. Problem: Processing Data Larger Than RAM

In **external-memory** algorithms, data is stored primarily on disk or external storage and moved into main memory in chunks for processing. A task that reads logs, sorts large files, runs ETL, performs hash aggregation, or imports data can fail if it attempts to hold the entire dataset in RAM. The usual solution is to split work into **batches/chunks**, processing and writing out the current batch before moving to the next.

However, batches that are either too small or too large both carry costs:

- **Too small:** creates many intermediate files, incurs excessive read/write cycles and startup overhead; external merge sort may require extra merge passes.
- **Too large:** easily exhausts heap/RAM, increases garbage collection time, causes paging, or even triggers container OOM-kills.
- **Ignoring variable-length data:** a batch of 1,000 large JSON records can consume far more memory than 100,000 32-bit integers.
- **Ignoring concurrency:** multiple workers each holding a batch can consume more RAM than the entire application's limit.

The right mindset is **budgeting in bytes**, accounting for all structures that must coexist simultaneously, reserving headroom for variance, sizing the batch to fit the budget, and evaluating throughput/latency with real measurements.

The central question: if an algorithm is allocated M bytes of working memory, has F bytes of fixed overhead, S bytes of safety reserve, and each record actually occupies r bytes, what is the maximum number of records per batch?

~~~text
F + S + batchCount*r <= M

batchCount <= floor((M-F-S)/r)
~~~

This formula is safe only if F and r sufficiently include **buffers, auxiliary structures, and temporary copies**; if r is merely the on-disk serialized length or an average size, this is only a rough estimate, not a guarantee.

This lesson presents the formula, its application to **external merge sort**, computing run counts and fan-in, managing file descriptors, handling variable-length rows, backpressure, verifying correctness, and implementing a Java 17 example running on real files.

## 2. The N–M–B External Memory Model

In the classical I/O model, we distinguish:

~~~text
N: dataset size / number of elements
M: internal RAM available to the algorithm
B: data block transferred per I/O operation
~~~

When applying byte-based formulas, **N, M, and B must be converted to the same unit**. For an array of N 32-bit signed integers stored in binary, the file size is `4*N` bytes.

The CPU operates on data in RAM very quickly, whereas reading/writing secondary storage has distinct latency and cost. External-memory algorithms strive to reduce **block transfers** and favor sequential reads/writes whenever possible.

### Do Not Confuse Block Size with Java Buffer Size

A `BufferedInputStream` can prefetch many bytes into an array. Calling `readInt()` repeatedly does not mean each call touches the physical device. The operating system also has a page cache, the filesystem has read-ahead, and storage devices have their own caches and schedulers.

Therefore, **logical bytes read/written** by code, API call counts, and **actual physical I/O** are distinct quantities. The I/O model aids algorithmic reasoning, while benchmarking determines performance on a real system.

### Common Units

- 1 KiB = 1,024 bytes.
- 1 MiB = 1,048,576 bytes.
- 1 MB = 1,000,000 bytes.
- Java `int` is 32-bit; a value written via `DataOutputStream.writeInt` produces 4 bytes, big-endian.
- Java `long` is 64-bit; record/byte counts or large checksums should use `long` to avoid overflow in intermediate multiplications.

A batch of one million `int`s has 4,000,000 bytes of **payload**, yet Java arrays also have headers, and streams and algorithm code have additional overhead. Never treat `payloadBytes == peakProcessMemory`.

## 3. What Must Be Subtracted from the RAM Budget?

A memory plan should separate its components:

~~~text
Mwork = S + F + I + O + P + H

S: safety reserve / headroom
F: fixed algorithm overhead
I: active input buffers
O: active output buffers
P: batch record payload
H: heap, index, hashmap, metadata, sort workspace...
~~~

Different phases allocate memory differently. During **run generation** in external sort, we need one element array, one input buffer, and one output buffer. During a **k-way merge**, we need k input buffers, one output buffer, and a priority queue holding the head state of each run; we do not need to keep all k runs in RAM.

### Mwork Is Not Necessarily Whole-Machine RAM

In Java, `-Xmx` limits the maximum heap, excluding native memory, thread stacks, direct memory, page cache, and the OS. A container has its own memory limit; concurrent tasks also share that quota.

Hence, define **Mwork as the budget for the specific algorithm being planned**, rather than assuming all available RAM. The demonstration code uses `workingBytes` as a planning level, **not a hard JVM memory-enforcement mechanism**.

### What Is the Purpose of the Safety Reserve?

Object sizes, GC behavior, temporary buffers, decompression, and concurrency can push peak memory above nominal calculations. Reserve S bytes to absorb discrepancies.

A percentage reserve is only a starting point. Measure on difficult inputs with outliers in the actual deployment environment and adjust accordingly. Eliminating the reserve entirely increases OOM risk rather than optimizing performance.

### Distinguish Peak Usage from Cumulative Over Time

If read, transform, sort, and write phases execute **sequentially** and release memory between phases, the peak is the maximum across the phases. If a pipeline runs **concurrently** and retains multiple batches in queues, all concurrently held memory must be **summed**.

## 4. Formula for Fixed-Size Record Batches

Suppose each record is stored in an `int[]` with a 4-byte payload per element. Let:

~~~text
Mwork: working-memory budget
S: safety reserve
F: fixed workspace overhead allowance
I: input buffer for run generation
O: output buffer for run generation

payloadBytes = Mwork - S - F - I - O

runCapacity = floor(payloadBytes / 4)
~~~

If `payloadBytes < 4`, the budget cannot hold even a single integer under the model; adjust or reject it. If a batch holds `c` records, the array storing the batch needs roughly `4*c` payload bytes, while headers/overhead must be covered by F/S.

### Example: 2 MiB for the Algorithm

| Item | Bytes | Conversion |
| --- | ---: | --- |
| Mwork | 2,097,152 | 2 MiB |
| S | 524,288 | 512 KiB |
| F | 262,144 | 256 KiB |
| I | 65,536 | 64 KiB |
| O | 65,536 | 64 KiB |
| Remaining for payload | 1,179,648 | 1,125 KiB |
| Payload per int | 4 | bytes |
| Batch capacity | 294,912 | ints |

~~~text
2,097,152 - 524,288 - 262,144 - 65,536 - 65,536
= 1,179,648

floor(1,179,648 / 4) = 294,912
~~~

Suppose there are 700,000 ints:

~~~text
inputBytes = 700,000 * 4 = 2,800,000

run0: 294,912 ints
run1: 294,912 ints
run2: 110,176 ints

numberOfRuns = ceil(700000/294912) = 3
~~~

**The final batch contains only the records actually read**; do not pad with zeros or dummy records to fill capacity, as doing so alters the data.

### Record Count Does Not Mean Bytes

If `int[]` is replaced with `List<String>` or `ArrayList<Record>`, bytes per record are much larger and harder to pin down, so the formula must change for the new representation. Never take 4 bytes/record from this example and apply it to JSON or Java objects.

## 5. Variable-Length Records and Dynamic Byte Limits

Suppose three JSON lines have storage sizes:

~~~text
rowA:       80 bytes
rowB:      250 bytes
rowC: 8,000,000 bytes
~~~

Picking a batch of 10,000 lines based on a 200-byte average can fail upon encountering a huge record.

### Raw Bytes and Heap Usage Are Two Different Things

- A string with Unicode characters has a different UTF-8 byte count than character count.
- Parsing JSON creates many map/list/string/number objects.
- Raw bytes, decoded text, parsed objects, transformed objects, and serialization buffers may coexist simultaneously.
- Some sorting routines create index arrays or temporary copies.
- Compressed data can expand substantially upon decompression.

For safe estimation, use a **reasonable upper bound** on per-record processing cost or a dynamic byte limit with an overflow mechanism.

### Assembling Batches by Bytes

~~~text
batch = empty
used = 0

for each record:
    cost = estimateRetainedBytes(record)

    if cost > payloadBudget:
        handleOversizedRecord(record)  // spill, stream, reject
        continue

    if used + cost > payloadBudget:
        processAndRelease(batch)
        batch = empty
        used = 0

    batch.add(record)
    used += cost

if batch not empty:
    processAndRelease(batch)
~~~

Include temporary workspace allocated during **processAndRelease**. Never treat `estimateRetainedBytes()` as an exact JVM measurement if it relies solely on serialized data size.

### Larger Than a Single Batch

If a single record exceeds the budget even on its own, stream it in pieces if semantics allow, keep the payload on disk and process by offset, or fail with a clear error. **Never silently truncate a record**, as that alters data.

## 6. Backpressure and Multiple Concurrent Batches

Even if each individual batch fits in RAM, a system can OOM if too many batches sit buffered between stages.

Example:

~~~text
reader -> queue -> 4 processors -> queue -> writer
~~~

If the reader produces batches faster than the writer consumes them and queues are unbounded, backlog memory will grow.

### Concurrency Budget

A planning bound:

~~~text
peakMemory
 <= sharedFixed
  + activeWorkers * peakPerWorker
  + queuedBatches * queuedBatchBytes
  + safetyReserve
~~~

Know **how many workers can process simultaneously**, what structures each worker retains, how many batches sit in queues, and how many copies of the same data exist.

### Purposeful Backpressure

Use queues bounded by batch count or bytes. Upon hitting the threshold, the reader pauses until consumers free memory; do not keep creating batches solely to avoid I/O wait time.

Reducing batch size while increasing concurrency from one worker to ten can **increase** peak RAM. Optimization must consider the pair `(batchSize, concurrency)`.

### Time and Latency

Larger batches can raise throughput by amortizing per-batch overhead, yet wait time to fill a batch and processing time before emitting output also rise. An interactive system with a tight latency SLA may choose a smaller batch than the throughput-maximizing configuration.

## 7. External Merge Sort: Splitting and Merging Batches

A standard out-of-memory algorithm is **external merge sort**:

1. **Run generation:** read a batch not exceeding `runCapacity`, sort in RAM, write to a sorted file. Repeat until input ends.
2. **Merging runs:** pick up to k runs, open one stream per run plus one output stream, use a priority queue holding the head element of each run, and emit a larger run.
3. Continue until only one final run remains; that is the sorted output file.

~~~text
unsorted input file
       |
       v
batch 0 -> sort -> run0
batch 1 -> sort -> run1
batch 2 -> sort -> run2
                  |
                  v
       multi-pass merging
                  |
                  v
        final sorted file
~~~

### Run Generation Invariant

Each run contains the exact multiset of elements read in one batch, sorted. Together, all runs contain **every input record once**, with no missing or extra records.

### Why Is Creating Runs Useful?

We only need enough RAM to sort **one batch**, while the original data and runs stay on disk. Each run is written and read sequentially. This differs from reading an entire 700,000-int file into one array before calling `Arrays.sort`.

### Number of Runs

With N_records elements and capacity c≥1:

~~~text
initialRuns = ceil(N_records/c)
~~~

For N_records=0, there are no runs and output must be empty. For 1..c elements, there is only one run and no merge pass is needed.

## 8. Merge Fan-In: RAM and File Descriptors

In a **k-way** merge, we typically need:

- k input buffers, each I bytes.
- One output buffer of O bytes.
- A head/metadata entry per run, estimated at H bytes/run.
- Fixed overhead F and safety reserve S.

Memory constraint:

~~~text
S + F + O + k*(I+H) <= Mwork
~~~

And if at most D simultaneously open files are allowed for a merge, we need:

~~~text
k input files + 1 output file <= D

k <= D-1
~~~

Hence:

~~~text
k_memory = floor((Mwork-S-F-O)/(I+H))
k_files  = D-1
k        = min(k_memory, k_files, numberOfRuns)
~~~

To reduce the number of runs in a pass, we must have **k≥2**. If k=1, merging one run into one run makes no progress.

### Calculation for the 2 MiB Configuration

~~~text
Mwork-S-F-O
= 2,097,152 - 524,288 - 262,144 - 65,536
= 1,245,184

I = 65,536 bytes
H = 128 bytes/run (estimate)

k_memory = floor(1,245,184 / 65,664) = 18
~~~

However, the demo configuration permits only **D=3 files**, comprising two inputs and one output:

~~~text
k_files = 3-1 = 2
mergeFanIn = min(18,2,3) = 2
~~~

Here the **file descriptor limit**, not RAM, caps how many runs can merge concurrently. In real systems, also account for log files, sockets, other merge threads, and the process-wide file limit.

`H=128 bytes/run` is only a **planning estimate**, not a guaranteed Java object size. Measure in practice and rely on S to absorb discrepancies.

## 9. Pass Count, Odd Runs, and Logical I/O

With R initial runs and fan-in k≥2, the number of merge passes in the model is approximately bounded by:

~~~text
passes = ceil(log_base_k(R))   (R>1)
~~~

When R=3 and k=2:

~~~text
initial:
  run0 294,912 ints
  run1 294,912 ints
  run2 110,176 ints

pass1:
  merge(run0,run1) -> merged01 589,824 ints
  carry(run2)      -> run2    110,176 ints

pass2:
  merge(merged01,run2) -> final 700,000 ints

merge passes = 2
~~~

If the last group of a pass contains **only one run**, it can be carried straight into the next pass without re-reading or rewriting it. This avoids unnecessary I/O.

### Logical Bytes Transferred

Run generation reads the input and writes the runs:

~~~text
2,800,000 read + 2,800,000 write
= 5,600,000 bytes
~~~

Pass 1 merges the first two runs:

~~~text
2 * 589,824 * 4 = 4,718,592 bytes
~~~

Pass 2 merges all data:

~~~text
2 * 700,000 * 4 = 5,600,000 bytes
~~~

Total **logical read + write traffic for the sort phases**:

~~~text
5,600,000 + 4,718,592 + 5,600,000
= 15,918,592 bytes
~~~

This excludes input creation, output verification, file metadata, page cache, and physical I/O outside the model. Increasing the open-file limit to D=4 (with memory already sufficient for k=3) merges all three runs in a single pass, eliminating intermediate I/O.

### Too-Small Batches Can Explode Pass Counts

Reading only 1,000 ints per batch from 700,000 ints produces **700 runs**. With k=2, merge levels jump to `ceil(log₂ 700)=10`, versus 2 levels at capacity=294,912. Many files and passes inflate overhead.

## 10. Complexity in the I/O Model

In the B-block transfer model, external merge sort has asymptotic I/O cost commonly stated as:

~~~text
O((N/B) * (1 + log_(M/B)(N/B)))
~~~

under standard assumptions such as M sufficiently larger than B, data partitioned into blocks, and multiway merging available. Always use **consistent units**, without confusing N_records with N_bytes.

### CPU Cost

A run of c elements needs roughly O(c log c) comparisons with standard sorting. A k-way merge using a priority queue takes O(N_merge log k) heap operations. When storage is slow, however, pass count and I/O volume usually dominate.

### When Does Increasing Batch Size Not Help?

- Parsing/decompression is slow, making the job CPU-bound.
- Heavy object sorting triggers severe GC.
- Storage/network is already saturated, or page cache is insufficient.
- Multiple workers contend for the same disk.
- Run files become too large, causing high-latency read/write paths or exhausting disk space.

Thus **theoretical bounds do not replace benchmarks**. Measure peak memory and throughput on representative inputs before choosing a production configuration.

## 11. Fixed Input Example and Reference Results

The Java example in this lesson creates a binary file of 700,000 32-bit signed integers:

~~~text
value(i) = ((i*37) mod 10007) - 5000

i = 0..699999
~~~

The value domain is `[−5000,5006]`. Many duplicates occur; checking only min/max and sum **does not prove multiset preservation**.

### Batch and Merge Plan

~~~text
working budget:       2 MiB
safety reserve:      512 KiB
fixed overhead:      256 KiB
input buffer:         64 KiB
output buffer:        64 KiB
per-run state:       128 bytes (estimate)
max merge open files: 3

run capacity:        294912 integers
initial runs:             3
merge fan-in:             2
merge passes:             2
input file size:    2800000 bytes
~~~

Computed independently via a loop over the data generation formula:

~~~text
count = 700000
min   = -5000
max   = 5006
sum   = 1897415
~~~

The sum checksum 1,897,415 is only a secondary cross-check. The code computes **expected frequencies** for every value from the input generator, scans the output, and checks exact frequencies, while verifying nondecreasing order and unchanged record count.

### Reproducibility

Using an integer formula instead of an RNG makes test results deterministic and seed-independent. When benchmarking with random data, publish the seed, value distribution, and test conditions.

## 12. Java 17: Budget-Driven External Sort

The following program uses **real binary files** and `DataInputStream/DataOutputStream`; this is not pseudocode.

- `Budget.runCapacity`: computes the maximum ints holdable in an array under the budget.
- `Budget.mergeFanIn`: caps concurrently merged runs by memory buffers and file limit.
- `createRuns` inside `externalSort`: each batch is read into `int[]`, sorted, and written as a sorted run.
- `mergeSorted`: priority queue holds **one head per run**, without loading whole runs.
- `externalSort`: merges in passes down to one run; handles empty input and carries singleton runs.
- `audit`: verifies sortedness, record count, min/max, checksum, and an independent frequency table.
- `finally`: deletes temporary files created by the program while the JVM thread runs; cleanup is not guaranteed after a crash or hard kill.

This lesson does not build a production fault-tolerant output pipeline: for transactional output publishing, write to a temporary output and publish only after verification, using atomic move and filesystem-appropriate recovery.

**Save as `BatchSizingExternalSortDemo.java`:**

~~~java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class BatchSizingExternalSortDemo {
    private static final int DOMAIN = 10007;
    private static final int OFFSET = 5000;

    record Budget(long workingBytes, long safetyBytes,
                  long fixedBytes, int inputBufferBytes,
                  int outputBufferBytes, int perRunStateBytes,
                  int maxMergeOpenFiles) {
        Budget {
            if (workingBytes <= 0 || safetyBytes < 0
                    || fixedBytes < 0 || inputBufferBytes < 4
                    || outputBufferBytes < 4
                    || perRunStateBytes < 0
                    || maxMergeOpenFiles < 3) {
                throw new IllegalArgumentException(
                        "invalid budget parameters");
            }
        }

        int runCapacity() {
            long available = workingBytes - safetyBytes
                    - fixedBytes - inputBufferBytes
                    - outputBufferBytes;
            if (available < Integer.BYTES) {
                throw new IllegalArgumentException(
                        "not enough memory for one record");
            }
            return (int) Math.min(
                    available / Integer.BYTES,
                    Integer.MAX_VALUE - 8L);
        }

        int mergeFanIn() {
            long available = workingBytes - safetyBytes
                    - fixedBytes - outputBufferBytes;
            long perInput = (long) inputBufferBytes
                    + perRunStateBytes;
            long memoryCap = available / perInput;
            long fileCap = (long) maxMergeOpenFiles - 1;
            long fan = Math.min(memoryCap, fileCap);
            if (fan < 2) {
                throw new IllegalArgumentException(
                        "not enough memory/files for merge");
            }
            return (int) fan;
        }
    }

    record Stats(long records, int capacity, int fanIn,
                 int initialRuns, int mergePasses) {}
    private record Head(int value, int runIndex) {}
    record Audit(long count, int minimum, int maximum,
                 long checksum, boolean sorted,
                 boolean sameMultiset) {}

    private static int generatedValue(int index) {
        return (int) (((long) index * 37L) % DOMAIN)
                - OFFSET;
    }

    private static void createInput(
            Path file, int count, int bufferSize)
            throws IOException {
        try (DataOutputStream out = new DataOutputStream(
                new BufferedOutputStream(
                        Files.newOutputStream(file),
                        bufferSize))) {
            for (int i = 0; i < count; i++) {
                out.writeInt(generatedValue(i));
            }
        }
    }

    private static void mergeSorted(
            List<Path> sources, Path destination,
            Budget budget) throws IOException {
        PriorityQueue<Head> queue = new PriorityQueue<>(
                Comparator.comparingInt(Head::value)
                        .thenComparingInt(Head::runIndex));
        List<DataInputStream> readers = new ArrayList<>();
        long[] remaining = new long[sources.size()];

        try {
            for (int i = 0; i < sources.size(); i++) {
                Path path = sources.get(i);
                long bytes = Files.size(path);
                if (bytes % Integer.BYTES != 0) {
                    throw new IllegalArgumentException(
                            "run size not divisible by four");
                }

                DataInputStream in = new DataInputStream(
                        new BufferedInputStream(
                                Files.newInputStream(path),
                                budget.inputBufferBytes()));
                readers.add(in);

                long count = bytes / Integer.BYTES;
                if (count > 0) {
                    queue.add(new Head(in.readInt(), i));
                    count--;
                }
                remaining[i] = count;
            }

            try (DataOutputStream out = new DataOutputStream(
                    new BufferedOutputStream(
                            Files.newOutputStream(destination),
                            budget.outputBufferBytes()))) {
                while (!queue.isEmpty()) {
                    Head head = queue.remove();
                    out.writeInt(head.value());

                    int stream = head.runIndex();
                    if (remaining[stream] > 0) {
                        queue.add(new Head(
                                readers.get(stream).readInt(),
                                stream));
                        remaining[stream]--;
                    }
                }
            }
        } finally {
            for (DataInputStream in : readers) {
                in.close();
            }
        }
    }

    public static Stats externalSort(
            Path input, Path output, Budget budget)
            throws IOException {
        if (input.toAbsolutePath().normalize().equals(
                output.toAbsolutePath().normalize())) {
            throw new IllegalArgumentException(
                    "input and output must differ");
        }
        long fileBytes = Files.size(input);
        if (fileBytes % Integer.BYTES != 0) {
            throw new IllegalArgumentException(
                    "input size not divisible by four");
        }

        int capacity = budget.runCapacity();
        int fanIn = budget.mergeFanIn();
        long records = fileBytes / Integer.BYTES;
        Path scratch = Files.createTempDirectory(
                "external-merge-runs-");
        List<Path> created = new ArrayList<>();

        try {
            List<Path> runs = new ArrayList<>();
            try (DataInputStream in = new DataInputStream(
                    new BufferedInputStream(
                            Files.newInputStream(input),
                            budget.inputBufferBytes()))) {
                int[] chunk = new int[capacity];
                long unread = records;

                while (unread > 0L) {
                    int used = (int) Math.min(
                            unread, (long) capacity);
                    for (int i = 0; i < used; i++) {
                        chunk[i] = in.readInt();
                    }
                    Arrays.sort(chunk, 0, used);

                    Path run = Files.createTempFile(
                            scratch, "run-", ".bin");
                    created.add(run);
                    try (DataOutputStream out = new DataOutputStream(
                            new BufferedOutputStream(
                                    Files.newOutputStream(run),
                                    budget.outputBufferBytes()))) {
                        for (int i = 0; i < used; i++) {
                            out.writeInt(chunk[i]);
                        }
                    }
                    runs.add(run);
                    unread -= used;
                }
            }

            int initialRuns = runs.size();
            int passes = 0;
            while (runs.size() > 1) {
                List<Path> next = new ArrayList<>();
                for (int start = 0; start < runs.size();
                        start += fanIn) {
                    int end = Math.min(
                            start + fanIn, runs.size());
                    List<Path> group = runs.subList(start, end);

                    if (group.size() == 1) {
                        next.add(group.get(0));
                        continue;
                    }

                    Path merged = Files.createTempFile(
                            scratch, "merge-", ".bin");
                    created.add(merged);
                    mergeSorted(group, merged, budget);
                    next.add(merged);
                }
                runs = next;
                passes++;
            }

            if (runs.isEmpty()) {
                try (OutputStream unused =
                        Files.newOutputStream(output)) {
                    // Empty file is the sorted result.
                }
            } else {
                Files.move(runs.get(0), output,
                        StandardCopyOption.REPLACE_EXISTING);
            }

            return new Stats(
                    records, capacity, fanIn,
                    initialRuns, passes);
        } finally {
            for (Path file : created) {
                Files.deleteIfExists(file);
            }
            Files.deleteIfExists(scratch);
        }
    }

    private static Audit audit(
            Path file, int expectedCount, int bufferSize)
            throws IOException {
        if (Files.size(file)
                != (long) expectedCount * Integer.BYTES) {
            throw new AssertionError(
                    "output record count mismatch");
        }

        int[] expected = new int[DOMAIN];
        for (int i = 0; i < expectedCount; i++) {
            expected[generatedValue(i) + OFFSET]++;
        }

        int[] actual = new int[DOMAIN];
        int prev = Integer.MIN_VALUE;
        int min = Integer.MAX_VALUE;
        int max = Integer.MIN_VALUE;
        long checksum = 0L;
        boolean sorted = true;

        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(
                        Files.newInputStream(file),
                        bufferSize))) {
            for (int i = 0; i < expectedCount; i++) {
                int x = in.readInt();
                if (x < prev) {
                    sorted = false;
                }
                prev = x;
                min = Math.min(min, x);
                max = Math.max(max, x);
                checksum += x;

                int bucket = x + OFFSET;
                if (bucket < 0 || bucket >= DOMAIN) {
                    throw new AssertionError(
                            "unexpected output value");
                }
                actual[bucket]++;
            }
        }

        boolean same = Arrays.equals(expected, actual);
        if (!sorted || !same) {
            throw new AssertionError(
                    "external sort validation failed");
        }
        return new Audit(
                expectedCount, min, max, checksum,
                sorted, same);
    }

    public static void main(String[] args)
            throws IOException {
        Budget budget = new Budget(
                2L * 1024L * 1024L,
                512L * 1024L,
                256L * 1024L,
                64 * 1024,
                64 * 1024,
                128,
                3);

        System.out.println(
                "run capacity = " + budget.runCapacity());
        System.out.println(
                "merge fan-in = " + budget.mergeFanIn());

        Path work = Files.createTempDirectory(
                "external-sort-lesson-");
        Path input = work.resolve("input.bin");
        Path sorted = work.resolve("sorted.bin");
        Path emptyInput = work.resolve("empty-input.bin");
        Path emptyOutput = work.resolve("empty-output.bin");
        Path invalidInput = work.resolve("invalid-input.bin");

        try {
            int count = 700000;
            createInput(
                    input, count, budget.outputBufferBytes());
            Stats stats = externalSort(input, sorted, budget);
            Audit proof = audit(
                    sorted, count, budget.inputBufferBytes());

            System.out.println(
                    "input bytes = " + Files.size(input));
            System.out.println(
                    "initial runs = " + stats.initialRuns());
            System.out.println(
                    "merge passes = " + stats.mergePasses());
            System.out.println(
                    "sorted records = " + proof.count());
            System.out.println(
                    "minimum = " + proof.minimum());
            System.out.println(
                    "maximum = " + proof.maximum());
            System.out.println(
                    "checksum = " + proof.checksum());
            System.out.println(
                    "sorted nondecreasing = " + proof.sorted());
            System.out.println(
                    "multiset preserved = "
                    + proof.sameMultiset());

            Files.write(emptyInput, new byte[0]);
            Stats empty = externalSort(
                    emptyInput, emptyOutput, budget);
            System.out.println(
                    "empty: runs=" + empty.initialRuns()
                    + ", passes=" + empty.mergePasses()
                    + ", bytes=" + Files.size(emptyOutput));

            Files.write(invalidInput, new byte[] {1, 2, 3});
            try {
                externalSort(
                        invalidInput,
                        work.resolve("bad-output.bin"),
                        budget);
            } catch (IllegalArgumentException error) {
                System.out.println(
                        "invalid input: " + error.getMessage());
            }

            try {
                new Budget(
                        2048L, 2048L, 0L,
                        16, 16, 0, 3).runCapacity();
            } catch (IllegalArgumentException error) {
                System.out.println(
                        "invalid budget: " + error.getMessage());
            }
            System.out.println("all checks passed = true");
        } finally {
            Files.deleteIfExists(input);
            Files.deleteIfExists(sorted);
            Files.deleteIfExists(emptyInput);
            Files.deleteIfExists(emptyOutput);
            Files.deleteIfExists(invalidInput);
            Files.deleteIfExists(work);
        }
    }
}
~~~

### Compile and Run

~~~bash
javac BatchSizingExternalSortDemo.java
java BatchSizingExternalSortDemo
~~~

**Expected stdout matching the data and budget:**

~~~text
run capacity = 294912
merge fan-in = 2
input bytes = 2800000
initial runs = 3
merge passes = 2
sorted records = 700000
minimum = -5000
maximum = 5006
checksum = 1897415
sorted nondecreasing = true
multiset preserved = true
empty: runs=0, passes=0, bytes=0
invalid input: input size not divisible by four
invalid budget: not enough memory for one record
all checks passed = true
~~~

**Demonstration limits:** `Budget` reserves space for buffers, data arrays, and partial overhead per the model, but does not measure or enforce total process memory. Java object headers, stream bookkeeping, garbage collection, native memory, and OS cache can raise actual footprint. The program also does not enforce a disk quota or guarantee complete recovery if the process is killed.

## 13. Proof of Correctness for Both Sort Phases

### Run Generation

Each batch reads up to c actual records, sorts them with `Arrays.sort(chunk,0,used)`, and writes exactly `used` elements. Because `unread` decreases by exactly `used`, every input record belongs to exactly one run. Each run is ascending; together the runs contain the exact input multiset.

### K-Way Merge

Invariant: the priority queue holds the **smallest unemitted element** of each non-exhausted run. Because each run is sorted, the overall smallest unemitted element across all remaining data sits among these heads.

Removing the queue's minimum head yields the next output element. After emitting the head of run i, reading the next element from that same run i restores the invariant. Hence the output is nondecreasing, with no dropped or duplicated elements.

Each merge pass merges groups of runs by this rule, while singleton groups carry over unchanged. This preserves the multiset. When one run remains, it is sorted and contains the entire input, so it is the exact answer.

### Equal Values

For plain integers, equal values have no separate payload to distinguish them. If real data consists of `(key,record)` and requires a stable sort, one must preserve relative order for equal-key records, e.g., storing original ordinals and breaking ties by ordinal. Do not infer stability from this `int` sorting demo.

## 14. Verifying Output with an Independent Oracle

Knowing a file is sorted **does not prove** all data was preserved: a file missing some elements can still be ascending. Knowing only a checksum is also insufficient because two different multisets can share the same sum.

The demo verifies:

1. **Count:** output byte size equals `700000*4`.
2. **Sortedness:** each read value is no smaller than the previous value.
3. **Range:** every output value lies in `[−5000,5006]`.
4. **Exact multiset:** builds expected frequency counts from the input formula and compares against output frequencies.
5. **Checksum/min/max:** additionally printed to detect discrepancies during debugging.

The frequency table has 10,007 `int` entries, about 40 KiB of payload, belonging to the **post-sort verification stage**, not payload retained by external sort during run creation.

On production datasets with unbounded keys and huge N, a small frequency array is not always feasible. In such cases, test small inputs with a structurally independent oracle, multi-level integrity checks, or stronger data verification mechanisms.

### Do Not Substitute Examples for Proofs

The 700,000-int test is a large case containing duplicates. General correctness still rests on run and merge invariants. One correct output does not prove the absence of bugs on empty inputs, truncated bytes, insufficient memory, or larger run counts.

## 15. Too Small, Too Large, and the Balance Point

### Small Batches

Create many run files, increasing metadata cost, open/close operations, merge passes, request overhead, and fixed per-batch overhead. With k=2, increasing runs from 3 to 700 raises pass count from 2 to roughly 10.

### Large Batches

Reduce runs and passes, yet increase peak heap, GC activity, temporary data retention, and latency to finish a batch. Exceeding limits can cause throughput to **collapse** due to paging/GC or task failures.

### How to Benchmark

Test various batch capacities within allowed RAM while keeping input, machine, and worker count fixed. Record:

- Throughput in records/sec and bytes/sec.
- Peak heap/RSS and GC pauses.
- Number of runs and merge passes.
- Logical and observed disk read/write bytes, plus I/O wait time.
- Peak open file descriptors and temporary disk usage.
- Latency to first output and overall system throughput.

Never conclude a size is optimal from Big-O or a single measurement. Different machines, storage, and GC configurations can shift the optimal choice.

## 16. With Multiple Concurrent Workers

If p workers process batches concurrently, total memory is no longer a single batch:

~~~text
totalApprox
 = sharedFixed
 + p * (perWorkerBuffers + perWorkerPayload + state)
 + queuedBatchBytes
 + safetyReserve
~~~

For example, 8 workers each using 80 MiB already require about 640 MiB **for the workers alone**, before adding queues, runtime, and reserve. In a 512 MiB container, the plan is invalid even if a single worker runs fine alone.

### File Cap Under Parallel Merges

One k-way merge needs `k+1` open files. Running p concurrent merges can need `p*(k+1)` descriptors, excluding other resources. Do not treat the open-file limit of **one** merge as the limit for the **entire** system.

### Bounded Queues

Bound backlogs by bytes or batch count, pausing producers when consumers fall behind. Tuning batch size while leaving queues unbounded still leads to OOM from backlog buildup.

## 17. Variable-Length Records, Streaming, and Adaptive Tuning

For CSV/JSON/logs, size batches by **actual retained bytes** or verified estimates rather than line counts alone.

~~~text
targetBatchBytes
  = memoryBudget - safety - fixed - allBuffers

if estimatedRecordBytes > targetBatchBytes:
    spill / stream / reject

else:
    accumulate while estimatedTotal <= targetBatchBytes
    process batch
    release batch
~~~

When parsing allocates objects with heavy overhead, on-disk bytes are only **part** of the cost. Averaging the first few lines does not upper-bound all lines. Soft byte limits, size histograms, and an explicit overflow path can be used.

### Adaptive Adjustment

Monitor peak memory, GC pressure, and I/O speed. When nearing limits, shrink batch size or concurrency; if batches are too small with high overhead and stable headroom, grow batches in small steps. Use **min/max bounds and hysteresis** to avoid constant oscillation.

### Single Oversized Record

If a single record exceeds the payload budget, stream it incrementally if semantics permit, externalize large payloads, or fail with a clear error. Never truncate data just to "fit in RAM" when exact output is required.

## 18. Applications in Other Workloads

### ETL

CSV/JSON rows are read, normalized, and bulk-inserted. Account for parse overhead, query parameter limits, and transaction size in addition to memory. Too large a DB batch lengthens lock/rollback times; too small increases commit overhead.

### Hash Aggregation

A hash table stores **distinct groups**, not just one input batch. Under skewed keys, a single partition can exceed RAM; use spilling/partitioning and skew handling. Sizing batches purely by input bytes is insufficient for hash tables.

### Hash Join and Sort-Merge Join

Hash join retains the build-side hash table or its partitions. Sort-merge join uses runs, buffers, and a merge pipeline. Do not apply the same formula to both operators when their state costs differ.

### Machine Learning

One batch can allocate activation tensors, gradients, and workspace several times the input size. Memory bounds depend on sequence length, model, dtype, and framework. Batch size cannot be chosen solely from sample count or file size.

### Streaming Logs

Flush batches on hitting **thresholds for byte count, record count, or max elapsed time**, avoiding indefinite waits during low-traffic hours. With offsets and exactly-once semantics, handle ordering, retries, and checkpointing properly.

## 19. Common Mistakes and Edge Cases

| Mistake | Problem | Remedy |
| --- | --- | --- |
| Fixed record count for every dataset | Ignores sizes | Use a byte budget |
| Using character length as UTF-8 bytes | Wrong for Unicode | Count encoded bytes |
| Counting only payload without headers/objects | Underestimates RAM | Measure footprint, add reserve |
| Setting Mwork to entire machine RAM | Ignores JVM/OS/other tasks | Carve out a working budget |
| Omitting in/out buffers | Exceeds memory limit | Subtract buffers first |
| Ignoring multiple run readers | Merge OOM | Bound fan-in by RAM |
| Forgetting open-file limits | Too many open files | Cap k+1 and concurrency |
| Expecting k=1 to reduce runs | Zero progress | Enforce k≥2 |
| Creating too many tiny runs | Excessive multi-pass I/O | Increase batch size if feasible |
| Multiplying batches in queues | Higher memory peak | Apply backpressure |
| Sizing from average record size | Outliers cause OOM | Use upper bounds / overflow path |
| Ignoring oversized single records | Crash or hang | Spill/stream/reject |
| Padding incomplete final batch | Wrong record count | Write exact used count |
| Ignoring empty input | Index error | Produce empty output |
| Checking only checksum | Misses subtle errors | Check count, sortedness, multiset |
| Merging unsorted runs | Corrupted output | Preserve run invariant |
| Using `int` for large byte totals | Integer overflow | Use `long` |
| Confusing MiB with MB | Wrong budget | State units explicitly |
| Applying single-worker k globally | Exceeds global file cap | Budget globally |
| Failing to provision temp disk space | Disk full | Maintain disk-space budget |
| Leaking temp files on errors | Storage leak | Cleanup/recovery |
| Calling working budget a hard heap limit | False claim | Measure real RSS/heap |
| Increasing batch without measuring GC | Can degrade speed | Benchmark |
| Claiming "optimal" after one run | Unproven | Report test conditions |

### Edge Cases to Test

- N=0: 0 runs, 0 passes, empty output.
- N equal to capacity: one run, no merge.
- N=capacity+1: must produce two runs.
- N=2·capacity+1: three runs; with k=2 requires two passes.
- Input bytes not divisible by 4: malformed binary file.
- Negative values, duplicates, and numeric type boundaries.
- Budget too small for one record, or insufficient to open two inputs and one output.
- More runs than open-file capacity; must never open all at once.
- Temp file counts and disk space must be managed even on exceptions.

### Temporary Files and System Failures

`finally` cleans up files if the Java thread executes `finally`, but does not cover power loss or hard process kills. In production, use managed scratch directories, job-ID-based garbage collection, temporary outputs, and safe publish procedures once results are complete.

## 20. Exercises and Final Checklist

### Exercises

1. Distinguish in-memory sort from external merge sort.
2. Define N, M, and B in the external-memory model.
3. Convert 2 MiB to bytes.
4. Distinguish MB from MiB.
5. List all components S, F, I, O, P, H.
6. Explain why Mwork does not equal total machine RAM.
7. Given Mwork=2MiB, S=512KiB, F=256KiB, I=O=64KiB, compute payload bytes.
8. Divide payload by 4 to find int capacity.
9. Compute the file size of 700,000 ints.
10. Split into three runs and state the length of the final run.
11. Explain why the final batch must not be padded with extra numbers.
12. Compare 1,000 ints/batch vs. 294,912 ints/batch in run count.
13. Give a counterexample to sizing batches by average line count.
14. Count bytes of a UTF-8 string containing multibyte characters.
15. Explain why heap objects exceed serialized bytes.
16. Design a batch builder bounded by bytes instead of count.
17. Name three ways to handle an oversized record.
18. Prove the sortedness invariant of each run.
19. Prove that merge choosing the smallest head is always correct.
20. Prove that merge preserves the multiset.
21. Compute fan-in from Mwork, S, F, O, I, and H.
22. Explain the D-file limit.
23. Why does D=3 yield k=2?
24. Trace two merge passes when R=3.
25. Compute read/write bytes for run generation.
26. Compute pass-1 I/O merging only 589,824 ints.
27. Compute total logical I/O of 15,918,592 bytes.
28. What changes if 4 files may be opened?
29. Why does k=1 fail to reduce run count?
30. Write pseudocode for k-way merge with a PriorityQueue.
31. Prove the priority queue does not hold the entire dataset.
32. Create and read a binary int file in Java.
33. Verify a file's byte count is divisible by 4.
34. Verify output record count after sorting.
35. Verify output is nondecreasing.
36. Prove a checksum alone cannot verify multiset preservation.
37. Design a frequency-array oracle for a narrow domain.
38. Test the N=capacity+1 case.
39. Test empty input and an invalid 3-byte input.
40. Construct a budget yielding capacity<1 and verify the exception.
41. Explain temp file cleanup in `finally`.
42. State cleanup limitations when a process is killed.
43. Estimate peak memory with 8 workers.
44. Design a bounded queue with backpressure.
45. Compare throughput and latency for large vs. small batches.
46. Propose a benchmark measuring peak RSS, heap, and GC.
47. Choose batches for JSON ETL with variable-length records.
48. Choose batches for hash aggregation with many groups.
49. Explain why ML batches also incur activation memory.
50. Design byte/count/time flushing for streams.
51. Identify when spill-to-disk is required.
52. State the risk of running out of temp disk space for intermediate runs.
53. Distinguish logical I/O from physical I/O counts.
54. Plan coordinated tuning of batch size and concurrency.
55. Explain why no single capacity is optimal for every dataset.
56. Write a pre-deployment checklist for memory, headroom, and file caps.

### Checklist

- Have bytes, KiB, MiB, and record counts been made consistent?
- Is Mwork an **algorithm budget**, not confused with the entire heap?
- Have safety, fixed state, input/output buffers, and workspace been subtracted?
- Is record size an upper bound or merely an average?
- Are oversized records and backpressure handled?
- Are all concurrent batches and queues summed?
- Does the final run write the exact actual record count?
- Is merge fan-in bounded by both RAM and file descriptors?
- Is `k≥2` enforced whenever multiple runs must be merged?
- Have input format, sortedness, count, and multiset been checked?
- Have peak memory, I/O, throughput, and GC times been measured?
- Are temp disk space, cleanup, and failure recovery provisioned?

**Conclusion:** Batch size is the outcome of **byte budgeting** and **cost trade-offs**. For fixed-size records:

~~~text
runCapacity
  = floor((Mwork-S-F-I-O)/bytesPerRecord)

mergeFanIn
  = min(
      floor((Mwork-S-F-O)/(inputBuffer+perRunState)),
      maxMergeOpenFiles-1,
      numberOfRuns
    )
~~~

Larger batches can reduce runs and passes at the cost of higher peak memory and latency; smaller batches keep RAM tightly controlled at the expense of higher I/O and overhead. For variable-length records, auxiliary structures, and concurrent workers, always use a byte budget, measure in practice, and apply backpressure or spilling. **Never mistake a planning formula for a hard RAM limit**, and never trade data correctness just to squeeze a batch into memory.
