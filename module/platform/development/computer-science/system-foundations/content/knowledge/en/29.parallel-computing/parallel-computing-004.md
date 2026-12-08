# Instruction-Level Parallelism, SIMD, Multicore, and GPU Computing

A program processing one million elements can run in several ways. A CPU can find independent instructions to overlap execution; a vector instruction can add multiple elements simultaneously; multiple CPU cores can divide data segments among themselves; a GPU can run thousands of lightweight threads over a large set of operations. Each approach exploits parallelism, operating at different levels and carrying its own costs.

**Instruction-Level Parallelism (ILP)** exploits independent instructions within a single thread. **SIMD (Single Instruction, Multiple Data)** applies a single instruction to multiple data elements. **Multicore** allows multiple software threads to execute concurrently across CPU cores. **GPU computing** leverages large numbers of execution units and the SIMT (Single Instruction, Multiple Threads) model to process many elements in groups.

A modern application may use all four levels: the CPU performs ILP within each core, SIMD within each core, multiple cores run parallel threads, and the GPU executes a large data-parallel kernel. To accelerate effectively, developers must identify parallelizable work, organize data appropriately, reduce synchronization, and measure data-transfer costs as well. This lesson connects those mechanisms to performance, scalability, and practical computer system limits.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish ILP, SIMD, thread-level parallelism, and SIMT/GPU computing.
2. Explain pipelining, superscalar, out-of-order execution, dependencies, and branch prediction.
3. Describe SIMD lanes, vector width, and compiler auto-vectorization.
4. Explain how multicores execute multiple threads and why shared data requires synchronization.
5. Identify race conditions, false sharing, cache coherence overhead, and NUMA effects.
6. Describe the SIMT model, warp/wavefront, divergence, occupancy, and memory coalescing on GPUs.
7. Analyze CPU–GPU data transfer costs and kernel launch overhead.
8. Compute speedup, efficiency, and limits under Amdahl's or Gustafson's laws.
9. Use the Roofline model conceptually to distinguish compute-bound from memory-bandwidth-bound workloads.
10. Choose the appropriate level of parallelism and propose a performance measurement approach.

## 1. Four Levels of Parallelism

### 1.1. Instruction-Level Parallelism (ILP)

ILP exists inside a single instruction stream. If two instructions have no data dependency and do not conflict on resources, the CPU can execute them overlapped or simultaneously on different execution units.

Example:

~~~c
a = x + y;
b = p * q;
c = a - 1;
~~~

The computation producing a and the one producing b are independent; the CPU can start both before the computation c using a finishes. ILP is primarily exploited by CPU microarchitecture design and compiler instruction scheduling.

### 1.2. Data Parallelism (SIMD)

SIMD applies one operation to multiple elements simultaneously. Instead of adding pairs of numbers one scalar instruction at a time, the CPU uses a vector instruction to add multiple lanes.

For example, a 256-bit vector can hold eight 32-bit integers. One vector add instruction can add eight integer pairs in a single architectural operation.

### 1.3. Thread-Level Parallelism (TLP) on Multicore

Thread-Level Parallelism (TLP) divides work across multiple threads. Each thread can run on a different CPU core. For example, one thread processes elements 0–999 and another processes 1000–1999.

TLP fits when work can be split into relatively independent parts or coordinated via synchronization mechanisms. If threads frequently wait on locks or contend for the same data, parallel gains diminish.

### 1.4. GPU and SIMT

GPUs typically organize many software threads into groups for execution across parallel processing units. In the SIMT model, threads within a group generally execute the same instruction at a given time, while operating on different data and indices.

SIMT resembles SIMD, yet the programming model exposes many distinct logical threads. GPU hardware groups and schedules threads together, commonly called a warp or wavefront depending on the architecture.

### 1.5. Quick Comparison

| Level of Parallelism | Exploited Unit | Typical Mechanisms | Example |
| --- | --- | --- | --- |
| ILP | Instructions within one thread | Pipeline, superscalar, out-of-order | Two independent add/multiply operations |
| SIMD | Multiple elements per instruction | Vector registers and vector instructions | Adding eight 32-bit integers |
| Multicore/TLP | Multiple threads | Scheduler, cores, synchronization | Splitting an array across 8 workers |
| GPU/SIMT | Many lightweight threads in groups | Warps/wavefronts and many execution lanes | Matrix multiplication, image processing |

These levels can work together. A CPU thread can contain SIMD instructions, running on one core while other threads run on remaining cores. GPUs can also perform internal vector operations within execution units.

## 2. Instruction-Level Parallelism Inside the CPU

### 2.1. Instruction Pipeline

CPUs break instruction execution into stages, such as:

1. **Fetch:** retrieve the instruction from instruction memory/cache.
2. **Decode:** decode the instruction and identify the operation.
3. **Rename/Dispatch:** map operands and place instructions into execution queues on out-of-order CPUs.
4. **Execute:** perform the operation on the appropriate execution unit.
5. **Writeback/Retire:** write results and complete the instruction per architectural rules.

One instruction can be executing while the next is being decoded. Pipelining increases the number of instructions completed per unit time; it does not necessarily reduce the latency of a single instruction.

~~~text
5-stage pipeline (illustrative model)

Cycle:    1       2       3       4       5       6       7
I1:      Fetch   Decode  Execute  Mem     Write
I2:              Fetch   Decode   Execute Mem     Write
I3:                      Fetch    Decode  Execute Mem     Write
I4:                               Fetch   Decode  Execute Mem
~~~

This is a simplified model illustrating overlap. Real CPUs can have deeper pipelines, multiple parallel pipelines, caches, branch predictors, and numerous execution units.

### 2.2. Superscalar

A **superscalar** CPU can issue multiple instructions in a single cycle if they are independent and execution resources are ready. A CPU with an issue width of four can ideally issue up to four instructions per cycle.

Issue width does not guarantee every program achieves that rate. Dependencies, branches, cache misses, execution-unit limits, and internal bottlenecks can make actual throughput much lower.

### 2.3. Out-of-Order Execution

CPUs supporting **out-of-order execution (OoO)** can execute a later independent instruction before an earlier instruction finishes, provided the final architectural results obey the ISA's observable rules.

Example:

~~~text
I1: Load R1, [A]       ; may wait on a cache miss
I2: Add  R2, R3, R4    ; independent of I1
I3: Mul  R5, R6, R7    ; independent of I1 and I2
I4: Add  R8, R1, R9    ; depends on I1's result
~~~

While I1 waits for data, the CPU can execute I2 and I3. I4 must wait for R1. Upon completion, results are typically retired in architectural program order to preserve correct program behavior.

### 2.4. Dependencies and Hazards

ILP is limited by dependency relationships between instructions:

- **RAW (Read After Write):** a later instruction reads a value an earlier instruction must write. This is a true data dependency.
- **WAR (Write After Read):** a later instruction writes to a location an earlier instruction needs to read.
- **WAW (Write After Write):** two instructions write to the same location whose order must be preserved.

Register renaming can eliminate some WAR/WAW name dependencies by using distinct physical registers, but it cannot eliminate true RAW data dependencies.

Other hazards:

- **Structural hazard:** multiple instructions need the same hardware resource at the same time.
- **Data hazard:** an instruction needs a result not yet ready.
- **Control hazard:** the CPU does not yet know which branch target will be taken next.

### 2.5. Branch Prediction and Speculative Execution

Conditional branches make it hard for the CPU to know the next instruction before the condition is evaluated. A **branch predictor** predicts branch direction based on history. The CPU can perform speculative execution to keep the pipeline busy.

If the prediction is right, the speculatively executed work is kept and retired. If wrong, the CPU discards uncommitted speculative results and redirects to the correct execution path. Misprediction penalties can cost many pipeline cycles.

For example, loops with unpredictable data-dependent conditions can increase branch mispredictions. Compilers may use if-conversion or vector masks in some cases, provided transformations preserve semantics.

### 2.6. Limits of ILP

A thread may contain many instructions, but not all are independent. ILP is limited by:

- Data dependency chains.
- Hard-to-predict branches.
- Cache misses and memory latency.
- Limits on execution unit counts.
- Decode/issue/retire width.
- Register pressure and instruction queue depth.
- Shared CPU resources.

Compilers and CPUs collaborate to exploit ILP, yet cannot manufacture arbitrary parallelism when true dependencies exist.

## 3. SIMD: Single Instruction, Multiple Data

### 3.1. Vector Lanes

SIMD uses vector registers holding multiple elements. One vector instruction applies the same operation across every lane.

Example of a 256-bit vector:

~~~text
256-bit vector register
┌────────┬────────┬────────┬────────┬────────┬────────┬────────┬────────┐
│ int32  │ int32  │ int32  │ int32  │ int32  │ int32  │ int32  │ int32  │
│ lane 0 │ lane 1 │ lane 2 │ lane 3 │ lane 4 │ lane 5 │ lane 6 │ lane 7 │
└────────┴────────┴────────┴────────┴────────┴────────┴────────┴────────┘

Vector add:
A[0..7] + B[0..7] → C[0..7]
~~~

With 32-bit elements, a 256-bit vector holds eight elements. With 64-bit elements, it holds four. Lane count depends on vector width and data type.

### 3.2. Common SIMD ISAs

Common vector instruction sets include:

- **x86 SSE:** 128-bit vectors.
- **x86 AVX/AVX2:** 256-bit vectors across many data types.
- **x86 AVX-512:** 512-bit vectors on supported CPUs.
- **ARM NEON:** 128-bit SIMD on many ARM CPUs.
- **ARM SVE/SVE2:** vector length scalable by hardware implementation.
- **RISC-V Vector Extension:** vector model with hardware-dependent vector length.

Not every CPU supports every ISA. Programs must be compiled for the appropriate target ISA or use runtime dispatch to select code paths based on CPU capabilities. Running AVX-512 instructions on an unsupported CPU causes an illegal instruction fault.

### 3.3. Scalar Loop vs. Vector Loop

Scalar code:

~~~c
void add_scalar(const float *a, const float *b, float *c, int n) {
    for (int i = 0; i < n; ++i) {
        c[i] = a[i] + b[i];
    }
}
~~~

Logically, the loop processes one element at a time. A compiler can auto-vectorize it if it proves iterations are independent, pointers do not alias in ways that block optimization, and data types qualify.

A vector instruction processes several contiguous elements at once; leftover tail elements at the end of the array are handled by a scalar loop or masked vector operations.

### 3.4. Compiler Auto-Vectorization

A compiler can vectorize a loop when:

- Iterations are independent or dependencies are proven safe.
- Data has suitable types and memory layout.
- No uncontrolled pointer aliasing exists.
- Vectorization overhead pays off for the loop size.
- The target ISA supports the needed operations.

For example, GCC can report vectorization diagnostics:

~~~sh
gcc -O3 -march=native -fopt-info-vec-optimized -c vector.c
~~~

Diagnostic flags vary by compiler. Clang provides loop-vectorize remark options. A compiler reporting vectorization does not guarantee faster execution in every workload; always measure in practice.

### 3.5. AVX2 Example Using Intrinsics

The following example adds eight 32-bit integers per iteration. It requires an AVX2-capable CPU and appropriate compiler flags.

~~~c
#include <immintrin.h>
#include <stddef.h>
#include <stdint.h>

void add_i32_avx2(const int32_t *a,
                  const int32_t *b,
                  int32_t *c,
                  size_t n) {
    size_t i = 0;

    for (; i + 8 <= n; i += 8) {
        __m256i va = _mm256_loadu_si256((const __m256i *)(a + i));
        __m256i vb = _mm256_loadu_si256((const __m256i *)(b + i));
        __m256i vc = _mm256_add_epi32(va, vb);
        _mm256_storeu_si256((__m256i *)(c + i), vc);
    }

    for (; i < n; ++i) {
        c[i] = a[i] + b[i];
    }
}
~~~

Compile in a GCC/Clang x86 environment with AVX2:

~~~sh
gcc -O3 -mavx2 -c vector_avx2.c
~~~

- Each 256-bit vector holds eight 32-bit lanes.
- loadu/storeu do not require 32-byte aligned addresses, though proper alignment can still be beneficial depending on the CPU.
- The tail loop handles remaining elements fewer than one vector width.
- Vector integer addition has wraparound semantics by bit width; signed integer overflow in C still requires attention under language rules when writing an equivalent scalar version.

Intrinsics give developers explicit control over vector instructions, at the cost of tying code to an ISA. For cross-platform applications, consider auto-vectorization, portable vector libraries, or runtime dispatch.

### 3.6. SIMD Is Not Always Faster

SIMD may help little if:

- The loop is limited by memory bandwidth rather than compute capacity.
- Data is non-contiguous or accessed randomly.
- Dependencies exist between elements.
- Many divergent branches cannot be easily converted to masks.
- Data packing/unpacking overhead exceeds the benefit.
- Wide vectors increase register pressure or lower clock frequencies on certain CPUs.

SIMD increases work per instruction, yet data still has to be loaded and stored. Optimizing arithmetic without optimizing memory access may not improve total runtime.

## 4. Multicore and Multithreaded Parallelism

### 4.1. Dividing Work into Parts

On a multicore CPU, the OS can schedule multiple threads to run concurrently. A common approach divides an array into segments:

~~~text
Array with 16 elements

Thread 0: [0 1 2 3]
Thread 1: [4 5 6 7]
Thread 2: [8 9 10 11]
Thread 3: [12 13 14 15]

Each thread processes an independent segment.
~~~

If parts are independent and data is distributed well, runtime can decrease as cores are added. However, thread creation, work splitting, synchronization, cache misses, and result combining costs must be accounted for.

### 4.2. Data Parallelism and Task Parallelism

- **Data parallelism:** multiple threads perform the same operation on different data partitions, such as tile-based image processing.
- **Task parallelism:** threads perform different jobs, such as one thread reading data, one decoding, and one writing results.

Data parallelism is generally easier to balance when per-element cost is uniform. Task parallelism suits pipelines or systems with distinct processing stages, though load balancing and synchronization can be more complex.

### 4.3. OpenMP: Parallelizing Loops

OpenMP provides directives for the compiler/runtime to spawn a thread team and distribute work. Example array sum:

~~~c
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const int n = 1000000;
    double *values = malloc((size_t)n * sizeof(*values));
    if (values == NULL) {
        return 1;
    }

    for (int i = 0; i < n; ++i) {
        values[i] = 1.0;
    }

    double sum = 0.0;

    #pragma omp parallel for reduction(+:sum) schedule(static)
    for (int i = 0; i < n; ++i) {
        sum += values[i];
    }

    printf("sum = %.0f\n", sum);
    free(values);
    return 0;
}
~~~

Compile with GCC:

~~~sh
gcc -O2 -fopenmp sum.c -o sum
~~~

- parallel for creates a parallel region and distributes iterations across threads.
- reduction(+:sum) creates per-thread local sums and combines them, avoiding concurrent writes to the same sum variable.
- schedule(static) assigns iterations statically; other schedules fit workloads with uneven iteration times.

The example assumes enough data to offset thread creation and synchronization overhead. For small arrays, the sequential version may be faster.

### 4.4. Race Conditions and Synchronization

When multiple threads access shared data, read/write permissions must be managed. If multiple threads update a variable without synchronization, results can depend on execution order.

Buggy example:

~~~c
long counter = 0;

void worker(void) {
    for (int i = 0; i < 100000; ++i) {
        counter++;
    }
}
~~~

If multiple threads call worker, counter++ is not automatically atomic. It may consist of a load, add, and store; one thread's update can overwrite another's.

Solutions include:

- Mutexes to protect shared data regions.
- Atomic operations for simple updates.
- Reductions to combine local results.
- Message passing to reduce shared state.
- Partitioning ownership so each thread writes to its own data region.

Excessive synchronization forces threads to wait on each other, reducing parallelism. Keep critical sections short and avoid global locks on hot paths.

### 4.5. False Sharing

**False sharing** occurs when threads update distinct variables that happen to sit on the same cache line. The cache coherence protocol must transfer ownership of that cache line between cores even though threads logically share no variables.

For instance, two independent counters placed side by side in memory may occupy the same cache line. Each core writes to its own counter, yet the cache line ping-pongs between cores, degrading performance.

Ways to reduce false sharing:

- Group data per thread or per core.
- Align/pad hot structures to cache-line boundaries when profiling proves it necessary.
- Use reductions or batch updates instead of constantly updating shared variables.
- Avoid excessive padding everywhere, as it increases memory footprint and cache pressure.

Cache-line size depends on the architecture; do not assume every CPU uses the same size.

### 4.6. Cache Coherence and Memory Consistency

Cache coherence ensures cores coordinate cached copies of the same address via hardware protocols. However, it does not mean all memory operations across threads are always observed in an intuitive global order.

A **memory consistency model** defines the read/write orderings software may observe. Programming languages and hardware architectures can permit reordering; applications must use atomics, mutexes, and proper memory orderings to establish synchronization relationships.

Thus, cache coherence does not replace mutexes or atomics. A program must still be data-race-free under the language memory model to guarantee correctness.

### 4.7. NUMA and Data Placement

In multi-socket or NUMA systems, each CPU has local RAM close to it. Accessing local memory typically has lower latency than accessing remote RAM across an interconnect.

If threads run on socket 0 while most data is allocated on socket 1, performance can suffer due to remote accesses and interconnect contention. First-touch policies, thread affinity, and data partitioning help keep data close to processing threads.

## 5. GPU Computing and the SIMT Model

### 5.1. CPUs and GPUs Optimize for Different Workloads

CPUs typically feature fewer, more powerful cores, large caches, and complex control logic to handle diverse branching, low latency, and sequential workloads. GPUs typically feature massive numbers of execution units organized to sustain high throughput across huge thread counts.

| Characteristic | CPU | GPU |
| --- | --- | --- |
| Design goal | Low latency and general-purpose performance | High throughput over many elements |
| Execution units | Fewer powerful cores, complex control per core | Many processing units / execution groups |
| Branch handling | Flexible for complex control flow | Most efficient when threads in a group take the same branch |
| Memory | Large cache hierarchy, system memory | Multiple memory tiers with high bandwidth and distinct traits |
| Suitable workloads | Sequential logic, diverse tasks, orchestration | Matrices, vectors, images, simulations, large data-parallel tasks |

These are broad trends, not absolute boundaries. CPUs also have vector units; GPUs also have caches and branch handling; some CPUs have many cores and GPUs can run general-purpose workloads.

### 5.2. SIMT, Warps, and Wavefronts

In the SIMT model, developers launch many logical threads. The GPU groups threads into execution bundles, typically called warps on NVIDIA architectures or wavefronts on AMD architectures.

Threads within a group generally execute the same instruction on private data. Hardware manages thread state and schedules groups to hide memory latency: when one group waits for memory, another group can execute.

Warp/wavefront sizes and execution details are architecture-dependent; do not assume one universal number across all GPUs.

### 5.3. Divergence

If threads within the same warp take different branches, the GPU may have to execute each branch path serially with appropriate lane masks. This is called **branch divergence**.

Example:

~~~c
if (thread_id % 2 == 0) {
    result[thread_id] = expensive_a();
} else {
    result[thread_id] = expensive_b();
}
~~~

If threads in a warp split evenly across both branches, hardware may execute path A for matching lanes and then path B for the remaining lanes. During each pass, inactive lanes sit idle, reducing efficiency compared to all lanes taking the same branch.

Not every branch is expensive. If all threads in a warp take the same direction, or if the compiler converts the condition into predication, divergence overhead can be minimal.

### 5.4. Memory Coalescing

GPUs achieve strong memory performance when threads in a warp access nearby addresses that can be merged into fewer memory transactions. This is **memory coalescing**.

~~~text
Coalesced access (illustrative):
Thread 0 -> A[0]
Thread 1 -> A[1]
Thread 2 -> A[2]
Thread 3 -> A[3]
... contiguous addresses

Scattered access:
Thread 0 -> A[0]
Thread 1 -> A[1024]
Thread 2 -> A[2048]
Thread 3 -> A[3072]
... widely separated regions
~~~

Coalesced access utilizes memory bandwidth much better. Scattered access can trigger many small or inefficient transactions. Optimal access depends on transaction size, caches, data types, and GPU architecture.

### 5.5. Occupancy

**Occupancy** is the ratio of active warps on a multiprocessor to the maximum warps the hardware can support concurrently.

Occupancy is constrained by:

- Registers per thread and total register file size.
- Shared memory per block.
- Threads per block.
- Multiprocessor block/warp limits.
- Other hardware constraints.

High occupancy helps GPUs hide latency, though it does not always maximize performance. A lower-occupancy kernel can still be fast if it uses resources efficiently and has sufficient instruction-level parallelism. Chasing higher occupancy at the cost of register spilling or redundant work can actually slow a program down.

### 5.6. Shared Memory and Data Tiling

Some GPUs provide block-level shared memory, letting threads in the same block share data with much lower latency than global memory in many cases. Shared memory is valuable when threads reuse the same data tile, as in matrix multiplication.

However, shared memory has limited capacity and requires block-level synchronization. If multiple threads hit the same memory bank in conflicting patterns, bank conflicts reduce throughput. Tile sizes, layouts, and synchronization must match the architecture.

## 6. Data Path Between CPU and GPU

### 6.1. Host and Device Memory

In a typical discrete GPU model:

- **Host:** CPU and system RAM.
- **Device:** GPU and dedicated GPU memory, often called device memory/VRAM.

Applications usually allocate buffers on both sides, copy input data from host to device, launch the GPU kernel, and copy results back to host.

~~~text
System RAM (Host)
      │
      │ H2D copy
      ▼
GPU Memory (Device)
      │
      │ GPU kernel read/compute/write
      ▼
GPU Memory (Device)
      │
      │ D2H copy
      ▼
System RAM (Host)
~~~

The link between CPU and GPU may be PCIe, NVLink, or another interconnect depending on the platform. Data transfer costs can dominate kernel runtime, especially for small datasets or single-pass computations.

### 6.2. Kernel Launch Overhead

Launching a kernel incurs overhead for the runtime/driver to set up work and dispatch commands to the GPU. If a kernel performs only a few operations on a small dataset, launch overhead can exceed compute time.

Improvements include fusing small jobs into larger kernels, keeping data resident on the GPU across operations, or batching. Excessive batching, however, can increase temporary memory usage, latency, and complexity.

### 6.3. Pinned Memory and Asynchronous Copies

Some runtimes support pinned/page-locked host memory to speed up transfers and enable asynchronous copies under suitable conditions. Pinned memory cannot be paged/moved normally by the OS while pinned, so overusing it reduces RAM management flexibility.

Asynchronous copies and streams allow overlapping data transfers with computation when hardware and dependencies allow. Effective overlap requires separate buffers, careful lifetime management, and proper synchronization.

### 6.4. Unified/Managed Memory

Some platforms provide unified or managed memory, giving CPU and GPU a more uniformly managed address space. The runtime migrates pages or coordinates access across devices.

This simplifies programming, yet does not eliminate data movement costs or CPU/GPU page-fault overhead. Performance still depends on locality, access patterns, and runtime policies.

## 7. CUDA Example: Vector Addition

The example below illustrates the basic structure of a CUDA program. Each thread handles one element; blocks and grids create enough threads to cover the entire array.

~~~cuda
#include <cuda_runtime.h>
#include <stdio.h>
#include <stdlib.h>

#define CUDA_CHECK(call) do {                                      \
    cudaError_t err = (call);                                      \
    if (err != cudaSuccess) {                                      \
        fprintf(stderr, "CUDA error: %s\n", cudaGetErrorString(err)); \
        exit(EXIT_FAILURE);                                        \
    }                                                              \
} while (0)

__global__ void vector_add(const float *a,
                           const float *b,
                           float *c,
                           int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) {
        c[i] = a[i] + b[i];
    }
}

int main(void) {
    const int n = 1 << 20;
    const size_t bytes = (size_t)n * sizeof(float);

    float *h_a = (float *)malloc(bytes);
    float *h_b = (float *)malloc(bytes);
    float *h_c = (float *)malloc(bytes);

    if (!h_a || !h_b || !h_c) {
        fprintf(stderr, "Host allocation failed\n");
        return 1;
    }

    for (int i = 0; i < n; ++i) {
        h_a[i] = (float)i;
        h_b[i] = 2.0f * (float)i;
    }

    float *d_a = NULL;
    float *d_b = NULL;
    float *d_c = NULL;

    CUDA_CHECK(cudaMalloc((void **)&d_a, bytes));
    CUDA_CHECK(cudaMalloc((void **)&d_b, bytes));
    CUDA_CHECK(cudaMalloc((void **)&d_c, bytes));

    CUDA_CHECK(cudaMemcpy(d_a, h_a, bytes, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_b, h_b, bytes, cudaMemcpyHostToDevice));

    const int threads_per_block = 256;
    const int blocks = (n + threads_per_block - 1) / threads_per_block;

    vector_add<<<blocks, threads_per_block>>>(d_a, d_b, d_c, n);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());

    CUDA_CHECK(cudaMemcpy(h_c, d_c, bytes, cudaMemcpyDeviceToHost));

    printf("c[10] = %.1f\n", h_c[10]);

    CUDA_CHECK(cudaFree(d_a));
    CUDA_CHECK(cudaFree(d_b));
    CUDA_CHECK(cudaFree(d_c));

    free(h_a);
    free(h_b);
    free(h_c);
    return 0;
}
~~~

Compile with the CUDA compiler in an environment with CUDA Toolkit installed:

~~~sh
nvcc vector_add.cu -o vector_add
./vector_add
~~~

Sample verification output:

~~~text
c[10] = 30.0
~~~

Explanation:

- The vector_add kernel launches with a grid of blocks, each containing 256 threads.
- threadIdx.x is the thread index within a block; blockIdx.x is the block index within the grid.
- The expression for i computes the global element index.
- The i < n guard protects tail bounds when element count is not a multiple of block size.
- Data is copied H2D before the kernel and D2H after completion.
- cudaDeviceSynchronize waits for the kernel to finish and surfaces asynchronous execution errors.

The example uses synchronous allocations and copies for clarity. Production applications should consider streams, pinned memory, buffer reuse, and transfer overhead. Not every problem runs faster when offloaded to a GPU.

## 8. Measuring Parallel Performance

### 8.1. Speedup

**Speedup** indicates how many times faster a program runs relative to a reference version:

\[
S(p)=\frac{T(1)}{T(p)}
\]

Where \(T(1)\) is the sequential or chosen baseline runtime, and \(T(p)\) is the runtime with p processing units. Use the same workload and consistent measurement methodology.

If a program takes 10 seconds on one core and 3 seconds on four cores:

\[
S(4)=\frac{10}{3}\approx 3{,}33
\]

This is a 3.33× speedup, below the ideal 4×.

### 8.2. Parallel Efficiency

\[
E(p)=\frac{S(p)}{p}
\]

For the example above:

\[
E(4)=\frac{3{,}33}{4}\approx 0{,}833=83{,}3\%
\]

Efficiency indicates relative utilization across p units under the speedup model. It is not CPU utilization percentage.

### 8.3. Amdahl's Law

Amdahl's Law describes speedup limits when part of a program cannot be parallelized:

\[
S(p)=\frac{1}{(1-f)+\frac{f}{p}}
\]

Where f is the parallelizable time fraction, and \(1-f\) is the sequential fraction.

If 90% of a program is parallelizable and 8 cores are used:

\[
S(8)=\frac{1}{0{,}1+\frac{0{,}9}{8}}
\approx 4{,}71
\]

Even with 8 cores, maximum speedup under these assumptions is only about 4.71×. As p approaches infinity, the limit is:

\[
S_{\max}=\frac{1}{1-f}
\]

Amdahl highlights that sequential code and synchronization overhead can cap the benefits of adding cores.

### 8.4. Gustafson's Law

Gustafson examines the scenario where problem size grows alongside processor count while runtime stays roughly fixed by assigning extra parallel work.

\[
S_G(p)=p-\alpha(p-1)
\]

Where \(\alpha\) is the sequential time fraction in the parallel run under the law's model. This view fits when multicore/GPU systems enable processing larger datasets rather than simply running one fixed problem faster.

Amdahl and Gustafson do not contradict; they address different assumptions and questions: speeding up a fixed workload vs. scaling workload size with system capacity.

## 9. Roofline: Is Compute or Memory Bandwidth the Bottleneck?

### 9.1. Operational Intensity

A program can be limited by compute capability (compute-bound) or memory bandwidth (memory-bound).

**Operational intensity** is the number of operations performed per byte of data transferred from memory under a chosen measurement definition, typically expressed in FLOP/byte.

- Low intensity: few operations per byte; likely limited by bandwidth.
- High intensity: many operations per byte; potentially limited by compute throughput.

### 9.2. The Roofline Model

The Roofline model estimates upper-bound performance as the minimum of peak compute and the bandwidth ceiling:

\[
Performance \leq
\min(Peak\ Compute,\ Bandwidth \times Operational\ Intensity)
\]

~~~text
Performance
  ^
  |                         __________ Peak compute
  |                       /
  |                     /
  |                   /
  |                 /
  |_______________/__________________> Operational intensity
       bandwidth ceiling
~~~

This is a conceptual model. Peak compute and bandwidth must be measured on the same platform, data type, and matching conditions. Cache reuse, locality, vectorization, NUMA, and host–device transfers shift the operating point.

### 9.3. Bottleneck-Driven Optimization

If compute-bound:

- Use SIMD or GPU appropriately.
- Eliminate redundant operations.
- Increase ILP and vectorization.
- Leverage optimized libraries for common operations.

If memory-bound:

- Improve locality and data layout.
- Reduce reads/writes.
- Reuse data in cache or shared memory.
- Coalesce memory accesses on GPUs.
- Avoid false sharing and remote NUMA accesses.
- Increase operational intensity when the algorithm allows.

## 10. Choosing the Right Level of Parallelism

| Workload Characteristics | Potentially Suitable Level | Rationale and Conditions |
| --- | --- | --- |
| Single thread with many independent ops | ILP | CPU can overlap execution if dependencies and resources permit |
| Same operation on contiguous numeric arrays | SIMD | Vector lanes process multiple elements per instruction |
| Multiple independent data partitions on CPU | Multicore/TLP | Split workload across multiple threads and cores |
| Large matrices, image processing, simulations | GPU/SIMT | High thread counts and throughput if dataset is large enough |
| Multi-stage pipeline with distinct steps | Task parallelism | Each thread group handles a stage |
| Small workload, heavy branching and dependencies | Likely sequential on CPU | Parallel overhead can exceed gains |
| Low-latency task, complex control flow | CPU | Lower transfer and coordination overhead in many cases |

Do not choose a GPU solely because it has many processing units. If data must cross a bus, kernels are tiny, or branching diverges heavily, a CPU can be faster. Similarly, SIMD will not help if data is bandwidth-limited or elements depend on one another.

## 11. Common Overheads and Limitations

### 11.1. Thread Creation and Work Distribution Overhead

Creating threads, waking threads, scheduling, and combining results all take time. For tiny tasks, this overhead can exceed the work itself. Thread pools, batching, and proper task granularity reduce overhead.

### 11.2. Synchronization Overhead

Mutexes, barriers, atomics, and condition variables ensure correctness at a cost. If all threads wait frequently at synchronization points, execution can become nearly sequential across those sections.

### 11.3. Load Imbalance

If one thread gets much heavier work than others, fast cores sit idle waiting for the slowest thread. Dynamic scheduling or work stealing improves balance while adding coordination cost.

### 11.4. Memory Bandwidth Saturation

Multiple cores reading/writing RAM concurrently can saturate the memory controller. Adding cores does not scale bandwidth linearly; once saturated, speedup stalls or drops.

### 11.5. GPU Transfer and Launch Overhead

Small data, short kernels, or frequent round-trip copies can make GPU execution unprofitable. Measure the entire pipeline: allocation, H2D, kernel, D2H, and synchronization.

### 11.6. Power and Thermal Limits

When many CPU cores or GPU units run heavily, power and temperature rise. CPUs/GPUs may throttle frequencies to stay within electrical/thermal envelopes. Long benchmark runs can differ from short bursts due to thermal throttling and power management.

## 12. Measurement and Optimization Workflow

A practical workflow:

1. **Establish baseline:** run the sequential version or current configuration on a representative workload.
2. **Profile:** locate hotspots; separate CPU time, wait time, memory, and I/O.
3. **Classify:** compute-bound, memory-bound, latency-bound, or synchronization-bound.
4. **Select parallelism level:** ILP, SIMD, multicore, GPU, or a combination.
5. **Measure overhead:** thread startup, scheduling, data copies, kernel launches, and synchronization.
6. **Verify correctness:** compare outputs with the baseline; check races, overflow, and floating-point accuracy.
7. **Repeat measurements:** use proper warm-up, identical inputs, and report median and percentiles as needed.
8. **Optimize one change at a time:** avoid changing multiple factors simultaneously, which obscures root causes.

Tools may include:

- Compiler optimization/vectorization reports.
- Linux perf to observe cycles, instructions, cache misses, and scheduling.
- Sanitizers or data-race detectors.
- GPU profilers such as Nsight or vendor-equivalent tools.
- Application benchmarks with representative inputs.

Do not compare GPU kernel time alone against CPU time when the real application must also copy data and synchronize. Measure end-to-end latency and throughput.

## 13. Self-Check Exercises

### Exercise 1: Identifying Parallelism Level

A CPU executes one vector add instruction over eight integer pairs in a 256-bit register. Which level of parallelism is this?

**Hint:** SIMD. One instruction applies the same operation across multiple data lanes.

### Exercise 2: ILP

The first two instructions are independent, while the third uses the first's result. What parallelism can a superscalar CPU exploit?

**Hint:** The two independent instructions can be issued/executed overlapped if resources are available; the third must wait on the dependent result.

### Exercise 3: Calculating SIMD Lanes

A 512-bit vector register processes 32-bit integers. How many lanes are there?

**Hint:**

\[
512/32=16\ \text{lanes}
\]

### Exercise 4: Amdahl

A program has 80% parallelizable runtime. With 4 cores, what is the ideal speedup under Amdahl's law?

**Hint:**

\[
S(4)=\frac{1}{0{,}2+\frac{0{,}8}{4}}
=\frac{1}{0{,}4}=2{,}5
\]

### Exercise 5: False Sharing

Two threads update two different variables, yet performance drops under multicore execution. The two variables may share a cache line. What phenomenon is occurring?

**Hint:** False sharing. Cache coherence must transfer cache-line ownership between cores even though the logical variables differ.

### Exercise 6: GPU Divergence

Within a warp, half the threads take the if branch and half take the else branch. Why might throughput drop?

**Hint:** The GPU may have to execute each branch path with masking; a portion of lanes sits inactive during each pass.

### Exercise 7: Memory Coalescing

Threads in a warp read consecutive array elements. Why is this usually more efficient than each thread reading widely separated addresses?

**Hint:** Contiguous accesses can be coalesced into fewer memory transactions, utilizing bandwidth and caches better.

### Exercise 8: CPU or GPU?

A task processes 100 elements, with only a few operations per element, and data must be copied to the GPU and back. Why might the CPU be faster?

**Hint:** Kernel launch and H2D/D2H copy overhead can exceed computation time. GPUs pay off when workloads are large enough or data stays resident on the device for reuse.

### Exercise 9: Memory-Bound or Compute-Bound?

A loop reads multiple large arrays, performs one addition, and writes the result per element. What is the likely bottleneck?

**Hint:** Likely memory-bound because bytes moved are large relative to operations performed. Measure operational intensity and actual bandwidth.

### Exercise 10: Choosing a Schedule

An OpenMP loop has nearly equal duration per iteration. Why can schedule(static) be suitable?

**Hint:** It assigns work upfront with low coordination overhead and good load balance when iterations are uniform. If iteration times vary widely, dynamic/guided may fit better.

## 14. Key Terminology

| Term | Meaning |
| --- | --- |
| **ILP** | Instruction-level parallelism within a single thread |
| **Pipeline** | Splitting instruction execution into stages that can overlap |
| **Superscalar** | CPU capable of issuing multiple instructions per cycle |
| **Out-of-order execution** | Executing instructions out of program order when dependencies permit |
| **RAW/WAR/WAW** | Read/write dependency types between instructions |
| **Branch prediction** | Predicting branch direction to reduce pipeline stalls |
| **SIMD** | Single instruction processing multiple data elements |
| **Vector lane** | A data element slot inside a vector register |
| **Auto-vectorization** | Compiler automatically transforming loops into vector operations |
| **TLP** | Thread-level parallelism |
| **Data/task parallelism** | Partitioning by data / partitioning work by tasks |
| **OpenMP** | API/directives supporting parallel programming on CPUs |
| **Race condition** | Result depending on unsynchronized concurrent access order |
| **False sharing** | Threads modifying distinct variables sharing a cache line |
| **Cache coherence** | Mechanism coordinating cached copies across cores |
| **NUMA** | Memory access whose cost depends on CPU socket/node placement |
| **SIMT** | Execution model where logical threads execute in instruction groups |
| **Warp / wavefront** | Thread group scheduled and executed together on a GPU |
| **Divergence** | Threads in a group following different branch paths |
| **Memory coalescing** | Merging memory accesses of multiple threads into efficient transactions |
| **Occupancy** | Ratio of active warps to maximum hardware warp capacity on a GPU unit |
| **Kernel launch** | Invoking a GPU kernel |
| **H2D / D2H** | Host-to-device / device-to-host data transfer |
| **Speedup / efficiency** | Relative speed gain / utilization efficiency as execution units increase |
| **Amdahl / Gustafson** | Speedup models for fixed workloads / capacity-scaled workloads |
| **Roofline** | Model estimating performance bounds from compute and bandwidth |

Effective parallelization starts with understanding **what unit is running in parallel and how data moves**. ILP overlaps instructions inside the CPU; SIMD increases elements per instruction; multicore runs multiple threads; GPUs exploit throughput across massive thread counts. Every level faces limits from dependencies, memory, synchronization, load balance, and coordination overhead. Measure workloads end-to-end, identify the bottleneck, and pick the right mechanism; more cores, wider vectors, or more threads only help when they increase useful work completed in the same amount of time.
