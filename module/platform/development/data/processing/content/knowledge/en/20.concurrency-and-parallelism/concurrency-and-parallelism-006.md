# Using Local Results Then Merging Instead of Continuous Contention

## 1. Problem: Multiple Workers Updating One Shared Result

In the **DATA_PROCESSING** module, pipelines read, normalize, filter, transform, group, join, and aggregate data using Java Collections and the Stream API. When increasing thread counts or moving from sequential batches to parallel/distributed execution, a key question arises:

> Should each worker directly update **one shared state table**, or compute **local results** and merge them at a well-defined boundary?

Suppose we must aggregate order count and revenue by region from a snapshot of one million valid orders. Eight workers read disjoint subsets of the data. If every worker executes:

~~~java
// Counterexample: HashMap shared across multiple threads.
Totals old = shared.get(groupKey);
shared.put(groupKey, old.plus(new Totals(amount, 1)));
~~~

then **two workers can read the same old value and overwrite each other**. `HashMap` is not thread-safe; concurrent access causes hazards beyond lost updates. Switching to `ConcurrentHashMap` and using `merge` makes updates **atomic per key**, yet if almost all orders hit a few hot regions, workers still contend continuously on those keys.

An alternative approach:

1. Each worker reads **a dedicated, non-overlapping input subset**.
2. Each worker uses its **own private `HashMap<GroupKey, Totals>`** to accumulate by key; no other worker may mutate it.
3. Each worker returns a **partial aggregate** (local result).
4. A **merge** stage combines partials sharing the same key.
5. Only once all required parts finish and reconcile does the pipeline publish the result.

This is the **local aggregation → merge** pattern, also known as *map-side combine*, *partial aggregation*, *partition-local reduction*, or *thread-confined accumulation*, depending on the platform.

**Core idea:** instead of synchronizing on every single record, we move coordination overhead to **the merge boundary**. This often cuts contention, yet does not automatically guarantee speedups on all workloads, and **does not** by itself deliver exactly-once, deterministic order, or correctness if the merge operation or data split is flawed.

## 2. Distinguishing Concurrency, Parallelism, and Contention

| Concept | Meaning | In a data processing pipeline |
| --- | --- | --- |
| **Concurrency** | Multiple tasks making progress over the same timeframe, not necessarily running at the exact same instant | Reader, transformer, and writer interleave |
| **Parallelism** | Multiple computations executing truly simultaneously on multiple cores/machines | Multiple workers process partitions simultaneously |
| **Shared mutable state** | State modifiable by multiple tasks | Shared `Map<GroupKey, Totals>` |
| **Contention** | Tasks waiting for or competing over a shared resource | Same key in `ConcurrentHashMap.compute`, locks, memory bandwidth |
| **Thread confinement** | A mutable object exclusively controlled by one thread/task | A worker's local `HashMap` |
| **Merge/combiner** | Combining partials using a defined associative operation | Summing `(sum,count)` by region |

**A multi-threaded program is not automatically faster.** Runtime also depends on CPU, read speeds, data volume, group cardinality, key distribution, synchronization overhead, memory, GC, network, and sink. With just a few thousand rows, task creation and merging can **take longer than sequential execution**.

### 2.1. Diagram of both architectures

~~~mermaid
flowchart TB
    subgraph S["Shared updates on every record"]
        A1["Worker 1"] --> M["Shared map: key -> state"]
        A2["Worker 2"] --> M
        A3["Worker 3"] --> M
        M --> SO["Output"]
    end
    subgraph L["Local accumulation then merge"]
        B1["Worker 1"] --> P1["Partial map 1"]
        B2["Worker 2"] --> P2["Partial map 2"]
        B3["Worker 3"] --> P3["Partial map 3"]
        P1 --> C["Merge by key"]
        P2 --> C
        P3 --> C
        C --> LO["Reconciled output"]
    end
~~~

In the first branch, **every row** can trigger shared-state synchronization. In the second branch, each row only touches a private map; coordination at merge time scales with **the number of local keys produced**, not necessarily the row count.

## 3. Pick the Right Problem Before Optimizing

This lesson uses a **current order-state report** example. Inputs have already been:

- Schema-checked and normalized for `tenantId`, `region`, and monetary amounts.
- Resolved to **one authoritative current record** per `(tenantId,orderId)`.
- Filtered by finalized business rules (e.g., eligible, non-cancelled orders only).
- Reconciled so no entity is counted twice.
- Frozen into an **immutable snapshot** with a finite record set.

From here, the computation is defined as:

\[
GroupKey=(tenantId,region)
\]

\[
Aggregate(GroupKey)=
\left(\sum amountCents,\ \#orders\right)
\]

Each valid `Order` contributes **once**. An order with `amountCents = 0` still increments `count`. Two tenants with the same `orderId` are distinct entities; never mix tenants during dedup or grouping.

**Why grain must be locked first:** if the input is a **changelog** holding revisions of the same order, summing partials over raw lines is wrong: an order edited twice would be counted as multiple orders. You must **materialize current state or emit idempotent deltas first**, then distribute the corresponding aggregation.

### 3.1. Do not equate arithmetic accuracy with business correctness

Arithmetic addition can be 100% accurate yet the report still be wrong if:

- Workers A and B receive **two copies of the same `orderId`**;
- Joining an order with multiple dimension rows causes unexpected fan-out;
- One worker filters cancelled orders while another does not;
- Group key keeps only `region` and drops `tenantId`;
- VND and USD, or cents and whole currency units, are summed together;
- Retrying a partition merges its old partial a second time;
- One worker applies a new rule version while another applies an old version.

Hence, **parallelization is only valid after input grain, keys, units, and merge operations are fully specified**. Adding workers never fixes a broken data contract.

## 4. Merge Operations Must Have Suitable Mathematical Properties

### 4.1. Valid intermediate state: sum and count

For each group, store:

\[
S_k=(sum_k,count_k)
\]

Between two partials:

\[
S_a\oplus S_b=
(sum_a+sum_b,\ count_a+count_b)
\]

Empty state (identity):

\[
e=(0,0),\quad e\oplus S=S\oplus e=S
\]

With **non-overflowing integer addition** or exact arithmetic, merging is **associative**:

\[
(S_a\oplus S_b)\oplus S_c
=S_a\oplus(S_b\oplus S_c)
\]

And **commutative**:

\[
S_a\oplus S_b=S_b\oplus S_a
\]

These two properties let you change the **merge tree** or partial order without altering **business values**. Identity lets a worker receiving zero records still produce a valid empty state.

**Limitation:** `Math.addExact` checks for overflow and throws instead of returning corrupt numbers; if totals exceed `long` range, switch to `BigInteger`/`BigDecimal` or bound inputs—never strip overflow checks just to "run fast."

### 4.2. Why not merge averages directly?

Worker A computes `sum=100,count=1,average=100`. Worker B computes `sum=100,count=9,average≈11.11`.

Taking the average of the two averages gives:

\[
\frac{100+11.11}{2}\approx55.56
\]

which is **wrong** compared to the true average of all 10 records:

\[
\frac{100+100}{1+9}=20
\]

**Intermediate results must carry sufficient statistics for a valid merge**: retain `(sum,count)`, dividing and rounding per contract only after merging. Keeping only `average` loses per-worker weights.

### 4.3. Not every operation merges freely

| Operation | Local state | How can it merge? | What must hold |
| --- | --- | --- | --- |
| `sum` | Sum | Add sums | Units, overflow checks, accurate record set |
| `count` | Count | Add counts | Identical valid-record definition |
| `average` | `(sum,count)` | Add components then divide | Never average averages directly |
| `min/max` | Extremum | Min/max of local extrema | Tie-breaker if source record is needed |
| `top-K` | Best K candidates under total comparator | Merge local candidates then take K | Deterministic comparator and tie-breaker |
| `distinct` | ID set or sketch | Union / compatible sketch merge | Never sum `distinctCount` when IDs overlap |
| `median` | Value distribution / mergeable structure | Depends on algorithm and exactness requirements | Never "average the medians" |
| `first/last` | Value + source position | Pick by authoritative position | Never by whichever worker finished first |
| Order-dependent logic | Transition state, possibly non-commutative | Merge only under strict contracts | Global or per-key ordering |

For example, worker A sees IDs `{DH01,DH02}`, worker B sees `{DH02,DH03}`. Adding `distinctCount=2 + 2` gives 4, whereas the union has **3 IDs**. Only when ID-based partitioning guarantees **zero overlapping IDs across partitions** can local distinct counts be summed; it is that **disjointness precondition** that makes summing valid.

### 4.4. Floating-point numbers break bit-level reproducibility

`double` uses binary approximation, so addition is not strictly associative when rounded at each step:

~~~java
double left = (1e16 + (-1e16)) + 1.0;
double right = 1e16 + ((-1e16) + 1.0);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
~~~

One merge tree can yield a different value from another on the same input. For monetary KPIs requiring exact unit alignment, use **integer minor units**, `BigInteger`, or `BigDecimal` per contract. For scientific data tolerating error, use `double` with numerically stable summation and **verification tolerances** rather than demanding bitwise equality.

## 5. From One Shared Map to Many Private Maps

### 5.1. Simple but wrong: read–modify–write on a shared HashMap

~~~java
// Illustrates the bug ONLY: NEVER run this multi-threaded.
Totals before = shared.get(key);
Totals after = before.plus(incoming);
shared.put(key, after);
~~~

Between `get` and `put`, another thread can update the same key, overwriting an update. `HashMap` does not support concurrent structural writes; results break even when updates look logically independent.

### 5.2. Fixing correctness with ConcurrentHashMap does not eliminate contention

~~~java
ConcurrentHashMap<GroupKey, Totals> shared =
        new ConcurrentHashMap<>();

shared.merge(
        key,
        new Totals(amountCents, 1),
        Totals::plus);
~~~

`ConcurrentHashMap.merge` provides atomic **per-key** updates for associative operations. This is valid when readers need near-real-time state or when groups are well-distributed.

Yet if 90% of events belong to the same `(tenantId,region)`, updates on that key serialize anyway; adding threads may not increase throughput. Also remember:

- `ConcurrentHashMap` **does not** provide automatic multi-key transactions.
- Iterating a map snapshot mid-update **does not** yield a globally consistent cut.
- `compute`/`merge` must never invoke slow I/O, blocking RPCs, or nested map updates that hold lock bins too long.
- Replacing `HashMap` with `ConcurrentHashMap` does not make sinks idempotent or checkpoints safe.

### 5.3. Local map then merge

~~~java
// Runs inside a single worker; no other thread mutates this map.
Map<GroupKey, Totals> local = new HashMap<>();
for (Order order : myPartition) {
    GroupKey group = new GroupKey(
            order.tenantId(), order.region());
    local.merge(
            group,
            new Totals(order.amountCents(), 1),
            Totals::plus);
}

// Once worker finishes, hand partial to the merge stage.
// Never mutate local after handoff without strict rules.
return local;
~~~

Other workers have their own maps. In the merge stage, given `localA` and `localB`:

~~~java
Map<GroupKey, Totals> combined = new HashMap<>();

for (var partial : List.of(localA, localB)) {
    for (var entry : partial.entrySet()) {
        combined.merge(
                entry.getKey(), entry.getValue(), Totals::plus);
    }
}
~~~

When workers process **disjoint partitions** of a snapshot, this matches sequential aggregation under valid merges. Synchronization overhead is removed from **every order** on a shared map. Still, merging carries its own CPU/memory cost, and creating too many huge partial maps can end up slower.

## 6. Full Example: Java 17 with ExecutorService, Local HashMaps, and Merge

Problem: a **current-order snapshot** of 8 records, normalized with amounts in **cents**. Each `(tenantId,orderId)` is unique. Compute `(sumCents,count)` by `(tenantId,region)` and reconcile sequential output against 3 workers.

| tenant | orderId | region | amountCents |
| --- | --- | --- | ---: |
| A | DH01 | HCM | 10000 |
| A | DH02 | HCM | 20000 |
| A | DH03 | HN | 7000 |
| B | DH01 | HCM | 15000 |
| A | DH04 | HCM | 0 |
| B | DH02 | HCM | 5000 |
| B | DH03 | HN | 12000 |
| A | DH05 | DN | 3000 |

**Expected result:**

| GroupKey | Sum | Count |
| --- | ---: | ---: |
| (A,DN) | 3000 | 1 |
| (A,HCM) | 30000 | 3 |
| (A,HN) | 7000 | 1 |
| (B,HCM) | 20000 | 2 |
| (B,HN) | 12000 | 1 |
| **All** | **72000** | **8** |

### 6.1. Standalone Java 17 code

~~~java
import java.util.*;
import java.util.concurrent.*;

public final class LocalThenMergeExample {
    private LocalThenMergeExample() {}

    public record Order(
            String tenantId,
            String orderId,
            String region,
            long amountCents) {}

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final Totals ZERO = new Totals(0, 0);

    private static final Comparator<GroupKey> GROUP_ORDER =
            Comparator.comparing(GroupKey::tenantId)
                    .thenComparing(GroupKey::region);

    // Snapshot preflight: example chooses rejecting duplicate keys
    // instead of guessing which revision wins.
    private static List<Order> validateSnapshot(
            List<Order> input) {

        Objects.requireNonNull(input, "input");
        List<Order> snapshot = List.copyOf(input);
        Set<OrderKey> seen = new HashSet<>();

        for (Order order : snapshot) {
            Objects.requireNonNull(order, "order");
            if (order.tenantId() == null
                    || order.tenantId().isBlank()
                    || order.orderId() == null
                    || order.orderId().isBlank()
                    || order.region() == null
                    || order.region().isBlank()
                    || order.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Invalid order: " + order);
            }

            OrderKey key = new OrderKey(
                    order.tenantId(), order.orderId());
            if (!seen.add(key)) {
                throw new IllegalArgumentException(
                        "Duplicate entity in snapshot: " + key);
            }
        }
        return snapshot;
    }

    // Only the worker owning this partition mutates this map.
    private static Map<GroupKey, Totals> aggregateChunk(
            List<Order> snapshot,
            int fromInclusive,
            int toExclusive) {

        Map<GroupKey, Totals> local = new HashMap<>();
        for (int i = fromInclusive; i < toExclusive; i++) {
            Order order = snapshot.get(i);
            GroupKey key = new GroupKey(
                    order.tenantId(), order.region());

            local.merge(
                    key,
                    new Totals(order.amountCents(), 1),
                    Totals::plus);
        }
        return local;
    }

    private static SortedMap<GroupKey, Totals> freezeSorted(
            Map<GroupKey, Totals> source) {

        SortedMap<GroupKey, Totals> ordered =
                new TreeMap<>(GROUP_ORDER);
        ordered.putAll(source);
        return Collections.unmodifiableSortedMap(ordered);
    }

    // Sequential reference baseline for result reconciliation.
    public static SortedMap<GroupKey, Totals> sequential(
            List<Order> input) {

        List<Order> snapshot = validateSnapshot(input);
        return freezeSorted(
                aggregateChunk(snapshot, 0, snapshot.size()));
    }

    public static SortedMap<GroupKey, Totals> localThenMerge(
            List<Order> input,
            int requestedWorkers)
            throws InterruptedException, ExecutionException {

        if (requestedWorkers <= 0) {
            throw new IllegalArgumentException(
                    "requestedWorkers must be positive");
        }

        List<Order> snapshot = validateSnapshot(input);
        if (snapshot.isEmpty()) {
            return freezeSorted(Map.of());
        }

        int workers = Math.min(
                requestedWorkers, snapshot.size());

        // Use long in ceiling division to avoid int overflow.
        int chunkSize = (int) (
                ((long) snapshot.size() + workers - 1) / workers);

        ExecutorService pool =
                Executors.newFixedThreadPool(workers);

        try {
            List<Callable<Map<GroupKey, Totals>>> tasks =
                    new ArrayList<>();

            // Split index space into non-overlapping ranges.
            // Each task only reads snapshot and mutates its own map.
            for (int from = 0; from < snapshot.size();) {
                int to = (int) Math.min(
                        (long) snapshot.size(),
                        (long) from + chunkSize);

                final int low = from;
                final int high = to;
                tasks.add(() ->
                        aggregateChunk(snapshot, low, high));
                from = to;
            }

            // invokeAll waits for tasks; per-task errors are observed via Future.get().
            List<Future<Map<GroupKey, Totals>>> futures =
                    pool.invokeAll(tasks);

            Map<GroupKey, Totals> merged = new HashMap<>();

            // Single-point merge: no worker mutates merged.
            for (Future<Map<GroupKey, Totals>> future : futures) {
                Map<GroupKey, Totals> partial = future.get();
                for (var entry : partial.entrySet()) {
                    merged.merge(
                            entry.getKey(),
                            entry.getValue(),
                            Totals::plus);
                }
            }

            return freezeSorted(merged);
        } finally {
            // Do not leave thread pool alive on exception/interrupt.
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Order> snapshot = List.of(
                new Order("A", "DH01", "HCM", 10000),
                new Order("A", "DH02", "HCM", 20000),
                new Order("A", "DH03", "HN", 7000),
                new Order("B", "DH01", "HCM", 15000),
                new Order("A", "DH04", "HCM", 0),
                new Order("B", "DH02", "HCM", 5000),
                new Order("B", "DH03", "HN", 12000),
                new Order("A", "DH05", "DN", 3000));

        SortedMap<GroupKey, Totals> expected =
                sequential(snapshot);
        SortedMap<GroupKey, Totals> actual =
                localThenMerge(snapshot, 3);

        System.out.println("Equal=" + expected.equals(actual));

        actual.forEach((key, totals) -> System.out.printf(
                "%s/%s => sumCents=%d, count=%d%n",
                key.tenantId(), key.region(),
                totals.sumCents(), totals.count()));

        Totals all = actual.values().stream()
                .reduce(ZERO, Totals::plus);
        System.out.println("ALL => sumCents=" + all.sumCents()
                + ", count=" + all.count());
    }
}
~~~

Expected output:

~~~text
Equal=true
A/DN => sumCents=3000, count=1
A/HCM => sumCents=30000, count=3
A/HN => sumCents=7000, count=1
B/HCM => sumCents=20000, count=2
B/HN => sumCents=12000, count=1
ALL => sumCents=72000, count=8
~~~

### 6.2. Why does this avoid continuous contention?

- `snapshot` is structurally unmodifiable in the example; each `Order` is a record holding validated strings and integers. Workers **read** without mutating `snapshot`.
- Tasks handle **disjoint index ranges**: no row enters two tasks.
- Each `aggregateChunk` allocates and owns **a fresh HashMap**; no other thread updates it.
- `Future.get()` waits for worker completion and retrieves results only afterward; never reads a map mid-mutation.
- The thread calling `localThenMerge` **merges partials alone**. No per-record locks on the total map.
- `Totals` is an immutable record; `plus` builds a new value using `Math.addExact` to catch overflow.
- `TreeMap` uses a deterministic comparator for key-ordered display; it is **not** a business combiner, just stable output ordering.

### 6.3. Code limitations

The example runs over **a finite snapshot inside one JVM**. It does not model Kafka, databases, durable checkpoints, sinks, or idempotent publication. `ExecutorService` provides in-process concurrency, not cross-machine state transfer.

`invokeAll` blocks until tasks finish; if a worker hangs indefinitely, the caller waits too. Production needs **timeouts, cancellation, shutdown conditions, and retry policies**. If one task fails, `Future.get()` throws `ExecutionException` and partial merges must never be published. `shutdownNow()` requests interruption; it does not forcibly stop tasks that never check interruption.

Uniqueness checking uses `HashSet<OrderKey>` before splitting the snapshot; that keeps the demo simple at extra memory cost. For massive datasets, partition by key first then dedup via a state store or external sort, ensuring **the same entity is never counted in two partitions**.

If your data is **independent events** rather than current order states, checking uniqueness by `orderId` is wrong. Switch to `eventId` uniqueness or the appropriate business logic; local aggregation does not choose your grain for you.

## 7. Java Stream API: Parallel Collectors and Combiners

The Java Stream API also follows a **process branch partials then merge** model, provided you know which collectors are valid and which side effects are forbidden.

### 7.1. A collector with a valid merge function

Assuming `snapshot` is validated and `Order`, `GroupKey`, `Totals` match Section 6:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<GroupKey, Totals> grouped =
        snapshot.parallelStream().collect(
                Collectors.groupingBy(
                        order -> new GroupKey(
                                order.tenantId(), order.region()),
                        Collectors.reducing(
                                new Totals(0L, 0L),
                                order -> new Totals(
                                        order.amountCents(), 1L),
                                Totals::plus)));
~~~

`groupingBy` here is **not a concurrent collector**. In parallel, the Stream creates intermediate result maps and **merges them** via collector mechanics, rather than letting workers arbitrarily mutate a single global `HashMap`.

Parallelism and merge cost depend on runtime, source size/spliterator, key distribution, and collector. **Never** assume `parallelStream()` beats `stream()`. Merging many huge maps can be expensive; on small sources, task spawning adds overhead.

### 7.2. Why not use `forEach` writing to an external HashMap?

~~~java
// COUNTEREXAMPLE: data race, unsafe.
Map<GroupKey, Totals> shared = new HashMap<>();

snapshot.parallelStream().forEach(order -> {
    GroupKey key = new GroupKey(
            order.tenantId(), order.region());
    shared.merge(
            key,
            new Totals(order.amountCents(), 1L),
            Totals::plus);
});
~~~

`HashMap.merge` is unsynchronized across multiple threads. Switching to `ConcurrentHashMap` fixes per-key thread safety, yet hot groups still contend; furthermore, **shared side effects** make pipelines harder to verify and reuse.

When transformations are pure, prefer Stream operators like `map/filter/collect/reduce` and valid collectors, avoiding mutating external objects inside `parallelStream().forEach`.

### 7.3. Properties of collectors and combiners

When authoring a custom `Collector` with a mutable container, ensure:

1. **Supplier** allocates an independent container per accumulation branch, never returning a single shared map.
2. **Accumulator** mutates only its owned container per collector rules.
3. **Combiner** merges two containers and returns a valid combined container without discarding either side.
4. **Finisher** transforms to the final result if needed; afterward no task may mutate the handed-over container.
5. Accumulation and combiner must obey **identity/associativity** so results do not depend on branch splits within contract bounds.

Never write a combiner that simply `return left`, which drops everything accumulated in `right`. Never return the same global mutable map from the supplier.

### 7.4. `groupingByConcurrent` is not a silver bullet

`Collectors.groupingByConcurrent` returns a concurrent map and coordinates concurrent accumulation differently. It suits some workloads, yet:

- Contention can still strike **hot groups** or downstream containers.
- Does not guarantee encounter-ordered output when collector lacks ordered characteristics.
- Does not handle duplicates, rule versions, offsets/checkpoints, or sink side effects.
- Does not substitute for benchmarking on real group cardinalities and data distributions.

Choose among regular collectors, concurrent collectors, and worker-local maps based on **group cardinality ratio, skew, memory, and merge cost**, not just the word "concurrent."

## 8. Balancing Time, Contention, and Memory

Let:

- `N` be the number of valid records to process;
- `P` be the number of concurrent workers/partitions;
- `K` be the number of distinct group keys overall;
- `K_p` be the number of distinct keys seen by worker `p`.

A worker-local HashMap strategy typically incurs:

- Roughly **`O(N)`** local accumulations (expected cost under well-distributed hashing).
- Roughly **`O(Σ K_p)`** merge operations across local entries.
- Partial-map memory roughly **`O(Σ K_p)`**, plus output and task buffers.
- Loose bound `Σ K_p ≤ P×K`, though actual size depends on data distribution.

With **1,000,000 orders, 8 workers, and just 100 groups**, each partial holds at most 100 entries, so total entries merged is **at most ~800**, versus **1,000,000** per-record updates on a shared map. This is an **operation-count estimate**, **not a speed guarantee**; hashing and adding in local maps still costs resources, and reading/sorting/joining may be the real bottleneck.

Conversely, if nearly **every order has its own group key**, then `K≈N` and `ΣK_p≈N` across disjoint partitions. Local maps can consume lots of RAM while **barely reducing merge entry count**.

### 8.1. Common trade-offs

| Workload | Shared `ConcurrentHashMap` | Worker-local then merge |
| --- | --- | --- |
| Few groups, many workers updating heavily | High contention risk on hot groups | Usually cuts contention in the processing loop |
| Very many groups, few updates per key | Low contention possible | Many partial entries to merge, high RAM usage |
| Near-real-time mid-run reads needed | Shared state queryable, though snapshots need care | Must emit/finalize partials periodically; publication latency |
| Finite batch with clear boundary | Usable, not necessarily optimal | Often fits well when a valid merge exists |
| Very memory-constrained workers | One shared map may hold fewer copies | Multiple local maps may exceed RAM limits |
| Per-key merge requires source order | Must not lose order | Safe only if combiner preserves ordering |
| Workers across multiple machines | Requires shared state store/messaging | Map-side combine and partial shuffle are convenient |

### 8.2. Allocation, merge, and GC costs

Creating a new map per record goes the wrong way; **one map per partition/task** makes sense. Yet spawning too many tasks also brings allocation, `Future`, scheduler, and GC costs. When P is very large, consider **multi-level partial aggregation**: each worker aggregates batches, each node merges its local workers, then global reducers merge by key.

When partial maps grow too large:

- Spill local state to disk in a controlled manner.
- Partition further by group key and merge per key partition.
- Use a keyed state backend or database aggregation.
- Limit concurrently active tasks.
- Monitor `state_size_bytes`, key/group counts, and checkpoint latency.

Never jump from Big-O directly to "structure X is always faster": hash cost, locality, memory bandwidth, cache misses, value-size distribution, and workload all matter.

## 9. Hot Keys, Skew, and Partition Ordering

A **very hot** group can receive most events. Distribution strategy is critical:

### 9.1. Splitting input by contiguous slice

As in the Java example, each task handles an **index range**. If every record in one range hits the same hot group, it **causes zero shared-map contention** because the worker owns a private map. However, workers can experience uneven runtime if per-record cost varies.

Advantage: fast input splitting, straightforward partitions. Limitation: does not co-locate all events of one entity in one worker, so it is **unsuitable for applying stateful revisions** of an entity when revisions span chunks.

### 9.2. Partitioning by group key

If each `GroupKey` has one owner, all events for that group route to one worker. This avoids merging state for that key, yet a hot group can **overload one worker** while others sit idle. Adding workers cannot split a single group if the contract forbids it.

### 9.3. Two-level pre-aggregation to mitigate skew

A viable strategy:

1. **Map-side**, each worker accumulates hot-group rows into its own partial.
2. Shuffle **per-group partials**, not raw individual rows.
3. Reducers merge partials using the associative operation.

If needed, introduce temporary **subshards/salts** for simple additive metrics, merging subshards at the end. Never salt entity keys when resolving revision order: splitting two updates of the same order across two owners corrupts state.

Simple `sum,count` operations pre-aggregate far more easily than operations needing **full ordered event sequences** or cross-group **retractions**.

## 10. Operations That Should NOT Be Merged Directly

### 10.1. Keeping "latest record" by worker completion time

Suppose two workers receive versions of DH01:

~~~text
Worker A: revision 10, finished at 12:01
Worker B: revision 9,  finished at 12:02
~~~

If merged by "last arriving partial wins," revision 9 overwrites revision 10. That is a **schedule-dependent outcome**, not a business rule. Keep `(revision,sourceSequence,tieBreaker,payload)` per contract, pick the highest authoritative **source** order, and detect same-version conflicts.

### 10.2. Distinct count with overlap

One worker sees three event IDs, another sees three event IDs, with one ID in common. Summing both counts **double-counts**. Partition/deduplicate properly by event ID, merge ID sets, or use a mergeable sketch—accepting approximation if using a sketch.

### 10.3. Sliding windows and event-time state

For a sliding window of "latest 10 records" per key, two `sum=...` partials cannot tell you the **last 10 elements in global order**. You must retain ordered structures or boundary sequences for merging, while handling late records. For time windows, two workers can merge only when sharing the **exact event-time window identifier** and identical watermark/lateness policies.

### 10.4. Reassigning/retracting a contribution

If order DH01 contributed `10000` to group HCM and then moved to HN with `12000`, a proper upsert requires:

\[
HCM_{new}=HCM_{old}-10000
\]

\[
HN_{new}=HN_{old}+12000
\]

If worker A handles the update and worker B lacks the **old contribution**, adding the new partial alone leaves HCM stuck with a wrong 10000. Compute **sourced/versioned deltas**, or materialize entity state by `OrderKey` first before emitting contributions/retractions. In distributed pipelines, **both deltas and entity state** need an aligned checkpoint/commit boundary so half the update is never written alone.

## 11. From Thread-Local to Distributed Map-Side Combine

In one JVM, local results are `HashMap`s on each task's heap. Distributed systems share the idea, yet differ in **transfer mechanics and durability**:

~~~mermaid
flowchart LR
    I["Snapshot / source partitions"] --> W1["Worker A: local aggregate"]
    I --> W2["Worker B: local aggregate"]
    I --> W3["Worker C: local aggregate"]
    W1 --> P1["Partial A"]
    W2 --> P2["Partial B"]
    W3 --> P3["Partial C"]
    P1 --> S["Shuffle by GroupKey"]
    P2 --> S
    P3 --> S
    S --> R["Reducer: merge by key"]
    R --> V["Reconcile sum/count"]
    V --> O["Commit and publish output"]
~~~

A source-side combiner drastically cuts network bytes when **many rows share keys**. Yet it demands a **compatible** merge, zero non-repeatable side effects, and proper handling of task retries.

### 11.1. Partitions and retries can produce duplicate partials

Suppose partition P7 processes 10,000 records, writes partial `(HCM, sum=50000,count=100)`, and the worker dies before the scheduler receives confirmation. The scheduler re-runs P7 and writes an **identical partial**.

If the reducer sums **both partials**, HCM's contribution doubles. Using local aggregation **does not** make retries automatically safe.

Implementation options:

- Write partials under stable keys `(logicalRunId, sourceSnapshotId, partitionId, ruleVersion)` and **consume only one committed result** per partition.
- Stage results by `attemptId`, then commit one **authorized** attempt per partition; reducers read only selected partials.
- Use engine transactions/checkpoints if source, state, and sink sit within a supported boundary.
- Use idempotent upserts keyed by output key rather than blindly appending retry outputs.

Never let random `attemptId`s make two executions of the same partition look like **two independent business contributions**.

### 11.2. Rebalancing and ownership

When transferring a partition from worker A to B, transfer associated state and source position under **the same checkpoint**. If A keeps writing after losing authority, two partials can exist for the same log segment. Use run/partition epochs, leases/fencing, or conditional commits to reject stale attempts.

### 11.3. Not every group lives on one machine

In distributed systems, each worker has private RAM. A `HashMap` on A is invisible to B. Reducers receive partials via network transfer/brokers/disk or a state backend. Distinguish:

- **Local combine:** reduces records transmitted.
- **Shuffle/repartition:** routes contributions to reducers by key.
- **Global merge:** builds deterministic global results from valid partials.
- **Publication:** exposes the complete result without leaking uncommitted slices.

A valid global result must reconcile **all partitions from the same input cut and rule version**, never mixing stale partials with new ones as a single consistent snapshot.

## 12. Streaming: Merging Micro-Batches Does Not Close Business Windows

Local aggregation can run **continuously** in streaming—e.g., each worker accumulates a few hundred events and emits per-group deltas. Yet a micro-batch ending **does not** mean business results are final.

Example:

~~~text
Micro-batch 1: E01 (HCM,+100), E02 (HCM,+200)
Partial #1:    (HCM,+300,+2)

Micro-batch 2: E03 (HCM,+50)
Partial #2:    (HCM,+50,+1)

Aggregate:     (HCM,350,3)
~~~

If E03 is a **redelivery** of an event already summed in micro-batch 1, `+50` is wrong. If E03 is an **amount amendment to E01**, apply the update delta rather than adding the full new image.

### 12.1. Keyed state assigns per-key ownership

One operator can `keyBy(OrderKey)` to maintain current state and emit versioned deltas. A downstream operator then runs `keyBy(GroupKey)` to sum those deltas. Local pre-aggregation of deltas is only safe when the merge fits and **deltas are not duplicated beyond dedup coverage**.

When summing/counting over an infinite stream, state also requires **TTL, retention, checkpoints, and late-event handling**. An immortal in-JVM map is insufficient for durable operations.

### 12.2. Backpressure

When producers emit 1,000 events/s while merge/sink handles 700 events/s, backlog grows at roughly **300 events/s** in steady state. A bounded queue holding 3,000 events fills up in **about 10 seconds** from empty.

Pre-aggregation reduces **partials sent over the network**, yet does not eliminate per-record schema checks, joins, or state lookups. Bound buffers, throttle sources, and design safe checkpoints. **Dropping events to shrink queues** alters totals/counts and breaks window boundaries.

## 13. Designing Commit Boundaries Between Partials and Results

A batch/distributed workflow can be divided into steps:

1. **Lock input snapshot/cut**, schema, rule version, and expected partition list.
2. Each worker processes **one partition with a stable identifier**.
3. Workers write partials **to staging**, tagged with `partitionId`, `attemptId`, checksum, and valid row count.
4. System verifies each partition has **one selected result**, neither missing nor duplicated.
5. Merge **committed** partials by `GroupKey`.
6. Reconcile `sum/count` totals against input invariants.
7. Publish outputs via authoritative version/transaction/manifest commit.
8. Update checkpoints or run status under a protocol guaranteeing uncommitted work is never skipped.

~~~text
Read partition ≠ finished computing partial
Finished computing partial ≠ partial committed
Merged in RAM ≠ output safely published
Published output ≠ source checkpoint automatically consistent
~~~

For huge datasets, persist **partition-level partials** to retry only failed parts. Yet checkpoints must bind to **input snapshot**, source positions, rule version, and commit ID. When worker counts change or repartitioning occurs, enforce rules so no data slice is duplicated or missed.

### 13.1. Partition coverage invariant

If a snapshot holds records with unique physical keys, and `P_i` is the set handled by worker i, require:

\[
P_i\cap P_j=\varnothing\quad (i\ne j)
\]

\[
\bigcup_i P_i=D_{\mathrm{eligible}}
\]

where `D_eligible` is **the entire eligible record set** at the input cut. Distinguish physical records from business entities: if the snapshot has duplicates or revisions, physical disjointness still **does not guarantee** each entity is counted once.

### 13.2. Aggregation invariants

For group `g`:

\[
MergedCount_g=\sum_i PartialCount_{i,g}
\]

\[
MergedSum_g=\sum_i PartialSum_{i,g}
\]

and across all groups (when each eligible order belongs to exactly one group):

\[
\sum_g MergedCount_g
=|D_{\mathrm{eligible}}|
\]

\[
\sum_g MergedSum_g
=\sum_{o\in D_{\mathrm{eligible}}}o.amountCents
\]

These identities catch missing/duplicated partitions, wrong grouping, or filtering bugs. If a zero-amount record is double-counted, **sum still matches while count fails**; always reconcile both.

## 14. Measuring Contention, Skew, and Performance Empirically

Never assume "more workers equals faster." Measure your actual workload:

| Metric | Question |
| --- | --- |
| `input_records_per_second` | How fast is the source feeding? |
| `records_processed_per_second` | How fast is the pipeline actually processing? |
| `groups_per_partition` | How many keys sit in each local map? |
| `distinct_groups_global` | How many final output keys exist? |
| `partial_entries_merged` | How many entries hit the merge stage? |
| `aggregation_cpu_time` | How much CPU goes to local computation? |
| `merge_cpu_time` | Is merging becoming a bottleneck? |
| `worker_wait_time` / `lock_contention` | Synchronization wait when using a shared map |
| `partition_skew_ratio` | Slowest task vs. median—is there a hot partition? |
| `peak_heap` / `gc_pause` | Do local map copies inflate memory/GC? |
| `shuffle_bytes` | How many network bytes were saved by local combining? |
| `queue_depth` / `backpressure_time` | Is downstream causing backups? |
| `retry_count` / `duplicate_partials` | Are partials being re-emitted after failures? |
| `output_count_reconciliation` | Does total grouped count match expectations? |

### 14.1. Fair benchmark plan

To compare **sequential**, **shared `ConcurrentHashMap`**, and **local merge**, run on **the same snapshot and rules**. Test across varied distributions:

- **Few hot groups:** 1–10 keys across millions of events.
- **Moderate groups:** hundreds or thousands of keys.
- **High cardinality:** nearly one key per record.
- **Skewed:** 90% of records in one key, the rest spread out.
- **Variable per-record cost:** parsing/joining/normalization may dominate CPU over aggregation.

Measure `p50/p95/p99` latencies by operation, throughput, wall-clock time, CPU, heap, GC, and merge duration. Include JIT warmup, fixed worker/heap limits, and multiple runs. For Java microbenchmarks, consider **JMH**; never draw conclusions from one `System.nanoTime()` measurement on a tiny list.

**Mandatory prerequisite before optimizing:** every candidate must yield **contract-identical outputs**, including group keys, sums, counts, and overflow handling. A "fast" solution achieved by dropping records is not an optimization.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Multiple threads calling shared `HashMap.get/put` | Races, lost updates | Thread confinement or proper concurrent structures |
| Thinking `ConcurrentHashMap` removes all contention | Hot keys still contend | Local combine, partition tuning, measure workload |
| Allocating a local map per individual record | Pointless allocation and GC pressure | One map per task/partition/batch |
| Forgetting the combiner/merge | Drops branch contributions | Test identity, associativity, partition coverage |
| Merging averages instead of `(sum,count)` | Loses weights | Store `(sum,count)` and divide last |
| Using `double` while expecting bit-identical output | Changing merge trees alters rounding error | Exact types or tolerances / stable summation |
| Summing `distinctCount` from overlapping sets | Double-counts overlapping IDs | Deduplicate by ID or union/merge sketches |
| Picking "latest record" by task return order | Reverts revisions | Pick by authoritative source version/order |
| Omitting tenant from `GroupKey` | Mixes data across tenants | Complete composite keys |
| Splitting update logs arbitrarily and adding amounts | Sums every revision as revenue | Materialize current entity state or valid deltas |
| Merging partials from both old and retry attempts | Doubles a partition on retry | Stage and commit one partial per partition |
| Publishing before all workers finish | Partial/incomplete reports | Quality gate for all partitions and output versions |
| Changing worker count shifts the input cut | Benchmarks compare different inputs | Lock snapshot/rules/partition coverage |
| Using an unbounded local map in an infinite stream without TTL | Unbounded state growth | Keyed state store, retention, checkpoints |
| Placing slow I/O inside `compute` | Hot keys block callers for long | Decouple I/O from per-key update callbacks |
| `long` addition overflows silently | Wrong totals without error | `Math.addExact` or larger numeric types |

## 16. Testing That Local-Merge Is Truly Equivalent

### 16.1. Test matrix

| Case | Expected outcome |
| --- | --- |
| Empty set | Returns empty map |
| Single record, single worker | Accurate sum and count |
| 8 sample rows, 3 workers | Total 72000 and count 8 |
| 8 sample rows, 1/2/8 workers | All results equal sequential baseline |
| Two tenants sharing `orderId` | Entities never merge together |
| One order with `amount=0` | Count increments, sum unchanged |
| Input containing duplicate entity | Preflight rejects; never double-counts |
| One partition missing a group | Merging preserves other groups |
| Many workers hitting one hot key | Correct output; zero races |
| Very high cardinality, few rows/key | Correct output; monitor RAM/merge cost |
| `long` overflow locally or during merge | Throws error; never publishes bogus output |
| Task fails mid-run | Never publishes partial output as complete |
| Retry of same partition | Only one partial allowed to contribute |
| Rebalance or partition count change | Zero drops/duplication; equivalent output |
| Lower-revision update arrives | Never overwrites higher-revision entity |
| Region-changing delta emitted | Retracts old, adds new; tenant total accurate |
| Changed merge order | Exact integer sum/count remain identical |
| `double` under varied merge orders | Validate within error tolerance, not bit-identity |
| Schema-invalid rows | Rejected/quarantined per rules before aggregation |
| Reference snapshot shifts between workers | Version mismatch detected; never mix rule versions |

### 16.2. Direct comparison test

~~~java
import java.util.*;

var rows = List.of(
        new LocalThenMergeExample.Order("A", "DH01", "HCM", 10000),
        new LocalThenMergeExample.Order("A", "DH02", "HCM", 20000),
        new LocalThenMergeExample.Order("B", "DH01", "HN", 7000),
        new LocalThenMergeExample.Order("A", "DH03", "HCM", 0));

var baseline = LocalThenMergeExample.sequential(rows);

for (int workerCount : List.of(1, 2, 3, 8)) {
    var parallel =
            LocalThenMergeExample.localThenMerge(rows, workerCount);
    if (!baseline.equals(parallel)) {
        throw new AssertionError(
                "Mismatch with workerCount=" + workerCount);
    }
}

long count = baseline.values().stream()
        .mapToLong(LocalThenMergeExample.Totals::count)
        .sum();

if (count != rows.size()) {
    throw new AssertionError("Lost or duplicate rows");
}
~~~

Place this snippet inside a method declaring `throws Exception` (or catch `InterruptedException/ExecutionException`). `count` alone proves correctness only when each validated record counts once; always compare **per-key sums, key sets, and counts** via `Map.equals` above.

This tests the single-JVM simulator; proving distributed safety also needs fault injection: worker crash after partial write, reducer crash mid-merge, sink commit success with checkpoint failure, lease expiration, partition rebalance, and late corrections.

### 16.3. Important property-based tests

Given a frozen dataset, exact addition, and valid grouping:

1. **Partition invariance:** split input into **disjoint** subsets in multiple ways; merging yields the exact same result map.
2. **Merge associativity:** for any three partials, left- or right-associated merges give the same arithmetic value.
3. **Identity:** merging with an empty map leaves results unchanged.
4. **Conservation:** post-merge total count equals eligible record count.
5. **Group integrity:** one record belongs to one `GroupKey` if the report has no fan-out.
6. **Retry idempotency:** re-delivering a committed partition partial never increments sum/count twice.
7. **No publish on failure:** missing any required partition forbids marking global publication successful.

Invariants cannot catch **all** semantic bugs, so also verify grain, currency units, quality rules, and source data lineage.

## 17. Practice Exercise with Answers

A job aggregates order count and amount by `(tenantId,region)` from a current snapshot. Three workers produce partials:

| Worker | Key | sumCents | count |
| --- | --- | ---: | ---: |
| W1 | (A,HCM) | 10000 | 1 |
| W1 | (A,HN) | 7000 | 1 |
| W2 | (A,HCM) | 20000 | 2 |
| W2 | (B,HCM) | 5000 | 1 |
| W3 | (A,HCM) | 0 | 1 |
| W3 | (B,HCM) | 15000 | 1 |

**Question 1.** After merging, what are the per-key results?

**Answer:**

- `(A,HCM): sum=30000,count=4`.
- `(A,HN): sum=7000,count=1`.
- `(B,HCM): sum=20000,count=2`.

Overall: `sum=57000,count=7`. One zero-amount record exists in A/HCM, so count still increments.

**Question 2.** Why not let every worker add directly into a shared `HashMap`?

**Answer:** `HashMap` is unsafe under concurrent multi-thread modifications. Using `ConcurrentHashMap.merge` makes per-key updates atomic, yet hot groups still contend. Local maps consolidate many records into fewer merge entries.

**Question 3.** If W2 fails after writing its partial and retries, may the reducer accept both old W2 and new W2?

**Answer:** No, unless they genuinely represent **two distinct input partitions**. For a retry of the same partition, only one committed partial may contribute to the global total.

**Question 4.** Given only W1's average 8500 and W2's average ~8333.33 across 3 rows, can we average those two numbers for the overall average?

**Answer:** No. Compute `(sumW1+sumW2)/(countW1+countW2)` because workers processed different record counts; avoid rounding local averages before merging.

**Question 5.** If the source has DH01 revision 1 `amount=10000` and revision 2 `amount=12000` processed by different workers, should they be summed to 22000?

**Answer:** No if the metric represents **current entity values**. Select revision 2 (or apply valid deltas) before aggregating. Local merge does not infer revisions or tombstones.

**Question 6.** If merging uses `double`, can changing the merge tree yield different output for identical input?

**Answer:** Yes. Floating-point arithmetic has rounding errors and is not strictly associative; use contract-appropriate arithmetic or predefined error tolerances/numerical algorithms.

**Question 7.** If all events hit a single `GroupKey`, does partitioning by `GroupKey` fix the hot key?

**Answer:** Not necessarily: that single owner becomes a bottleneck. Local pre-aggregation across workers followed by a merge helps if the operation permits and does not break per-entity revision ordering.

**Question 8.** For a count window of 100 sensor readings, can local counts be merged without preserving order?

**Answer:** Not enough to preserve **individual window boundaries**. You need ordinals/source ordering and sufficient window state; summing counts over the whole period only yields total readings, not 100-sample group boundaries.

## 18. Local-Merge Decision Checklist

Before choosing worker-local aggregation, check:

- **Grain:** does each record contribute once, or represent an entity version/adjustment?
- **GroupKey:** does it include required tenant, source, currency, and time/window fields?
- **Partition coverage:** are input slices non-overlapping and collectively exhaustive?
- **State:** is the accumulated data mergeable; are identity, associativity, and tie-breakers clear?
- **Numerics:** do integer/decimal types have proper bounds and rounding? Is overflow checked?
- **Contention:** are hot groups common; is a shared map actually bottlenecking?
- **Memory:** could total partial entries exceed RAM/GC; is spill or bounded concurrency needed?
- **Parallel API:** are shared-map side effects avoided; are collectors/combiners valid?
- **Distributed:** are shuffle, keyed ownership, source generations, and schema/rule versions consistent?
- **Retries:** is at most one partial committed per logical partition?
- **Publication:** does the reducer verify complete partition coverage and reconcile before publishing?
- **Verification:** are there tests across worker counts, merge trees, skew, retries/crashes, overflow, and late corrections?

**Conclusion:** When an aggregation has **mergeable intermediate state**, having each worker compute local results before merging is often an effective strategy to eliminate continuous contention on shared mutable state—especially when many records hit a small number of hot groups. Even so, performance gains must be measured on real workloads, while correctness relies on **grain, keys, partition boundaries, merge properties, arithmetic, retries, and checkpoints**. In DATA_PROCESSING, this design lets Java Collections/Stream API and batch, streaming, and distributed pipelines scale without trading data accuracy for extra threads.
