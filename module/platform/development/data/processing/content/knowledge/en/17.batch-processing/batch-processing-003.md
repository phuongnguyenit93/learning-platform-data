# Splitting Jobs into Stages and Record Chunks

In a **DATA_PROCESSING** system, *batch processing* typically has to read a finite dataset, normalize, filter, transform, deduplicate, join with reference data, group, and aggregate before publishing results. Putting everything inside one huge loop may work for 100 records, yet becomes hard to manage when handling 100 million records, recovering from failures, or distributing work across multiple workers.

Two foundational techniques are **splitting the job into stages with dedicated contracts** (*stages*) and **splitting the dataset into record groups for piece-by-piece processing** (*chunks*, *batches*, *partitions*). They answer two different questions:

- **Splitting into stages:** What does each stage receive, what transformation does it perform, what output does it produce, and when is it considered complete?
- **Splitting into record groups:** How many records does one execution unit process, by what criteria are they grouped, how is load balanced, and how is a failed part recovered?

This lesson in the **Batch Processing** chapter designs an auditable batch pipeline illustrated with **Java Collections and the Stream API**, then extends it to state storage, time windows, backpressure, retries, distributed execution, and result verification. The goal is not only higher speed, but preserving **data correctness, semantic correctness, scope correctness, and commit correctness**.

## 1. Distinguishing Stage, Task, Chunk, Partition, and Run

These terms are often used interchangeably, but carry distinct technical meanings.

| Concept | Unit Being Divided | Example | What Not to Assume |
|---|---|---|---|
| **Stage** | A function or data dependency boundary | Validate, transform, join, aggregate | A stage does not necessarily have only one worker |
| **Task** | An execution unit assigned by a scheduler to a worker | Process chunk 07 in the validate stage | A task is not necessarily a new stage |
| **Chunk** | A finite slice of the dataset | 10,000 lines of an input file | A chunk is not necessarily a business key group |
| **Partition** | A data range divided by a rule | `region=VN`, ID range, hash key | One partition can contain many chunks |
| **Batch run** | One full execution with a specific snapshot and configuration | Run `daily-2026-11-29-v1` | One run can include many stages, tasks, and chunks |
| **Micro-batch** | Small finite batch formed from a continuous source | Process events received within 30 seconds | Not automatically synonymous with an event-time window |

For example, a run can have three stages `VALIDATE → ENRICH → AGGREGATE`. The VALIDATE stage may split into 20 tasks, each reading a 50,000-row chunk. The AGGREGATE stage may run 8 tasks keyed by region. Thus one run consists of **multiple stages**, and each stage can consist of **multiple units of work**.

### Finite Input Does Not Mean Source Data Is Always Immutable

A batch only has clear meaning when the input scope is defined: a frozen file, a DB snapshot, a broker offset range, or a time interval with a cutoff. If the source keeps mutating while chunks are split, two tasks may see two different versions of the same data. **Determining the snapshot is a prerequisite before planning work division.**

## 2. Why Split a Pipeline into Stages?

An illustrative business pipeline processing transaction lines:

~~~mermaid
flowchart TD
    A[Freeze snapshot scope and manifest] --> B[Read and parse source]
    B --> C[Validate schema, identity, and timestamps]
    C -->|Error records| Q[Quarantine and reason code]
    C --> D[Normalize and filter per contract]
    D --> E[Deduplicate by event ID]
    E --> F[Join and enrich reference data]
    F --> G[Group by region and sum revenue]
    G --> H[Verify counts, checksums, quality]
    H --> I[Commit results and checkpoint]
    Q --> J[Commit error branch]
    J --> H
~~~

The diagram shows **logical order**. Do not assume every arrow automatically creates an intermediate file or a new source read. Some stages can be fused into one continuous pass; others require physical boundaries for shuffling, sorting, intermediate persistence, or commit.

Splitting into stages provides these benefits:

1. **Separation of concerns:** validation is not mixed with pricing rules; joins do not arbitrarily decide parse errors.
2. **Local verification:** each stage has its own input/output contract, metrics, and invariants.
3. **Scoped retries:** if a join fails due to a reference table, you may avoid reparsing all data when normalized output is durably saved.
4. **Resource allocation:** parsing may be CPU-bound, joins I/O- or RAM-bound, aggregation state- and shuffle-bound.
5. **Clear observability:** see which step dropped a record rather than only noticing that the final sum is lower than expected.
6. **Controlled change:** a stage's schema and policy version are managed independently while still checking end-to-end compatibility.

**"Split into as many steps as possible" is a misconception.** Each physical boundary can incur file reads/writes, serialization, network traffic, and coordination overhead. Create an independent stage only when the boundary helps correctness, parallelism, state management, recovery, or operability.

## 3. Defining a Contract for Each Stage

A stage should be described as a transformation with **inputs, outputs, preconditions, postconditions, and error policies**.

| Stage | Input | Output | Invariants / Checks |
|---|---|---|---|
| `READ` | Manifested snapshot | Raw records + source positions | Read exact scope; do not confuse EOF with source error |
| `VALIDATE` | Raw records | Valid records + error records | `received = valid + invalid` if each record is classified once |
| `NORMALIZE` | Valid records | Normalized DTOs | Valid schema, currency/time units, and timezone |
| `DEDUP` | DTOs with event ID | Unique events + duplicates/conflicts | Do not drop distinct events merely for sharing an entity ID |
| `ENRICH` | Unique events + reference | Enriched records + unmatched/errors | Cardinality matches join contract |
| `AGGREGATE` | Correctly grained facts | Per-group accumulators | Exact sums/counts and proper null/zero handling |
| `PUBLISH` | Reconciled results | Committed sink + metadata | Do not mark complete before durable write |

A good **stage contract** should specify:

- **Schema and version**, required/optional fields, numeric types, nulls, and timestamps.
- **Record granularity** (*grain*): one order, one order line, one event, or one joined pair?
- **Ordering and cardinality:** does one input yield 0, 1, or many outputs; must order be preserved?
- **State scope:** does the dedup key apply within a chunk, across the run, or across runs?
- **Error behavior:** fail-fast, skip with logged reason, quarantine, bounded retry, or halt entire run?
- **Commit criteria:** when is data safe enough to pass to the next stage?
- **Lineage:** retain source ID, chunk ID, policy version, and processing timestamp for traceability?

For example, `VALIDATE` may satisfy `1000 received = 980 valid + 20 invalid`. Yet `ENRICH` after a one-to-many join might produce 1,200 records from 980 inputs; do not apply row-conservation formulas without accounting for **valid join expansion**.

## 4. Splitting into Record Groups Is a Work-Scope Decision

A **chunk** is a finite portion of data handed to a task. There are several ways to split:

| Strategy | Example | Pros | Risks |
|---|---|---|---|
| By **row count** | 10,000 lines per chunk | Easy to bound memory when record sizes are uniform | Uneven byte sizes; lacks stable partitioning key |
| By **byte size** | Split file at ~64 MiB | Fits file and I/O limits | Must not split mid-record; multiline CSV/large JSON complex |
| By **key range** | `orderId ∈ [A,M)` | Reproducible when snapshot/keys are stable | Distribution skew; data clustered in one range |
| By **hash key** | `hash(orderId) mod P` | Same key lands in same partition; aids dedup/aggregate | Skew, and changing P affects partitioning |
| By **time** | `[00:00,01:00)` | Convenient for period reports and time-series data | Hourly load skew, late data, timezone/boundary issues |
| By **source partition** | Each file/DB partition/broker partition | Matches source layout | Partitions may vary wildly in size |
| By **business key** | All lines of one `orderId` together | Preserves context for per-order calculations | Hot keys; requires indexing or repartitioning |

No single strategy is optimal for every stage. Parsing can split by **file block**; deduplication needs grouping by **event ID**; aggregation can repartition by **region** to bring the same group to the same accumulator.

### Count-Based Chunks and Key-Based Partitions Are Not Equivalent

If every 10,000 consecutive lines form a chunk, two copies of the same event may land in **two different chunks**. A `HashSet` initialized inside each chunk **will not detect cross-chunk duplicates**.

If the business requires run-wide deduplication, you must:

- perform a global dedup step before count-based chunking; or
- partition stably by the dedup key and deduplicate within owner state scope; or
- check keys against a shared store/durable unique constraint; or
- build a post-chunk merge/dedup step with matching idempotency.

**A memory-throttling unit is not automatically the right unit for a business operation.**

## 5. Freezing Snapshot and Manifest Before Splitting Work

Suppose a dataset has 2 million transactions. If task 1 reads the beginning of the table when there are 2 million rows while task 2 reads the end after a batch of UPDATEs/DELETEs, the result may reflect **no consistent snapshot at all**.

An illustrative manifest:

~~~yaml
runId: sales-2026-11-29-v1
sourceSnapshotId: object-version-2026-11-29-a
schemaVersion: sales-v3
policyVersion: aggregate-v2
expectedRecords: 2000000
chunking:
  method: file-record-range
  targetRecords: 10000
  expectedChunks: 200
status: INPUT_FINALIZED
~~~

The manifest above is only an orchestration example, **not a file created in this task**. Production requires source locations, checksums, per-chunk bounds/indexes, access permissions, and source completion info.

Recommended workflow:

1. Ensure the source has published a valid snapshot or acquire appropriate snapshot isolation.
2. Record a verifiable version or transaction/snapshot ID.
3. Define explicit bounds: file list, ID range, `[start,end)` time interval, or offset range.
4. Generate a chunk list and chunk IDs invariant across retries.
5. Let the scheduler execute the frozen chunks; do not arbitrarily paginate over a mutating source when reproducibility is needed.
6. Write results, reconcile record counts, and commit metadata for the whole run.

**A list of 200 chunks generated from `SELECT ... LIMIT/OFFSET` on a constantly changing table does not create a snapshot.** Lock the source scope or use consistent-read APIs/transactions, and redesign when snapshots cannot be held long.

## 6. Chunk Boundary Rules: No Overlaps, No Gaps

For an ordered finite set of N records, split using **half-open** index ranges:

~~~text
Chunk 0: [0, 10000)
Chunk 1: [10000, 20000)
Chunk 2: [20000, 30000)
...
Last chunk: [start, N)
~~~

Because `end` is exclusive, adjacent chunks never share ownership of an index. With `N=25001` and `chunkSize=10000`:

| Chunk | Index Range | Record Count |
|---|---|---:|
| 0 | `[0,10000)` | 10,000 |
| 1 | `[10000,20000)` | 10,000 |
| 2 | `[20000,25001)` | 5,001 |
| Total | `[0,25001)` | **25,001** |

Invariant for **non-overlapping** splits:

~~~text
sum(chunk.inputCount) = inputCount
every source index belongs to exactly one chunk
~~~

If splitting by time, follow consistent `[start,end)`, timezone, and precision conventions. In distributed systems, boundaries also need a **version**: changing the split strategy during a retry can cause data to be reprocessed or skipped if old checkpoints remain in use.

### Chunk IDs Should Be Stable

A reference identifier:

~~~text
chunkKey = (runId, sourceSnapshotId, partitionId, startOffset, endOffset)
~~~

Do not rely only on a sequence number like "chunk 7" if the source can be re-sliced differently on restart. The same chunk ID should correspond to the **same set of records**, same schema/policy, and same expected count/checksum.

## 7. Choosing Chunk Size: RAM, Overhead, and Retry Cost

**Small chunks:**

- less data held in memory;
- fast retries and good fault isolation;
- scheduler can distribute load more finely;
- but increase task count, requests, commits, metadata, and small files.

**Large chunks:**

- reduce coordination overhead and commit count;
- allow vectorized I/O or efficient batch writes;
- but increase peak memory, transaction hold time, and rework scope on failure.

Suppose N = **1,000,000 records**, average raw payload size **512 bytes**, target **10,000 records/chunk**:

~~~text
Chunk count (ideal): ceil(1,000,000 / 10,000) = 100
Raw data per chunk: 10,000 × 512 = 5,120,000 bytes ≈ 5.12 MB
Raw data entire run: 512,000,000 bytes ≈ 512 MB
~~~

5.12 MB is **not** the heap memory a worker needs. Java objects, strings, indexes, Maps, join fan-out, serializer buffers, JDBC batches, queues, GC, and stage state can make actual cost much larger. With 4 workers, do not simply multiply 5.12 MB by 4 and call that the cluster RAM budget.

A simple estimation model:

~~~text
peakMemoryPerWorker
  ≈ inputBuffer
  + outputBuffer
  + perChunkWorkingState
  + sharedReferenceState
  + runtimeOverhead

totalChunks ≈ ceil(totalRecords / targetChunkRecords)
~~~

If a chunk may contain a few huge payloads, bounding **by bytes** or **both row count and bytes** is safer than row count alone.

### Empirical Criteria

Optimize chunk size based on **p95/p99 task duration**, peak RAM, throughput, sink write speed, retry count, object storage cost, and small-file count. There is no universal "10,000 rows is always optimal." A batch of 10,000 tiny JSON lines and a batch of 10,000 large logs/images are completely different workloads.

## 8. Java 17: Splitting a List into Chunks Without Off-by-One Errors

Java Collections can illustrate chunking with `List.subList(start,end)`. This pattern assumes the input is a stable `List` that is not mutated while running:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class ListChunks {
    static <T> List<List<T>> split(List<T> input, int chunkSize) {
        if (input == null) {
            throw new IllegalArgumentException("input is null");
        }
        if (chunkSize <= 0) {
            throw new IllegalArgumentException(
                    "chunkSize must be greater than zero");
        }

        List<List<T>> result = new ArrayList<>();
        for (int start = 0; start < input.size();) {
            // Avoid directly adding start + chunkSize where int overflow
            // is possible at huge ranges.
            int end = start + Math.min(
                    chunkSize, input.size() - start);

            // Create an independent copy; subList alone is only a view.
            result.add(new ArrayList<>(input.subList(start, end)));
            start = end;
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println(split(
                List.of("A", "B", "C", "D", "E", "F", "G"), 3));
        // [[A, B, C], [D, E, F], [G]]

        System.out.println(split(List.of(), 3)); // []
    }
}
~~~

Characteristics:

- `subList(start,end)` has **exclusive end**, matching the half-open interval rule.
- `input.size()==0` produces **0 chunks**; "zero chunks" is only valid once the snapshot is verified empty.
- `new ArrayList<>(...)` creates a copy so it does not depend on mutations to the original List; in return it allocates extra memory.
- For sequential processing, **you do not need to materialize `List<List<T>>` upfront**: slice and process one chunk at a time and release buffers to reduce retained memory.
- With `ArrayList.subList`, views hold references to the entire backing List, preventing garbage collection if views outlive the loop.
- `List.of(...)` disallows null elements; that is a behavior of the example source, not a universal List rule.
- If a dataset is too large to fit in RAM, do not call `loadToList` just to use this method; stream from files/DB via iterators or bounded pages in production.

## 9. Running Example: Processing a Transaction Batch in Chunks and Aggregating by Region

Problem statement:

> Read a frozen transaction snapshot; each row has `eventId`, `region`, `amountText`. Validate and normalize, split input into 3-row chunks, sum revenue by region from valid rows, and keep reasons for invalid rows.

Illustrative contract:

- `eventId` is required, non-null and non-blank.
- `region` is required, `strip()`ped and uppercased with `Locale.ROOT` per the **example source rules**; do not blindly apply that rule to every business ID.
- `amountText` is parsed into `BigDecimal`; amounts must be **non-negative**. `0` is valid.
- Each valid record contributes to **one** region. An invalid record goes to the reject branch and is never silently turned into 0.
- **Input already has unique event IDs** under the example contract; this code does not implement cross-chunk dedup.
- Each chunk's output is a **partial aggregate**; merged into totals at the end of the run.

Nine sample rows:

| eventId | raw region | amountText | Behavior |
|---|---|---|---|
| E1 | VN | 100 | Accept |
| E2 | SG | 50 | Accept |
| E3 | VN | 40 | Accept |
| E4 | blank string | 10 | Reject: missing region |
| E5 | VN | -10 | Reject: negative amount |
| E6 | VN | 0 | Accept: genuine zero |
| E7 | SG | 30.50 | Accept |
| E8 | VN | abc | Reject: unparseable amount |
| E9 | SG | 20 | Accept |

Expected result: **9 inputs, 6 accepted, 3 rejected**; valid totals: **VN=140**, **SG=100.50**.

### Complete Java 17 Code

Put the following program in `ChunkedSalesBatch.java`. This is a **sequential in-memory** example to illustrate the algorithm and test stage/chunk logic; production sink writes and checkpointing are covered in later sections.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class ChunkedSalesBatch {

    record RawSale(String eventId, String region, String amountText) {}

    record Reject(String eventId, String reason) {}

    record ChunkResult(
            int chunkIndex,
            int inputCount,
            int acceptedCount,
            List<Reject> rejects,
            Map<String, BigDecimal> revenueByRegion) {}

    static ChunkResult processChunk(
            List<RawSale> input,
            int chunkIndex) {

        int accepted = 0;
        List<Reject> rejects = new ArrayList<>();
        Map<String, BigDecimal> revenue = new HashMap<>();

        for (RawSale raw : input) {
            if (raw == null) {
                rejects.add(new Reject("<null-record>", "RECORD_NULL"));
                continue;
            }

            String id = raw.eventId();
            if (id == null || id.isBlank()) {
                rejects.add(new Reject("<unknown>", "EVENT_ID_MISSING"));
                continue;
            }

            if (raw.region() == null || raw.region().isBlank()) {
                rejects.add(new Reject(id, "REGION_MISSING"));
                continue;
            }
            String region = raw.region()
                    .strip().toUpperCase(Locale.ROOT);

            if (raw.amountText() == null
                    || raw.amountText().isBlank()) {
                rejects.add(new Reject(id, "AMOUNT_MISSING"));
                continue;
            }

            final BigDecimal amount;
            try {
                amount = new BigDecimal(raw.amountText().strip());
            } catch (NumberFormatException invalid) {
                rejects.add(new Reject(id, "AMOUNT_INVALID"));
                continue;
            }

            if (amount.signum() < 0) {
                rejects.add(new Reject(id, "AMOUNT_NEGATIVE"));
                continue;
            }

            revenue.merge(region, amount, BigDecimal::add);
            accepted++;
        }

        return new ChunkResult(
                chunkIndex,
                input.size(),
                accepted,
                List.copyOf(rejects),
                Map.copyOf(revenue));
    }

    public static void main(String[] args) {
        List<RawSale> input = List.of(
                new RawSale("E1", "VN", "100"),
                new RawSale("E2", "SG", "50"),
                new RawSale("E3", "VN", "40"),
                new RawSale("E4", "   ", "10"),
                new RawSale("E5", "VN", "-10"),
                new RawSale("E6", "VN", "0"),
                new RawSale("E7", "SG", "30.50"),
                new RawSale("E8", "VN", "abc"),
                new RawSale("E9", "SG", "20")
        );

        int chunkSize = 3;
        int totalInput = 0;
        int totalAccepted = 0;
        List<Reject> allRejects = new ArrayList<>();
        Map<String, BigDecimal> totals = new TreeMap<>();

        // Each subList is a short-lived view of the in-memory snapshot.
        for (int start = 0, chunkIndex = 0;
                start < input.size(); chunkIndex++) {

            int end = start + Math.min(
                    chunkSize, input.size() - start);
            ChunkResult result = processChunk(
                    input.subList(start, end), chunkIndex);

            totalInput += result.inputCount();
            totalAccepted += result.acceptedCount();
            allRejects.addAll(result.rejects());

            result.revenueByRegion().forEach(
                    (region, amount) ->
                            totals.merge(
                                    region, amount, BigDecimal::add));

            System.out.printf(
                    "Chunk %d input=%d accepted=%d rejected=%d%n",
                    result.chunkIndex(),
                    result.inputCount(),
                    result.acceptedCount(),
                    result.rejects().size());

            start = end;
        }

        int totalRejected = allRejects.size();
        if (totalInput != totalAccepted + totalRejected) {
            throw new IllegalStateException(
                    "Reconciliation failed");
        }

        System.out.printf(
                "Batch input=%d accepted=%d rejected=%d%n",
                totalInput, totalAccepted, totalRejected);
        System.out.println("RevenueByRegion=" + totals);
        allRejects.forEach(System.out::println);
    }
}
~~~

Count and total output:

~~~text
Chunk 0 input=3 accepted=3 rejected=0
Chunk 1 input=3 accepted=1 rejected=2
Chunk 2 input=3 accepted=2 rejected=1
Batch input=9 accepted=6 rejected=3
RevenueByRegion={SG=100.50, VN=140}
~~~

Three reject lines follow with reasons for E4, E5, E8. The `toString()` output of the `Reject` record is auto-generated by Java, so invariant checks should not depend on exact print formatting.

### Key Points to Examine in the Example

1. Each chunk is processed in **one pass**; `processChunk` returns a partial aggregate and an error list.
2. The `region` map uses `BigDecimal::add` for exact decimal addition suited to the example domain.
3. A record with amount `0` still increments `acceptedCount`, distinct from parse errors or missing values.
4. The final merge step uses addition under the same region key; an empty chunk leaves the total unchanged.
5. `TreeMap` on the final result provides sorted key display order; it does not affect business grouping logic.
6. `totalInput = totalAccepted + totalRejected` holds only because every input is classified into **one** of two branches.
7. The code does not persist results to durable storage, nor does it have checkpoints, replay protection, or concurrent write handling. **Do not treat this example as an exactly-once production pipeline.**

With real data, before summing revenue you must decide the **grain** (transaction vs. order line), event ID, dedup, currency, schema version, and whether joins can multiply records.

## 10. Using the Java Stream API Within Each Chunk

Once data has been validated and converted to immutable DTOs, the Stream API expresses operations cleanly. Example record:

~~~java
import java.math.BigDecimal;

record Sale(String eventId, String region, BigDecimal amount) {}
~~~

A chunk containing only valid `Sale` instances can be aggregated:

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, BigDecimal> partial = validSales.stream()
        .collect(Collectors.groupingBy(
                Sale::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Sale::amount,
                        BigDecimal::add)));
~~~

`validSales` in this illustration is a validated List/Collection; `region` and `amount` are assumed non-null. `Collectors.groupingBy` **does not allow null grouping keys**, and adding `BigDecimal` with null is unsafe. Do not hide important validation inside a `filter` chain where invalid records vanish without a reason.

### Each Chunk Gets Its Own Stream

~~~java
for (List<Sale> chunk : chunks) {
    long count = chunk.stream().count();
    BigDecimal sum = chunk.stream()
            .map(Sale::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
}
~~~

Those are two logical traversals of a rereadable Collection. A **consumed `Stream` object** cannot be reused:

~~~java
var s = chunk.stream();
long count = s.count();

// Do not do:
// s.map(Sale::amount).reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

To compute multiple statistics in a single pass, use a custom collector/accumulator or an explicit loop like in the earlier example. On large files/databases, note that `sorted()` and `groupingBy(...,toList())` can retain lots of data even when chunks are small.

### Do Not Use `parallelStream()` to Replace Chunk Orchestration

`parallelStream()` does not create checkpoints, independent retries, I/O bounds, or exactly-once guarantees. Side effects like `seen.add(...)` on a shared `HashSet`, writing files, or updating a mutable `HashMap` across threads can break due to races. For parallel execution, use thread-local accumulators/safe collectors and combine via associative, deterministic rules.

## 11. Which Operations Are Affected by Chunking?

Not every operation can be computed per chunk and merged trivially.

| Operation | Local Per-Chunk Possible? | Merge Strategy / Limitation |
|---|---|---|
| `count` | Yes | Sum counts |
| `sum` | Yes | Sum partial sums per key |
| `min/max` | Yes | Keep non-empty flag; take min/max of valid partials |
| `average` | Yes | Merge `sum + count`, **never** average of averages |
| Fixed-bucket histogram | Yes | Add counts per bucket |
| Exact Top-K | Yes under consistent total order | Collect per-chunk top-K then select top-K again; handle ties explicitly |
| Run-wide `distinct` | Can collect local key sets | Must union/dedup keys globally, not sum local distinctCounts |
| Global sort | Can sort each chunk | Requires global merge, cannot arbitrarily concatenate |
| 1–N Join | Can index/partition each side | Ensure matching partners share scope; control fan-out |
| Sliding window | Can build partials | One event can intentionally belong to multiple windows |
| Exact median/percentile | Cannot merge local medians directly | Needs full data or suitable aggregation structures/algorithms |
| Previous-record-dependent calculation | Not arbitrarily | Needs state carried across chunks or key partitioning |

### Wrong Example with Averages

~~~text
Chunk A: [10,20]    -> average = 15, count = 2
Chunk B: [100]      -> average = 100, count = 1

Wrong:   (15 + 100) / 2 = 57.5
Correct: (10+20+100) / 3 = 43.333...
~~~

For monetary or precision-critical scores, keep `sum/count` in appropriate numeric types and round only at the end per policy. Do not round partial averages and combine them.

### Order Dependency

Suppose you need to count login sessions from events using a 30-minute gap. Slicing events every 10,000 lines without passing the **last timestamp of the previous chunk** can split a session spanning a chunk boundary into two. The solution is partitioning by user/session and processing in order, or exchanging/merging session state across boundaries.

**Nothing in a chunk sequence number guarantees that records with the same business key reside in the same chunk.**

## 12. When Shuffling, Sorting, or Repartitioning Between Stages Is Needed

A distributed pipeline may start by chunking by file position for fast reads, while an aggregation stage by `customerId` requires all contributions for the same customer to land on the same key.

~~~text
File chunks:                 Repartition by customerId:

Chunk 0: A, B, A   ───┐        Key A: A, A, A, ...
Chunk 1: C, A, B   ───┼───>    Key B: B, B, ...
Chunk 2: D, D, C   ───┘        Key C: C, C, ...
                               Key D: D, D, ...
~~~

If the aggregation is associative, you can run **local pre-aggregation** before the shuffle:

~~~text
Chunk 0: A=2, B=1
Chunk 1: A=1, B=1, C=1
Chunk 2: C=1, D=2
                 |
                 v
Shuffle by key → merge: A=3, B=2, C=2, D=2
~~~

This typically cuts network traffic compared to sending every raw record. However, if an operation needs **all events in order**, a partial aggregate is insufficient. Determine whether the operation is associative, requires ordering info, or needs original records for correctness.

### Sort-Merge and Global Ordering

Each chunk being sorted **does not make the whole dataset sorted**. You may need to:

1. Sort each chunk to create sorted runs.
2. Write runs to intermediate storage.
3. Merge runs using the same comparator and null policy.
4. Verify total record count and final ordering.

That is an example where a physical stage performs multiple intermediate storage I/O passes even though the original source was read only once. Include spill/merge costs in resource planning.

## 13. Batch Manifest, Task States, and Re-execution

A scheduler must track each chunk's state. Illustrative model:

~~~text
PENDING -> RUNNING -> PREPARED -> COMMITTED
               \        \
                \        -> FAILED / RETRY
                 -> FAILED / RETRY
~~~

Meaning:

- **PENDING:** chunk defined, not yet assigned to a worker.
- **RUNNING:** worker is executing an attempt; no committed output yet.
- **PREPARED:** temporary output written and verified, not yet published.
- **COMMITTED:** chunk result durably written per system protocol.
- **FAILED:** attempt unsuccessful; chunk may be retried per policy.

A task may run multiple attempts, e.g., `chunk-007/attempt-1` and `chunk-007/attempt-2`. **Attempt ID** tracks execution history; **chunk ID** identifies a frozen data scope. If two attempts both write output, they must not be treated as two separate chunks.

### Commit Boundaries Must Rely on Durable Data

Conceptual workflow:

1. Worker reads chunk from snapshot and checks range/checksum.
2. Parse, validate, transform; build main outputs and side outputs.
3. Write results to **staging** tagged with attempt identity.
4. Verify expected count, checksum, and schema.
5. Via coordinator/transaction/atomic promotion, **select one attempt** as the official result for the chunk.
6. Write manifest `COMMITTED` and output metadata consistently.
7. Publish the entire run as complete only when **all required chunks** and dependent stages have committed.

This is a **protocol model**, not a guarantee automatically provided by any single file/DB write call. When metadata and sink reside in separate systems, design transactions, conditional writes, or retry/idempotency strategies so you never mark `COMMITTED` without existing output, or vice versa.

## 14. Retries and Idempotency: Rerunning a Chunk Must Not Multiply Results

Suppose chunk 07 has 10,000 transactions; the worker finishes writing the partial sum and crashes before saving the checkpoint:

~~~text
Worker 1: process chunk 07 -> write sum +5000 -> crash
Scheduler: retry chunk 07 -> write sum +5000
Result adds +10000 even though data only had +5000
~~~

This is a common bug when running `total = total + partialSum` against a non-idempotent sink.

### Safer Options

| Write Pattern | Idea | Condition |
|---|---|---|
| **Upsert by chunk key** | Store `(runId,chunkId) -> partial result` | Sink has unique key and appropriate update semantics |
| **Staging + atomic publish** | Each attempt writes separately; coordinator picks one | Consistent commit/manifest mechanism |
| **Transactional sink** | Write data and checkpoint mark in one transaction | Sink supports transactions or coordinated protocol |
| **Event ID dedup** | Write each event under durable key | Maintain versions/tombstones and conflict checks |
| **Recompute entire partition** | Replace partition output instead of adding | Same snapshot, stable target key, atomic swap/upsert |

**Never** rely solely on an in-RAM `HashSet` to stop duplicate writes: restarts or other workers lack that in-memory history. Nor store only `chunkIndex=7` if chunk 7 across two runs has different content; keys should include **run/snapshot/policy** by design.

### Output Committed, Checkpoint Failed

This can happen:

~~~text
Write sink succeeded
      |
      v
Save checkpoint failed
      |
      v
Worker restarts and reprocesses chunk
~~~

The design must be rerun-safe. An **upsert with a stable key** yields a final result without doubling. Using non-idempotent additive updates makes retries break even when chunk arithmetic is spotless.

### Checkpoint Saved Before Sink Commit

Conversely, if the scheduler marks a chunk done **before** output writes succeed, a restart skips the chunk while the sink lacks the data. Thus checkpoints and commits must coordinate via a recoverable protocol; never claim safety just from calling two APIs sequentially in code.

## 15. When a Chunk Fails: Fail, Quarantine, or Skip?

Not every error warrants the same response:

| Error Type | Example | Handling |
|---|---|---|
| **Single-record data error** | `amount="abc"` | Quarantine record with reason; chunk can continue |
| **Missing required key** | `eventId=null` | Quarantine; do not dedup into null key |
| **Whole-file parse error** | Wrong encoding, corrupt header | Fail chunk/source; do not treat as empty file |
| **Transient source error** | DB timeout, HTTP 503 | Bounded retry with backoff; do not classify as "no data" |
| **Sink error** | Cannot write output table | Do not commit chunk until handled safely |
| **Checksum/snapshot mismatch** | Chunk read differs from manifest | Fail and investigate source or snapshot |
| **RAM/state overflow** | Chunk too huge, join fan-out | Backpressure, re-slice properly, or fail with diagnostics |
| **Severe business error** | Duplicate event ID with conflicting amounts | Quarantine conflict or halt entire run per contract |

When skipping a bad record to continue processing, ensure the final output **is not misinterpreted as a complete sum** if invalid items belonged to revenue. You can publish `PARTIAL` with `invalidCount`, or fail the entire run when strict accuracy is mandatory.

Unbounded retries on **non-recoverable** parse errors waste resources and block other chunks. Separate transient/retryable errors from deterministic data errors, with retry caps, dead-letter/quarantine sinks, and quality thresholds.

## 16. Reconciling Data Across Stages and Chunks

A sound pipeline needs **verification invariants** matching each step's semantics.

### Stage Assigning Exactly One Branch

~~~text
received_count = accepted_count + rejected_count

Example: 9 = 6 + 3
~~~

This holds when every input receives exactly one outcome. If you separate `QUARANTINE`, `DUPLICATE`, or `CONFLICT`, include them in the equation.

### Stage Expanding Records

An order with 3 line items can yield 3 records after `flatMap`:

~~~text
input_parent_count = 1
output_line_count  = 3
~~~

Do not apply row-count conservation invariants to 1–N transforms. Track `parentId`, `lineId`, `parentCount`, and `childCount`, along with a policy for childless parents.

### Join Expanding or Dropping Rows

An `INNER JOIN` with 1–N reference data can yield multiple pairs. A `LEFT JOIN` can keep an unmatched row with null right-hand columns. Measure `matched_left_count`, `unmatched_left_count`, `join_pair_count`, match counts per record, and downstream aggregation granularity.

### Aggregation Preserving Values While Reducing Row Counts

One million transaction rows can become 63 regional summary rows. Here `inputCount != outputCount` is **expected**. The invariant to check is that the sum of valid contributions equals the sum across accumulators, reconciling nulls, duplicates, and error records.

### Per-Chunk and Whole-Run Reconciliation

~~~text
sum(chunk.inputCount) == run.inputCount
sum(chunk.acceptedCount) == run.acceptedCount
sum(chunk.rejectedCount) == run.rejectedCount

run.inputCount
    == run.acceptedCount + run.rejectedCount

sum(chunk.regionRevenue[region])
    == run.regionRevenue[region]
~~~

These equations assume non-overlapping chunks and that each chunk is committed exactly once **in result semantics**. If retries create two attempts, never add both attempts into the official total. If using `double` or parallel evaluation in varying orders, address rounding drift; with `BigDecimal`, standardize currency scale/policy and missing-value behavior.

## 17. Parallelizing Chunks: Concurrency Limits and Backpressure

Suppose a run has 200 chunks, 8 workers, and each worker handles at most one chunk at a time. The scheduler can dispatch ~8 chunks concurrently, assigning the next as a worker finishes.

~~~text
Queue: C0 C1 C2 C3 ... C199
        |  |  |  |
        v  v  v  v
        W1 W2 W3 W4 ... W8
        |  |  |  |
        +-- write partial result / commit ----+
                                           |
                                           v
                                  Merge once all chunks finish
~~~

Adding workers does not guarantee linear throughput gains. You may hit bottlenecks in source read bandwidth, DB connection pools, sink speed, locks, state stores, serialization, or shuffles.

### Concurrency Limits Belong on Both Input and Output

- **Input concurrency:** how many chunks are loading from DB/object storage?
- **Processing concurrency:** how many chunks simultaneously hold objects, buffers, and state in RAM?
- **Output concurrency:** how many writers/transactions are hitting the sink?
- **Retry concurrency:** how many failed tasks may retry simultaneously?
- **Quarantine concurrency:** can the error branch sustain spikes when dirty data surges?

If reads outpace writes, chunk/result queues grow and can exceed memory. Use **bounded queues**, finite batch sizes, throttling, connection caps, and backpressure from sink to source. Never blindly raise chunk size to fix every throughput issue.

### Avoiding Hot Chunks

A chunk holding all transactions of a massive customer can take many times longer than other chunks. The scheduler should monitor **tail latency** and skew, splitting work when operations allow. Yet never slice a group needing contiguous state (such as sessionization) without properly transferring/merging state.

## 18. Chunking in Distributed Systems: Local Combine and Global Merge

A common pattern:

1. **Map/parse/filter locally** per chunk.
2. **Aggregate locally** on the chunk with small accumulators.
3. **Shuffle** partials by key if global grouping is needed.
4. **Merge accumulators** for the same key using a valid associative function.
5. **Validate** and write final output by run/snapshot.

~~~mermaid
flowchart LR
    C1[Chunk 1] --> A1[Local aggregate]
    C2[Chunk 2] --> A2[Local aggregate]
    C3[Chunk 3] --> A3[Local aggregate]
    A1 --> S[Shuffle by key]
    A2 --> S
    A3 --> S
    S --> M[Merge partials]
    M --> V[Validate & commit]
~~~

Merge functions must match both math and data semantics:

- **Sum/count:** additive and associative when data is valid and non-duplicated.
- **Average:** combine `sum/count`, never average standalone averages.
- **Min/max:** retain a non-empty flag because empty sets have no business min/max.
- **Exact median:** cannot simply combine per-chunk medians.
- **Exact distinct:** requires key union or suitable global mechanism, not summing local distinct counts.
- **Stateful join:** requires all candidates across keys and time, not just a partial count.

### Hash Partitioning Must Remain Consistent

If an event ID hashes to worker A on the initial run, and then partition counts change without migrating/restoring state, a replayed event may be seen as new on worker B. For checkpoints/rebalances, you need versioned partitioners and state transfer protocols.

### Determinism Note

When chunks run in parallel, commit order might be C3, C1, C2. If business rules require picking "first arrival," results can vary with scheduler timing. Use a deterministic order based on **source position, event time + tie-breaker, or version** instead of task completion order.

## 19. Batch and Streaming Micro-Batches: Similarities and Differences

A micro-batch pulls a finite slice of data from a continuous stream and processes it like a small batch. For instance, each wave takes offsets `[1000,1500)` from a source partition.

Similarities to batch:

- each micro-batch has a bounded input range;
- can be divided into stages and tasks;
- can compute partial aggregates and commit by range;
- needs retries/idempotency if a task or sink fails.

Differences:

- **Continuous source never finishes:** "this wave has 0 records" does not mean no more events exist.
- **Event time can differ from processing time:** a micro-batch at 10:05 may carry events from 09:58.
- **Watermarks/allowed lateness:** window 10:00–10:05 may be updated across multiple micro-batches.
- **State spans waves:** dedup/join/windowed aggregation cannot reinitialize empty state every micro-batch if the contract requires remembering prior events.
- **Latency SLA:** overly large waves raise end-to-end delivery latency.

For example, an event with event time 10:04:59 read in the 10:10 processing-time micro-batch still belongs to event-time window `[10:00,10:05)` by membership rules, though it may be treated as late depending on watermark/policy. Never place it in the 10:10 window merely because ingestion happened at 10:10.

**A batch chunk and an event-time window are not the same:** a chunk bounds computational work; a window describes the business time scope of events. One window can span multiple chunks/micro-batches, and one chunk can span multiple windows.

## 20. With Incremental Processing, Chunks Need Source-Range Checkpoints

Full-snapshot batch reruns and incremental batches are two distinct problems.

### Snapshot Batch

The same `snapshotId` and same chunk range can be reprocessed with immutable output if policy matches. Results can be written under key `(snapshotId,chunkId,policyVersion)`.

### Incremental Batch

The source can mutate continuously. If using `updated_at` as a cursor, timestamp-based chunking must handle:

- multiple rows sharing the same timestamp;
- transactions committing late with older timestamps;
- source clock skew;
- hard deletes leaving no row to scan;
- snapshot/cutoff stability during pagination.

A composite cursor `(updated_at,id)` stabilizes pagination within a snapshot, yet **does not guarantee capturing all committed changes**. If capturing every INSERT/UPDATE/DELETE is required, use a CDC/change log source or strong source contract; chunks must rest on log/snapshot positions and matching checkpoints.

Example splitting a log source by offset:

~~~text
Partition P0:
Chunk A = [0, 1000)
Chunk B = [1000, 2000)
Chunk C = [2000, 3000)
~~~

Each offset chunk is half-open, yet offsets have meaning only within their **corresponding source partition**. Do not merge offsets from two partitions into a single global ordering unless the source guarantees it. On commit, persist processed positions per partition, not just `lastTimestamp`.

## 21. Designing Auditable and Reproducible Outputs

A chunk's output/manifest can record:

~~~json
{
  "runId": "sales-2026-11-29-v1",
  "snapshotId": "object-version-2026-11-29-a",
  "stage": "VALIDATE_AND_AGGREGATE",
  "chunkId": "part-0007",
  "attempt": 2,
  "status": "COMMITTED",
  "inputCount": 10000,
  "acceptedCount": 9920,
  "rejectedCount": 80,
  "outputChecksum": "example-sha256",
  "schemaVersion": "sales-v3",
  "policyVersion": "aggregate-v2"
}
~~~

This is an illustrative template, not a mandatory format. The checksum string is a placeholder: production systems need explicit algorithm, scope, and canonicalization rules. When a chunk has multiple attempts, the official manifest picks only the committed output.

Record completely:

- Source/snapshot ID and version.
- Stage, chunk, and attempt IDs; offset/range bounds.
- Input, accepted, rejected, and duplicate counts, plus post-transform/join cardinality if needed.
- Checksum or data-version verification trace; primary and side output paths.
- Start time, end time, retry status, and errors.
- Schema, normalization, join/aggregation versions, and quality thresholds.
- Commit status/chunk ownership to support reruns and investigation.

### "Chunk Complete" Differs from "Run Complete"

A run can have 200 chunks: 199 COMMITTED and one FAILED. Never publish a final report by summing 199 partials without recording the missing data. You may keep a `PARTIAL` preliminary result with display policies, but never mark it `COMPLETED` when completeness is required.

## 22. Operational Metrics and Alerting

| Metric | Meaning |
|---|---|
| `batch_runs_total{status}` | Number of runs by status |
| `batch_chunks_total{status}` | Chunks pending/running/committed/failed |
| `batch_chunk_attempts_total` | Attempt count, including retries |
| `batch_chunk_duration_seconds` | Per-chunk latency, p50/p95/p99 |
| `batch_chunk_input_records_total` | Total records read |
| `batch_chunk_accepted_records_total` | Validly processed records |
| `batch_chunk_rejected_records_total{reason}` | Error records by reason |
| `batch_input_bytes_total` | Data read from source |
| `batch_intermediate_bytes_written_total` | Staging/shuffle/spill data |
| `batch_worker_memory_bytes` | RAM in use |
| `batch_backpressure_seconds_total` | Wait time due to slow downstream |
| `batch_sink_write_latency_seconds` | Output commit latency |
| `batch_checkpoint_failures_total` | Checkpoint failures |
| `batch_reconciliation_failures_total` | Failed invariant checks |
| `batch_chunk_skew_ratio` | Ratio of max task time/load to reference baseline |
| `batch_quarantine_backlog` | Unprocessed error records |

Metric labels must have bounded cardinality, such as stage, status, reason code, and policy version. Do not attach individual `eventId`, `orderId`, customer IDs, or raw payloads as labels. Detailed data belongs in access-controlled logs/traces/audit stores.

An alert for "job still RUNNING past SLA" needs enough detail to see **which chunk is stuck**, whether retries are happening, whether workers are out of RAM, and whether the sink is overloaded. Counting remaining chunks alone misrepresents remaining work when data is skewed.

## 23. Testing Stage Splitting and Chunking

| Case | Input or Scenario | Expected Behavior |
|---|---|---|
| Verified empty source | Snapshot `N=0` | 0 chunks, empty/0 result per contract; source completion recorded |
| Chunk size = 1 | 7 records | 7 chunks, 1 record each |
| Chunk size larger than N | N=7, chunkSize=10 | One chunk of 7 records |
| Chunk size zero or negative | `chunkSize<=0` | Reject config; no infinite loop |
| N divisible by chunkSize | N=6, chunkSize=3 | Two chunks of exactly 3 records; no empty chunk |
| Partial last chunk | N=7, chunkSize=3 | 3+3+1 |
| Index boundary | Record at position 3 | Belongs strictly to second chunk under `[0,3),[3,6)` |
| UTF-8 file with embedded newlines | Quoted multiline CSV | Does not split mid-record |
| Null/bad amount | `amount=null`, `"abc"` | Reject with reason; never treat as 0 |
| Valid zero amount | `amount="0"` | Accepted and adds 0 to sum |
| Duplicate across two chunks | Same event ID in chunk 0 and 3 | Run-wide dedup per policy, not local-only |
| One parent, many children | `flatMap` 1 order into 3 lines | Valid cardinality; do not falsely assert input=output |
| One-to-many join | One fact matches 3 dimension rows | Control expansion and grain before summing |
| Average across chunks | [10,20] and [100] | Merge sum/count, never average averages |
| Global sort | Two sorted chunks | Merge into global order |
| Retry after sink commit | Attempt 1 writes then crashes | Attempt 2 does not duplicate |
| Checkpoint before sink | Crash between the two steps | Design never marks COMPLETED if output is missing |
| Two workers on same chunk | Race/retry/speculative execution | Only one official attempt commits |
| Source snapshot changed | Chunk reads different version than manifest | Fail/restart per policy |
| Hot chunk | One chunk 10× average size | Stays within budget; handles skew |
| Parallel aggregation | Permute task completion order | Identical results under arithmetic policy |
| Permanent chunk failure | 199/200 chunks committed | Run not marked complete FINAL |
| Late micro-batch | Old event time in newer wave | Assigned to correct event-time window |
| Worker rebalance | Key ownership moves | State/checkpoint properly restored |
| Quarantine sink failure | Bad records need side-output write | Do not mark chunk safe until committed as required |

### Property-Based Test for Chunk Ranges

For all `N>=0` and `chunkSize>0`:

~~~text
allChunkRanges are valid [start,end) intervals
start_0 = 0 if N>0
end_i = start_(i+1)
end_last = N if N>0
every index k in [0,N) appears exactly once
sum(end_i - start_i) = N
~~~

If a file has stable **record IDs**, create a test snapshot and compare the source ID multiset against the union of chunk IDs; compare **multisets** if the source can hold two distinct records with duplicate IDs before dedup, so set comparison does not mask missing/duplicate bugs.

## 24. Common Design Mistakes

1. **Splitting everything into N-row chunks while ignoring business keys.** Dedup, join/session state can be split erroneously.
2. **Sizing chunks by row count and assuming RAM is bounded.** Payloads and fan-out can vary dramatically.
3. **Creating chunks on a mutating table without a snapshot.** Two tasks may read overlapping or missing data.
4. **Paginating via OFFSET on a source with continuous inserts/deletes.** Shifting row positions cause errors.
5. **Keeping long-lived views via `subList`.** Can pin the entire backing List in RAM.
6. **Fusing validation and aggregation without preserving an error branch.** Totals drop records with no explanation.
7. **Assuming output count must always equal input count.** `flatMap`, joins, and aggregations intentionally alter cardinality.
8. **Summing local averages.** Wrong whenever chunk counts differ.
9. **Summing per-chunk distinct counts.** One key can span multiple chunks.
10. **Assuming parallel tasks complete in deterministic order.** "First wins" results can change due to races.
11. **Marking a chunk COMPLETED right after in-RAM processing.** The sink may not have committed yet.
12. **Retrying with non-idempotent `total += partial`.** Doubles results after crashes.
13. **Not saving snapshot/chunk/policy versions.** Hard to reproduce and compare runs.
14. **Omitting retry or concurrency limits.** Transient errors overwhelm source and sink.
15. **Using `parallelStream()` alone instead of a scheduler.** Lacks checkpoints, chunk tracking, or per-chunk error control.
16. **Confusing micro-batch with event-time window.** Late records get assigned to the wrong period.
17. **Adding workers indefinitely when the sink is the bottleneck.** Only increases backlogs and resource errors.
18. **Dropping failed chunks yet publishing FINAL run.** Incomplete reports.
19. **Failing to separate deterministic data errors from transient errors.** Infinite retries or silent drops.
20. **Not verifying both output data and commit metadata.** Tasks may appear "successful" in logs while the sink is incomplete.

## 25. Pre-Launch Checklist for Staged and Chunked Batches

- [ ] Defined finite batch scope, source snapshot/version, and EOF/completion conditions.
- [ ] Created stage/DAG diagram with input/output schemas, grain, cardinality, and error policy.
- [ ] Distinguished stage, task, chunk, partition, run, and micro-batch.
- [ ] Chosen appropriate chunking criteria: record count, bytes, range, hash, time, or source partition.
- [ ] Chunk boundaries do not overlap unintentionally; using `[start,end)` and stable chunk IDs.
- [ ] Accounted for operations needing co-located keys or cross-chunk state such as dedup, joins, sessions, and running aggregates.
- [ ] Budgeted RAM, CPU, I/O, network/shuffle, spill, small files, and retry latency by chunk size.
- [ ] Bounded concurrent workers/tasks, queues, retries, and sink backpressure.
- [ ] Java Streams/Collections respect lifecycles, sharing no unsynchronized mutable state.
- [ ] Partial aggregates use valid merge operations; averages retain sum/count and distinct counts are never summed locally.
- [ ] Verified source snapshot consistency across tasks even if the source mutates while running.
- [ ] Implemented manifests/staging/checkpoints/commits by run, chunk, and attempt; retries are idempotent.
- [ ] Built side outputs for error data and transparent fail/quarantine rules.
- [ ] Collected reconciliation metrics per stage, chunk, and run, adjusted for cardinality.
- [ ] For incremental or micro-batch streaming, distinguished source position, event time, watermark, and state retention.
- [ ] Tested empty cases, boundary chunks, cross-chunk duplicates, crashes mid-commit/checkpoint, hot keys, worker rebalances, and aggregation accuracy.
- [ ] Publish `COMPLETED/FINAL` only once all required results and metadata are durably committed.

**Remember:** **Splitting into stages** clarifies responsibilities, dependencies, verification, and recovery; **splitting into record chunks** bounds resources and distributes load. Both splits must align around the same **snapshot, grain, identities, merge rules, commit policy, and reconciliation invariants**. In **DATA_PROCESSING**, a solid batch pipeline does not merely process many rows quickly—it preserves **correctness across retries, failures, and distributed runs**, while explaining exactly which stages and chunks every record passed through.
