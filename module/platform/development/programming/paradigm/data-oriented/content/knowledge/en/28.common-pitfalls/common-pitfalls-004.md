# Optimizing Memory Layout When the Algorithm Is Still the Bottleneck

## 1. Common Scenario: Data Is Contiguous, Yet the Program Is Still Slow

In **Data Oriented Programming (DOP)**, we often learn to move from scattered objects to contiguous arrays, separate hot fields, batch operations, and help CPU caches, prefetching, or SIMD work better. Those techniques are valuable, yet there is a common thinking trap:

> Seeing a slow program, immediately switch **AoS to SoA** or primitive arrays when the real cause is that **the algorithm is doing far too much work**.

Suppose a learning management system has 30,000 courses and must process 500,000 progress events. Each event contains `courseId`. To find the corresponding scoring rule, the program scans the 30,000-course list linearly for every event. If most events match courses at random positions, each lookup inspects roughly half the list on average.

~~~text
500,000 events × ~15,000 courses checked/event
            ≈ 7,500,000,000 ID comparisons

               CHANGE LAYOUT ONLY
Course[] objects --> int[] courseIds + int[] coursePoints
          still scanning for each event
                     |
          still ~7.5 billion checks

               CHANGE ALGORITHM
Build courseId -> coursePoints index once
          then look up each event
                     |
         ~30,000 steps to build index
         + 500,000 expected lookups
~~~

**Important:** these numbers are estimates from lookup-distribution assumptions, not benchmark results. Hash lookups do not guarantee constant time in the worst case and carry their own memory, allocation, and locality costs. Still, the example illustrates decision order: **eliminate unnecessary work first; optimize how the CPU executes the remaining work second**.

This applies far beyond lookups: nested joins, re-sorting on every query, recomputing aggregates inside loops, N+1 database calls, multi-pass full-graph traversals, and materializing unnecessary intermediate datasets.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **algorithmic complexity**, **actual work volume**, and **per-element cost**.
2. Spot when changing memory layout improves only a constant factor while leaving an `O(NQ)` or `O(N²)` loop intact.
3. Use profiling and multi-size measurements to target **the right bottleneck**.
4. Apply indexing, sort-merge, hashing, precomputation, or query rewrites where appropriate.
5. Interpret Amdahl's Law, cost models, and Roofline without substituting formulas for empirical data.
6. Compare AoS/SoA, hash indexes, and batch strategies **fairly under identical semantics**.
7. Verify correctness, missing/duplicate data, index build costs, memory, and updates.
8. Recognize when layout optimization **genuinely becomes the right step** after the algorithmic bottleneck is resolved.

## 2. Two Different Questions: "How Much Work?" vs. "How Expensive Is Each Unit of Work?"

A rough model for a kernel:

\[
T \approx W \times C + T_{\mathrm{setup}} + T_{\mathrm{sync}},
\]

where:

- `W` is the count of logical operations (comparisons, lookups, elements visited, writes, etc.).
- `C` is the average cost per operation under current cache, CPU, branch, and layout conditions.
- `T_setup` includes building indexes, sorting, decoding, layout conversion, and allocation.
- `T_sync` includes worker communication, locks, atomics, queues, or transactions if any.

This is an explanatory model, not an exact equation predicting every program. Per-operation cost is not constant: cache misses, branch mispredictions, GC, memory contention, and vectorization alter it with size and data.

Even so, the model separates two kinds of optimization:

| Optimization Direction | Primarily Impacts | Example |
|---|---|---|
| **Change algorithm / query** | Reduces work count `W` | `N×Q` scan → build index + `Q` lookups |
| **Change data representation** | Reduces per-op cost `C`, sometimes `T_setup` | AoS → SoA, objects → primitive arrays |
| **Batch processing** | Reduces overhead, exploits locality, sometimes cuts `W` | Group by key to avoid repeated lookups |
| **SIMD / vectorization** | Processes multiple elements in fewer instructions | Vector addition over numeric columns |
| **Caching / memoization** | Trades repeated compute for build + lookup | Cache pure function outputs |
| **I/O optimization** | Cuts round trips/waits and bytes read | Batch query replacing N+1 queries |
| **Concurrency** | Spreads work across resources | Key-partitioned work with clear ownership |

These categories are **not mutually exclusive**. For instance, switching to a sort-merge join changes both the algorithm and the access order; batching can enable `O(N+Q)` processing instead of per-event lookups. Measure to see where gains come from.

### 2.1. Big-O Is Not a Stopwatch

Notation like `O(N)`, `O(N log N)`, or `O(N²)` describes how cost grows with input size in a model; it does not directly predict CPU wall time.

An `O(N)` algorithm can be slower than `O(N log N)` on tiny inputs if it has high overhead; an expected `O(1)` hash table can lose to a linear array scan over a few dozen elements sitting in L1 cache. At large `N`, however, differences in work volume can easily dwarf small constant-factor improvements.

### 2.2. Do Not Use Big-O to Ignore Data Distribution

A linear scan looking up keys has:

- Best case: key is at the start, `O(1)`.
- Hit at uniform random positions: roughly `N/2` comparisons on average.
- Missing key: `N` comparisons.
- If hot keys frequently sit near the front, performance differs dramatically from uniform random access.

Therefore, record **catalog size `N`, query count `Q`, hit/miss rate, key distribution, and data ordering** before choosing a data structure.

## 3. Compare Work Magnitude Before Optimizing Cache

Suppose there are `N` courses and `Q` events. Scanning linearly for each event:

\[
W_{\mathrm{scan}} \in O(NQ).
\]

If hits are uniformly distributed and every key exists, the expected number of comparisons is roughly:

\[
E[C_{\mathrm{scan}}] \approx \frac{Q(N+1)}{2}.
\]

Using a hash index built once:

\[
W_{\mathrm{hash}} \in O(N + Q)\quad
\text{on average / in expectation with good hashing}.
\]

With many duplicate keys, heavy hash collisions, or adversarial inputs, lookups can degrade; that is why you must understand the **assumptions** behind expected complexity.

| `N` courses | `Q` queries | Uniform-hit scan (est. comparisons) | Index: build + lookups |
|---:|---:|---:|---:|
| 32 | 100 | 1,650 | 32 + 100 |
| 1,000 | 100,000 | 50,050,000 | 1,000 + 100,000 |
| 30,000 | 500,000 | 7,500,250,000 | 30,000 + 500,000 |
| 1,000,000 | 10,000,000 | 5,000,005,000,000 | 1,000,000 + 10,000,000 |

"Build + lookups" counts **logical operations**, not CPU instructions or wall time. A hash lookup involves hash computation, probing, pointer chasing, and cache misses, so never divide the two columns to predict a speedup.

### 3.1. The Economics of an Index

An index usually pays off when:

- Catalog data is queried many times.
- The index can be reused across multiple batches.
- Catalog updates are infrequent relative to queries.
- Memory overhead fits within budget.

An index may not be worth it when:

- The catalog is tiny and queries are few.
- It is scanned only once.
- Frequent updates make index maintenance expensive.
- Keys cannot be hashed under the contract, or order/range queries call for a different structure.

You must compare not just `scanTime` vs. `lookupTime`, but also:

\[
T_{\mathrm{scan}} \approx Q \cdot C_{\mathrm{scan}}(N),
\]
\[
T_{\mathrm{index}} \approx T_{\mathrm{build}}(N)
                         + Q\cdot C_{\mathrm{lookup}}.
\]

If the same index is reused `R` times, build cost amortizes across batches; if rebuilt for every query, the benefit can evaporate.

## 4. Signs the Algorithm Is Still the Primary Bottleneck

Warning signs worth investigating:

1. Runtime grows **nearly quadratically** when element counts double under comparable workloads/rates.
2. Profiling shows the same lookup, sort, filter, or aggregate called millions of times.
3. Database logs show repeated per-row queries (N+1 pattern).
4. Code loops repeatedly across an entire array to find a field/ID that could be indexed.
5. Switching AoS to SoA brings small gains, while changing the query structure slashes scan count sharply.
6. The program repeatedly compares, hashes, or re-serializes identical inputs instead of using bounded reuse.
7. Total time is concentrated in loop nesting or algorithmic branches rather than primarily memory stalls.

These are **signals**, not final proof. An `O(N)` program can still be slow due to memory latency; an `O(N²)` program on small data can still be fast.

### 4.1. Measure Across a Size Series to Check Growth

If the algorithm and distribution remain fixed across sizes `N, 2N, 4N`:

| Ideal Workload Shape | Doubling `N` (`Q` fixed) | Doubling Both `N` and `Q` |
|---|---|---|
| Per-query scan `O(NQ)` | ~2× | ~4× |
| Build index + queries `O(N+Q)` | Depends on `N/Q`, under 2× | ~2× |
| Sort `O(N log N)` | Slightly over 2× for large `N` | Also depends on sort count |

This describes operation-count trends, not guaranteed wall-clock ratios. Crossing cache sizes, changing GC/JIT tiers, or hitting paging alters timing curves; keep environment and distributions consistent.

### 4.2. Separate CPU Time, Wall Time, and I/O

If an endpoint takes 900 ms and spends 800 ms waiting on 800 database calls, changing the layout of a 10 ms Java loop will barely dent latency. If a CPU profiler shows hash lookups taking 60% of time *after* N+1 queries are fixed, that is the time to investigate lookup cost and locality.

**Ask first:** is the slow time spent in CPU kernels, network/DB, GC, synchronization, or redundant recomputation?

## 5. Amdahl's Law: Optimizing a Small Piece Cannot Save the System

Suppose fraction `f` of total time can be improved by factor `s`, while the rest stays unchanged. Under the idealized Amdahl model:

\[
S_{\mathrm{total}} =
\frac{1}{(1-f)+f/s}.
\]

If an AoS → SoA loop accounts for only 10% of total time and you make it 4× faster:

\[
S_{\mathrm{total}} =
\frac{1}{0.9+0.1/4}
\approx 1.081.
\]

The overall program is only about **8.1% faster**, not 4× faster.

Conversely, if 80% of time sits in linear lookups and an index design drastically reduces work there, the theoretical ceiling is much higher—**provided** index building, allocation, memory footprint, and new steps are included in real measurements.

### 5.1. What Does Amdahl's Law Assume?

- The unoptimized portion keeps its exact cost.
- Changing the hot portion creates no new bottleneck.
- Workload distribution and work units remain unchanged.
- Stage times partition cleanly without complex overlap.

Changing an algorithm can alter pipeline structure, cache behavior, and allocations, so pre-optimization `f` is only an initial thinking tool. **Do not apply Amdahl's formula mechanically** to predict post-redesign numbers.

## 6. Roofline and Bandwidth Limits: Knowing When Layout Matters

The Roofline model relates attainable compute throughput to **arithmetic intensity**:

\[
I = \frac{\text{compute operations}}
         {\text{bytes transferred across the memory level considered}},
\]
\[
P_{\mathrm{attainable}} \lesssim
\min(P_{\mathrm{peak}}, B_{\mathrm{effective}}\times I).
\]

Here `P_peak` is peak compute capacity and `B_effective` is effective bandwidth. The model helps separate workloads limited by compute from those limited by data movement.

However, hash/scan lookup algorithms involve many comparisons, branches, and dependent memory accesses; they are not necessarily well described by FLOP/s. For record-processing programs, metrics like `instructions/op`, `cache misses/op`, `branch misses`, `allocation bytes/op`, and `rows/s` are often more informative than FLOPs.

### 6.1. When Are Memory-Bound Signals Trustworthy?

- CPU is already operating near observable memory bandwidth on comparable workloads.
- Latency rises sharply once the working set exceeds cache and accesses have poor locality.
- Appropriate profilers/hardware counters show heavy memory stalls/cache misses.
- SoA cuts bytes read/indirection while logical operation counts stay constant.

Interpret these signals alongside CPU/JVM/NUMA/GC behavior; **high cache misses alone do not prove layout is the primary issue** if excess accesses come from redundant loops.

### 6.2. Memory Touch Count Also Depends on the Algorithm

Suppose the whole catalog is scanned for each event. Even if each entry is just an `int courseId` (4 bytes), the workload still streams through the catalog repeatedly. Shrinking header/reference overhead helps, yet **eliminating billions of redundant scans** usually has a much bigger impact.

Section takeaway: Roofline and profiling tell you whether the remaining work is **memory-bound**, not to skip fixing algorithmic complexity.

## 7. Experiment Design: From Hypothesis to Measurement

Before writing optimization code, prepare an experiment matrix:

| Branch | Algorithm | Data Layout | Purpose |
|---|---|---|---|
| A | Linear scan per event | AoS objects | Baseline |
| B | Linear scan per event | SoA arrays | Measure layout effect with fixed algorithm |
| C | One-time hash index, lookup per event | AoS + index | Measure algorithm/index effect |
| D | Suitable hash/index or direct-address array | SoA/primitive | Measure layout effect after algorithmic fix |

If you compare only A against D, the difference mixes **two simultaneous changes**. Compare A/B, A/C, and C/D in the same environment; record setup cost, results, and workload for each.

### 7.1. Variables to Lock Down

- Catalog count `N`, event count `Q`, hit/miss distribution.
- Duplicate-key and missing-key rules.
- Event data and output values **semantically identical**.
- Fixture generation algorithm/seed and checksum/expected result.
- JDK/JVM build, heap/GC, CPU/NUMA, and thread count.
- Warm-up, forks, measurement iterations, and execution order.
- Whether index building, sorting, layout conversion, and resets are included.

**Never compare a lookup-only benchmark** of the indexed variant directly against **scan + parse + serialize** of the baseline. Keep work scope identical.

## 8. Java 17 Example: Same Data, Three Lookup Approaches

Let's design a simple learner-progress dataset:

- `Course(id, points)`: course ID and points awarded per completed unit.
- `Event(courseId, quantity)`: an event adding `quantity × points`.
- All course IDs are unique; in the test dataset, events always reference existing IDs.
- The result is a **`long` total score**, with the rule that no valid event may be skipped.

Three approaches:

1. **AoS + scan**: `Course[]` array searched with a loop.
2. **SoA + scan**: `int[] ids` and `int[] points`, still searched with a loop.
3. **AoS + hash index**: build `Map<Integer,Integer>` once, look up by ID.

The goal is not to claim option 3 is always fastest; the goal is to **isolate what changed**.

### 8.1. Complete Compilable Java File

Place the code below in `AlgorithmBeforeLayoutDemo.java`:

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.SplittableRandom;

public final class AlgorithmBeforeLayoutDemo {
    private AlgorithmBeforeLayoutDemo() {}

    record Course(int id, int points) {}
    record Event(int courseId, int quantity) {}

    record Fixture(
        Course[] courses,
        Event[] events,
        long expectedTotal
    ) {}

    record Columns(int[] ids, int[] points) {}

    static volatile long consumed;

    static Fixture generate(
        int courseCount, int eventCount, long seed
    ) {
        if (courseCount <= 0 || courseCount > 100_000
                || eventCount < 0) {
            throw new IllegalArgumentException("Invalid sizes");
        }

        SplittableRandom random = new SplittableRandom(seed);
        Course[] courses = new Course[courseCount];
        for (int i = 0; i < courseCount; i++) {
            // Unique IDs; do not assume index === ID.
            int id = 100_001 + 2 * i;
            int points = 1 + random.nextInt(100);
            courses[i] = new Course(id, points);
        }

        Event[] events = new Event[eventCount];
        long expected = 0;
        for (int i = 0; i < eventCount; i++) {
            int selected = random.nextInt(courseCount);
            int quantity = 1 + random.nextInt(5);
            int id = courses[selected].id();
            events[i] = new Event(id, quantity);
            // Oracle built from chosen index, not via measured code.
            expected += (long) courses[selected].points() * quantity;
        }
        return new Fixture(courses, events, expected);
    }

    static void requireUniqueCourses(Course[] courses) {
        Set<Integer> seen = new HashSet<>();
        for (Course course : courses) {
            if (!seen.add(course.id())) {
                throw new IllegalArgumentException(
                    "Duplicate course ID: " + course.id()
                );
            }
            if (course.points() <= 0) {
                throw new IllegalArgumentException("Invalid points");
            }
        }
    }

    static Columns convertToColumns(Course[] courses) {
        int[] ids = new int[courses.length];
        int[] points = new int[courses.length];
        for (int i = 0; i < courses.length; i++) {
            ids[i] = courses[i].id();
            points[i] = courses[i].points();
        }
        return new Columns(ids, points);
    }

    static long sumByObjectScan(
        Course[] courses, Event[] events
    ) {
        long sum = 0;
        for (Event event : events) {
            boolean found = false;
            for (Course course : courses) {
                if (course.id() == event.courseId()) {
                    sum += (long) course.points() * event.quantity();
                    found = true;
                    break;
                }
            }
            if (!found) {
                throw new IllegalArgumentException("Unknown course");
            }
        }
        return sum;
    }

    static long sumByColumnScan(
        Columns columns, Event[] events
    ) {
        long sum = 0;
        for (Event event : events) {
            boolean found = false;
            for (int i = 0; i < columns.ids().length; i++) {
                if (columns.ids()[i] == event.courseId()) {
                    sum += (long) columns.points()[i]
                           * event.quantity();
                    found = true;
                    break;
                }
            }
            if (!found) {
                throw new IllegalArgumentException("Unknown course");
            }
        }
        return sum;
    }

    static Map<Integer, Integer> buildIndex(Course[] courses) {
        Map<Integer, Integer> index =
            new HashMap<>(Math.max(16, courses.length * 2));
        for (Course course : courses) {
            Integer old = index.putIfAbsent(
                course.id(), course.points()
            );
            if (old != null) {
                throw new IllegalArgumentException(
                    "Duplicate course ID"
                );
            }
        }
        return index;
    }

    static long sumByIndex(
        Map<Integer, Integer> index, Event[] events
    ) {
        long sum = 0;
        for (Event event : events) {
            Integer points = index.get(event.courseId());
            if (points == null) {
                throw new IllegalArgumentException("Unknown course");
            }
            sum += (long) points * event.quantity();
        }
        return sum;
    }

    static void requireEqual(long actual, long expected) {
        if (actual != expected) {
            throw new AssertionError(
                "Result mismatch: " + actual + " vs " + expected
            );
        }
    }

    public static void main(String[] args) {
        // Scale large enough to show logical difference,
        // without fixing expected milliseconds across CPUs/JVMs.
        int courseCount = 3_000;
        int eventCount = 20_000;
        Fixture f = generate(
            courseCount, eventCount, 20261213L
        );
        requireUniqueCourses(f.courses());

        // Prepare inputs outside kernel measurement region.
        Columns columns = convertToColumns(f.courses());

        // Verify correctness first; never accept "fast but wrong."
        requireEqual(
            sumByObjectScan(f.courses(), f.events()),
            f.expectedTotal()
        );
        requireEqual(
            sumByColumnScan(columns, f.events()),
            f.expectedTotal()
        );
        Map<Integer, Integer> index = buildIndex(f.courses());
        requireEqual(
            sumByIndex(index, f.events()),
            f.expectedTotal()
        );

        // Simple warm-up runs for JVM; not JMH.
        for (int i = 0; i < 3; i++) {
            consumed = sumByObjectScan(f.courses(), f.events());
            consumed = sumByColumnScan(columns, f.events());
            consumed = sumByIndex(index, f.events());
        }

        long t0 = System.nanoTime();
        long scan = sumByObjectScan(f.courses(), f.events());
        long t1 = System.nanoTime();

        long soa = sumByColumnScan(columns, f.events());
        long t2 = System.nanoTime();

        long indexed = sumByIndex(index, f.events());
        long t3 = System.nanoTime();

        // Measure index build separately to keep cost models honest.
        long b0 = System.nanoTime();
        Map<Integer, Integer> newlyBuilt = buildIndex(f.courses());
        long b1 = System.nanoTime();
        requireEqual(
            sumByIndex(newlyBuilt, f.events()),
            f.expectedTotal()
        );

        requireEqual(scan, f.expectedTotal());
        requireEqual(soa, f.expectedTotal());
        requireEqual(indexed, f.expectedTotal());
        consumed = scan ^ soa ^ indexed;

        System.out.println("PASS; expected=" + f.expectedTotal());
        System.out.println("Object scan ms=" + (t1 - t0) / 1e6);
        System.out.println("Column scan ms=" + (t2 - t1) / 1e6);
        System.out.println("Indexed lookup ms=" + (t3 - t2) / 1e6);
        System.out.println("Index build ms=" + (b1 - b0) / 1e6);
        System.out.println("sink=" + consumed);
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac --release 17 AlgorithmBeforeLayoutDemo.java
java AlgorithmBeforeLayoutDemo
~~~

Valid output must contain `PASS` and the four timings. **There are no fixed millisecond numbers**: CPU, JIT, GC, background system load, and input distribution affect empirical runs. This snippet uses simple `System.nanoTime()` for teaching purposes and **does not qualify as production benchmark evidence**.

### 8.2. Why Is This Example a Meaningful Comparison?

All three variants:

- Take the **exact same `Course[]` and `Event[]`** generated once by the fixture generator.
- Compute `points × quantity` accurately for every event in input order.
- Reject events referencing nonexistent course IDs instead of silently skipping them.
- Use `long` for the total to avoid overflow when cumulative scores exceed `int` range.
- Share an **independent oracle** created during data generation to check `expectedTotal`.

Differences isolated:

| Variant | What Changed? | What Stayed the Same? |
|---|---|---|
| Object scan | AoS baseline | `O(NQ)` |
| Column scan | Arranged IDs/points in contiguous arrays | Still `O(NQ)` |
| Hash lookup | Built an index structure | Expected `O(N)` build + `O(Q)` lookup |

The valid conclusion from this example is that **we built a measurement separating algorithm from layout**, not an unmeasured claim about a specific speedup number.

### 8.3. Limitations to Fix in Serious Benchmarks

1. Only a single timing sample per variant; noise can be large.
2. Fixed execution order (scan → SoA → index) introduces JIT/cache/thermal bias.
3. Index is built once and lookup timed separately; add a **build + lookup** measurement for one-shot workloads.
4. `Map<Integer,Integer>` incurs boxing and heap overhead affecting GC/footprint.
5. For other seeds or tiny catalogs, results can flip.
6. No forks, JMH harness, GC profiler, or hardware counters.
7. The sample does not report index byte size or cache residency.
8. `Course[]`/`Event[]` in Java hold references to record objects; `Columns` splits only the catalog. The two representations do not differ "solely in physical layout" in an absolute sense because allocation and GC differ when building the data.

To deeply study memory layout effects, convert `Event[]` to SoA as well and measure **the entire pipeline**, rather than comparing one variant reading IDs via objects against another given pre-packed columns for free.

## 9. Index Build Costs, Consistency, and Data Bugs

A hash index is derived data from the authoritative catalog:

~~~text
Authoritative catalog:
  Course(id, points)
      |
      v
Derived index:
  courseId -> points
      |
      v
Many event lookups
~~~

This means `index` and `catalog` must share **the same logical version**. If a course changes its points after the index is built, querying the old index returns wrong answers even though it is fast.

### 9.1. Contract for Duplicate IDs

Catalog:

~~~text
Course(42, 10)
Course(42, 20)
~~~

If business rules dictate each `courseId` can appear only once, this is **invalid data**. A linear scan might return the first entry, while `Map.put` overwrites with the last entry. The two algorithms then no longer mean the same thing.

Validate uniqueness at the boundary:

~~~java
Integer previous = map.putIfAbsent(courseId, points);
if (previous != null) {
    throw new IllegalArgumentException("Duplicate ID");
}
~~~

In real code, `points` could be null if the schema allows it; then `putIfAbsent` plus checking `old != null` cannot distinguish presence from null value. Our lesson example defines `points` as a positive integer so it works here; with nullable values, check `containsKey` or design explicit types.

### 9.2. Missing Keys Must Not Silently Turn into Zero

If an event has a nonexistent `courseId`, depending on the contract you may:

- Reject the entire batch.
- Record a per-row error for the event.
- Route to a quarantine/queue awaiting catalog sync.
- Apply a default with **approved business semantics**.

Never silently use `map.getOrDefault(id, 0)` if `0` causes events to be scored zero without anyone noticing. Algorithmic optimization must never alter error-data policy.

### 9.3. Every Catalog Update Must Address the Index

If data is immutable per batch, building an index before the batch or reusing an index snapshot works cleanly. If the catalog changes continuously, you need to:

- Update the index and source within one consistent transaction/handoff.
- Build a new index via copy-on-write and publish atomically.
- Provide versioned snapshots to readers.
- Or rely on proper database indexes/transactions instead of manually maintaining two sources of truth in RAM.

A stale index may be faster, yet **wrong**. Correctness and snapshot-consistency tests come before benchmarks.

### 9.4. Memory Overhead Can Shift the Bottleneck

Java's `HashMap<Integer,Integer>` uses nodes, references, and boxing depending on implementation, which can increase heap/GC compared to contiguous primitive arrays. With millions of keys, the index can consume substantial RAM.

Alternative options that may fit better:

- **Dense integer IDs:** direct-address arrays or bitmaps, if ID bounds are small, strictly checked, and low-sparsity.
- **Sparse integer IDs:** primitive-key hash maps from suitable libraries to avoid boxing; measure collisions/footprint.
- **Static sorted IDs:** binary search in `O(log N)`, compact memory, and decent sequential locality in some workloads.
- **Two sorted streams:** merge join in `O(N+Q)` if already sorted, avoiding hash tables.
- **Range filters:** range trees/indexes or zoned data structures rather than plain hash lookups.

Do not turn expected `O(1)` into a dogma saying "always use `HashMap` everywhere."

## 10. Other Algorithmic Choices: Sorting, Binary Search, and Merge Joins

A hash index is only one option. When data is large or naturally ordered, another access pattern can win.

### 10.1. Sorted Catalog and Binary Search

If `courseIds[]` is sorted ascending, positions can be found via binary search:

\[
T_{\mathrm{binary}}(N,Q) \in O(Q\log N).
\]

For a rarely updated catalog, a co-ordered pair `int[] ids, int[] points` avoids object/hash-map overhead while querying much faster than a scan. However:

- Binary search jumps across memory locations and can suffer cache misses.
- Inserting/removing keys in a sorted array can shift `O(N)` elements.
- If unsorted initially, sorting cost `O(N\log N)` must be included in measurements.
- Duplicate keys must be caught per contract before or during sorting.
- Never sort `ids[]` independently of `points[]`, or column alignment breaks.

**Critical layout bug:** in SoA, `ids` and `points` align by row index. Sorting only `ids` makes lookups return **a different course's points** even though binary search found the right index.

### 10.2. Two Sorted Streams: Merge Join

If both the catalog and event list are sorted by `courseId`, a two-pointer merge join works:

~~~text
Catalog: (10,A), (20,B), (30,C)
Events:  (10,x), (10,y), (20,z), (30,t)

cursorCatalog = 0
cursorEvents = 0

while cursorEvents < Q:
  advance catalog to matching courseId
  process all events sharing that courseId
  error if courseId does not exist
~~~

When the catalog has unique IDs and both lists are already sorted, a merge join runs in `O(N+Q)` steps with strong sequential locality and avoids hash table overhead.

However, account for:

- **Sorting events** if not already ordered: `O(Q\log Q)`.
- **Sorting catalog** if not already sorted: `O(N\log N)`.
- Sort buffers or external sorting if data exceeds RAM.
- Output order semantics: if the API requires preserving original event order, retain original indices or reorder outputs back.
- Duplicate keys and multiple events hitting the same key; the join must preserve exact multiplicity.

**Rule:** do not switch from scan to sort-merge just because the formula looks nice; compare total cost in the **context of whether data is already sorted, reuse count, and ordering constraints**.

### 10.3. Direct-Address Tables and Dense IDs

Suppose `courseId` maps cleanly to integer indices in `[0, N)` with all slots valid. An array `int[] pointsById` gives `O(1)` reads `pointsById[id]` with good locality.

However, if IDs are random 64-bit integers, allocating an array up to the maximum ID is impossible. Before using a direct-address table, prove:

- The ID range is small enough to allocate.
- Sparse entries use an unambiguous validity bitmap/sentinel.
- Negative IDs, out-of-range values, and ID-compression collisions cannot occur.
- External ID ↔ internal index mappings remain stable across versions.

Never convert external IDs into internal offsets without checking invariants—doing so creates reference bugs or security holes.

## 11. The N+1 Queries Case: Layout Optimization Does Not Fix Round Trips

In a service, the algorithmic inefficiency may live in **how the database is called**, not in a CPU loop.

For example, an endpoint fetches 500 learners, then queries the database individually for each learner's courses:

~~~text
query learners           -> 1 round trip
for each learner:
    query enrolledCourse  -> 500 round trips
~~~

If one round trip has latency `L`, sequential query latency alone approaches `(N+1)L`, before counting DB execution. You do not need a specific `L` value to see the root cause.

Converting Java records from objects to arrays might cut downstream GC, yet it will not eliminate 500 round trips.

### 11.1. Choose Queries Suited to Cardinality

One option is a batch query:

~~~sql
-- SQL illustration; drivers require safe ID-list binding.
SELECT learner_id, course_id
FROM enrollments
WHERE learner_id IN (:learnerIds);
~~~

Or use a `JOIN` suited to your needs and DB indexes. Watch out for:

- Huge ID lists hitting parameter or query-plan limits.
- Joins multiplying rows on one-to-many relationships without preserving semantics.
- Checking query plans, indexes, row counts, cardinality estimates, and transaction isolation.
- Defining stable ordering, consistency, and batch sizes for paginated data.
- Chunking batch queries to stay within driver/DB parameter limits.

The goal is **reducing round trips while preserving data correctness**, never claiming "one query is always faster in every case."

### 11.2. Diagnostic Signals and Metrics

| Metric | CPU Scan / Lookup | N+1 Database Calls |
|---|---|---|
| CPU profiler | Heavy loops, comparisons | Often low because threads are waiting |
| DB query count | Low or unrelated | Grows linearly with row count |
| Tracing spans | One long compute span | Hundreds of query spans |
| Rows/bytes transferred | Depends on layout | Many trips / round trips |
| Priority bottleneck | Data structure / algorithm | Query plan, batching, DB indexes |

A report saying "CPU usage is low" does not prove code is efficient. If threads are waiting on I/O, slowness comes from call volume or latency at another layer.

## 12. Repeated Derived Computations: Precompute Before Tuning Physics

Another bug pattern:

~~~typescript
// Given a list of learners and all course score records.
for (const learner of learners) {
  const total = scores
    .filter(s => s.learnerId === learner.id)
    .reduce((sum, s) => sum + s.value, 0);
  result.push({ learnerId: learner.id, total });
}
~~~

With `L` learners and `S` score records, filtering the whole list for every learner costs `O(L\times S)`. Moving `scores` from objects to two primitive columns while still scanning `S` items per learner **still leaves massive redundant work**.

### 12.1. Aggregate in a Single Pass by Key

~~~typescript
type Score = Readonly<{
  learnerId: string;
  value: number;
}>;

function totalByLearner(
  scores: readonly Score[]
): ReadonlyMap<string, number> {
  const totals = new Map<string, number>();
  for (const score of scores) {
    // In production, data is already domain-validated:
    // non-empty ID, finite values, safe summation bounds.
    const old = totals.get(score.learnerId) ?? 0;
    totals.set(score.learnerId, old + score.value);
  }
  return totals;
}

function resultForLearners(
  learners: readonly { id: string }[],
  totals: ReadonlyMap<string, number>
): ReadonlyArray<{ learnerId: string; total: number }> {
  return learners.map(learner => ({
    learnerId: learner.id,
    total: totals.get(learner.id) ?? 0
  }));
}
~~~

Expected cost is one `O(S)` aggregation pass plus one `O(L)` projection pass instead of `O(LS)`, assuming average hash/map behavior holds.

### 12.2. Default-Zero Semantics Must Be Declared

In this example, the business rule assumes **a learner with no score records has total 0**. If "no records" must be distinguished from "scored 0," do not use `?? 0`; use a representation like:

~~~typescript
type TotalState =
  | Readonly<{ kind: "missing" }>
  | Readonly<{ kind: "present"; value: number }>;
~~~

This illustrates the DOP rule: **changing the algorithm must still preserve the data contract**. Never lighten computation by erasing the meaning of missing, null, duplicates, or order.

### 12.3. Floating-Point Accumulation Can Differ at the Bit Level

If `value` is floating-point, single-pass aggregation can change summation order compared to filtering per learner—especially if inputs were ordered differently. IEEE 754 addition is not strictly associative due to rounding:

\[
(a+b)+c \neq a+(b+c)
\]

in some cases. If the domain is money, use fixed-point/decimal per contract; if statistics, define tolerances and verify numerical stability. Do not declare "two algorithms equivalent" solely because a few small-number tests matched.

## 13. Graphs and Relations: Store Data to Serve Real Traversals

A graph has `V` vertices and `E` edges. Fetching a vertex's neighbors by scanning **all `E` edges** every time makes multi-vertex traversal very expensive.

~~~text
Edge list:
  (u1,v1), (u2,v2), ...

Get neighbors of u:
  scan all E edges,
  filter source == u
~~~

Turning the edge list from objects into two arrays `src[]`, `dst[]` improves scan locality, yet **if every vertex still scans all `E` edges**, logical work remains huge.

### 13.1. Adjacency Lists or CSR

You can build an adjacency index or a **Compressed Sparse Row (CSR)** representation:

~~~text
offsets: [0, 2, 3, 5]
targets: [1, 2, 0, 0, 1]

neighbors(0) = targets[0:2]
neighbors(1) = targets[2:3]
neighbors(2) = targets[3:5]
~~~

Looking up neighbors of vertex `u` slices `targets[offsets[u] .. offsets[u+1])`, costing work proportional to the vertex's degree instead of scanning all `E` edges per query.

This is a prime example: **physical representation** and **algorithmic structure** work tightly together. CSR makes data contiguous while letting traversals **touch only the needed slice**, reducing both per-access cost and total work.

### 13.2. CSR Does Not Fit Every Workload

- For static graphs or batch updates, CSR works well.
- For graphs with continuous edge insertions/deletions, updating CSR in-place can be costly.
- Reverse-edge queries may need a separate transpose/index.
- Multi-edges, self-loops, and neighbor ordering must be specified.
- Offsets must be monotonic, in bounds, and aligned with `targets` length.

Good DOP design picks the **access model and relational structure** before tuning alignment/SIMD, without isolating the two to the point of ignoring how algorithm and layout interact.

## 14. When Is Memory Layout Optimization the Right Choice?

Do not misread this lesson as "never optimize AoS/SoA." Many workloads already have an optimal algorithm, leaving **per-element hardware cost** as the real bottleneck.

| Workload | Situation | Potentially Suitable Layout Optimization |
|---|---|---|
| Summing one million numbers | `O(N)` near minimum since every number must be read | Primitive arrays, vectorization, alignment |
| Updating positions of one million particles | Every particle updates once | SoA for hot columns `x/y/vx/vy` |
| Filtering massive rows on one field | Every row must be inspected | Columnar scan, bitmaps, SIMD compare |
| ECS component processing | Only a subset of components needed | Archetype/chunks, dense component arrays |
| Joining two sorted streams | `O(N+Q)` merge join | Sequential layout to maximize bandwidth |
| Index lookup already solved access | Lookup count is minimal | Primitive hash tables, compact nodes, cache locality |

### 14.1. Evidence to Gather

Before changing layout:

1. Profile or measure to show the candidate kernel is actually hot.
2. Verify operation counts are already reasonable for the problem.
3. Estimate working set and bytes accessed.
4. Check whether current layout suffers from pointer indirection, boxing, or cold-field reads.
5. State a measurable hypothesis: SoA will cut bytes/op or cache misses/op.
6. Compare **same algorithm + different layout**, not two different workloads.
7. Measure conversion, resets, GC, serialization, and maintenance cost too.

### 14.2. Low Complexity Still Has Significant Constant Factors

Even when both are `O(N)`, the gap between scanning:

~~~text
AoS: Particle object references -> object header + fields
SoA: contiguous float[] x, y, vx, vy
~~~

can be substantial for large working sets. Still, the JVM optimizer, escape analysis, object layout, CPU caches, and which fields the kernel touches determine real outcomes. There is no universal speedup number across projects.

### 14.3. Do Not Force Every Domain Object into SoA

An understandable, rarely touched structure off the hot path often belongs as a record/object, because custom packing code, migrations, serialization, and debugging can cost more than measured gains.

Choose layout by **workload and ownership**: clear business data contracts are the core of DOP; physical layout is an implementation decision.

## 15. Prioritization Criteria: Profile First, Fix the Bottleneck First

An evidence-based optimization plan starts by breaking total latency/CPU time into stages:

~~~text
Request / Batch
  |
  +-- decode / validate
  +-- data access / lookup / join
  +-- business calculations
  +-- sorting / grouping
  +-- serialization / write
  '-- other: GC, lock, I/O wait
~~~

A **hypothetical** breakdown for a 1,000 ms job:

| Stage | Hypothetical Time | Share |
|---|---:|---:|
| Nested lookup | 680 ms | 68% |
| Parse/validate | 90 ms | 9% |
| Score calculation | 70 ms | 7% |
| Serialize/write | 110 ms | 11% |
| Other | 50 ms | 5% |

If the team optimizes only the 70 ms score calculation with SoA/SIMD and doubles its speed, ideal total time drops by ~35 ms: from 1,000 to ~965 ms (~3.6% overall speedup). Meanwhile, the 680 ms nested lookup is the clear first target.

**Numbers in the table are illustrative**, not an actual profile. Shares shift once you change the algorithm, because remaining stages become proportionally larger.

### 15.1. Profilers Show "Where," Not Automatically "How to Fix"

A CPU profiler might show `sumByObjectScan` dominating CPU samples. From there, at least two hypotheses exist:

- Each comparison is slow due to object layout/cache.
- The program performs **far too many comparisons** by scanning the catalog per event.

The discriminating experiment:

1. Keep the scan algorithm; switch layout AoS → SoA.
2. Keep AoS domain data; switch to an index.
3. If needed, combine both after verifying each effect separately.

If profiling gives only **total time per function**, combine it with call counts and comparison counts on a test dataset. A hot function caused by millions of erroneous calls shouldn't be "fixed" merely with inlining or SIMD.

### 15.2. Wall-Clock Latency Can Be Masked by I/O, GC, or Locks

If threads block on a database, CPU profilers do not tell the whole latency story. For services, inspect tracing spans, DB query counters, GC logs/JFR, and queue/lock metrics. For pure kernels, inspect CPU profiles, allocations, and working sets.

**Never rely on a single aggregate number** like "CPU 95%" or "20% cache miss" to pick a solution automatically. High CPU can stem from excessive logical work, memory stalls, GC, or spin locks.

## 16. Bottleneck Migration After Every Improvement

Before optimization:

~~~text
Total 1000 ms
  - lookup      700 ms
  - other       300 ms
~~~

Suppose switching to an index drops lookup to 70 ms while adding a 30 ms index build:

~~~text
Total 400 ms
  - index build  30 ms
  - lookup       70 ms
  - other       300 ms
~~~

These numbers are **hypothetical**. The "other" bucket now accounts for 75% of total time. Optimizing the layout of the old scan no longer matters compared to optimizing the new dominant stage.

### 16.1. Big Gains in One Phase Do Not Scale Linearly

Once lookups get faster:

- CPU may proportionally spend more time waiting on I/O or locks.
- Batches may produce output faster than writers can flush.
- Index memory footprint may evict other data from cache.
- GC may rise if indexes are rebuilt per request.
- Multiple workers sharing a mutated index may hit contention.

Therefore, **re-profile after every major data-architecture change**. Never endlessly chase a hotspot that has already been eliminated.

### 16.2. Changing Algorithms Cuts Cache Misses in Two Ways

When indexed lookup reduces total runtime, a profiler often also reports **fewer total cache misses**. That does not automatically mean each lookup has better locality: it may simply mean the program **stopped scanning billions of entries**.

Separate:

- `cacheMissesPerOperation`: misses per request/batch.
- `cacheMissesPerLogicalAccess`: when logical accesses can be counted.
- `instructionsPerOperation` and lookup count.
- `bytesAllocatedPerOperation` and working-set footprint.

Do not cite "cache misses dropped" as sole proof that **memory layout** was the cause; it can be a secondary effect of fixing the algorithm.

## 17. Fair Benchmarking With JMH: Same Workload, Isolate the Variable

The `main` method in Section 8 illustrates correctness and basic timing. For serious JVM measurements, use **Java Microbenchmark Harness (JMH)** or an equivalent framework with multiple forks, warm-up, and deterministic datasets.

Goals:

- Identical `N, Q, seed` across all variants.
- Build data fixtures once in `Level.Trial`.
- Measure lookup-only and build+lookup **in separate benchmarks**.
- Return results to the harness to prevent dead-code elimination.
- Verify correctness against an oracle **before** trusting timings.

### 17.1. JMH Structure Example

The harness below references `AlgorithmBeforeLayoutDemo` from Section 8, so both classes belong in the same package (or adjust visibility/namespaces). Requires JMH dependencies/build tooling; does not run standalone with plain `javac`.

~~~java
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 4, time = 1)
@Measurement(iterations = 6, time = 1)
@Threads(1)
public class CourseLookupBench {

    @State(Scope.Thread)
    public static class Data {
        @Param({"100", "3000", "10000"})
        public int n;

        @Param({"1000", "20000"})
        public int q;

        @Param({"11", "42"})
        public long seed;

        AlgorithmBeforeLayoutDemo.Fixture fixture;
        AlgorithmBeforeLayoutDemo.Columns columns;
        Map<Integer, Integer> index;

        @Setup(Level.Trial)
        public void setup() {
            fixture = AlgorithmBeforeLayoutDemo.generate(
                n, q, seed
            );
            AlgorithmBeforeLayoutDemo.requireUniqueCourses(
                fixture.courses()
            );
            columns =
                AlgorithmBeforeLayoutDemo.convertToColumns(
                    fixture.courses()
                );
            index = AlgorithmBeforeLayoutDemo.buildIndex(
                fixture.courses()
            );

            long expected = fixture.expectedTotal();
            if (AlgorithmBeforeLayoutDemo.sumByObjectScan(
                    fixture.courses(), fixture.events()
                ) != expected ||
                AlgorithmBeforeLayoutDemo.sumByColumnScan(
                    columns, fixture.events()
                ) != expected ||
                AlgorithmBeforeLayoutDemo.sumByIndex(
                    index, fixture.events()
                ) != expected) {
                throw new IllegalStateException(
                    "Algorithms differ in result"
                );
            }
        }
    }

    @Benchmark
    public long scanObjects(Data d) {
        return AlgorithmBeforeLayoutDemo.sumByObjectScan(
            d.fixture.courses(), d.fixture.events()
        );
    }

    @Benchmark
    public long scanColumns(Data d) {
        return AlgorithmBeforeLayoutDemo.sumByColumnScan(
            d.columns, d.fixture.events()
        );
    }

    @Benchmark
    public long indexedLookup(Data d) {
        return AlgorithmBeforeLayoutDemo.sumByIndex(
            d.index, d.fixture.events()
        );
    }

    @Benchmark
    public long buildAndLookup(Data d) {
        Map<Integer, Integer> fresh =
            AlgorithmBeforeLayoutDemo.buildIndex(
                d.fixture.courses()
            );
        return AlgorithmBeforeLayoutDemo.sumByIndex(
            fresh, d.fixture.events()
        );
    }
}
~~~

Where:

| JMH Method | Inside Timed Region | Outside Timed Region |
|---|---|---|
| `scanObjects` | Scan `Course[]` per event | Fixture generation |
| `scanColumns` | Scan `ids[]` per event | AoS → SoA conversion |
| `indexedLookup` | Lookup `HashMap` per event | Building index |
| `buildAndLookup` | Build index then look up events | Fixture generation |

**Note:** `scanColumns` uses an already-prepared layout; to evaluate a real AoS-input pipeline, add a **convertToColumns + scan** method. Never use `scanColumns` as evidence that SoA takes AoS inputs for free.

### 17.2. Why Include Both `indexedLookup` and `buildAndLookup`?

In a service reusing a catalog for hours, **lookup-only** approximates per-request cost once the index is built. In a one-shot batch job that queries once and discards the catalog, **build+lookup** reflects true total cost.

Missing either one leads to flawed conclusions:

~~~text
Long-lived index reuse:
  build once -> thousands of batches

One-shot processing:
  build -> one batch -> discard
~~~

For frequently updated catalogs, there is also incremental maintenance/invalidation cost. Model it if that is the real hot path.

### 17.3. How to Read JMH Numbers

If output is `us/op`, one operation in this example processes **`Q` events**. `q=1000` and `q=20000` cannot be compared directly as equal work. You can also report:

\[
\mathrm{events/s} =
\frac{Q}{T_{\mathrm{op}}\text{ (seconds)}}.
\]

When an operation includes index building, report **both `N` and `Q`**. Never pull `ns/op` out of context and call it single-event cost.

### 17.4. Limitations of the JMH Example

- `@State(Scope.Thread)` gives each JMH worker its own fixture/working state. This suits independent processing, not concurrent shared mutable index updates.
- `HashMap` is read-only after setup; safe under JMH publication, yet untested against real-time index updates.
- When `N=10000, Q=20000`, scans can take long; adjust measurement windows sensibly per workload.
- Record JIT/GC flags, CPU/NUMA, seeds, and parameter combinations in reports.
- Return outputs to the harness; check correctness in setup and avoid assertions/console I/O inside timed methods.

### 17.5. Gathering Evidence Beyond Wall-Clock Time

On the JVM, consider:

- JFR/GC logs for allocations, pauses, thread states, and JIT compilation.
- Sampling CPU profilers to locate where time is truly spent.
- Hardware counters via appropriate tools to evaluate instructions/cache/branches.
- Heap profiles or `-prof gc` in JMH (where supported) to observe allocations.
- End-to-end load tests for p95/p99 latency, throughput, and DB round trips.

**Do not enable full instrumentation on one run and treat its timings as uninstrumented baselines.** Instrumentation adds overhead; keep separate baselines and tie traces to exact processes/forks.

## 18. Break-Even Threshold: Good Algorithms Also Depend on Scale and Reuse

An index built from a catalog pays an initialization cost. Given measurements **from the same workload** that are semantically comparable:

\[
T_{\mathrm{scan}}(Q) = Qc_s,\quad
T_{\mathrm{index}}(Q) = B + Qc_i,
\]

where:

- `c_s`: average scan cost per query for a fixed catalog size `N`.
- `c_i`: average lookup cost once the index exists.
- `B`: one-time cost to build the index for the current catalog.

If `c_s > c_i`, the approximate break-even query count is:

\[
Q^* = \frac{B}{c_s-c_i}.
\]

### 18.1. Hypothetical Example With Clear Units

Suppose a future real experiment yields these **illustrative values** (not measured in this lesson):

~~~text
Build index:      B   = 2.0 ms
Scan one query:   c_s = 15.0 µs
Index one query:  c_i = 0.4 µs
~~~

Then:

\[
Q^* \approx \frac{2000\ \mu s}{15.0-0.4\ \mu s}
       \approx 137\text{ queries}.
\]

With fewer queries and one-time index use, linear scanning can win on total time under the hypothetical model. With tens of thousands of queries, indexing likely wins. **This is not a fixed threshold**: `c_s` depends on `N` and key distribution, while `c_i`/`B` depend on hashing, JVM, cache, and GC.

### 18.2. Factor in Reuse Count and Updates

Over `R` batches of `Q` queries each with an unchanging catalog:

\[
T_{\mathrm{index},R} \approx B + RQ c_i,
\]
\[
T_{\mathrm{scan},R} \approx RQ c_s.
\]

If the catalog updates after each batch, add maintenance costs:

\[
T_{\mathrm{index},R} \approx B + RQ c_i
                          + \sum_{j=1}^{R} M_j,
\]

where `M_j` is the cost of updates, invalidation, or snapshot publication. An index with concurrent readers and writers also needs a consistency protocol; never assume `M_j=0`.

### 18.3. Memory Budget Is Also a Threshold

Suppose an index adds 400 MB of peak heap inside a RAM-constrained container. Even with fast lookups, the system may suffer frequent GC, paging, or OOMs. A compact `O(log N)` sorted-array option might **perform better end-to-end**.

Therefore, decisions must balance:

~~~text
Total latency / throughput
  + index build + updates
  + memory footprint / GC
  + data consistency / implementation complexity
  + workload size and reuse count
~~~

There is no "best" data structure without stating the workload and resource constraints.

## 19. Verifying Correctness When Changing Algorithms and Layouts

When optimizing to cut work, the biggest risk is **skipping a business edge case**. "Same time complexity" or "same output hash" does not prove equivalence.

### 19.1. Invariants in the Course Example

Define a concrete contract:

1. Each `courseId` has at most one catalog record; duplicates are errors.
2. `points` is a positive integer within the published range.
3. `Event.quantity` is a positive integer within a predefined limit.
4. Every event `courseId` must exist; otherwise return a clear error.
5. Every valid event is processed **exactly once**, even when multiple events share a key.
6. Cumulative score must not overflow the output type per policy (e.g., use `long`).
7. If output is a list in event order, never reorder without restoring output order.
8. Catalog and index used must belong to the same snapshot/version.

Invariants 4 and 5 explain why you cannot replace `get(id)` with `getOrDefault(id,0)` or call `distinct()` on duplicate-key events: both can silently corrupt results.

### 19.2. Required Test Matrix

| Input | Expected Outcome | Common Bug When Optimizing |
|---|---|---|
| Single-course catalog, one event | Exact `points×quantity` | Off-by-one index offset |
| One course, multiple events | Sum every event | Unintended event deduplication |
| Missing key | Reject/route per policy | Default to 0 and drop event |
| Duplicate catalog ID | Reject | Scan takes first, map takes last |
| Empty events | Total 0 | Crash from assuming non-empty |
| Large catalog, sparse IDs | Correct result, no OOM | Oversized direct-address array |
| First and last catalog keys | Identical handling | Off-by-one, SIMD tail loop bug |
| Totals exceeding `int` | `long`/BigInt per contract | Silent overflow |
| Catalog updated during query | Consistent snapshot | Stale index / mixed reads |
| Case-different string IDs | Preserve identity per schema | Normalization merges distinct keys |

### 19.3. Independent Reference Implementation

In real projects, keep a simple—even slow—reference implementation to validate small datasets:

~~~text
Small fixture verifiable by hand:

Catalog:
  (course 10, points 2)
  (course 20, points 5)

Events:
  (course 20, quantity 3) => 15
  (course 10, quantity 2) => 4
  (course 20, quantity 1) => 5

Expected total = 24
~~~

Then verify AoS scan, SoA scan, HashMap, and sorted merge all yield 24. With repeated keys across events, never count them only once.

### 19.4. Property and Metamorphic Tests

Properties to assert:

- **Catalog permutation:** with unique IDs, permuting catalog order does not change total score.
- **Event splitting:** without integer overflow, processing two split batches and adding their results equals processing the combined batch.
- **Duplicate events:** appending another identical valid event increases the total by `points×quantity`, not `0`.
- **SoA conversion:** converting AoS → SoA preserves every `(id,points)` pair.
- **Index rebuild:** from the same immutable catalog, rebuilding the index produces identical lookup results.
- **Versioned snapshots:** catalog updates and index rebuilds publish synchronously without mixing versions.

Properties hold only where the contract permits. For instance, float sums can differ at the bit level when reordered, and non-idempotent side-effecting event processing cannot be arbitrarily split/merged.

### 19.5. Legacy or Unvalidated Inputs

Before loading IDs/points from JSON, DB, or message queues into primitive arrays, check:

- Numeric type, safe integers, valid ranges.
- Missing/null handling and contracted defaults.
- Duplicate IDs and referential integrity.
- Schema versions and units.
- Fit inside `Int32Array`/`int[]` without truncation or overflow.

A typed array can **make bad data look valid** after truncating an erroneous value. That lets layout optimization mask upstream bugs—especially dangerous when benchmark outputs look "valid" on simple fixtures.

## 20. Refactor in Order: Do Not Change Three Things at Once

A safe workflow:

~~~text
Correct, measured baseline
        |
   1. Locate bottleneck
        |
   2. Cut redundant work
      - index, grouping, query plan
      - eliminate N+1 and recomputation
        |
   3. Verify correctness + re-profile
        |
   4. If memory/GC still hot:
      - SoA, compact columns
      - chunks, SIMD, buffer reuse
        |
   5. Re-verify end-to-end and maintenance cost
~~~

### Step 1 — Turn the Question into a Hypothesis

For example: "In a 20,000-event batch, over 50% of CPU sits in scanning 3,000 catalog entries for `courseId`. We can drop comparisons from `O(NQ)` to one build + `Q` indexed lookups."

This statement states data sizes and a testable hypothesis. "Use SoA to go faster" identifies no bottleneck.

### Step 2 — Build Fixtures and Oracles

Record seed, `N`, `Q`, hit ratio, duplicate policy, expected values, and code version. Test both small and large inputs, plus missing/duplicate negative cases.

### Step 3 — Measure Baseline in Detail

Separate parse/build/lookup/compute/write. Measure wall-clock, CPU samples, allocations, GC, and DB round trips as applicable. If inputs span multiple schema versions, normalize all through identical logic before benchmarking kernels.

### Step 4 — Change **One** Factor

Keep AoS and switch scan to index. Do not simultaneously redesign the whole domain schema, convert to SoA, upgrade the JDK, and increase thread count. If a broader redesign is unavoidable, isolate and record each configuration so you know what helped.

### Step 5 — Check Correctness and Consistency

Test duplicates/missing, boundaries, `long` totals, snapshot versions, ordering, and aliasing. For databases, verify transactions/conditional updates and query semantics.

### Step 6 — Re-Profile After the Change

If lookups are no longer hot, examine GC, memory bandwidth, serialization, or I/O. Only if layout still dominates should you open a second experiment varying physical layout alone.

### Step 7 — Measure End-to-End and Decide

Include index build, conversion, reset, allocation, GC, and write costs in the comparison. Conclusions apply only to the tested workload, environment, and reuse count.

## 21. Case Study: Misplaced Optimization in a Learning Reporting System

Suppose a team builds score reporting for one million learner events. Data representation:

~~~typescript
type LearningEvent = Readonly<{
  learnerId: string;
  courseId: string;
  quantity: number;
}>;

type CourseRule = Readonly<{
  id: string;
  pointsPerUnit: number;
}>;
~~~

For each event, code runs `rules.find(r => r.id === event.courseId)` to get the rule, computes `quantity × pointsPerUnit`, and adds it to the learner's total. The catalog holds tens of thousands of course rules.

### 21.1. Initial Implementation

~~~typescript
function reportSlow(
  rules: readonly CourseRule[],
  events: readonly LearningEvent[]
): Map<string, number> {
  const total = new Map<string, number>();
  for (const e of events) {
    const rule = rules.find(r => r.id === e.courseId);
    if (rule === undefined) {
      throw new Error("UNKNOWN_COURSE");
    }
    total.set(
      e.learnerId,
      (total.get(e.learnerId) ?? 0) +
        e.quantity * rule.pointsPerUnit
    );
  }
  return total;
}
~~~

With `R` rules and `E` events, lookups cost `O(RE)`. The learner-score updates use a `Map`, yet **catalog lookup still scans linearly**.

### 21.2. First Mistake: "Converting Rules to SoA Is Enough"

The team converts:

~~~text
rules:
  [{id, pointsPerUnit}, ...]

to:
  ruleIds[]
  pointsPerUnit[]
~~~

and writes `for (i=0; i<ruleIds.length; i++)` for **every event**. Object dereferences drop and CPU caching may improve, yet **complexity stays `O(RE)`**. As scale grows, the core problem remains untouched.

### 21.3. Algorithmic Fix

~~~typescript
function buildCourseRules(
  rules: readonly CourseRule[]
): ReadonlyMap<string, number> {
  const index = new Map<string, number>();
  for (const rule of rules) {
    if (index.has(rule.id)) {
      throw new Error("DUPLICATE_COURSE");
    }
    index.set(rule.id, rule.pointsPerUnit);
  }
  // Index ownership must stay with the reader pipeline for the snapshot.
  return index;
}

function reportIndexed(
  ruleIndex: ReadonlyMap<string, number>,
  events: readonly LearningEvent[]
): Map<string, number> {
  const total = new Map<string, number>();
  for (const e of events) {
    const points = ruleIndex.get(e.courseId);
    if (points === undefined) {
      throw new Error("UNKNOWN_COURSE");
    }
    total.set(
      e.learnerId,
      (total.get(e.learnerId) ?? 0) +
        e.quantity * points
    );
  }
  return total;
}
~~~

With good hashing, expected cost is `O(R)` build + `O(E)` processing. `Map` still has memory overhead; across many batches, factor in **index reuse** and refresh policies when rules change.

This demonstrates **separating processing from representation**:

- `CourseRule[]` and `LearningEvent[]` are logical data contracts.
- `buildCourseRules` constructs **derived data**.
- `reportIndexed` is a batch data transformation without direct DB calls.
- Repository/stream layers manage versions/snapshots and side effects.

### 21.4. Second Risk: Stale Map or Invalid Data

Suppose course points change while the old index stays cached forever. Reports run fast, yet produce wrong numbers.

A reliable design requires:

~~~text
catalogSnapshotV10
    |
    +-- rules v10
    +-- index v10

apply events against catalogSnapshotV10
~~~

Never pair rules v11 with index v10. If rules can change during a batch, enforce consistent snapshots or transaction/version gates.

**Note:** TypeScript `ReadonlyMap` only blocks mutation methods at the type level in type-checked code. It does not "freeze" the backing `Map` at runtime; anyone holding the mutable `Map` reference can still alter it. Ownership/atomic snapshot handoffs must be enforced in practice.

### 21.5. Decision Table Needed

| Scenario | Metric | Question |
|---|---|---|
| AoS scan | Time/event and total | How many scans did the baseline do? |
| SoA scan | Time/event and conversion cost | How much constant factor did layout cut? |
| Index build | Time, allocated bytes, peak memory | Does build pay off across batches? |
| Indexed processing | Time/event, misses, correctness | How much work was eliminated? |
| Index + processing | End-to-end time | Is a one-shot workload actually better? |
| Cache refresh | Consistency, latency, allocation | What is the cost when rules change? |
| Mixed real traffic | p95 latency, throughput, GC | Do gains hold inside the service? |

### 21.6. When Should Indexes Move to Primitive Representations?

Once `reportIndexed` resolves the repeated-scan bottleneck, profiling may reveal string hashing/map lookups are still expensive. At that point you can:

- Map external IDs to dense integer IDs at the boundary.
- Use primitive indexes or dictionary encoding with explicit contracts.
- Group events by course key if performing multiple calculations per group.
- Move amounts/flags to arrays for remaining aggregations.
- Re-measure dictionary build, lookup, and snapshot memory.

**This is the proper phase for layout optimization—after redundant work is gone.**

## 22. Common Pitfalls Matrix

| Mindset / Implementation Pitfall | Why It Is Wrong | Remediation |
|---|---|---|
| "App is slow because of objects" without profiling | Could be `O(NQ)` or DB waits | Measure stages, hotspots, call counts |
| AoS → SoA while keeping nested scans | Cuts constant factor, not scan count | Consider indexing, joins, grouping |
| Putting `@Benchmark` around differing business paths | Compares unequal workloads | Write operation contracts and oracles |
| Timing lookup without index build | Overstates one-shot workloads | Measure lookup-only and build+lookup |
| Using `HashMap` for all sizes | Overhead can exceed small-`N` scans | Test scan, binary search, direct arrays |
| Ignoring hit/miss distribution | Best-case scan differs from worst-case | Generate fixtures matching production ratios |
| Reading Big-O as concrete speedup | Big-O is not wall time | Benchmark multiple sizes and seeds |
| Changing JDK, layout, and algorithm at once | Cannot tell what caused the change | Vary one factor or use factorial design |
| Benchmarking with wrong outputs | Optimization may be skipping work | Golden fixtures, property tests |
| Counting cache misses, ignoring logical accesses | Confuses symptom with cause | Check instructions/lookup counts |
| Testing without duplicates when production has them | Hides index semantic bugs | Test duplicates and policies |
| Using `map.getOrDefault(id,0)` | Turns missing into score 0 | Reject/represent unknown explicitly |
| Using `put` on duplicate catalog IDs | Silent last-wins overwrite | Validate uniqueness |
| Sorting SoA IDs separately from values | Breaks column row pairing | Reorder all rows/columns together |
| Sorting events without preserving order contract | Output order can shift | Keep row indices or restore order |
| Mixing mismatched catalog/index versions | Fast but wrong answers | Versioned immutable snapshots |
| Rebuilding hash index on every query | High setup overhead | Reuse across appropriate lifetimes |
| Unbounded cache without invalidation | Stale data, memory leaks | Bounded caches/versioning |
| Replacing `O(N²)` CPU with N+1 DB calls | Slow due to network/DB | Batch queries, joins/indexes |
| Ignoring `HashMap` GC, boxing, and heap | Higher RAM/p99 latency | Measure allocation/peak memory |
| `int` overflow on large event sums | Silent bug missed by small tests | `long`/decimal and boundary tests |
| Grouping floats alters addition order | Bit-level differences | Domain-defined numerical policy |
| Adopting SoA everywhere including cold paths | Higher maintenance complexity | Optimize hot paths with evidence |
| Extrapolating microbenchmark wins to whole system | Omits parse, conversion, I/O, GC | End-to-end tests on real workloads |
| Not re-profiling after fixing lookups | Bottleneck shifted elsewhere | Re-measure pipeline and reprioritize |
| Adding threads breaks ownership/ordering | Races, false sharing, semantic drift | Partitioning, sync, correctness checks |
| "SIMD automatically scales by lane width" | Memory bandwidth, tails, dependencies | Verify vectorization and measurements |

### 22.1. Review Question for Layout-Optimization PRs

When reviewing an "optimize layout" pull request, ask:

> Can we reduce **how many elements or how many times we inspect them** before reducing the per-element inspection cost?

If yes, ask for at least one algorithmic/query-plan alternative to compare. If no, do not dismiss layout optimization: proceed to measuring cache/GC/vectorization.

## 23. Optimization Decision Tree

~~~text
Program is slow
      |
      v
Outputs and workload verified correct?
      | no
      +---> Fix correctness / fixtures first
      |
      | yes
      v
Time dominated by I/O / DB / network / locks?
      | yes
      +---> Query plans, batching, cut round trips,
      |     synchronization and ownership
      |
      | no or handled
      v
Repeated recomputation loops or nested scans?
      | yes
      +---> Indexes, grouping, merges, memoization,
      |     better algorithms
      |
      | no or handled
      v
Kernel near minimum operation count?
      | not yet
      +---> Look for pruning, early exit, sparse algorithms
      |
      | near minimum
      v
Profiler points to memory / GC / cache / SIMD bottleneck?
      | yes
      +---> SoA, primitive arrays, chunking, SIMD,
      |     buffer reuse; measure same workload
      |
      | unclear
      +---> Gather more evidence; avoid blind optimization
~~~

This tree is a **suggested workflow**, not an infallible diagnostic machine. A pipeline can be simultaneously constrained by algorithmic work and memory bandwidth; sometimes the best fix combines **cutting access count** with **contiguous access layout**.

## 24. Hands-On Exercises

### Exercise A — Count Work Before Changing Layout

A service has 20,000 course rules and 200,000 events, each looking up a key by linear scan. Assume most lookups hit at uniformly distributed positions. Estimate the number of comparisons and explain why converting rules into `int[] ids` does not change complexity class.

**Passing criteria:** estimates roughly `200,000 × 10,000 = 2 billion` comparisons; understands real counts depend on distribution and early exits; describes an indexing option.

### Exercise B — Compile and Verify the Java 17 Example

Use `AlgorithmBeforeLayoutDemo.java` from Section 8. Run all three variants on the same fixture and confirm `PASS`. Vary `N` across 100, 3,000, and 10,000 while keeping `Q` fixed; record timings **without drawing conclusions from a single run**.

**Passing criteria:** all variants compute identical expected totals, events are not regenerated per variant, index build time and lookup time are tracked separately.

### Exercise C — Index Break-Even

Assume `B=3 ms`, `c_s=25 µs/query`, and `c_i=1 µs/query`. Compute threshold `Q*` and pick a preliminary approach for batches of 10, 100, and 1,000 queries when the index is not reused.

**Passing criteria:** converts units consistently, computes `Q*=3000/(25−1)=125` queries; recognizes the threshold reflects **hypothetical numbers**, requiring real-machine measurement and memory accounting.

### Exercise D — Amdahl Prohibits Overstating Speedups

A step takes 15% of total runtime and is sped up 5× using SoA. Compute the overall pipeline speedup via Amdahl's Law and percent time saved. Then analyze the case where that step was actually being called redundantly many times.

**Passing criteria:** `S≈1/(0.85+0.15/5)=1/0.88≈1.136`×; ideal total time reduction ~12%; proposes re-measuring after algorithmic change reduces call count.

### Exercise E — N+1 Database Queries

An endpoint returns 1,000 learners and runs one separate query per learner for their enrolled courses. Explain why converting responses to columnar data does not fix the main problem. Propose a batch query or join, accounting for multiple courses per learner and pagination.

**Passing criteria:** distinguishes round trips from Java decoding cost, preserves cardinality/ordering, checks query plans and parameter limits.

### Exercise F — Sort Two Columns Together

Given:

~~~text
ids    = [30, 10, 20]
points = [ 3,  1,  2]
~~~

Sort by ID without breaking value pairing. Then write a binary search lookup for ID 20. Describe tests needed for duplicate IDs or nonexistent IDs.

**Passing criteria:** `ids=[10,20,30]` and `points=[1,2,3]`; does not sort arrays independently; handles missing/duplicates per contract.

### Exercise G — Same Semantics or Not?

A catalog has two rows with `courseId=42` having `points` 5 and 10. Baseline scan returns the first row; `HashMap.put` returns the last. Both process 10,000 events yet produce different totals.

**Requirement:** explain why, choose a meaningful policy for duplicates, and write a negative test.

**Passing criteria:** does not force equivalence via arbitrary first/last rules; validates uniqueness or explicitly models multi-valued business rules.

### Exercise H — From Edge List to CSR

Given:

~~~text
V = 4
Edges = (0,1), (0,2), (1,2), (3,0), (3,1)
~~~

Construct `offsets[]` and `targets[]`, then retrieve neighbors of vertex 3. Compare complexity when querying neighbors of all vertices via edge-list scan vs. CSR.

**Passing criteria:** a valid CSR has `offsets=[0,2,3,3,5]`, `targets=[1,2,2,0,1]`; sees total edge scans for full neighborhood enumeration drop from roughly `O(VE)` to `O(V+E)`, assuming normalized IDs.

### Exercise I — JMH Comparing Algorithm and Layout

Write four benchmarks following Section 17: object scan, column scan, indexed lookup, build-and-lookup. Run across multiple forks/seeds/sizes. Record `N`, `Q`, `op` unit, JDK, GC, heap, and conversion cost.

**Passing criteria:** clearly separates index build overhead; does not use lookup-only numbers to judge one-shot pipelines; includes correctness and variance.

### Exercise J — After Removing Scans, What Bottleneck Remains?

Assume an initial 1,000 ms job spent 700 ms on lookup and 300 ms on other work. After indexing, build=30 ms and lookup=70 ms. Compute new total, speedup, and propose metrics to locate the next bottleneck.

**Passing criteria:** new total 400 ms, 2.5× speedup in the example; stops trying to optimize the vanished scan loop and re-profiles GC, serialization, I/O, and scoring.

### Exercise K — Recognizing When SoA Really Is the Next Step

A kernel updates coordinates for 10 million particles, each needing only `x, y, vx, vy`. Single-pass complexity is `O(N)` with no redundant recomputation. Propose AoS and SoA layouts, cache/GC measurements, SIMD handling, and result tests.

**Passing criteria:** recognizes elements cannot be skipped when all particles update; tests SoA by workload, measures conversion/reset/heap, checks float error tolerances and tail paths.

### Exercise L — Versioned Indexes and Multiple Workers

Catalog v12 has index v12 built. While worker A reads 100,000 events, worker B updates rules and publishes v13. Design a mechanism ensuring A never mixes rules v12 with index v13. Describe when copy-on-write, snapshot ownership, or transactions are needed.

**Passing criteria:** each batch uses one consistent snapshot; never mutates an index while readers access it; tests concurrency and the memory budget of holding two versions.

## 25. Self-Assessment Checklist

- [ ] Distinguish logical operation count from per-operation execution cost.
- [ ] Do not assume every DOP performance problem stems from memory layout.
- [ ] Calculate/estimate `N, Q` and access counts when spotting nested loops.
- [ ] Know under what conditions `O(NQ)` differs from `O(N+Q)`.
- [ ] Understand Big-O does not directly imply milliseconds or speedup.
- [ ] Account for hit/miss rates, key skew, early exits, and input sizes.
- [ ] Do not switch AoS → SoA while leaving repeated scans intact.
- [ ] Understand Amdahl's Law limits gains from optimizing a small pipeline fraction.
- [ ] Understand Roofline models compute/memory balance without replacing CPU profiles.
- [ ] Use profiling, tracing, query counts, and allocations to pinpoint the real bottleneck.
- [ ] Separate "same algorithm, different layout" from "different algorithm."
- [ ] Know when building a hash index pays off and when overhead is too high.
- [ ] Record build cost, lookup cost, update/invalidation, and reuse count.
- [ ] Never treat hash lookup as absolute `O(1)` in all cases.
- [ ] Consider sorted arrays, binary search, merge joins, or direct addressing.
- [ ] Never sort one SoA column independently and break column pairing.
- [ ] Factor in memory footprint, GC, and boxing of index structures.
- [ ] Recognize N+1 database queries as a round-trip / query-plan issue.
- [ ] Never change cardinality, order, or null/missing semantics when batching/joining.
- [ ] Group/aggregate results by key to avoid repeated filtering/scans.
- [ ] Understand floating-point grouping can change rounding order.
- [ ] Know graph example: edge-list scan vs. adjacency/CSR.
- [ ] Never let duplicate IDs silently flip from first-wins to last-wins.
- [ ] Specify unknown-key behavior clearly and test negative cases.
- [ ] Never pair stale caches/indexes with newer catalog snapshots.
- [ ] Verify independent oracles and invariants before comparing speeds.
- [ ] Test `int`/`long` limits, sparse IDs, empty inputs, duplicates, and missing keys.
- [ ] Never compare kernel-only of B against end-to-end of A.
- [ ] Record JDK/JVM, seeds, `N/Q`, warm-up, forks, threads, and GC.
- [ ] Recognize benchmarks are affected by JIT, cache, NUMA, and background load.
- [ ] Measure multiple sizes and seeds rather than one favorable dataset.
- [ ] Re-profile after each algorithmic change because bottlenecks migrate.
- [ ] Adopt SoA/chunks/SIMD only when hot kernels and data genuinely fit.
- [ ] Put conversion, reset, serialization, I/O, and peak memory back into end-to-end checks.
- [ ] Accept keeping objects/records in cold code when no measured gain exists.
- [ ] Justify decisions with data rather than architectural slogans.

## Conclusion

**Optimizing memory layout when the algorithm is still the bottleneck** is a common pitfall in data-oriented programming: we make the CPU read each element faster while still forcing it to read **far too many elements, far too many times**. AoS → SoA, chunking, batching, or SIMD can lower per-operation cost, yet cannot turn an `O(NQ)` scan loop into a direct lookup with far less logical work.

The solution is not ignoring memory layout, but **ordering your reasoning properly**: describe the workload and invariants, measure to find the bottleneck, change the algorithm or query to eliminate redundant work, verify results, and re-profile. Once the remaining work is near the minimum needed and profilers show memory/cache/GC as the real limit, optimize layout with objective measurements. In the spirit of DOP, top performance comes from **explicit data contracts, fitting access structures, consistent ownership, and fair measurement**—not from forcing columnar arrays onto every problem.
