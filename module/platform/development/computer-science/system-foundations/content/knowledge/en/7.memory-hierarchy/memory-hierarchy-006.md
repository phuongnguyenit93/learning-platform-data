# Multi-Level Caches and Average Memory Access Time

In the **Computer Science System Foundations** module, the memory hierarchy explains why a CPU can process some data very quickly yet must wait a long time when data resides in RAM. CPUs typically have multiple cache levels such as L1, L2, and L3/LLC (*Last-Level Cache*). These levels hold copies of cache lines that were recently accessed or are likely to be reused soon. On a cache hit, the CPU retrieves data from the corresponding cache level; on a miss, the request is looked up in a lower level and may eventually reach DRAM.

**Average Memory Access Time (AMAT)** is a model for estimating mean memory access latency, combining hit time, miss rate, and miss penalty. The formula helps quantify the benefit of multi-level caches, though you must correctly distinguish *local miss rate* from *global miss rate*. AMAT also captures only part of performance: modern CPUs can overlap multiple accesses, use prefetching, out-of-order execution, and multiple memory channels, so actual runtime also depends on memory-level parallelism and bandwidth.

## Learning Objectives

After this lesson, learners can:

- Explain temporal and spatial locality, and why caches exploit these two properties.
- Describe the roles of L1, L2, L3/LLC and the relationship between cache and DRAM.
- Explain cache line, tag, index, offset, set, and associativity.
- Distinguish cache hit, cache miss, hit time, and miss penalty.
- Identify compulsory, capacity, conflict, and coherence misses.
- Compute AMAT for single-level and multi-level caches using local miss rates.
- Convert local miss rates to global miss rates when needed.
- Explain the impact of cache misses on CPI and runtime.
- Describe write-through, write-back, write-allocate, and cache coherence.
- Recognize false sharing and the effects of sequential, strided, and pointer-chasing accesses.
- Measure cache references/misses with hardware tools and interpret measurement limitations.

## 1. Why Are Multi-Level Caches Needed?

A CPU can execute many operations in one or a few cycles, whereas DRAM access usually requires significantly more cycles. If the CPU had to wait for DRAM on every read/write, the pipeline would frequently stall and compute capacity would be wasted.

Caches place a small amount of low-latency SRAM close to the CPU core to keep data and instructions likely to be accessed again. Because SRAM is fast yet consumes more chip area and cost than DRAM, systems use multiple levels:

- **L1 cache:** small and very fast, typically private to each core; many CPUs split L1 instruction cache and L1 data cache.
- **L2 cache:** larger than L1 and typically slower; may be private per core or organized per core cluster.
- **L3/LLC:** typically larger and often shared across multiple cores; details depend on microarchitecture.
- **DRAM:** much larger capacity, but higher latency than on-chip caches.

```mermaid
flowchart TD
    CPU[CPU Core] --> L1[L1 Instruction / Data]
    L1 -->|Miss| L2[L2 Cache]
    L2 -->|Miss| L3[L3 / Last-Level Cache]
    L3 -->|Miss| RAM[DRAM]
    RAM -->|Fill cache line| L3
    L3 -->|Fill cache line| L2
    L2 -->|Fill cache line| L1
```

This diagram shows a general data lookup path. Some processors have no L3, share the LLC per tile, or include victim/exclusive caches. Caches can be inclusive, exclusive, or non-inclusive; do not assume every CPU is organized identically.

### Cache Hit and Cache Miss

- **Cache hit:** required data is present in the cache level being checked; the CPU can proceed with that level's latency.
- **Cache miss:** data is absent from the level being checked; the request must be served from a lower level or DRAM.
- **Hit time:** time needed to check the cache level and deliver data on a hit.
- **Miss penalty:** additional cost on a miss, including looking up lower levels, transferring the cache line, updating caches, and related overhead.

With multi-level caches, an L1 miss does not necessarily mean accessing DRAM. L2 or L3 can satisfy the request at much lower cost.

## 2. Locality: Why Caches Can Predict Data

Caches are effective because programs generally exhibit **locality**:

### Temporal Locality

Recently accessed data or instructions are likely to be accessed again soon. Example:

```c
for (int i = 0; i < 1000000; i++) {
    sum += counter;
}
```

The variable `counter` is used repeatedly; after the first access, the data can remain in cache.

### Spatial Locality

When an address is accessed, nearby addresses are likely to be accessed soon. Example: contiguous array traversal:

```c
for (size_t i = 0; i < n; i++) {
    sum += array[i];
}
```

Caches typically load in **cache lines**, not a single byte. When one element is loaded, neighboring elements in the same line are also present.

### Sequential Access and Pointer Chasing

Traversing a contiguous array exploits spatial locality and is usually easy for the hardware prefetcher to predict. Conversely, pointer chasing follows an address stored inside the current node:

```c
node = node->next;
```

The next address is known only after reading the current node. This dependency chain limits the CPU's ability to overlap multiple memory accesses and can create high latency if nodes are scattered.

Locality is a property of the workload and data layout, not a guarantee that the cache will always hit. A program with a working set larger than the cache or with random accesses can suffer a high miss rate.

## 3. Cache Lines and Address Structure

Caches exchange data in units of **cache lines**. A common size on many modern desktop/server CPUs is 64 bytes, though you must verify the specific architecture rather than treating this as a universal constant.

Conceptually, an address is split into parts:

- **Block/byte offset:** selects the byte within the cache line.
- **Index:** selects the set in the cache.
- **Tag:** verifies whether the stored line matches the requested address block.

For example, suppose a data cache has 32 KiB capacity, 64-byte cache lines, and 8-way set associativity:

\[
\text{Number of sets} = \frac{32\times 1024}{64\times 8}=64
\]

Therefore:

- Offset requires \(\log_2 64=6\) bits.
- Index requires \(\log_2 64=6\) bits.
- Remaining bits serve as the tag according to the physical address width implemented by the cache.

```text
|              Tag              | Index | Offset |
|     identifies block          | set   | byte   |
```

The CPU looks up the set by index, compares the tags of the ways in that set, and checks the valid bit and appropriate permissions. If a tag matches and the line is valid, the access is a hit.

## 4. Direct-Mapped, Set-Associative, and Fully Associative

**Associativity** determines how many locations in the cache a memory block can occupy.

| Organization | Where a Block Can Go | Trade-Offs |
|---|---|---|
| Direct-mapped | Exactly one line in the corresponding set | Simple, fast, but prone to conflict misses |
| N-way set-associative | Any one of N ways in the set | Reduces conflict misses, requires selecting a replacement way |
| Fully associative | Any line in the cache | Most flexible, more complex search/implementation |

When a set is full and a new block must be loaded, the cache must pick a line to replace. Policies may include pseudo-LRU, tree-PLRU, random, or microarchitecture-specific policies. Do not assume CPUs always use exact LRU.

### Conflict Miss Example

If two data regions have addresses mapping to the same set in a direct-mapped cache, they can continuously evict each other even when the total working set is smaller than the cache capacity. Increasing associativity or changing data layout can reduce this conflict.

## 5. Types of Cache Misses

A commonly used classification is the three-miss model:

- **Compulsory/cold miss:** the first time a block is accessed; the cache cannot yet hold that data.
- **Capacity miss:** the active working set exceeds effective cache capacity, causing blocks to be evicted before reuse.
- **Conflict miss:** multiple blocks compete for the same set due to mapping, even though total data size may not exceed cache capacity.

In multicore systems there are also **coherence misses** or invalidation misses: a core loses a cache copy because another core writes to the same cache line under the coherence protocol.

Miss types help diagnose root causes. Increasing cache size can reduce capacity misses, but may not resolve conflict misses, pointer chasing, or false sharing.

## 6. Multi-Level Caches and Organization Types

Cache levels differ in capacity, latency, ownership, and inclusion relationship:

- **Private cache:** used by a single core; reduces contention and supports fast hits.
- **Shared cache:** multiple cores share the LLC; sharing data is easier, though capacity/bandwidth contention can arise.
- **Inclusive hierarchy:** the LLC holds copies of lines present in caches closer to the CPU, such as L1/L2; a line in L1/L2 is also present in the LLC.
- **Exclusive hierarchy:** a block normally resides in only one level among the cache group considered, increasing total effective capacity at the cost of moving lines between levels.
- **Non-inclusive/non-exclusive:** does not guarantee bidirectional inclusion.

Some CPUs use private L1/L2 and shared L3; other CPUs have different structures. Read microarchitecture documentation or inspect sysfs rather than inferring from cache level names.

### Inclusive Caches Can Aid Coherence

In some designs, an inclusive LLC helps track copies in core-private caches. When a line is evicted from the LLC, the system may need to invalidate child caches. However, this is an architectural choice with trade-offs; not every LLC is inclusive.

## 7. AMAT for a Single-Level Cache

**Average Memory Access Time** is the mean time for one memory access, based on hit time and miss probability.

For a single cache before DRAM:

\[
\boxed{AMAT = Hit\ Time + Miss\ Rate \times Miss\ Penalty}
\]

Where:

- `Hit Time`: time to retrieve data on a cache hit.
- `Miss Rate`: fraction of accesses that do not find data in the cache.
- `Miss Penalty`: additional time on a miss beyond the hit time already counted.

Example: hit time is 1 ns, miss rate is 5%, and miss penalty is 60 ns:

\[
AMAT = 1 + 0.05\times 60 = 4\ ns
\]

Each access takes 4 ns on average in this simple model. Not every access takes 4 ns; hits are fast, misses are slow.

### Impact of Hit Time and Miss Rate

Lowering the miss rate is not the only goal. A larger cache or higher associativity may reduce the miss rate while increasing hit time, power, or complexity. AMAT lets you evaluate both factors within the same model.

Example comparing two designs:

| Design | Hit time | Miss rate | Miss penalty | AMAT |
|---|---:|---:|---:|---:|
| A | 1 ns | 8% | 50 ns | 5 ns |
| B | 1.5 ns | 4% | 50 ns | 3.5 ns |

Design B has a higher hit time, yet its miss rate is low enough to reduce AMAT.

## 8. AMAT for Multi-Level Caches

With L1, L2, and DRAM, an access can hit in L1, miss L1 yet hit L2, or miss both and go to DRAM.

With two cache levels:

\[
AMAT = T_{L1} + MR_{L1}\times (T_{L2}+MR_{L2,local}\times P_{mem})
\]

Where:

- \(T_{L1}\): lookup and hit time at L1.
- \(MR_{L1}\): fraction of accesses missing at L1.
- \(T_{L2}\): L2 lookup time after missing L1.
- \(MR_{L2,local}\): L2 miss rate among accesses that reached L2.
- \(P_{mem}\): penalty to fetch data from DRAM, beyond the L2 lookup time.

With three cache levels:

\[
AMAT = T_{L1} + MR_{L1}\left(T_{L2}+MR_{L2,local}\left(T_{L3}+MR_{L3,local}P_{mem}\right)\right)
\]

Each miss rate in the nested expression is a **local miss rate**: the conditional miss rate over requests that reached that level.

### Three-Level AMAT Calculation Example

Assume illustrative values:

- L1 hit time: 1 ns; L1 local miss rate: 5%.
- L2 hit time: 4 ns; L2 local miss rate: 20%.
- L3 hit time: 12 ns; L3 local miss rate: 25%.
- DRAM miss penalty after L3: 80 ns.

Substituting into the formula:

\[
\begin{aligned}
AMAT &= 1 + 0.05\left(4+0.20\left(12+0.25\times80\right)\right)\\
     &= 1 + 0.05(4+0.20\times32)\\
     &= 1 + 0.05(10.4)\\
     &= 1.52\ ns
\end{aligned}
\]

These numbers are hypothetical to illustrate the math, not standard latencies of a specific CPU. On real hardware, hit times and miss penalties depend on frequency, topology, core count, cache state, NUMA, and access type.

## 9. Local Miss Rate and Global Miss Rate

This is a common pitfall when calculating AMAT.

- **L1 local miss rate:** L1 misses divided by total requests sent to L1.
- **L2 local miss rate:** L2 misses divided by requests that actually reached L2, i.e., requests that missed L1.
- **L2 global miss rate:** L2 misses divided by total initial requests at L1.

If the L1 local miss rate is 5% and the L2 local miss rate is 20%, the fraction of initial accesses reaching DRAM after missing both L1 and L2 is:

\[
MR_{global,DRAM}=0.05\times0.20=0.01=1\%
\]

Never multiply the L1 miss rate by an L2 miss rate that is already global; that multiplies the probability twice and gives the wrong result.

### Using Global Miss Rate in the Formula

Using global miss rates, it can be written by conditional penalties:

\[
AMAT = T_{L1} + MR_{L1}T_{L2} + MR_{global,L2}P_{mem}
\]

With \(MR_{global,L2}=MR_{L1}\times MR_{L2,local}\). This formula is equivalent to the nested two-level formula when quantities are defined consistently.

## 10. AMAT Is Not Total Execution Time

AMAT models the average latency of a single memory access under chosen assumptions. Modern CPUs can issue multiple requests concurrently and overlap waiting times. Thus, total stall time does not always equal miss count times miss penalty.

Contributing factors include:

- **Memory-level parallelism (MLP):** multiple independent cache misses can be in flight simultaneously; their latencies can overlap.
- **Out-of-order execution:** the CPU can execute independent instructions while waiting for data.
- **Hardware prefetching:** predicts and loads cache lines before the program requests them.
- **Write buffer:** allows the CPU to proceed past some stores without waiting for immediate writes to DRAM.
- **Memory bandwidth:** many concurrent requests can saturate bandwidth even when individual latencies stay unchanged.
- **NUMA:** access time depends on which memory node holds the page relative to the core.

Therefore, AMAT is useful for comparing designs and explaining trends, whereas actual performance evaluation requires measuring cycles, CPI, throughput, latency, and appropriate counters.

## 11. How Do Cache Misses Affect CPI?

When the CPU waits for data, the pipeline can stall. A simple model:

\[
CPI = CPI_{base}+Memory\ Stall\ Cycles\ per\ Instruction
\]

If a program averages 0.4 data accesses per instruction, the L1 miss rate is 5%, and each L1 miss causes 20 non-overlapping stall cycles, the estimated stall contribution is:

\[
0.4\times0.05\times20=0.4\ cycles/instruction
\]

If base CPI is 1.0, the simple estimated total CPI is 1.4. This example ignores instruction-cache misses, TLB misses, overlap, prefetching, and other stalls. On out-of-order CPUs, actual stall cycles can be lower than this direct product because part of the misses overlap.

## 12. Write Policies: Write-Through and Write-Back

Caches must define how CPU data writes update the cache level and lower memory.

### Write-through

On a write, the cache updates the line and forwards the write to the lower level per policy. Lower-level data is updated sooner, though this generates heavier write traffic; a write buffer often helps reduce how long the CPU waits.

### Write-back

The cache updates only the line in cache and marks it **dirty**. Data is written down to the lower level when the line is evicted or via a flush/eviction mechanism. This reduces write traffic, though it requires managing dirty bits and maintaining coherence.

### Write-allocate and no-write-allocate

- **Write-allocate:** on a store miss, load the line into cache and then update it; commonly paired with write-back.
- **No-write-allocate:** on a store miss, write to the lower level without necessarily loading the line into cache; commonly paired with write-through.

These are common pairings; not every CPU uses one fixed pair for every access type. Store buffers, non-temporal stores, and cache-control instructions can alter behavior.

## 13. Cache Coherence in Multicore Systems

When multiple cores hold copies of the same cache line, one core writing data can make copies in other cores stale. A **cache coherence** protocol coordinates line states so cores observe updates in an order consistent with the architecture's memory model.

A common illustrative protocol is MESI:

- **Modified (M):** the line exists modified only in this cache; lower memory may be stale.
- **Exclusive (E):** the line exists only in this cache and is clean relative to lower memory.
- **Shared (S):** multiple caches may hold clean copies.
- **Invalid (I):** the copy in this cache is invalid.

When a core wants to write a shared line, the system must acquire exclusive ownership and may send invalidations to other caches. Real protocols may add extra states such as MOESI or other variants.

Coherence ensures copies of the same address do not conflict under protocol rules. It does not replace memory ordering/fences: observed ordering across operations on different addresses also depends on the memory model and program synchronization.

## 14. False Sharing

**False sharing** occurs when two cores update independent variables that happen to sit on the same cache line. Even though the program does not share the same logical variable, coherence must still transfer ownership of the whole line between cores.

Example:

```c
struct Counters {
    long worker_a;
    long worker_b;
};
```

If two threads on two cores repeatedly increment `worker_a` and `worker_b`, both variables may sit on the same cache line. Back-and-forth writes cause the line to be invalidated and bounce ownership continuously, hurting performance.

One way to mitigate false sharing is placing independent data on separate cache lines, such as padding or aligning to the platform's line size. Do not hard-code a 64-byte assumption without checking the architecture; also measure before/after to verify this is a real bottleneck.

## 15. Hands-On: Locality, Working Set, and AMAT

The goal of the lab is to observe changes when working set size and access pattern vary. You can use an array traversal program or an existing benchmark and run variants:

1. **Sequential scan:** read elements in consecutive order.
2. **Strided scan:** read every 8th or 16th element.
3. **Random access:** access positions in pseudo-random order.
4. **Pointer chasing:** each node points to the next node at an unpredictable location.
5. **Small/large working set:** vary data size to fit successively in L1, L2, LLC, and then exceed LLC.

### Predictions Before Measuring

| Access Pattern | Prominent Locality | Observable Trend |
|---|---|---|
| Sequential scan | High spatial locality | Prefetcher can help; bandwidth matters |
| Strided scan | Spatial locality drops with larger stride | May waste bytes within cache lines |
| Random access | Low spatial/temporal locality | Miss rate and latency can rise |
| Pointer chasing | Sequential data dependency | Low MLP because next address depends on previous read |
| Working set fits L1/L2 | Likely hits at near levels | Lower latency once cache is warm |
| Working set exceeds LLC | More accesses must reach DRAM | Miss penalty and bandwidth become critical |

Not every result matches predictions: prefetchers, TLB, NUMA, compiler vectorization, and hardware details can shift outcomes.

### Sequential vs. Strided Loop Example

```c
uint64_t sum = 0;
for (size_t i = 0; i < count; i++) {
    sum += values[i];
}
```

Compare with:

```c
uint64_t sum = 0;
for (size_t i = 0; i < count; i += 16) {
    sum += values[i];
}
```

The second loop touches fewer elements yet may still load entire cache lines just to use a small fraction. Compare throughput in useful bytes and cache miss counts, not just total runtime, since operation counts and bytes read differ.

## 16. Measuring Cache Behavior on Linux

### Viewing Cache Configuration

```bash
lscpu
```

On Linux, cache details are also typically available under:

```bash
ls /sys/devices/system/cpu/cpu0/cache/
cat /sys/devices/system/cpu/cpu0/cache/index0/level
cat /sys/devices/system/cpu/cpu0/cache/index0/size
cat /sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size
```

The `index*` directories represent caches exposed by the kernel for that CPU; inspect `level`, `type`, `size`, `ways_of_associativity`, and `coherency_line_size` to understand the hierarchy. Other CPUs or kernels may order indices differently.

### Counting Cache References and Misses

```bash
perf stat -e cycles,instructions,cache-references,cache-misses ./benchmark
```

More detailed events can be inspected if supported by the CPU:

```bash
perf list | grep -i cache
perf stat -d ./benchmark
```

Generic `cache-references` and `cache-misses` events do not always map identically across all CPUs; they may represent a kernel-selected event subset. Specific L1/LLC events depend on CPU model and PMU permissions. Read event descriptions from `perf list` before interpreting them.

### Reducing Measurement Noise

- Run multiple trials and compare medians or distributions, not a single run.
- Warm up the program to separate startup overhead from the measured region.
- Pin the process to a suitable CPU with `taskset` if needed to reduce migration.
- Record compiler, optimization flags, CPU model, and working set size.
- Avoid running competing workloads on the same machine during measurement.
- Check NUMA placement if the machine has multiple memory nodes.
- Do not translate cache miss counters directly into access time without knowing the exact event and overlap behavior.

`valgrind --tool=cachegrind` can simulate certain cache behaviors to compare access patterns, though it is not a direct latency measurement of running hardware caches.

## 17. From Miss Rate to AMAT in Measurements

Suppose a benchmark has:

- L1 hit time estimated from microarchitecture documentation.
- L1 local miss rate measured by PMU or simulator.
- L2 hit time and local miss rate from documentation or appropriate counters.
- DRAM penalty estimated from a separate latency measurement.

You can plug these into the nested formula to estimate AMAT. Document the source of every parameter. Hardware counters generally do not directly supply every hit time or miss penalty; combine CPU documentation, latency benchmarks, and modeling.

Two-level illustrative example:

\[
T_{L1}=1\ ns,\quad MR_{L1}=0.04
\]

\[
T_{L2}=5\ ns,\quad MR_{L2,local}=0.15,\quad P_{mem}=70\ ns
\]

\[
AMAT=1+0.04(5+0.15\times70)=1.62\ ns
\]

The fraction of initial accesses reaching DRAM is:

\[
0.04\times0.15=0.006=0.6\%
\]

Most requests are served in L1 or L2, so despite a large DRAM penalty, its contribution to the average is multiplied by the probability of missing both levels.

## 18. Limitations of AMAT

AMAT is useful, yet is not a complete model for every CPU:

- L1/L2 may be looked up in parallel or sequentially depending on design; the formula must match the implementation.
- One miss can overlap with another; latencies do not add linearly for all requests.
- Prefetchers can turn demand misses into hits or generate traffic not fully captured in the basic formula.
- Write-backs, store buffers, write combining, and cache coherence make the write path differ from the read path.
- DRAM has queues and finite bandwidth; multi-core load can increase latency.
- TLB misses and page faults belong to other layers; cache AMAT does not fully cover address translation costs or page faults.
- NUMA makes DRAM timing depend on node placement and page allocation policy.

Therefore, use AMAT to understand probabilistic impact and penalties, then validate with benchmarks and appropriate counters.

## 19. Common Calculation and Measurement Mistakes

**Using global miss rate as local miss rate.** L2's miss rate over requests reaching L2 differs from the fraction over all L1 accesses. Always check the denominator before multiplying probabilities.

**Adding miss penalties of every level blindly.** An L2 hit does not pay the DRAM penalty. Multiply each downstream cost only by the probability of missing the preceding levels.

**Forgetting hit time of lower levels.** On an L1 miss, include the L2 lookup time before considering L2 miss penalty.

**Assuming cache lines are always 64 bytes.** That is a common value, but verify the specific CPU.

**Assuming a cache miss always stalls the CPU for the full penalty.** Out-of-order execution and MLP can overlap part of the wait time.

**Assuming bigger caches always make programs faster.** Hit time, bandwidth, associativity, locality, and workload all matter.

**Reading `cache-misses` as if it captured every L1/LLC miss.** Generic events depend on PMU and kernel; check their definitions.

**Comparing benchmarks with different byte or operation counts without normalization.** Sequential and strided loops perform different amounts of work; compare consistent metrics like cycles/element, bytes/s, or misses/KiB.

## 20. Cache and AMAT Analysis Workflow

1. **Identify the CPU:** record model, core count, cache sizes, line size, and topology.
2. **Characterize the workload:** data size, access pattern, read/write ratio, and thread count.
3. **Predict locality:** identify temporal/spatial locality and working set.
4. **Choose metrics:** cycles, instructions, IPC/CPI, cache references/misses, bandwidth, and latency.
5. **Measure under control:** warm up, pin CPU if needed, run multiple repetitions, and record configuration.
6. **Compute miss rates:** specify local vs. global and the denominator at each level.
7. **Compute AMAT:** use hit times and miss penalties matching the cache structure.
8. **Cross-check performance:** examine CPI, throughput, memory bandwidth, and MLP to see whether AMAT explains the results.
9. **Test changes:** improve locality, data layout, reduce false sharing, or resize the working set, then re-measure.

## Self-Check Questions

1. Why does a cache line exploit spatial locality better than loading only a single byte?
2. How is a direct-mapped cache more prone to conflict misses than a set-associative cache?
3. If the L1 local miss rate is 8% and the L2 local miss rate is 25%, what fraction of initial accesses reach DRAM?
4. Given L1 hit time 1 ns, L1 miss rate 4%, L2 hit time 5 ns, L2 local miss rate 10%, and DRAM penalty 60 ns, compute AMAT.
5. Why does L2's local miss rate use the number of requests reaching L2 as its denominator?
6. Why does a low AMAT not always guarantee high throughput?
7. Why can false sharing occur even when two threads update two different variables?
8. How does write-back differ from write-through in when lower memory levels are updated?
9. Why is pointer chasing typically poor at exploiting memory-level parallelism?
10. When using `perf`, why must you verify event definitions before interpreting cache misses?

### Answer Hints

- A cache line loads neighboring bytes, so a single miss can serve multiple nearby accesses.
- Direct-mapped has only one slot per set; set-associative gives a block multiple ways to avoid some conflicts.
- Global DRAM miss rate is \(0.08\times0.25=2\%\).
- \(AMAT=1+0.04(5+0.10\times60)=1.44\ ns\).
- L2 is only looked up on an L1 miss, so L2's local miss rate is computed over requests that reached L2.
- AMAT does not fully capture bandwidth, MLP, overlap, coherence, or scheduler effects.
- Two variables can sit on the same cache line; coherence transfers line ownership even though the logical variables differ.
- Write-through updates lower levels early; write-back keeps dirty lines and writes them down on flush/eviction.
- The next node's address depends on the data just read, making it hard to issue multiple independent requests.
- PMU events vary by CPU; generic names may not represent every cache level.

## Key Takeaways

Multi-level caches place small, fast memories between the CPU and DRAM. Temporal and spatial locality help caches retain data likely to be reused. Cache lines map to sets via tag/index/offset; associativity affects conflict misses and lookup cost. Single-level AMAT is hit time plus miss rate times miss penalty. For multiple levels, each local miss rate is multiplied by the probability of missing preceding levels; confusing local and global miss rates gives wrong results. AMAT explains latency trends, yet does not fully encompass MLP, prefetching, bandwidth, coherence, NUMA, and pipeline overlap. Combine calculations with hardware counters, controlled benchmarks, and microarchitectural knowledge to evaluate performance.
