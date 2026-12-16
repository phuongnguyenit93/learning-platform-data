# Measuring Skewed Distributions, Multiple Variants, and Random Access

A performance measurement can look great when input data is laid out contiguously, most records share the same type, and every key is accessed equally often. In real systems, however, a few keys appear far more frequently, records span multiple business variants, and accesses jump to distant memory locations. A loop or data structure that is fast on *uniform* inputs is not guaranteed to be fast on *skewed* inputs; a sequential scan friendly to hardware prefetchers rarely represents random ID lookups.

This lesson belongs to the **Performance Measurement** chapter of the `DATA_ORIENTED_PROGRAMMING` module. Data-oriented thinking helps us define explicit contracts, minimize mutable state, separate processing from representation, and evaluate AoS/SoA, locality, ECS, batching, and SIMD. At measurement time, the goal is not proving an optimization is “always fast”, but **building workloads whose distributions and access orders reflect real problems, verifying correctness, and interpreting numbers conditionally**.

After this lesson, you will be able to:

1. Distinguish **key frequency distribution**, **record variant distribution**, and **access order/location**.
2. Generate uniform, hotspot, and Zipf-like test data using fixed seeds; verify the generated distribution empirically.
3. Compare sequential scans, indexed gather, independent random access, and dependent pointer chasing.
4. Recognize the effects of cache locality, branch predictors, JIT polymorphism, allocation, GC, and memory bandwidth.
5. Design benchmark matrices across sizes, variant mixes, and data layouts without conflating experimental questions.
6. Use JMH on Java 17 to measure prebuilt access patterns, separating setup cost from hot paths and verifying equivalence before timing.
7. Interpret results as throughput/latency with error margins, workload distributions, and measurement limits.

## 1. Before measuring: describe the workload, not only the code

Suppose a telemetry service tracks one million sensors. Each query passes a `sensorId` and reads the latest measurement. Two storage candidates are:

- A dense `int[] latestReading` array, if IDs map safely to dense indices.
- A `Map<Integer, Integer>` hash table, if IDs are sparse, dynamic, or carry extra metadata.

Code like `latestReading[id]` and `map.get(id)` looks simple, yet **runtime cost also depends on the order and frequency of queried IDs**:

- 90–95% of queries target a very small subset of sensors.
- The rest spread across hundreds of thousands of other sensors.
- IDs arrive grouped per customer or shuffled randomly.
- Records belong to multiple processing types or just one.
- Multiple threads access concurrently, mutate data, or keep caches warm.

**The right measurement question** is not an absolute “is array faster than map?”, but:

> Given a defined ID space, request distribution, update frequency, and memory budget, which representation returns correct results at acceptable CPU, memory, GC, and latency cost?

### 1.1. Three independent axes easily conflated

| Axis | What varies? | Examples | Why it matters |
| --- | --- | --- | --- |
| **Key frequency** | Which keys are queried most | Uniform, 95% on 1% of keys, Zipf | Hot sets may stay cached; popular keys cause contention/skew. |
| **Data/processing variants** | Which branches or logic paths rows take | 100% type A; balanced A/B/C; 95% A | Branches, inline caches, dispatch, layout, payload size. |
| **Access order and address dependency** | Whether the next read relates to the previous one | Sequential, permuted, random gather, pointer chase | Prefetching, cache/TLB misses, memory-level parallelism. |

A benchmark can combine axes, provided analysis tracks **which axis is the independent variable** and what is held fixed.

### 1.2. Distinguish inputs, accesses, and tasks

Notice the difference between these two problems:

1. **Read 65,536 values for a given set of keys:** reordering accesses changes only traversal order, not the key multiset. If aggregation is commutative and the contract allows reordering, the final sum stays identical.
2. **Serve 65,536 requests in arrival order:** sorting requests by key is not always permitted, because SLAs, event order, or side effects may change.

Thus sorting indices to improve locality can serve as a **benchmark of batching potential**, not automatically a valid implementation for an API returning real-time responses.

## 2. Uniform, hotspot, and Zipf-like distributions

### 2.1. Uniform: every key has equal probability

With `N` keys and independent draws:

\[
P(X=i)=\frac{1}{N},\quad i\in\{0,\ldots,N-1\}.
\]

Uniform distributions are clear baselines for access algorithms. Yet real data often exhibits a **long tail**: most keys appear rarely, while a few keys dominate traffic.

### 2.2. Hotspot: a small subset receives most queries

Example **HOT95**:

- 95% of accesses pick from the 1% “hot” key group.
- The remaining 5% pick across all `N` keys.

Because hot keys also appear in the remaining 5% pool, the actual share hitting the hot group is **slightly above 95%**, not exactly 95%. `HOT95` names the generator rule; actual proportions must be measured via histogram.

With `N=100,000`, the hot group holds ~1,000 keys. At 4 bytes per value, hot payload alone is ~4 KB; yet **actual cache footprint includes cache-line granularity, metadata, lookup tables, key placement, and concurrent access**.

### 2.3. Zipf-like: probability decays with rank

A common skewed access model is Zipf:

\[
P(\text{rank}=r)=\frac{r^{-s}}{H_{N,s}},
\quad H_{N,s}=\sum_{j=1}^{N}j^{-s},
\quad 1\le r\le N.
\]

Parameter `s` controls skew: `s=0` is uniform over ranks; larger `s` concentrates traffic on top ranks. Benchmark examples use `s=1` as a **Zipf-like scenario**, without claiming every production workload follows exact Zipf.

Crucial point: **popular rank does not inherently match contiguous indices at the front of an array**. If you generate ranks 0,1,2,... and use them directly as array indices, hot keys accidentally cluster side by side, confounding **frequency skew** with **heat-clustered physical layout**.

To separate both effects:

1. Generate a random permutation `rankToKey[rank]`.
2. Sample ranks from the target distribution.
3. Map ranks to physical keys via `rankToKey`.

Afterward, create a separate scenario intentionally **clustering hot keys** to measure the standalone benefit of heat-ordered placement.

### 2.4. Do not merely count keys: verify the generated skew

Before benchmarking, inspect input statistics:

- `totalAccesses` and `uniqueKeys`.
- Share of accesses hitting the **top 1%**, top 5%, or top 100 keys.
- `NULL`/missing rate and lookup misses.
- Share of keys with high fan-out or oversized payloads.
- Rank-frequency distribution.
- If helpful, concentration index `HHI = sum(p_i^2)` where `p_i` is key `i`'s access fraction.

**Never equate naming something “ZIPF1” with the actual workload having that distribution.** Finite sampling fluctuates; log seeds, generator logic, and empirical histograms, especially near break-even points.

### 2.5. Skew affects algorithms differently

| Mechanism | Potential effect under skew |
| --- | --- |
| Dense array lookup | Repeated hot keys let a small working set stay cached. |
| HashMap / hash join | Hot buckets/keys cache well, though payloads/indirection and collisions still matter. |
| Application cache | Hit rate improves if hot set fits cache; eviction policy matters. |
| ECS/SoA full row scan | When scanning everything every frame, **ID access skew** matters less than row/column order. |
| Queues / distributed workers | Very hot keys cause partition imbalance or lock contention. |
| B-tree / DB index | Repeated lookups hit caches; rare keys still trigger distinct I/O. |

**Skew does not automatically make things faster or slower.** It can shrink the hot working set (helping caches) while also causing contention, uneven partitions, or bloated outputs (hurting performance).

## 3. Multiple variants: proportions and order both matter

“Multiple variants” has at least two meanings to control when measuring:

1. **Business/data variants:** records of type A/B/C needing distinct processing branches; represented as tags, enums, sealed hierarchies, or ECS components.
2. **Implementation variants:** AoS vs. SoA, switch vs. polymorphic dispatch, array vs. map, scalar loop vs. batching.

If you change data, algorithm, object counts, and processing volume together, you cannot tell which factor caused the delta. Design benchmarks along independent axes.

### 3.1. Same three types, different distributions

| Dataset | A/B/C ratio | Order | Hypothesis to test |
| --- | --- | --- | --- |
| ONE | 100/0/0 | Single type | Minimal paths, predictable; unrepresentative of mixed data. |
| HOT95 | 95/≈2.5/≈2.5 | Shuffled | Dominant branch predictable; rare branches still occur. |
| BALANCED_SHUFFLED | ≈33/33/34 | Shuffled | Frequent type switches; tests branch prediction/dispatch. |
| BALANCED_GROUPED | Same multiset as BALANCED_SHUFFLED | Grouped into three blocks | Preserves frequencies and payloads; changes **only order**. |

The two balanced datasets must hold **the exact same multiset of `(variant, payload)` pairs**, differing solely in order. That comparison cleanly isolates locality/branch-order effects.

### 3.2. Branch predictability and switch statements

```java
for (int i = 0; i < count; i++) {
    switch (kind[i]) {
        case 0 -> result[i] = payload[i] * 3 + 1;
        case 1 -> result[i] = payload[i] * 5 - 2;
        case 2 -> result[i] = payload[i] * 7 + 3;
        default -> throw new IllegalArgumentException();
    }
}
```

The CPU may predict branches better when rows are grouped by type; yet the JIT can optimize by profile, convert branches into conditional moves, or emit architecture-specific code. Thus **never deduce timings or branch misses solely from A/B/C ratios**.

If branches compute different formulas, changing A/B/C ratios also alters **the mix of work**. To isolate branch predictability, hold ratios and payloads fixed and vary only order: `BALANCED_GROUPED` vs. `BALANCED_SHUFFLED`.

### 3.3. Monomorphic, bimorphic, and megamorphic call sites

In Java, a virtual call site may observe one concrete type, two types, or many types at runtime. The JIT inlines and optimizes differently by profile:

- **Monomorphic:** the call site sees essentially one implementation.
- **Bimorphic:** two common types; the compiler may emit type guards and inline both where appropriate.
- **Megamorphic:** more types; selecting and inlining implementations becomes harder.

These labels describe **runtime workload traits at a call site**, not guaranteed timings. Tag-based `switch`, sealed hierarchies, and deep inheritance can generate very different machine code; benchmark on the target JDK/JVM.

When measuring polymorphism:

- Avoid allocating objects inside the hot loop if measuring dispatch cost; prepare data beforehand.
- Keep business work and call counts equal across variants.
- Measure allocations separately if one representation allocates more.
- Prevent the JIT from constant-folding or eliminating unused branches.
- Verify how many concrete types actually appear during warm-up and measurement.

### 3.4. Variant optimization can alter data layout

In SoA/ECS, data may be partitioned by archetype or component group so each batch processes a homogeneous type. Then:

- Fewer tag branches inside the hot loop.
- Columns hold only needed fields, potentially boosting cache locality.
- Yet grouping, migrating entities across archetypes, and merging outputs cost time.
- Record ordering may change, requiring preserved entity ID/row mappings and correctness checks.

**Never report only post-grouping loop timings** if real production pays grouping costs on every pass.

## 4. Sequential, random gather, and chained dependent access

### 4.1. Sequential scan

```java
long sum = 0;
for (int i = 0; i < values.length; i++) {
    sum += values[i];
}
```

Simple pattern: contiguous addresses, hardware prefetching works well, each cache line serves multiple elements. Over primitive arrays, the JIT may also apply loop optimizations or vectorization.

### 4.2. Random gather: read addresses known upfront and independent

```java
long sum = 0;
for (int i = 0; i < lookups.length; i++) {
    sum += values[lookups[i]];
}
```

`lookups[]` holds prebuilt indices. Addresses come from the index array, allowing the CPU/JIT to keep multiple independent reads in flight depending on optimization. Performance depends on:

- Distinct cache lines touched.
- Working set relative to L1/L2/LLC/DRAM.
- TLB reach and page-table walks.
- Repeated addresses (hotspots) and spacing between reads.
- Prefetchability of the index stream.

“Random” access does not mean **every load misses cache**. A fixed random trace looped millions of times can become quite cache-warm.

### 4.3. Pointer chasing: next address depends on prior result

```java
int cursor = start;
long sum = 0;
for (int i = 0; i < steps; i++) {
    sum += values[cursor];
    cursor = next[cursor];
}
```

Unlike random gather, knowing the next index requires finishing the load of `next[cursor]`. This **loop-carried data dependency** limits memory-level parallelism and exposes per-miss latency more starkly.

Organizing `next[]` into a single randomly permuted cycle prevents the compiler/CPU from guessing upcoming addresses easily. Even so, short or repeated cycles still leave nodes cached.

**Never compare gather vs. chase timings and blame the difference solely on randomness.** They differ in data dependency and memory parallelism—they are two distinct workload types.

### 4.4. Sorted vs. shuffled: same keys, different order

To isolate order, take one trace:

```text
randomIndices = [9, 2, 9, 7, 2, 5, 9]
sortedIndices = [2, 2, 5, 7, 9, 9, 9]
```

Both traces have identical counts, keys, and frequencies, so summing `int` values into a `long` produces the same total barring `long` overflow. Only **read order** changed. `sortedIndices` may improve locality and prefetching, though sorting/grouping cost must be included if performed per batch.

### 4.5. Cache-line illustration

Assuming a 64-byte cache line and 4-byte `int`, one line holds **16 contiguous `int` elements** (ignoring boundary alignment). Sequential scans utilize many elements per line; random lookups may fetch 64 bytes to read 4 bytes.

This is a conceptual example, **not exact hardware behavior for every CPU**. Associativity, prefetching, TLB, NUMA, shared lines, and physical layout all matter. `HashMap<Integer,Integer>` carries object/reference overhead, so total bytes fetched per lookup differ sharply from `int[]`.

### 4.6. Measurements may be bandwidth-bound or latency-bound

Two distinct bottlenecks:

- **Memory bandwidth-bound:** heavy continuous streaming; adding SIMD or CPUs barely helps once the memory bus saturates.
- **Memory latency-bound:** each access stalls waiting on data with few independent reads to hide latency (notably pointer chasing).

These labels are not mutually exclusive; a workload can shift bottlenecks across sizes, thread counts, skew, and placement.

## 5. Defining the experimental question and control variables

A solid experiment separates **required outputs**, **actively varied variables**, and **held constants**.

| Question | Primary variable | Held constant |
| --- | --- | --- |
| How does a hotset affect caches? | Uniform vs. HOT95 vs. ZIPF1 | N, value types, lookup count, kernel code, seed policy. |
| Does sorting lookups pay off? | Same keys: shuffled vs. sorted | Identical index multiset, values, total result. |
| Dense array vs. HashMap? | Representation | Same key-value pairs, trace, and output; note boxing/memory separately. |
| How does pointer chasing differ from gather? | Address dependency | Similar size and step counts, interpreted as **two distinct workloads**. |
| Does variant order affect branches? | Balanced grouped vs. balanced shuffled | Identical `(variant,payload)` multiset, identical arithmetic. |
| How do variant ratios shift cost? | ONE/HOT95/BALANCED | Same N, code, payload size; note operation mix also shifts. |
| Do AoS and SoA affect locality? | Layout | Same logical records, fields read, and math; include conversion if any. |

### 5.1. Benchmark matrix and combination explosion

Example:

- 2 sizes: 16,384 and 262,144 elements.
- 3 distributions: UNIFORM, HOT95, ZIPF1.
- 2 orders: shuffled, sorted.
- 2 representations: `int[]`, `HashMap<Integer,Integer>`.
- 4 variant mixes: ONE, HOT95, BALANCED_GROUPED, BALANCED_SHUFFLED.

This need not be a full Cartesian product of `2×3×2×2×4=96` cells. If asking how distribution affects lookup, do not mix variant switches in yet. Full factorial sweeps uncover interactions yet consume time and risk misinterpretation without clear hypotheses.

**Recommendation:** start with single-variable experiments, verify correctness and stability, then expand to business-justified interactions.

### 5.2. Report actual work executed

Input row count does not equal access count:

```text
logicalRows        = 262144
lookupOperations   = 65536
distinctLookups    = depends on distribution/seed
hotKeys            = ~1% of keys under HOT95
materializedOutput = yes/no
threads            = 1 or more
```

If benchmark A runs 65,536 lookups while B runs 8,192, comparing per-call time directly is wrong. Match operation counts, or normalize explicitly to `ns/lookup` while checking normalization overhead.

## 6. Java 17 and JMH: benchmarks with controlled distributions

For JVM workloads, **Java Microbenchmark Harness (JMH)** handles warm-up, measurement iterations, forks, and anti-DCE better than ad-hoc `System.nanoTime()` calls. JMH does not automatically guarantee production realism: input quality, state management, and result interpretation remain the author's responsibility.

The example below places four distinct questions in **one Java 17 fixture**:

1. `arrayRandom` vs. `arraySorted`: identical index multiset, varying access order.
2. `arrayRandom` vs. `hashMapRandom`: identical trace and key-value pairs, varying representation.
3. `pointerChase`: measures access dependent on prior `next[]` reads.
4. `variantSwitch`: varies ratios and ordering of branch-controlling tags.

These measurements **do not share a single absolute ranking**: `pointerChase` does not read the same values as random gather, and `variantSwitch` does different work from lookup. Interpret each comparison relative to its own question.

### 6.1. Illustrative file `SkewAccessBenchmark.java`

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class SkewAccessBenchmark {
    // Each benchmark call executes exactly OPS operations.
    static final int OPS = 65_536;

    private static int[] randomPermutation(int size, long seed) {
        int[] order = new int[size];
        for (int i = 0; i < size; i++) {
            order[i] = i;
        }
        Random random = new Random(seed);
        for (int i = size - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int temp = order[i];
            order[i] = order[j];
            order[j] = temp;
        }
        return order;
    }

    @State(Scope.Thread)
    public static class LookupState {
        @Param({"16384", "262144"})
        public int size;

        @Param({"UNIFORM", "HOT95", "ZIPF1"})
        public String distribution;

        int[] values;
        int[] randomIndices;
        int[] sortedIndices;
        Map<Integer, Integer> boxedMap;

        @Setup(Level.Trial)
        public void setup() {
            // Scatter popular ranks across random physical keys.
            int[] rankToKey = randomPermutation(size, 0xC0FFEE);

            values = new int[size];
            boxedMap = new HashMap<>(
                Math.max(16, (int) (size / 0.75) + 1));
            for (int key = 0; key < size; key++) {
                values[key] = (key * 31) ^ (key >>> 3);
                boxedMap.put(key, values[key]);
            }

            double[] cumulative = null;
            double totalWeight = 0.0;
            if ("ZIPF1".equals(distribution)) {
                cumulative = new double[size];
                for (int rank = 0; rank < size; rank++) {
                    totalWeight += 1.0 / (rank + 1);
                    cumulative[rank] = totalWeight;
                }
            }

            Random random = new Random(0x5EED_2026L);
            int hotCount = Math.max(1, size / 100);
            randomIndices = new int[OPS];
            for (int op = 0; op < OPS; op++) {
                int rank;
                switch (distribution) {
                    case "UNIFORM" -> rank = random.nextInt(size);
                    case "HOT95" -> rank =
                        random.nextDouble() < 0.95
                            ? random.nextInt(hotCount)
                            : random.nextInt(size);
                    case "ZIPF1" -> {
                        double target = random.nextDouble() * totalWeight;
                        int location =
                            Arrays.binarySearch(cumulative, target);
                        rank = location >= 0
                            ? location : -location - 1;
                    }
                    default -> throw new IllegalArgumentException(
                        "Unsupported distribution: " + distribution);
                }
                randomIndices[op] = rankToKey[rank];
            }

            sortedIndices = randomIndices.clone();
            Arrays.sort(sortedIndices);

            // Sum sanity check; full multiset verification in section 8.
            long fromRandom = 0L;
            long fromSorted = 0L;
            for (int i = 0; i < OPS; i++) {
                fromRandom += values[randomIndices[i]];
                fromSorted += values[sortedIndices[i]];
            }
            if (fromRandom != fromSorted) {
                throw new AssertionError("Lost keys during reorder");
            }
        }
    }

    @State(Scope.Thread)
    public static class ChainState {
        @Param({"16384", "262144"})
        public int size;

        int[] values;
        int[] next;
        int start;

        @Setup(Level.Trial)
        public void setup() {
            int[] order = randomPermutation(size, 0xABCDEF);
            values = new int[size];
            next = new int[size];
            for (int i = 0; i < size; i++) {
                values[i] = (i * 31) ^ (i >>> 3);
                // Single cycle across all indices in shuffled order.
                next[order[i]] = order[(i + 1) % size];
            }
            start = order[0];
        }
    }

    @State(Scope.Thread)
    public static class VariantState {
        @Param({
            "ONE", "HOT95",
            "BALANCED_GROUPED", "BALANCED_SHUFFLED"
        })
        public String mix;

        int[] kind;
        int[] payload;

        @Setup(Level.Trial)
        public void setup() {
            kind = new int[OPS];
            payload = new int[OPS];
            for (int i = 0; i < OPS; i++) {
                payload[i] = 1 + (i % 101);
                switch (mix) {
                    case "ONE" -> kind[i] = 0;
                    case "HOT95" -> kind[i] =
                        i < OPS * 95 / 100 ? 0 : 1 + (i % 2);
                    case "BALANCED_GROUPED",
                         "BALANCED_SHUFFLED" ->
                        kind[i] = (int) (3L * i / OPS);
                    default -> throw new IllegalArgumentException(mix);
                }
            }

            if ("HOT95".equals(mix) ||
                "BALANCED_SHUFFLED".equals(mix)) {
                Random random = new Random(0xBADC0DEL);
                for (int i = OPS - 1; i > 0; i--) {
                    int j = random.nextInt(i + 1);
                    // Apply identical permutation to both tag and payload.
                    int k = kind[i];
                    kind[i] = kind[j];
                    kind[j] = k;
                    int x = payload[i];
                    payload[i] = payload[j];
                    payload[j] = x;
                }
            }
        }
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long arrayRandom(LookupState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            sum += state.values[state.randomIndices[i]];
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long arraySorted(LookupState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            sum += state.values[state.sortedIndices[i]];
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long hashMapRandom(LookupState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            int key = state.randomIndices[i];
            sum += state.boxedMap.get(key);
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long pointerChase(ChainState state) {
        long sum = 0L;
        int cursor = state.start;
        for (int i = 0; i < OPS; i++) {
            sum += state.values[cursor];
            cursor = state.next[cursor];
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long variantSwitch(VariantState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            int value = state.payload[i];
            switch (state.kind[i]) {
                case 0 -> sum += (long) value * 3 + 1;
                case 1 -> sum += (long) value * 5 - 2;
                case 2 -> sum += (long) value * 7 + 3;
                default -> throw new IllegalStateException(
                    "Tag out of bounds");
            }
        }
        return sum;
    }
}
```

### 6.2. Why not call `Random.nextInt()` inside timed methods?

`LookupState`, `ChainState`, and `VariantState` pre-build traces with fixed seeds in `@Setup(Level.Trial)`. Hot loops measure only lookups/reads/arithmetic, excluding random number generation.

This fits workloads receiving **an externally supplied key batch** where you want to isolate key processing. If the real app generates or selects keys on the hot path, write a **separate** benchmark including generation; never substitute isolated numbers for end-to-end.

In `@Setup`, `ZIPF1` builds a cumulative CDF and samples via `Arrays.binarySearch`. Both CDF construction and sampling sit **outside benchmark timing**. That isolates lookup behavior, without measuring Zipf generation itself.

### 6.3. Why shuffle `rankToKey`?

If Zipf rank 0 always mapped to array index 0, hot keys would sit clustered together by default. `rankToKey` creates a random permutation so **access-frequency skew** is decoupled from **physical memory adjacency**. When comparing `UNIFORM`/`HOT95`/`ZIPF1`, spatial placement stays governed by a common shuffle rule.

This is still only one model: real data may cluster consecutive IDs by customer, cache line, NUMA node, or shard. A complete benchmark suite tests **both scattered placement and heat-clustered placement**.

### 6.4. Why do `arrayRandom` and `arraySorted` produce identical results?

`sortedIndices` is a sorted clone of `randomIndices`. The occurrence count of each index stays unchanged. All `values[]` elements remain identical; each method sums `OPS` `int` values into a `long`. `@Setup` checks that both sums match.

Thus differences between the two methods reflect **read order inside the kernel** (plus compiler optimizations). However, **sorting cost is excluded from the kernel**. If the system must sort each batch on the fly, add a measurement including sort to find net benefit.

### 6.5. Why is `HashMap` a limited comparison?

`hashMapRandom` and `arrayRandom` use identical keys and values. However:

- `int[]` stores dense primitive values.
- `HashMap<Integer,Integer>` uses buckets, nodes, table arrays, and boxed keys/values.
- Inside `map.get(key)`, key autoboxing may allocate unless eliminated by the JIT; hashing and unboxing add work too.
- Arrays work only when keys map tightly to valid indices; `HashMap` handles sparse or arbitrary keys flexibly.

Hence this comparison measures **representation + lookup cost for dense keys**, **not** pure “cache locality” alone. To evaluate hash tables properly, include a dedicated primitive-key map and measure memory footprint, allocations, and rebuild/update cost.

### 6.6. Why is pointer chasing a different experiment?

`ChainState` creates a single linked cycle across all indices in shuffled order; `next[cursor]` determines the next step. With `size = 16,384` and `OPS = 65,536`, one invocation traverses the full cycle multiple times; with `size = 262,144`, it visits only part of the cycle per invocation. Therefore record **distinct nodes actually touched** and reuse rate when interpreting cache behavior.

Never take `pointerChase / arrayRandom` as an absolute “DRAM latency factor”: the two methods also differ in arrays read, data dependencies, compiler optimizations, and effective working sets. It is an **experiment probing memory-level parallelism**, not a dedicated hardware latency meter.

### 6.7. Explaining `@OperationsPerInvocation`

Each method processes `OPS=65,536` elements per call. `@OperationsPerInvocation(OPS)` tells JMH how many **logical operations** happen per invocation so it reports normalized per-operation scores. Apply the exact same convention across compared methods before comparing `ns/op`.

Without this annotation, `ns/op` means **nanoseconds per benchmark method call**, not per individual lookup. Never mistake a 65,536-lookup batch for a single lookup. With `AverageTime`, JMH estimates mean time; it does not produce production request p99.

### 6.8. Intentional limitations of this fixture

- `LookupState` uses only `int` keys/values, omitting `NULL`, missing entries, and parsing costs.
- Data is not written concurrently during the hot loop.
- `Map` is prebuilt, excluding insertions, deletions, resizing, and index maintenance.
- Traces repeat across warm-up and measurement, so many cache lines grow **warm** even when generated “randomly”.
- `VariantState` uses only a tag `switch`; it does not measure polymorphic virtual dispatch. Measuring polymorphism needs a separate benchmark with real classes.
- `variantSwitch` returns a sum instead of writing an output array; if production writes per-row outputs, include write cost and output footprint.
- States use `Scope.Thread`; results do not capture lock contention or shared hot keys across threads.

This fixture aims for a **controlled, explainable measurement**, not simulating an entire telemetry platform.

## 7. Building and running JMH properly on Java 17

JMH is an external library outside Java SE. To build, configure **JMH core** and the **JMH generator annotation processor** in Maven/Gradle; start from a JMH archetype or template matching your JDK and add the benchmark class. Never run plain `javac SkewAccessBenchmark.java` alone without classpath and annotation processing.

An illustrative command for a **successfully built executable JMH jar**:

```bash
java -jar target/benchmarks.jar SkewAccessBenchmark \
  -wi 5 -i 8 -f 2 -t 1 \
  -rf json -rff results.json
```

On Windows PowerShell, write on **one line** or use PowerShell's line continuation instead of Unix `\`:

```powershell
java -jar target/benchmarks.jar SkewAccessBenchmark -wi 5 -i 8 -f 2 -t 1 -rf json -rff results.json
```

Explanation:

- `-wi 5`: five warm-up iterations; `-i 8`: eight measurement iterations.
- `-f 2`: two separate JVM forks to expose startup/JIT run variance.
- `-t 1`: one benchmark thread, keeping concurrency out of single-thread questions.
- `-rf json -rff results.json`: save structured output for analysis instead of copying terminal text.

Class annotations set defaults for warm-up, measurement, and forks; CLI flags override them at runtime. **Never** compare outputs from two different JMH settings without noting the difference.

### 7.1. Size limits and memory footprint

For `size=262144`, `int[] values` takes ~1 MiB payload (excluding object header), plus `randomIndices`/`sortedIndices` and the boxed `HashMap`. A map can occupy far more memory than primitive arrays; exact sizes depend on JDK, object layout, compressed oops, alignment, and load factor.

When scaling to millions of keys, watch heap size, GC, and `@Setup` time. If the system starts swapping or hits RAM limits, numbers reflect **overall resource pressure**, not pure lookup comparisons.

### 7.2. When to measure multiple threads?

After single-thread baselines, run a **separate** multithreaded throughput matrix:

- `-t 1`, `-t 2`, `-t 4`, `-t 8` (matched to physical cores).
- `Scope.Thread` gives per-thread state: measures aggregate throughput when each thread owns independent data.
- `Scope.Benchmark` or properly synchronized shared state: measures contention on shared data if matching production.
- Record CPU utilization, GC, memory bandwidth, NUMA placement, and hot-key reuse.

Both state scopes answer **two different problems**. Never conclude shared-cache hotspots scale cleanly from a benchmark where each thread holds a private map copy.

## 8. Verifying generated data before trusting results

A benchmark with a fixed seed can still **generate the wrong distribution** if the generator has a bug. An independent check counts how often each key appears in the trace.

### 8.1. Java 17 function measuring popular-key share

```java
import java.util.Arrays;

public final class DistributionDiagnostics {
    // indices holds keys from 0 to keySpace-1.
    public static double topOnePercentShare(
            int[] indices, int keySpace) {
        if (indices.length == 0 || keySpace <= 0) {
            throw new IllegalArgumentException("Empty/out-of-range input");
        }
        int[] frequency = new int[keySpace];
        for (int key : indices) {
            if (key < 0 || key >= keySpace) {
                throw new IllegalArgumentException("Key out of range");
            }
            frequency[key]++;
        }
        Arrays.sort(frequency);
        int topCount = Math.max(
            1, (int) (((long) keySpace + 99L) / 100L));
        long topAccesses = 0;
        for (int i = keySpace - topCount; i < keySpace; i++) {
            topAccesses += frequency[i];
        }
        return (double) topAccesses / indices.length;
    }

    public static int uniqueKeys(int[] indices, int keySpace) {
        boolean[] seen = new boolean[keySpace];
        int unique = 0;
        for (int key : indices) {
            if (key < 0 || key >= keySpace) {
                throw new IllegalArgumentException("Key out of range");
            }
            if (!seen[key]) {
                seen[key] = true;
                unique++;
            }
        }
        return unique;
    }
}
```

With the fixture from section 6, pass `randomIndices` and `size`. `topOnePercentShare` measures the **observed top 1% most frequent keys in the sample**, not necessarily the exact 1% labeled “hot” at generation time. With finite draws, hot keys experience sampling variance; record this.

For example, under uniform draws with `OPS` at 65,536:

- Many keys may **never be touched**, especially when `size` exceeds `OPS`.
- Observed top 1% share can exceed 1% due to finite sampling.
- Changing `OPS` changes key coverage and observed distribution.

Do not fudge results back to theoretical expectations; **report both the generative model and empirical sample stats**.

### 8.2. Proving two traces differ only in order

`randomIndices` and `sortedIndices` need not only equal length, but identical **per-key occurrence counts**. Check via:

```java
int[] a = randomIndices.clone();
int[] b = sortedIndices.clone();
Arrays.sort(a);
Arrays.sort(b);
if (!Arrays.equals(a, b)) {
    throw new AssertionError("Traces have different key multisets");
}
```

This is stronger than summing `values[]`, since two distinct traces can occasionally cancel out to the same sum. When benchmarking a pure summation, identical key multisets verify both kernels perform identical logical work.

### 8.3. Proving two balanced sets differ only in order

For `BALANCED_GROUPED` and `BALANCED_SHUFFLED`, `(kind, payload)` pairs must stay intact:

1. Build an immutable record array `VariantInput(kind, payload)` as an oracle.
2. Clone and shuffle the record list with a fixed seed.
3. Project to `int[] kind` and `int[] payload` under the same permutation.
4. Sort both lists lexicographically by `(kind, payload)` to verify identical multisets.

Never shuffle `kind[]` independently of `payload[]` when each pair represents one business record. This follows the SoA invariant: **reordering rows must apply the same permutation across all columns**.

### 8.4. Pointer chains must form one single cycle

To validate `next[]` construction:

- Every index `0..size-1` appears once in the permutation.
- Every `next[index]` is within bounds.
- Starting at `start`, exactly `size` steps returns to `start`.
- No index repeats before completing `size` steps.

If multiple short cycles form accidentally, `pointerChase` may spin through a few hundred slots, keeping the entire working set cached even when `size` is in the millions. That invalidates the experiment.

## 9. Reading results: avoid averages hiding bad workloads

### 9.1. Do not blend uniform and hotspot into one “overall score”

Assume the table below presents **hypothetical numbers illustrating how to ask questions**, not measured benchmark runs:

| Workload | Dense array (ns/lookup, hypothetical) | HashMap (ns/lookup, hypothetical) | Question |
| --- | ---: | ---: | --- |
| UNIFORM, small size | 3 | 7 | Advantage from layout or cache? |
| UNIFORM, large size | 17 | 33 | How do footprint and TLB affect speed? |
| HOT95, large size | 5 | 11 | Is the hotset cached? |
| ZIPF1, large size | 9 | 19 | What share hits top keys? |

Never take a plain arithmetic mean across four rows and claim a structure is **“X% faster in production”**. Production has its own traffic mix. With reliable weights `w_i` and equivalent measurements, you can estimate a **weighted mean time**:

\[
\overline{t}=\sum_i w_i\,\overline{t_i},
\qquad \sum_i w_i=1.
\]

When requests involve multiple lookups, I/O waits, cache contention, or long tails, even a weighted mean is only an approximation. For request-level latency, measure end-to-end on realistic traffic mixes instead of adding raw speedup percentages.

### 9.2. Throughput, mean latency, tail latency, and allocation

| Metric | Question answered | Limitation |
| --- | --- | --- |
| `ns/lookup` or `ns/element` | Average time per logical operation? | Must normalize by exact operation count. |
| `ops/s` | Operations completed per second? | Must clarify whether “op” is request, batch, or key. |
| `p50/p95/p99 latency` | Latency at user-critical quantiles? | Needs real request samples; microbenchmark means cannot substitute. |
| `allocations/op` | Bytes/objects allocated per operation? | Escape analysis, boxing, and GC vary by JIT. |
| `GC pause/GC CPU` | How does garbage collection affect throughput/latency? | Must examine heap pressure and runtime environment. |
| `cache/TLB misses` | Signs of poor memory locality? | Hardware counters depend on CPU, tooling, and permissions. |
| `branch misses` | Are branches unpredictable on mixed data? | Cannot deduce solely from switch count or variant count. |
| `bytes shuffled/temporary I/O` | For distributed/DB workloads, how much data moves? | Cannot be measured by a single-process JMH run. |

Quantiles **do not add** like means. If A's p99 is 10 ms and B's p99 is 20 ms, pipeline A→B's p99 is not automatically 30 ms. Measure the combined distribution and cross-stage correlations.

### 9.3. For skewed data, measure two tiers of outcomes

A system can show high aggregate throughput because hot keys hit cache, while cold-key requests stay slow. Separate:

- **Hot-key requests:** share, hit rate, latency, contention.
- **Cold-key requests:** latency, cache misses, storage/remote accesses.
- **Mixed traffic:** p50/p95/p99 and overall throughput.

With multiple business variants, break down metrics by variant A/B/C and data region. **Simpson's paradox** can arise: overall average improves because easy requests grew in proportion while every hard group got slower. Per-group reporting prevents false conclusions.

### 9.4. Error margins and stability

JMH reports means and variation metrics across iterations and forks. Never grab **the single best run** and discard the rest.

Record:

1. Appropriate central metric.
2. Dispersion / uncertainty estimate reported by JMH.
3. Per-fork results when diagnosing startup/JIT issues.
4. Effect size relative to real workloads.
5. Whether the difference exceeds cross-run variance.

A few nanoseconds' difference in a microbenchmark may be irrelevant operationally if end-to-end is dominated by network, serialization, or DB. Conversely, 5% CPU savings on a hot path running billions of times daily can matter—still verify correctness and maintenance costs.

## 10. JVM, cache, and profilers: diagnosing root causes

### 10.1. Warm-up and JIT profiles

Java/JVM uses an interpreter, tiered compilation, JIT inlining, and profile-guided optimizations. Different benchmark patterns produce different JIT machine code:

- `ONE` exercises a single frequent branch.
- `BALANCED_SHUFFLED` exercises multiple branches at one call site.
- Repeated lookups can turn into hot paths.
- `HashMap.get` and boxing may inline or optimize differently.

Warm-up must run long enough so measured methods match long-lived server states. Never assume a fixed iteration count always suffices on every JVM. For startup or short-lived jobs, build a **separate startup measurement**, rather than using steady-state scores.

### 10.2. Dead-code elimination and constant folding

Benchmarks lacking result sinks risk having work eliminated by the compiler. Hence JMH methods return `long sum` for the harness to observe. However, **returning `sum` does not prevent over-optimization** if inputs are hardcoded or loops lack runtime data dependencies.

In our example:

- Data comes from JMH state.
- Traces are read inside benchmark methods.
- Sums depend on array/map contents.

If changed to `for (...) sum += 1`, the JIT can collapse the loop into multiplication; the benchmark no longer measures data reads.

### 10.3. Caches warmed by the benchmark itself

If `randomIndices[]` holds the exact same 65,536 slots reused millions of times, both the index stream and parts of `values[]` stay cached. “Random” ordering does not imply **coldness**.

To test colder regimes, prepare multiple traces/datasets whose combined working set exceeds LLC and rotate systematically, or measure realistic app workloads. Never try to “clear cache” by scanning a giant array inside the timed method and comparing variants without accounting for that scan cost—it creates a different workload and pollutes bandwidth.

### 10.4. Diagnostic tools

| Tool / approach | Useful for viewing | Caution |
| --- | --- | --- |
| JMH `gc` profiler | Allocation rates and GC metrics in benchmarks | Interpret per JMH/JDK version and workload. |
| Java Flight Recorder (JFR) | CPU samples, allocations, GC, thread states in JVM apps | Sampling has overhead and finite resolution; not a per-lookup timer. |
| async-profiler | CPU/allocation/lock profiles per config and OS | Sampling depends on OS permissions and event types. |
| Linux `perf stat` / `perf record` | Cache, TLB, branch, instructions/cycles when hardware permits | PMU event names and permissions vary across CPUs/OSes. |
| JMH `perfasm` / JIT disassembly | Instruction mix, inlining, and hot-loop assembly | Needs proper disassembler/`perf` setup; non-portable. |
| OS/hardware metrics | CPU frequency, context switches, page faults, NUMA | Uncontrolled background load skews findings. |

If `arraySorted` wins, hypothesize **fewer cache/TLB misses** and test with profilers/counters. Never infer “fewer cache misses” solely from shorter wall time; JIT, branches, and instruction counts can differ too.

### 10.5. Allocation and garbage collection

With `HashMap<Integer,Integer>`, both map nodes and boxing allocate. In our example, map construction sits outside timed methods; boxing inside `map.get(intKey)` may or may not be scalar-replaced by the JIT depending on version and code path.

To separate effects:

1. Measure lookup-only on a prebuilt map.
2. Measure **build + lookup** in a separate benchmark if indexes are built per batch.
3. Measure allocations/op and GC with profilers.
4. Test a primitive-key map when justified, keeping inputs and correctness equivalent.

Never assert **“HashMap allocates an Integer per lookup”** or **“JIT always eliminates boxing”** as universal laws; both depend on actual runtime and code.

### 10.6. False sharing and NUMA when adding threads

When multiple threads write to counters or nearby slots, cache lines ping-pong across cores even for logically separate variables (*false sharing*). For large datasets on multi-node NUMA machines, allocation placement and thread affinity affect latency.

These are not the main driver of single-threaded random reads. Add them to experiments only when the target app has matching concurrency/NUMA traits, and measure under control.

## 11. Reproducible experimental workflow

Ordered workflow:

```mermaid
flowchart TD
    A["Define output contract and workload"] --> B["Choose axes: size, skew, variants, access pattern"]
    B --> C["Generate traces with fixed seed"]
    C --> D["Validate histogram, unique keys, and multiset"]
    D --> E["Test correctness of each implementation"]
    E --> F["JMH warmup, forks, measurements"]
    F --> G["Save JSON + JVM/CPU/settings"]
    G --> H["Compare groups and inspect variance"]
    H --> I{"Results clear enough?"}
    I -->|"Not yet"| J["Form hypothesis, change one variable, re-measure"]
    J --> F
    I -->|"Yes"| K["Profile + end-to-end verification"]
```

### 11.1. Lock down confounding factors

Where possible, hold constant:

- JDK/JVM version, flags, GC, min/max heap, and JIT settings.
- CPU model, core/thread count, power mode, throttling status.
- OS, background load, container runtime, and CPU/RAM limits.
- Data volume, key/value types, trace seed, generator version.
- Thread count, JMH warm-up/measurement/forks, and timeout thresholds.
- Metric normalization rules, including or excluding setup/sort/build costs.

Record the git revision or benchmark hash **when working in an authorized repository**, plus dataset names and measurement date. In this task, the worker edits only the assigned knowledge Markdown file and creates no benchmark files or reports elsewhere.

### 11.2. Correctness tests before benchmarking

On a small sample covering duplicate keys, rare keys, and types A/B/C:

- `arrayRandom` and `hashMapRandom` must return the exact same sum on the same trace when the map holds all key-value pairs.
- `arrayRandom` and `arraySorted` must share the same key multiset and sum.
- `BALANCED_GROUPED` and `BALANCED_SHUFFLED` must hold the same `(kind,payload)` multiset and total sum.
- `pointerChase` must follow one valid cycle; when verifying against an oracle, write a reference traversal in tests rather than reusing the benchmark loop verbatim.
- When converting AoS to SoA, every column of a row must stay aligned by ID; validity/missing flags must move under the exact same permutation.

A fast measurement that drops or alters records is a **correctness bug**, not an optimization.

### 11.3. Run multi-variant benchmarks in planned cycles

When comparing A/B/C, **never measure A in one session and B in another** and credit all differences to code. Sessions may differ in CPU temperature, background load, and environment state.

Repeat balanced schedules such as A–B–C, C–B–A across forks or times while logging data and settings. JMH forks JVMs automatically, yet authors must still save results to inspect variance instead of grabbing one favorable run.

### 11.4. Do not “pick the prettiest benchmark” across many configs

When testing dozens of combinations, some results will look impressive by statistical noise alone. Pre-specify **primary hypotheses**, evaluate effect sizes, analyze uncertainty, and validate on held-out workloads not used for tuning.

Especially when optimizing for HOT95, also measure **UNIFORM, ZIPF1, cold keys, and time-varying patterns** to catch regressions elsewhere.

## 12. Common mistakes and how to avoid them

| Mistake | Why it misleads conclusions | Fix |
| --- | --- | --- |
| Benchmarking only uniform data for skewed production | Hotsets, skew, and contention differ starkly | Add hotspot/Zipf and production-measured distributions. |
| “Random” using a tiny 32-key list repeatedly | Everything fits in cache | Report distinct keys, working set, and reuse rate. |
| Mapping Zipf rank directly to front array indices | Mixes frequency skew with spatial locality placement | Shuffle rank-to-key or measure both placements separately. |
| Calling RNG inside one method and not another | Benchmark includes data generation cost | Precompute traces or isolate experiments. |
| Comparing sorted vs. shuffled using two different key sets | Results reflect both order and key distribution | Exact same key multiset, permuted only. |
| Shuffling one SoA column without sibling columns | Corrupts entity identity and semantics | Apply shared permutation across all columns and validity masks. |
| Comparing map vs. array and blaming only “cache” | Maps also incur hashing, boxing, and indirection | Name representations clearly; profile memory and allocations. |
| Benchmarking one variant when production is polymorphic | Different JIT/branch profiles | Measure multiple variant ratios and orderings. |
| Comparing balanced grouped vs. shuffled while changing payloads | Fails to isolate order | Preserve exact `(variant,payload)` pairs. |
| Treating gather and pointer chase as the same task | Differ in dependency and array reads | Interpret as two distinct access patterns. |
| Not inspecting empirical histograms | Generator might not match target skew | Measure top-key share, unique keys, and quantiles. |
| Measuring only hot loops after sorting/index building | Drops preparation costs production pays | Add end-to-end benchmarks or compute amortization. |
| Skipping JVM warm-up or timing only first call | Measures startup/JIT instead of steady state | Use JMH warm-up; measure startup separately if relevant. |
| Not consuming/returning results | JIT may eliminate work | Return sum/Blackhole and verify correctness. |
| Confusing `ns/invocation` with `ns/lookup` | Off by factors of thousands | Normalize by exact logical operation count. |
| Averaging all distributions unweighted | Hides cold tails or slow variants | Report per-scenario, and weight carefully when justified. |
| Inferring p99 from JMH average time | Lacks request latency distribution | Measure end-to-end latency under realistic load. |
| Picking fastest run and discarding dispersion | Vulnerable to CPU/OS/GC jitter | Multiple forks, iterations, and store raw outputs. |
| Forcing SIMD/JIT without verifying outputs | Can speed up wrong math or broken layouts | Correctness oracle first, profiler second. |

## 13. Evaluation checklist before accepting an optimization

```text
Goal: CPU, throughput, ns/lookup, or request p95/p99?
Are outputs and correctness semantics clearly defined?
How many rows and distinct keys in representative datasets?
Uniform/hotspot/Zipf or production traces?
Were histograms, top-1% share, and unique-key counts measured?
Were hot keys accidentally placed adjacent to each other?
What are the data/variant types and ratios?
Are both grouped and shuffled variants tested on the exact same records?
Is the access sequential, random gather, or pointer chasing?
Are reads dependent on prior reads or parallelizable?
How does the working set compare to L1/L2/LLC/DRAM/TLB?
Is warm vs. cold cache state clearly documented?
Do compared implementations share identical key-values and operation counts?
Are sorting, index building, packing, and allocation costs counted?
Are JMH @State, @Param, @Setup, warmup, forks, and op-counts sound?
Are JDK/JVM/CPU/OS/GC/heap/thread counts logged?
Do return values/Blackhole prevent work elimination?
Were correctness and histograms verified beforehand?
What are variance, confidence, and cross-fork differences?
Do cache/TLB/branch/allocation profiles back the hypothesis?
What about cold-key latency, hot-key contention, and tail latency?
Do AoS/SoA/bitmap/entityId mappings preserve invariants?
If workloads drift over time, when should benchmarks re-run?
Decision criteria: speed, RAM, GC, maintainability, correctness?
```

## 14. Practice lab: skewed telemetry with multiple event types

A service handles queries for **1 million devices** across three request types:

- **A — read current sensor value:** ~70% of requests.
- **B — check alert status:** ~20% of requests.
- **C — read metadata:** ~10% of requests.

In collected traces, 90% of `deviceId` queries hit the top 1% hot devices. Some requests must preserve arrival order, while batch analytics jobs may permute order and restore output positions afterward.

### 14.1. Experiment design requirements

1. Document contracts for IDs, request types, missing data, and outputs; distinguish `0` from `missing`.
2. Design three ID distributions: uniform, HOT90, and ZIPF1; report empirical histograms, top 1% share, and distinct keys.
3. Build both clustered and scattered hot-key placements while preserving **the exact same rank trace** across both layouts.
4. Build a 70/20/10 variant mix, plus a version containing **the exact same requests** grouped by variant; explain when grouping is legal.
5. Compare `int[]`, an appropriate primitive-key map, and `HashMap<Integer,Integer>` over the same key-values; record boxing and index-build costs.
6. Test independent random gather and pointer chase. Note differences in data dependency; never classify them as two implementations of one API.
7. Run single-threaded JMH baselines across multiple sizes; verify correctness first and export JSON results.
8. Re-measure with controlled shared state/concurrency; distinguish per-thread local hotsets from shared hotsets and lock contention.
9. Use JFR/`perf`/async-profiler as supported by the host to test hypotheses on GC, cache/TLB misses, branch misses, or memory bandwidth.
10. Measure end-to-end throughput and request p95/p99 under production-like traffic. Propose decision criteria and rollback triggers.

### 14.2. Example of responsible interpretation

Suppose (hypothetically) `HOT90` on arrays runs faster than uniform, while `BALANCED_SHUFFLED` runs slower than `BALANCED_GROUPED`. Responsible interpretation states:

- A small hotset **may** raise cache hit rates; confirm with counters/data.
- Grouping variants **may** improve branch predictability and locality; confirm with identical request multisets and machine code if needed.
- Sort/grouping cost **may not** pay off on small batches.
- If requests require immediate ordered replies, grouping optimizations may violate latency/ordering contracts.
- Single-threaded numbers **prove nothing certain** about contention when many workers hit hot keys concurrently.

Never claim “SoA is proven X× faster on every workload” from one dataset, one machine, and one measurement.

**Conclusion:** Measuring performance under **skewed distributions, multiple variants, and random access** requires accurate workload specification and separating axes of variation. Uniform, hotspot, and Zipf-like distributions shift key frequencies; grouped vs. shuffled variants alter branches and layout; random gather differs from pointer chasing through address dependencies. Generate seeded traces, inspect histograms and multisets, use JMH with matching units, inspect cache/JIT/GC when needed, and evaluate per-group results before aggregating. In Data-Oriented Programming, a design qualifies as an optimization only when it **preserves the data contract and improves realistic workloads**, not merely because it wins a favorable microbenchmark.
