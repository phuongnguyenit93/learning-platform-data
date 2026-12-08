# Generating Initial Sorted Runs

**Initial sorted run generation** is the first stage of **external merge sort**. When a dataset is larger than RAM, we cannot load the entire dataset and call a single sort function. Instead, the algorithm reads data **sequentially from disk**, produces multiple **ascending sorted runs**, writes each run to a temporary file, and in subsequent passes **merges the runs** into a globally ordered sequence.

This lesson belongs to the **External Memory** group of Computer Science Algorithms, focusing specifically on how to **generate initial sorted runs**. The two primary methods are **fixed-size chunk sorting (fixed-size run generation)** and **replacement selection (heap-based selection that temporarily freezes elements no longer belonging to the current run)**. We will analyze memory, disk read/write counts (I/O), stability with duplicate keys, the active/frozen heap model, the distinction between longer runs and fewer runs, how runs merge across passes, a Java 17+ program writing real files, an independent oracle test suite, common pitfalls, and solved exercises.

## 1. Why Must Sorted Runs Be Generated?

Suppose a system has N records on SSD/HDD, while RAM holds at most M records simultaneously, with `N≫M`. If an algorithm tries to call `Collections.sort` after reading all N records into an `ArrayList`, memory may overflow limits, triggering severe swapping or `OutOfMemoryError`.

A standard external merge sort pipeline consists of:

1. **Run generation:** read input sequentially, sort RAM-sized groups of records, and write one or more **sorted runs** to disk.
2. **Merge passes:** merge multiple ordered runs by holding one head element/buffer per run in RAM and writing a larger run.
3. **Final output:** when one run remains, it is the globally sorted sequence.

This lesson emphasizes **step 1**, while also implementing a small **k-way merge** to verify that the initial runs produce the exact final output.

### What Exactly Is a Run?

A **run** is a **sequence of records in nondecreasing order by sort key**. For example:

`[1, 3, 3, 8]` is an ascending run; `[1, 8, 3]` is **not** an ascending run.

Two separate runs do not need globally disjoint key boundaries. For example:

- Run 1: `[2, 5, 9]`.
- Run 2: `[1, 3, 7]`.

Both are valid sorted runs, even though 1 in Run 2 is smaller than 9 in Run 1. **Never merely concatenate runs** to produce output: you must **merge** them by key order.

### A Run Is Not an I/O Block

A **run** is a sorted sequence of records that can span millions of elements across many physical blocks.

An **I/O block/page** is the unit of data exchange between RAM and storage (typically a byte region or fixed record count).

A 1,000,000-record run can span thousands of I/O blocks; "sorted into one run" **does not mean the entire run fits in RAM**.

## 2. Notation and Cost Model

Let:

- `N`: total number of input records.
- `M`: number of records holdable in the run generator's working memory; `M≥1`.
- `b`: number of records fitting in one **I/O block** (to avoid confusion with M); fixed record size is assumed in the theoretical model.
- `R`: number of initial sorted runs produced.
- `f`: number of input runs mergeable simultaneously in a merge pass (fan-in).
- `K`: sort key; records may also carry payload and original arrival position.

In the I/O model, reading all N records once costs roughly `N/b` block reads, and writing N records out to runs costs roughly `N/b` block writes:

\[
\text{I/O run generation}\approx 2N/b.
\]

This is the **ideal block cost**, excluding metadata, seeks, filesystem effects, compression, write-ahead logs, OS buffers, or synchronization costs. CPU sorting and I/O are **two quantities that must be kept distinct**.

### Why Prefer Sequential Access?

Storage devices generally achieve high throughput when reading/writing contiguous ranges. Generating runs by reading one input stream and writing sequential files avoids many random seeks across distant disk locations. On HDDs, seeks are major bottlenecks; SSDs also have distinct I/O costs and throughput characteristics.

Run generation is not merely a key-comparison problem; it is also a problem of **data streaming, RAM bounds, and I/O passes**.

## 3. Method 1 — Fixed-Size Chunk Sorting

**Fixed-size run generation** works as follows:

1. Allocate a buffer holding at most M records.
2. Read up to M records sequentially from the source file.
3. Sort the records in RAM by key.
4. Write the sorted group sequentially to **one run file**.
5. Clear/overwrite the buffer and process the next group.
6. If fewer than M records remain at EOF, sort and write the final run.

Pseudocode:

~~~text
FIXED_RUNS(input, M):
    require M >= 1
    runs = []
    repeat:
        buffer = READ_AT_MOST_M_RECORDS(input)
        if buffer is empty: break
        SORT(buffer, by key and stable tie-breaker)
        file = NEW_RUN_FILE()
        WRITE_ALL(buffer, file)
        CLOSE(file)
        runs.add(file)
    return runs
~~~

### Invariants

Each run is formed by sorting **all records of one batch** before writing, so it is in nondecreasing order. Successive batches are **disjoint** and cover the entire input. Hence:

- Every input record appears in **exactly one run**.
- Within each run, keys are nondecreasing.
- Total records across all runs equal N.

### Predictable Run Count

For N>0:

\[
R_{\text{fixed}}=\left\lceil\frac{N}{M}\right\rceil.
\]

For N=0, `R=0`. The final run may hold fewer than M records; do not read past EOF or emit an unnecessary empty run.

### Cost

A batch of M records is comparison-sorted in O(M log M). Across the entire dataset:

\[
T_{\text{CPU}}=O(N\log M)
\]

for sorting, aside from parsing and file writing. Data retained in RAM is roughly O(M) records, excluding auxiliary buffers and runtime metadata. Ideal I/O is **read N, write N**: roughly `2N/b` block transfers.

**Pros:** simple, easy to test, exact predictable run count, works uniformly across any input order.

**Cons:** even on already-ascending input, it creates \(\lceil N/M\rceil\) runs even though the entire input already forms one large run.

## 4. Fixed-Size Example with N=11, M=4

Source key stream in arrival order:

`[8,1,6,6,2,7,3,9,0,5,4]`.

We number each record with an **ordinal** starting at 0. Use `key#ordinal` notation to distinguish equal-key records, e.g., `6#2` and `6#3`.

Three input batches:

- Batch 1: `8#0,1#1,6#2,6#3`.
- Batch 2: `2#4,7#5,3#6,9#7`.
- Batch 3: `0#8,5#9,4#10`.

After sorting each batch separately, the three initial runs are:

~~~text
run1=[1#1, 6#2, 6#3, 8#0]
run2=[2#4, 3#6, 7#5, 9#7]
run3=[0#8, 4#10, 5#9]
~~~

The number of runs is \(\lceil 11/4\rceil=3\). Clearly, **concatenating these three runs does not produce a sorted sequence**, because key 2 in `run2` is smaller than 8 at the end of `run1`.

### Stability with Duplicate Keys

Given two records with the same key, a stable sort must preserve their **arrival order**. In the example, the two key-6 records appear with ordinals 2 then 3, so the final output must place `6#2` before `6#3`.

A clean way to guarantee stability—even across multiple merge passes—is the composite sort key:

\[
(\text{key},\ \text{originalOrdinal})
\]

ordered lexicographically. `ordinal` is the **global** arrival order, not a local index inside each run. This establishes an unambiguous total order for every record, even when equal keys land in **different runs**.

If records carry payloads, use `key+ordinal` only to determine order while still reading and writing the **full payload**; never drop fields during sorting.

## 5. Method 2 — Replacement Selection

**Replacement selection** aims to produce runs **longer than M** even though the heap holds at most M records at any instant.

Idea: instead of collecting a batch of M and closing the run, we:

1. Initially load up to M records into an **active min-heap** ordered by `(key,ordinal)`.
2. Extract the smallest record from `active` and immediately write it to the current run.
3. Read **one new record** from the input to replace the vacated slot.
4. If `new.key≥lastEmittedKey`, the new record can still join the current run: insert it into the **active heap**.
5. If `new.key<lastEmittedKey`, the new record **cannot** continue the nondecreasing run: insert it into the **frozen heap** reserved for the next run.
6. When `active` becomes empty, **close the current run**. Promote `frozen` to `active`, clear `frozen`, and start a new run.
7. Repeat until input is exhausted and both heaps are empty.

Some textbooks implement this with one heap and a "frozen" flag; using **two heaps (`active` and `frozen`)** makes the invariants clearer. Crucially, **the combined count across both heaps never exceeds M**. You must not allocate M slots for each heap independently, which would double the logical budget.

### Why Must Records Be Frozen?

Suppose key 8 was already written to the current run. If a newly read record has key 5 and were written immediately, the run would contain `…8,5…`, **breaking nondecreasing order**. Key 5 cannot join this run because 8 is already written to the file and cannot be "taken back" to reorder. Record 5 must wait for the next run.

**Never discard record 5**, nor mutate already-written output to salvage a run without a far more complex algorithm.

### Pseudocode

~~~text
REPLACEMENT_SELECTION(input, M):
    require M >= 1
    active  = min_heap(key, originalOrdinal)
    frozen  = min_heap(key, originalOrdinal)
    fill active with at most M input records

    while active not empty:
        open a new run file
        lastKey = -infinity

        while active not empty:
            x = active.popMin()
            assert x.key >= lastKey
            WRITE(x)
            lastKey = x.key

            if another input record y exists:
                if y.key >= lastKey:
                    active.push(y)
                else:
                    frozen.push(y)

        close current run
        active = frozen
        frozen = new empty min_heap

    return run files
~~~

**Constraint:** each record written reads at most one new record. Thus `active.size + frozen.size ≤ M` always holds. When `active` empties, `frozen` may hold keys smaller than the previous run's keys, which is valid because **they belong to a new run**.

## 6. Proof That Replacement Selection Produces Valid Sorted Runs

### Invariant 1: Current Run Is Always Nondecreasing

Initially `active` is a min-heap of at most M records. When popping x, since x is the minimum of `active`, all remaining `active` records have keys ≥ `x.key`.

When reading a new record y:

- If `y.key≥x.key`, y enters `active`, remaining valid against the emitted threshold.
- If `y.key<x.key`, y enters `frozen` and cannot be emitted in the current run.

Therefore the active record emitted on the next step cannot have a smaller key than the record just written. By induction on pops: **every run is nondecreasing in key**.

### Invariant 2: All Records Are Preserved

Every input record is read **once** and placed into either `active` or `frozen`. Every record is popped from `active` **once**, written once, and removed from the heap. Swapping `frozen` to `active` creates no copies. When input ends and both heaps are empty, **every record has been emitted exactly once**.

### Invariant 3: Data Memory Never Exceeds Budget

Initially at most M records are held. Each iteration pops one record, reducing total heap size by 1; then reads and inserts at most one record, increasing it by at most 1. Swapping `active`/`frozen` between runs only swaps references. Hence:

\[
|active|+|frozen|\le M.
\]

Beyond M records in the heaps, we still need read/write buffers, heap objects, parsers, run paths, etc. In real implementations, **physical RAM must budget for overhead**, not merely count ideal M records.

### Stability with Duplicate Keys

Each heap orders by `(key,ordinal)`. A newly read record whose key **equals** `lastKey` is allowed into `active`. Because `ordinal` strictly increases as input is read, two equal-key records emit in ordinal order within a run, and the final merge uses the same comparator. Thus **global stability** is preserved.

Comparing only `key` with arbitrary tie-breaking yields valid key order, yet can be **unstable** with respect to payloads sharing a key.

## 7. Replacement Selection Example on the Same Data

Input:

`[8,1,6,6,2,7,3,9,0,5,4]`, `M=4`.

Initial `active` contains: `8#0,1#1,6#2,6#3`.

Trace of the first run:

| Emission # | Emitted record | Newly read record | Insertion target |
| ---: | --- | --- | --- |
| 1 | 1#1 | 2#4 | active since 2≥1 |
| 2 | 2#4 | 7#5 | active since 7≥2 |
| 3 | 6#2 | 3#6 | frozen since 3<6 |
| 4 | 6#3 | 9#7 | active since 9≥6 |
| 5 | 7#5 | 0#8 | frozen since 0<7 |
| 6 | 8#0 | 5#9 | frozen since 5<8 |
| 7 | 9#7 | 4#10 | frozen since 4<9 |

After step 7, `active` is empty, while `frozen` holds `0#8,3#6,4#10,5#9`. Close run 1 and start run 2 from `frozen`.

The two resulting runs:

~~~text
run1=[1#1, 2#4, 6#2, 6#3, 7#5, 8#0, 9#7]
run2=[0#8, 3#6, 4#10, 5#9]
~~~

Comparison:

- **Fixed-size:** 3 runs of lengths `[4,4,3]`.
- **Replacement selection:** 2 runs of lengths `[7,4]`.

A 7-record run was produced even though the heap held at most **4 records at a time**. This is the core strength of replacement selection.

### Why Can Run 2 Start with 0?

In run 1 we wrote 9, yet **run 2 is a separate file**, which does not require run 2's starting key to exceed run 1's ending key. Runs will be merged later. Requiring `min(run2)≥max(run1)` would make sorting real inputs impossible with bounded RAM.

## 8. Run Length: Benefits and Limits

### Ascending Input

With M=4 and:

`[0,1,2,3,4,5,6,7,8,9,10]`,

fixed-size produces 3 runs. Replacement selection continually admits every new element with `key≥lastKey`, creating **only 1 run of length 11**, despite M=4.

### Descending Input

With:

`[10,9,8,7,6,5,4,3,2,1,0]`,

every newly read element is smaller than the last emitted key. Replacement selection freezes them all, still requiring **3 runs** of lengths `[4,4,3]` in this example. Do not expect replacement selection to always yield large improvements.

### All Equal Keys

With 7 records of `key=2` and M=3, fixed-size creates \(\lceil7/3\rceil=3\) runs. Replacement selection never freezes new records because equality `key == lastKey` remains eligible, producing **a single run**.

### Random Inputs

Assuming **independent keys, reasonably uniform distribution, and random order**, the average run length of replacement selection is typically **approximately 2M** in an ideal model. This is a **distribution-dependent statistical observation**, not a worst-case guarantee or an exact formula for every input.

In particular:

- Already-ascending input: a single run can reach length N.
- Descending input: lengths are typically near M per run except the last.
- Distributions with many duplicates, temporal correlations, near-sortedness, or reverse trends can diverge from 2M.

**Never state "replacement selection always produces runs of length 2M."**

## 9. CPU and I/O of Replacement Selection

Each record enters a heap once and leaves `active` once. With total records in `active`/`frozen` ≤M, heap operations cost O(log M). Total CPU cost is roughly:

\[
O(N\log M).
\]

Logical memory for retained data is O(M). For I/O, the algorithm still **reads all N records once and writes all N records once**:

\[
\text{I/O run generation}\approx2N/b.
\]

The primary improvement is **not reducing records written during run generation**, but usually **reducing the run count R**, thereby reducing subsequent merge passes.

In the Java demonstration, each run is written to a UTF-8 file without loading the whole input. Heaps hold small record objects. `BufferedReader` and `BufferedWriter` buffers also occupy real memory; `M` is only the logical record cap in the heaps.

## 10. Stable Run Generation and File Format

A record may have the form:

`(key, ordinal, payload)`.

In the sample code, to focus on the algorithm, we use:

`(int key, long ordinal)`.

The source file contains **one integer key per line**. Reading line i, the run generator attaches `ordinal=i`. Run files contain:

~~~text
key<TAB>ordinal
~~~

In actual files, `<TAB>` is a literal tab character. For example, two lines:

~~~text
6	2
6	3
~~~

Storing the ordinal lets us prove and verify stability. When implementing records with payloads, persist the full payload alongside key and ordinal using an appropriate **escaping or length-prefix** encoding. If payloads can contain tabs or newlines, never naively call `split("\t")` without an escaping convention.

### Stable Comparator

Compare `key` first; on ties, compare `ordinal` ascending.

This establishes a **total order** over all records because ordinals never collide. In Java:

`Comparator.comparingInt(Row::key).thenComparingLong(Row::ordinal)`.

Avoid writing `a.key-b.key` in a comparator because subtracting two large `int`s can overflow and corrupt ordering. `Integer.compare` / `Comparator.comparingInt` is safe.

### Do Not Assign Local Ordinals Per Run

If each run resets ordinals from 0, two records in different runs could share the same `(key,ordinal)`. Merge tie-breaking would then depend on file tie-breaking rules, failing to preserve global input-order stability.

## 11. Merging Runs to Verify the Result

Once R sorted runs exist, we can use **k-way merge**:

1. Open up to f input run files.
2. Read the first record of each file and insert into a min-heap ordered by `(key,ordinal)`.
3. Pop the smallest record and write it to the output run file.
4. Read and push the next record only from **the same file** just popped.
5. Repeat until the heap is empty.

Invariant: the smallest unemitted element of each run sits at its file head / in the heap. Because every run is ordered, the minimum across all run heads is the smallest **across all unemitted records**. Thus the output run is also sorted.

### Do Not Load Entire Runs into RAM

Each input file needs only a **read buffer** (plus one candidate record in the heap), and output needs one **write buffer**. With f input streams, heap occupancy during merge is O(f), not O(N).

In the ideal buffer model, if RAM holds M records and each buffer needs b records, we typically choose:

\[
f \le \left\lfloor\frac{M}{b}\right\rfloor-1
\]

to reserve one buffer for output, **excluding overhead and heap records**. In practice, fan-in is also bounded by open file descriptors and available RAM. The Java sample uses `f=2` to demonstrate multi-pass merging; `M=4` in the example represents **logical record capacity**.

### Multiple Merge Passes

If R>f, all runs cannot merge in one shot. Partition the run list into groups of up to f, merge each group into a new run, and repeat. Pass count is roughly:

\[
p=\left\lceil\log_f R\right\rceil
\]

for f≥2 and R>1; cases R=0 or 1 require no full merge pass. I/O across merge passes is typically around:

\[
O\left(\frac{N}{b}\log_f R\right)
\]

block transfers, since ideally each pass reads and writes data proportional to merged runs.

**Detailed statement:** an upper bound of roughly `2(N/b)·ceil(log_f R)` for merge passes if every pass reads and writes all N records; if singleton groups carry forward intact as whole files, actual I/O can be lower. Initial run generation adds roughly `2N/b`.

### Example: M=4, Fan-In=2

- Fixed-size yields R=3, needing **2 merge passes**: first merge `run1` and `run2`, then merge that result with `run3`.
- Replacement selection yields R=2, needing **1 merge pass**.

Both generation strategies must yield the exact same sorted sequence:

~~~text
[0#8, 1#1, 2#4, 3#6, 4#10, 5#9, 6#2, 6#3, 7#5, 8#0, 9#7]
~~~

**Benefit:** replacement selection saves an entire merge pass on this example. On large files, one pass represents reading and writing nearly the entire dataset again, making reduced R practically valuable.

## 12. Relationship to Natural Runs

A **natural run** is a contiguous already-ordered segment within the input itself, e.g.:

`[1,2,5] [0,4,7] [3,9]`.

**Natural merge sort** identifies pre-existing monotonic segments and treats them as runs. This differs from fixed-size run generation, which splits by **record count**, and also differs from replacement selection, which can build long runs via **heap selection** even when the input contains no such contiguous ascending stretch.

On nearly sorted inputs, natural run detection or replacement selection can exploit existing structure better than fixed chunks. Keep the concepts distinct:

- **Natural run:** contiguous ordered segment in the input.
- **Fixed sorted run:** a batch of M records sorted in RAM.
- **Replacement-selected run:** a sequence emitted by the heap, which may combine records that were **non-contiguous in the input**.

A record moving to `frozen` does not imply that an input "natural run" has ended.

## 13. Run File Lifecycle and Management

A real implementation should enforce concrete rules:

- **Unique file identifiers:** avoid accidentally overwriting runs from another job. Temp files live in a job-specific directory.
- **Close writers before merging:** without flushing/closing, trailing records can remain buffered.
- **Store metadata:** path, record count, min/max key, run order, and optionally checksum/version.
- **Cap open files:** f must not exceed file descriptor limits, with each run having a read buffer.
- **Delete at the right time:** delete input runs only after merged output is created and appropriately verified; production systems also need checkpoints and atomic renames.
- **On I/O errors:** never treat a partially written output file as a complete run.
- **Separate temp storage:** verify disk capacity, because external sort may hold input data plus runs and merged runs simultaneously.
- **Duplicate key rules:** if stable sort is required, persist/maintain original ordinals.
- **Record formats:** variable-length strings need byte budgets rather than naive "M objects" caps.

The demo code uses real files in a **dedicated temporary directory** for demonstration only. It verifies contents by re-reading runs in **test** helpers; the run-generation and merge algorithms themselves are always **streaming**. After running, the program deletes the files it created in its temporary directory.

## 14. Java 17+: Fixed Runs, Replacement Runs, and Two-Way Merge

Complete file: **`ExternalRunGenerationDemo.java`**.

Design:

- `Row(key, ordinal)`: preserves source arrival order for stability across equal keys.
- `fixedRuns(input,M,dir)`: sequentially reads an input file, sorts batches of up to M records, and writes one temporary run per batch.
- `replacementRuns(input,M,dir)`: maintains `active`/`frozen` min-heaps whose combined size never exceeds M, closing the run whenever `active` empties.
- `mergeGroup`: min-heap holding one head record per file; writes output sequentially.
- `mergeMultiPass`: merges groups of up to `fanIn`, carries singleton runs forward to the next pass, and deletes input runs once successfully merged.
- `verifyRuns` and `readRowsForTesting`: **for demo/testing only**, checking that every run is ordered, preserves all input ordinals, and neither drops nor duplicates records.
- `randomChecks`: 180 inputs including empty, ascending, descending, all-equal, extreme `int` keys, and random arrays; each input runs through **both strategies** across various M and `fanIn`, checked against an `(key,ordinal)` sort oracle.

### Runnable Java 17+ Source Code

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Random;
import java.util.StringJoiner;

public class ExternalRunGenerationDemo {
    record Row(int key, long ordinal) {}
    record Head(Row row, int source) {}
    record MergeResult(Path file, int passes) {}

    static final Comparator<Row> ORDER =
            Comparator.comparingInt(Row::key)
                      .thenComparingLong(Row::ordinal);

    static Row newInputRow(String line, long ordinal) {
        return new Row(Integer.parseInt(line.trim()), ordinal);
    }

    static void writeRow(BufferedWriter out, Row row)
            throws IOException {
        out.write(Integer.toString(row.key()));
        out.write('\t');
        out.write(Long.toString(row.ordinal()));
        out.newLine();
    }

    static Row readRow(BufferedReader reader)
            throws IOException {
        String line = reader.readLine();
        if (line == null) return null;
        int tab = line.indexOf('\t');
        if (tab < 0)
            throw new IOException("Run record missing tab");
        return new Row(
                Integer.parseInt(line.substring(0, tab)),
                Long.parseLong(line.substring(tab + 1)));
    }

    static Path inputFile(Path dir, int[] keys)
            throws IOException {
        Path file = Files.createTempFile(dir, "input-", ".txt");
        try (BufferedWriter out = Files.newBufferedWriter(
                file, StandardCharsets.UTF_8)) {
            for (int key : keys) {
                out.write(Integer.toString(key));
                out.newLine();
            }
        }
        return file;
    }

    static Path flushFixed(List<Row> buffer, Path dir)
            throws IOException {
        buffer.sort(ORDER);
        Path file = Files.createTempFile(
                dir, "fixed-", ".run");
        try (BufferedWriter out = Files.newBufferedWriter(
                file, StandardCharsets.UTF_8)) {
            for (Row row : buffer) writeRow(out, row);
        }
        return file;
    }

    // Fixed-size chunk sorting: at most memoryLimit records in RAM.
    static List<Path> fixedRuns(Path input,
            int memoryLimit, Path dir) throws IOException {
        if (memoryLimit < 1)
            throw new IllegalArgumentException("M must be >=1");
        List<Path> runs = new ArrayList<>();
        List<Row> buffer = new ArrayList<>(memoryLimit);
        long ordinal = 0;

        try (BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                buffer.add(newInputRow(line, ordinal++));
                if (buffer.size() == memoryLimit) {
                    runs.add(flushFixed(buffer, dir));
                    buffer.clear();
                }
            }
        }
        if (!buffer.isEmpty()) {
            runs.add(flushFixed(buffer, dir));
        }
        return runs;
    }

    // Replacement selection: active+frozen hold <=M records.
    static List<Path> replacementRuns(Path input,
            int memoryLimit, Path dir) throws IOException {
        if (memoryLimit < 1)
            throw new IllegalArgumentException("M must be >=1");
        List<Path> runs = new ArrayList<>();
        PriorityQueue<Row> active = new PriorityQueue<>(ORDER);
        PriorityQueue<Row> frozen = new PriorityQueue<>(ORDER);
        long ordinal = 0;

        try (BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8)) {
            String line;
            while (active.size() < memoryLimit
                    && (line = reader.readLine()) != null) {
                active.add(newInputRow(line, ordinal++));
            }

            while (!active.isEmpty()) {
                Path file = Files.createTempFile(
                        dir, "replacement-", ".run");
                try (BufferedWriter out = Files.newBufferedWriter(
                        file, StandardCharsets.UTF_8)) {
                    int lastKey = Integer.MIN_VALUE;

                    while (!active.isEmpty()) {
                        Row row = active.remove();
                        if (row.key() < lastKey)
                            throw new AssertionError(
                                    "Run key decreased");
                        writeRow(out, row);
                        lastKey = row.key();

                        String nextLine = reader.readLine();
                        if (nextLine != null) {
                            Row next = newInputRow(
                                    nextLine, ordinal++);
                            if (next.key() >= lastKey)
                                active.add(next);
                            else
                                frozen.add(next);
                        }
                    }
                }
                runs.add(file);
                active = frozen;
                frozen = new PriorityQueue<>(ORDER);
            }
        }
        return runs;
    }

    // Streaming k-way merge: only one candidate per input run.
    static void mergeGroup(List<Path> group, Path output)
            throws IOException {
        BufferedReader[] readers =
                new BufferedReader[group.size()];

        try {
            for (int i = 0; i < group.size(); i++) {
                readers[i] = Files.newBufferedReader(
                        group.get(i), StandardCharsets.UTF_8);
            }

            PriorityQueue<Head> heap =
                    new PriorityQueue<>((x, y) -> {
                        int c = ORDER.compare(x.row(), y.row());
                        return c != 0 ? c
                                : Integer.compare(
                                    x.source(), y.source());
                    });

            for (int i = 0; i < readers.length; i++) {
                Row first = readRow(readers[i]);
                if (first != null)
                    heap.add(new Head(first, i));
            }

            try (BufferedWriter out = Files.newBufferedWriter(
                    output, StandardCharsets.UTF_8)) {
                while (!heap.isEmpty()) {
                    Head current = heap.remove();
                    writeRow(out, current.row());
                    Row next = readRow(readers[current.source()]);
                    if (next != null)
                        heap.add(new Head(
                                next, current.source()));
                }
            }
        } finally {
            for (BufferedReader reader : readers) {
                if (reader != null) reader.close();
            }
        }
    }

    // Merge at most fanIn runs at a time; preserve singleton runs.
    static MergeResult mergeMultiPass(
            List<Path> initial, int fanIn, Path dir)
            throws IOException {
        if (fanIn < 2)
            throw new IllegalArgumentException("fanIn must be >=2");
        if (initial.isEmpty()) {
            return new MergeResult(
                    Files.createTempFile(dir, "empty-", ".run"), 0);
        }

        List<Path> current = new ArrayList<>(initial);
        int passes = 0;
        while (current.size() > 1) {
            List<Path> next = new ArrayList<>();

            for (int start = 0;
                    start < current.size(); start += fanIn) {
                int end = Math.min(
                        current.size(), start + fanIn);
                List<Path> group =
                        current.subList(start, end);

                if (group.size() == 1) {
                    next.add(group.get(0));
                    continue;
                }

                Path output = Files.createTempFile(
                        dir, "merged-", ".run");
                mergeGroup(group, output);
                next.add(output);

                // Delete only successfully merged input runs.
                for (Path source : group)
                    Files.delete(source);
            }

            current = next;
            passes++;
        }
        return new MergeResult(current.get(0), passes);
    }

    // Helpers below may materialize a run ONLY for demo/QA.
    static List<Row> readRowsForTesting(Path file)
            throws IOException {
        List<Row> rows = new ArrayList<>();
        try (BufferedReader reader = Files.newBufferedReader(
                file, StandardCharsets.UTF_8)) {
            Row row;
            while ((row = readRow(reader)) != null)
                rows.add(row);
        }
        return rows;
    }

    static List<Row> expectedSort(int[] keys) {
        List<Row> rows = new ArrayList<>();
        for (int i = 0; i < keys.length; i++)
            rows.add(new Row(keys[i], i));
        rows.sort(ORDER);
        return rows;
    }

    // Independent validity check: each ordinal appears once
    // and each initial run is nondecreasing.
    static void verifyRuns(List<Path> runs, int n)
            throws IOException {
        boolean[] seen = new boolean[n];
        int count = 0;
        for (Path path : runs) {
            List<Row> rows = readRowsForTesting(path);
            if (rows.isEmpty())
                throw new AssertionError("Unexpected empty run");
            Row previous = null;

            for (Row row : rows) {
                if (previous != null
                        && ORDER.compare(previous, row) > 0)
                    throw new AssertionError("Unsorted run");
                if (row.ordinal() < 0
                        || row.ordinal() >= n)
                    throw new AssertionError("Bad ordinal");
                int id = (int) row.ordinal();
                if (seen[id])
                    throw new AssertionError("Duplicate record");
                seen[id] = true;
                count++;
                previous = row;
            }
        }

        if (count != n)
            throw new AssertionError("Record loss");
    }

    static String render(List<Row> rows) {
        StringJoiner j = new StringJoiner(", ", "[", "]");
        for (Row row : rows)
            j.add(row.key() + "#" + row.ordinal());
        return j.toString();
    }

    static String describeRuns(List<Path> runs)
            throws IOException {
        StringJoiner j = new StringJoiner(" | ");
        for (int i = 0; i < runs.size(); i++) {
            j.add("run" + (i + 1) + "="
                    + render(readRowsForTesting(runs.get(i))));
        }
        return j.toString();
    }

    static void verifyCase(int[] keys, int memoryLimit,
            int fanIn, Path dir) throws IOException {
        Path input = inputFile(dir, keys);
        List<Row> oracle = expectedSort(keys);

        List<Path> fixed = fixedRuns(input, memoryLimit, dir);
        List<Path> replacement =
                replacementRuns(input, memoryLimit, dir);
        verifyRuns(fixed, keys.length);
        verifyRuns(replacement, keys.length);

        MergeResult mergedFixed =
                mergeMultiPass(fixed, fanIn, dir);
        MergeResult mergedReplacement =
                mergeMultiPass(replacement, fanIn, dir);

        List<Row> one =
                readRowsForTesting(mergedFixed.file());
        List<Row> two =
                readRowsForTesting(mergedReplacement.file());
        if (!one.equals(oracle) || !two.equals(oracle))
            throw new AssertionError("Merged order/stability error");

        Files.delete(input);
        Files.delete(mergedFixed.file());
        Files.delete(mergedReplacement.file());
    }

    static void randomChecks(Path dir) throws IOException {
        Random random = new Random(5152026L);

        for (int trial = 0; trial < 180; trial++) {
            int n = trial % 17 == 0
                    ? 0 : random.nextInt(71);
            int[] keys = new int[n];
            for (int i = 0; i < n; i++) {
                switch (trial % 5) {
                    case 0 -> keys[i] = i - 30;
                    case 1 -> keys[i] = n - i;
                    case 2 -> keys[i] = 7;
                    case 3 -> keys[i] = i % 2 == 0
                            ? Integer.MIN_VALUE
                            : Integer.MAX_VALUE;
                    default -> keys[i] =
                            random.nextInt(51) - 25;
                }
            }

            int capacity = 1 + random.nextInt(12);
            int fanIn = 2 + random.nextInt(3);
            verifyCase(keys, capacity, fanIn, dir);
        }
        System.out.println(
                "randomCheck=PASS (180 inputs x 2)");
    }

    static void cleanupOwnTempDirectory(Path dir)
            throws IOException {
        // This program creates only files directly under dir.
        try (DirectoryStream<Path> entries =
                Files.newDirectoryStream(dir)) {
            for (Path file : entries)
                Files.deleteIfExists(file);
        }
        Files.deleteIfExists(dir);
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory(
                "external-runs-demo-");
        try {
            int[] keys = {8,1,6,6,2,7,3,9,0,5,4};
            int memoryLimit = 4;
            int fanIn = 2;
            Path input = inputFile(dir, keys);

            List<Path> fixed = fixedRuns(
                    input, memoryLimit, dir);
            List<Path> replacement = replacementRuns(
                    input, memoryLimit, dir);

            verifyRuns(fixed, keys.length);
            verifyRuns(replacement, keys.length);

            System.out.println(
                    "input=" + Arrays.toString(keys));
            System.out.println(
                    "capacity=" + memoryLimit
                    + " fanIn=" + fanIn);
            System.out.println("fixed runs=" + fixed.size());
            System.out.println(
                    "fixed details=" + describeRuns(fixed));
            System.out.println(
                    "replacement runs=" + replacement.size());
            System.out.println("replacement details="
                    + describeRuns(replacement));

            MergeResult mergedFixed =
                    mergeMultiPass(fixed, fanIn, dir);
            MergeResult mergedReplacement =
                    mergeMultiPass(replacement, fanIn, dir);
            List<Row> one =
                    readRowsForTesting(mergedFixed.file());
            List<Row> two =
                    readRowsForTesting(mergedReplacement.file());
            List<Row> oracle = expectedSort(keys);
            if (!one.equals(oracle) || !two.equals(oracle))
                throw new AssertionError("Wrong sorted output");

            System.out.println(
                    "fixed merged=" + render(one)
                    + " mergePasses=" + mergedFixed.passes());
            System.out.println(
                    "replacement merged=" + render(two)
                    + " mergePasses="
                    + mergedReplacement.passes());
            System.out.println("mergedEqual="
                    + one.equals(two)
                    + " stable=" + one.equals(oracle));

            int[] ascending = {0,1,2,3,4,5,6,7,8,9,10};
            Path inc = inputFile(dir, ascending);
            System.out.println("ascending runs fixed="
                    + fixedRuns(inc, 4, dir).size()
                    + " replacement="
                    + replacementRuns(inc, 4, dir).size());

            int[] descending = {10,9,8,7,6,5,4,3,2,1,0};
            Path dec = inputFile(dir, descending);
            System.out.println("descending runs fixed="
                    + fixedRuns(dec, 4, dir).size()
                    + " replacement="
                    + replacementRuns(dec, 4, dir).size());

            int[] equalKeys = {2,2,2,2,2,2,2};
            Path eq = inputFile(dir, equalKeys);
            System.out.println("equalKeys runs fixed="
                    + fixedRuns(eq, 3, dir).size()
                    + " replacement="
                    + replacementRuns(eq, 3, dir).size());

            Path blank = inputFile(dir, new int[0]);
            System.out.println("empty runs fixed="
                    + fixedRuns(blank, 4, dir).size()
                    + " replacement="
                    + replacementRuns(blank, 4, dir).size());

            try {
                fixedRuns(input, 0, dir);
                throw new AssertionError(
                        "Expected invalid memory limit");
            } catch (IllegalArgumentException expected) {
                System.out.println("invalidCapacity=rejected");
            }

            randomChecks(dir);
        } finally {
            cleanupOwnTempDirectory(dir);
        }
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 ExternalRunGenerationDemo.java
java ExternalRunGenerationDemo
~~~

### Exact Expected Output

~~~text
input=[8, 1, 6, 6, 2, 7, 3, 9, 0, 5, 4]
capacity=4 fanIn=2
fixed runs=3
fixed details=run1=[1#1, 6#2, 6#3, 8#0] | run2=[2#4, 3#6, 7#5, 9#7] | run3=[0#8, 4#10, 5#9]
replacement runs=2
replacement details=run1=[1#1, 2#4, 6#2, 6#3, 7#5, 8#0, 9#7] | run2=[0#8, 3#6, 4#10, 5#9]
fixed merged=[0#8, 1#1, 2#4, 3#6, 4#10, 5#9, 6#2, 6#3, 7#5, 8#0, 9#7] mergePasses=2
replacement merged=[0#8, 1#1, 2#4, 3#6, 4#10, 5#9, 6#2, 6#3, 7#5, 8#0, 9#7] mergePasses=1
mergedEqual=true stable=true
ascending runs fixed=3 replacement=1
descending runs fixed=3 replacement=3
equalKeys runs fixed=3 replacement=1
empty runs fixed=0 replacement=0
invalidCapacity=rejected
randomCheck=PASS (180 inputs x 2)
~~~

### Explaining Stdout

**fixed runs=3:** 11 input records, M=4, producing three batches of 4, 4, 3; each batch is sorted separately.

**replacement runs=2:** `active`/`frozen` heaps hold at most four records, yet the first run spans seven records. The four frozen records form the second run.

**mergePasses=2 and mergePasses=1:** with `fan-in=2`, three initial runs need two merge passes, whereas two runs need only one pass. Pass counts in the code count rounds reducing the run list down to one.

**mergedEqual=true:** two different run-generation strategies merge to the exact same sequence of records.

**stable=true:** the result matches the `(key,ordinal)` sort oracle; the two key-6 records stay ordered `6#2` before `6#3`.

**ascending:** already-ascending input; replacement selection creates one run of length 11, while fixed still creates three.

**descending:** descending data; replacement cannot keep many new records in `active`, so it still creates three runs.

**equalKeys:** all keys equal; replacement treats keys equal to `lastKey` as eligible and produces a single run.

**empty:** an empty source file is represented by **0 initial runs**, without emitting a dummy run file.

**invalidCapacity:** M=0 is not a valid RAM size; the function rejects it before reading the file.

**randomCheck:** across 180 cases with M from 1 to 12 and fan-in from 2 to 4, both strategies are merged and compared against an independent oracle. A total of 360 merge outputs are verified, covering empty, ascending, descending, duplicate-heavy, `int` extremes, and random inputs. The suite validates every generated run before merging.

**Testing limits:** these tests confirm the code is right on tested inputs; proof for all inputs comes from the sorted-run invariant, record conservation, heap budget, and k-way merge correctness.

## 15. Complexity of the Java Program

| Component | CPU | Main data memory | Ideal I/O |
| --- | --- | --- | --- |
| `fixedRuns` | O(N log M) | O(M) records | Read N, write N |
| `replacementRuns` | O(N log M) | O(M) active+frozen records | Read N, write N |
| `mergeGroup` with f runs | O(N log f) | O(f) run heads + buffers | Read N, write N |
| `mergeMultiPass` with R runs | O(N log f·ceil(log_f R)) basic bound | O(f) run heads + buffers | O((N/b)log_f R) block transfers |
| `verifyRuns` (test helper) | O(N) | O(N) for `seen` array | Read N |
| `expectedSort` (demo oracle) | O(N log N) | O(N) | Not used in external production pipeline |

Only **test/demo** helpers materialize full runs or output lists in memory for comparison; the **fixedRuns → replacementRuns → mergeGroup** path genuinely streams file reads and writes. When deploying on tens of GB in practice, never call `readRowsForTesting` on the entire output; use **streaming verification** or checksums/record counts instead.

## 16. Common Implementation Mistakes

1. Calling sort on all N records even though N exceeds RAM.
2. Forgetting to flush/close the writer before letting merge read the run.
3. Confusing an I/O block with a sorted run.
4. Picking M=0 or setting M larger than the real RAM budget.
5. Failing to sort the final batch when it has fewer than M records.
6. Emitting an empty run file when the source file is empty.
7. Sorting only keys per batch while accidentally detaching payloads from records.
8. Storing local ordinals instead of global ordinals, losing stable order across runs.
9. Writing comparator `a.key-b.key`, causing integer overflow.
10. Merging runs via file concatenation instead of k-way merge.
11. Computing fixed run count as `floor(N/M)` and dropping the last run.
12. Forgetting that replacement selection requires a **min-heap**, not a max-heap.
13. Putting a newly read record with `key < lastKey` into `active`.
14. Discarding frozen records, losing data.
15. Writing frozen records immediately into the current run, breaking nondecreasing order.
16. Allowing both heaps to hold M records simultaneously, doubling the logical budget.
17. Failing to start a new run from `frozen` when `active` empties.
18. Forgetting to clear the old `frozen` heap when promoting `frozen` to `active`, duplicating records.
19. Stopping at input EOF while `active`/`frozen` still hold unemitted records.
20. Assuming replacement selection always generates runs of exact length 2M.
21. Concluding fewer runs automatically lowers CPU time or run-generation I/O; it mainly reduces merge passes.
22. Assuming runs must have disjoint key ranges.
23. Failing to track run file metadata and record counts.
24. Opening all runs simultaneously when R exceeds file descriptors / buffer budgets.
25. Choosing fan-in f exceeding RAM available for input/output buffers.
26. Merging without `(key,ordinal)` when stability is required.
27. Feeding an unsorted run into merge without validation.
28. Testing only ascending inputs without testing descending or duplicate-key inputs.
29. Skipping tests for M=1 and N=0.
30. Skipping tests with extreme `int` values on comparators.
31. Deleting input runs before merged output succeeds.
32. Using fixed temp filenames that collide across concurrent jobs.
33. Forgetting file I/O can fail due to disk full or permissions.
34. Assuming Java `BufferedReader`/`BufferedWriter` consume zero memory.
35. Calling `readAllLines` on huge N files in production.
36. Reporting better run counts on one benchmark and claiming an unproven worst-case bound.
37. Comparing only run counts without checking all N records and exact keys/ordinals.
38. Merging a file onto itself, corrupting source contents.
39. Treating natural runs of sorted inputs as identical to replacement-generated runs.
40. Failing to distinguish O(N log M) CPU cost from actual block I/O counts.

## 17. Practice Exercises with Answers

**Exercise 1.** Why are initial sorted runs needed? **Answer:** dataset N exceeds RAM M; partition and sort within bounded memory, then merge on disk.

**Exercise 2.** What is a valid run? **Answer:** a sequence of records nondecreasing by sort key, potentially spanning many blocks.

**Exercise 3.** Is a run an I/O block? **Answer:** no; a run is a sorted logical unit, whereas a block is a disk read/write unit.

**Exercise 4.** With N=11, M=4, how many fixed-size runs are created? **Answer:** 3.

**Exercise 5.** What are the lengths of the fixed runs in Exercise 4? **Answer:** [4,4,3].

**Exercise 6.** With N=0, M=4, how many fixed runs? **Answer:** 0.

**Exercise 7.** Formula for fixed-size run count when N>0? **Answer:** `ceil(N/M)`.

**Exercise 8.** CPU sorting time for fixed-size? **Answer:** O(N log M).

**Exercise 9.** Ideal run-generation I/O for both methods? **Answer:** read N and write N records, roughly 2N/b block transfers.

**Exercise 10.** Why cannot three runs be concatenated for sorted output? **Answer:** key ordering across different runs is not guaranteed.

**Exercise 11.** What structures does replacement selection use? **Answer:** an `active` min-heap and a `frozen` min-heap.

**Exercise 12.** When `new.key≥lastKey`, where does the new record go? **Answer:** `active`.

**Exercise 13.** When `new.key<lastKey`, where does it go? **Answer:** `frozen`, saved for the next run.

**Exercise 14.** What happens when `active` empties? **Answer:** close the current run, promote `frozen` to `active`, and start a new run if records remain.

**Exercise 15.** Can `active+frozen` record count exceed M? **Answer:** no; each pop reads at most one new record.

**Exercise 16.** Can a replacement run be longer than M? **Answer:** yes, e.g., a 7-record first run with M=4.

**Exercise 17.** Does replacement always produce runs of length 2M? **Answer:** no; 2M is only an expected behavior under certain random input models.

**Exercise 18.** On ascending input, how many runs can replacement selection produce? **Answer:** one run.

**Exercise 19.** On descending input, does replacement selection always beat fixed-size? **Answer:** no; it can produce runs of roughly M records.

**Exercise 20.** With 7 keys equal to 2 and M=3, how many runs does replacement create? **Answer:** 1.

**Exercise 21.** For the lesson's sample input, what is replacement's first run? **Answer:** `[1#1,2#4,6#2,6#3,7#5,8#0,9#7]`.

**Exercise 22.** What does replacement's second run contain? **Answer:** `[0#8,3#6,4#10,5#9]`.

**Exercise 23.** Why is `key=0` allowed to appear after `key=9` across different runs? **Answer:** each run need only be internally sorted; merging establishes global order later.

**Exercise 24.** What is the purpose of `originalOrdinal`? **Answer:** preserving original arrival order among records sharing the same key.

**Exercise 25.** When merging two records with equal keys, which takes priority for stability? **Answer:** the smaller ordinal.

**Exercise 26.** Why should a comparator not subtract two `int`s? **Answer:** subtraction can overflow and misorder values.

**Exercise 27.** What data structure drives k-way merge? **Answer:** a min-heap holding the first unemitted element of each run.

**Exercise 28.** After popping from run i in merge, where is the next element read from? **Answer:** that same run i.

**Exercise 29.** With fan-in=2 and R=3, how many merge passes are needed? **Answer:** 2.

**Exercise 30.** With fan-in=2 and R=2, how many passes? **Answer:** 1.

**Exercise 31.** What did reducing R from 3 to 2 save in the example? **Answer:** one merge pass, avoiding extra reads/writes of the involved runs.

**Exercise 32.** Approximate pass count with R runs and fan-in f≥2? **Answer:** `ceil(log_f R)` when R>1.

**Exercise 33.** What bounds fan-in? **Answer:** RAM for input/output buffers, file descriptors, and overhead.

**Exercise 34.** Why must writers be closed before merging? **Answer:** unflushed buffered data may not yet be complete in the file.

**Exercise 35.** Does run generation itself produce globally sorted output? **Answer:** no; merging is required whenever more than one run exists.

**Exercise 36.** How does a natural run differ from a fixed sorted run? **Answer:** a natural run is a pre-existing monotonic contiguous slice; a fixed run is sorted from a batch of M records.

**Exercise 37.** Must a replacement run be a contiguous segment of the input? **Answer:** no; frozen records are deferred to later runs.

**Exercise 38.** Why do two heaps (`active`/`frozen`) still use O(M) memory? **Answer:** combined retained records never exceed M.

**Exercise 39.** Should `Files.readAllLines` be called on a 100GB file for run generation? **Answer:** no; streaming is required.

**Exercise 40.** What is an exact oracle for testing both strategies? **Answer:** on small inputs, sort all records by `(key,ordinal)` and compare against the merged output.

**Exercise 41.** How can dropped or duplicated records be detected? **Answer:** attach unique ordinals and verify every input ordinal appears exactly once across the runs.

**Exercise 42.** Why test N=0, M=1, and descending input? **Answer:** they expose EOF termination bugs, heap capacity edges, and freezing behavior.

**Exercise 43.** If RAM holds M=8 block buffers, one output buffer is needed, and each input run needs one buffer, what is the ideal max fan-in? **Answer:** 7, excluding other overhead.

**Exercise 44.** If only one initial run is produced, is a merge pass necessary? **Answer:** no; that run is already globally sorted output.

## 18. Implementation Checklist

1. Have N, memory budget M, and I/O block size b been defined?
2. Is the input file read sequentially without loading everything into RAM?
3. Is M≥1, with parser, heap, and buffer overhead accounted for?
4. Does the record format retain key, `originalOrdinal`, and payload?
5. Does the comparator compare key then ordinal, avoiding `int` overflow?
6. For fixed-size, is the final batch sorted even when smaller than M?
7. Are `ceil(N/M)` runs produced for N>0 and 0 runs for N=0?
8. For replacement selection, is a properly ordered **min-heap** used?
9. When `new.key<lastKey`, does the record go to `frozen` without corrupting the current run?
10. When `active` empties, does `frozen` become `active` and start a new run?
11. Does total record count in `active+frozen` stay ≤M?
12. Are all records emitted once each, with none dropped or duplicated?
13. Does every run have nondecreasing keys?
14. When keys tie, are ordinals strictly increasing?
15. Are runs flushed and writers closed prior to merging?
16. Is the run list/metadata properly tracked?
17. Does fan-in f stay within buffer and file-handle limits?
18. Does merge read one initial record per run and use a min-heap?
19. Is global order correct when runs have overlapping key ranges?
20. Are input runs deleted **after** merge succeeds, never before?
21. Are error handling, partial files, checksums, and checkpoints considered for production?
22. Are run-generation I/O and merge I/O tracked separately?
23. Have you evaluated how many merge passes reducing run count actually saves?
24. Have ascending, descending, duplicate, random, empty, and extreme `int` inputs been tested?
25. Is output verified against an independent sort oracle on small inputs?
26. Are stability, record count, and ordinal uniqueness verified?
27. Are helpers that load whole outputs into RAM excluded from large production data paths?
28. Is 2M understood as an expected observation, not a guaranteed run length?
29. Are CPU, RAM, I/O, and filesystem costs considered alongside run count?
30. Are task-created temp files closed/deleted cleanly without touching out-of-scope sources?

**Takeaway:** The goal of **initial sorted run generation** is to turn a very large file into **internally ordered runs** with controlled reads and writes. **Fixed-size sorting** is simple, producing \(\lceil N/M\rceil\) runs for N>0. **Replacement selection** uses `active`/`frozen` min-heaps to exploit incoming keys and can create runs longer than M without exceeding M records in the heaps; **there is no guarantee every run has length 2M**. Global order arrives only after **merging**; smaller R typically means fewer merge passes. With duplicate keys, the comparator `(key, originalOrdinal)` is the key to preserving **stability** across every stage.
