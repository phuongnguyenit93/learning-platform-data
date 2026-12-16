# Benchmarking With Too-Small Data, Insufficient Warm-Up, or Wrong Access Patterns

A developer wants to prove **Structure of Arrays (SoA)** is faster than **Array of Structures (AoS)**, so they create 100 elements, loop a scan 100,000 times, and time it with `System.nanoTime()`. On a laptop, the result says: "AoS is 12% faster than SoA." After scaling to 2 million elements, the result flips. Once deployed into a real service—where most requests randomly read a handful of entities by ID—both approaches perform nearly identically.

Another time, a benchmark runs an operation immediately after JVM startup. Measured time includes class loading, data initialization, and JIT compilation, yet the result is used to claim **steady-state** throughput of a server running for hours. Another measurement uses sequential scans when production performs random ID lookups and multi-table joins.

All three mistakes share one root cause: **the benchmark measured a different workload from the one the conclusion claims to cover**.

This lesson, **"Benchmarking With Too-Small Data, Insufficient Warm-Up, or Wrong Access Patterns,"** belongs to the **Common Pitfalls** chapter of **DATA_ORIENTED_PROGRAMMING**. That module explores explicit-contract data representations, curbing mutable state, separating algorithms from data models, and evaluating memory, locality, ECS, batching, and SIMD. The focus here is not declaring any single layout an automatic winner, but **designing measurements honest enough to pick the right solution**.

Throughout the lesson, we use entities carrying `id`, `hotValue`, and several cold fields. Both AoS and SoA hold **identical logical data**. We then systematically vary:

- Dataset sizes: **small, medium, and large**.
- Execution state: **cold/warm** or **startup/steady-state**.
- Access patterns: **sequential, strided, random permutation**.
- Measurement boundaries: **kernel-only** vs. **full pipeline**.

A standalone Java 17 program generates seeded deterministic data, verifies outputs, pairs variants, and logs raw samples. We also examine JMH usage, noise interpretation, and counterexamples across SoA, ECS, SIMD, queries, and batch processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Spot **the three core traps**: datasets too small, improper warm-up for the target goal, and mismatched access patterns.
2. Specify workloads by **size distribution, data shape, access pattern, read/write mix, concurrency, and data freshness**.
3. Explain why a cache-resident working set hides costs that surface once real loads spill out of cache.
4. Distinguish **dataset size**, **working-set size**, **footprint**, **bytes touched**, **reuse distance**, and **data skew**.
5. Distinguish **cold-start**, **first-use**, **warm steady-state**, and **long-running load** benchmarks.
6. Recognize impacts of JIT, class loading, GC, allocations, page faults, OS page caches, and CPU frequency scaling.
7. Design sequential, strided, shuffled, pointer-chasing, sparse, mixed read/write, and skewed hot-key test cases.
8. Avoid dead-code elimination, constant folding, accidentally timing setup, or omitting setup that production actually pays.
9. Compare AoS and SoA **on identical inputs and transformations**, gating speedups behind correctness checks.
10. Build a finite-resource experiment matrix of size × access pattern × warm-up.
11. Write/run Java 17 code emitting raw paired samples and explain the limitations of a manual harness.
12. Understand essential JMH annotations, forks, warm-up, parameters, and state scopes.
13. Read noisy results and recognize **scale-dependent reversals** without fabricating fixed speedups.
14. Connect benchmark pitfalls to SoA/ECS, SIMD, batch sizing, caches, DB queries, and P95/P99 latency.
15. Write conclusions with **explicit applicability bounds** instead of claiming one structure is universally faster.

## 2. Three Pitfalls, Three Mechanisms, and Three Checks

| Experiment Design Pitfall | How It Misleads | How to Check |
| --- | --- | --- |
| Dataset too small | Fits in cache, avoids GC/DRAM pressure, setup dominates | Run multiple scales crossing working-set regimes |
| Missing/wrong warm-up | Mixes JIT startup, class loading, first-touch with steady state | Measure cold paths separately; use proper warm-up and multiple JVM forks |
| Wrong access pattern | Sequential scans while production does random ID reads, or vice versa | Capture/define access distributions; test multiple representative patterns |

**All three traps can strike simultaneously.** For example: benchmarking 100 rows right after startup with a linear loop when the real system joins 10 million rows randomly. No single number can untangle those confounded causes.

### 2.1. From Absolute Claims to Conditional Conclusions

Never write:

> "SoA is always faster than AoS."

Write:

> "On JDK and machine X, for large `N` and a kernel reading one column linearly, SoA differed from baseline by the recorded figures. This effect has not been verified for random access, cold startup, or pipelines paying conversion costs."

The second statement specifies **what was tested** and **where extrapolation stops**.

### 2.2. Hypothetical Numbers Are Never Real Benchmarks

All example timings in this lesson are explicitly marked **illustrative/hypothetical**. The Java program prints measurements from whichever machine you run it on; we claim no measured speeds on specific CPUs here.

## 3. A Workload Is Both Dataset *and* Access Behavior

An insufficient description:

```text
1 million entities.
```

A useful description:

```text
N entities:                1,000,000
Hot fields/entity:         2 of 10
Access:                    75% sequential scans,
                           20% random by ID,
                            5% updates
Hot-key skew:              top 1% IDs receive 40% of queries
Batch size:                128
Worker count:              4
Data refresh:              every 5 seconds
Request mix:               dashboard + compute
Output:                    identical result by entity ID
```

These percentages are illustrative. In practice they come from logs/traces or design specs—never invented numbers labeled "production-representative."

### 3.1. Dimensions to Record

| Dimension | Question to Answer |
|---|---|
| Cardinality | How many entities and edges exist? |
| Record width | What fields does an entity have; are sizes variable? |
| Working set | How many bytes are touched within the time window? |
| Access pattern | Sequential, random, strided, sparse, joins, graph walks? |
| Field projection | Reading 1 column or the whole record? |
| Read/write ratio | How many reads vs. updates? |
| Temporal locality | Is the same ID read again shortly? |
| Spatial locality | Do accessed addresses sit near each other? |
| Key skew | Do a few hot IDs take most traffic? |
| Concurrency | How many workers contend on caches/memory/locks? |
| Data lifetime | Fresh per request, per batch, or long-lived? |
| Cold/warm ratio | Do real users hit startup or steady state? |
| Validation/serialization | Must contracts check, encode, or join? |

Without these dimensions, a benchmark can measure with high precision a computation **irrelevant to the design decision**.

## 4. Trap 1: Dataset Too Small

Consider two variants reading `hotValue`:

```text
AoS:
  Row[] references -> Row objects -> hotValue

SoA:
  int[] hotValues
```

At `N=64`, both can sit comfortably inside fast caches after a few scans. Memory-hierarchy latency at large scale **never shows up**.

At `N=1,000,000`, object headers, references, alignment, and unused cold fields can inflate AoS memory usage; still, the exact gap depends on the JVM, compressed oops, object layout, GC, and actual work performed.

### 4.1. Cache Hierarchy Explains Tendencies, Not Blind Predictions

Modern CPUs have layered caches and DRAM whose exact sizes and latencies vary across hardware. When a benchmark working set fits in L1/L2/LLC, DRAM access costs never appear as they do in production.

Never assume:

```text
N=1000 => definitely L1
N=1000000 => definitely DRAM
```

because record sizes differ, data shares caches with code/OS/workers, and access patterns alter miss rates.

### 4.2. Dataset Size Differs From Working-Set Size

A 10 GiB dataset can have a working set of a few MiB if 99% of queries hit the same hot IDs. Conversely, a 50 MiB dataset can suffer heavy cache misses under random access, poor locality, and multi-thread contention.

**Working set** refers to the addresses/pages/cache lines actively touched within a given time window—not total dataset bytes.

### 4.3. Tiny Tests Often Measure *Overhead* Instead of the Algorithm

A 100 ns kernel wrapped inside:

- Function calls and clock overhead.
- Allocating a new `Random` each call.
- Allocating an `ArrayList` each call.
- Rebuilding an index from source each call.
- Touching a logger.
- Creating a thread pool per operation.

If you mean to study **the kernel on pre-built data**, setup overhead drowns out the signal. Conversely, if production *does* pay that setup on every request, stripping setup from an end-to-end benchmark is the opposite mistake.

### 4.4. Small Inputs Hide Algorithmic Complexity

Consider:

```text
Algorithm A: O(N), large constant factor
Algorithm B: O(N log N), small constant factor
```

At small `N`, B can win; as `N` grows, A can take over. Similarly, hash joins and nested-loop joins cross over depending on cardinality and selectivity.

Never draw asymptotic conclusions from a single `N`, nor deduce complexity from a single timing ratio when JIT, GC, and cache effects are mixed in.

## 5. Footprint Modeling: Estimate, Do Not Assume

For an SoA with five `int` columns:

```text
ids[] 4 bytes/entity
hot[] 4 bytes/entity
a[]   4 bytes/entity
b[]   4 bytes/entity
c[]   4 bytes/entity
```

**Array payload** size alone is roughly:

\[
S_{\text{SoA payload}} = 5 \times 4 \times N = 20N\text{ bytes}
\]

That covers payload only—excluding array headers, alignment, and indexes.

For Java AoS:

```java
record Row(int id, int hot, int a, int b, int c) {}
Row[] rows;
```

Each record object and reference-array element adds object headers, alignment padding, and pointer sizes depending on JVM configuration. Never use a fixed formula like "AoS = `24N` bytes" across all JDKs and CPUs.

### 5.1. Measure the Footprint Actually Scanned

If a kernel reads only `hot`, **useful logical data** is roughly \(4N\) bytes. Yet CPUs fetch whole cache lines, and AoS loads object pointers and headers; actual cache/bus bytes depend on layout and access order.

When a kernel reads **all five fields** of every entity, loaded cache lines are utilized more fully, shrinking or reversing SoA's advantage.

### 5.2. Test Scales Crossing Regimes

A starting matrix:

```text
N = 256
N = 16,384
N = 262,144
N = 1,048,576
```

These values are suggestions to **span multiple working-set regimes**, not fixed L1/L2/LLC thresholds for all hardware. Before running, estimate representation footprint and verify RAM/JVM heap bounds.

Bigger is not always better either: if production averages 200 rows, benchmarking 10 million rows **also tests the wrong workload**.

## 6. Trap 2: Insufficient JVM Warm-Up

Early execution in Java can include:

- Loading and linking classes.
- Static initialization.
- Interpretation and tiered JIT compilation.
- Collecting hot-method profiles.
- Initial allocations and GC setup.
- First-touch page faults and TLB/cache fills.
- CPU frequency/power ramp-up.
- Populating OS file-system page caches if I/O occurs.

A first-run measurement:

```java
long start = System.nanoTime();
process(data);
long ns = System.nanoTime() - start;
```

does not represent a continuously running JVM server.

### 6.1. Match Warm-Up to the Target Goal

**Steady-state servers:** measure after the runtime settles on a representative workload.

**CLI / serverless cold starts:** startup *is* the user experience; stripping class loading and JIT from timings measures the wrong thing.

**Mixed cold and warm apps:** measure both distributions separately or weight them realistically—never mash them into one meaningless average.

### 6.2. Warm-Up Is Not a Magic Constant

A rule of thumb like:

```text
Warm up exactly 3 iterations.
```

fails across varied methods. Code with rare branches, varied sizes, and tiered JIT thresholds requires verifying stability via metrics, JIT logs, or proper benchmark harnesses.

Conversely, over-warming can thermally throttle CPUs and misrepresent typical runtime states. **Warm-up is part of experiment design.**

### 6.3. Warm Up With the Right Workload

If you measure random access after warming up only sequential scans:

```text
warmup: sequential
measure: random
```

branches, index lookups, and target paths may remain unprofiled. Warm up with the same workload family; when comparing multiple variants, watch for **cross-contamination** and separate JVM forks where needed.

### 6.4. Warm-Up Does Not Eliminate All Noise

Even after warm-up:

- GC can still trigger.
- JIT can still deoptimize or recompile.
- CPU clocks shift with thermals.
- The OS preempts and schedules background threads.
- Memory footprint evolves.
- Rare request paths hit cold branches.

Therefore, collect **multiple measurement windows**, keep raw samples, check drift, and use multiple forks for consequential decisions.

## 7. Three "Cold" Concepts Commonly Conflated

**Cold process:** freshly launched JVM/process; classes unloaded and JIT cold.

**Cold cache:** data/cache lines absent from CPU caches for the workload. Hard to engineer **precisely** from a few Java loops due to multi-level caches and background activity.

**Cold storage / page cache:** data absent from OS page/buffer caches, forcing disk or network reads.

These three are distinct. Starting a new JVM does not guarantee empty CPU caches. Allocating a fresh `byte[]` does not mean disk caches are cold. Calling `System.gc()` is not a "flush CPU cache" button.

### 7.1. First-Touch and NUMA

On NUMA systems, whichever thread first touches and faults in memory pages shapes placement. If a benchmark initializes data on thread A while thread B on another NUMA node runs the timed loop, results shift.

If production uses thread pinning or NUMA policies, mirror them; otherwise record the environment and avoid generalizing laptop numbers to all servers.

### 7.2. Synthetic Cache Flushing Can Distort the Workload

Sweeping a huge buffer between samples to evict cache lines consumes memory bandwidth, alters CPU clocks/TLB, triggers GC/heap effects, and **never guarantees clean eviction of every line**.

Do not treat "flush cache" rituals as standard practice. If studying cold-cache behavior, document the method and its limitations explicitly.

### 7.3. Data Warm-Up vs. JIT Warm-Up

Hot code can run on **freshly prepared data** during measurement, or reuse warm data from warm-up. Each setup answers a different question:

- Hot code + hot data.
- Hot code + freshly prepared data.

**State explicitly which one your conclusions apply to.**

## 8. Trap 3: Wrong Access Patterns

A dataset alone does not dictate how the CPU touches it. On the same `int[] hotValues`, access patterns differ:

**Sequential:**

```java
for (int i = 0; i < hot.length; i++) {
    sum += hot[i];
}
```

**Random indexed permutation:**

```java
for (int id : shuffledIndices) {
    sum += hot[id];
}
```

**Strided:**

```java
for (int id : strideIndices) {
    sum += hot[id];
}
```

**Data-dependent (*pointer chasing*):**

```java
int cursor = start;
for (int i = 0; i < steps; i++) {
    cursor = next[cursor];
    sum += values[cursor];
}
```

The first two loops allow memory-level parallelism by prefetching multiple independent loads, whereas `next[cursor]` serializes loads because each address depends on the previous load. "Random indexed access" and "pointer chasing" are **not equivalent**.

### 8.1. Sequential

Contiguous reads favor spatial locality and hardware prefetchers, though exact gains vary by architecture, JVM, and runtime.

Good for measuring:

- SoA column scans.
- Vectorizable kernels.
- Exports/analytics.
- Entity-ordered ECS chunk loops.

Not representative of random point lookups.

### 8.2. Strided Access

Stepping by a fixed stride:

```text
0, 67, 134, 201, ...
```

Modulo a power-of-two `N`, an **odd** stride visits every index once. Still, stride 67 triggers different hardware prefetching and cache-set conflicts than a true random permutation.

Distinguish:

- **Stride through all elements:** exact sum matches sequential.
- **Sparse sampling:** touches only every `K`-th element—doing **less work**.
- **Strided working set:** stride alters which cache lines/sets are hit.

Never compare "sequential 1 million elements" against "stride every 64 elements" when the strided loop reads only 15,625 elements under the same operation label.

### 8.3. Random Permutation

A permutation of `[0..N-1]` visits every entity **exactly once** in random order.

This tests locality cleanly under **identical read counts and data**, yet still differs from production if production draws randomly *with replacement*, exhibits hot-key skew, or mixes in writes.

### 8.4. Random With Replacement

Picking a random ID per request:

```text
id = random.nextInt(N)
```

reads some IDs multiple times and skips others, giving different temporal locality from **permutations without replacement**.

To mimic a random-query service, replay traces or draws matching measured key distributions.

### 8.5. Skew and Hot Keys

Suppose 1% of IDs receive 50% of queries while 99% share the rest. Effective hot working set is much smaller than dataset size.

Uniform random benchmarks **underestimate** cache reuse; conversely, hitting a single hot key **overestimates** performance relative to the long tail.

### 8.6. Graph Walks and Joins

DOP models relationships via IDs. A query:

```text
enrollment -> learner ID -> learner row
           -> course ID -> course row
           -> prerequisite graph
```

performs index lookups and branching. Scanning `CourseRow[]` linearly does not represent this path.

If your workload is graph traversal, benchmark **traversals across edges/joins**, not a flat field projection.

## 9. "Same Record Count" Does Not Mean "Same Work"

Compare two workloads:

```text
A: compute SUM(hot) over all N entities
B: look up 100 IDs inside N entities
```

`N` is identical while work differs completely. Never compare `ns/op` without defining `op`.

For each access pattern, both AoS and SoA must:

- Follow the exact same **sequence of accessed IDs**.
- Perform the exact same transformation.
- Execute the same logical reads/writes.
- Produce identical results under the chosen comparator.
- Include identical setup and output-consumption scopes.

### 9.1. Permutations as Built-In Oracles

With non-negative values and overflow-free `long` sums:

```text
sum(hot[i] sequentially)
=
sum(hot[i] over shuffled permutation)
```

This verifies the permutation visited every element **exactly once**.

With `double`, changing addition order alters rounding errors. To isolate **cache/locality** from **numerical reordering**, exact integers are easier to reason about.

### 9.2. Do Not Force One Benchmark to Judge Every Pattern

A completely valid outcome looks like:

```text
Sequential large N: SoA wins.
Random ID lookup: both layouts close.
Full-record scan: AoS wins on another workload.
```

There is no contradiction. **Access pattern is part of the benchmarked function specification**, not "noise" to ignore.

## 10. Read/Write Mix: Read-Only Benchmarks Tell Half the Story

Systems do not only read state. Suppose:

```text
90% lookup
5% progress updates
5% entity inserts/deletes
```

If SoA must:

- Shift columns on insert.
- Update `idToSlot` on sort/swap-remove.
- Copy-on-write multiple arrays when publishing snapshots.
- Rebuild secondary indexes.
- Coordinate multi-column mutations.

then write and snapshot costs can easily outweigh a fast read kernel.

### 10.1. Measure Updates Under Identical Invariants

Comparing:

```text
AoS: row.progress++
SoA: progress[i]++
```

is unfair if production also updates enrollment totals and versions/transactions. **Every update path must enforce the exact same correctness contract.**

### 10.2. Match Production Read/Write Ratios

If production is 99% reads, read-heavy benchmarks fit; if ingestion writes 70%, measuring sequential reads predicts nothing.

Record operation mix, key distribution, and concurrency. When mixes vary, report per scenario rather than one unlabeled blended mean.

## 11. Pitfalls When Comparing AoS and SoA

An easy-to-introduce flaw:

```java
record Row(int hot, int cold) {}
Row[] aos;

int[] soaHot;
```

`aos` stores both fields; `soaHot` stores only one. If the real app still stores `cold`, the SoA benchmark **dropped data** and shrank footprint unfairly.

In this lesson's Java example, SoA keeps `id`, `hot`, `coldA`, `coldB`, and `coldC` in separate arrays. The kernel touches only `hot` because field projection is what is under study, while **all logical data remains present**.

### 11.1. Java AoS Is Not C `struct[]`

A Java `Row[]` is an array of **references to `Row` objects**, not contiguous inline structs like C's native `struct[]`.

Even with `record Row(...)`, object layout depends on JVM implementation. Never extrapolate Java AoS results directly to C/C++/Rust merely because both are called "AoS."

### 11.2. Never Use Different Datasets for Each Layout

Wrong:

```text
AoS uses randomSeed=1
SoA uses randomSeed=2
```

If distributions or data-dependent branches differ, the comparison is confounded.

Better:

```text
Generate one canonical logical dataset.
Materialize AoS and SoA from the exact same values.
Verify field equality.
Benchmark each with the exact same access order.
```

### 11.3. Do Not Misplace Conversion Costs

If production receives AoS and converts to SoA on every request, end-to-end candidates must time:

```text
conversion + SoA processing
```

If SoA is primary storage scanned repeatedly per request, kernel-only benchmarks are relevant—just never claim full-pipeline wins from kernel-only numbers.

### 11.4. One Layout Can Win at Small `N` for Non-Locality Reasons

JIT inlining, loop unrolling, branch prediction, and code shape alter constant factors. When timings diverge, profile or run sub-experiments to verify **why**, rather than attributing every difference to the names AoS/SoA.

## 12. Other Microbenchmark Traps That Compound the Big Three

### 12.1. Dead-Code Elimination

Wrong:

```java
for (int i = 0; i < repeats; i++) {
    calculate(data); // Result discarded.
}
```

If the compiler proves a computation has no observable effect, it can eliminate part or all of it.

In JMH, return results or pass them to `Blackhole`. In our lesson's manual harness, sums flow into a `volatile` sink **outside the timed window**. This lowers elimination risk yet **never guarantees the exact machine code executed every imagined instruction**.

### 12.2. Constant Folding

Loops over all-zero or compile-time-constant inputs can be folded away. Seeded runtime inputs help, though fixed seeds **still do not guarantee immunity from aggressive optimization**.

### 12.3. Timing Operations Smaller Than Clock Overhead

```java
long start = System.nanoTime();
int value = data[index];
long elapsed = System.nanoTime() - start;
```

One sample here is swamped by call overhead and timer resolution.

Time many operations inside a **measurement window** and divide by operation count—**without treating operations inside the same window as independent samples**.

### 12.4. Putting Setup Inside the Timed Window

```java
long start = System.nanoTime();
int[] order = makePermutation(N);
long result = scan(order);
long elapsed = System.nanoTime() - start;
```

If measuring **scan over a prepared order**, build `order` outside timing. If production **builds the order per request**, keep it inside a separate end-to-end measurement.

### 12.5. Skipping Result Verification

A fast variant might simply be:

- Skipping 10% of elements.
- Reading stale indices.
- Dropping SIMD tails when `N` isn't divisible.
- Skipping validation.
- Silently overflowing.
- Returning stale cache entries.
- Skipping commits.

**Correctness is a gate before benchmarking**, not an optional postscript.

### 12.6. Wrong Statistical Sample Units

One window of 1,000 scans yields one `ns/scan` window average—**one window-level observation**, not 1,000 independent observations.

Multiple windows inside one JVM are also correlated. Assessing run-to-run reproducibility requires **multiple JVM forks** and analysis at the matching sample level.

## 13. Design Experiments as a Matrix, Not a Single Race

Suggested matrix:

| `N` | Pattern | Warm-up / Measurement | Question |
| ---: | --- | --- | --- |
| 256 | Sequential | Warm | Overhead/JIT on tiny data? |
| 16,384 | Sequential | Warm | How does speed look while mostly cached? |
| 262,144 | Sequential | Warm | Does ranking shift at larger footprint? |
| 262,144 | Stride permutation | Warm | How do jumps alter locality? |
| 262,144 | Random permutation | Warm | How do random ID lookups differ from linear scans? |
| 262,144 | Sequential | Cold process | How does startup/cold path differ from steady state? |
| 262,144 | Mixed workload | End-to-end | Do conversion/updates erase kernel gains? |

**Values of `N` are illustrative.** Scale them to your machine's RAM, heap, and working sets—never assume 262,144 is the "DRAM regime" on all hardware.

### 13.1. Vary One Dimension at a Time for Causality

Changing simultaneously:

```text
N: 256 -> 1,000,000
pattern: sequential -> random
workers: 1 -> 16
JDK: version X -> Y
```

makes it impossible to know what caused a speedup change.

Isolate one factor to establish causality; when evaluating combinations, use factorial designs measuring **interactions** and state scope explicitly.

### 13.2. You Do Not Need to Multiply Every Dimension Exhaustively

With many sizes, patterns, thread counts, JDKs, and GCs, the full matrix explodes. Pick representative cases:

- Small/hot.
- Typical production.
- Large/cold.
- Skewed / high contention.
- Critical tail path.

Expand further wherever numbers reveal cliffs or high uncertainty.

## 14. Controlled Comparison Rules

To compare AoS=A vs. SoA=B in one environment:

1. Identical logical dataset and access order.
2. Identical `N`, scan counts, math, and outputs.
3. Prepare data before timing when measuring kernels.
4. Warm up both paths on their corresponding workloads.
5. Run **A/B pairs** close together in time.
6. Balance `AB` and `BA` ordering to reduce order bias.
7. Log raw timings per pair, seed, size, and pattern.
8. Watch for drift over time from JIT, GC, or thermals.
9. Compute directional ratios (`time_A/time_B`) and effect distributions.
10. Repeat across multiple JVM forks for major decisions.
11. Add end-to-end measurements when production pays conversion, queuing, or DB costs.
12. Restrict conclusions strictly to tested workloads.

### 14.1. Why Paired Measurements?

If the machine heats up during a block, both A and B slow down together. Comparing ratios within pairs cancels some **common-mode noise**, though it cannot completely erase carryover like "A warmed caches for B."

### 14.2. Latency Ratios Must Be Directional

Define:

\[
r_i=\frac{T_{\text{AoS},i}}{T_{\text{SoA},i}}
\]

For latency, \(r_i>1\) means SoA **was faster in pair `i`**.

For throughput, flip the ratio accordingly:

\[
r_i=\frac{\mathrm{throughput}_{\text{SoA},i}}
{\mathrm{throughput}_{\text{AoS},i}}
\]

Never state "speedup" without units and denominator.

### 14.3. Geometric Speedup Summarizes Multiple Pairs

\[
G = \exp\left(\frac{1}{m}\sum_{i=1}^{m}\ln(r_i)\right)
\]

This summarizes the **central multiplicative effect** across `m` positive pairs. It does not automatically supply confidence intervals or cross-machine proof; pairs within one JVM remain correlated.

## 15. Verify Warm-Up With Data, Not Faith

A run might print:

```text
window 0:  800 µs
window 1:  500 µs
window 2:  230 µs
window 3:  210 µs
window 4:  207 µs
window 5:  350 µs
window 6:  208 µs
```

This is a **hypothetical series** showing initial ramp-down, an outlier spike, and relative stabilization.

Never conclude from one series alone that JIT finished optimizing or all noise disappeared.

### 15.1. Separate Warm-Up and Measurement Phases Cleanly

```text
setup:
    allocate/load data
    generate access order
warmup:
    exercise both kernels
measurement:
    timed windows
post:
    consume result, analyze samples
```

For cold-start benchmarks, setup/startup **must remain inside the timed scope** of a separate experiment rather than being silently stripped.

### 15.2. Correlate Compiler/GC Events Where Possible

JDK/JVM diagnostics like JFR, JIT logs, and GC logs help explain performance shifts. Heavy diagnostics add overhead, so profile separately or document instrumentation explicitly.

Never claim "window 4 was JIT" just because it ran faster than window 3 without evidence.

### 15.3. Never Call `System.gc()` Before Every Sample by Habit

`System.gc()` may not collect as expected and creates artificial workloads unlike production. If studying GC-heavy or post-GC states, design a **dedicated experiment** and state its limits.

## 16. Preparing the Java 17 Example: Measuring All Three Dimensions Properly

Let's build **`SmallDataWarmupPatternDemo.java`** with JDK 17 and zero external dependencies.

Logical entity fields:

```text
Row(id, hot, coldA, coldB, coldC)
```

Two layouts:

**AoS:** array of immutable `Row`s (Java record objects).

**SoA:** five primitive arrays `id[]`, `hot[]`, `coldA[]`, `coldB[]`, `coldC[]`. Cold columns exist in full even though the hot kernel skips them.

Access patterns:

1. `SEQUENTIAL`: `i=0..N-1`, direct access without an index array.
2. `STRIDE_67`: order `(i * 67) mod N` for power-of-two `N`, visiting every element once.
3. `SHUFFLED`: Fisher–Yates permutation from a fixed seed, visiting every element once.

Kernel computes:

```text
sum += hotValue ^ salt
```

in `long`, with `hotValue >= 0` and small `salt`. Exact integer math keeps results independent of traversal order, letting us compare identical semantics across access patterns.

### 16.1. Sizes

```text
256      -> very small
16,384   -> medium
262,144  -> substantially larger
```

**These are illustrative sample sizes, not verified hardware cache boundaries.** Learners can extend to `1,048,576` or higher if RAM/time permits.

### 16.2. Measurement Paths

Each A/B pair shares:

```text
same N
same data seed
same access order
same salt sequence
same scan count
same exact output
```

We record **`ns/full scan`**, not `ns/entity`. If converting to `ns/entity`, divide by `N` and state the conversion explicitly.

### 16.3. Limitations This Example Openly Declares

- Single JVM; no multi-fork statistical inference.
- Measures kernel post-setup; excludes AoS→SoA conversion.
- Does not model hot-key skew, data-dependent pointer chasing, or concurrent writes.
- Warm-up is a fixed configurable window count, not full proof of steady state.
- Balanced `AB/BA` order reduces order bias yet can still retain cache carryover.
- `volatile` sink does not guarantee eliminating every compiler optimization.
- Results must never be cited to declare SoA wins in production without measuring real workloads.

**The program's goal is revealing why size, warm-up, and pattern must all be disclosed and tested.**

## 17. Complete Java 17 Program

Save the code below as **`SmallDataWarmupPatternDemo.java`**. Requires JDK 17 or newer.

```java
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;
import java.util.SplittableRandom;

public final class SmallDataWarmupPatternDemo {
    private SmallDataWarmupPatternDemo() {}

    private static final long SEED = 20261213L;

    private static final int[] SIZES = {
            256, 16_384, 262_144
    };

    private static final int WARMUP_WINDOWS = 6;
    private static final int PAIRED_BLOCKS = 12;

    // Result has an observable consumption path.
    // Does not claim volatile alone prevents every compiler optimization.
    private static volatile long observed;

    private enum Pattern {
        SEQUENTIAL,
        STRIDE_67,
        SHUFFLED
    }

    // AoS: each Row is a Java object.
    private record Row(
            int id,
            int hot,
            int coldA,
            int coldB,
            int coldC
    ) {}

    // SoA holds ALL logical fields.
    // Cold columns are not scanned inside the kernel.
    private record Dataset(
            Row[] aos,
            int[] ids,
            int[] hot,
            int[] coldA,
            int[] coldB,
            int[] coldC,
            int[] strideOrder,
            int[] shuffledOrder
    ) {}

    private record Summary(
            double medianA,
            double medianB,
            double geometricSpeedup,
            double minimumSpeedup,
            double maximumSpeedup
    ) {}

    private static void check(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static Dataset build(
            int n, long seed
    ) {
        // Sample sizes are powers of 2 so odd stride 67
        // visits every single slot.
        if (n <= 0 || Integer.bitCount(n) != 1) {
            throw new IllegalArgumentException(
                    "n must be a power of two"
            );
        }

        Row[] aos = new Row[n];
        int[] ids = new int[n];
        int[] hot = new int[n];
        int[] coldA = new int[n];
        int[] coldB = new int[n];
        int[] coldC = new int[n];

        SplittableRandom random =
                new SplittableRandom(seed);

        for (int i = 0; i < n; i++) {
            int v = random.nextInt(1_000_000);
            int a = random.nextInt();
            int b = random.nextInt();
            int c = random.nextInt();

            ids[i] = i;
            hot[i] = v;
            coldA[i] = a;
            coldB[i] = b;
            coldC[i] = c;

            aos[i] = new Row(i, v, a, b, c);
        }

        int[] stride = new int[n];
        int[] shuffled = new int[n];

        for (int i = 0; i < n; i++) {
            // For n = 2^k, & equals modulo n for non-negative values.
            stride[i] = (int) (
                    ((long) i * 67L) & (n - 1L)
            );

            shuffled[i] = i;
        }

        SplittableRandom orderRandom =
                new SplittableRandom(seed ^ 0x5A5A5A5AL);

        // Fisher-Yates: true permutation without replacement.
        for (int i = n - 1; i > 0; i--) {
            int j = orderRandom.nextInt(i + 1);

            int temp = shuffled[i];
            shuffled[i] = shuffled[j];
            shuffled[j] = temp;
        }

        return new Dataset(
                aos,
                ids, hot, coldA, coldB, coldC,
                stride, shuffled
        );
    }

    private static int[] indices(
            Dataset data, Pattern pattern
    ) {
        return switch (pattern) {
            case SEQUENTIAL -> null;
            case STRIDE_67 -> data.strideOrder();
            case SHUFFLED -> data.shuffledOrder();
        };
    }

    private static void verifyPermutation(
            int[] order, int n
    ) {
        check(order.length == n, "Wrong length");

        boolean[] visited = new boolean[n];

        for (int index : order) {
            check(
                    index >= 0 && index < n,
                    "Index out of bounds"
            );
            check(
                    !visited[index],
                    "Permutation contains duplicate index"
            );
            visited[index] = true;
        }

        for (boolean flag : visited) {
            check(flag, "Missing index");
        }
    }

    private static long scanAos(
            Row[] rows,
            int[] order,
            int salt
    ) {
        long sum = 0L;

        if (order == null) {
            // Avoid loading an index array on sequential access.
            for (Row row : rows) {
                sum += (row.hot() ^ salt);
            }
        } else {
            for (int index : order) {
                sum += (rows[index].hot() ^ salt);
            }
        }

        return sum;
    }

    private static long scanSoa(
            int[] hot,
            int[] order,
            int salt
    ) {
        long sum = 0L;

        if (order == null) {
            for (int value : hot) {
                sum += (value ^ salt);
            }
        } else {
            for (int index : order) {
                sum += (hot[index] ^ salt);
            }
        }

        return sum;
    }

    // Intentionally verify data integrity before timing.
    private static void verify(Dataset data) {
        int n = data.aos().length;

        check(
                data.ids().length == n
                && data.hot().length == n
                && data.coldA().length == n
                && data.coldB().length == n
                && data.coldC().length == n,
                "SoA columns have mismatched lengths"
        );

        for (int i = 0; i < n; i++) {
            Row row = data.aos()[i];

            check(
                    row.id() == data.ids()[i],
                    "Wrong id-to-index"
            );
            check(
                    row.hot() == data.hot()[i]
                    && row.coldA() == data.coldA()[i]
                    && row.coldB() == data.coldB()[i]
                    && row.coldC() == data.coldC()[i],
                    "AoS and SoA hold different data"
            );
        }

        verifyPermutation(data.strideOrder(), n);
        verifyPermutation(data.shuffledOrder(), n);

        for (int salt = 0; salt < 8; salt++) {
            long expected = 0L;

            for (int value : data.hot()) {
                expected += (value ^ salt);
            }

            for (Pattern pattern : Pattern.values()) {
                int[] order = indices(data, pattern);

                long fromAos = scanAos(
                        data.aos(), order, salt
                );

                long fromSoa = scanSoa(
                        data.hot(), order, salt
                );

                check(
                        fromAos == expected,
                        "AoS failed oracle"
                );
                check(
                        fromSoa == expected,
                        "SoA failed oracle"
                );
            }
        }
    }

    private static int repeatsFor(int n) {
        // Keep enough work inside each window while avoiding
        // excessive loops at large n.
        return Math.max(
                4,
                Math.min(512, 1_048_576 / n)
        );
    }

    private static double measure(
            Dataset data,
            Pattern pattern,
            boolean useAos,
            int repetitions
    ) {
        if (repetitions <= 0) {
            throw new IllegalArgumentException(
                    "repetitions must be positive"
            );
        }

        int[] order = indices(data, pattern);

        long result = 0L;
        long start = System.nanoTime();

        if (useAos) {
            for (int i = 0; i < repetitions; i++) {
                result += scanAos(
                        data.aos(), order, i & 7
                );
            }
        } else {
            for (int i = 0; i < repetitions; i++) {
                result += scanSoa(
                        data.hot(), order, i & 7
                );
            }
        }

        long elapsed = System.nanoTime() - start;

        // Exclude sink write from timed region.
        observed = result;

        check(elapsed > 0, "Invalid clock window");

        return (double) elapsed / repetitions;
    }

    private static boolean[] balancedAFirst(
            int blocks, long seed
    ) {
        if (blocks < 2 || blocks % 2 != 0) {
            throw new IllegalArgumentException(
                    "blocks must be even and >= 2"
            );
        }

        boolean[] aosFirst = new boolean[blocks];

        for (int i = 0; i < blocks / 2; i++) {
            aosFirst[i] = true;
        }

        SplittableRandom random =
                new SplittableRandom(seed);

        for (int i = blocks - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            boolean temp = aosFirst[i];
            aosFirst[i] = aosFirst[j];
            aosFirst[j] = temp;
        }

        return aosFirst;
    }

    private static double median(double[] values) {
        if (values.length == 0) {
            throw new IllegalArgumentException(
                    "No samples"
            );
        }

        double[] sorted = values.clone();
        Arrays.sort(sorted);

        int middle = sorted.length / 2;

        return sorted.length % 2 == 0
                ? (sorted[middle - 1] + sorted[middle]) / 2
                : sorted[middle];
    }

    private static Summary summarize(
            double[] aos,
            double[] soa
    ) {
        check(
                aos.length == soa.length
                && aos.length > 0,
                "Mismatched pair counts"
        );

        double sumLogs = 0.0;
        double minRatio = Double.POSITIVE_INFINITY;
        double maxRatio = Double.NEGATIVE_INFINITY;

        for (int i = 0; i < aos.length; i++) {
            check(
                    Double.isFinite(aos[i])
                    && Double.isFinite(soa[i])
                    && aos[i] > 0.0
                    && soa[i] > 0.0,
                    "Invalid elapsed times"
            );

            double ratio = aos[i] / soa[i];
            sumLogs += Math.log(ratio);

            minRatio = Math.min(minRatio, ratio);
            maxRatio = Math.max(maxRatio, ratio);
        }

        return new Summary(
                median(aos),
                median(soa),
                Math.exp(sumLogs / aos.length),
                minRatio,
                maxRatio
        );
    }

    private static void runCase(
            Dataset data,
            Pattern pattern,
            int repetitions
    ) {
        int n = data.aos().length;

        // Warm up both paths on the same pattern,
        // excluded from measured samples.
        for (int w = 0; w < WARMUP_WINDOWS; w++) {
            measure(data, pattern, true, repetitions);
            measure(data, pattern, false, repetitions);
        }

        boolean[] aosFirst = balancedAFirst(
                PAIRED_BLOCKS,
                SEED + (long) n * 31L
                        + (long) pattern.ordinal()
                                * 1_000_003L
        );

        double[] aosNs = new double[PAIRED_BLOCKS];
        double[] soaNs = new double[PAIRED_BLOCKS];

        for (int block = 0;
                block < PAIRED_BLOCKS; block++) {
            if (aosFirst[block]) {
                aosNs[block] = measure(
                        data, pattern, true, repetitions
                );
                soaNs[block] = measure(
                        data, pattern, false, repetitions
                );
            } else {
                soaNs[block] = measure(
                        data, pattern, false, repetitions
                );
                aosNs[block] = measure(
                        data, pattern, true, repetitions
                );
            }

            System.out.printf(
                    Locale.ROOT,
                    "RAW,%d,%s,%d,%s,%.3f,%.3f%n",
                    n,
                    pattern,
                    block,
                    aosFirst[block] ? "AB" : "BA",
                    aosNs[block],
                    soaNs[block]
            );
        }

        Summary summary = summarize(aosNs, soaNs);

        System.out.printf(
                Locale.ROOT,
                "SUMMARY,n=%d,pattern=%s,repeats=%d,"
                + "medianAoS=%.3f ns/full-scan,"
                + "medianSoA=%.3f ns/full-scan,"
                + "geometricSpeedup=%.4fx,"
                + "minPair=%.4fx,maxPair=%.4fx%n",
                n,
                pattern,
                repetitions,
                summary.medianA(),
                summary.medianB(),
                summary.geometricSpeedup(),
                summary.minimumSpeedup(),
                summary.maximumSpeedup()
        );
    }

    public static void main(String[] args) {
        System.out.println(
                "RAW,n,pattern,block,order,"
                + "aos_ns_per_full_scan,"
                + "soa_ns_per_full_scan"
        );

        for (int n : SIZES) {
            Dataset data = build(n, SEED + n);

            // Includes cold columns and order arrays.
            // Both remain resident in memory:
            // may affect cache competition.
            verify(data);

            int repetitions = repeatsFor(n);

            for (Pattern pattern : Pattern.values()) {
                runCase(data, pattern, repetitions);
            }
        }

        System.out.println(
                "java=" + System.getProperty(
                        "java.version"
                )
                + ",vm=" + System.getProperty(
                        "java.vm.name"
                )
                + ",os=" + System.getProperty(
                        "os.name"
                )
                + ",cpus="
                + Runtime.getRuntime()
                        .availableProcessors()
        );

        System.out.println(
                "jvmFlags="
                + ManagementFactory.getRuntimeMXBean()
                        .getInputArguments()
        );

        System.out.println("seed=" + SEED);
        System.out.println("observed=" + observed);
        System.out.println(
                "Kernel correctness and pattern checks: passed"
        );
    }
}
```

## 18. Running and Reading the Program Output

Compile and run with JDK 17 or newer:

```bash
javac SmallDataWarmupPatternDemo.java
java SmallDataWarmupPatternDemo
```

The program prints lines of the form:

```text
RAW,n,pattern,block,order,aos_ns_per_full_scan,soa_ns_per_full_scan
RAW,256,SEQUENTIAL,0,AB,...,...
RAW,256,SEQUENTIAL,1,BA,...,...
...
SUMMARY,n=256,pattern=SEQUENTIAL,repeats=512,medianAoS=... ns/full-scan,medianSoA=... ns/full-scan,geometricSpeedup=...x,minPair=...x,maxPair=...x
...
java=...,vm=...,os=...,cpus=...
jvmFlags=[...]
seed=20261213
observed=...
Kernel correctness and pattern checks: passed
```

`...` placeholders represent values **measured on your execution machine**, not pre-certified expected speeds.

### 18.1. Interpret Results by `(N, pattern)` Combination

Interpretation guide:

| Combination | Question | Do Not Jump to Concluding |
| --- | --- | --- |
| `256, SEQUENTIAL` | How does a tiny scan behave? | "This layout wins for all `N`" |
| `16384, SEQUENTIAL` | As working set grows, what shifts? | "Definitely exceeded L2 cache" |
| `262144, SEQUENTIAL` | How much does scanning larger data differ? | "Measured real production" |
| `262144, STRIDE_67` | Does non-unit stride matter? | "Equivalent to random lookups" |
| `262144, SHUFFLED` | How does random permutation affect speed? | "Equivalent to Zipf hot-key queries" |

### 18.2. Speedup Calculation Rule

Each pair:

```text
AoS time = A_i
SoA time = B_i
ratio = A_i / B_i
```

- `ratio > 1`: SoA was faster than AoS in that pair.
- `ratio < 1`: AoS was faster than SoA in that pair.
- `ratio ≈ 1`: small effect relative to scale; inspect variance.

**Geometric mean** is computed over paired ratios, not as the ratio of the two printed medians. Both summaries answer different questions and need not match.

### 18.3. Why Share `salt` Across Both Layouts?

Both layouts evaluate:

```text
hotValue XOR salt
```

and sum non-negative sample values in `long`. `salt` cycles 0..7 across passes to discourage compilers from folding one constant answer.

Using integer arithmetic instead of `double` isolates **access order and layout** from floating-point reduction-order differences. It **does not prove** floating-point production kernels will rank identically.

### 18.4. Why Verify Permutations?

Both `strideOrder` and `shuffledOrder` must be complete permutations of `[0,N-1]`. Missing or duplicated indices alter the sum and change total work performed.

`verifyPermutation` uses `boolean[] visited` and runs **outside timing**. If real workloads validate every request, benchmark **the validated pipeline** separately.

### 18.5. Why Keep Cold Columns?

AoS stores five fields per entity. To avoid comparing a full-state representation against a stripped one, SoA stores all five arrays too.

We intentionally scan only the hot field inside the timed kernel to test **field projection**. However, keeping both layouts live in the same process creates **cache competition and retained memory** unlike a single-layout deployment—an explicitly declared limitation.

### 18.6. Why Is `STRIDE_67` Not Random?

With `N=2^k` and odd 67, the sequence:

```text
(i * 67) mod N
```

is a full permutation visiting every index once. Still, its regular stride behaves differently from random permutations and data-dependent pointer chasing.

Using three patterns is not claiming exhaustive coverage—it **exposes the danger of generalizing from a single access pattern**.

### 18.7. Where This Manual Harness Can Still Mislead

1. `WARMUP_WINDOWS=6` is pedagogical; it does not prove full JIT steady state.
2. All `PAIRED_BLOCKS=12` run inside one JVM—not 12 independent runs on 12 machines.
3. `repeatsFor(N)` varies scans/window by size, so **raw window work differs before normalizing to `ns/full-scan`**. Never compare unnormalized window durations.
4. `System.nanoTime()` carries call overhead, granularity limits, and scheduler noise.
5. GC and JIT events can still occur after warm-up.
6. Patterns run in fixed enum order; drift or carryover can occur between patterns.
7. Holding AoS and SoA simultaneously increases cache pressure.
8. A `volatile` sink does not guarantee machine code matches source structure one-to-one.
9. Even the largest `N` here may still fit inside your production working set.
10. The test reads only one hot field; if production reads all fields, rankings do not transfer directly.

**This program exposes methodological pitfalls**; it does not replace JMH, profilers, or end-to-end load tests.

## 19. Never Draw Conclusions From One Run

Hypothetical scenario:

```text
run 1:
  N=256, sequential: AoS 8% faster
  N=262144, sequential: SoA 24% faster

run 2:
  N=256, sequential: SoA 3% faster
  N=262144, sequential: SoA 18% faster
```

No real hardware data is claimed here; this **illustrates how conclusions fluctuate**.

### 19.1. When Rankings Flip

Do not immediately blame the benchmark tool. Ask:

- Did the working set cross a cache boundary?
- Did AoS pointer-chasing cost climb?
- Did both layouts perform identical reads and produce identical outputs?
- Were cold/JIT phases mixed?
- Did GC or CPU frequency shift?
- Did paired blocks show outliers?
- Did indexed vs. sequential dispatch differ?
- Were input distributions truly identical?

Then run **follow-up sub-experiments** varying one factor.

### 19.2. When Results Are Very Close

If paired ratios hover around `1.00x` and flip signs, effects may lie below noise or both kernels genuinely perform similarly there.

Use more forks/longer windows, verify scope, and set a **minimum meaningful improvement threshold**. Never declare equivalence merely because a tiny sample failed to find a gap.

### 19.3. When Results Look Suspiciously Amazing

A 10× speedup from a layout tweak might be real—or caused by:

- The candidate reading fewer elements.
- Dead-code elimination optimizing away output.
- The baseline including conversion/I/O that the candidate skipped.
- One variant falling onto an exception slow path.
- Warm cache for candidate vs. cold cache for baseline.
- Debug logging running inside one variant.
- Data already precomputed in the candidate.

**The bigger the speedup, the harder you must verify that work is truly equivalent.**

## 20. Measure Cold Start and Steady State as Separate Experiments

Section 17's harness deliberately measures post-warm-up. For short-lived batch processes, write a separate startup benchmark:

```text
Repeat several times:
  start fresh JVM
  initialize dataset
  execute command once
  produce observable output
  exit process
Measure wall-clock duration for entire run.
```

Never label iterations inside the same JVM a "cold process."

### 20.1. Define Cold-Start Scope Precisely

Measure distinctly:

**Process cold start:** launch JVM → first useful result.

**First query:** JVM running, dataset unloaded, first query includes setup.

**First access after inactivity:** JIT may stay warm while caches/pages cooled.

**Warm steady-state:** running service processing continuous traffic.

Give each metric its own name in reports; never lump them all as `latency`.

### 20.2. If Requests Initialize Data Every Time

Do not hoist data into a global singleton across benchmark rounds when production lacks it. Introducing a cached singleton in a candidate **changes resource semantics and scope**, invalidating the comparison.

### 20.3. Startup and Peak Memory

An SoA store might query fast once loaded yet build slowly. Measure:

```text
process start
classload/JIT
source load
transform to SoA
index build
first response
```

alongside peak memory/RSS when deployment faces memory budgets.

## 21. JMH: Measuring the JVM Properly

For rigorous microbenchmarks, **Java Microbenchmark Harness (JMH)** usually outperforms hand-rolled harnesses by handling warm-up, measurement windows, JVM forks, parameters, and blackholes.

JMH does not choose representative workloads or diagnose root causes for you. Running JMH with `N=16` and one sequential scan still falls into all three pitfalls.

### 21.1. Parameterized JMH Example for Size and Access Pattern

This snippet **requires external dependencies**: JMH Core and its annotation processor inside a Maven/Gradle project configured per JMH guidelines. Compiling with plain `javac` without JMH jars will fail.

```java
package demo;

import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
public class AccessPatternJmh {
    @Param({"256", "16384", "262144"})
    public int n;

    @Param({"SEQUENTIAL", "SHUFFLED"})
    public String pattern;

    private record Row(
            int hot, int coldA, int coldB
    ) {}

    private Row[] rows;
    private int[] hot;
    private int[] order;

    @Setup(Level.Trial)
    public void setup() {
        SplittableRandom random =
                new SplittableRandom(20261213L + n);

        rows = new Row[n];
        hot = new int[n];
        order = new int[n];

        for (int i = 0; i < n; i++) {
            int value = random.nextInt(1_000_000);
            int a = random.nextInt();
            int b = random.nextInt();

            rows[i] = new Row(value, a, b);
            hot[i] = value;
            order[i] = i;
        }

        if (pattern.equals("SHUFFLED")) {
            SplittableRandom indexRandom =
                    new SplittableRandom(
                            20261213L + n * 37L
                    );

            for (int i = n - 1; i > 0; i--) {
                int j = indexRandom.nextInt(i + 1);
                int temp = order[i];
                order[i] = order[j];
                order[j] = temp;
            }
        } else if (!pattern.equals("SEQUENTIAL")) {
            throw new IllegalArgumentException(
                    "Unknown pattern"
            );
        }
    }

    @Benchmark
    public long aos() {
        long sum = 0L;

        if (pattern.equals("SEQUENTIAL")) {
            for (Row row : rows) {
                sum += row.hot();
            }
        } else {
            for (int i : order) {
                sum += rows[i].hot();
            }
        }

        return sum;
    }

    @Benchmark
    public long soa() {
        long sum = 0L;

        if (pattern.equals("SEQUENTIAL")) {
            for (int v : hot) {
                sum += v;
            }
        } else {
            for (int i : order) {
                sum += hot[i];
            }
        }

        return sum;
    }
}
```

### 21.2. Key Points When Reading JMH Results

- Each JMH operation here is **one full scan of `N` elements**.
- `@Setup(Level.Trial)` excludes data preparation from timing; to measure build/conversion, write a separate benchmark.
- `@Param` expands the matrix: **size and pattern are part of the result**.
- `@Fork(3)` spawns 3 JVM forks for this experiment, still insufficient to extrapolate to all hardware/JDKs.
- `@Warmup` reduces startup contamination, yet iteration counts must suit your workload.
- Returning `long` lets JMH consume the result instead of eliminating the loop.
- `@State(Scope.Thread)` avoids shared mutable state across threads here; measuring contention requires shared state designs.
- `AverageTime` is not service request `P99` latency.

### 21.3. An Unfairness Risk in This JMH Snippet

Notice the JMH example stores `Row.hot`, `coldA`, `coldB` while SoA keeps only `hot[]`. In production, SoA also stores the cold columns. Therefore, **to compare full footprint fairly**, include the remaining cold arrays or measure memory/GC separately. Section 17's standalone demo kept all 5 columns to reinforce this rule.

### 21.4. JMH Does Not Automatically Pair AB/BA

Two `@Benchmark` methods run in separate trials/forks per runner rules; they are not automatically **paired samples** like Section 17's alternating blocks.

When running statistical inference on speedups, match your sample unit and comparison design rather than treating individual measurement iterations as independent replicates.

## 22. When JMH Is Rigorous Yet the Question Is Still Wrong

You can configure:

```text
5 JVM forks
10 warmup iterations
20 measurement iterations
N = 32
pattern = sequential
```

and get rock-solid, low-variance numbers. Yet if production joins 3 million entities by random ID, the measurement remains **unrepresentative**.

**Precision on the wrong workload just makes you more confident in an irrelevant number.**

### 22.1. External Validity

Ask:

- Does the chosen workload match real traffic?
- Do dataset size and distribution match?
- Does the access pattern match?
- Does the hot/cold field ratio match?
- Do JDK, GC, CPU, and concurrency match?
- Does production pay conversion, serialization, or DB I/O?
- Do operations share identical correctness semantics?

A microbenchmark proves results only under **the exact conditions it measured**. Architectural decisions require pipeline-level checks.

## 23. Separate Data Preparation, Index Building, and Queries

A pipeline can do:

```text
load object graph
    |
    v
normalize IDs
    |
    v
build SoA/indexes
    |
    v
compute 20 scans
    |
    v
serialize result
```

Time each stage individually:

```text
T_load
T_normalize
T_build
T_compute
T_serialize
```

End-to-end duration **does not always equal the sum of stage means** when stages overlap, pipeline, or run concurrently; for strictly sequential execution, total elapsed approximates stage sums.

### 23.1. Layout Conversion Break-Even Point

Assume **illustrative numbers**:

```text
AoS scan:               5 ms/pass
SoA scan:               2 ms/pass
AoS -> SoA conversion: 18 ms
```

If the same data is scanned `K` times:

\[
T_A(K)=5K
\]

\[
T_B(K)=18+2K
\]

SoA wins when:

\[
18+2K<5K \Rightarrow K>6
\]

So **at least 7 scans** under this simple model. If real traffic scans once per request, omitting conversion invalidates conclusions.

### 23.2. When SoA Is the Primary Storage

If data is ingested/stored directly in SoA and queried repeatedly, per-request AoS conversion disappears. Kernel benchmarks become far more relevant—just still account for update costs, snapshots, indexes, and API serialization.

### 23.3. Short-Lived Data

A fresh batch created, processed once, and discarded rarely amortizes conversion. Measure full single-use batch processing on fresh data matching production distributions, not hot data scanned thousands of times.

## 24. Responsibly Sampling Access Patterns From Production

If you do not know real access patterns, do not guess from API names. Collect **aggregated, non-sensitive telemetry** where authorized:

```text
N entities per session
number of distinct IDs touched / time window
sequential-run lengths
random point lookups / request
hot-key concentration
read/write ratio
field projection
batch sizes and bytes/batch
query selectivity
concurrency and queue depth
cold-start frequency
```

### 24.1. Distributions Matter More Than Averages

If request sizes follow:

```text
P50:   20 entities
P95:  800 entities
P99: 8000 entities
```

benchmarking only `N=100` reflects near-median while hiding the tail. When `P99` drives SLAs, test large sizes and realistic distributions.

These numbers are **illustrative**, not measured from a live system.

### 24.2. Trace Replay

Workflow:

1. Obtain an **anonymized, authorized trace** or synthetic mapped IDs.
2. Record access sequences over time windows.
3. Record operation types and weights.
4. Construct a logical snapshot with matching cardinality and distribution.
5. Replay the trace across candidate representations.
6. Verify outputs and served operation counts.
7. Repeat across load levels.

Trace replay beats uniform random tests for realism, while still requiring attention to timing, hot/cold state, and concurrency when those matter.

### 24.3. Trace Privacy and Security

Never export raw learner IDs, tokens, or private content into benchmark directories. Use aggregate statistics, synthetic distributions, or proper pseudonymization ensuring identities and secrets cannot be reconstructed.

If raw traces must be stored for incident debugging, enforce access control, retention limits, and auditing per policy.

### 24.4. When Telemetry Is Unavailable

State explicit assumptions:

```text
Assumption A:
  80% sequential scans.

Assumption B:
  80% random ID lookups.

Assumption C:
  95% operations on 1% hot keys.
```

Run all three scenarios and report sensitivity. That is far more honest than picking one favorable pattern and labeling it "production."

## 25. Wrong Access Patterns in Databases and Indexes

DOP thinking does not stop at JVM arrays. Migrating from object graphs to ID-keyed records can turn:

```text
course.lessons (already-held references)
```

into:

```text
SELECT lesson WHERE course_id = ?
```

If benchmarks run only **primary-key point lookups** while production fetches all lessons per course sorted by position, the benchmark measures the wrong query.

### 25.1. Four Storage Access Patterns

**Point lookup:**

```sql
SELECT *
FROM lessons
WHERE lesson_id = :id;
```

**Range / ordered lookup:**

```sql
SELECT *
FROM lessons
WHERE course_id = :course_id
ORDER BY position;
```

**Aggregate scan:**

```sql
SELECT course_id, COUNT(*)
FROM lessons
GROUP BY course_id;
```

**Join:**

```sql
SELECT e.learner_id, c.title
FROM enrollments e
JOIN courses c ON c.course_id = e.course_id
WHERE e.learner_id = :learner_id;
```

These have **different index, selectivity, and I/O behaviors**. Winning query 1 predicts nothing about the other three.

### 25.2. Database Caches Have Cold and Warm States Too

Querying the exact same ID repeatedly looks artificially fast because:

- Index/data pages stay hot in the buffer pool.
- OS page cache stays warm.
- Query plans and prepared statements are cached.
- Connection pools are warmed.

If production queries millions of distinct IDs, hammering one ID is unrepresentative.

### 25.3. Data Cardinality Changes Query Plans

An optimizer picks completely different plans at 100 rows vs. 100 million rows:

```text
full scan
index seek
hash join
nested-loop join
sort
aggregate
```

Benchmarking a DB with 100 rows not only lacks cache pressure—it can **measure an entirely different query algorithm**. Inspect actual `EXPLAIN` plans in the benchmark environment rather than guessing.

### 25.4. Benchmarks Must Not Silently Relax Consistency

If the baseline queries a primary DB while the candidate reads a lagging cache, faster numbers buy speed at the cost of a **weaker freshness contract**.

Before comparing latency, verify:

- Same valid dataset version.
- Same authorization/tenant filters.
- Same result set.
- Same sort/pagination semantics.
- Same consistency requirements.

**Faster yet stale is not an equivalent optimization** when APIs promise read-after-write or strong reads.

## 26. ECS: Benchmarking Component Scans vs. Entity Lifecycles

In Entity–Component–System (ECS), a kernel sweeps chunks holding `Position` and `Velocity`.

An idealized benchmark:

```text
1 million entities
all already have Position + Velocity
zero spawns or despawns
one continuous scan system
```

Production reality often involves:

- Continuous spawns and despawns.
- Archetype moves when components are added/removed.
- Swap-remove shifting slots.
- Queries resolving entities by ID.
- Multiple systems reading/writing overlapping components.
- Cross-tick synchronization.
- Building snapshots for rendering.

### 26.1. "Fast Scans" Can Mask Write Amplification

Chunked/archetype layouts win on scans while paying when component membership churns. Benchmarks should cover:

```text
scan throughput
archetype move latency
entity create/delete cost
ID-to-slot index updates
snapshot publish cost
memory fragmentation
```

### 26.2. Wrong Pattern From Single-Archetype Benchmarks

Testing ECS with one archetype holding all components while production spreads entities across hundreds of small archetypes drastically overstates locality and chunk occupancy.

Model **realistic cardinality and component sparsity**, not just total entity count.

### 26.3. ECS Correctness Gate

Every query must maintain:

```text
accurate entity ID
components belong to the same entity
synchronized slot mappings
valid tick/version
```

High throughput is invalid if `Position[i]` pairs with `Velocity[j]` after sorting or swap-remove.

## 27. SIMD: Easy Wins on Small Data, Not Always Faster Everywhere

SIMD processes multiple lanes per instruction or vector op. Real speed depends on:

- Vector width and remainder tails.
- Alignment and array bounds.
- JIT vectorization / intrinsics.
- Branches and masks.
- Gather/scatter vs. contiguous loads.
- Memory bandwidth.
- Datasets too tiny to pay setup overhead.
- Floating-point reduction order.
- Supported runtime/CPU ISA.

### 27.1. Small Cases

At `N=3`, SIMD setup can cost more than scalar loops. At large `N` fitting in cache, behavior differs from streaming out of DRAM.

Test at minimum:

```text
N < vector width
N = vector width
N = vector width + 1
N not divisible by vector width
N very large
```

Never test only `N` divisible by vector width and declare victory.

### 27.2. Random Gathers Differ From Contiguous Loads

SIMD thrives on contiguous loads, whereas gathering random scattered addresses has very different tradeoffs. If production traverses graphs by ID, benchmarking a linear `float[]` scan tests the wrong kernel.

### 27.3. Floating-Point Differences Are a Separate Contract Issue

For `double`, changing addition order yields bitwise-different results since floating-point arithmetic is not strictly associative.

Choose explicitly:

- Bitwise reproducibility for replay/hashing.
- Fixed reduction trees if deterministic outputs are required.
- Justified absolute/relative tolerances when approximate math is allowed.
- Exact integers/decimals where rounding rules forbid float drift.

Never use "SoA/SIMD is faster" to excuse breaking numeric contracts.

## 28. Batch Processing: Small `N` Can Hide Fixed Overhead

A batch has fixed overhead `F` and per-item cost `c`:

\[
T(B)\approx F + Bc
\]

\[
T(B)/B \approx F/B+c
\]

Larger batches amortize `F` across more items, while item-level latency suffers **batch-accumulation wait time**, queueing, and retries.

### 28.1. Distinct Benchmark Scopes

**Batch kernel benchmark:**

```text
pre-assembled batches
measure transform per batch
```

**Pipeline benchmark:**

```text
input arrives -> wait/flush -> transform
-> serialize -> commit -> acknowledge
```

Name them separately. A batch size winning kernel throughput can fail item `P99` latency.

### 28.2. Batch Size Is Not Just Item Count

1,000 items could weigh 1 MiB or 500 MiB depending on item size.

Sweep:

```text
maxItems
maxBytes
maxWait
in-flight batches
item size distribution
```

If production handles large payloads, benchmarking tiny records hides peak memory and GC pressure.

### 28.3. Retries and Partial Failures

If a 10,000-item batch retries wholesale when one item fails, error-free benchmark throughput is overly optimistic.

Benchmark with realistic failure rates/distributions, verifying idempotency, partial success, and checkpointing before comparing speed.

### 28.4. Two Points Cannot Find an "Optimum"

64 beating 16 does not prove 1024 beats 64. Crossing cache limits, memory pressure, or lock hold times creates performance cliffs.

**Sweep a range bracketing real workloads**, not two convenient sizes.

## 29. Concurrency: Access Patterns Change With Multiple Workers

One thread scanning an SoA array prefetches cleanly. Multiple workers can:

- Contend for LLC and memory bandwidth.
- Write adjacent cache lines (false sharing).
- Contend on locks, atomics, or allocators.
- Keep multiple datasets hot simultaneously.
- Lower CPU turbo clocks.
- Increase GC or native allocations.
- Build up queue backlogs.

### 29.1. More Threads Does Not Mean Equal Work per Thread

16 workers scanning **the exact same 100 rows** behave nothing like 16 workers scanning **16 disjoint shards of 10 million rows**.

Record:

```text
shared data vs partitioned data
total unique working set
threads per core
read/write ratio
access overlap
hot-key distribution
```

### 29.2. Throughput/Latency Curve

A **hypothetical** dataset:

| Workers | Throughput (records/s) | P99 Item Latency | Notes |
| ---: | ---: | ---: | --- |
| 1 | 10,000 | 10 ms | Minimal contention |
| 2 | 19,000 | 12 ms | Scaling well |
| 4 | 32,000 | 35 ms | Queues/locks start growing |
| 8 | 30,000 | 150 ms | Saturation / contention |

Why does throughput drop past a point? Never blame false sharing blindly; measure CPU, locks, GC, queues, and memory bandwidth.

### 29.3. Correctness Still Precedes Speed

If parallel summation loses updates or skips entities, high throughput means nothing.

Assert:

```text
every entity visited exactly as required
no duplicate work unless specified
same final result / allowed numeric tolerance
no cross-entity corruption
bounded retries
```

Benchmarks checking only elapsed time can celebrate a broken bug.

## 30. Warm Data Can Introduce Carryover Bias

In paired benchmarks:

```text
Block 1: AoS -> SoA
```

AoS running first can warm cache lines, JIT paths, or CPU clocks for SoA. Conversely, SoA can evict AoS's cache lines in `BA` blocks.

### 30.1. Counterbalancing Helps, Not Eliminates

Alternating `AB/BA` balances order effects without proving carryover is zero.

Inspect separately:

```text
AoS time when run first
AoS time when run second
SoA time when run first
SoA time when run second
```

If a layout wins *only* when running second, investigate further.

### 30.2. When to Isolate in Separate Forks?

Separating cases into distinct JVM forks cuts JIT profile and heap carryover from rival variants. In exchange, separate forks lack paired temporal noise cancellation.

No single recipe answers every question; **document the method, check for bias, and bound claims**.

### 30.3. Initializing Data in the Same Process Can Make Benchmarks "Too Hot"

Allocating arrays right before timing leaves parts of them warm in CPU cache. That mimics load-once-query-often services, yet overestimates systems continuously streaming fresh data from disk or network.

### 30.4. Do Not Treat Changing Seeds as "Cooling Caches"

Changing seeds while reusing the same arrays still touches the exact same memory addresses/cache lines. Allocating fresh arrays adds allocation/GC noise. Design data lifetimes intentionally instead of equating "different numbers" with "cold cache."

## 31. P95/P99 and Load-Pattern Mistakes

A `ns/full-scan` kernel timing tells you nothing about request `P99` latency under queues, I/O, and deadlines.

### 31.1. Closed-Loop Load and Coordinated Omission

A load generator:

```text
send request
wait for response
send next request
```

sends **fewer requests as the service slows down**, hiding queuing delay that real open-loop traffic experiences when arrivals continue independently of completions.

Use **open-loop arrival patterns** where appropriate with strict safety caps; report offered rate, achieved rate, and in-flight counts.

### 31.2. Successes vs. Timeouts

Recording only successful completions drops the 5% timed-out requests from histograms, making the remaining `P99` look artificially clean.

Report:

```text
completed success
error rate
timeout rate
dropped/rejected rate
queue depth
in-flight requests
latency distribution by valid outcome
```

### 31.3. Percentiles of Window Averages

Section 17 times average duration per window. Taking `P95` of window averages **is not the `P95` of individual scans**, much less request `P99`.

For request-level `P99`, measure individual request latencies in a proper harness with sufficient tail samples.

### 31.4. Never Average `P99` Across Multiple Nodes

Two servers each have their own `P99`; averaging those two numbers does not equal the combined traffic's `P99`. Aggregate raw observations or mergeable histograms weighted by request volume under identical definitions.

## 32. Statistical Analysis: Never Treat Loop Iterations as Independent Samples

One measurement sample:

```text
200 scans inside one window
```

yields one elapsed duration and one `ns/scan` average. All 200 scans **shared the same JVM, cache, clock, and CPU state**, so they are not 200 independent observations of effect size.

### 32.1. Mean and Median

Arithmetic mean:

\[
\bar x=\frac{1}{n}\sum x_i
\]

Median marks the 50th percentile. With GC/OS outliers, mean and median diverge; report both as appropriate.

### 32.2. Standard Deviation and Uncertainty

Sample standard deviation:

\[
s=\sqrt{\frac{\sum_i(x_i-\bar x)^2}{n-1}}
\]

describes sample spread. Confidence intervals for means or log-speedups require **independence assumptions matching the unit of replication**—never automatically valid merely by computing `s`.

### 32.3. Paired Log-Ratios

For positive timings:

\[
d_i=\ln(T_{\mathrm{AoS},i}/T_{\mathrm{SoA},i})
\]

\[
G=e^{\bar d}
\]

Because paired blocks within one JVM correlate thermally/JIT-wise, naive independent `t`-intervals can be overly narrow. Prefer **fork-level summaries**, hierarchical models, or block/fork bootstrapping where appropriate; no one formula fits all setups blindly.

### 32.4. Never Substitute "`p < 0.05`" for Effect Size

A 0.2% difference with tiny variance can be statistically significant yet have zero engineering value.

Define gates upfront:

```text
Minimum meaningful speedup: e.g. 1.10x
Maximum allowed P99 regression: 0%
Maximum peak memory: 512 MiB
Correctness: exact or specified tolerance
```

These are example contracts; real thresholds belong to product requirements.

### 32.5. Never Delete Slow Samples Because They "Look Wrong"

An outlier might be a real GC pause, OS preemption, huge input, or retry storm. If it reflects real traffic, deleting it hides SLA risk.

Keep raw samples, timestamps, and event logs; apply **pre-registered, evidence-based** outlier rules, never trimming to favor one candidate.

## 33. Investigation Workflow When Benchmarks Misbehave

### 33.1. Scenario A — Rankings Flip as `N` Grows

```text
small N: AoS wins
large N: SoA wins
```

Check:

1. Same algorithm and read count?
2. Data fits cache at small `N`, spills at large `N`?
3. Different JIT inlining or loop shapes?
4. Different GC, object count, and heap placement?
5. Included conversion, indexing, and peak memory?
6. Reproducible across multiple JVM forks?

**Never assume "it's cache" automatically.** Treat it as a hypothesis requiring profiling or hardware counters to explain mechanism.

### 33.2. Scenario B — First Run Is Very Slow

```text
first operation = 100 ms
later operation = 3 ms
```

Check:

- Class loading / static init?
- JIT compilation?
- Data allocation / index build?
- Disk / OS page cache cold read?
- First-touch / GC / CPU ramp-up?
- Does the real product care about cold start or steady state?

For a short-lived CLI, first-run latency may be **the primary metric**, never something to throw away.

### 33.3. Scenario C — Sequential Fast, Random Slow

Check:

- Identical ID sets and read counts?
- Random permutation vs. random with replacement?
- Index-array overhead included equally in A and B?
- Heap scatter of object references?
- Production hot-key skew?
- Data-dependent pointer chasing?
- Hardware evidence of cache/TLB misses or prefetch stalls?

Do not switch access order just to make numbers prettier; match your API.

### 33.4. Scenario D — Fast in JMH, Unchanged in Service

Check:

- What percentage of end-to-end time is the kernel?
- Conversion, serialization, or DB I/O overhead?
- Batch wait, locks, queues, or GC changes?
- Did P99, error rates, or concurrency shift?
- Does another stage dominate (Amdahl)?
- Do JMH inputs match real traffic?

If the kernel is 5% of service latency, doubling kernel speed barely moves the needle. Never ship solely on a hot-loop speedup.

### 33.5. Scenario E — Narrow CIs, Wrong in Production

Ask:

- Were samples truly independent?
- Did you repeat the exact same tiny input?
- Does workload match request mix, payloads, and tails?
- Selection bias from reporting only winning `N`/patterns?
- Silent semantic shifts like stale caches or skipped validation?

**Asking the right question matters more than precise answers to the wrong question.**

## 34. Report Template for the Three Traps

A report can open with:

```yaml
experiment: aos-vs-soa-access-patterns
goal: compare one-hot-field scan
codeRevision: <record actual revision>
jdk: <record vendor and exact build>
jvmFlags: <record actual flags>
cpuOsGc: <record actual CPU/OS/GC>
datasetSeed: 20261213
datasetGeneratorVersion: 1
logicalFields: [id, hot, coldA, coldB, coldC]
sizes: [256, 16384, 262144]
accessPatterns: [SEQUENTIAL, STRIDE_67, SHUFFLED]
accessDistributionSource: synthetic / trace-derived
workloadScope: kernel-only
includesConversion: false
warmupWindows: 6
pairedBlocksPerCase: 12
order: seeded balanced AB/BA
repetitionsPerWindow: adaptive by N
statisticalUnit: paired-block (same-JVM dependence noted)
primaryMetric: ns/full-scan
correctness: exact long sums and field equality
rawSamples: <data location or artifact ID>
result: <measured, not predetermined>
limits:
  - same JVM, same machine
  - both layouts coexist in memory
  - no concurrent writes or pointer chasing
  - no end-to-end network/DB costs
```

This is a **descriptive template**: replace `<...>` placeholders with real observed data; never leave placeholders as metadata.

### 34.1. Interpretation Rules

A technical conclusion should state:

1. **What was measured:** `N`, pattern, query/update mix, warm-up.
2. **Where it ran:** JDK/CPU/GC/OS.
3. **How it ran:** operation definition, windows, forks, raw samples.
4. **Correctness:** did both variants do identical work?
5. **Effect:** size/direction, median/distribution, variability.
6. **Uncertainty:** sample limits and statistical assumptions.
7. **Applicability:** how well pattern/size match production.
8. **Decision:** deploy, investigate further, or insufficient evidence.

### 34.2. Concluding "Insufficient Data" Is Valid

Example:

> "On one JVM and machine, layout B trended faster at large `N` for sequential scans. However, sample size is small, both representations shared the heap, and production relies heavily on random lookups. Evidence is insufficient for a system-wide layout change; run trace replay, multiple forks, and service P99 tests next."

Such a conclusion is **highly valuable** because it pinpoints what resolves the remaining uncertainty.

## 35. Checklist Before Trusting Any Benchmark

When a PR claims:

> "Switching from AoS to SoA sped things up by 40%."

require answers to these questions as a **review checklist**, not an automatic rubber stamp:

| Area | Mandatory Question | Expected Evidence |
| --- | --- | --- |
| Contract | Do both implementations return identical data? | Oracle / invariant tests |
| Dataset | Are `N` and footprint representative? | Distributions, size matrix |
| Fields | Are the same required fields stored and processed? | Schema comparison |
| Access | Do sequential, random, joins, writes match? | Trace / workload definition |
| Warm-up | Measuring cold start or steady state? | Phases, JVM flags |
| Config | Identical JDK, GC, CPU, flags? | Environment manifest |
| Units | Does "op" mean scan, record, or request? | Metric definition |
| Setup | Included conversion/parse/index where real? | Scope diagram |
| Repeats | Enough windows/forks to show variance? | Raw samples |
| Order | Balanced `AB/BA` or order control explicit? | Block logs |
| Noise | JIT/GC/thermal/OS interference checked? | Logs/profilers as needed |
| Tail | Measured `P95`/`P99`, errors/timeouts? | End-to-end histograms |
| Concurrency | Shared/hot-key contention realistic? | Load/worker matrix |
| Memory | Heap, native, and peak memory reported? | Memory metrics |
| Math | Did SIMD/reduction alter semantics? | Numeric oracle/tolerance |
| Decision | Does gain beat practical threshold? | Effect size + uncertainty |

### 35.1. Three-Question Quick Triage

**Question 1 — Where is the data?**

```text
L1/L2/LLC?
RAM/NUMA?
DB buffer pool?
Disk/network?
```

Do not guess exact cache levels from `N`; understand working-set regimes and profile when analyzing hardware behavior.

**Question 2 — What state is the JVM in?**

```text
cold launch?
first-use?
warm code + hot data?
warm code + new data?
long-running heap/GC pressure?
```

**Question 3 — How does the CPU touch the data?**

```text
sequential?
stride?
random permutation?
random with replacement?
pointer chasing?
hot-key skew?
mixed reads/writes?
```

If any of the three lacks an answer, any "X is faster than Y" claim needs explicit conditions attached.

### 35.2. Stop Rules for Broken Experiments

Halt data collection and fix first when:

- The candidate skips data the baseline processes.
- Variants violate contract equivalence.
- The benchmark evaluates an input-independent constant.
- Access order differs in a pure layout test.
- Clocks or operation denominators are mis-scoped.
- `N` is too small to clear setup/clock noise floors.
- One path reads a stale cache while the other reads authoritative state under a strict freshness contract.

Fix semantics and scope first; running 10,000 more trials never rescues an unfair benchmark.

## 36. Common Pitfalls

**1 — Using `N=10` to predict millions of entities.** Working sets and algorithms sit in completely different regimes.

**2 — Testing only one `N`.** Misses cliffs from caches, allocations, and complexity.

**3 — Treating total dataset size as working set.** Hot subsets radically alter cache reuse.

**4 — Guessing L1/L2/DRAM solely from `N`.** Ignores footprint, hardware cache details, and access traces.

**5 — Using all-zero data.** Branches, caches, and JIT see unrepresentative patterns.

**6 — Using compile-time-constant inputs with unobserved outputs.** Invites dead-code elimination and constant folding.

**7 — Wrapping `nanoTime()` around a single tiny op.** Clock overhead dominates.

**8 — Treating one million iterations in one window as one million independent samples.** Pseudoreplication.

**9 — Hitting the same few rows 1 million times and calling it random production load.** Artificially overheats data.

**10 — Measuring immediately on JVM launch and claiming steady state.** Mixes startup and JIT.

**11 — Hardcoding "3 warm-up runs" for every workload.** Lacks evidence.

**12 — Warming up sequentially, measuring randomly.** Wrong paths/states warmed.

**13 — Over-warming to hide cold start when the product runs for seconds.** Measures the wrong business scope.

**14 — Treating a fresh JVM as an absolute CPU-cache flush.** Cache and OS page states vary.

**15 — Calling `System.gc()` before every sample to "stabilize."** Distorts workloads without guaranteeing desired states.

**16 — Assuming changing seed flushes caches.** Different numbers in the same array reuse identical addresses.

**17 — Benchmarking sequential scans when production does random ID lookups.** Misses indirection and index cost.

**18 — Benchmarking random when production scans linearly.** Undervalues locality.

**19 — Confusing random permutation with random-with-replacement.** Different temporal locality.

**20 — Stride-sampling `1/K` elements and claiming an `N`-element scan.** Unequal work.

**21 — Equating pointer chasing with random indexed loads.** Different memory dependencies.

**22 — Giving SoA 1 field and AoS 10 fields and calling it a pure memory speedup.** Unequal logical representation.

**23 — Using different seeds across variants.** Different inputs.

**24 — Comparing `int` sums to `double` sums without noting semantic changes.** Both speed and results differ.

**25 — Skipping index-permutation validation.** Risks duplicates or dropped records.

**26 — Iterating a `HashMap` and calling it a sequential SoA scan.** Different physical access pattern.

**27 — Benchmarking only primary-key lookups when production runs JOINs and GROUP BYs.** Wrong query plans.

**28 — Repeating one ID in DB benchmarks.** Overstates buffer-pool/hot-key hit rates.

**29 — Never checking query plans at large `N`.** Might test a completely different algorithm.

**30 — Benchmarking ECS with one archetype when production has hundreds.** Ignores sparsity and fragmentation.

**31 — Testing SIMD only at multiples of vector width.** Misses tail/remainder bugs.

**32 — Benchmarking SIMD with contiguous loads when production gathers randomly.** Different memory behavior.

**33 — Calling optimized float reductions "correct" without tolerance/replay checks.** Math may breach contracts.

**34 — Measuring batch throughput without accumulation waits and item `P99`.** Ignores latency.

**35 — Extrapolating 1 worker to 32 workers.** Ignores caches, memory bandwidth, and lock contention.

**36 — Changing `N`, pattern, JDK, and workers simultaneously between A and B.** Confounded causes.

**37 — Running A before B in every pair.** Order and carryover bias.

**38 — Deleting slow samples as "outliers."** Can erase real GC and tail risks.

**39 — Cherry-picking the fastest run and discarding slow ones.** Selection bias.

**40 — Reporting medians alone with no raw samples or spread.** Hides drift and outliers.

**41 — Treating 12 blocks in one JVM as 12 independent cross-machine runs.** Wrong inference unit.

**42 — Substituting small p-values for practical effect size.** Ignores SLAs and costs.

**43 — Expecting JMH to invent representative workloads.** JMH handles measurement mechanics, not workload validity.

**44 — Treating `@Fork(3)` as proof across all CPUs/JDKs.** Unverified external validity.

**45 — Computing `P99` from window averages and calling it request `P99`.** Wrong distribution.

**46 — Dropping errors/timeouts from latency histograms.** Survivorship bias.

**47 — Using closed-loop load without accounting for coordinated omission.** Hides queuing latency.

**48 — Omitting setup/conversion costs that production actually pays.** Overstates end-to-end speed.

**49 — Charging conversion to baseline while giving it free to candidate.** Unfair scope.

**50 — Optimizing a hot kernel while DB I/O dominates latency.** Fixes the wrong bottleneck.

**51 — Measuring post-GC heap while ignoring native/direct buffers and in-flight peaks.** Wrong memory budget.

**52 — Claiming "30% faster" without stating `N`, pattern, JDK, and statistical unit.** Unreproducible.

**53 — Re-running benchmarks until the desired winner appears.** Invalid stopping/selection bias.

**54 — Skipping correctness checks after changing layout/partitioning.** May reward bug-ridden fast paths.

**55 — Declaring SoA, AoS, or ECS universally fastest.** The right choice always depends on access pattern and workload.

## 37. Practice Exercises

### 37.1. Exercise 1 — Identify Three Traps in One Report

An author reports:

> "I created 50 objects, called the method once right after launching the JVM, and read every field sequentially. The new approach is 25% faster, so production servers will definitely be 25% faster."

Analyze:

1. Is dataset size representative?
2. Is this measuring cold or warm execution?
3. Does the access pattern fit a server doing random single-ID lookups?
4. Which metadata is missing?
5. Design a corrected experiment matrix.

### 37.2. Exercise 2 — Calculate Payload Footprint

`N=1,000,000` entities with five `int` columns.

1. Compute SoA payload bytes via \(20N\).
2. Convert to MiB (`1 MiB = 2^20 bytes`).
3. Why is that less than actual heap footprint?
4. Why does Java AoS `Row[]` carry reference/object overhead?
5. Why can you not guarantee it fits in LLC without knowing the machine?

### 37.3. Exercise 3 — Dataset Size vs. Working Set

A service holds 10 million records; 1% receive 80% of lookups.

1. How does total dataset size differ from the hot working set?
2. In which direction can a uniform-random benchmark skew?
3. In which direction can a single-key benchmark skew?
4. How would you simulate Zipf-like or measured hot-key distributions?
5. What changes if hot keys rotate every minute?

### 37.4. Exercise 4 — Verify a Stride Permutation

For `N=256`, use:

```text
index(i) = (i * 67) mod 256
```

1. Explain why 67 and 256 are coprime.
2. Why is every index visited exactly once?
3. Change stride to 64; how many distinct indices are visited?
4. Why is repeating a subset of indices invalid for comparing full-scan work?
5. Compare cache effects of uniform stride vs. random permutation.

### 37.5. Exercise 5 — Compile and Run Java 17

With `SmallDataWarmupPatternDemo.java`:

1. Compile with JDK 17.
2. Save raw samples and JVM metadata.
3. Compare geometric speedup at `N=256` vs. `N=262144`.
4. At fixed `N`, compare `SEQUENTIAL`, `STRIDE_67`, and `SHUFFLED`.
5. Observe whether effects flip direction.
6. Explain why 12 blocks in one JVM are not 12 independent forks.
7. Run across multiple JVM processes and note run-to-run differences.

### 37.6. Exercise 6 — Wrong Sample Units

One window runs 500 scans; each scan visits 20,000 entities.

1. How many entity visits occurred?
2. How many window observations occurred?
3. Why can you not compute CIs assuming `n=10,000,000` independent samples?
4. With 20 blocks across 5 JVM forks, what sample level fits run-to-run inference?
5. When are block bootstraps or hierarchical analyses needed?

### 37.7. Exercise 7 — Distinguish Cold States

Consider three measurements:

```text
A. Fresh JVM and first request.
B. Warm JVM, dataset freshly loaded into RAM.
C. Warm JVM, same dataset repeated 10,000 times.
```

1. Which includes JIT startup?
2. Which has hotter data?
3. Does any guarantee DRAM-cold state?
4. For a single-run CLI that exits immediately, which fits?
5. For a long-lived server, what else must be measured?

### 37.8. Exercise 8 — JMH Parameter Matrix

Extend `AccessPatternJmh`:

1. Add `N=1,048,576` if RAM permits.
2. Add a strided access pattern.
3. Keep cold fields in SoA for fair footprint comparisons.
4. Add a correctness oracle in setup/separate tests.
5. Run multiple forks and archive raw outputs.
6. Explain why real request `P99` cannot be deduced from `AverageTime`.

### 37.9. Exercise 9 — SoA Conversion Break-Even

A pipeline:

```text
AoS scan = 5 ms
SoA scan = 2 ms
Convert = 18 ms
```

1. Total time for 1 scan?
2. Total time for 5 scans?
3. Minimum `K` for SoA to win under this model?
4. How does cost change if data is natively stored in SoA?
5. If conversion raises peak memory, what extra metric enters the decision?

### 37.10. Exercise 10 — Trace Replay

An endpoint sees:

```text
80% sequential
15% random lookup
5% updates
```

Design a synthetic trace/replay:

1. Use the same logical dataset and seed.
2. Generate 100,000 operations matching the mix.
3. Define distinct ID counts and skew explicitly.
4. Measure each operation type and the combined pipeline.
5. Verify outputs and invariants.
6. Vary hot-key distribution and observe effects.

### 37.11. Exercise 11 — Graph Traversal

A benchmark runs:

```text
sum over values[] sequentially
```

while the real app runs:

```text
startId -> nextId -> nextId -> ...
```

1. Contrast independent random indexing vs. pointer chasing.
2. Why does a dependent load chain curb memory-level parallelism?
3. Write an oracle checking step counts and outputs.
4. Choose representative `N` and graph topologies.
5. If graphs can contain cycles, what stopping rule is needed?
6. Why do sequential benchmarks overestimate SoA scans relative to traversals?

### 37.12. Exercise 12 — Multi-Archetype ECS

A world has:

```text
500,000 entities
80 archetypes
Position on 95% of entities
Velocity on 60% of entities
Health on 70% of entities
```

1. Why is benchmarking all entities having all three components skewed?
2. Define query `Position && Velocity`.
3. Contrast scan metrics vs. archetype migration metrics.
4. Test `ID-to-slot` integrity after swap-remove.
5. Measure the effect of growing archetype count while holding total entities constant.

### 37.13. Exercise 13 — SIMD and Remainders

Given hypothetical vector width 8:

```text
N = 3, 8, 9, 15, 16, 17, 1,000,003
```

1. Which cases have tails?
2. Write a scalar oracle.
3. If using `double`, choose an equality contract.
4. Why is benchmarking only `N=16` insufficient?
5. Why must gather patterns be tested separately from contiguous loads?

### 37.14. Exercise 14 — Batch Size and P99

Test `maxItems` at 16, 64, 256, 1024.

1. Measure records/s.
2. Measure per-item wait time and `P99`.
3. Bound `maxBytes`, `maxWait`, and in-flight batches.
4. Test both tiny and large item sizes.
5. Inject partial failures and retries.
6. Explain why the highest-throughput batch size can still violate latency SLAs.

### 37.15. Exercise 15 — Database Benchmarks

A system has 10 million lessons and index `(course_id, position)`.

1. Compare point lookups by lesson ID against ordered course lookups.
2. Use realistic `course_id` distributions.
3. Distinguish hot vs. cold DB buffer pools.
4. Inspect query plans and row counts.
5. Add a `JOIN` to `enrollments`.
6. If the candidate queries a stale cache, lock down freshness contracts before comparing.

### 37.16. Exercise 16 — Load and Coordinated Omission

A closed-loop generator sends the next request only after the prior response finishes.

1. When the service slows down, how does offered request rate change?
2. How does this mask queuing latency?
3. How does an open-loop test differ?
4. How should errors, timeouts, in-flight requests, and queue depth be reported?
5. Why bound overload in staging environments?

### 37.17. Exercise 17 — Reading Conditional Results

**Hypothetical** report:

```text
Small N sequential:  AoS speedup 1.05x
Large N sequential:  SoA speedup 1.30x
Large N shuffled:    SoA speedup 1.02x
End-to-end service:  P99 unchanged
```

1. Can you conclude SoA is always faster?
2. If production is 90% shuffled lookups, how does the decision change?
3. If conversion takes 5 ms/request, what must be re-measured?
4. List at least three reasons service `P99` did not improve.
5. Write a 3–4 sentence conclusion without fabricating certainty.

### 37.18. Exercise 18 — Build a Benchmark Review Checklist

A pull request claims "70% faster optimization."

Require the author to supply:

- Correctness/invariant proof via tests.
- Dataset sizes / working sets.
- Access distributions.
- Warm-up / cold-start scope.
- Operation definition.
- Raw samples / forks / AB-BA logs.
- JDK/GC/CPU metadata.
- Conversion/index and memory costs.
- `P95`/`P99`/error rates if service-facing.
- Scope limits and rollout thresholds.

Score as `ACCEPT`, `INCONCLUSIVE`, or `REJECT`, and explain when extra measurements are required.

## 38. Self-Check Questions

1. Why can a 100-entity microbenchmark fail to represent one million entities?
2. How do dataset size and working-set size differ?
3. Do L1/L2/LLC caches have identical fixed capacities across all CPUs?
4. Why can Java AoS consist of scattered object references rather than packed structs?
5. Why is giving SoA only the hot field while AoS keeps all fields an unfair comparison?
6. What can small datasets hide about pointer chasing?
7. Why can small-`N` loops measure mostly overhead?
8. Must steady-state benchmarks account for JIT warm-up?
9. When must cold-start stay inside the primary metric?
10. How do cold process, cold CPU cache, and cold OS page cache differ?
11. Does a fresh JVM guarantee all caches are cold?
12. Why is `System.gc()` not a CPU-cache clearing tool?
13. Why does warming up sequentially not ensure random paths are warm?
14. How does "warm code + new data" differ from "warm code + hot data"?
15. Which memory mechanisms favor sequential scans?
16. Is a random permutation identical to random-with-replacement?
17. How does hot-key skew alter the effective working set?
18. How does a full strided permutation differ from sparse sampling?
19. Why does stride 67 hit all 256 slots while stride 64 does not?
20. How do random indexed loads differ from pointer chasing in dependencies?
21. Why is an identical `N` insufficient to prove two algorithms do equal work?
22. Why does exact `long` math avoid floating-point ordering noise?
23. When must `long` overflow still be checked?
24. Does a `volatile` sink guarantee zero JIT elimination?
25. What is wrong with wrapping `System.nanoTime()` around a single read?
26. Why do multiple scans inside one timed window yield only one observation?
27. Why can multiple windows inside the same JVM be correlated?
28. When are multiple JVM forks required?
29. Which bias does balancing `AB/BA` reduce?
30. Why does `AB/BA` not completely remove cache carryover?
31. How is geometric speedup across paired ratios calculated?
32. When `time_A / time_B > 1`, which variant ran faster?
33. Does JMH automatically choose production-representative workloads?
34. Which costs does `@Setup(Level.Trial)` exclude from timing?
35. Does `Mode.AverageTime` give real request `P99`?
36. Why can a faster kernel fail to improve total service performance?
37. How does layout conversion cost affect the break-even point?
38. Why do DB index lookups and ordered range scans need separate benchmarks?
39. Why can 100 rows trigger a different query plan than 10 million rows?
40. How can ECS lose advantages as archetype count and churn climb?
41. Does SIMD at `N=vectorWidth` represent non-divisible `N`?
42. Does random gather match the memory behavior of contiguous loads?
43. Why can large batches raise throughput while hurting `P99`?
44. Can a single-threaded benchmark predict 16-thread scaling?
45. How does dropping timeouts from histograms skew conclusions?
46. What is coordinated omission?
47. Why can you not average `P99` across two servers?
48. When is trace replay useful, and how must trace data be protected?
49. What conditions are required to call a benchmark reproducible?
50. When speedups vary with `N` and pattern, how must conclusions be phrased?

## 39. Summary

**Benchmarking with too-small data, insufficient warm-up, or wrong access patterns** are three pervasive ways benchmarks answer the wrong question. Tiny datasets fail to create realistic working sets and memory pressure; measuring right at startup mixes JIT/class loading/first-touch with steady state; and clean sequential scans misrepresent random ID lookups, joins, ECS churn, or batched concurrent workloads in production.

Trustworthy measurement starts from **data contracts and access behavior**: cardinality, field projection, hot-key skew, read/write ratio, ownership, update/query boundaries, and correctness. Next, build a matrix of **size × pattern × warm-up state**, verify AoS and SoA perform identical work, log paired samples alongside JVM/CPU conditions, and expand to multi-fork JMH and end-to-end load tests before making major commitments.

In **Data Oriented Programming**, locality, SoA, ECS, batching, and SIMD are tools chosen **according to how data is actually used**—never guaranteed universal winners. Whenever speed rises while outputs shift, error rates climb, `P99` degrades, or extra conversion/memory costs appear, the optimization is unproven. **Performance claims are credible only when dataset size, runtime state, access pattern, and scope boundaries are all right and explicitly stated.**
