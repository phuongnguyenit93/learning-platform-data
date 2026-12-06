# Running Independent Data Partitions in Parallel

> **Chapter:** Batch Processing  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joins, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **splitting data into parts**, **parallel processing**, and **merging results**; identify the conditions under which parts are truly independent.
2. Choose partitioning strategies by chunk, file, key, or time suited for `filter`, `map`, `groupBy`, `join`, and aggregations.
3. Write a Java 17 program using `ExecutorService` and `ExecutorCompletionService` to process chunks concurrently while bounding pending work.
4. Keep isolated state per worker, merge partial results safely, and reconcile outputs against a sequential baseline.
5. Recognize risks of race conditions, duplicates/gaps at partition boundaries, wrong ordering, retries, half-written outputs, and resource overload.
6. Measure speedup, load balance, read/write overhead, and choose appropriate worker counts, chunk sizes, and memory bounds.
7. Understand the relationship between single-JVM parallel batching, windowed streaming, and multi-node distributed processing.

## 2. What Does "Independent Data Partitions" Mean?

Suppose a job reads 12 million normalized transactions and computes only total amount and count of `PAID` transactions per customer. Instead of one worker scanning the entire source, we can divide the source into segments and let multiple workers run concurrently:

```mermaid
flowchart TD
    S[(Finite batch source)] --> P["Split non-overlapping chunks / partitions"]
    P --> A["Worker 1: validate, filter, partial aggregate"]
    P --> B["Worker 2: validate, filter, partial aggregate"]
    P --> C["Worker 3: validate, filter, partial aggregate"]
    A --> M["Merge (sum, count) by key"]
    B --> M
    C --> M
    M --> V["Verify and finalize"]
    V --> O[(Committed report sink)]
    A -->|Invalid records| E[(Error/quarantine sink)]
    B -->|Invalid records| E
    C -->|Invalid records| E
```

In this model, **independent** means a worker can process its assigned slice without mutating another worker's temporary state to complete its **local stage**. Local outputs may still share the same `customerId`; they are intentionally combined in the `merge` step.

Therefore distinguish two properties:

- **Independence during local execution:** each worker receives explicit data, uses only private state, and never overwrites another worker's output.
- **Independence in business outcome:** after merging parts per rules, the result must match processing the entire dataset in one pass.

A source already split into multiple files is **not guaranteed** independent: two files may hold the same `paymentId` from retries; one customer may span many files; or a join may need rows from both sides. To parallelize **correctly**, you must establish boundary and merge contracts.

### Short Example

```text
Chunk A: (c-01, 100), (c-02, 50)
Chunk B: (c-01, 40),  (c-03, 20)
```

Worker A returns `{c-01:(100,1), c-02:(50,1)}` and worker B returns `{c-01:(40,1), c-03:(20,1)}`. The merge step adds each `(sum,count)` pair by key:

```text
c-01: (100,1) + (40,1) = (140,2)
c-02: (50,1)
c-03: (20,1)
```

If each worker **overwrote** the summary row for `c-01` in the database with its local partial value, the result would be 100 or 40 depending on who wrote last; that is not a valid merge.

## 3. Core Conditions for Correct Parallelization

Given source `R` split into `P` parts `R_1, R_2, ..., R_P`, the first condition is:

\[
R=R_1\uplus R_2\uplus\cdots\uplus R_P
\]

Here `\uplus` is **multiset union** (preserving multiplicity), because in transaction logs two records with matching amounts are not necessarily duplicates. If business rules require counting each `paymentId` once, verify uniqueness or deduplicate by key across the full source scope.

For a pipeline `F` to be accelerated via partial results, there must exist a merge operator `⊕` and partial state `S` satisfying:

\[
S(R)=S(R_1)\oplus S(R_2)\oplus\cdots\oplus S(R_P).
\]

**Design conditions to verify:**

1. **Coverage without boundary overlap:** each source record is assigned **exactly once** to one part upon snapshot read, unless the contract includes deduplication.
2. **No unintended shared mutable state:** one worker never mutates another worker's accumulator, nor writes to the same sink file/key without a protocol.
3. **Decomposable algorithm:** pure `map` and `filter` are straightforward; `groupBy + sum/count` needs a merge step; `distinct`, `sort`, `limit`, top K, joins, and windows require careful boundary handling.
4. **Identical logical inputs:** same schema, data snapshot, parse rules, timezone, reference versions, and error policy.
5. **Valid merge properties:** for exact sums/counts, merge is associative and commutative; for order-sensitive operations, restore committed ordering.
6. **Whole-job completion or controlled release:** never mark the job successful if one part failed while the sink published totals missing that part.

**Higher speed is never an excuse to skip verification.** If the sequential pass is right while the parallel version drops a chunk or double-adds, both may finish without exceptions while the parallel output is wrong.

## 4. Common Ways to Partition Data

| Partitioning Strategy | Example | Strengths | Risks to Manage |
|---|---|---|---|
| **Chunk by record count** | Every 10,000 rows is a chunk | Easy to implement, balances fairly when per-row cost is uniform | Duplicate IDs across chunks; reading batches with byte limits |
| By file | Each log file is one task | Reuses existing files; per-file retries | Skewed file sizes; may hold overlapping data |
| By offset range | Seekable file or object-storage byte range | Easy assignment and resume | Must not split mid-line/record; explicit open/closed bounds |
| By key | `hash(customerId) mod P` | Same key co-located; aids dedup/aggregate/join | Hot-key skew; rescaling requires changing routing/state |
| By day/window | Events grouped by `businessDate` | Convenient for daily reports | Event time, timezone, late data, overlapping windows |
| By source partition | Kafka partitions, database shards | Matches source storage layout | Source partitions don't imply global independence |
| By estimated cost | Split huge files, merge tiny files | Balances execution duration | Requires stats, scheduling, and progress tracking |

For per-customer aggregation, **row-count chunking** remains valid if each chunk returns partial `(sum,count)` and merges by key. However, if you need "only the latest version of each `paymentId`," splitting by row count and deduping **inside each chunk independently** lets cross-chunk duplicates slip through.

### Range Boundaries

When splitting by offset or time, **half-open** intervals `[start,end)` make non-overlap easy to prove. For example:

```text
Chunk 1: [0, 10000)
Chunk 2: [10000, 20000)
Chunk 3: [20000, 30000)
```

When splitting a **text file**, byte offsets can slice inside a multibyte UTF-8 character or mid-line. Range readers must align to valid record boundaries, handle character encoding, and ensure no line is read twice or skipped. Never assume any arbitrary 10 MB slice is a complete set of lines.

## 5. Distinguishing Task, Chunk, Partition, and Worker

- **Chunk:** finite slice of data assigned at one time, usually capped by row/byte count or other bounds.
- **Task:** concrete unit of work over a chunk: reading, normalizing, filtering, transforming, partial aggregation, and writing temp outputs.
- **Worker:** thread or process executing tasks; one worker can process **many chunks sequentially**.
- **Partition:** data division under a more durable rule such as hash key or date. One partition may contain many chunks.
- **Coordinator/merger:** component tracking tasks, merging partials, and deciding when results qualify for publication.

You do not need 10,000 threads for 10,000 chunks. A pool of, say, **4 workers** can process 10,000 chunks in turn. Spawning threads proportional to record count worsens performance through context switching, stack memory, and disk/external-service contention.

```mermaid
flowchart LR
    Q["Bounded chunk queue"] --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    Q --> W4["Worker 4"]
    W1 --> M["Merger"]
    W2 --> M
    W3 --> M
    W4 --> M
    M --> S[(Sink)]
```

Chunk count and worker count must be tuned **independently**: oversized chunks limit parallelism and raise retry cost; tiny chunks inflate scheduling, serialization, merge, and checkpoint overhead.

## 6. When Can a Transformation Run Independently?

| Stage | Can Process per Chunk? | Condition for Exact Final Result |
|---|---|---|
| `map` / single-record normalization | Usually yes | Deterministic function, uniform rules, no order-dependent side effects |
| Single-record `filter` | Usually yes | Predicate independent of full dataset, same schema and snapshot |
| `groupBy + SUM/COUNT` | Yes, via partials | Merge by identical key, exact `sum/count` addition, no double-counting |
| `AVG` | Yes, with sufficient state | Partials retain `(sum,count)`, never a rounded average alone |
| `MIN/MAX` | Yes on append-only data | Merge min/max; handle nulls/empty sets properly |
| `COUNT(DISTINCT id)` | Yes, yet cannot sum local counts | Union ID sets, partition by ID, or use approved exact/sketch structure |
| `dedup` by `paymentId` | Needs global rules | Same ID can span chunks; needs merge/dedup or ID partitioning |
| Global `sorted` | Needs run merge | Sorting each chunk does not globally sort the source |
| `limit(K)`, `skip(K)` | Usually not independent | Per-chunk limit differs from global limit; requires defined encounter order |
| Global Top K | Local top K then merge | Identical comparator/tie-breaker, finalized scores, no unmerged aggregates |
| `join` | Depends on strategy | Co-partition both sides by key, broadcast small table, or preserve cardinality |
| Time window | Depends on window type | Event time, watermark, state, and late data; sliding/overlapping windows need adjustments |

**Counterexample with `limit`:** input `[PENDING, PAID]` asking for the first `PAID` record. If each chunk keeps one row and merges by task completion order, output could be empty or wrong. Preserve source ordering or design a global selector per published criteria.

## 7. Local Aggregation Followed by Merge

For a report counting only `PAID` payments, a worker returns:

```text
ChunkResult {
  chunkIndex
  recordsScanned
  recordsPaid
  recordsNotPaid
  statsByCustomer: Map<customerId, (sumUsd, count)>
}
```

Advantages of this pattern:

1. Each worker mutates only its own `HashMap`; no synchronization locks per payment.
2. The coordinator receives partials and merges under an explicit rule.
3. Each chunk carries indexes and reconciliation counters, making missing/duplicate chunks easy to spot.
4. On worker failure, the **same chunk** can retry without immediately corrupting committed sinks when commits are properly staged.

With exact arithmetic and matching keys:

\[
(\mathrm{sum}_1,\mathrm{count}_1)\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

This merge is **associative** and **commutative** over valid ranges without overflow. Thus partials can arrive in any order and still yield identical final totals. With `double`, addition order can perturb low-order bits; for exact financial reconciliation, use `BigDecimal` and frozen scale rules.

## 8. Complete Java 17: Fixed Workers, Bounded In-Flight, and Safe Merge

The program below processes **4 chunks** of 3 payments each using up to **3 workers**. Each task reads only its chunk and builds a local `Map`. The coordinator thread is the sole updater of shared results.

Example contract:

- Input is a logically immutable `List`, simulating a finite batch snapshot.
- Every `paymentId` is unique in the source; the example omits cross-chunk dedup.
- Only `PAID` counts toward revenue. `PENDING` records are validated yet do not contribute.
- Money uses `BigDecimal` at scale **2**, currency **USD**, non-negative.
- Output is `sumUsd` and `count` per `customerId`, independent of encounter order.
- If any task fails, **no sink write occurs**; the job raises an error without publishing partial totals.

Save as `ParallelBatchExample.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ParallelBatchExample {
    enum Status { PAID, PENDING, FAILED }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats merge(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    record ChunkResult(
        int chunkIndex,
        int scanned,
        int paid,
        int notPaid,
        Map<String, Stats> perCustomer
    ) {}

    record Summary(
        int scanned,
        int paid,
        int notPaid,
        Map<String, Stats> perCustomer
    ) {}

    static void validate(Payment payment) {
        Objects.requireNonNull(payment, "payment");
        if (payment.paymentId() == null
                || payment.paymentId().isBlank()
                || payment.customerId() == null
                || payment.customerId().isBlank()
                || payment.status() == null
                || payment.amountUsd() == null
                || payment.amountUsd().signum() < 0
                || payment.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    // Purely local task: never mutates shared state.
    static ChunkResult processChunk(
            int chunkIndex, List<Payment> rows) {
        Map<String, Stats> local = new HashMap<>();
        int paid = 0;
        int notPaid = 0;
        for (Payment payment : rows) {
            if (Thread.currentThread().isInterrupted()) {
                throw new IllegalStateException("CHUNK_INTERRUPTED");
            }
            validate(payment);
            if (payment.status() == Status.PAID) {
                paid = Math.addExact(paid, 1);
                local.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1),
                    Stats::merge
                );
            } else {
                notPaid = Math.addExact(notPaid, 1);
            }
        }
        return new ChunkResult(
            chunkIndex,
            rows.size(),
            paid,
            notPaid,
            Map.copyOf(local)
        );
    }

    // Only the coordinator thread accesses this shared accumulator.
    static final class Accumulator {
        private final Map<String, Stats> merged = new HashMap<>();
        private int scanned;
        private int paid;
        private int notPaid;

        void accept(ChunkResult chunk) {
            scanned = Math.addExact(scanned, chunk.scanned());
            paid = Math.addExact(paid, chunk.paid());
            notPaid = Math.addExact(notPaid, chunk.notPaid());
            chunk.perCustomer().forEach((customerId, stats) ->
                merged.merge(customerId, stats, Stats::merge)
            );
        }

        Summary snapshot() {
            return new Summary(
                scanned, paid, notPaid, Map.copyOf(merged)
            );
        }
    }

    static Summary parallelBatch(
            List<Payment> input,
            int rowsPerChunk,
            int workerCount,
            int maxInFlight
    ) throws Exception {
        Objects.requireNonNull(input, "input");
        if (rowsPerChunk <= 0 || workerCount <= 0
                || maxInFlight <= 0) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }

        ExecutorService pool =
            Executors.newFixedThreadPool(workerCount);
        ExecutorCompletionService<ChunkResult> completed =
            new ExecutorCompletionService<>(pool);
        Accumulator accumulator = new Accumulator();
        int inFlight = 0;
        int chunkIndex = 0;

        try {
            for (int from = 0; from < input.size();) {
                // Never queue unbounded tasks into the thread pool.
                if (inFlight == maxInFlight) {
                    accumulator.accept(completed.take().get());
                    inFlight--;
                }

                int to = from + Math.min(
                    rowsPerChunk, input.size() - from);
                List<Payment> chunk = List.copyOf(
                    input.subList(from, to)
                );
                int id = chunkIndex++;

                completed.submit(() -> processChunk(id, chunk));
                inFlight++;
                from = to;
            }

            while (inFlight > 0) {
                accumulator.accept(completed.take().get());
                inFlight--;
            }
            return accumulator.snapshot();
        } finally {
            // On failure, request cancellation of remaining tasks.
            // Production systems also need deadlines and awaitTermination.
            pool.shutdownNow();
        }
    }

    static Summary sequential(List<Payment> input) {
        Accumulator accumulator = new Accumulator();
        accumulator.accept(processChunk(0, input));
        return accumulator.snapshot();
    }

    public static void main(String[] args) throws Exception {
        List<Payment> input = List.of(
            new Payment("p-01", "c-01", Status.PAID,
                new BigDecimal("100.00")),
            new Payment("p-02", "c-02", Status.PAID,
                new BigDecimal("50.00")),
            new Payment("p-03", "c-01", Status.PENDING,
                new BigDecimal("999.00")),
            new Payment("p-04", "c-01", Status.PAID,
                new BigDecimal("40.00")),
            new Payment("p-05", "c-02", Status.PAID,
                new BigDecimal("15.00")),
            new Payment("p-06", "c-03", Status.PAID,
                new BigDecimal("20.00")),
            new Payment("p-07", "c-01", Status.PAID,
                new BigDecimal("10.00")),
            new Payment("p-08", "c-03", Status.PENDING,
                new BigDecimal("100.00")),
            new Payment("p-09", "c-02", Status.PAID,
                new BigDecimal("35.00")),
            new Payment("p-10", "c-03", Status.PAID,
                new BigDecimal("60.00")),
            new Payment("p-11", "c-01", Status.PAID,
                new BigDecimal("30.00")),
            new Payment("p-12", "c-03", Status.PAID,
                new BigDecimal("20.00"))
        );

        Summary parallel = parallelBatch(input, 3, 3, 3);
        Summary baseline = sequential(input);
        if (!parallel.equals(baseline)) {
            throw new AssertionError("PARALLEL_RESULT_MISMATCH");
        }
        if (parallel.scanned() != 12 || parallel.paid() != 10
                || parallel.notPaid() != 2) {
            throw new AssertionError("COUNTS_MISMATCH");
        }

        System.out.println(
            "Scanned=" + parallel.scanned()
            + " Paid=" + parallel.paid()
            + " NotPaid=" + parallel.notPaid()
        );
        new TreeMap<>(parallel.perCustomer())
            .forEach((customerId, stats) ->
                System.out.println(
                    customerId
                    + " sum=" + stats.sum().toPlainString()
                    + " count=" + stats.count()
                )
            );
        System.out.println("Matches sequential: true");
    }
}
```

Expected output:

```text
Scanned=12 Paid=10 NotPaid=2
c-01 sum=180.00 count=4
c-02 sum=100.00 count=3
c-03 sum=100.00 count=3
Matches sequential: true
```

### Design Explanation

1. `Executors.newFixedThreadPool(workerCount)` bounds worker threads, yet **does not bound submitted tasks** if `submit` is called unchecked. The loop explicitly keeps `inFlight <= maxInFlight`, bounding task/chunk backlog.
2. `List.copyOf(subList(...))` creates an isolated chunk snapshot for the demo. It shields workers from source mutations while consuming reference memory that should be budgeted.
3. `processChunk` creates only a local `Map`. `HashMap` is not thread-safe, yet each map is created and owned by a single task, so no two workers ever touch the same map.
4. `ChunkResult` is returned after task completion holding `Map.copyOf(local)`; the coordinator only merges its values without mutating worker maps.
5. `ExecutorCompletionService` delivers results in **completion order**, not chunk order. This is valid because `(sum,count)` merging is exact and order-independent.
6. `Accumulator` is invoked solely by the **coordinator thread** after `take().get()`, so no `ConcurrentHashMap` is needed to accumulate totals. `Stats` is an immutable `record`.
7. If a task throws, `Future.get()` throws `ExecutionException`, the method returns no `Summary`, and `finally` cancels remaining tasks. This implements a **fail-whole-job** policy.
8. `TreeMap` is used solely for **display** so output rows sort deterministically by `customerId`, independent of completion or `HashMap` iteration order.
9. `sequential` applies the same partial logic over the whole input as a crucial baseline oracle. In real testing, add an independent oracle or hand-computed expected values to catch shared bugs across both variants.

### Limitations of the Example

The example uses a pre-loaded `List` holding a tiny source. For large real files, **stream chunks from `BufferedReader` or a cursor and submit incrementally**, never calling `collect(toList())` over millions of rows upfront. You also need timeouts, cancellation handling, `awaitTermination`, proper `InterruptedException` handling, and sink checkpoint/commit protocols. `shutdownNow()` only requests interruption; it **does not guarantee immediate task termination**.

Furthermore, `Accumulator` still holds a `Map` across all customer keys, so memory scales with distinct key count `U`. If `U` is huge, use spill/partitioned aggregation or a state store; bounding worker count alone does not cap result map size.

## 9. Why Not Share a Mutable `HashMap` Across Workers?

An error-prone approach:

```java
// UNSAFE: multiple workers mutate the same HashMap.
Map<String, BigDecimal> totals = new HashMap<>();
payments.parallelStream().forEach(payment -> {
    totals.merge(
        payment.customerId(),
        payment.amountUsd(),
        BigDecimal::add
    );
});
```

`HashMap` is not designed for concurrent unsynchronized writes. It causes lost updates, corrupted state, or scheduling-dependent non-determinism. Swapping `HashMap` for `ConcurrentHashMap` solves part of the synchronization issue, yet **does not guarantee** business correctness when multiple values must update atomically together or when enrichment/sink writes cause side effects.

### Three Safe Design Directions

| Approach | How It Works | Best Suited For |
|---|---|---|
| **Thread confinement + merge** | Each task keeps its own map and returns partial; coordinator merges | Clear, easy to verify, fits mergeable aggregates |
| Keyed partitioning | Same key always routes to the same worker/state owner | Per-key dedup/updates, preserving per-key ordering |
| Shared concurrent structure | Thread-safe collector/concurrent data structure per contract | When updates are genuinely atomic/thread-safe and contention/related state are evaluated |

With Java Streams, `parallelStream()` does not mean "put side effects inside `forEach`." Keep `map` and `filter` side-effect-free on shared state, and choose collectors with thread-safety contracts. `Collectors.groupingByConcurrent` has its own semantics and caveats; it neither guarantees encounter order nor replaces stateful algorithms.

**Never turn order into a race accident:** if business logic picks the first record by `paymentId` or first occurrence in a file, preserve source sequence/ordinal explicitly. Never let "whichever worker finishes first" act as unintentional first-wins.

## 10. Merging Results with Cross-Chunk Dependencies

### `SUM` and `COUNT`

Per-`customerId` partials add cleanly by key as shown. `AVG` should pass `(sum,count)` and divide **only after merging**:

```java
BigDecimal average = stats.sum().divide(
    BigDecimal.valueOf(stats.count()),
    2,
    RoundingMode.HALF_UP
);
```

Compute only when `count > 0`, with `RoundingMode` fixed by contract. Never average per-worker averages if worker record counts differ.

### `COUNT(DISTINCT)`

Suppose chunk A has `paymentId={p-01,p-02}` and chunk B has `{p-02,p-03}`. Both local distinct counts are 2, yet global unique IDs are 3, not 4. You must union ID `Set`s, co-partition uniformly by ID, or use an exact global algorithm. If using approximate sketches, document error tolerances explicitly.

### `MIN/MAX`

On append-only data, merge partial mins/maxes. If source rows can later be updated or deleted after publishing aggregates, retaining only one extreme is insufficient to find the next extreme; you need indexes, extra state, or rebuilds.

### Top K

If each record's score is final under a total comparator, each chunk can extract **local top K** and the coordinator selects **global top K** from local candidates. Conversely, to pick top K **customers by total revenue**, you must merge customer totals **before** selecting top K; per-chunk top K transactions cannot answer that.

### Sort and Limit

Global `sorted` is not equal to arbitrarily concatenating sorted chunks; you must **merge via comparator** for global order. Per-chunk `limit(K)` concatenated is likewise unequal to global `limit(K)` when encounter order matters.

### Joins

To join with a customer table on `customerId`, share an immutable reference snapshot (if small enough) or partition **both sides** by the same key. If a worker holds orders without matching customer data, the join is not independent. For outer joins or 1-to-many joins, preserve `NULL`s and cardinality without dropping or multiplying rows erroneously.

## 11. Bounded Concurrency and Backpressure

Suppose a worker takes 200 ms per chunk and there are 4 workers. If the coordinator pushes 100,000 chunks into an unbounded queue in seconds, queued chunks can consume huge RAM before workers catch up.

Distinguish:

- **Worker count:** tasks that can truly run simultaneously.
- **Max in-flight:** total submitted tasks not yet collected by the coordinator, including both running and queued tasks.
- **Chunk size:** rows/bytes held per task.
- **Input read rate:** speed of creating chunks.
- **Sink/merge rate:** speed of consuming worker outputs and persisting externally.

A rough bound when each chunk holds at most `B` data bytes and `Q` chunks are in flight:

\[
\text{chunkMemory}\lesssim Q\times B
\]

This covers chunk payloads only, excluding partial maps, merged outputs, I/O buffers, Java object overhead, and other queues. If you bound only **row count** while individual rows carry massive strings, this estimate breaks down; bound bytes and record sizes too.

### True Backpressure

When `inFlight == maxInFlight`, the coordinator **stops reading/submitting new chunks** until a completed result drains. That is backpressure: the source slows down to match downstream capacity.

Production systems can use `ThreadPoolExecutor` with a **bounded** queue, a `Semaphore` guarding submission, or reactive/pull-based pipelines. Calling `Executors.newFixedThreadPool` and submitting blindly is insufficient because its default queue is unbounded.

With parallel I/O, also bound **connections**, open file descriptors, API rate limits, request bytes, retries, and data queued for sink writes. Four workers × 100 req/s can breach external service quotas despite having only four threads.

## 12. Choosing Worker Count: CPU-Bound vs. I/O-Bound

There is no single "right" worker count for all pipelines.

| Stage Profile | Symptoms | Tuning Direction |
|---|---|---|
| CPU-bound: heavy parsing, hashing, transforms, compression | CPU near saturation, low I/O wait | Start near available CPU cores; measure contention/GC |
| I/O-bound: reading files, DB queries, remote lookups | Threads spend most time waiting on I/O | Concurrency may exceed core count, respecting external quotas |
| Memory-bound: huge group maps, heavy allocation | High GC/paging, heap spikes | Shrink chunks/in-flight, partial aggregates, spill; adding threads hurts |
| Disk-bound: reading/writing many large files | Disk throughput/latency saturated | Limit concurrent I/O; check merge/spill and locality |
| Skew: a few very hot chunks/keys | One worker trails long after others finish | Split tasks fairly; salt/split hot keys when merge allows |
| Sink-bound: slow DB/API writes | Queue grows behind workers | Backpressure, batch writes, cap connections and commits |

For a CPU-bound job saturating cores, adding workers can **reduce** throughput due to context switching and memory allocation pressure. For I/O-bound jobs, higher concurrency boosts throughput until source/sink limits hit.

### Speedup Limits

If a fraction `f` of work is strictly sequential, maximum speedup under Amdahl's law with `P` workers is:

\[
\operatorname{Speedup}(P)
\le
\frac{1}{f+\frac{1-f}{P}}.
\]

Suppose 20% of time is sequential read/merge/commit (`f=0.2`) and 80% is parallelizable. With 4 workers:

\[
\frac{1}{0.2+0.8/4}=2.5.
\]

Even in an idealized zero-overhead model, 4 workers yield at most **2.5×**, never automatically 4×. Real systems also pay scheduling, serialization, GC, shuffle, retry, and resource contention overheads.

### Chunk Size Is a Trade-Off

- Small chunks: easier load balancing and cheaper retries, yet higher task/merge overhead and more partials.
- Large chunks: lower overhead, yet less parallelism, higher RAM, and costlier retries.
- Skewed chunks: equal row counts can still take wildly different times due to huge records, hot keys, or slow lookups.

Benchmark multiple `(chunkSize, workerCount)` pairs on the same snapshot and contract instead of picking parameters solely from `Runtime.availableProcessors()`.

## 13. Hot Keys, Data Skew, and Load Balancing

Suppose 40% of payments belong to `customerId=c-01`. Partitioning directly via `hash(customerId) mod P` overloads one worker while others sit idle.

### Common Mitigations

1. **Row-based chunking** when local work is independent and supports partial aggregation. Key `c-01` spans many chunks and merges `(sum,count)` afterward.
2. **Controlled salting:** split a hot key across `(customerId, shardId)` and merge back to `customerId`. Valid only when the aggregation supports it without breaking order or idempotency.
3. **Work stealing / dynamic scheduling:** workers pull the next task upon finishing rather than statically pinning tiny chunks.
4. **Range-splitting large files:** keep single workers from getting stuck on one giant file while preserving record boundaries and snapshots.
5. **Measure skew and task duration:** tune from real metrics, not raw byte totals alone.

In particular, when an algorithm needs **a single owner per key** for stateful updates, arbitrarily routing the same key to multiple workers causes races. Choose between key-partitioned execution (accepting potential skew) and a multi-tier partial/merge design with an explicit protocol.

## 14. Preserving Ordering and Determinism in Parallel Runs

`ExecutorCompletionService` yields results in completion order. If chunk 3 finishes faster than chunk 1, the coordinator gets chunk 3 first.

For per-key `BigDecimal` sums, that leaves the final numeric result intact when additions follow contract. Yet for **preserving source order in output files**, **keeping first record**, **limit**, or **ordered notifications**, completion scheduling can alter outputs.

### When Output Must Be Ordered

Tag each record/partial with `chunkIndex`, `sourceOrdinal`, or source offset, then:

1. Workers finish and return results with their index.
2. Coordinator buffers early-finishing chunks in a **bounded** reorder buffer.
3. Emit chunks strictly in expected sequence order; wait for missing chunks or apply timeouts.
4. Release buffer slots once chunks emit/commit.

**Never assume** a reorder buffer can grow unboundedly if one straggler chunk stalls while thousands of later chunks finish. Cap in-flight tasks, buffered result size, and straggler handling.

### Comparing Results and Ordering

| Output Contract | Proper Comparison Method |
|---|---|
| Keyed summary table, row order irrelevant | Compare `Map<Key,Stats>` by keys and values |
| Canonical report file for checksums | Sort keys, standardize number/time formatting and newlines before comparing |
| Event stream in exact source order | Compare `sourceOrdinal`/offset, never completion order |
| Top K with tied scores | Use comparator with deterministic ID tie-breaker |
| Many-to-one join | Compare row counts, keys, and joined values; check order if contracted |

With `double` floating point, parallel additions group differently and can diverge in the last bits; when monetary reports must match down to the cent, use `BigDecimal` or integer minor units instead of setting sloppy tolerances.

## 15. Single-Chunk Failures and Never Publishing Partial Results

In the example program, one failed task makes `Future.get()` throw, the coordinator returns no summary, and no sink write occurs. That is safe for **all-or-nothing** batch reporting.

In production systems, distinguish:

| Error Type | Examples | Policy |
|---|---|---|
| Invalid data | Malformed amount, missing ID, bad timestamp | Reject/quarantine with error code; reject scope per contract |
| Transient error | Network flakiness, `503` service, I/O timeout | Bounded retry with backoff, never infinite loops |
| Resource error | OOM, disk full, queue saturation | Shed load / fail safely, never publish incomplete totals |
| Code bug | `NullPointerException`, broken merge logic | Fail job, investigate, verify before rerunning |
| Hung task | Remote lookup without timeout | Deadlines, cancel, recover, or requeue |
| Partial sink write | Some chunks wrote while another failed | Staging/transactions/versioned publish and idempotency |

### Two-Phase Publish Pattern

```mermaid
flowchart TD
    S[(Input snapshot)] --> T["Parallel tasks"]
    T --> P[(Staging keyed by jobId/chunkId)]
    P --> V{"All tasks, checksums & reconciliation pass?"}
    V -->|No| F["Fail/Retry or hold staging for investigation"]
    V -->|Yes| C["Commit / publish new version"]
    C --> O[(Active published report)]
```

One strategy has each task write partials into staging keyed by `(jobId,chunkId,attemptId)`, with the coordinator selecting **one accepted attempt** per chunk and publishing final output only once all chunks succeed. Never merge both old and new attempts covering the same data slice.

If the sink executes `UPDATE total = total + partialSum` and a chunk retries, totals double. Switch to idempotent upserts or transactional contribution tracking per system requirements.

## 16. Retries, Checkpoints, and Idempotency in Parallel Batches

### Every Chunk Needs a Stable Identity

A `chunkId` can derive from `jobId`, `sourceSnapshotId`, and the defined record/file/partition range. On retry, that chunk still represents the **exact same dataset**, not a brand-new chunk inflating row totals.

A checkpointing system typically stores:

- Defined source snapshot or bounds.
- Chunk list and statuses `PENDING/RUNNING/SUCCEEDED/FAILED`.
- Accepted attempt/version per chunk.
- Partial identifier/checksum and counts of rows read, valid, and rejected.
- Committed merge/output version.

### Never Check Success Just by "Loop Finished"

A job may have dispatched every chunk while a `Future` is still running or failed. Publish results only once all expected chunks hold valid success statuses, merged once, and reconciled.

### Breaking Exactly-Once into Provable Parts

1. **Exactly-once ownership:** each source record belongs to one chunk under the snapshot.
2. **Idempotent task results:** retrying a chunk never doubles its effective contribution.
3. **Exactly-once merge/commit:** coordinator accepts one valid partial per chunk and final output commits consistently.
4. **Consumer semantics:** downstream never treats multiple snapshots of the same period as new transactions.

A pipeline can execute tasks **at least once** yet produce zero duplicate business counts thanks to idempotency. Never claim "end-to-end exactly-once" without verifying source, state, sink, and commit protocol.

## 17. Parallel Batch, Streaming, and Distributed Processing

| Criterion | Single-JVM Parallel Batch | Streaming | Distributed Processing |
|---|---|---|---|
| Input | Finite set, files/snapshots/chunks | Continuous stream, offsets and windows | Many shards/files and workers across nodes |
| Processing unit | Bounded chunk tasks | Events, micro-batches, or windows | Partitioned tasks, shuffles, stages |
| State | Local maps, coordinator merge | Keyed/window state, TTL, watermarks | Distributed state stores, network shuffles |
| Ordering | Attach `chunkIndex`/ordinal if needed | Per-partition/key/event-time order | No default global ordering |
| Failures | Retry chunk/process | Replay events, checkpoints | Node/task retries, duplicate attempts |
| Bottlenecks | Single-host CPU, heap, disk, sink | Backpressure, state size, lateness | Network, skew, shuffle, disk, cluster quotas |

Running `parallelStream()` on one machine **does not turn** a program into a distributed system. It provides no cross-machine shuffling, durable state, checkpoints, or node-failure handling.

Micro-batch streaming also splits data into parts, yet differs from finite batches because it **lacks a natural end** and must handle event-time windows, watermarks, late data, updates, and retractions. A late record can alter an already-emitted window rather than merely adding to a batch chunk.

In distributed setups, the same `customerId` can live on multiple nodes; aggregating requires shipping partials to a merge point by key or equivalent routing. Quotas and concurrency must be budgeted **cluster-wide**, not per worker: 20 nodes × 8 concurrent lookups create 160 in-flight requests against one service.

## 18. Benchmarking and Resource Planning

### Suggested Observability Metrics

| Metric | Question Answered |
|---|---|
| `recordsRead`, `recordsValid`, `recordsRejected` | Was every record classified exactly once? |
| `chunkCount`, `chunkSizeBytes` | Are chunks oversized, tiny, or skewed? |
| `activeWorkers`, `inFlightTasks`, `queueDepth` | Are concurrency and backpressure limits holding? |
| `taskLatencyP50/P95/P99`, `longestTaskLatency` | Are skew or stragglers stretching job duration? |
| `partialRows`, `mergeOperations`, `mergeLatency` | Is merging becoming a bottleneck? |
| `heapUsed`, `GC pause`, `spillBytes` | Are chunk/state memory limits holding? |
| `sourceReadBytes/s`, `sinkWriteBytes/s` | Are source or sink saturated? |
| `retries`, `failedChunks`, `duplicateAttempts` | Are errors/replays inflating work? |
| `recordsAfterFilter` and `sumGroupCounts` | Do aggregated counts cover all eligible records? |
| `outputChecksum` and `groupMismatchCount` | Do parallel outputs match oracle/prior baselines? |

Benchmark on the **same snapshot, same parse/filter rules, and stable hardware**. Vary `workerCount=1,2,4,...` and `rowsPerChunk`. Measure **end-to-end time through committed output**, not merely worker compute time excluding merges and sink writes.

### Performance Does Not Scale Linearly Forever

If the source sits on one slow disk, extra workers contend on I/O and slow the job down. If chunks hold only three rows, scheduling overhead outweighs actual compute. If merging builds huge `Map`s, adding workers multiplies concurrent partials and GC pressure.

Good tuning comes from **measurement and reconciliation**, not blind formulas like "threads = 2 × CPU cores."

## 19. Correctness and Fault-Tolerance Test Suite

| Test Case | Data / Condition | Expected Outcome |
|---|---|---|
| Empty input | `[]` | Zero tasks, empty map and 0 counts |
| Smaller than chunk | 2 records, chunk size 10 | One task, zero dropped records |
| Indivisible by chunk size | 10 records, chunk size 3 | Final 1-record chunk still processed |
| Exact multiple | 12 records, chunk size 3 | Four chunks, no trailing empty chunk |
| Customer spans chunks | `c-01` across 4 chunks | Merged under one key with exact `sum/count` |
| Out-of-order completion | Delay one task artificially | Same final totals as sequential; order per contract |
| `workerCount=1` vs 2/3/4 | Same snapshot | Identical `Summary` |
| `maxInFlight=1` vs 3 | Same snapshot | Unchanged output; queue stays bounded |
| `PENDING` record | Valid yet ineligible | Increments `notPaid`, adds no revenue |
| Bad amount scale/null | Task throws | Never publishes output as succeeded |
| Same `paymentId` across chunks | Source replay | Detected or handled by global dedup |
| Hot key / skewed chunks | One worker takes far longer | Skew metric rises, job does not OOM |
| Mid-run task failure | Exception in chunk 2 | Coordinator returns no successful summary |
| Chunk retry | Partial delivered twice | Merged/committed only once |
| Sink writes then times out | Publish retries | No duplicates under idempotency rules |
| Cross-chunk `COUNT(DISTINCT)` | ID spans two chunks | Never erroneously adds local distinct counts |
| Multi-row join on same key | One-to-many relation | Preserves exact contracted cardinality |
| Mixed timezone formats | Business day across workers | Uses identical `ZoneId` and event time |
| Multi-file output | Outputs from independent tasks | Publishes only when complete with manifest and checksum |

### Reconciliation Invariants

In the example without rejections or dedup:

\[
\mathrm{recordsScanned}=\mathrm{recordsPaid}+\mathrm{recordsNotPaid}.
\]

And when every `PAID` payment belongs to exactly one customer:

\[
\sum_{k}\mathrm{groupCount}[k]=\mathrm{recordsPaid}.
\]

For the 12 sample payments: `12 = 10 + 2`, 3 groups, and `4 + 3 + 3 = 10`. Group totals sum to `180.00 + 100.00 + 100.00 = 380.00 USD`.

When validation errors exist, add `recordsRejected` at the published boundary. When dedup exists, distinguish source rows from unique payments. Never blindly assert `recordsRead == sum(groupCount)` when pipelines filter or deduplicate.

### Property-Based / Metamorphic Testing

For a valid source `R` and aggregate `F`, try different non-overlapping chunkings of `R`:

\[
F(R)=\operatorname{merge}\big(F(R_1),F(R_2),\ldots,F(R_P)\big).
\]

Varying chunk sizes, worker counts, completion orders, and merge trees must yield identical business values **when merging is truly associative and commutative**. Do not only compare two variants sharing the same helpers—maintain a small hand-computed oracle and check every key.

## 20. Mistakes to Avoid

| Mistake | Consequence | Avoidance |
|---|---|---|
| Submitting millions of tasks into unbounded pool queue | Heap growth, GC/OOM | `maxInFlight` and bounded queues |
| Mutating shared `HashMap` inside `parallelStream().forEach` | Races / lost updates | Private partial state + merge |
| Chunking by rows while deduping per chunk | Cross-chunk duplicate IDs leak through | Global dedup or ID partitioning |
| Workers overwriting per-`customerId` totals | Last-writer-wins drops contributions | Merge `sum/count` via coordinator/transaction |
| Writing only fast chunks' results | Drops slow chunks' data | Await all tasks and publish safely |
| Running `limit` or `sorted` per chunk and concatenating | Violates global semantics | Global merge/selection with comparator and order |
| Averaging per-chunk averages | Wrong whenever chunk counts differ | Retain `sum` and `count` |
| Using `double` for exact money reconciliation | Perturbed by addition order | `BigDecimal` and contracted rounding |
| Adding workers when disk/source/sink is saturated | Contention and higher latency | Profile bottleneck then tune |
| Adding retried chunk as a new partial | Double-counting | `chunkId` + attempt/version + idempotent commit |
| Assuming `shutdownNow` stops tasks instantly | Lingering background writes | Timeouts, interrupt handling, `awaitTermination` |
| Emitting in completion order instead of input order | Shifting output order | `chunkIndex`/ordinal and bounded reordering |
| Mutating source while splitting | Workers see different snapshots | Snapshot isolation / source versioning |
| Not measuring rejections/quarantine | Bad records vanish silently | Separate error path and per-stage reconciliation |

## 21. Safe Implementation Workflow

1. **Lock data contract:** source snapshot, record identity, group keys, filters, error handling, ordering requirements.
2. **Prove partitioning:** chunks/partitions cover source with non-overlapping bounds; account for cross-chunk dependencies.
3. **Design partial state:** retain only what merges need, e.g., `(sum,count)`; design extra structures for distinct/joins/top K.
4. **Implement sequential baseline:** test with small hand-computed dataset as oracle.
5. **Isolate worker state from coordinator state:** tasks mutate only local state or owned keyed state.
6. **Set bounds:** workers, bytes/rows per chunk, in-flight limit, queues, RAM, I/O, connections, timeouts.
7. **Define failure & retry:** chunk ID, snapshot, attempt, timeouts, checkpoints, partial staging, and publish/commit.
8. **Verify correctness:** test varied splits and schedules, comparing keys, counts, and order; inject duplicates and errors.
9. **Benchmark realistic load:** CPU, GC, disk, skew, queues, merge, end-to-end throughput.
10. **Increase concurrency only when beneficial:** tune via metrics without altering business semantics.

Your design should answer: **"Which task owns a record, which worker owns its state, which partial gets merged, how do failures retry, and what proves completeness?"**

## 22. Practice Exercises

**Exercise 1 — Partitioning simulation.** Given 13 payments, split with chunk size 5. List the three `[start,end)` intervals, record counts per chunk, and prove every record appears once. Repeat with chunk size 3 and verify final totals match.

**Exercise 2 — Java 17 speedup.** Extend `ParallelBatchExample` to generate 100,000 valid payments across 1,000 customers. Run `workerCount=1,2,4` and `rowsPerChunk=100,1000,10000`, validating against baseline and timing `parallelBatch`.

**Exercise 3 — Cross-chunk dedup.** `paymentId=p-10` appears at the end of chunk A and start of chunk B due to retries. Design global dedup or ID partitioning to avoid double-counting. Explain why `distinct()` inside each worker is insufficient.

**Exercise 4 — Order dependency.** A pipeline must retain the **first event in encounter order** per `orderId`. When chunks complete out of order, what is required to pick the true first record? Design `sourceOrdinal` metadata and keyed merge.

**Exercise 5 — Retries and sink.** Chunk 7 writes its partial to the database and the worker dies before checkpointing. The coordinator reruns chunk 7 and receives a second partial. Design `jobId/chunkId/attemptId` and commit logic so only one partial merges. Contrast upserting absolute totals vs. idempotent deltas.

**Exercise 6 — Skew.** 60% of transactions belong to one customer; under `hash(customerId) mod 4`, which worker becomes the bottleneck? Propose local partial aggregation, two-level salting + merge, or dynamic scheduling, stating assumptions ensuring accuracy.

**Exercise 7 — CPU-bound vs. I/O-bound.** A job reads 8 large files, parses/normalizes, and enriches via an external API capped at 50 requests/second. Pick separate bounds for workers, `maxInFlight`, batch size, and rate limiter; explain why adding threads fails once the API hits quota.

**Exercise 8 — Reconciliation with errors.** A 1,000-row source holds 950 valid rows, 30 malformed rows, and 20 duplicate IDs; of the 950 valid rows, 600 are `PAID`. Define validation/dedup/filter boundaries to write exact reconciliation equations without double-counting or double-subtracting any group.

### Key Takeaways

**Running independent data partitions in parallel is safe only when each slice's scope is explicit, workers never contend on state, and merging preserves whole-source semantics.** In Java, cap workers and in-flight tasks, compute private `(sum,count)` partials, and merge with verification. More workers do not automatically guarantee speed or correctness: control memory, I/O, skew, ordering, retries, checkpoints, and output publication. Always verify per-group values and counts against a sequential baseline before tuning performance.
