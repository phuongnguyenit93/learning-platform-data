# Incremental Processing to Avoid Retaining the Entire Input

> **Chapter:** Algorithms and Resources  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain why **reading record-by-record** and **incremental computation** reduce memory compared to holding all data in a `List`, yet **do not automatically** give every operation constant memory.
2. Distinguish **per-element processing in a single scan** from **incremental updates across changed datasets between runs**; identify required state in each case.
3. Design **count, sum, min, max, and average** using accumulators, choose numeric types, detect overflow, and manage invalid inputs.
4. Recognize operations that require retaining additional data: **exact distinct, multi-key group-by, sorting, exact median, Top-K with ties, joins, and streaming windows**.
5. Use Java 17, `BufferedReader`, `Map`, `record`, and the Stream API to read, transform, and write results incrementally without calling `collect(toList())` on the entire source.
6. Process groups already **sorted by key** with tiny state, and know when to switch to **external sort, hash partitioning, spill, or state stores** if input is unsorted.
7. Budget **heap, off-heap, buffers, state, queues, and checkpoints**, apply backpressure, and measure memory under realistic load.
8. Design tests for **result correctness, data larger than heap, out-of-order input, duplicates, crashes, replays, and late data**.

## 2. Problem Statement: Data Larger Than Available Memory

Suppose a Java job must read an **80 GiB** payment events file while the application is allocated a **512 MiB heap**. After checking the contract, the requirements are:

- Count only valid revenue (`CAPTURED` confirmed, in VND).
- Compute total amount and transaction count by **(accountId, UTC minute)**.
- Write aggregated rows for downstream reconciliation.
- Do not retain all events in the JVM.
- On failure, never publish an incomplete output file as final.

An easy-to-write but unsuitable implementation:

~~~java
List<String> rows = Files.readAllLines(inputPath);
List<Payment> payments = rows.stream()
    .skip(1)
    .map(MyParser::parse)
    .toList();

Map<GroupKey, List<Payment>> groups = payments.stream()
    .collect(Collectors.groupingBy(MyParser::groupKey));
~~~

In this conceptual snippet, `MyParser` is an undefined application parser. The core issues are:

1. `Files.readAllLines` retains every source line in memory.
2. `toList` retains every `Payment` object as well.
3. Default `groupingBy` retains a list of `Payment` objects inside each group.
4. Strings, objects, hash tables, references, and buffers add overhead far beyond the **raw file size on disk**.
5. A 512 MiB heap cannot hold an 80 GiB dataset simply by tweaking parallelism.

An alternative design must examine **the calculation required**:

- If only **one global total** is needed, update a single `long sum` per read.
- If **one total per group** is needed, store a per-key accumulator **without keeping every event**.
- Yet if the number of distinct groups is huge, the **group state table itself** can exceed heap.
- If the input is already **sorted by group key**, you can finalize and write **one group at a time** and free its state.
- If unsorted, you may need **external sort or disk partitioning**, rather than pretending a map will always stay small.

The goal is not "zero memory allocations," but **bounding the amount of live data held at any instant** while preserving exact contractual results.

## 3. Two Meanings of "Incremental" That Must Be Distinguished

### 3.1. Incremental Accumulation in a Single Scan

This is the primary meaning for **algorithms and resources**. Given a sequence \(x_1,\ldots,x_N\), instead of buffering the entire sequence to compute the sum:

\[
S_N=\sum_{i=1}^{N}x_i,
\]

we maintain state:

\[
S_0=0,\qquad S_i=S_{i-1}+x_i.
\]

As each element arrives, we **update state and discard the element once no longer needed**. Auxiliary memory for one sum is \(O(1)\), excluding reader buffers, the current record, and the sink.

Example:

~~~text
Read 100000 -> sum=100000
Read 50000  -> sum=150000
Read 70000  -> sum=220000
Read 30000  -> sum=250000
Read 40000  -> sum=290000

Output: sum=290000
No need to retain list [100000,50000,...].
~~~

With multiple groups, state becomes `Map<GroupKey,Accumulator>`. Memory then depends on **the number of keys still needing retention**, not merely the number of rows read.

### 3.2. Incremental Recomputation Across Multiple Runs

Suppose a reporting system computed results over snapshot S1. When S2 arrives with changes, it can update prior outputs from **INSERT/UPDATE/DELETE** deltas rather than recomputing all of S2.

~~~text
S1: P1=100000, P2=50000 -> sum=150000
UPDATE P2: 50000 -> 80000
S2: sum=150000 - 50000 + 80000 = 180000
~~~

This approach additionally requires:

- Source snapshots/cuts and **previously published state**.
- Before/after images or a way to look up **prior contributions**.
- Change IDs/sequences, checkpoints, and replay/idempotency.
- Versioned output writing.

This can save CPU/I/O between runs, yet **may hold far more state** than a sequential full scan. Never assume "incremental across runs" always uses less RAM than "full recompute."

### 3.3. Decision Matrix

| Question | Single-Scan Accumulation | Delta-Based Incremental Update |
| --- | --- | --- |
| Input | One snapshot/stream to scan | Prior snapshot + new delta |
| Primary benefit | Avoids holding all rows in RAM | Avoids re-reading/recomputing unchanged rows |
| State | Accumulators, group keys, buffers | Prior state, before-images, revisions, offsets |
| UPDATE/DELETE | Can scan latest snapshot and recompute | Must retract old contributions and update state |
| Order dependency | Depends on operator and source order | Depends on versions and change ordering |
| Replayability | Re-read snapshot and rewrite output | Restore state then replay deltas |
| Memory conclusion | \(O(1)\) or \(O(K)\) for specific operators | Depends on total state needed to apply deltas |

In both cases, the core question remains: **"What must I retain, for how long, at what maximum size, and when can it be freed?"**

## 4. Memory Budgeting Before Choosing an Algorithm

### 4.1. It Is Not Only the Java Heap

A Java application has multiple resource regions:

| Component | Examples | How It Causes Pressure |
| --- | --- | --- |
| **Heap** | `String`, `HashMap`, `List`, accumulators | Long-lived objects, GC, OOM |
| **Direct/off-heap** | ByteBuffers, compression libraries, state backends | RSS grows even with free heap |
| **Thread stacks** | Many workers/threads | Memory scales with thread count |
| **I/O buffers** | Input/output streams, codecs, parsers | Buffers grow with readers/record sizes |
| **Queues & in-flight** | Records buffered between stages | Slow consumers expand backlog |
| **State/checkpoints** | Keyed maps, snapshots, spill metadata | Accumulated keys/windows/IDs |
| **OS/page cache** | File caching and disk writes | Competes for RAM with JVM/container |

**A 512 MiB heap does not mean a 512 MiB RSS limit**; conversely, container memory limits can OOM-kill the process before Java throws `OutOfMemoryError`. Monitor heap, RSS, GC, and off-heap state together.

### 4.2. State Estimation Formula

Let:

- \(B\): buffer size of a chunk/file currently being read;
- \(K\): number of retained group keys;
- \(W\): number of active windows;
- \(D\): number of event IDs retained for deduplication;
- \(Q\): number of records in queues;
- \(s_k,s_w,s_d,s_q\): average per-item cost for each category.

Conceptual estimate:

\[
M_{\text{working}}\approx M_{\text{runtime}}+M_{\text{buffers}}(B)
 +K\,s_k+W\,s_w+D\,s_d+Q\,s_q.
\]

This is **not an exact byte predictor**; Java object headers, string sizes, hash structures, partition counts, serialization, and GC vary by runtime. The formula helps spot which quantity lacks an **upper bound**.

A 1,000-row batch is small, yet across 100,000 batches creating 10 million new keys without eviction or spill, heap still climbs until failure. **Small chunk size does not bound accumulated state.**

### 4.3. Choosing Verifiable Upper Bounds

A sound design usually needs:

- Upper bounds on **record length**, batch size, and concurrent batches.
- Upper bounds on **queue capacity and worker count**; byte limits when record sizes vary widely.
- **Flush/evict/spill** mechanisms when key counts or state size cross thresholds.
- Retention horizons for **dedup IDs and window state** matching replay/late-event contracts.
- Headroom reserved for **GC, checkpoints, transient allocations, and recovery**.

You cannot claim `O(1)` from a `while` loop if the body inside silently accumulates every record or grows an unbounded cache.

## 5. Online Computations and Small Accumulators

### 5.1. Count and Sum

Single scan:

~~~java
long count = 0L;
long sum = 0L;

for (long amount : amounts) { // amounts: illustrative input
    if (amount < 0) {
        throw new IllegalArgumentException("Negative amount");
    }
    count = Math.addExact(count, 1L);
    sum = Math.addExact(sum, amount);
}
~~~

In this example, `amounts` is an assumed `Iterable<Long>`; when reading sequentially from an external source, the loop never materializes all values.

For integer VND amounts, `Math.addExact` detects **`long` overflow**. If amounts have fractional units, consider minor units or `BigDecimal` with an explicit precision/scale contract. Never use `double` for money requiring exact precision.

### 5.2. Min, Max, and Average

If only global min/max are needed, keep two values:

~~~text
min = first valid value
max = first valid value

for each subsequent value x:
    min = smaller(min, x)
    max = larger(max, x)
~~~

Distinguish the case of **zero valid records**: min/max must not default to 0 unless the business contract defines it so. Use `OptionalLong`, a `hasValue` flag, or a typed empty result.

Averaging does not require keeping all values if only \( \bar{x}=sum/count \) is needed. However, when merging partitions, merge **sum and count** rather than taking an unweighted average of local averages.

Example:

~~~text
Worker 1: sum=300, count=2 -> average=150
Worker 2: sum=100, count=1 -> average=100

Wrong: (150 + 100)/2 = 125
Right: (300 + 100)/(2 + 1) = 133.333...
~~~

### 5.3. Counting by Group

If only transaction counts per account are needed:

~~~java
Map<String, Long> countByAccount = new HashMap<>();

for (Payment p : payments) {
    countByAccount.merge(
        p.accountId(), 1L, Math::addExact
    );
}
~~~

This snippet illustrates the pattern assuming `Payment` and `payments`; it keeps **one counter per account** rather than a list of all `Payment` objects. Still, memory is \(O(K)\) for \(K\) distinct accounts, excluding overhead.

### 5.4. Advanced Online Statistics: Variance

Computing variance by accumulating `sum(x*x)` and `sum(x)` can suffer **catastrophic numerical cancellation** when numbers are large and closely clustered. For `double` measurements, **Welford's algorithm** tracks `count, mean, M2`:

~~~text
count = 0
mean = 0
M2 = 0

for each number x:
    count = count + 1
    delta = x - mean
    mean = mean + delta/count
    delta2 = x - mean
    M2 = M2 + delta*delta2

if count > 1:
    sampleVariance = M2/(count-1)
~~~

This is an example of **floating-point statistics**, not how to store VND currency. It demonstrates that many quantities admit **online algorithms with constant state**, though you must still watch precision, count overflow, and cross-partition merging rules.

## 6. Java 17 Example: Streaming Groups and Flushing on Key Change

### 6.1. Input Contract of the Example

We want total amounts by `(accountId, minuteStartUtc)` from a small or massive CSV file. To avoid keeping a `Map` of all groups, the example **requires input pre-sorted** by:

~~~text
(accountId ASC, minuteStartUtc ASC)
~~~

All rows belonging to the same group must therefore **appear contiguously**.

Sample input `payments.csv`:

~~~csv
eventId,accountId,eventTime,amountVnd
P1,A,2026-11-29T10:00:05Z,100000
P2,A,2026-11-29T10:00:40Z,50000
P4,A,2026-11-29T10:01:30Z,30000
P3,B,2026-11-29T10:00:20Z,70000
P5,B,2026-11-29T10:01:10Z,40000
~~~

**Key assumptions:**

1. Input contains only **validated CAPTURED payments**; demo scope excludes FAILED/REFUNDED or multi-currency.
2. Each line represents **one active payment** and `eventId` is already deduplicated upstream; the example **does not detect duplicate IDs across the whole file**.
3. `accountId` and `eventId` match `[A-Za-z0-9_-]`; this is a simplified CSV **without commas or quotes inside fields**.
4. `eventTime` is an ISO-8601 UTC instant ending in `Z`; grouped via `Instant.truncatedTo(MINUTES)`.
5. `amountVnd` is a **positive** `long` integer, one record per payment.
6. If input is not sorted by **the key pair**, an **external sort** or different algorithm is required. Never simply call in-heap `sorted()` on an 80 GiB file.

### 6.2. Algorithm

~~~text
currentKey   = none
currentCount = 0
currentSum   = 0

read line by line:
    validate, parse, build GroupKey(account, UTC minute)
    if key < currentKey: FAIL (input out of order)
    if key != currentKey:
        write previous group result
        reset count/sum
        currentKey = key
    add current row value to group

at EOF:
    write final group, if present

publish output only after read/write succeeds.
~~~

Business state while scanning consists of **one key and one accumulator**, i.e., near \(O(1)\) with respect to row count; actual memory includes reader/writer buffers and the currently parsed record. If individual lines are unbounded in length, `readLine` could allocate huge strings: production systems must enforce **byte/line length limits**.

### 6.3. Complete Java 17 Program

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.regex.Pattern;

public class SortedStreamingAggregation {

    // Demo CSV scope: IDs contain no commas/quotes/newlines.
    private static final Pattern ID = Pattern.compile(
        "[A-Za-z0-9_-]+"
    );

    record Payment(
        String eventId,
        String accountId,
        Instant eventTime,
        long amountVnd
    ) {}

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byAccount = accountId.compareTo(other.accountId);
            if (byAccount != 0) {
                return byAccount;
            }
            return minuteStartUtc.compareTo(other.minuteStartUtc);
        }
    }

    static Payment parse(String line, long lineNumber) {
        // Simplified CSV, does NOT support quoted fields.
        String[] parts = line.split(",", -1);
        if (parts.length != 4
                || !ID.matcher(parts[0]).matches()
                || !ID.matcher(parts[1]).matches()) {
            throw new IllegalArgumentException(
                "Invalid columns/IDs at line " + lineNumber
            );
        }

        try {
            Instant time = Instant.parse(parts[2]);
            // Only accept UTC Z format in this example.
            if (!parts[2].endsWith("Z")) {
                throw new IllegalArgumentException(
                    "Time must use UTC Z"
                );
            }
            long amount = Long.parseLong(parts[3]);
            if (amount <= 0) {
                throw new IllegalArgumentException(
                    "Amount must be positive"
                );
            }
            return new Payment(
                parts[0], parts[1], time, amount
            );
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Invalid record at line " + lineNumber, ex
            );
        }
    }

    static GroupKey keyOf(Payment p) {
        return new GroupKey(
            p.accountId(),
            p.eventTime().truncatedTo(ChronoUnit.MINUTES)
        );
    }

    static void writeGroup(
        BufferedWriter writer, GroupKey key,
        long count, long sum
    ) throws IOException {
        writer.write(
            key.accountId() + ","
            + key.minuteStartUtc() + ","
            + count + "," + sum
        );
        writer.newLine();
    }

    static void aggregate(
        Path input, Path temporaryOutput
    ) throws IOException {
        try (
            BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8
            );
            BufferedWriter writer = Files.newBufferedWriter(
                temporaryOutput, StandardCharsets.UTF_8
            )
        ) {
            String header = reader.readLine();
            if (!"eventId,accountId,eventTime,amountVnd".equals(header)) {
                throw new IllegalArgumentException(
                    "Unsupported CSV header"
                );
            }

            writer.write(
                "accountId,minuteStartUtc,count,totalVnd"
            );
            writer.newLine();

            GroupKey currentKey = null;
            long count = 0L;
            long sum = 0L;
            long lineNumber = 1L;
            String line;

            while ((line = reader.readLine()) != null) {
                lineNumber = Math.addExact(lineNumber, 1L);
                Payment p = parse(line, lineNumber);
                GroupKey key = keyOf(p);

                if (currentKey != null) {
                    int comparison = key.compareTo(currentKey);
                    if (comparison < 0) {
                        throw new IllegalArgumentException(
                            "Input not sorted at line " + lineNumber
                        );
                    }
                    if (comparison > 0) {
                        writeGroup(writer, currentKey, count, sum);
                        count = 0L;
                        sum = 0L;
                    }
                }

                currentKey = key;
                count = Math.addExact(count, 1L);
                sum = Math.addExact(sum, p.amountVnd());
            }

            if (currentKey != null) {
                writeGroup(writer, currentKey, count, sum);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: java SortedStreamingAggregation"
                + " <input.csv> <output.csv>"
            );
        }

        Path input = Path.of(args[0])
            .toAbsolutePath().normalize();
        Path output = Path.of(args[1])
            .toAbsolutePath().normalize();

        if (!Files.isRegularFile(input)
                || input.equals(output)
                || (Files.exists(output)
                    && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "Input must be a file distinct from output"
            );
        }

        Path directory = output.getParent();
        if (!Files.isDirectory(directory)) {
            throw new IllegalArgumentException(
                "Output directory does not exist"
            );
        }

        // Stage in the same directory to allow publish via rename.
        Path temp = Files.createTempFile(
            directory, "aggregate-", ".tmp"
        );
        try {
            aggregate(input, temp);

            // If filesystem does not support atomic move, FAIL;
            // never silently publish a partially written file.
            Files.move(
                temp, output,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            throw new IOException(
                "Atomic publish is unavailable", ex
            );
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Run after creating `payments.csv`:

~~~text
javac SortedStreamingAggregation.java
java SortedStreamingAggregation payments.csv totals.csv
~~~

Resulting `totals.csv`:

~~~csv
accountId,minuteStartUtc,count,totalVnd
A,2026-11-29T10:00:00Z,2,150000
A,2026-11-29T10:01:00Z,1,30000
B,2026-11-29T10:00:00Z,1,70000
B,2026-11-29T10:01:00Z,1,40000
~~~

Verification: `count=2+1+1+1=5` payments and `total=150000+30000+70000+40000=290000 VND`.

### 6.4. Why Is the Example's Memory Bounded?

- `BufferedReader` reads sequentially instead of loading the entire file into `List<String>`.
- `parse` allocates one `Payment` object for the current line.
- Retains only **one `currentKey`, `count`, and `sum`**; emits the prior group whenever the key changes.
- `BufferedWriter` writes each summary row to the temporary file rather than buffering the entire output.
- On encountering a key **smaller than the previous key**, throws an error instead of silently emitting duplicate out-of-order group rows.
- The temporary output is moved to the final path only after all input processing succeeds.
- No `Map` across all accounts/windows is required because **input is already sorted by key**.

**Limitations of this illustrative program:** `BufferedReader.readLine` can still buffer a huge single line; the parser handles only simple CSV; input must already be deduplicated; there is no mid-file resume checkpoint; atomic rename depends on filesystem support, and production output may need manifests, fsync, digest checks, and protection against concurrent writers. `ATOMIC_MOVE` does not replace **versioning/transaction** policies across multiple files or sinks.

### 6.5. When Data Is Unsorted

If records arrive in the order:

~~~text
A@10:00 -> 100000
B@10:00 -> 70000
A@10:00 -> 50000
~~~

The flush-on-key-change algorithm would emit **two separate rows for A@10:00** if order validation were omitted. The code above **rejects** this input; it does not sort on its own.

Alternatives:

1. **In-memory hash aggregation** if the number of distinct keys is small enough.
2. **External merge sort** by key, followed by the single-pass group scan shown above.
3. **Hash partitioning** into intermediate partition files by key, aggregating each partition within memory bounds, and combining if needed.
4. **External-heap state store** for continuous keyed aggregation.
5. **Two-phase local combine → shuffle/merge** in distributed processing.

If a partition is still too large, **sub-partition, spill, or external-sort it**; never treat hash partitioning as a guarantee that every partition will fit in memory.

## 7. Hash Aggregation, External Sort, and Partitioning

### 7.1. Hash Aggregate: State Scales with Key Count

A pipeline can read each event and update:

~~~text
for each payment p:
    key = (p.accountId, minute(p.eventTime))
    state[key].count += 1
    state[key].sum += p.amountVnd
~~~

Memory is near \(O(K)\) when each key holds only count and sum, where \(K\) is **the number of distinct open keys**. With 1,000 accounts and 60 minute windows, \(K\) can reach 60,000; if every event creates a new key, \(K\) can approach \(N\).

This is still **incremental processing** record-by-record, yet not **constant memory**. When key counts are unbounded, bound scope, window retention, spill, or use a state store.

### 7.2. External Merge Sort

When input is unsorted:

1. Read a **chunk** fitting the memory budget.
2. Parse/validate and sort the chunk by key.
3. Write the sorted chunk as a **run** on disk.
4. Repeat until EOF.
5. **K-way merge** runs using a heap holding only the current head record from each run.
6. Emit finalized groups using the Section 6 scan algorithm.

Full sorting typically takes \(O(N\log N)\) comparison time plus disk I/O; memory can be bounded by **chunk size and concurrently open runs**. If the run count exceeds file descriptor/buffer limits, perform **multi-pass merging**.

**Caution:** creating and cleaning up temp files requires disk-space budgeting, retry handling, and safe publishing. Sensitive raw data in spill files also requires access controls, encryption, and retention limits.

### 7.3. Hash Partitioning and Partial Aggregation

Another approach computes `partition = stableHash(key) mod P` and routes all records with the same key to the **same partition**. Each partition is then aggregated—using an in-memory map if its keys fit, or external sort otherwise.

In distributed execution, local pre-aggregation comes first:

~~~text
Worker 1:
    A@10:00 -> (count=2, sum=150000)

Worker 2:
    A@10:00 -> (count=1, sum=30000)

Merge by key:
    A@10:00 -> (count=3, sum=180000)
~~~

Never publish **two partial sums** as two final totals for the same key. Merging `count/sum` is associative when units match and contributions are not duplicated. For **averages**, merge `(sum,count)` before dividing.

### 7.4. Hot Groups and Skew

One account generating 80% of events can bog down one partition while all others sit idle. Changing partition count alone will not fix a hot key if all of its rows still hash to one worker.

You can use **local combining**, two-level aggregation, or sub-key splitting followed by final merge, provided **grain, ordering, idempotency, and window semantics** remain intact. For example, if eventId deduplication state is split inconsistently, the same event could be summed across multiple branches.

## 8. Not Every Operation Reduces to a Tiny Accumulator

| Operation | Streamable Incrementally? | State/Resource Considerations |
| --- | --- | --- |
| Per-row filter/normalize | Yes | Current record, parser/buffers |
| Global count/sum | Yes | \(O(1)\) accumulator |
| Global min/max, append-only | Yes | \(O(1)\) beyond input data |
| Average | Yes | `sum + count` or suitable online algorithm |
| Single-key group-by | Yes | \(O(K)\) if unsorted; single-group scan when sorted |
| Composite-key / windowed group-by | Yes | Cardinality of `(key, window)` |
| Exact distinct | Can ingest incrementally | Usually requires storing distinct values/IDs or external storage |
| Bloom filter / approx distinct | Yes, if approximation allowed | Error rate / false positives, reset scope |
| Full sort | Cannot immediately emit final arbitrary order | Buffers, external sort, merge |
| Exact median/percentile | Stateful/online techniques exist | Not inherently \(O(1)\) exact over arbitrary domains |
| Exact-K Top-K append-only | Yes | Min-heap \(O(K)\) |
| Top-K including boundary ties | Conditionally | Output and tied candidates may far exceed K |
| Hash join with small reference table | Can scan fact side | Retain/index dimension side |
| Join two streams | Yes | Two-sided waiting state, windows/TTL |
| Full-history exact dedup | Can ingest incrementally | Must remember seen IDs or use durable store |
| Stateful updates/deletes | Yes | Before-images, revisions, contribution retraction |

**Key statement:** "online" or "streaming" **does not mean** "constant memory." An algorithm can process input one element at a time while growing a massive `HashSet` over time.

### 8.1. Top-K Without Sorting Everything

If you need **exactly K largest records** under a total deterministic comparator, a size-K min-heap traverses N rows typically in \(O(N\log K)\) time and \(O(K)\) heap memory.

However, if the requirement is **returning every record tied with the K-th place value**, output can far exceed K. When the source is re-readable, pass 1 can determine the K-th threshold and pass 2 can **emit all records meeting the threshold**, avoiding retaining them all in the heap.

If scores/records **can be updated or deleted**, a min-heap holding only K items lacks information to find the next-best replacement when a top item is deleted; richer candidate state or scoped recomputation is required.

### 8.2. Exact vs Approximate Distinct

Counting distinct `customerId` values with a `HashSet` scales memory with distinct ID count. When only a cardinality estimate is needed, sketches like **HyperLogLog** use bounded memory with **statistical error**, yet cannot return the ID list and must not replace exact counts when contracts require exactness.

**Bloom filters** answer "might this ID have been seen?" with possible **false positives** (claiming an unseen ID may have been seen), so **never replace exact financial payment deduplication** with a Bloom filter if false positives drop valid revenue.

Choosing approximation requires stating **error bounds, false-positive rate, sizing, merge rules, and reset conditions**, plus business sign-off.

## 9. Java Stream API: Lazy Does Not Mean Memory-Bounded

### 9.1. Operations Typically Using Minimal Cross-Element State

Operations such as `map`, `filter`, `peek` (when used properly for observation), and certain `flatMap` chains can run element-by-element. `Files.lines(path)` also supplies lines **lazily**; by itself it does not load the entire file.

~~~java
try (var lines = java.nio.file.Files.lines(path)) {
    long validLines = lines
        .filter(line -> !line.isBlank())
        .count();
}
~~~

This illustrative snippet assumes `path` exists; it is not a standalone program. `count` is a terminal reduction using a counter without `toList`. You must **close the stream**, as done via `try-with-resources`.

### 9.2. Operations That Can Accumulate Large Data

~~~java
// Can retain the entire result.
var all = lines.toList();

// Full sort typically needs to buffer data.
var sorted = lines.sorted().toList();

// Distinct typically retains a set of seen values.
var unique = lines.distinct().count();

// Default groupingBy creates a list per key.
var groups = payments.stream()
    .collect(Collectors.groupingBy(Payment::accountId));
~~~

These lines are **independent illustrations**—never call multiple terminal operations on the same consumed `lines` stream, as Java Streams are single-use. The lesson is that **a lazy source does not eliminate downstream operator memory**.

`Collectors.groupingBy(key, counting())` or `toMap(key, value, merge)` uses less memory than `groupingBy(key)` keeping lists, yet still holds one entry per distinct key. `sorted` on huge files must be replaced by **external sort** or an engine with explicit spill/state backends.

### 9.3. Parallel Streams and Shared State

Never write `parallelStream().forEach(x -> sharedHashMap.put(...))` expecting safe concurrent updates to a plain map. Parallel aggregation needs **collectors with proper characteristics**, valid combiners, and partitioned/safe state; for joins and stateful streaming, choose an engine supporting keyed state and checkpoints.

Even when parallelism raises throughput, **multiple concurrent buffers/tasks can increase peak memory**. Benchmark heap/RSS and real worker counts instead of scaling threads blindly.

## 10. Batch, Micro-Batch, and Continuous Streaming

### 10.1. Large-File Batch

In batch processing, you generally have a **bounded dataset** and a clear completion point. You can:

- Scan sequentially into small aggregates.
- External-sort to group accurately.
- Partition files, process parts, and merge.
- Write temporary output, verify manifests/counts/sums, then publish.
- On failure, rerun from an immutable snapshot by run ID.

If a batch writes half its output and crashes, that file must never be treated as final. A **staging → validation → publish** pipeline prevents exposing partial results; across multiple files/partitions, use an atomic **manifest/commit marker**, not just a single file rename.

### 10.2. Micro-Batch

In micro-batching, records for one group can span multiple batches:

~~~text
batch-001: A@10:00 += 100000
batch-002: A@10:00 += 50000
batch-003: replay batch-002
~~~

You cannot treat each micro-batch's total as the final group total without **merging state across batches**. When a batch replays, batch IDs/offsets/idempotency are required so it is not added twice.

Capping batch size limits **in-flight** records, yet cross-batch state and **queued batches waiting to write** still need bounds or proper state backends.

### 10.3. Streaming: Unknown Input Termination

In a continuous stream, state for `(accountId, minuteStartUtc)` can grow with:

- Active account count.
- Number of retained open windows.
- Late events.
- Dedup IDs within retention.
- Two-sided pending join records.

Define **event time, windows, watermarks, allowed lateness, state retention/TTL, and output corrections**. Using `processedAt` instead of `eventTime` assigns late events to the wrong minute.

**Watermarks do not prove no older events remain.** When evicting state, define a policy for late arrivals: revise output, route to backfill/quarantine, or drop per published contract. Never treat TTL as an automatic business guarantee.

### 10.4. Distributed Processing

In distributed systems, each worker can aggregate **locally**, then shuffle/merge state by key. Ensure:

1. One logical key yields **one consistent final result**, despite multiple partial aggregates.
2. Merge functions match **state types**; averages require `(sum,count)`.
3. An UPDATE changing a key must **retract the old contribution and add to the new group**.
4. **Checkpoints and source progress** restore consistently on worker failure/rebalance.
5. **Hot keys/skew** do not overwhelm one worker or sink unchecked.
6. Memory is monitored **per worker**, not just cluster-wide totals.

Do not call a `java.util.stream.Stream` over a `List` "distributed streaming": it lacks watermarks, state backends, transactional sinks, and rescaling.

## 11. Backpressure: Bounding In-Flight Data

Even if each transform uses minimal state, a pipeline can still exhaust RAM when **producers outpace consumers**.

Suppose the source emits 12,000 records/sec while the sink writes only 9,000 records/sec. Backlog grows at roughly:

\[
12000-9000=3000\ \text{records/second}.
\]

After one minute, **180,000 records are queued** if unthrottled. At 1 KiB average payload per record, queued payloads alone consume roughly **176 MiB**, excluding object overhead and buffers.

### 11.1. Bounded Buffers

A queue between two stages:

~~~java
java.util.concurrent.BlockingQueue<Payment> queue =
    new java.util.concurrent.ArrayBlockingQueue<>(2000);

// Producer: blocks when the queue is full.
queue.put(payment);

// Consumer: waits until an element is available.
Payment next = queue.take();
~~~

This snippet illustrates usage given `Payment`; interruption, shutdown, retries, multi-threading, and record sizes still require explicit handling. The queue bounds **element count**, not byte size when individual records can be huge.

### 11.2. Throttling Strategies

- **Pull-based:** fetch more source data only when downstream has capacity.
- **Bounded queues:** block or slow producers rather than accumulating unboundedly in heap.
- **Batch size and in-flight limits:** cap concurrency, lookup requests, and writers.
- **Durable brokers/spools:** buffer backlogs on disk/infrastructure when live sources cannot pause.
- **Verified scale-out:** add consumers when partitions/state permit, watching hot keys and sink bottlenecks.
- **Contractual admission control / dead-letter:** bad records can be quarantined; never silently drop valid financial records just because a queue is full.

Measuring `average throughput` alone is insufficient; track **p95/p99 latency, queue depth, lag, state size, RSS, GC, retry failures, and recovery time**.

## 12. Dedup, UPDATE/DELETE, and Minimal Sufficient State

### 12.1. Single-Pass Processing Does Not Automatically Prevent Replays

In the file example in Section 6, each line is summed once **by its physical position in the file**. If `P2` appears twice due to a retry, the sum counts it twice. An accumulator alone cannot detect duplicates.

Decide:

- Is the source a **deduplicated snapshot** or a replayable event log?
- Is the event key `eventId`, while business entity state is keyed by `paymentId + revision`?
- How long must an ID be remembered to prevent duplicates?
- If exact deduplication spans billions of IDs, what out-of-RAM store/partitioning/sorting exists?
- When the same ID carries conflicting payloads, do you raise an error instead of dropping silently?

Do not replace exact deduplication with a Bloom filter and accept false positives if that can drop valid financial payments.

### 12.2. Mutating Updates Require Retracting Old Contributions

If payment P2 was initially 50,000 VND and is later updated to 80,000 VND, there are two choices:

- Scan the finalized **new snapshot** and recompute without keeping per-payment history at the aggregation stage.
- Maintain **state by paymentId**; on a new revision, subtract 50,000 and add 80,000 alongside dedup/version/transaction checks.

Wrong calculation:

~~~text
old sum = 150000
UPDATE P2 afterAmount = 80000
Wrong: new sum = 150000 + 80000 = 230000
Right: new sum = 150000 - 50000 + 80000 = 180000
~~~

If an UPDATE changes `accountId` or `eventTime`, retract from the **old key** and add to the **new key**. If the system only stores per-key aggregates without per-payment contributions or before-images, it cannot always update accurately without re-reading the source.

### 12.3. Small State May Not Suffice for Non-Invertible Operations

For `MIN`, if you stored min=3 over `[3,5,8]` and then DELETE record 3, you cannot deduce the new min=5 solely from the old min and the DELETE. You need a multiset/index, remaining candidates, or **group recomputation**.

Similarly, mutable/deletable Top-K or exact distinct counts often require more state than count/sum accumulators. Under tight RAM limits, a sound strategy is **incrementally updating invertible metrics** while **recomputing non-invertible groups/partitions** from an authoritative source.

## 13. Checkpoints, Replays, and Publishing Output

### 13.1. When Can You Restart from the Beginning?

If a batch job reads an immutable snapshot and emits a single versioned file, simple recovery is **deleting the unpublished staging file and rerunning the whole snapshot**. Mid-file checkpoints are not always necessary.

For an 80 GiB file with long runtime, checkpointing saves retry time. Yet checkpointing an accumulator program **is more than saving `sum`**:

- You need a **reliable read position** (offset, file fingerprint/version, decoder state).
- You need the current group key, count, sum, and code/rule versions.
- You need the output write position and a way to **truncate/rollback or write idempotently**.
- If the source mutates mid-way, saved read positions become invalid.

If state is saved and a group was written to output before the checkpoint confirmed, replay can **write duplicate groups**. Checkpoints/commits and publishing must align consistently.

### 13.2. Exactly-Once Is an End-to-End Property

Having a stateful engine with checkpoints does not guarantee an external API or database sink receives results **exactly once**. Clarify:

~~~text
Source position / snapshot version
    + processing state
    + dedup/change IDs
    + output version / commit
    = consistently recoverable boundary
~~~

One approach writes outputs under **stable output keys**, e.g., `(accountId, minuteStartUtc, reportVersion)`, using upserts or snapshot replacement instead of blind appends. When replayed after a crash, the sink does not create duplicate summary rows.

If output consists of additive **deltas**, idempotency must operate at the **change/delta ID** level so consumers never reapply retried deltas. If output consists of **full new totals**, consumers must **replace**, not add the new total onto the old total.

### 13.3. Late Data and Revisions

With event-time windows, a record occurring at 10:00 might arrive at 10:03. If the 10:00 window was already published, you must:

1. Check allowed lateness or correction policies.
2. Locate/restore sufficient state to update the prior group.
3. Emit a clearly semantic **output revision** or adjustment.
4. Preserve lineage, versions, and audit trails so downstream knows old versions were superseded.
5. Reconcile totals by key, not just grand all-time totals.

Never silently assign late events to processing-time minutes just to avoid retaining state: doing so **alters the business meaning of the report**.

## 14. Choosing a Strategy by Problem Type

| Requirement | Recommended Algorithm/Architecture | Mandatory Verification |
| --- | --- | --- |
| Total all amounts in huge file | Single scan, `long`/`BigDecimal` accumulator | Count, total, overflow, currency |
| Totals by key, small K | Small-state hash aggregation map | Cardinality, memory budget, count/sum |
| Totals by key, pre-sorted input | Group scan, flush on key change | Key ordering, final group, max line length |
| Totals by key, unsorted & large K | External sort or partitioning/spill | Disk budget, merge, no lost/dup rows |
| Exact-K Top-K append-only | Size-K min-heap | Deterministic comparator, tie policy |
| Exact distinct with huge IDs | External sort, partitioning, or state store | Dedup horizon, ID conflicts |
| Join large fact, small dimension | Map dimension, scan fact | Uniqueness, reference version |
| Join two large tables | Sort-merge / partitioned hash join | Cardinality, skew, memory/I/O |
| Streaming windows | Keyed/window state with TTL/checkpoints | Event time, late data/corrections |
| Incremental UPDATE/DELETE | Before/after images, state by business key | Revisions, retractions, replay |
| Approximate accuracy acceptable | Approved sketch structure | Error bounds, bias, false positives |
| Unpausable source, slow sink | Durable broker, in-flight limits | Backpressure, lag, disk capacity |

**There is no single "incremental algorithm" fitting all operations.** Choose designs based on **grain, input ordering, accuracy, mutation patterns, state size, and replayability**.

## 15. Testing and Reconciliation

### 15.1. Test Matrix

| Scenario | Expected Outcome | Bug to Catch |
| --- | --- | --- |
| Five sorted sample payments | 4 groups, count=5, total=290000 | Wrong key or dropped record |
| Final group has one row | Group flushed at EOF | Forgot to emit final group |
| Two records same account & minute | Sum/count merged | Emitting one output row per input |
| A@10:00 appears after B@10:00 | Reports unsorted input | Emitting two wrong A@10:00 totals |
| Same minute, different seconds | Same minuteStartUtc | Grouping by full timestamp |
| Same instant, different offsets | Same UTC group if contracted | Comparing strings instead of Instants |
| CSV with quoted commas | Simple parser rejects or proper parser used | Column misalignment |
| Very long line | Bounded per policy | Unbounded `readLine` allocation |
| Negative/zero amount outside contract | Raises error, no default | Wrong or negative totals |
| Sum exceeds `Long.MAX_VALUE` | Detects overflow | Silent integer wrap-around |
| Input vastly larger than heap | Peak memory stays within budget | `toList` or unbounded map growth |
| K near N | Spill/partition/state store used | Assuming `groupingBy` is always tiny |
| Duplicate eventId | Deduplicated upstream or caught per design | Double counting |
| UPDATE/DELETE | Retracts old, adds new, or full recompute | Adding after-image like INSERT |
| Producer faster than consumer | Bounded queue activates backpressure | Unbounded RAM growth |
| Crash before publish | Prior output intact, staging cleaned/recovered | Exposing incomplete file |
| Checkpoint replay | No lost or duplicated groups | Offset/state/output mismatch |
| Window receives late event | Handled per correction/late policy | Bucketed by processing time |
| Increased parallelism | Correct output and measured peak memory | Races, multiple buffers exceeding budget |

### 15.2. Core Invariants

**Invariant 1 — Count conservation.** Given **five valid, deduplicated payments**, the sum of group counts must equal 5.

**Invariant 2 — Sum conservation.** Within one unit, with no further filtering or adjustment:

\[
\sum_{\text{input}} amountVnd
=\sum_{\text{groups}} totalVnd
=290000.
\]

**Invariant 3 — One result per key.** In the sorted scan algorithm, each `(accountId, minuteStartUtc)` must emit **one final row** per output version; unsorted input must be detected.

**Invariant 4 — Result independent of chunk size.** Under the same snapshot, contract, and proper merging, 100-row buffers vs 10,000-row buffers must produce identical counts/sums even if performance differs.

**Invariant 5 — No double-counting on replay.** An event whose effect is already recorded must not contribute a second time when sources replay; require deduplication or idempotent sinks.

**Invariant 6 — Correct grain and time.** Group A/10:00 differs from A/10:01; timestamps are normalized to UTC before constructing keys.

**Invariant 7 — Measured resource bounds.** Tests with inputs larger than heap must verify **RSS/heap/queues/state/disk** stay within budgeted bounds. A 100-row test does not prove memory-bounded behavior.

**Invariant 8 — Publish only verified results.** On parse failure, disk full, or crash, consumers must never treat staging files as completed output.

### 15.3. Sample Reconciliation Figures

~~~text
Valid input:
    P1 A@10:00 100000
    P2 A@10:00  50000
    P4 A@10:01  30000
    P3 B@10:00  70000
    P5 B@10:01  40000

Output:
    A@10:00 -> count 2, sum 150000
    A@10:01 -> count 1, sum  30000
    B@10:00 -> count 1, sum  70000
    B@10:01 -> count 1, sum  40000

Total:
    count = 2+1+1+1 = 5
    sum   = 150000+30000+70000+40000
          = 290000 VND

Primary state of sorted scan:
    currentKey, currentCount, currentSum
    no List holding all events
    no Map holding all groups
~~~

### 15.4. Operational Metrics

Track:

- **Input:** records/bytes read, schema-invalid records, max record length, read rate.
- **Algorithm:** group count, active cardinality, spill bytes/runs, sort/merge time, key skew.
- **Memory:** live/peak heap, RSS, GC pauses, direct memory, state size, checkpoint bytes.
- **Throttling:** input/output rates, queue depth, in-flight count, consumer lag, p95/p99 latency.
- **Correctness:** duplicate IDs, late events, before/after sums/counts, per-key mismatches, retries/replays.
- **Publishing:** run ID, source snapshot/checksum, rule/schema version, staging/final status, publish latency.

Financial or personal data in staging/spill/logs must follow access control and retention policies; **there is no need to log raw payloads** to prove accumulators ran correctly.

## 16. Applied Exercises

**Exercise 1 — Constant memory.** You only need the sum of 200 million integers. Do you need to read them all into a `List<Long>`?

**Answer:** No. Stream the source sequentially, maintain an appropriate accumulator, and check for overflow; memory for the sum is near \(O(1)\) aside from I/O buffers and the current record.

**Exercise 2 — Many keys.** A source has 200 million rows, each with a distinct key. Does `groupingBy(key, counting())` guarantee a small heap?

**Answer:** No. It could retain roughly 200 million state entries. You need external sort, partitioning/spill, a state backend, or a narrowed problem scope.

**Exercise 3 — Source order.** A file has keys `[A, B, A]`. Why is flushing groups on key change insufficient if order validation is omitted?

**Answer:** It emits two separate A groups, violating one final row per key. Sort properly by key first, or use hash aggregation / partial aggregate merging.

**Exercise 4 — UPDATE.** Prior sum is 150,000; one payment changes from 50,000 → 80,000. Using incremental recomputation, what is the correct new sum?

**Answer:** \(150000-50000+80000=180000\). Requires a reliable before-image or prior state, never adding the after-image as a new event.

**Exercise 5 — Distributed average.** Worker 1 has `sum=300,count=2`, worker 2 has `sum=100,count=1`. What is the final average?

**Answer:** \((300+100)/(2+1)=133{.}333\ldots\), not the unweighted average of the two worker averages.

**Exercise 6 — Distinct.** What is the risk of using a Bloom filter to drop apparently duplicate records in an exact revenue report?

**Answer:** False positives can drop **never-before-seen** valid records, causing missing revenue. Use exact deduplication or durable unique checks if errors are unacceptable.

**Exercise 7 — Streaming window.** An event occurs at 10:00 but arrives at 10:03. Why must you not bucket it into 10:03 when reporting by event time?

**Answer:** Doing so alters the time grain and falsifies the 10:00 minute's result. Apply a late-event/correction policy with appropriate state or backfill.

**Exercise 8 — Backpressure.** A producer generates 12,000 records/sec while the consumer handles 9,000. After 60 seconds without throttling, roughly how much does the backlog grow?

**Answer:** Roughly \(3000\times60=180000\) records. Use bounded queues, slow the source, or buffer in a durable broker while tracking bytes and record counts.

**Exercise 9 — Top-K with ties.** You need the Top 10, yet 50,000 people tie for 10th place. Is a K=10 heap enough to emit everyone tied at that rank?

**Answer:** No. You may need a first pass to find the threshold and a second pass to emit everyone meeting it, or hold tied candidates in state/disk.

**Exercise 10 — Crash while writing.** A job wrote 80% of output before the parser hit an invalid record. Why must the staging file not be treated as a finished report?

**Answer:** Because the remaining 20% was not processed and trailing groups may not be flushed. Publish only after processing, closing, reconciling, and committing succeed.

**Exercise 11 — Strategy selection.** Unsorted data has several million keys and only a 256 MiB heap. Should you run `Files.lines(...).collect(groupingBy(...))`?

**Answer:** No, if cardinality exceeds budget. Consider external sort + group scan, hash partitioning/spill, or a suitable state store; verify disk, file descriptors, memory, and hot groups.

**Exercise 12 — Restart.** After a checkpoint, the source replays an already-processed segment while the sink holds old results. What must stay consistent to prevent double-counting?

**Answer:** Source position/snapshot version, accumulators/keyed state, dedup/replay progress, and output commits or idempotent keys. Checkpointing `sum` in RAM alone does not guarantee end-to-end safety.

---

**Takeaway:** **Incremental processing to avoid retaining the entire input** replaces hoarding records with **sequential scanning + minimal state + timely emission**. Global count/sum can approach \(O(1)\) memory; unsorted group-by takes \(O(K)\) state; exact distinct, sorting, joins, Top-K with ties, and streaming windows additionally require **external sorting, partitioning, state stores, or replay mechanisms**. Sound designs account for **input semantics, keys, precision, heap/RSS memory, backpressure, checkpoints, and reconciliation**, not merely whether code uses a `Stream` or reads line-by-line.
