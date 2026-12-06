# Comparing Sequential and Parallel Execution Results

In the **Testing** chapter of the **DATA_PROCESSING** module, we must ensure that a pipeline normalizing, filtering, transforming, grouping, joining, and aggregating data still produces accurate results when moving from sequential Java Collections loops or the Stream API to `parallelStream()`, `ExecutorService`, batch workers, or streaming/distributed systems. Increasing thread counts can improve throughput, yet it can also expose bugs in shared mutable state, faulty result merging, dropped records, double counting, and schedule-dependent outputs.

**Sequential–parallel parity testing** uses an easily verifiable reference computation as an *oracle* and compares its results against parallel implementations on **the same dataset, the same rules, and the same time scope**. Beyond comparing final outputs, we must check intermediate invariants, state, error policies, and recovery capability.

After this lesson, you can:

- Define conditions under which results from two execution modes are considered equivalent.
- Write a Java 17 program comparing a sequential loop, `parallelStream()`, and batch chunking with `ExecutorService`/`Future`.
- Verify total row counts, key sets, grouped results, and per-group sums.
- Recognize the impact of ordering, non-associative `reduce`, floating-point arithmetic, and shared state.
- Construct boundary datasets, permutations, and repeated runs to detect schedule-dependent flakiness.
- Extend parity checks to batch jobs with restarts, windowed streaming data, and multi-partition distributed processing.

## 1. First Agree on What “Same Results” Means

Not every pipeline requires two lists to share the exact same order. Equivalence criteria depend on the processing step's contract:

| Problem | Equivalence Criterion | When to Pay Extra Attention |
| --- | --- | --- |
| Filtering transactions | Same set of kept IDs and values, no missing or extra items | If duplicate records are permitted, compare **multisets** (multiplicities), not just `Set` |
| Normalization | Same output per source ID | Unicode, timezone, null, rounding |
| Deduplication | One winning record per business key and priority order | Ties between versions require a deterministic tie-breaker |
| 1:1 or N:1 join | Same row count, matched/unmatched keys, and values | Join fan-out or dropped keys |
| `groupingBy` / aggregation | Same map from group key to count and sum | `Map` iteration order is normally meaningless |
| Sorting | Same order under the defined comparator | Comparator does not resolve tied values |
| Ordered report | Same rows at their specified positions | Requires explicit `ORDER BY` or sort keys |
| Multi-partition write | Same committed target state and processed record count | Retries, idempotency, checkpoints |

For example, `Map.of("HN", 3, "HCM", 2)` and `Map.of("HCM", 2, "HN", 3)` are **two equal maps under `Map.equals`**, even though their print orders differ. Conversely, for a time-ordered transaction log, swapping two events can make the output semantically wrong.

Comparison levels to combine:

1. **Per record:** ID, normalized fields, winning version, and join outcome.
2. **Per group:** `count`, `sum`, group keys that must or must not exist.
3. **Whole batch/window:** total input, filtered, succeeded, rejected, and failed counts.
4. **Target system:** committed state, duplicate-write IDs, retries, and checkpoints.

Comparing a single grand total is insufficient: if group HN is short by 100,000 VND and group HCM is over by 100,000 VND, the system-wide total remains unchanged.

## 2. Pick a Verifiable Sequential Oracle

An oracle is usually a straightforward loop calculation with minimal state and high readability. Never copy the exact same complex algorithm into both sequential and parallel versions and assume matching results mean correctness: **both can share the same business bug**.

A trustworthy test suite has three layers:

- **Hand-calculated examples:** small datasets with known expected values to confirm filter and aggregation rules.
- **Sequential oracle:** computes reference outputs across larger datasets.
- **Parallel variants:** run the same source through `parallelStream()` or chunked workers, comparing against the oracle and invariants.

Business example: count only transactions with `status = PAID`, keep zero-amount transactions, exclude `CANCELLED` and `PENDING`, and aggregate by `region`. Money is tracked in **integer Vietnamese Dong** using `long`; every addition uses `Math.addExact` to catch overflow rather than silently returning wrong sums.

Sample dataset:

| ID | Region | Status | Amount VND | Included? |
| --- | --- | --- | ---: | --- |
| T01 | HN | PAID | 100000 | Yes |
| T02 | HCM | PAID | 200000 | Yes |
| T03 | HN | PAID | 150000 | Yes |
| T04 | HCM | CANCELLED | 500000 | No |
| T05 | DN | PAID | 90000 | Yes |
| T06 | HCM | PAID | 300000 | Yes |
| T07 | HN | PENDING | 999000 | No |
| T08 | HCM | PAID | 0 | Yes |

Expected results:

| Region | PAID Count | Total VND |
| --- | ---: | ---: |
| DN | 1 | 90000 |
| HCM | 3 | 500000 |
| HN | 2 | 250000 |
| **All** | **6** | **840000** |

Having a zero-amount transaction, two excluded statuses, and multiple transactions per region exposes bugs that datasets with all positive amounts and a single status would miss.

## 3. Standalone Java 17 Example: Sequential, Parallel Stream, and Thread Pool

The code below uses **only the JDK 17 standard library**. It:

1. Builds immutable input data.
2. Computes results with a sequential `for` loop.
3. Computes results with `parallelStream()` and an associative collector.
4. Splits data into chunks submitted to `ExecutorService`, gathers `Future`s, and merges results.
5. Compares all three approaches against the hand-calculated answer.
6. Shuffles data order repeatedly to uncover algorithms that depend on order when business does not allow it.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.stream.Collectors;

public class SequentialParallelParity {
    record Tx(String id, String region, String status, long amountVnd) {}

    record Stats(long count, long amountVnd) {
        Stats add(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                Math.addExact(amountVnd, other.amountVnd)
            );
        }
    }

    static boolean paidAndValid(Tx tx) {
        if (tx == null || tx.region() == null
                || tx.region().isBlank() || tx.amountVnd() < 0) {
            throw new IllegalArgumentException("Invalid transaction data");
        }
        return "PAID".equals(tx.status());
    }

    // Oracle: simple loop, no state shared across threads.
    static Map<String, Stats> sequential(List<Tx> rows) {
        Map<String, Stats> totals = new HashMap<>();
        for (Tx tx : rows) {
            if (paidAndValid(tx)) {
                totals.merge(
                    tx.region(),
                    new Stats(1L, tx.amountVnd()),
                    Stats::add
                );
            }
        }
        return Map.copyOf(totals);
    }

    // Collector manages local results and invokes the combiner as needed.
    static Map<String, Stats> parallel(List<Tx> rows) {
        Map<String, Stats> result = rows.parallelStream()
            .filter(SequentialParallelParity::paidAndValid)
            .collect(Collectors.groupingBy(
                Tx::region,
                Collectors.reducing(
                    new Stats(0L, 0L),
                    tx -> new Stats(1L, tx.amountVnd()),
                    Stats::add
                )
            ));
        return Map.copyOf(result);
    }

    // Chunked version running on at most 3 separate workers.
    static Map<String, Stats> withFutures(List<Tx> rows)
            throws InterruptedException, ExecutionException, TimeoutException {

        ExecutorService pool = Executors.newFixedThreadPool(3);
        List<Future<Map<String, Stats>>> jobs = new ArrayList<>();
        try {
            final int chunkSize = 3;
            for (int start = 0; start < rows.size(); start += chunkSize) {
                int end = Math.min(start + chunkSize, rows.size());
                List<Tx> chunk = List.copyOf(rows.subList(start, end));
                jobs.add(pool.submit(() -> sequential(chunk)));
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);
            Map<String, Stats> combined = new HashMap<>();

            for (Future<Map<String, Stats>> job : jobs) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    throw new TimeoutException("Whole batch timed out");
                }
                Map<String, Stats> partial =
                    job.get(remaining, TimeUnit.NANOSECONDS);
                partial.forEach((region, stats) ->
                    combined.merge(region, stats, Stats::add)
                );
            }
            return Map.copyOf(combined);
        } catch (InterruptedException | ExecutionException
                | TimeoutException | RuntimeException e) {
            for (Future<Map<String, Stats>> job : jobs) {
                job.cancel(true);
            }
            throw e;
        } finally {
            pool.shutdownNow();
        }
    }

    static void assertSame(String label,
            Map<String, Stats> expected, Map<String, Stats> actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                label + " mismatch: expected=" + expected + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) throws Exception {
        List<Tx> rows = List.of(
            new Tx("T01", "HN",  "PAID",      100_000L),
            new Tx("T02", "HCM", "PAID",      200_000L),
            new Tx("T03", "HN",  "PAID",      150_000L),
            new Tx("T04", "HCM", "CANCELLED", 500_000L),
            new Tx("T05", "DN",  "PAID",       90_000L),
            new Tx("T06", "HCM", "PAID",      300_000L),
            new Tx("T07", "HN",  "PENDING",   999_000L),
            new Tx("T08", "HCM", "PAID",            0L)
        );

        Map<String, Stats> expected = Map.of(
            "HN",  new Stats(2L, 250_000L),
            "HCM", new Stats(3L, 500_000L),
            "DN",  new Stats(1L,  90_000L)
        );

        assertSame("Hand-calculated vs sequential",
                expected, sequential(rows));
        assertSame("Hand-calculated vs parallelStream",
                expected, parallel(rows));
        assertSame("Hand-calculated vs Future",
                expected, withFutures(rows));
        assertSame("Empty source", Map.of(), parallel(List.of()));

        // Invariant: permuting input does not alter aggregated results.
        for (int seed = 0; seed < 50; seed++) {
            List<Tx> shuffled = new ArrayList<>(rows);
            Collections.shuffle(shuffled, new Random(seed));

            assertSame("Sequential seed=" + seed,
                    expected, sequential(shuffled));
            assertSame("Parallel seed=" + seed,
                    expected, parallel(shuffled));
        }

        long totalCount = expected.values().stream()
            .mapToLong(Stats::count).sum();
        long totalAmount = expected.values().stream()
            .mapToLong(Stats::amountVnd).sum();
        if (totalCount != 6L || totalAmount != 840_000L) {
            throw new AssertionError("Total count/amount invariant failed");
        }

        System.out.println("PASS: sequential = parallelStream = Future");
        System.out.println("PASS: 50 permutations and per-region totals");
    }
}
```

Output when all parity checks pass:

```text
PASS: sequential = parallelStream = Future
PASS: 50 permutations and per-region totals
```

**Explanation of key choices:**

- `Tx` and `Stats` are Java `record`s holding immutable values. `List.of` holds test data; `List.copyOf` produces chunks whose structure cannot mutate while workers run.
- The sequential oracle calls `Map.merge` on a **per-invocation map**, never a map shared across threads.
- `parallelStream()` uses `Collectors.groupingBy` and `reducing`, so the framework creates and merges local containers per the collector contract. There is no need to call `synchronized` or update a shared `HashMap` inside lambdas.
- `Stats.add` sums count and amount; overflow-checked integer addition matches non-negative sums in the example. It is associative with identity element `Stats(0,0)`.
- `Map.equals` compares exact key sets and `Stats` values, independent of `HashMap` print order. Comparing only the grand total while skipping per-region maps would miss offsetting errors.
- The `Future` version submits all chunks before reading results, enforces a **batch-wide deadline**, calls `cancel(true)` on failures, and shuts down the pool. `cancel(true)` only requests interruption; actual tasks must cooperate with interrupts to stop promptly.
- The 50-seed loop is a **repeatable probe**; it does not prove absence of race conditions under every thread schedule. True stress testing requires sufficiently large data, many runs, varying worker counts, and proper concurrency testing tools.

**Oracle limitation:** `sequential` and `parallel` share `paidAndValid`, so a wrong filter rule in that function would make both fail the same way. Hand-calculated tables, unit tests on status/boundary cases, and independent SQL verification catch such shared bugs.

## 4. Invariants to Check Before Comparing Results

A multi-step pipeline should record meaningful counters:

```text
rawCount
  → validatedCount + rejectedCount
  → selectedCount + filteredCount
  → dedupCount + supersededCount
  → matchedCount + unmatchedCount
  → aggregated groups
```

These equations hold only when **each row goes to exactly one classification branch per step**. With one-to-many joins or operators emitting multiple items per input, 1:1 row-count invariants cannot be applied mechanically.

| Stage | Suggested Invariant | Bugs Detected |
| --- | --- | --- |
| Normalization | Each valid input maps to one properly formatted output | Wrong code mapping, timezone error, dropped items |
| Filtering | `inputCount = keptCount + filteredCount` | Missing/extra rows, wrong `filter` logic |
| Dedup | `raw = selected + superseded` when no other rejections exist | Wrong key selection, keeping multiple winners |
| N:1 Join | `leftRows = matched + unmatched` with no fan-out | Duplicate dimension rows, unmatched keys |
| Aggregation | Sum of group counts and sums equals contributing items | Dropped groups, double counting, wrong merge |
| Partition | Disjoint union of partition keys equals source keys | Incomplete or overlapping partitioning |
| Writer | Unique output keys, committed count matches policy | Duplicate or missing writes on retry |

In the Java example, comparing by `region` is the critical check. If you only compare `sum(amountVnd)`, accidentally converting `"HN"` into `"HCM"` would leave the `840,000 VND` total unchanged.

### Verify Against the Same Snapshot

Two runs can only be compared when reading the exact same logical input set:

- With a DB, use the same transaction snapshot or a stable snapshot source; two queries on a live changing table can differ even when both algorithms are right.
- With files, verify file version/checksum and identical parser config.
- With APIs, mock/record responses or freeze captured inputs; calling an API twice may observe shifting data.
- With streaming, lock the exact event set and closed windows under the same watermark/allowed-lateness policy.

You cannot conclude parallel processing is wrong merely because the sequential version ran at 10:00 and the parallel version ran at 10:05 on two different snapshots.

## 5. Risk 1: Sharing Mutable Data Across Workers

A classic bug:

```java
// WRONG: HashMap and this update pattern are unsafe under concurrent calls.
Map<String, Long> sums = new HashMap<>();
rows.parallelStream()
    .filter(tx -> "PAID".equals(tx.status()))
    .forEach(tx -> sums.merge(
        tx.region(), tx.amountVnd(), Long::sum
    ));
```

This standalone snippet assumes `rows` has type `List<Tx>` with relevant imports. `HashMap` does not support concurrent writes like this. Two workers can read the same stale value and overwrite each other, causing **lost updates** or undefined behavior.

Fix by eliminating shared mutable state:

```java
Map<String, Long> sums = rows.parallelStream()
    .filter(tx -> "PAID".equals(tx.status()))
    .collect(Collectors.groupingBy(
        Tx::region,
        Collectors.summingLong(Tx::amountVnd)
    ));
```

`groupingBy` in a parallel stream uses collector mechanics to combine intermediate containers per contract rather than mutating a shared map via side effects. Note that `summingLong` does not report `long` overflow; monetary calculations requiring overflow detection should use explicit checks like `Stats.add` or `BigDecimal`.

`ConcurrentHashMap` and atomic `merge` can be used when shared state is genuinely necessary, yet you must reason about thread safety for the **entire operation** rather than assuming concurrent collections solve every concurrency issue. For reducible independent computations, local accumulation followed by merging is far easier to verify.

## 6. Risk 2: Non-Associative or Order-Dependent Merge Operations

Under parallel execution, frameworks may split data into chunks and merge them in a tree different from loop iteration order. Merge functions in `reduce`/collectors must satisfy their contract—specifically:

- **Associativity:** `combine(combine(a,b),c) = combine(a,combine(b,c))`.
- **Identity:** `combine(identity,a) = a` and `combine(a,identity) = a`.
- **No side effects** introducing order or shared-state dependencies.

Exact integer addition within non-overflowing bounds is associative; subtraction is not. For example:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Using subtraction as a `reduce` combiner therefore violates the contract whenever partitioning-invariant results are expected.

With `long`, overflow also matters: standard Java addition wraps around silently. `Math.addExact` throws when any intermediate sum exceeds range; if data mixes positive and negative numbers, one merge order might overflow even when the mathematical final sum fits in range. When value ranges are large or cancel out, use `BigInteger`/`BigDecimal` or consistent range enforcement.

### Floating-Point Numbers Can Exhibit Small Differences

`double` arithmetic is not strictly associative on computers:

```java
double left  = (1.0e16 + (-1.0e16)) + 1.0; // 1.0
double right = 1.0e16 + ((-1.0e16) + 1.0); // 0.0
```

Sequential evaluation groups additions in one order while parallel evaluation groups them in another; `sum()` on floating-point values can differ in low-order bits, or significantly when magnitudes vary widely.

Compare using **business-meaningful tolerances** when the problem allows:

```java
static boolean approximatelyEqual(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {
    if (!Double.isFinite(expected) || !Double.isFinite(actual)) {
        return false;
    }
    double difference = Math.abs(expected - actual);
    double scale = Math.max(Math.abs(expected), Math.abs(actual));
    return difference <= absoluteTolerance + relativeTolerance * scale;
}
```

This snippet illustrates a combined tolerance criterion; `absoluteTolerance` and `relativeTolerance` must come from precision requirements rather than being chosen arbitrarily large to hide bugs. For currency, prefer integer smallest units or `BigDecimal` with consistent rounding rules instead of an arbitrary epsilon.

### Ordering Is Not Guaranteed

`parallelStream().forEach(...)` does not promise to preserve source encounter order. If ordered results are required:

- Carry sequence/order keys in output records and sort using a complete comparator.
- Use `forEachOrdered` only when side effects genuinely require encounter order, accepting synchronization overhead and reduced parallelism.
- In SQL queries, use `ORDER BY` when order is part of the contract; never rely on default row order.

With `findAny()`, one thread picking item A while another picks item B is completely valid per the API. If business needs a deterministic item, define explicit rules such as `min`/`max` with a tie-breaker comparator, or `findFirst()` on an ordered source when appropriate.

## 7. Risk 3: Deduplication and Joins Can Change Outcomes Under Partitioning

Real pipelines go beyond `filter → groupBy`. When adding deduplication or joins, verify **grain** (what one row represents) and business keys.

### 7.1. Deduplication Needs a Deterministic Winner Rule

Suppose an `orderId` has multiple versions. If each partition keeps the first arrival and merges maps using “keep existing value,” the winner depends on which partition finishes first.

A deterministic policy picks the highest `versionNo`, breaking ties by highest `ingestSeq`, where `ingestSeq` is unique within the reconciliation set. Conceptual Java example:

```java
record Event(String orderId, long versionNo, long ingestSeq) {}

Comparator<Event> byVersion = Comparator
    .comparingLong(Event::versionNo)
    .thenComparingLong(Event::ingestSeq);

Map<String, Event> newest = events.parallelStream()
    .collect(Collectors.toMap(
        Event::orderId,
        java.util.function.Function.identity(),
        java.util.function.BinaryOperator.maxBy(byVersion)
    ));
```

This snippet assumes `events` is a list of `Event` with `Map`, `Comparator`, and `Collectors` imported. All code must share a consistent winner-selection rule; if two records share both `versionNo` and `ingestSeq` with different payloads, add another tie-breaker or flag conflicting data.

**Test case:** Permute input order, vary partition counts, and confirm the exact same set of `orderId`s and winning versions emerge. If deduplicating by `orderId` while partitioning by `region` and an order can change regions, two partitions might both retain that order; enforce global uniqueness.

### 7.2. Joins Require Cardinality and Unmatched Checks

Suppose `orders` has 1,000 rows and `customers` has two rows with `customerId = C01`. An unintended 1:N join multiplies C01's orders and revenue. Compare:

- Input and output row counts per `orderId`.
- Number of unmatched keys (`unmatched`).
- Fan-out record count when one order matches multiple rows.
- Pre/post-join total revenue when amounts are expected to be conserved.

In Java, building `Map<customerId, Customer>` with an arbitrary merge function can mask duplicate dimension data; check uniqueness first. In SQL, run `GROUP BY customer_id HAVING COUNT(*) > 1` and reconcile `LEFT JOIN` to expose unmatched keys. For **valid** 1:N relationships, define how values allocate and compare at the proper grain rather than forcing every order to have one row.

## 8. Designing a Sufficiently Strong Test Suite

### 8.1. Testing with Boundary Data

| Test Data | What to Assert |
| --- | --- |
| Empty list | Both versions return empty structures or proper identity values |
| Single element | No chunk-splitting off-by-one errors; exact sum |
| Count not divisible by chunk size | Final partial chunk is not dropped |
| All filtered out | No phantom groups created |
| Zero amount, non-`PAID` statuses | Filter and aggregation policies match |
| Multiple items sharing a group key | Combiner merges count and sum accurately |
| Large amounts near `Long.MAX_VALUE` | Overflow detected or larger numeric type used |
| `null`/blank keys, invalid status | Error reported or quarantined per contract |
| Multiple versions for same `orderId` | Correct winner retained with tie-breaker |
| Missing lookup or duplicate dimension | Unmatched/fan-out controlled |
| Repeated runs with varied data ordering | Results invariant if business is order-independent |

Test **step by step** as well as the full pipeline. For instance, if `normalization` folds `"hcm"` into `"HCM"`, verify normalized IDs before summing; grand totals could look right while groups are wrong.

### 8.2. Property-Based and Metamorphic Testing

Rather than checking only a handful of examples, establish properties holding for all valid inputs.

**Permutation invariance** for grouped sums:

\[
f(\operatorname{shuffle}(D)) = f(D)
\]

**Split–merge invariance** for associative aggregation when `A` and `B` are **disjoint** parts of the data:

\[
f(A \cup B) = \operatorname{merge}(f(A), f(B))
\]

**Subset invariance:** Adding a `CANCELLED` transaction to a source when rules count only `PAID` leaves aggregated results unchanged.

**Version-idempotency invariance:** Adding a duplicate event with the same `eventId` to a pipeline deduplicating by event ID leaves post-dedup target state unchanged.

Properties must match the problem: if the system counts every physical event received, adding duplicates **should** increase counts; if merging involves subtraction or side effects, split–merge does not apply.

### 8.3. Randomized Tests and Reproducible Seeds

When generating synthetic data, use a fixed `Random(seed)` and log the seed upon failure. Vary:

- Item counts and partition/chunk sizes.
- Key distributions: heavy skew on a few keys or high cardinality across many groups.
- Rates of filtering, duplicates, unmatched keys, zeros, and boundary values.
- Input order, task latencies, and worker counts.

Data generation example:

```java
Random random = new Random(12345L);
List<Tx> generated = new ArrayList<>();
String[] regions = {"HN", "HCM", "DN"};
for (int i = 0; i < 100_000; i++) {
    String region = regions[random.nextInt(regions.length)];
    String status = random.nextInt(5) == 0 ? "CANCELLED" : "PAID";
    long amount = random.nextInt(10_000);
    generated.add(new Tx("T-" + i, region, status, amount));
}

assertSame("Generated data",
           sequential(generated), parallel(generated));
```

This snippet assumes placement inside `SequentialParallelParity` with its imports and methods. `amount` is non-negative and sums stay within `long` in this test set. Larger item counts increase chances of parallel execution, yet one PASS cannot prove every interleaving is safe.

To avoid flaky tests, **never assert millisecond timings or thread completion order**. Assert results, invariants, reasonable timeouts, and post-run resource health. Separate performance benchmarking from correctness testing.

## 9. Testing `Future`, Cancellation, Timeouts, and Per-Partition Failures

The `withFutures` version illustrates independent computation and single-threaded merging. In real pipelines, also verify:

1. **Task failure:** exceptions inside `Callable` arrive wrapped in `ExecutionException` at `Future.get()`; never silently ignore failed chunks and emit partial reports.
2. **Whole-batch timeout:** deadlines must not reset after every `Future.get()`. Upon expiration, enforce task cancellation and batch status policies.
3. **Interruption:** if the coordinating thread is interrupted, stop waiting, restore the interrupt flag at the right catch boundary, and release resources.
4. **Retries:** if tasks retry, outputs must not double-write; use transactions or idempotency keys.
5. **Mid-stream source failures:** with stateful readers, never mark checkpoints complete before writers actually commit.
6. **Overload:** `newFixedThreadPool` uses an unbounded queue by default; heavy workloads need bounded queues or backpressure.

When a batch has 100 partitions and partition 20 fails, sequential and parallel runs may have *started* different subsets of work before halting. Never compare items *attempted* and conclude a bug; compare **committed state** and final outcomes under identical retry/rollback policies.

When side effects occur—like HTTP calls, file writes, or event emissions—cancelling a `Future` does not undo side effects already executed. Verify the target system directly and design safe retry/write semantics.

## 10. When Data Has Ordering, Time, and State

### Bounded Batch Data

Compare results after all chunks finish and commit. For DB pipelines, use the same snapshot or `batchId`, reconcile output tables by unique key, and inspect write counts. If an ordered report is required, compare sorted lists under a deterministic comparator.

### Windowed Streaming

When processing by event time, you cannot compare an open window against an end-of-day batch and demand equality. Specify:

- Window boundaries by event time, timezone, and start/end inclusion rules.
- Watermark, allowed lateness, and when a window is deemed finalized.
- Correction/retraction or upsert policy for late arrivals.
- Deduplication rules when the same `eventId` is redelivered.

One verification approach records a canonical event set for a closed window, computes the sequential oracle, and compares it against the final streaming sink state for **that exact window**. If the sink emits multiple result revisions over time, compare the latest updated revision rather than summing every upsert message as a brand-new transaction.

### Distributed Multi-Machine Execution

Beyond comparing grand totals, verify that each business key routes to the right partition or undergoes global deduplication. A record read twice across two partitions inflates totals even when each local worker computes accurately.

Verify at three levels:

1. **Local:** each worker/partition computes accurate counts, sums, and ID sets.
2. **Merge:** cluster-wide combiners produce accurate totals regardless of worker finish order.
3. **Sink:** no dropped or duplicated outputs after retries, failovers, rescales, or restarts.

Attach metadata—`runId`, `partitionId`, snapshot/offset, and rule version—to outputs. This enables root-cause tracing whenever parallel output diverges from the sequential oracle.

## 11. Investigation Workflow When Two Results Differ

When a test catches a mismatch, resist adding `synchronized` everywhere. Pinpoint the discrepancy level and the first stage introducing it:

```mermaid
flowchart TD
    A["Sequential and parallel results differ"] --> B{"Same input/snapshot?"}
    B -->|No| C["Freeze input and rerun"]
    B -->|Yes| D{"IDs/counts differ or only sums?"}
    D -->|IDs/counts differ| E["Check filter, dedup, join, partition, retry"]
    D -->|Only sums| F["Check combiner, overflow, floating-point, rounding"]
    E --> G["Reconcile per-key/per-stage"]
    F --> G
    G --> H{"Shared mutable state?"}
    H -->|Yes| I["Remove side effects; use local results and reduce"]
    H -->|No| J["Inspect ordering, keys, transactions, and task errors"]
```

Symptoms and diagnostic steps:

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Results vary across runs on identical input | Race conditions, shared mutable state, arbitrary selection | Eliminate side effects, run multiple seeds/partitions, inspect `findAny` and dedup |
| Only tiny discrepancies in floating-point totals | Different `double` addition grouping | Check against justified tolerance; switch to `BigDecimal` if exactness is needed |
| Missing items at end of batch | Off-by-one chunk slicing, skipped last chunk | Check item counts and ID sets; test sizes indivisible by chunk size |
| Total exceeds oracle | Join fan-out, duplicate/retry, double merge | Compare per-key counts, lineage, and write counts |
| Total is below oracle | Wrong filter, swallowed exceptions, dropped unmatched rows | Check excluded IDs, per-chunk errors, and counts |
| Total matches yet groups are wrong | Faulty key normalization, wrong dimension join | Compare per-group maps and individual IDs |
| Only list ordering differs | Encounter order not guaranteed | Re-read contract: sort by key or compare multisets |
| Differs only while real input is changing | Different snapshots | Freeze source version, window, checkpoint |
| Differs only after restart | Faulty checkpoint/commit, sink lacks idempotency | Reconcile committed state per run/partition |

If a specific seed fails, record the seed, minimal input, worker count, chunk size, and relevant log IDs to reproduce it. Whenever possible, shrink the failing set to a few records to inspect the buggy transformation or interleaving directly.

## 12. SQL Reconciliation When Results Are Written to a Database

If both versions write to output tables with identical schemas, reconcile over **the same snapshot and business keys**—for instance, `seq_results` and `parallel_results` both holding `region`, `order_count`, and `revenue_vnd`.

### 12.1. Detecting Missing Groups or Mismatched Values

```sql
SELECT
    COALESCE(s.region, p.region) AS region,
    s.order_count AS sequential_count,
    p.order_count AS parallel_count,
    s.revenue_vnd AS sequential_revenue,
    p.revenue_vnd AS parallel_revenue
FROM seq_results s
FULL OUTER JOIN parallel_results p
    ON s.region = p.region
WHERE s.region IS NULL
   OR p.region IS NULL
   OR s.order_count IS DISTINCT FROM p.order_count
   OR s.revenue_vnd IS DISTINCT FROM p.revenue_vnd;
```

This syntax suits PostgreSQL and assumes `region` is non-`NULL` and unique in each table. `IS DISTINCT FROM` safely compares cases where one side is `NULL`. Zero returned rows confirm the two tables match **on the selected columns**; uniqueness constraints, row totals, and metadata still need verification.

### 12.2. Comparing Record Multisets with Bidirectional `EXCEPT ALL`

```sql
SELECT order_id, amount_vnd FROM seq_detail
EXCEPT ALL
SELECT order_id, amount_vnd FROM parallel_detail;

SELECT order_id, amount_vnd FROM parallel_detail
EXCEPT ALL
SELECT order_id, amount_vnd FROM seq_detail;
```

`EXCEPT ALL` preserves duplicate row multiplicities, exposing double writes that plain `EXCEPT` would hide. Both directions are required because one direction only catches extra rows from one side. When duplicate records are allowed by contract, this is far more accurate than turning lists into `Set`s.

### 12.3. Overview Check

```sql
SELECT COUNT(*) AS group_count,
       COALESCE(SUM(order_count), 0) AS transaction_count,
       COALESCE(SUM(revenue_vnd), 0) AS revenue
FROM parallel_results;
```

For the sample dataset, expect `group_count = 3`, `transaction_count = 6`, and `revenue = 840000`. Checking totals is only **one verification layer**; the per-key query above catches cross-group offsetting errors.

## 13. Separating Correctness Testing from Performance Measurement

A parallel pipeline can be right yet slower than sequential because:

- Datasets are too small, so task splitting and merging overhead exceeds processing cost.
- Workers contend on caches, locks, CPU, or connection pools.
- Work is I/O-bound against DBs/APIs where downstream already imposes concurrency/rate limits.
- High group counts, skewed keys, or heavy cross-partition shuffling occur.
- Intermediate allocations, garbage collection, and thread scheduling add overhead.

**Never write unit tests asserting `parallelTime < sequentialTime`**: short measurements are noisy and hardware-dependent. Prove correctness first using invariants; then benchmark separately using large representative data, warm-ups, stable resource conditions, and proper tooling (such as JMH for Java). For DB/API workloads, measure throughput, p95/p99 latency, error rates, queue depths, and resource utilization.

Notably, `parallelStream()` relies on JVM parallel execution (typically backed by `ForkJoinPool.commonPool`). Never default to it for thousands of blocking HTTP requests or JDBC queries without concurrency bounds. Concurrency thread count and downstream load are separate concerns; use dedicated thread pools, semaphores, rate limiters, and backpressure where needed.

## 14. Practice Exercises

**Exercise 1 — Catching shared `HashMap` bugs.** Run a summation over a few hundred thousand records using `parallelStream().forEach` updating an unsynchronized `HashMap`, then compare against the oracle. Replace it with `groupingBy` and a proper collector, verifying per-group accuracy. Do not rely on the buggy run failing consistently every time.

**Exercise 2 — Faulty combiner.** Try a `reduce` using subtraction while changing partition counts/inputs. Explain why subtraction is non-associative. Switch to a combiner with valid identity and associativity.

**Exercise 3 — Floating-point data.** Create a dataset containing `1.0e16`, `-1.0e16`, and `1.0`; compare different addition groupings and parallel outcomes. Write tests with justified absolute/relative tolerances; explain why `double` should not be used for monetary sums.

**Exercise 4 — Parallel deduplication.** Generate an event list with multiple `orderId`s and `versionNo`s, including equal-version ties. Define a tie-breaker; confirm sequential, parallel, and reversed input runs keep the exact same winning record. Log superseded records.

**Exercise 5 — Joins and aggregation.** Use a customer table with duplicate keys and an unmatched order. Compare sequential vs. parallel per `orderId`, matched/unmatched counts, and regional sums. Prove why comparing post-join totals alone is inadequate.

**Exercise 6 — Batch restart.** Split data into four chunks; simulate a failure after two chunks commit. Re-run with an idempotent policy, then compare sink key sets and monetary sums against the oracle computed on the original snapshot. Also test replaying one chunk twice.

**Exercise 7 — Streaming windows.** From a list of events with timestamps and IDs, compute 5-minute event-time window sums. Include late and replayed events, define watermarks and update policies, and compare finalized window states against a sequential oracle.

## Takeaway

Comparing sequential and parallel results is a **correctness test**, not a speed benchmark. Lock down the same input source, build a simple oracle alongside hand-calculated answers, and compare **keys, counts, values, and per-stage invariants**. When outcomes are order-independent, test with permutations and split–merge; when business demands ordering or winner selection, define deterministic criteria.

In **DATA_PROCESSING**, these principles apply from Java Collections/Stream API through `ExecutorService`, batch pipelines, streaming, and distributed systems. Avoid shared mutable state, use associative combiners, guard against overflow/rounding, and verify committed state after failures or retries. Only when all reconciliation checks and quality gates pass should parallel aggregations be trusted.
