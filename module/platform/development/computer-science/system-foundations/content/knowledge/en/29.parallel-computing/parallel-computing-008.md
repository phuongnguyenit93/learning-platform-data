# Memory Bandwidth Limits and Compute Limits

A parallel program may utilize many CPU cores or a GPU without scaling proportionally in speed. The usual reason is that compute units sit waiting for data, or memory cannot supply data fast enough. Conversely, a kernel performing many operations per byte of data may hit the compute ceiling before saturating memory bandwidth.

Two critical limits are **compute throughput** (capacity to execute operations per second) and **memory bandwidth** (volume of data movable between memory and processor per second). The **Roofline** model combines both quantities with *arithmetic intensity* to predict a kernel's performance ceiling. It helps determine whether to optimize arithmetic operations or reduce data movement.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish FLOP/s, memory bandwidth, memory latency, and throughput.
- Estimate peak compute capability from core count, frequency, SIMD width, and FMA.
- Estimate theoretical bandwidth from transfer rate and memory channel count.
- Explain why measured bandwidth is typically lower than theoretical limits.
- Compute arithmetic intensity from operation count and bytes transferred.
- Use Roofline and the ridge point to classify kernels as compute-bound or bandwidth-bound.
- Distinguish bandwidth-bound from latency-bound.
- Explain the impacts of caches, NUMA, false sharing, and memory-level parallelism.
- Analyze why scaling threads can stop improving performance once bandwidth saturates.
- Select optimization techniques such as tiling, blocking, fusion, SIMD, and data reuse.
- Measure performance using controlled benchmarks and hardware counters.
- Evaluate Roofline's limitations when dependencies, synchronization, or other system costs apply.

## 1. Two Sources of Performance Limits

A processor can execute an operation only once its operands are ready. If data resides in registers or nearby caches, supplying operands is very fast. If data must come from DRAM, the processor may wait far longer and expend substantial energy moving data.

Two questions to ask when analyzing a kernel:

- How many operations per second can the processor perform at maximum?
- How many bytes per second can the memory subsystem supply to the kernel at maximum?

Examples:

- Well-blocked matrix multiplication reuses data many times in cache; operations per DRAM byte read are high, so the kernel may be compute-bound.
- Vector addition reads many bytes and stores results while doing just a few arithmetic operations; the kernel is usually memory-bandwidth-bound.
- Traversing a linked list via pointer chasing has sequential dependencies and waits on each cache miss; DRAM bandwidth may remain unsaturated while latency dictates speed.

```mermaid
flowchart TD
    K[Parallel kernel] --> W{Primary bottleneck?}
    W -->|Many ops per byte| C[Compute-bound<br/>FLOP/s limited]
    W -->|Many bytes, few ops| B[Bandwidth-bound<br/>byte/s limited]
    W -->|Dependent accesses, hard to overlap| L[Latency-bound<br/>wait-time limited]
    C --> O1[Optimize SIMD, FMA, instruction mix]
    B --> O2[Reduce data movement, increase reuse]
    L --> O3[Improve locality, prefetch, memory-level parallelism]
```

Do not label a kernel memory-bound merely because it reads from RAM. Determine whether memory bandwidth is genuinely saturated or whether latency, cache misses, dependencies, or synchronization are the true limit.

## 2. Fundamental Performance Metrics

### FLOP/s

FLOP/s (*floating-point operations per second*) measures floating-point operations executed per second. Common units:

- GFLOP/s = \(10^9\) FLOP/s.
- TFLOP/s = \(10^{12}\) FLOP/s.
- PFLOP/s = \(10^{15}\) FLOP/s.

A fused multiply-add (FMA) computes \(a \times b + c\) in one instruction, yet is conventionally counted as **2 FLOP**: one multiplication and one addition. This convention matters when comparing benchmarks against peak FLOP/s.

FLOP/s does not directly count instructions. One SIMD instruction performs operations across multiple data lanes; one vector FMA can compute multiple multiply-adds in a single cycle.

### Memory Bandwidth

Memory bandwidth is the amount of data transferred across a memory boundary per unit time, typically reported in GB/s or TB/s.

Under SI conventions:

- 1 GB/s = \(10^9\) bytes/s.
- 1 TB/s = \(10^{12}\) bytes/s.

Some tools display GiB/s or TiB/s in base 2. When comparing figures, verify units to avoid conversion discrepancies.

### Latency and Throughput

- **Latency:** time from issuing a request until data or results arrive.
- **Throughput:** requests or work units completed per unit time.
- **Bandwidth:** throughput measured in bytes transferred per second.

Memory can have high bandwidth while single-access latency remains substantial. When many independent requests are in flight concurrently, the system achieves high throughput even though each individual request still experiences latency.

### Latency vs. Bandwidth Example

Suppose a channel can transfer 100 GB/s while one DRAM read has 80 ns latency. If a program issues one read and waits before issuing the next, it barely utilizes available bandwidth. If the program keeps many independent reads in flight, the memory controller interleaves them and raises throughput.

## 3. Peak CPU Compute Capacity

Theoretical peak compute depends on core count, clock frequency, SIMD lane count, execution units, and operations per instruction.

A simple estimation formula:

\[
P_{peak}=N_{core}\times f\times N_{unit}\times N_{lane}\times FLOP_{lane/cycle}
\]

Where:

- \(N_{core}\): number of cores executing the workload.
- \(f\): operating frequency in cycles/second.
- \(N_{unit}\): number of relevant execution units per core.
- \(N_{lane}\): number of data elements in a vector instruction.
- \(FLOP_{lane/cycle}\): operations counted per lane per cycle.

This is an estimation model. Real CPUs face limits from instruction mix, dependencies, power limits, thermal throttling, turbo boost behavior, active core counts, and front-end issue capacity.

### Example: 8-Core CPU with Two Vector FMA Units

Suppose a CPU has:

- 8 cores.
- Sustained clock of 2.5 GHz.
- Each core can issue 2 256-bit FMA instructions per cycle for a matching workload.
- A 256-bit vector holds 4 64-bit doubles.
- Each FMA lane counts as 2 FLOP.

FLOP per cycle per core:

\[
2\ units\times4\ lanes\times2\ FLOP=16\ FLOP/cycle
\]

Estimated peak capability:

\[
8\times2.5\times10^9\times16=320\times10^9\ FLOP/s
\]

That is roughly **320 GFLOP/s FP64** under these assumptions. This is not a guarantee every program achieves that rate. A kernel needs enough independent FMA operations, ready operands, and no bottlenecks in bandwidth or other resources.

### How Do SIMD and FMA Change Peak?

SIMD (*Single Instruction, Multiple Data*) applies one instruction across multiple elements. Wider vectors handle more lanes per instruction. FMA fuses multiplication and addition into one instruction, often improving accuracy compared to two separate roundings while doubling arithmetic throughput.

Peak FLOP/s is always specified for a concrete data type, such as FP64, FP32, FP16, or integer. Do not compare FP16 peak directly to FP64 workloads without considering precision requirements.

## 4. Estimating Theoretical Memory Bandwidth

With DDR memory, data transfers on both clock edges or at the advertised transfer rate. Specs typically state MT/s (*mega-transfers per second*), not base clock MHz.

For one channel with a 64-bit (8-byte) data bus:

\[
B_{channel}=TransferRate\times8\ bytes
\]

If DDR runs at 5600 MT/s:

\[
5600\times10^6\ transfers/s\times8\ bytes=44.8\ GB/s
\]

With 4 identical channels, total theoretical ceiling is:

\[
B_{peak}=4\times44.8=179.2\ GB/s
\]

### Theoretical Bandwidth Is Not Attainable Application Bandwidth

Real systems incur additional costs and constraints:

- DRAM refresh and activate/precharge cycles.
- Read-to-write bus turnarounds.
- Bank/row scheduling and queues.
- Non-contiguous addresses or insufficient concurrent requests.
- Contention across cores, devices, and DMA agents.
- Controller, socket, NUMA link, or BIOS configuration limits.
- Power, thermal, and frequency limits.

Therefore, measure **sustainable bandwidth** for your specific platform and workload instead of treating theoretical specs as real throughput.

## 5. Memory Hierarchy and Bandwidth Boundaries

CPUs do not access just one tier of memory. Data passes through multiple levels:

```mermaid
flowchart TD
    R[Registers] --> L1[L1 cache]
    L1 --> L2[L2 cache]
    L2 --> L3[L3 / LLC]
    L3 --> M[Local DRAM]
    L3 --> I[Inter-socket link]
    I --> N[Remote NUMA DRAM]
```

Typically:

- Registers offer the lowest latency and direct instruction access.
- L1 cache sits close to the core, small with very high bandwidth.
- L2 is larger than L1 with somewhat higher latency.
- L3/LLC may be shared across multiple cores.
- DRAM has much larger capacity with much higher latency than caches.
- On NUMA systems, memory on another node crosses an interconnect with different latency and bandwidth than local memory.

Each boundary has its own bandwidth. A kernel may be limited by L1 bandwidth when its working set fits in cache, yet limited by DRAM bandwidth when the working set exceeds LLC. Always state which memory boundary is being analyzed when discussing arithmetic intensity or Roofline.

### Cache Reuse Cuts DRAM Bytes

A value loaded from DRAM into cache can be reused many times without re-reading from DRAM. Keeping data in cache long enough drops DRAM byte traffic and raises DRAM-level arithmetic intensity.

Conversely, streaming sequentially across a giant array pulls nearly every cache line from DRAM once. If each byte is used only once, caches yield minimal DRAM-level reuse.

## 6. Arithmetic Intensity

**Arithmetic intensity (AI)** is the number of operations performed per byte of data moved across a specific memory boundary:

\[
AI=\frac{FLOPs}{Bytes\ transferred}
\]

Typical unit is FLOP/byte.

High AI means each fetched byte supports many operations. Low AI means the system moves large amounts of data for little arithmetic.

### Example: Vector Addition and Store

Kernel:

```c
for (size_t i = 0; i < n; ++i) {
    c[i] = a[i] + b[i];
}
```

With 8-byte `double` arrays, each element involves:

- Reading `a[i]`: 8 bytes.
- Reading `b[i]`: 8 bytes.
- Writing `c[i]`: 8 bytes.
- One addition: 1 FLOP.

Based on logical algorithmic data movement:

\[
AI=\frac{1}{8+8+8}=0.0417\ FLOP/byte
\]

AI is very low; the kernel is typically bandwidth-bound when arrays exceed cache size and stream from DRAM.

### Example: STREAM Triad

A classic bandwidth-measuring kernel is:

```c
for (size_t i = 0; i < n; ++i) {
    a[i] = b[i] + scalar * c[i];
}
```

Each double element involves:

- Reading `b[i]`: 8 bytes.
- Reading `c[i]`: 8 bytes.
- Writing `a[i]`: 8 bytes.
- One multiply and one add: 2 FLOP.

Using STREAM's logical byte convention of 24 bytes/element:

\[
AI=\frac{2}{24}=0.0833\ FLOP/byte
\]

Note: actual DRAM traffic may exceed 24 bytes due to write allocate/read-for-ownership, cache-line writebacks, write combining, or store policies. STREAM benchmarks report bandwidth using the three-array logical byte convention; keep this distinction in mind when comparing against hardware counters.

### Arithmetic Intensity Depends on the Boundary

If a kernel loads data from DRAM once and reuses it heavily in cache, DRAM-level AI can far exceed AI counted from raw source-code loads/stores. In Roofline analysis, specify whether bytes count:

- Bytes between DRAM and LLC.
- Bytes between LLC and L2.
- Bytes between L2 and L1.
- Bytes across cache lines or an accelerator interconnect.

An AI number is meaningless without specifying the memory boundary and traffic-counting convention.

## 7. The Roofline Model

Roofline combines peak compute capability and memory bandwidth to bound a kernel's performance ceiling.

\[
P_{attainable}\leq\min(P_{peak}, B_{memory}\times AI)
\]

Where:

- \(P_{attainable}\): estimated upper-bound FLOP/s for the kernel.
- \(P_{peak}\): CPU/GPU peak compute for the data type analyzed.
- \(B_{memory}\): sustainable bandwidth across the chosen memory boundary, in bytes/s.
- \(AI\): arithmetic intensity in FLOP/byte across that same boundary.

One side of the Roofline is a sloped line set by bandwidth; the other side is a flat ceiling set by compute.

```mermaid
flowchart TD
    A[Low arithmetic intensity] --> B[Performance ceiling = B × AI]
    C[High arithmetic intensity] --> D[Performance ceiling = Ppeak]
    B --> E[Roofline: min(Ppeak, B × AI)]
    D --> E
```

### Ridge Point

The intersection between the bandwidth slope and the compute ceiling is called the **ridge point**:

\[
AI_{ridge}=\frac{P_{peak}}{B_{memory}}
\]

- If \(AI < AI_{ridge}\), the bandwidth ceiling sits below peak compute; the kernel tends to be bandwidth-bound.
- If \(AI > AI_{ridge}\), the compute ceiling sits below the bandwidth limit; the kernel tends to be compute-bound.

This classification is model-based. Latency, dependencies, instruction throughput, cache conflicts, and synchronization can push real performance below both ceilings.

## 8. Roofline Calculation Example

Suppose a system has:

- Peak FP64 compute: 320 GFLOP/s.
- Sustainable DRAM bandwidth: 160 GB/s.

Ridge point:

\[
AI_{ridge}=\frac{320\ GFLOP/s}{160\ GB/s}=2\ FLOP/byte
\]

### Kernel A: AI = 0.25 FLOP/byte

Bandwidth ceiling:

\[
P_{memory}=160\ GB/s\times0.25\ FLOP/byte=40\ GFLOP/s
\]

Comparing 40 GFLOP/s against 320 GFLOP/s peak, the lower ceiling is 40 GFLOP/s. Kernel A tends to be bandwidth-bound.

### Kernel B: AI = 8 FLOP/byte

Bandwidth ceiling:

\[
P_{memory}=160\times8=1280\ GFLOP/s
\]

Yet peak compute is only 320 GFLOP/s. The Roofline ceiling is 320 GFLOP/s; Kernel B tends to be compute-bound.

| Kernel | AI (FLOP/byte) | Bandwidth Ceiling | Peak Compute | Roofline Ceiling | Classification |
|---|---:|---:|---:|---:|---|
| A | 0.25 | 40 GFLOP/s | 320 GFLOP/s | 40 GFLOP/s | Bandwidth-bound |
| B | 8 | 1,280 GFLOP/s | 320 GFLOP/s | 320 GFLOP/s | Compute-bound |

The key takeaway is optimizing the actual bottleneck. Vectorizing more arithmetic won't accelerate Kernel A if it is waiting on DRAM. Cutting operations in Kernel B can help, though trimming unnecessary bytes or improving vectorization may also matter depending on where the kernel sits relative to practical ceilings.

## 9. Compute-Bound, Bandwidth-Bound, and Latency-Bound

### Compute-Bound

Compute-bound kernels are limited by processor arithmetic or instruction execution rates. Indicators include:

- AI well above the ridge point.
- Relevant execution units operating near saturation.
- Increasing memory bandwidth barely speeds up the kernel.
- Optimizing SIMD, FMA, instruction scheduling, or reducing operation counts improves speed.

Example: well-blocked dense matrix multiplication reusing tiles in cache/registers and performing heavy math per loaded element.

### Bandwidth-Bound

Bandwidth-bound kernels move many bytes per operation and nearly saturate available bandwidth at the memory tier analyzed.

Indicators:

- AI below the ridge point.
- Measured bandwidth approaches the platform's sustainable bandwidth for similar access patterns.
- Adding threads helps only until bandwidth saturates.
- Cutting byte transfers, raising reuse, or improving layout outperforms adding arithmetic optimizations.

Example: streaming vector copy, scale, triad, or large-array scans.

### Latency-Bound

Latency-bound kernels are limited by wait times on dependent memory accesses. Total bandwidth may stay low even though each read takes a long time.

Example:

```c
node = head;
while (node != NULL) {
    sum += node->value;
    node = node->next;
}
```

The next node's address is unknown until the current node is read. The CPU struggles to issue multiple independent memory requests ahead of time; every cache miss stalls the chain. Improving locality, using contiguous layouts, avoiding pointer chasing, or maintaining multiple independent chains helps far more than higher peak bandwidth.

### Comparison Table

| Bound Type | Indicators | Common Optimization Approaches |
|---|---|---|
| Compute-bound | Execution units / issue throughput saturated | SIMD, FMA, cut operations, optimize instruction mix |
| Bandwidth-bound | Memory tier bandwidth near saturation | Cut bytes, reuse, blocking, fusion, data layout |
| Latency-bound | Many dependent stalls; bandwidth unsaturated | Locality, prefetch, raise memory-level parallelism, cut pointer chasing |

## 10. Scaling Threads and the Bandwidth Saturation Point

When a single thread runs a streaming kernel, it may not generate enough concurrent requests to saturate DRAM bandwidth. Adding threads raises outstanding requests and throughput. Eventually, however, the memory controller and DRAM channels saturate.

```mermaid
flowchart TD
    T1[1 thread] --> B1[Bandwidth rises]
    T2[2-4 threads] --> B2[Bandwidth rises further]
    T3[Many threads] --> B3[DRAM saturation reached]
    B3 --> B4[Adding threads: minimal gain or slowdown]
```

Suppose measured bandwidth scales with threads as follows:

| Threads | Measured Bandwidth |
|---:|---:|
| 1 | 18 GB/s |
| 2 | 35 GB/s |
| 4 | 68 GB/s |
| 8 | 112 GB/s |
| 16 | 145 GB/s |
| 32 | 148 GB/s |

From 16 to 32 threads, thread count doubles while bandwidth barely budges. For a bandwidth-bound workload, 16 threads may already be near the sweet spot; 32 threads can just add scheduling overhead and contention.

### Why Can Adding Threads Slow Execution Down?

- DRAM bandwidth is already saturated.
- More threads contend on caches, memory controllers, or interconnects.
- Context switching and synchronization overhead climb.
- Cache lines bounce between cores due to false sharing.
- Thread placement increases remote NUMA accesses.
- Per-core clock drops as the whole package hits power limits.

## 11. Amdahl's Law and Memory Limits

Amdahl's law limits speedup when part of a program is non-parallelizable:

\[
Speedup(N)=\frac{1}{(1-p)+\frac{p}{N}}
\]

Where \(p\) is the parallelizable fraction and \(N\) is the number of workers.

For memory-bound kernels, bandwidth adds a second ceiling. Even if \(p\) approaches 1, speedup stalls once workers collectively consume available memory bandwidth.

An intuitive model for kernel throughput:

\[
P(N)\leq\min(P_{compute}(N), B_{memory}(N)\times AI)
\]

Compute capacity scales with core count over a range; memory bandwidth scales slower and eventually hits channel/NUMA interconnect ceilings. Thus real speedup can fall below Amdahl predictions based purely on serial work.

### Strong Scaling vs. Weak Scaling

- **Strong scaling:** keep problem size fixed, add workers. Ideal runtime drops as workers increase, yet bandwidth, synchronization, and serial work erode efficiency.
- **Weak scaling:** scale problem size with workers to keep per-worker work nearly fixed. Growing total data can make memory bandwidth, capacity, and interconnects the bottleneck.

When benchmarking, specify whether strong scaling or weak scaling is measured and whether the working set exceeds cache size.

## 12. Caches, Locality, and Data Reuse

Caches reduce latency and traffic to slower memory tiers by keeping cache lines near the core. Effectiveness hinges on temporal locality and spatial locality.

- **Temporal locality:** recently accessed data is likely to be used again soon.
- **Spatial locality:** data near recently accessed addresses is likely to be used next.
- **Working set:** the dataset a program actively needs during a phase.

If the working set fits in cache, a kernel can achieve much higher L1/L2/L3 bandwidth than DRAM. If the working set exceeds LLC and each byte is used once, DRAM traffic dominates.

### Loop Tiling/Blocking

Tiling divides a problem into small blocks so each block's data remains in cache or registers while reused. The snippet below is C-style pseudocode; min, array dimensions, and tile allocation are simplified to highlight loop order.

Matrix multiplication example:

```c
for (int ii = 0; ii < N; ii += B) {
    for (int jj = 0; jj < N; jj += B) {
        for (int kk = 0; kk < N; kk += B) {
            for (int i = ii; i < min(ii + B, N); ++i) {
                for (int j = jj; j < min(jj + B, N); ++j) {
                    for (int k = kk; k < min(kk + B, N); ++k) {
                        C[i][j] += A[i][k] * Bmat[k][j];
                    }
                }
            }
        }
    }
}
```

Tiles of A and B are reused across many multiply-adds before eviction from cache. Picking tile size must weigh cache capacity, associativity, register count, vector width, and concurrent threads.

### Loop Fusion

If consecutive loops write and re-read an intermediate array, fusing them avoids writing and reloading that array:

```c
// Two passes: produce tmp, then read tmp to produce out.
for (size_t i = 0; i < n; ++i) tmp[i] = f(a[i]);
for (size_t i = 0; i < n; ++i) out[i] = g(tmp[i]);

// Can fuse if dependencies and semantics permit.
for (size_t i = 0; i < n; ++i) out[i] = g(f(a[i]));
```

Fusion reduces intermediate array traffic, provided dependencies, aliasing, and register pressure stay manageable.

## 13. Data Layout and Cache Lines

Data layout dictates how many cache lines get fetched and how easily loops vectorize.

### Array of Structures (AoS)

```c
struct Particle {
    float x, y, z;
    float mass;
};
struct Particle particles[n];
```

If a kernel processes only `x`, each loaded cache line drags along `y`, `z`, and `mass` that the kernel may ignore.

### Structure of Arrays (SoA)

```c
struct Particles {
    float x[n];
    float y[n];
    float z[n];
    float mass[n];
};
```

If a kernel scans `x` across consecutive elements, SoA improves locality and vectorization. However, if all fields of one particle are always needed together, AoS can be advantageous. Choose based on access patterns.

### False Sharing

False sharing occurs when two threads update different variables residing on the same cache line. Cache coherence transfers line ownership across cores, generating traffic and hurting performance despite no logical data race.

Padding, aligning data to cache lines, or using per-thread accumulators cuts false sharing. Padding enlarges memory footprint, so apply judiciously.

## 14. NUMA and Multi-Socket Memory Bandwidth

On NUMA systems, each socket or node has its own memory controller and local DRAM region. Accessing local memory typically yields lower latency and higher bandwidth than remote memory across an interconnect.

If a thread runs on socket 0 while its data was first-touched by a thread on socket 1, most accesses cross the inter-socket link. When many threads read remote memory, the interconnect can bottleneck before local DRAM channels saturate.

### First-Touch Policy

On many Linux NUMA systems, a physical page is typically placed near the node of the CPU causing the first access that allocates the page (usually the first write for anonymous memory), depending on policy and configuration. If one thread initializes an entire array and threads on other sockets process it later, placement can be badly skewed.

Mitigations:

- Initialize arrays in parallel matching each thread's compute partition.
- Pin threads to CPUs/nodes holding their data.
- Use memory policies like bind or interleave when workloads call for it.
- Measure local vs. remote traffic and per-NUMA-node bandwidth.

Example commands:

```bash
numactl --hardware
numastat
numactl --cpunodebind=0 --membind=0 ./program
```

Illustrative Linux commands; policy choices must match actual hardware topology. Pinning CPUs or binding memory to the wrong node degrades performance.

## 15. Memory-Level Parallelism and Latency Hiding

Memory-level parallelism (MLP) is the ability to sustain multiple independent memory requests in flight concurrently. High MLP hides latency and utilizes bandwidth.

Influencing factors:

- Number of miss status holding registers / miss tracking resources.
- Core and memory controller outstanding request limits.
- Independence among loads.
- Prefetchers and access patterns.
- Number of banks/channels able to serve concurrently.
- Dependencies between a load's address and data from a prior load.

### Prefetching

Hardware/software prefetching brings data into cache before the program uses it. Prefetching works well when patterns are predictable and data arrives in time to be used.

Prefetching too early can evict useful cached data; excessive prefetching wastes bandwidth. With dependent pointer chasing, prefetching is difficult because the next address is not yet known.

## 16. GPUs: Massive FLOPs and High Bandwidth Still Have Limits

GPUs pack large numbers of compute units and high memory bandwidth, yet still require balancing compute throughput against data movement.

Concepts mirror CPUs:

- Peak FLOP/s per data type.
- Global memory bandwidth.
- Arithmetic intensity.
- Cache/shared-memory reuse.
- Occupancy and active warps to hide latency.

### Coalesced Access

When threads in a warp access contiguous addresses or fall into few memory segments, hardware merges accesses into fewer transactions. Scattered accesses trigger many extra transactions, inflating real memory traffic far beyond logical bytes.

### Shared Memory and Tiling

GPU kernels can load tiles from global memory into shared memory so threads in a block reuse tile data. This boosts global-memory arithmetic intensity while requiring block-level synchronization and shared-memory capacity management.

### Occupancy Is Not the Sole Goal

Higher occupancy hides latency in many workloads, yet raising occupancy by capping registers per thread can induce register spilling to local/global memory. A kernel can slow down even as occupancy rises. Measure occupancy alongside memory throughput, register pressure, and compute utilization.

## 17. STREAM and Measuring Sustainable Bandwidth

STREAM is a benchmark family using simple vector kernels to measure memory bandwidth. Operations typically include Copy, Scale, Add, and Triad.

Triad example:

\[
A[i]=B[i]+scalar\times C[i]
\]

For double, STREAM counts 24 logical bytes per element and 2 FLOP. With runtime (t) and element count (N):

\[
Bandwidth=\frac{24\times N}{t}\ bytes/s
\]

\[
Performance=\frac{2\times N}{t}\ FLOP/s
\]

### Meaningful Benchmark Conditions

- Total working set large enough to exceed LLC when measuring DRAM bandwidth.
- Use proper compiler flags and verify the compiler does not optimize the kernel away.
- Run long enough to drown out startup and timer-resolution noise.
- Record thread count, affinity, NUMA policy, memory frequency, and data type.
- Verify which read/write byte convention is used.
- Repeat multiple trials and report median or distribution, not just a single best run.
- Do not run competing workloads that contend for the memory controller.

STREAM tests one specific access pattern; results do not represent all workloads. Random-access kernels or heavy read/write turnarounds can see far lower bandwidth.

## 18. Measurement and Analysis Tools

### Timing and Throughput

Measure with high-resolution timers, warm up before sampling, and repeat across trials. Derive throughput from work completed divided by elapsed time.

### Hardware Counters on Linux

A basic command:

```bash
perf stat -d ./program
```

List supported events:

```bash
perf list
```

Useful events depending on CPU/kernel:

- cycles, instructions, and IPC.
- cache references/cache misses.
- LLC load misses.
- stalled cycles or backend bound metrics.
- memory controller read/write bytes.
- NUMA local/remote accesses.

Event names and access permissions vary across CPUs, kernels, and configurations. Never copy an event name from another machine assuming identical meaning.

### Roofline Workflow

1. Identify the kernel's data type and FLOP count.
2. Choose the memory boundary to analyze (DRAM, LLC, L2, etc.).
3. Measure or estimate actual bytes crossing that boundary.
4. Compute arithmetic intensity.
5. Measure appropriate peak/sustainable compute and bandwidth.
6. Compute the ridge point and Roofline ceilings.
7. Plot measured performance to see how far it sits from the ceilings.
8. Inspect latency, dependencies, synchronization, and instruction mix if performance falls well below predictions.
9. Change one variable at a time and re-measure.

### Example Deduction from Measurements

Suppose a kernel achieves 12 GFLOP/s, measured AI is 0.1 FLOP/byte, and DRAM traffic is 120 GB/s:

\[
12\ GFLOP/s\div0.1\ FLOP/byte=120\ GB/s
\]

Performance and bandwidth align consistently. If system sustainable bandwidth is ~125 GB/s, the kernel sits right near the bandwidth ceiling. Cutting arithmetic operations won't help; focus on cutting bytes or raising reuse.

## 19. Synthesis Examples: From Vector Kernels to Matrices

### Vector Triad

Triad has logical AI around 0.0833 FLOP/byte. With 160 GB/s sustainable DRAM bandwidth:

\[
P_{memory}=160\times0.0833\approx13.3\ GFLOP/s
\]

Even on a CPU with 320 GFLOP/s peak, the kernel's Roofline ceiling is ~13.3 GFLOP/s. Raising peak compute to 500 GFLOP/s leaves this ceiling unchanged unless bandwidth or AI changes.

### Blocked Matrix Multiplication

Dense matrix multiplication performs roughly \(2N^3\) FLOP. In a naive implementation, A and B elements get repeatedly reloaded from slow memory. Blocking holds tiles in cache/registers and reuses them across many multiply-adds.

As tiles grow while still fitting cache/register resources, operations per DRAM byte climb sharply. The kernel shifts from bandwidth-bound toward compute-bound. Overly large tiles, however, trigger cache conflicts, register spilling, or fewer concurrent threads.

### Qualitative Comparison

| Kernel | Typical AI | Typical Behavior | Optimization Focus |
|---|---|---|---|
| Vector copy/scale | Low | Bandwidth-bound | Streaming efficiency, cut bytes, thread pinning |
| Vector triad | Low | Bandwidth-bound | Reduce traffic, avoid redundant store overhead |
| Pointer chasing | Low/dependent | Latency-bound | Locality, better data structures, independent chains |
| Blocked matrix multiply | High via reuse | Compute-bound when well blocked | SIMD/FMA, tile tuning, register reuse |
| GPU stencil | Depends on halo/reuse | Bandwidth or compute | Coalescing, shared-memory tiles, cut halo traffic |

## 20. Optimizing for the Actual Bottleneck

### If Compute-Bound

- Ensure the compiler vectorizes eligible loops.
- Use SIMD/FMA where semantics and accuracy allow.
- Cut redundant instructions and unpredictable branches.
- Raise instruction-level parallelism via independent operations.
- Improve data layout for efficient vector loads/stores.
- Monitor clock speeds, thermal throttling, and power limits.

### If Bandwidth-Bound

- Reduce bytes read and written.
- Increase temporal/spatial reuse via blocking/tiling.
- Fuse loops to eliminate intermediate arrays.
- Use narrower data types if precision and semantics allow.
- Avoid redundant loads and unnecessary stores.
- Partition data to cut remote NUMA accesses.
- Eliminate false sharing and coherence traffic.
- Use non-temporal stores only when data need not stay cached and access patterns suit them.

### If Latency-Bound

- Improve locality and reduce pointer chasing.
- Issue multiple independent requests to boost memory-level parallelism.
- Use prefetching when access patterns are predictable.
- Lay out data in traversal order.
- Break unnecessary dependency chains.
- In parallel workloads, give each worker enough independent work.

### If Limited by Synchronization or Contention

- Reduce barrier, lock, and atomic frequency.
- Accumulate per thread and merge in batches.
- Increase task granularity to cut scheduling overhead.
- Eliminate false sharing on counters and metadata.
- Measure lock wait and barrier time separately from computation.

## 21. Trade-Offs to Watch

### Non-Temporal Stores

Streaming stores can bypass write-allocate traffic when writing large regions not needed in cache soon. If that data will be read shortly afterward, bypassing cache slows subsequent reads. Use only when benchmarks prove a net gain.

### Compression and Precision

Compressing data or using narrower types cuts bytes and boosts effective AI, yet adds decompression, conversion, and numerical error costs. Evaluate both accuracy and end-to-end throughput.

### Enlarging Tile Size

Larger tiles boost reuse while consuming more cache, registers, or shared memory. Too large reduces concurrent tiles/occupancy; spills and cache evictions increase traffic.

### Adding Threads

More threads hide latency and raise outstanding requests up to a point. Beyond bandwidth saturation, added threads increase contention, scheduler overhead, or lower frequencies.

## 22. Common Confusions

**Confusing bandwidth with latency.** Bandwidth is bytes per second; latency is time for one access. High-latency workloads can exhibit low bandwidth.

**Using peak bandwidth instead of measured bandwidth.** Theoretical peaks from DRAM speed and channels ignore refresh, access patterns, contention, and controller overhead.

**Computing AI solely from source-code loads/stores.** Cache reuse, write allocate, writebacks, vector transactions, and prefetching make real traffic differ from logical bytes.

**Assuming memory-bound kernels always saturate DRAM.** Latency-bound kernels stall frequently without issuing enough concurrent requests to fill bandwidth.

**Assuming more threads always mean faster execution.** Bandwidth, caches, NUMA, and synchronization can saturate before core count does.

**Treating peak FLOP/s as real-world performance.** Peak requires an ideal instruction mix and ready operands; many workloads never reach that ceiling.

**Thinking Roofline explains every bottleneck.** The basic model does not directly model dependencies, branches, synchronization, I/O, launch overhead, or instruction-issue limits.

**Picking the largest possible tile.** Tiles must fit cache/registers while leaving sufficient parallelism; larger is not always better.

**Reading GB/s without checking how it was counted.** One benchmark counts logical application bytes while another measures physical memory-controller traffic; those two numbers need not match.

## 23. Workflow for Analyzing a Parallel Kernel

1. **Describe the work:** what operations, data types, and input sizes does the kernel use?
2. **Count FLOP:** tally actual operations, consistently counting FMA and vector ops.
3. **Estimate logical bytes:** quantify algorithmic reads and writes.
4. **Define the boundary:** analyze traffic across DRAM, LLC, L2, or GPU global memory?
5. **Estimate actual traffic:** account for cache reuse, write allocate, writebacks, transactions, and NUMA.
6. **Compute AI:** FLOP divided by bytes across the chosen boundary.
7. **Measure compute and bandwidth:** run appropriate benchmarks and hardware counters.
8. **Compute ridge point:** \(P_{peak}/B_{memory}\).
9. **Classify bottleneck:** compute, bandwidth, latency, or synchronization.
10. **Propose one change:** cut bytes, boost reuse, vectorize, or break dependencies.
11. **Re-measure:** hold inputs, affinity, compiler flags, and system state constant.
12. **Verify correctness:** ensure optimizations preserve semantics and acceptable accuracy.

## Self-Check Questions

1. Distinguish FLOP/s, memory bandwidth, and memory latency.
2. Why can a single vector FMA instruction count as many FLOP?
3. With 4 channels of DDR 5600 MT/s, each 64 bits wide, what is theoretical bandwidth?
4. A kernel reads two double arrays and writes one double array, doing 2 FLOP per element. What is logical AI?
5. What formula does Roofline use to estimate the performance ceiling?
6. What is the ridge point and how does it classify kernels?
7. Why can pointer chasing be latency-bound even when DRAM bandwidth is low?
8. Why might increasing threads from 16 to 32 yield no speedup?
9. How does loop tiling increase arithmetic intensity?
10. What traffic does false sharing cause even when threads update distinct variables?
11. How can remote NUMA accesses reduce bandwidth?
12. Why can STREAM bandwidth and memory-controller bytes differ?
13. Why does higher GPU occupancy not guarantee a faster kernel?
14. State one limitation of the basic Roofline model.

### Answer Hints

- FLOP/s measures floating-point operations per second; bandwidth measures bytes per second; latency measures time for a single access.
- FMA performs one multiply and one add per lane; vectors contain multiple lanes, so total FLOP exceeds a scalar instruction.
- Per channel: \(5.6\times10^9\times8=44.8\ GB/s\); four channels: 179.2 GB/s.
- Two loads and one store total 24 logical bytes; \(AI=2/24=0.0833\ FLOP/byte\).
- \(P\leq\min(P_{peak},B\times AI)\).
- The ridge point is \(P_{peak}/B\); lower AI tends to be bandwidth-bound, higher tends to be compute-bound.
- Each next address depends on the loaded data, making it hard to issue many independent requests; the CPU stalls on latency.
- Bandwidth may already be saturated; more threads increase contention and overhead.
- Tiles hold data in cache/registers for repeated reuse before reloading from DRAM.
- Cache coherence must transfer cache-line ownership between cores, creating coherence traffic.
- Remote data crosses an interconnect with higher latency and shared link bandwidth.
- STREAM counts logical bytes per benchmark rules; memory controllers observe write allocates, writebacks, and extra traffic.
- High occupancy can trigger register spilling or contention; measure the whole kernel.
- Basic Roofline does not directly capture dependency chains, branches, synchronization, or launch overhead.

## Takeaways

Parallel performance is typically limited by compute capacity, memory bandwidth, access latency, or synchronization. Roofline estimates ceilings via \(P\leq\min(P_{peak},B\times AI)\), where arithmetic intensity is FLOP per byte crossing a defined memory boundary. Low-AI kernels tend to be bandwidth-bound; high-reuse kernels shift toward compute-bound; pointer chasing can be latency-bound even when DRAM is unsaturated. Adding threads helps only until compute or memory subsystems saturate. Optimizations should cut data movement, raise reuse via tiling/fusion, improve locality and NUMA placement, or boost SIMD/FMA if compute-bound. Measure sustainable bandwidth, actual traffic, FLOP counts, and hardware counters on the target platform before optimizing; theoretical peaks and source-code byte counts alone do not explain real performance.
