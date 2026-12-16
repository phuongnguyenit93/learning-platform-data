# Reducing Temporary Objects in Transformation Chains

## 1. The Problem: Data Passing Through Too Many Intermediate Layers

In **Data Oriented Programming (DOP)**, data should have explicit contracts, processing should be separated from storage, and mutable state should have traceable ownership. When implementing a data transformation chain, it is easy to create many **temporary objects**: a list after every filter step, a DTO for every normalization step, an intermediate record after computation, and finally another object to write the result.

For example, a learning service receives hundreds of thousands of learner progress records and needs to output completion status. A pipeline might be written as:

~~~text
Input rows
   |
   +-- filter(active) ---------> List<RawProgress>
   |
   +-- validate/map -----------> List<VerifiedProgress>
   |
   +-- compute/map ------------> List<ScoredProgress>
   |
   +-- output/map -------------> List<ProgressProjection>
   |
   v
Write / serialize
~~~

If each step **materializes** (converts into a concrete stored structure) the entire result, the system may keep multiple reference arrays and many objects alive at the same time. Consequences can include:

- High allocation rate, putting pressure on the allocator and **garbage collector (GC)**.
- High peak heap usage, especially when intermediate lists remain alive concurrently.
- Multiple scans over data, causing unnecessary memory reads/writes and cache-line traffic.
- Scattered object references making it harder for the CPU to exploit locality.
- Easily losing track of validation boundaries, ownership, and when buffers can be released.

However, **you should not eliminate every intermediate object at all costs**. Some copies are necessary to protect immutability, prevent aliasing, isolate transactions, or keep snapshots for rollback. The right framing is:

> Eliminate objects and materializations **that add no value to the data contract or workload**, while preserving semantics and safety.

### Learning Objectives

After this lesson, you can:

1. Distinguish **temporary objects**, intermediate collections, result buffers, and long-lived data.
2. Identify hidden allocations in `map`, `filter`, `flatMap`, `collect`, boxing, DTO mapping, and serialization.
3. Understand the difference between a **lazy pipeline** and a chain of continuously materialized pipelines.
4. Write a **single-pass** transformation that preserves filtering order, validation, formulas, and output.
5. Choose preallocation, scratch buffers, batched streaming, zero-copy views, or object pooling when justified.
6. Explain GC costs, peak heap, escape analysis, cache locality, and memory bandwidth.
7. Design JVM benchmarks and verify outputs before concluding which version is faster.

The main examples use **Java 17** and a learner-progress model. The principles also apply to TypeScript/JavaScript, Go, C++, and columnar data pipelines, though specific GC/JIT mechanisms vary by runtime.

## 2. What Is a Temporary Object and Which Costs Actually Exist?

A temporary object is a value created to support one processing step that generally does not need to survive beyond that step. For example:

~~~java
record VerifiedProgress(String learnerId, int completed, int total) {}

VerifiedProgress verified =
    new VerifiedProgress("learner-7", 6, 8);
~~~

If you only need to compute the ratio right after validation and never use `verified` again, this object may be an unnecessary intermediate. Still, an object is not inherently a "bug": it can distinguish **validated** data from raw data, aid debugging, or guard an immutability boundary.

### 2.1. Three Cost Categories to Separate

| Cost | When does it happen? | How to observe |
|---|---|---|
| **Allocation** | Creating a new object, array, collection, wrapper, or buffer | Allocation rate, bytes allocated/op, allocation profiler |
| **Retention** | Objects/buffers stay referenced so GC cannot reclaim them | Live heap, heap dump, retained size, peak RSS |
| **Data movement** | Copying fields, arrays, bytes, serializing, changing layouts | CPU time, memory bandwidth, cache misses |

Reducing `new` object counts does not guarantee lower total execution time. Replacing a small object with a large array copy or a more expensive lookup map can still increase total cost.

### 2.2. Temporary Objects, Result Objects, and "Useful Allocations"

~~~text
Input object ---------------------> exists to carry incoming data
  |
  +-- VerifiedDTO (temp) ---------> can be eliminated if storage isn't needed
  |
  +-- ScoredDTO (temp) -----------> can be computed directly into output
  |
  '-- Projection (result) --------> must be kept for writing or API output
~~~

If an API must return an independent projection per learner, creating the output can be a **contract requirement**, not wasted allocation. What you should optimize first are objects created and discarded between input and output.

In particular, an **immutable snapshot** sometimes must copy data to prevent callers from mutating a backing buffer. Never replace a defensive copy with a mutable view just to cut allocations if doing so breaks consistency.

## 3. Distinguishing Lazy Stream Chains From Materialized List Chains

In Java, the expression:

~~~java
List<String> names = rows.stream()
    .filter(Row::active)
    .map(Row::learnerId)
    .toList();
~~~

does not create a separate `List` at each `filter` and `map`. Intermediate Stream transformations are generally **lazy**, executing when a terminal operation like `toList()` runs.

By contrast:

~~~java
List<Row> active = rows.stream()
    .filter(Row::active)
    .toList();

List<String> ids = active.stream()
    .map(Row::learnerId)
    .toList();
~~~

actually **materializes two lists** and traverses the data in two separate terminal-operation chains.

### 3.1. Cases That Commonly Create Intermediates

- Calling `toList()`, `collect(toList())`, or `toArray()` after multiple steps.
- `map` calling `new VerifiedDto(...)`, `new ScoredDto(...)` per element.
- `flatMap` building a sub-collection/sub-Stream per row in some implementations.
- `groupingBy`, `toMap`, or `distinct` needing supporting state by their semantics.
- `sorted` usually needing to collect/sort before emitting downstream elements.
- `Optional`, stream wrappers, or capturing lambdas potentially creating objects depending on runtime and JIT.
- Converting `int` into `Integer`/`List<Integer>` causing boxing and reference structures rather than contiguous integers.

**Do not claim every `Stream.map` allocates an object per row.** That depends on the mapping function: returning an existing field differs from instantiating a new record. The JVM can also optimize away certain allocations.

### 3.2. Is a Single Continuous Stream Always Optimal?

No. Streams can express input/output transformations cleanly, yet carry pipeline, iterator/spliterator, call, lambda, or stateful-operation overhead. A direct `for` loop can be simpler for a hot kernel, though the compiler/JIT can optimize Streams quite well in some cases.

Compare **identical work** and measure on real JDK/CPU hardware. The goal is not picking sides ("Streams bad, loops good"); the goal is knowing **where materialization is mandatory and where streaming per row works**.

## 4. Running Example: Computing Learner Progress Projections

The data source provides:

~~~text
RawProgress
  courseId         : String
  learnerId        : String
  completedLessons : int
  totalLessons     : int
  active           : boolean
  sourceVersion    : int

Output: ProgressProjection
  courseId, learnerId, completionBps, state, sourceVersion
~~~

Specify the concrete contract:

1. Skip rows with `active=false`; inactive rows do not participate in business validation for this projection.
2. Do **not** skip `null` elements in the source list; throw an error if `null` is encountered.
3. For active rows, both IDs must not be `null` or blank; max ID length is 128 Java characters (UTF-16 code units via `length()`).
4. `totalLessons >= 0`, `0 <= completedLessons <= totalLessons`, and `sourceVersion >= 0`.
5. `totalLessons=0` yields `completionBps=0` and state `NOT_STARTED`.
6. Ratio is rounded to **basis points**: 10,000 equals 100%.
7. Emit output only for active rows, preserving **relative order from the source list**.
8. Return the output in an unmodifiable `List`; each `ProgressProjection` is a record with immutable components.

Example:

~~~json
{
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "active": true,
  "sourceVersion": 4
}
~~~

Result:

~~~text
ProgressProjection(
    courseId = "course-42",
    learnerId = "learner-7",
    completionBps = 7500,
    state = IN_PROGRESS,
    sourceVersion = 4
)
~~~

**Do not silently normalize IDs** by trimming/lowercasing unless specified by a business rule. Two distinct identifiers could accidentally collide if "normalization" discards information.

## 5. Multi-Pass Version: Clear Stages, Easy to Create Many Intermediates

Suppose three record types represent the stages:

~~~text
Input list
    |
    v
activeList:    List<RawProgress>
    |
    v
verifiedList:  List<VerifiedProgress>
    |
    v
scoredList:    List<ScoredProgress>
    |
    v
resultList:    List<ProgressProjection>
~~~

Each `toList()` semantically produces a separate result collection; `VerifiedProgress` and `ScoredProgress` are values instantiated per active row. This can incur:

- **Three extra intermediate list structures** beyond the output (active, verified, scored).
- **Two extra intermediate object types per active row**.
- Multiple traversals over materialized references.

These are **potential costs**, not an exact claim about runtime allocations: the JIT can eliminate some objects, and `toList()` implementations are not required to use one specific collection class or copy count.

### 5.1. Why Might This Form Still Be Used?

Having a distinct output type per stage helps:

- Write independent tests for validation/normalization.
- Retain validated data temporarily to share across multiple consumers.
- Inspect stage outputs easily during debugging.
- Establish clean checkpoints/snapshots when tasks may retry.

If the same `VerifiedProgress` is consumed by three different pipelines, materializing it once can **reduce** total work rather than increase it. The question to resolve is **whether keeping full intermediates is necessary for this workload**.

## 6. Single-Pass Version: Validate, Compute, and Emit in Place

Instead of building intermediate lists, we can traverse the source **once**:

~~~text
input row
   |
   +-- check null
   +-- check active
   +-- validate active row fields
   +-- compute completionBps and state
   '-- append exactly one ProgressProjection to output
~~~

Expected benefits:

- No need for active/verified/scored collections to coexist.
- No need to create `VerifiedProgress` and `ScoredProgress` only to discard them immediately for another record.
- Limits memory passes and keeps temporary state in scalar local variables.
- Makes output creation time and temporary data scope easy to identify.

However, **loop fusion must preserve semantic ordering**. If the original version validates all rows before writing anything, whereas the fused version writes each row immediately upon seeing it, an error near the end could leave **partial side effects**. Therefore, the example builds output only in memory and does not write to a database or send emails inside the loop. If batch-level all-or-nothing validation is a hard contract, validate everything before publishing, or hold an unpublished staging result.

### 6.1. Single-Pass Processing Does Not Mean One Giant Function

Reducing intermediate objects does not require cramming all business logic into a single method. You can keep:

- `validateIds(...)` and `validateCounts(...)` returning `void` or typed error results.
- `toBasisPoints(...)` taking primitive ints and returning an int.
- `deriveStatus(...)` returning an enum.
- `processOne(...)` creating only the **output record** when needed.

These helpers can be inlined by the JIT. The goal is **clean responsibility boundaries with minimal wasted allocation**, not eliminating function names, type safety, or testability.

## 7. Complete Java 17 Example: Comparing Two Equivalent Pipelines

This code demonstrates two ways to express the **same computation**. It is a correctness check, not a JMH benchmark.

### 7.1. Source Code

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class TransformChainDemo {
    enum State { NOT_STARTED, IN_PROGRESS, COMPLETED }

    record RawProgress(
        String courseId,
        String learnerId,
        int completedLessons,
        int totalLessons,
        boolean active,
        int sourceVersion
    ) {}

    record VerifiedProgress(
        String courseId, String learnerId,
        int completed, int total, int version
    ) {}

    record ScoredProgress(
        String courseId, String learnerId,
        int bps, State state, int version
    ) {}

    record ProgressProjection(
        String courseId, String learnerId,
        int completionBps, State state, int sourceVersion
    ) {}

    static boolean active(RawProgress row) {
        return Objects.requireNonNull(row, "row").active();
    }

    static String checkedId(String id, String field) {
        if (id == null || id.isBlank() || id.length() > 128) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return id; // Do not alter identity.
    }

    static void validateCounts(int completed, int total, int version) {
        if (total < 0 || completed < 0 ||
            completed > total || version < 0) {
            throw new IllegalArgumentException("Invalid counts/version");
        }
    }

    static VerifiedProgress verify(RawProgress row) {
        String course = checkedId(row.courseId(), "courseId");
        String learner = checkedId(row.learnerId(), "learnerId");
        validateCounts(row.completedLessons(), row.totalLessons(),
                       row.sourceVersion());
        return new VerifiedProgress(
            course, learner, row.completedLessons(),
            row.totalLessons(), row.sourceVersion()
        );
    }

    static int basisPoints(int completed, int total) {
        if (total == 0) return 0;
        // Use long before multiplying to prevent int overflow.
        return (int) ((completed * 10_000L + total / 2L) / total);
    }

    static State stateOf(int completed, int total) {
        if (completed == 0) return State.NOT_STARTED;
        return completed == total ? State.COMPLETED : State.IN_PROGRESS;
    }

    static ScoredProgress score(VerifiedProgress row) {
        return new ScoredProgress(
            row.courseId(), row.learnerId(),
            basisPoints(row.completed(), row.total()),
            stateOf(row.completed(), row.total()),
            row.version()
        );
    }

    // Version 1: materialize at every stage boundary.
    static List<ProgressProjection> materialized(
            List<RawProgress> input) {
        List<RawProgress> activeRows = input.stream()
            .filter(TransformChainDemo::active)
            .toList();
        List<VerifiedProgress> verified = activeRows.stream()
            .map(TransformChainDemo::verify)
            .toList();
        List<ScoredProgress> scored = verified.stream()
            .map(TransformChainDemo::score)
            .toList();
        return scored.stream()
            .map(r -> new ProgressProjection(
                r.courseId(), r.learnerId(),
                r.bps(), r.state(), r.version()))
            .toList();
    }

    // Version 2: create only projections, keeping no intermediate DTOs.
    static List<ProgressProjection> fused(
            List<RawProgress> input) {
        ArrayList<ProgressProjection> output = new ArrayList<>();
        for (RawProgress raw : input) {
            RawProgress row = Objects.requireNonNull(raw, "row");
            if (!row.active()) continue;

            String course = checkedId(row.courseId(), "courseId");
            String learner = checkedId(row.learnerId(), "learnerId");
            int completed = row.completedLessons();
            int total = row.totalLessons();
            int version = row.sourceVersion();
            validateCounts(completed, total, version);

            output.add(new ProgressProjection(
                course, learner,
                basisPoints(completed, total),
                stateOf(completed, total),
                version
            ));
        }
        // Return an unmodifiable list without exposing the builder.
        return List.copyOf(output);
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<RawProgress> input = List.of(
            new RawProgress("C", "L1", 0, 8, true, 1),
            new RawProgress("C", "L2", 3, 8, false, 2),
            new RawProgress("C", "L3", 6, 8, true, 3),
            new RawProgress("C", "L4", 8, 8, true, 4),
            new RawProgress("C", "L5", 0, 0, true, 5)
        );

        List<ProgressProjection> a = materialized(input);
        List<ProgressProjection> b = fused(input);
        check(a.equals(b), "Different output");
        check(a.size() == 4, "Unexpected row count");
        check(a.get(1).completionBps() == 7500, "Wrong BPS");
        check(a.get(3).state() == State.NOT_STARTED, "Wrong zero-total");

        try {
            fused(List.of(new RawProgress(
                "C", "L6", 9, 8, true, 0
            )));
            throw new AssertionError("Invalid row accepted");
        } catch (IllegalArgumentException expected) {
            // Invalid active data is expected to be rejected.
        }

        System.out.println("PASS; projections=" + b.size());
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac --release 17 TransformChainDemo.java
java TransformChainDemo
~~~

Expected output:

~~~text
PASS; projections=4
~~~

### 7.2. What Actually Changed?

| Characteristic | `materialized` | `fused` |
|---|---|---|
| Filter/validation contract | Validates only active rows | Preserved |
| Output ordering | Follows active row order | Preserved |
| Programmatic intermediate lists | `activeRows`, `verified`, `scored` | None |
| Per-row intermediate records | `VerifiedProgress`, `ScoredProgress` | None |
| Output records | Yes, one `ProgressProjection` per active row | Yes, identical |
| Result list mutable via API? | No (`Stream.toList()`) | No (`List.copyOf`) |
| DB/network write side effects | None | None |

`fused` still creates an `ArrayList` builder and a `List.copyOf` result. This deliberately protects output from exposing a mutable builder; on a hot path, you could consider transferring ownership of an internal list under a different contract, but never weaken API immutability arbitrarily.

### 7.3. What Not to Infer From This Example

- You do not know exact **heap allocations** after JIT optimization. Having `new` in source code does not mean an object escapes and lives on the heap.
- You do not know which version is faster without proper benchmarking.
- Large differences are not guaranteed if the dataset fits in cache.
- The example does not include JSON decoding, DB writes, or serialization.
- Loop fusion does not automatically produce SIMD, especially when output consists of allocating record objects.

**Do not optimize merely to make source-level object counts look pretty while ignoring correctness and end-to-end cost.**

## 8. Preserving Logical Boundaries Without Keeping Full Intermediate Values

Not every transformation step needs its own result collection:

~~~text
Responsibilities:
  validate(row)
  normalize(row)
  compute(facts)
  makeProjection(result)

Execution:
  for each row:
      facts = validated scalar values
      result = computed scalar values
      output.add(projection)
~~~

Here we separate **responsibilities** via helpers or interfaces without forcing every stage to allocate a new object. A key idea in DOP is that **data contracts exist independently of the number of materializations**.

### 8.1. When an Intermediate Type Still Has Value

Keep `VerifiedProgress` (or an equivalent typed facts representation) when:

- Multiple different processors reuse the validated data.
- Data must be handed across threads/processes with a clear immutability contract.
- Snapshots/checkpoints of that stage must be persisted.
- Input error analysis and reconciliation are needed.
- Adding the type reduces the risk of using unvalidated data across multiple code paths.

A reasonable optimization can be **materializing once at a key boundary**, then running internal computations in batches, rather than collapsing everything into one untestable loop.

## 9. Fusion Must Not Change Validation Order or Side Effects

Suppose the requirement is **every active row must be valid before any row is written**. If a pipeline:

~~~text
load batch -> validate all -> compute all -> transaction write
~~~

is rewritten as:

~~~text
for each row:
   validate row
   compute row
   write row immediately
~~~

then when row 999 fails, the previous 998 rows may already have been written. That is a **change in atomicity**, not merely an allocation optimization.

To optimize while preserving the contract, you can:

1. **Run a validation pass** over the whole batch, then compute+write into staging; publish via a transaction/manifest boundary.
2. **Fuse into an output staging area**, publishing nothing until all validation and computation succeed.
3. Use a **quarantine** with stable IDs if skipping invalid rows is permitted, committing quarantine state with the checkpoint.
4. Keep chunks small enough to complete one transaction before processing the next chunk.

Fusion can also alter exception ordering, logging, or resource closing times. Whenever those observable behaviors are part of the contract, verify them before fusing.

### 9.1. Does the Result Depend on Ordering?

Row-independent `map`-style operations generally fit single-pass processing. However:

- `sort` needs visibility across many elements and may force materialization.
- `groupBy` must maintain per-key state.
- `topK` must retain at least a candidate set.
- `distinct` needs auxiliary memory to detect duplicates unless input has special properties.
- `prefixSum` needs accumulated values and order.
- `window` needs data from neighboring rows.

Do not label all stateful operation memory as "unnecessary temporary objects." Often it is the **essential cost of the semantics**.

## 10. Preallocation: Reducing Array Resizing and Copying

`ArrayList` uses an internal backing array with a capacity. Adding past capacity can require allocating a larger array and copying existing references. If the output size is known, you can pre-size:

~~~java
ArrayList<ProgressProjection> output =
    new ArrayList<>(expectedOutputCount);
~~~

However, two distinct cases exist:

| Input data | Is output size known? | Approach |
|---|---|---|
| No filtering; every input produces one output | Yes: equals `N` | Set capacity around `N` |
| Filtering by `active` with unknown selectivity | Not known reliably | Use estimated capacity or grow dynamically |
| Active bitmap/count already exists | Computable upfront | Count first then pre-size, **accounting for counting-pass cost** |
| Unbounded row/byte input | No | Use bounded batches instead of huge allocations |

Preallocation reduces grow/copy cycles in some workloads, yet **overallocation** increases peak heap and GC, especially when 95% of rows are filtered out. Measure total time and peak memory; do not blindly write `new ArrayList<>(input.size())` when output is typically 1%.

### 10.1. Reserving Capacity Is Not Creating Elements

In Java, `new ArrayList<>(capacity)` reserves room for adding elements. It does not automatically populate `capacity` output records, and initial `size()` remains 0.

Conversely, `Collections.nCopies` creates a list with a predetermined logical element count, not a capacity-reserving replacement for a builder. Understand this distinction when populating outputs via `add`.

## 11. Boxing, Unboxing, and Wrapper Objects on Hot Paths

Java generic collections typically store **object references**, not primitive values directly. Turning one million `int`s into `List<Integer>` involves:

- A structure holding many references.
- `Integer` wrappers or cached wrappers depending on values and boxing behavior.
- Pointer dereferences instead of a contiguous `int[]` array.
- Possible JIT optimization of some boxing/unboxing within narrow scopes.

For example:

~~~java
// Representation that can cause boxing and reference overhead.
java.util.List<Integer> scores = new java.util.ArrayList<>();
for (int i = 0; i < n; i++) {
    scores.add(i);
}

// Contiguous primitive representation.
int[] primitiveScores = new int[n];
for (int i = 0; i < n; i++) {
    primitiveScores[i] = i;
}
~~~

Do not try to calculate "one wrapper per value" solely from source code: `Integer.valueOf` caches certain values, and escape analysis/JIT can eliminate some objects. Still, when data must **live long-term inside a List**, wrappers and references can become a heavy burden.

### 11.1. Primitive Streams and Specialized Collections

~~~java
long total = java.util.Arrays.stream(primitiveScores)
    .asLongStream()
    .sum();
~~~

`IntStream`, `LongStream`, and `DoubleStream` express numeric operations without boxing every element into wrapper objects as `Stream<Integer>` would. For large sums, widening to `long` before summing can prevent `int` overflow if data ranges allow it.

For dense numeric data with millions of entries, `int[]`, `long[]`, `float[]`, or columnar buffers are prime candidates to benchmark. Do not convert your entire API to primitive arrays because of one hot kernel: separate business contracts from processing layouts.

### 11.2. `Optional` and `Result`: Preserve Semantics, Avoid Unnecessary Wrappers

`Optional<T>` is useful when an API returns a potentially absent value. However, wrapping every number in an `Optional` inside a huge loop can increase object traffic, especially when `T` is a primitive wrapper.

Standard APIs provide `OptionalInt`, `OptionalLong`, and `OptionalDouble` to represent primitive absence. In an already validated internal kernel:

~~~java
// Data uses a validity bitmap, avoiding Optional<Integer> per row:
boolean present = (validity[i >> 3] &
    (1 << (i & 7))) != 0;
if (present) {
    sum += values[i];
}
~~~

This code assumes `validity` is a `byte[]`, `values` is an `int[]`, the bitmap is LSB-first, arrays are sufficiently long, and bounds have been validated. Separate validity tracking can reduce objects, but you must preserve the **distinction between null and 0** plus all index invariants. Never remove `Optional` if an output can be absent and no other representation expresses that absence.

## 12. Buffer Reuse: Fewer Allocations, Stricter Ownership Requirements

Some transformations need temporary space to:

- Decode data in chunks.
- Prepare batches before sending to a database.
- Sort/collect intermediate indices.
- Compute histograms or partial aggregates.

If every batch allocates `int[] scratch = new int[capacity]` and discards it, consider **reusing buffers**.

~~~text
One worker:
  allocate scratch[capacity] once
       |
       +-> batch 1: write, use, finish
       +-> reset required portion
       +-> batch 2: write, use, finish
       +-> reset required portion
       '-- batch 3: ...
~~~

### 12.1. Scoped Scratch Example

~~~java
public final class IndexScratch {
    private int[] positions;

    public IndexScratch(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
        positions = new int[initialCapacity];
    }

    public int[] ensureCapacity(int required) {
        if (required < 0) {
            throw new IllegalArgumentException("Negative required");
        }
        if (required > positions.length) {
            positions = new int[required];
        }
        return positions;
    }
}
~~~

**Limitation of this API:** `ensureCapacity` returns an **internal mutable array**. It is safe only when a single owner uses the buffer within one phase and retains no view/alias across batches. This is **not a safe public API** to hand to untrusted callers or multiple concurrent workers.

In production, encapsulate scratch buffers inside a task/worker, bound their size, and return only a `usedLength` alongside clearly owned data. Never continue referencing a scratch buffer after it is reused.

### 12.2. Common Reuse Bugs

- Reading leftover data from a previous batch because the used portion was not reset.
- Returning a `subList` or `ByteBuffer.slice()` and then reusing the backing buffer.
- Passing a scratch buffer to multiple concurrent workers while writing.
- Retaining an oversized buffer in a pool after one anomalous request, keeping peak heap permanently high.
- Omitting clear, compaction, or contention costs when benchmarking.

**A pool is not automatically better than GC.** For many small, short-lived objects, modern JVMs allocate rapidly; improper pooling can cause memory retention, lock contention, and stale data leaks. Pooling is more commonly justified for large buffers, expensive native resources, or objects with heavy setup costs confirmed by profiling.

## 13. Lazy Iteration and Streaming: Avoid Holding the Entire Dataset

When input arrives from a file, database, or queue, the biggest optimization is sometimes not shrinking each record, but **not loading the entire dataset into RAM**.

~~~text
Full-load approach:
  load 5 million rows
    -> materialize 5 million RawRow
    -> materialize 5 million Output
    -> write

Bounded-batch approach:
  load at most B rows
    -> validate + compute B rows
    -> write/commit B rows
    -> release old batch
    -> load next batch
~~~

### 13.1. Java Driver for a Bounded Batch Chain

The following Java sketch reuses `fused` from Section 7. It demonstrates interface design and **does not replace database transactions**:

~~~java
record Page(
    List<TransformChainDemo.RawProgress> rows,
    long lastSequence
) {}

interface PageSource {
    Page loadAfter(String snapshotId, long cursor, int limit);
}

interface PageSink {
    // Must atomically write results + checkpoint or have an equivalent
    // recovery protocol. Must not confirm commit on failure.
    void commit(
        String snapshotId,
        long expectedSequence,
        long nextSequence,
        List<TransformChainDemo.ProgressProjection> projections
    );
}

static void runBatches(
    String snapshotId, PageSource source, PageSink sink,
    long initialCursor, int batchSize
) {
    if (batchSize < 1 || batchSize > 10_000) {
        throw new IllegalArgumentException("Invalid batch size");
    }
    long cursor = initialCursor;
    while (true) {
        Page page = source.loadAfter(snapshotId, cursor, batchSize);
        if (page.rows().isEmpty()) return;
        if (page.rows().size() > batchSize ||
            page.lastSequence() <= cursor) {
            throw new IllegalStateException("Invalid page");
        }
        var output = TransformChainDemo.fused(page.rows());
        sink.commit(snapshotId, cursor, page.lastSequence(), output);
        cursor = page.lastSequence(); // Advance only after confirmed commit.
    }
}
~~~

This code **depends on source guarantees**: all rows in an immutable snapshot have a stable cursor order, no skipped or duplicated records, and `lastSequence` accurately matches the last row. The driver checks minimal invariants and does not replace validation in `PageSource`.

When a page contains only inactive rows, `output` may be empty, yet **the checkpoint must still be committed** because those source rows were processed. Skipping the cursor update just because no output was produced can trap the job reading the same page forever.

If a page contains an invalid row, `fused` throws **before `sink.commit` is called**. If a commit succeeded but the response was lost, the worker must read the durable checkpoint on restart rather than assuming the commit never happened. Against a source mutating during reads, a bare keyset cursor alone does not provide a consistent snapshot.

### 13.2. Backpressure Prevents Buffers From Growing Without Bound

If the loader outpaces the writer, an unbounded queue accumulates batches and climbs in memory:

~~~text
Producer (read)  : 100 batches/sec
Consumer (write) :  10 batches/sec
Backlog          : +90 batches/sec if unbounded
~~~

Use queues bounded by **max bytes/batches**, semaphores for in-flight tasks, or a sequential load-one-page-and-commit pipeline. Memory bounding is part of the design, not something left for GC to sort out.

## 14. Zero-Copy Views and Slices: No Copy Does Not Mean Safe

Some APIs let you read a slice of data without allocating a payload copy:

- `List.subList(from, to)` creates a **view** over the source list per Java's contract.
- `ByteBuffer.slice()` creates a buffer view sharing content with the source buffer.
- `ByteBuffer.asReadOnlyBuffer()` creates a view prohibiting writes through **that view**, while backing data can still be modified through another alias.
- `Arrays.copyOfRange`, by contrast, **copies payload** into a new array.

### 14.1. `ByteBuffer` Example

~~~java
import java.nio.ByteBuffer;

ByteBuffer parent = ByteBuffer.wrap(new byte[]{10, 20, 30, 40});
parent.position(1);
parent.limit(3);

ByteBuffer view = parent.slice().asReadOnlyBuffer();
// view contains two bytes: 20, 30.

parent.put(1, (byte) 99);
// view.get(0) now observes 99 even though view itself is read-only.
~~~

**A read-only view is not an immutable snapshot.** If the contract requires data to remain unchanged during processing, guarantee no writer can modify the backing buffer, or copy at the boundary.

### 14.2. Views Can Keep Large Buffers Alive Long-Term

A tiny slice of a large byte buffer can retain a reference to the backing storage, preventing the large region from being freed while the view lives. Thus, saving one copy on the current request can **increase retained memory** over time.

For off-heap or native memory, beyond ownership you must also manage close/release lifecycles per the API. Never leave a view pointing to memory that has been freed or returned to a pool for another task.

### 14.3. When Is Zero-Copy Appropriate?

| Condition | Recommendation |
|---|---|
| Consumer processes immediately, within backing buffer lifetime | View/slice can be appropriate |
| Consumer holds data longer than producer | Copy or transfer ownership |
| Another writer mutates the backing buffer | Do not treat a read-only view as a snapshot |
| Large, rarely mutated payload with many short-lived readers | Immutable shared buffer with clear ownership |
| Buffer is reused via a pool | Never let views/aliases outlive pool return |

Do not measure performance by "zero copies" if retention, synchronization, or cache misses rise instead.

## 15. When to Use Columnar Layouts or Primitive Buffers

Eliminating intermediate DTOs is one level of optimization. When a kernel processes **millions of homogeneous values**, data layout choice can matter even more:

~~~text
Object rows (logical AoS):
  [RawRowRef0, RawRowRef1, RawRowRef2, ...]
   |           |           |
   v           v           v
  scattered objects on the heap

Primitive columns (SoA):
  completed: [2, 6, 5, ...]
  total:     [8, 8, 8, ...]
  active:    [1, 1, 0, ...]
~~~

For a loop computing `completionBps`, primitive columns can help:

- Eliminate per-row objects in the hot compute area.
- Read needed fields more contiguously, with less pointer chasing.
- Control output buffers and avoid boxing.
- Create vectorization/batching opportunities depending on computation and JVM.

However, converting object rows into SoA also **allocates buffers and copies data**. If an API processes once and immediately returns row-wise JSON, conversion can raise total cost. If data is already in SoA or computed over many passes before output, conversion may pay off.

### 15.1. Logical Layout Differs From Physical Layout

`record Progress(int completed, int total)` defines schema and equality. `List<Progress>` is still a collection of **references** to record objects, not an inline array of primitive structs.

An application can use records at the API boundary and `int[]`/`float[]` inside the kernel. There is no contradiction: records provide the **contract**, while columns provide the **processing layout**.

### 15.2. Trade-Off Between Fusion and Vectorization

If a fused loop parses strings, validates IDs, allocates result objects, and performs arithmetic all together, the compiler may struggle to vectorize the arithmetic. Sometimes **loop fission** (splitting passes back apart) yields a uniform numeric kernel over typed/primitive arrays that benefits SIMD and caches.

Therefore, "fuse every loop to eliminate allocations" has limits. A practical choice may be:

1. Parse + validate into columns reused across multiple passes.
2. Compute using a columnar kernel (without per-element DTOs).
3. Construct result DTOs right when emitting at the API boundary.

This is **deliberate materialization at high-value boundaries**, not a rejection of reducing wasteful intermediates.

## 16. TypeScript/JavaScript: `Array.map` and `filter` Differ From Java Streams

In JavaScript, `Array.prototype.filter` and `map` normally **allocate a new result array** per their contract:

~~~typescript
type Row = Readonly<{
  id: string;
  completed: number;
  total: number;
  active: boolean;
}>;

const rows: readonly Row[] = [
  { id: "L1", completed: 2, total: 8, active: true },
  { id: "L2", completed: 0, total: 8, active: false }
];

const ids = rows
  .filter(row => row.active)
  .map(row => ({ ...row, ratio: row.total === 0
    ? 0 : row.completed / row.total }))
  .map(row => row.id);
~~~

This chain builds multiple arrays, and the object spread in `map` allocates a new object per active element. It **differs from lazy intermediate operations** in Java Streams.

For a hot kernel, a single pass can be written:

~~~typescript
function activeIds(rows: readonly Row[]): string[] {
  const result: string[] = [];
  for (const row of rows) {
    if (!row.active) continue;
    // If the contract required computing ratio, do it here;
    // this example only needs IDs so it skips computing/allocating ratio.
    result.push(row.id);
  }
  return result;
}
~~~

**Equivalence note:** `activeIds` returns only IDs, so it matches the chain above **only when computing `ratio` has no side effects and no validation rules**. If the mapping performs validation, throws exceptions, or logs, omitting it changes semantics.

In TypeScript, `readonly Row[]` is a **type-check-time** restriction; it does not freeze the array at runtime. If a shared snapshot must remain unmodifiable by callers, enforce proper copying or ownership. `Object.freeze` usually protects only one level shallowly and is not a synchronization mechanism for `SharedArrayBuffer`.

### 16.1. `TextEncoder`, Parsing, and Serialization

A transformation chain can allocate many objects/byte buffers when repeated:

~~~text
JSON text -> object -> normalized object -> string
          -> UTF-8 buffer -> copied network buffer
~~~

Optimization opportunities:

- Parse JSON **once** at the boundary; do not re-stringify/re-parse between internal functions.
- Avoid chained object spreads just to tweak one field when you can construct the final output directly.
- Use streaming parsers/serializers where resources and libraries support them.
- Avoid repeatedly UTF-8 encoding/decoding identical content within a batch.
- Never return a shared mutable buffer directly across multiple requests.

Do not promise "zero-copy network writes" merely because an API accepts a `Uint8Array`; the runtime, TLS, transport, and libraries may still copy.

## 17. Multi-Worker Processing: Private Scratch and Disjoint Outputs

When multiple workers process partitions of a dataset, reducing temporary objects must still respect **ownership**:

~~~text
         Shared input snapshot (read-only)
                    |
           +--------+--------+
           |                 |
        Worker 0          Worker 1
      rows [0, B)       rows [B, 2B)
           |                 |
       scratch0           scratch1
           |                 |
       output0            output1
           |                 |
           +--------+--------+
                    |
              Join / validate
                    |
               Write / publish
~~~

Multiple workers can **read the same snapshot** while writing only to:

- Worker-owned scratch buffers.
- Disjoint output partitions.
- Or shared state properly synchronized via mutexes, atomics, or transactions.

### 17.1. Never Share an Unowned Scratch Pool

If two workers receive the same `int[] scratch` and write to it, results corrupt and a data race occurs. A shared pool must enforce **borrow → exclusive ownership → return**. Never return a buffer to the pool while a worker still holds a view.

A practical alternative is `ThreadLocal<Scratch>`, though it has trade-offs:

- Long-lived thread pools can keep large scratch buffers alive indefinitely.
- If a task hops threads, thread-local is not logically task-local.
- Virtual threads and scheduling models can make thread-local scratch unsuitable for some workloads.
- You still need release mechanisms and upper memory bounds.

For batch pipelines, **task/chunk-scoped ownership** is usually easier to reason about and bound.

### 17.2. False Sharing Differs From a Data Race

Two workers writing to different indices on the same cache line typically do not cause a data race, yet can suffer **false sharing**: cache-coherence traffic as cores contend for ownership of the same line.

Separating buffers or partitioning by chunk/cache line can mitigate this. However, never pad every structure mechanically because padding increases footprint and can hurt locality. **Profile before optimizing.**

### 17.3. Durable Persistence Requires Its Own Strategy

Suppose output is computed in RAM and a writer persists it to a database. If a crash occurs after DB commit but before acknowledgment, retries may replay the operation. Per-worker scratch buffers do not solve this:

- Use idempotent upserts keyed by entity ID and version where appropriate.
- Persist checkpoints in the same transaction as results, or use an equivalent recovery protocol.
- Avoid non-transactional `counter += 1` without deduplication when jobs can replay.
- For atomic snapshot outputs, write to staging and publish a manifest/version once all chunks finish.

**Correctness and memory management go hand in hand:** allocation optimizations must never blur transaction boundaries or expose partial states.

## 18. GC, JIT, and Escape Analysis: Do Not Infer Heap Usage From `new`

The JVM can allocate short-lived objects rapidly using thread-local allocation buffers, yet high live-object counts or heavy allocation rates can still make GC a noticeable cost.

Key mechanisms:

- **Young-generation GC:** reclaims most short-lived objects in generational collectors; collection frequency, throughput, and pauses depend on collector/JDK.
- **Allocation rate:** bytes allocated per unit of time or per operation. Can be high even when live heap is small.
- **Retained heap:** objects kept alive by references and not yet reclaimable; distinct from cumulative allocations.
- **Escape analysis:** JIT determines whether an object escapes a scope, enabling optimizations such as scalar replacement.
- **Scalar replacement:** replaces a narrowly scoped object with its constituent field values rather than allocating an actual heap object when optimizations allow.
- **Inlining:** lets the compiler see through helpers and recognize that a temporary object need not exist.

### 18.1. When JIT Can Optimize Away Temporary Objects

Example:

~~~java
record Pair(int a, int b) {}

static int sumPair(int x, int y) {
    Pair p = new Pair(x, y);
    return p.a() + p.b();
}
~~~

Under favorable conditions, the JIT can replace `p` with two scalars, avoiding an actual heap object. However:

- This optimization **is not guaranteed by the Java language**.
- If the reference escapes, is stored in a collection, or passes through an opaque API, the object may still have to be allocated.
- Different code paths can be JIT-optimized differently depending on execution profiles.
- Records hold no exclusive privilege for scalar replacement; ordinary classes can be optimized too.

Consequently, removing a `new Pair` in source code might yield **zero allocation change** on a warmed-up machine, or a major win on another path. Always measure.

### 18.2. Allocation Pressure, GC Pauses, and p95 Latency

A transformation can achieve high average throughput while triggering GC cycles that spike request latency:

~~~text
Many small requests:
  allocate -> allocate -> allocate -> GC pause -> ...

Signals to examine:
  bytes allocated / operation
  allocation rate
  GC pauses (distribution, not just total)
  live heap / peak heap
  latency p50 / p95 / p99
  end-to-end pipeline throughput
~~~

You cannot assume cutting allocations by 30% guarantees cutting latency by 30%. GC responds to thresholds, live set, heap size, collector, CPU, and background load; relationships can be non-linear.

### 18.3. Object Pooling Can Backfire

A pool holding thousands of DTOs can:

- Force objects to survive multiple GC cycles and inflate live heap.
- Require resetting many fields, risking missed sensitive-data cleanup.
- Cause contention when multiple workers borrow/return.
- Permit stale references after release, causing aliasing or corrupt state.

Prefer reducing materializations, keeping scalars, or using local buffers before building a custom pool. Whenever pooling is considered, compare it directly against normal allocation on the same JDK and workload.

## 19. Memory Models and Break-Even Thresholds for Forming Hypotheses

Suppose each active row goes through two temporary DTOs, one output record, and several reference lists. Without knowing exact runtime sizes, we can write a rough model:

\[
M_{\mathrm{extra}}
\approx
A\times(S_{\mathrm{verified}}+S_{\mathrm{scored}})
+ A\times R_{\mathrm{list\ refs}}
+ M_{\mathrm{list\ metadata}},
\]

where:

- `A` is the number of active rows.
- `S_verified` and `S_scored` are the effective footprints of the intermediate records.
- `R_list refs` is the footprint of references across intermediate lists.
- `M_list metadata` is list structure overhead, spare capacity, and alignment.

This is an **estimation** model, not actual HotSpot byte counts. Object headers, compressed references, padding, GC, escape analysis, and collection implementations all alter real numbers.

### 19.1. Count Logical Objects First, Measure Bytes Second

Suppose `N = 1,000,000`, active ratio 60%, `A = 600,000`:

- The multi-pass version **expresses in source** 600,000 `VerifiedProgress` and 600,000 `ScoredProgress` instances, plus 600,000 output records.
- The fused version expresses only 600,000 output records plus the result list builder.
- Source-level temporary records avoided: **1,200,000**.

These are **language-level instances along the execution path**, not measured post-JIT heap allocations. Do not multiply by a fixed object size without measuring on the runtime.

### 19.2. Reducing Intermediates While Adding Conversion

An end-to-end time model:

\[
T_{\mathrm{total}}
=
T_{\mathrm{load}}
+T_{\mathrm{transform}}
+T_{\mathrm{compute}}
+T_{\mathrm{write}}
+T_{\mathrm{GC/overhead}}.
\]

This approximates a sequential pipeline; when stages overlap, wall-clock total is not simply the sum of stage times.

If converting to SoA adds `T_convert` while reducing kernel cost from `K_old` to `K_new` over `R` uses, the idealized break-even condition is:

\[
R(K_{\mathrm{old}}-K_{\mathrm{new}})
> T_{\mathrm{convert}}
\]

(when `K_old > K_new` and other costs remain equal).

Purely mathematical illustration: paying 15 ms to convert layout while saving 0.25 ms per kernel pass requires **more than 60 passes** for total time to drop under this model. This is not a measured benchmark.

### 19.3. Peak Memory Is Not Just Live Objects at the End

A pipeline might produce 100 MB of output yet have a much larger peak RAM because inputs, intermediates, scratch buffers, serializer buffers, and unreclaimed GC garbage coexist at a single point in time.

Therefore compare:

- Total allocated bytes (allocation work).
- Live heap after GC or at defined checkpoints.
- Process peak heap / RSS.
- Direct/off-heap buffers if present.
- Queue / in-flight batch sizes.
- Actual GC latency and throughput.

A design holding few long-lived objects while allocating many short-lived ones behaves differently from one allocating rarely while holding a huge buffer in a cache/pool.

## 20. How to Benchmark Temporary Object Reduction on the JVM

First, **verify both variants produce identical output**. Only after correctness PASSes should you compare timing, bytes allocated, and GC.

### 20.1. Two Measurement Layers

**Microbenchmark:** using the same pre-built input list, measure `materialized(input)` vs. `fused(input)`, ensuring results are consumed. The goal is isolating transformation and materialization costs.

**End-to-end benchmark:** from reading data, parsing/validating, transforming, and computing to writing results and serializing. The goal is seeing whether real users or jobs benefit after all stages are included.

Metrics to record:

| Metric | Unit | Meaning |
|---|---|---|
| Throughput | rows/s or operations/s | Volume of completed work |
| Latency median/p95 | ms | Processing time per request/batch |
| Allocation | bytes/op or bytes/row | Allocation volume driven by the transform |
| GC | pause time, event count | Collection cost and pause distribution |
| Peak heap/RSS | MB or GiB | Memory budget and OOM risk |
| CPU samples | % or sample count | Where CPU spends time |
| Output checksum/equality | PASS/FAIL | Proof of correctness |

### 20.2. Test Across Scales and Distributions

| Variable | Levels to test |
|---|---|
| Row count `N` | Small, fits in cache, larger than LLC, millions |
| Active ratio | 1%, 50%, 99%, 100% |
| ID/string length | Short, long, skewed distributions |
| Invalid data rate | 0% plus dedicated invalid test suites |
| Batch size | 100, 1,000, 10,000, or byte-bounded |
| Facts reuse count | Single consumer, multiple consumers |
| Output type | Record list, primitive columns, streaming writer |
| Concurrency | 1 and multiple workers, with proper ownership |

Testing only 100 active rows with short IDs can severely misjudge costs for systems handling millions of variable-length rows. Use fixed seeds for synthetic datasets, and test across multiple seeds and representative distributions.

### 20.3. Use JMH Instead of Naive `nanoTime` for Microbenchmarks

For Java, **Java Microbenchmark Harness (JMH)** is the standard choice for JVM microbenchmarking. Example skeleton:

~~~java
// Illustrative skeleton; requires adding the JMH dependency.
// Class/method names refer to Section 7.
@org.openjdk.jmh.annotations.State(
    org.openjdk.jmh.annotations.Scope.Thread
)
public class TransformBenchmark {
    java.util.List<TransformChainDemo.RawProgress> input;

    @org.openjdk.jmh.annotations.Setup(
        org.openjdk.jmh.annotations.Level.Trial
    )
    public void setup() {
        // Generate input once; vary N/active ratio via @Param
        // in real benchmarks. Do not measure input generation here.
        input = java.util.List.of(
            new TransformChainDemo.RawProgress(
                "C", "L1", 3, 8, true, 1
            )
        );
    }

    @org.openjdk.jmh.annotations.Benchmark
    public void materialized(
        org.openjdk.jmh.infra.Blackhole bh) {
        bh.consume(TransformChainDemo.materialized(input));
    }

    @org.openjdk.jmh.annotations.Benchmark
    public void fused(
        org.openjdk.jmh.infra.Blackhole bh) {
        bh.consume(TransformChainDemo.fused(input));
    }
}
~~~

This is a **benchmark skeleton requiring JMH**, not a standalone Java file runnable via `javac --release 17` alone. A single-row `List.of` input is far too small for performance conclusions, so real tests must sweep `N`, active ratios, and sizes exceeding cache. Using JMH's `gc` profiler lets you compare bytes allocated/op under appropriate runtime settings.

### 20.4. Flight Recorder, GC Logs, and Heap Profiling

Beyond JMH, useful JVM tools include:

- **Java Flight Recorder (JFR):** captures runtime events, allocation samples, and GC according to recording config.
- **JDK Mission Control (JMC):** analyzes JFR recordings.
- **GC logs:** observe allocation pressure and collector pauses; on HotSpot JDK 17, logging can be configured with appropriate `-Xlog:gc*` flags.
- **Heap profiler / allocation profiler:** identifies frequently created or long-retained object types.
- **Async-profiler or equivalent tools:** inspects CPU/allocations where supported by the environment.

When reading allocation samples, remember **sampling is not an exact count of every allocated object**. Match the tool and configuration to the question being asked.

### 20.5. Reducing Measurement Bias

- Warm up the JVM and run multiple independent iterations; never conclude from the first run.
- Keep JDK, GC, heap flags, CPU, and dataset identical across variants.
- Record wall-clock time, bytes allocated, GC, and output correctness.
- Exclude input generation when isolating a kernel.
- **Include input generation/conversion** in end-to-end benchmarks.
- Consume outputs to prevent dead-code elimination; never benchmark a calculation the JIT removes.
- For mutating pipelines, reset inputs or clone identical snapshots before each run.
- Alternate or randomize configuration run order.
- Never toggle a JIT/GC option exclusively for the variant you want to look good.

**There is no fixed speedup** from removing an intermediate record. Metrics shift with JIT, GC, active ratio, object size, and workload.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `toList()` after every `map` only to feed the next step | Many intermediate collections, retained references | Use a lazy pipeline or an appropriate loop |
| Claiming every Java Stream `map` creates a list | Misunderstands lazy Streams | Distinguish intermediate operations from terminal ones |
| Deleting validation to save objects | Corrupt output or missed invalid data | Keep validation; drop unneeded objects, not invariants |
| Fusing compute and DB writes row by row | Late errors leave partial side effects | Stage/transact and checkpoint explicitly |
| Replacing `List.copyOf` with an unprotected shared view | Callers or other writers mutate snapshots | Enforce ownership or defensive copies |
| Using `new ArrayList<>(N)` when only 1% of rows survive | Overallocates and inflates peak memory | Estimate selectivity or let it grow |
| Pooling all small DTOs | Large live heap, hard resets, lock contention | Measure GC first; prefer removing intermediates |
| Reusing scratch without clearing/tracking `usedLength` | Reads stale data, leaks information | Reset under control and enforce scope |
| Returning a slice and putting the backing buffer back in a pool | View reads new data or gets overwritten | Copy or transfer ownership |
| Treating a read-only `ByteBuffer` as immutable data | Another alias still mutates backing bytes | Forbid concurrent writers or copy snapshots |
| Using `List<Integer>` in dense kernels without checking boxing | Adds wrappers/references and poor locality | Benchmark primitive arrays/`IntStream` |
| Fusing `sort`/`groupBy` as if they were independent maps | Breaks semantics | Keep state required by the operation |
| Using SoA while omitting conversion cost in benchmarks | Picks the wrong approach for short requests | Measure both kernel and end-to-end |
| Only counting `new` in source code | Ignores JIT scalar replacement and GC | Measure actual allocated bytes/op |
| Measuring allocated bytes while ignoring peak memory | Misses buffers retained too long | Measure retention and RSS too |
| Benchmarking variants on different datasets | Unfair conclusions | Identical inputs, ordering, active ratio, outputs |
| Assuming an immutable output List makes the whole record graph deeply immutable | Elements may hold mutable references | Control components and aliases |
| Ignoring backpressure | Queues grow without bound even with small batches | Bound queues/in-flight bytes |
| Optimizing allocations while breaking retryability | Duplicate writes or skipped pages | Preserve idempotency/transactions/checkpoints |

## 22. Controlled Optimization Workflow

**Step 1 — Map the current transformation chain.** List every input/output type, `toList` call, `new DTO`, clone, serialization, and retention point.

**Step 2 — Lock down the contract.** Which rows are filtered, does validation happen before/after filtering, what is the output order, do errors abort the whole batch, and may state be partially published?

**Step 3 — Measure the baseline.** Throughput, latency, allocated bytes/op, GC, peak heap, and correctness of the current pipeline.

**Step 4 — Find intermediates with no other consumers.** Prioritize removing collections/DTOs created solely to feed the very next step when no checkpoint/snapshot is needed.

**Step 5 — Try lazy chaining or loop fusion.** Keep named validation/compute helpers, avoid side effects inside hot loops, and build final output directly.

**Step 6 — Test equivalence.** Identical input → identical output and errors; test ordering, nulls, `total=0`, invalid rows, aliasing, and varied batch sizes.

**Step 7 — Optimize builders/buffers.** Preallocate based on selectivity, scope scratch to owners, bound batches, and never expose mutable backing buffers.

**Step 8 — Measure end-to-end.** Include conversion, GC, serialization, DB writes, and memory footprint. If throughput rises while p95/peak heap worsens, revisit product criteria.

**Step 9 — Change layout only when workload justifies it.** Primitive arrays/SoA/AoSoA can boost locality and help SIMD, yet conversion and column-sync costs must be measured.

**Step 10 — Finalize decision and keep regression tests.** Document JVM config, data, benchmarks, and correctness/memory/latency trade-offs so you can re-measure after JDK or GC upgrades.

## 23. Practice Exercises

### Exercise A — Classifying Intermediates in a Pipeline

Given: `filter(...).toList()`, `map(Verified::new).toList()`, `map(Scored::new).toList()`, `map(Projection::new).toList()`. Identify which intermediate collections/records have no other consumers and can be removed.

**Passing criteria:** distinguish terminal-created lists from `map`-created objects; do not claim Stream intermediates always materialize.

### Exercise B — Two Versions, Identical Output

Run `TransformChainDemo` with 1,000 rows at active ratios of 1%, 50%, and 99%. Verify `materialized(input).equals(fused(input))` and output order. Test invalid active counts, invalid inactive counts, null elements, and `totalLessons=0`.

**Passing criteria:** both variants produce identical outputs/exceptions per contract; do not drop validation just for speed.

### Exercise C — Preallocation and Selectivity

With `N=1,000,000` and 2% active ratio, compare `new ArrayList<>()`, `new ArrayList<>(N)`, and an estimated-capacity builder. Measure bytes allocated, peak memory, time, and output count.

**Passing criteria:** observe how excessive preallocation raises memory; do not treat fewer resizes as the sole goal.

### Exercise D — Buffer Reuse and Aliasing

Write a worker using `int[] scratch` to hold filtered indices across two consecutive batches. Intentionally retain a reference to batch 1 and then reuse `scratch` for batch 2. Explain the bug and fix it with copying or ownership transfer.

**Passing criteria:** prevent consumers from reading data after the backing buffer is reused; manage `usedLength` and resets.

### Exercise E — Streaming With Checkpoints

A source has 2,500 rows with a 1,000-row batch limit. Sketch loading three pages, computing projections, and committing checkpoints. One page contains only inactive rows; explain why the checkpoint must still advance. Add a scenario where a crash happens after commit but before response.

**Passing criteria:** never load the full dataset, never loop forever on an inactive page, and never assume timeout means uncommitted.

### Exercise F — Java vs. TypeScript

Write a TypeScript program using `rows.filter().map().map()` and a `for...of` version building output directly. Compare identical inputs/outputs and analyze intermediate arrays. Explain why that conclusion does not transfer mechanically to **one** Java Stream chain with a single terminal operation.

**Passing criteria:** distinguish eager array operations in JavaScript from lazy intermediate operations in Java Streams.

### Exercise G — Comparing `List<Integer>` and `int[]`

Given one million integers, measure summation time and allocated bytes for `List<Integer>`, `int[]`, and `IntStream`. State benchmark limitations including boxing caches, warm-up, and differing JIT optimizations.

**Passing criteria:** identical results, inputs, and arithmetic; do not invent a fixed speedup number.

### Exercise H — Recommending an Approach by Workload

One service parses 500,000 rows, normalizes 4 fields, runs one numeric calculation, and returns JSON immediately. Another system keeps the same data in RAM and runs calculations 1,000 times before exporting. Choose among fused rows, staged facts, SoA, and zero-copy views.

**Passing criteria:** compare build/conversion costs, reuse count, lifetimes, ownership, GC, and correctness; include a benchmark plan for both scenarios.

## 24. Self-Assessment Checklist

- [ ] Distinguish temporary objects, intermediate collections, and outputs that must persist.
- [ ] Know that allocation, retained heap, and data movement are separate cost categories.
- [ ] Understand that Java Stream intermediates are usually lazy, unlike `Array.map/filter` in JavaScript.
- [ ] Identify `toList/collect/toArray` calls that create materialization boundaries.
- [ ] Avoid claiming every `new` in source escapes into a heap allocation after JIT.
- [ ] Define data types/contracts before fusing transformation steps.
- [ ] Fuse validation/computation/output creation without dropping required checks.
- [ ] Avoid altering error ordering, filtering, or transaction atomicity.
- [ ] Know when `sort/groupBy/distinct/window` legitimately require state.
- [ ] Base preallocation on actual output ratios rather than blindly using input size.
- [ ] Understand boxing/unboxing and the potential benefits of primitive arrays.
- [ ] Enforce owner, lifetime, and `usedLength` policies when using scratch buffers.
- [ ] Never let buffer views outlive backing data or pool return.
- [ ] Distinguish read-only views from immutable snapshots.
- [ ] Apply backpressure/bounded batches when data sources are large.
- [ ] Know that SoA can aid locality/SIMD while factoring in conversion costs.
- [ ] Know that GC/escape analysis/allocators can cause results to vary by JDK.
- [ ] Measure allocated bytes/op, latency, throughput, GC, and peak memory.
- [ ] Test identical outputs, ordering, and errors before benchmarking.
- [ ] Document benchmark limitations and avoid fabricating performance results.

## Conclusion

**Reducing temporary objects in transformation chains** does not mean eliminating every record, DTO, or buffer. What matters is spotting where one step builds a collection or object that the very next step immediately consumes and discards, and evaluating whether you can process in one pass, keep values as scalars, or use clearly owned buffers.

In data-oriented programming, a sound pipeline preserves **input/output contracts, immutability, consistency, and recoverability**, while curbing unnecessary allocations, peak heap, and data movement. Verify correctness first, profile GC and memory on realistic workloads, and adopt fusion, streaming, preallocation, reuse, or columnar layouts only when system-wide benefits outweigh their cost and complexity.
