# Systems-on-Chip, Accelerators, and the Role of the GPU

## 1. From Single Processors to Systems-on-Chip

A modern computer does not contain only a CPU. To process graphics, audio, video, sensor signals, networking, and parallel computations, a system also needs specialized hardware blocks. On smartphones, embedded devices, personal computers, and servers, these blocks can be integrated or connected into a heterogeneous processing platform.

A **System-on-Chip (SoC)** is an integrated circuit combining multiple major components of a computer system onto a single chip. Depending on the product, an SoC may contain:

- CPU cores to run the operating system, control programs, and handle general-purpose tasks.
- A GPU for rendering and performing massively parallel computations.
- An NPU or AI accelerator to speed up certain machine-learning operations.
- A DSP for digital signal processing such as audio, modem, or sensors.
- An ISP for processing images from cameras.
- Dedicated video encoders/decoders.
- Memory controllers, caches, I/O controllers, and peripheral interfaces.
- An Interconnect/Network-on-Chip (NoC) allowing blocks to exchange data.

Not every SoC contains all of these blocks. Configuration depends on goals: smartphones prioritize energy efficiency and cameras; network appliances prioritize packet processing; server SoCs may prioritize core count, memory bandwidth, and I/O.

An **accelerator** is hardware designed to perform a specific class of tasks more efficiently than a general-purpose CPU. A GPU is a flexible accelerator for parallel workloads; NPUs, DSPs, ISPs, and video codecs are examples of more specialized blocks.

## 2. General Structure of an SoC

### 2.1. Functional Blocks

An SoC can be viewed as a system of processing, memory, and communication blocks:

    +------------------------------------------------------+
    |                         SoC                          |
    |                                                      |
    |  +---------+   +---------+   +---------+              |
    |  | CPU     |   | GPU     |   | NPU     |              |
    |  | cores   |   | cores   |   | engine  |              |
    |  +----+----+   +----+----+   +----+----+              |
    |       |             |             |                  |
    |  +----+-------------+-------------+----+             |
    |  |       Interconnect / NoC             |             |
    |  +----+-------------+-------------+----+             |
    |       |             |             |                  |
    |  +----+----+   +----+----+   +----+----+              |
    |  | Memory  |   | ISP /   |   | Video   |              |
    |  | ctrl/cache| | DSP     |   | codec   |              |
    |  +---------+   +---------+   +---------+              |
    |                                                      |
    |  I/O controllers, security, power management, etc.  |
    +------------------------------------------------------+

The diagram is a conceptual model. Real SoCs may use multiple CPU clusters, multiple GPU slices, multiple caches, memory controllers, and varied interconnect topologies.

### 2.2. Interconnect and Network-on-Chip

Blocks inside an SoC must exchange instructions, data, and control signals. The interconnect can use buses, crossbars, rings, meshes, or a Network-on-Chip.

The interconnect affects:

- Bandwidth between CPU, GPU, memory controllers, and accelerators.
- Latency when accessing memory or devices.
- Contention levels when multiple blocks transfer data concurrently.
- Scalability as core or accelerator counts increase.
- Power consumption from on-chip data movement.

When multiple blocks access RAM simultaneously, the interconnect and memory controller can become bottlenecks even while individual processing blocks still have spare compute capacity.

### 2.3. Integration and Packaging Are Not Identical

SoCs typically integrate blocks on a single die or within a unified chip design. However, modern systems also use chiplets and advanced packaging to combine multiple dies inside one package.

A CPU/GPU package can contain multiple compute dies, I/O dies, and stacked memory. Therefore, "on the same package" does not necessarily mean "on the same silicon die."

## 3. How Do CPUs, GPUs, and Other Accelerators Differ?

### 3.1. CPU: Optimized for Control and General-Purpose Tasks

CPUs typically have:

- Relatively fewer cores than a GPU.
- Complex pipelines and strong branch handling.
- Multi-level caches to reduce data access latency.
- Branch prediction, out-of-order execution, and interrupt handling mechanisms.
- Ability to run operating systems, applications, and diverse workloads.

CPUs suit tasks with many conditional branches, data dependencies, sequential processing, or low-latency requirements per thread.

### 3.2. GPU: Optimized for Parallel Throughput

GPUs typically have many execution units organized into groups. They can perform the same kind of operation across many data elements in parallel.

GPUs suit workloads with:

- Many independent or nearly independent elements.
- Repetitive operations over arrays, matrices, images, or tensors.
- Data layouts that can be organized for efficient memory access.
- Enough work to amortize command dispatch and data transfer overhead.

GPUs generally optimize overall **throughput**—the number of operations or elements processed per unit time. CPUs focus more on single-thread or single-task latency, though the boundary is not absolute.

### 3.3. NPU, DSP, ISP, and Video Codecs

| Processing block | Typical work | Characteristics |
|---|---|---|
| NPU/AI accelerator | Neural network inference/training on some systems | Optimized for tensor/matrix ops and suitable numeric formats |
| DSP | Signal filtering, audio, modem, sensors | Signal processing with controlled latency and power |
| ISP | Demosaicing, denoising, white balance, image pipeline | Receives and transforms camera sensor data |
| Video encoder/decoder | H.264, HEVC, AV1, or supported codecs | Dedicated video processing, offloading CPU/GPU |
| GPU | Graphics, compute, tensor workloads | Flexible across many parallel workloads |

An accelerator only speeds up operations supported by its hardware and runtime. If an application needs an operator unsupported by the accelerator, the system may fall back to the CPU or GPU, adding data-transfer and synchronization overhead.

### 3.4. Why Not Use the GPU for Everything?

GPUs incur kernel dispatch, memory management, and data-transfer overhead. A small or sequential task can run faster on the CPU because it avoids those costs.

GPUs are also poorly suited for workloads with heavy branch divergence, sequential dependencies, or hard-to-optimize random memory accesses. Processor selection should be based on workload structure and actual measurement.

## 4. Integrated GPU vs. Discrete GPU

### 4.1. Integrated GPU (iGPU)

An integrated GPU typically sits in the same SoC or package as the CPU and shares the main RAM system. It can share memory controllers, caches, or memory regions with the CPU.

Advantages:

- Saves board area, power, and cost.
- No separate graphics memory needed in many designs.
- Data sharing with the CPU can be convenient via shared-memory architecture.
- Well-suited for thin laptops, smartphones, and embedded devices.

Trade-offs: the GPU and CPU contend for the same RAM bandwidth; when both are heavily loaded, performance can be limited by shared memory bandwidth and power budget.

### 4.2. Discrete GPU (dGPU)

A discrete GPU is typically a separate device with dedicated VRAM and its own graphics processor. The CPU and GPU exchange data over PCIe or another high-speed interconnect.

Advantages:

- Can house a large number of compute units.
- Dedicated high-bandwidth VRAM.
- More independent power/thermal budget compared to an integrated SoC.
- Suited for professional graphics, gaming, compute, and heavy AI workloads.

Trade-offs: transferring data across a bus incurs latency and overhead; applications must manage host/device memory, synchronization, and VRAM capacity.

### 4.3. High-Level Comparison

| Criterion | Integrated GPU | Discrete GPU |
|---|---|---|
| Location | Integrated in SoC/package | Separate device or separate die/package |
| Memory | Typically uses system RAM | Typically has dedicated VRAM |
| Bandwidth | Shared with CPU and other blocks | VRAM can offer very high bandwidth |
| CPU–GPU transfer | Can share RAM regions | Typically over PCIe/interconnect |
| Power | Usually shares power budget | Can have a larger power budget |
| Applications | Mobile devices, office, mainstream graphics | Gaming, rendering, AI, and heavy compute |

Newer designs may use unified memory, cache coherence, or proprietary interconnects; thus, the table reflects common trends rather than absolute rules.

## 5. How GPUs Execute Parallel Workloads

### 5.1. Data Parallelism

A simple example is adding two arrays:

\[
C[i] = A[i] + B[i]
\]

Each output element can be computed independently. A CPU can run a sequential or vectorized loop; a GPU can distribute thousands of elements across many threads.

Workloads with many independent elements are strong GPU candidates because they keep many execution units busy concurrently.

### 5.2. SIMT and SIMD

- **SIMD (Single Instruction, Multiple Data):** one instruction operates across multiple data lanes.
- **SIMT (Single Instruction, Multiple Threads):** a programming model in which many logical threads execute the same kernel; hardware groups and coordinates them in its own way.

GPUs typically organize threads into groups such as warps or wavefronts. Names, group sizes, and semantics vary across architectures and APIs.

SIMT lets programmers think in terms of individual threads processing single elements, while hardware executes groups of threads together.

### 5.3. Warps/Wavefronts and Branch Divergence

Threads within a warp/wavefront are typically executed in lockstep as a group. If all threads follow the same conditional branch, hardware executes efficiently.

If threads in the same group diverge down different branches, **branch divergence** can force branches to execute sequentially under different masks. This reduces the number of useful active lanes at a given time.

Example:

~~~c
if (thread_id % 2 == 0) {
    output[thread_id] = expensive_a(input[thread_id]);
} else {
    output[thread_id] = expensive_b(input[thread_id]);
}
~~~

This snippet illustrates two distinct paths across threads. Divergence does not always break correctness or cause severe slowdowns; impact depends on group size, branch cost, and workload structure.

### 5.4. Thread Blocks, Workgroups, and Grids

In models such as CUDA, OpenCL, or other compute APIs, workloads are typically divided into:

- **Thread/work-item:** smallest logical unit of work.
- **Block/workgroup:** group of threads that can cooperate and use shared memory per the API model.
- **Grid/NDRange:** collection of blocks/workgroups processing the full dataset.

Blocks/workgroups are the API-level unit of scheduling and cooperation; exact mapping onto compute units depends on the GPU and runtime.

### 5.5. Occupancy and Latency Hiding

A GPU can switch among warp/wavefront groups to hide latency while one group waits on memory data. **Occupancy** generally describes the ratio of active warps/wavefronts on a compute unit to the hardware maximum supported.

Occupancy can be limited by:

- Registers per thread.
- Shared/local memory per block.
- Threads per block.
- Hardware limits of the compute unit.

High occupancy does not automatically mean the fastest kernel. A kernel with strong register reuse or high instruction-level parallelism may achieve better performance at lower occupancy.

## 6. Compute Architecture Inside a GPU

### 6.1. Streaming Multiprocessors and Compute Units

Many GPUs organize resources into compute clusters such as Streaming Multiprocessors (SMs) on NVIDIA architectures or Compute Units (CUs) on AMD architectures.

A cluster may contain:

- ALU/vector execution lanes.
- Register file.
- Scheduler and dispatch units.
- Shared memory or local data store.
- Caches and paths to the memory hierarchy.
- Specialized units such as tensor/matrix engines.

Exact names and layouts vary by vendor, GPU generation, and product line.

### 6.2. Tensor Cores and Matrix Engines

Some GPUs include dedicated units for matrix/tensor operations, commonly used in AI and certain HPC workloads. They can perform matrix multiply-accumulate operations at high throughput and support numeric formats such as FP16, BF16, TF32, or quantized integers.

To leverage them, workloads and libraries must use supported operators, shapes, and data types. General operations do not run automatically on tensor engines.

### 6.3. Graphics and Compute Share Hardware

GPUs originally rose to prominence with the graphics pipeline: vertex processing, rasterization, fragment/pixel shading, and output. Modern GPUs also expose compute shaders or general-purpose compute.

Graphics workloads typically have pipeline stages and frame-time targets; compute workloads may optimize throughput and tensor/array processing. Because they share GPU resources, heavy compute jobs can drop frame rates without proper scheduling and budgets.

## 7. GPU Memory Hierarchy

### 7.1. Registers

Registers are very fast memory attached to execution units. Each thread gets a logical allotment of registers; if a kernel uses too many registers, fewer threads/warps can stay resident simultaneously.

### 7.2. Shared/Local Memory

Some GPUs let threads within the same block/workgroup share an on-chip memory region with lower latency than global memory. It is useful for data reuse, cooperation, and reducing DRAM accesses.

Shared memory has limited capacity and requires proper synchronization. Bank conflicts or suboptimal access patterns can degrade performance.

### 7.3. Caches

GPUs can have per-compute-unit caches and larger shared caches. Caches reduce VRAM/DRAM traffic, though effectiveness depends on locality and access patterns.

### 7.4. Global Memory and VRAM

Global memory is the large memory region accessible by kernels. On a dGPU, it typically resides in dedicated VRAM such as GDDR or HBM. On an iGPU, global memory may reside in system RAM.

Memory bandwidth is often the critical factor for workloads that read/write lots of data relative to arithmetic operations.

### 7.5. Coalesced Memory Access

When threads in a warp access contiguous or nearby addresses in a suitable pattern, hardware can merge requests into fewer memory transactions. This is called **coalesced access**.

Scattered or random accesses can trigger many memory transactions, reducing effective bandwidth and increasing latency.

### 7.6. Optimization via Tiling

Tiling splits data into small tiles loaded into shared memory/caches, reused multiple times before writing results back. This often helps matrix multiplication, convolutions, and image transforms.

Tiling requires balancing tile size, register count, shared memory, occupancy, and coalescing. Larger tiles are not always faster.

## 8. Connecting CPU and GPU: Where Does Data Travel?

### 8.1. The Host/Device Model

In the traditional dGPU model:

- The CPU is the host, orchestrating the application.
- The GPU is the device, executing kernels.
- Input data may start in host RAM.
- The application allocates or maps device memory.
- Data is copied over PCIe or an interconnect.
- The CPU dispatches kernels and synchronizes when results are needed.

High-level flow:

    Host RAM
       |
       | Copy input
       v
    GPU VRAM
       |
       | Launch kernel
       v
    GPU compute
       |
       | Copy output
       v
    Host RAM

Data copies and synchronization can take substantial time. A very fast kernel that repeatedly copies small data back and forth may yield no net speedup.

### 8.2. PCIe and Dedicated Interconnects

PCIe is the common interface between CPU and discrete GPU. Bandwidth depends on generation, lane count, and topology. Some systems use dedicated interconnects or coherent links to boost bandwidth, lower latency, or improve memory sharing.

Do not compare theoretical bus bandwidth with VRAM bandwidth while ignoring transfer direction, overhead, topology, DMA, and actual utilization.

### 8.3. DMA

Direct Memory Access (DMA) enables devices to transfer data between device and RAM without the CPU copying every byte. The CPU still sets up descriptors, mappings, and coordinates the transfer.

DMA lowers CPU overhead yet requires proper access permissions, cache coherency, and IOMMU configuration. Buffers may need pinning or mapping as required by the driver/runtime.

### 8.4. Unified Memory and Shared Memory Architectures

Some platforms let the CPU and GPU share a unified address space or unified memory management mechanism. This can eliminate explicit copies and simplify programming.

However, a **shared virtual address** does not automatically mean data always stays in one physical location accessible simultaneously by CPU and GPU at equal cost. The runtime may migrate pages, map regions, or synchronize permissions. Understand your platform's semantics.

### 8.5. Cache Coherence

When the CPU and GPU access shared data, the system must preserve consistency across caches according to the platform's memory consistency model.

Some systems provide hardware cache coherence between CPU and accelerators; others require explicit flushes/invalidations or API synchronization. Never assume every GPU is cache-coherent with the CPU.

## 9. Heterogeneous Programming

### 9.1. Choosing Where Each Part Runs

A heterogeneous application can split work:

- CPU handles control, I/O, complex branching, and orchestration.
- GPU handles vectors, matrices, images, and parallel workloads.
- NPU handles inference or supported AI operators.
- DSP handles audio, modem, or sensor pipelines.
- ISP handles camera image streams.
- Video codec handles encoding/decoding.

The goal is matching each task to the right processor while minimizing data transfer and synchronization costs.

### 9.2. Programming Models

| Platform/API | Typical target |
|---|---|
| CUDA | Compute programming on NVIDIA GPUs |
| OpenCL | Heterogeneous compute across diverse devices |
| Vulkan compute | Compute workloads within the Vulkan ecosystem |
| DirectCompute/DirectML | Compute and AI on Windows platforms |
| Metal | Graphics and compute on Apple platforms |
| SYCL | Heterogeneous C++ model across multiple backends |
| AI Frameworks | Abstracting tensors, graphs, and accelerator backends |

APIs and runtimes govern memory allocation, kernel compilation, dispatch, synchronization, and error handling. Feature support varies by device and driver version.

### 9.3. Simple CUDA Kernel Example

The example below uses CUDA C++ to add two arrays. Each thread computes one element:

~~~cpp
__global__ void add_vectors(const float* a,
                            const float* b,
                            float* c,
                            int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;

    if (i < n) {
        c[i] = a[i] + b[i];
    }
}
~~~

The kernel uses block and thread indices to determine which element to process. The guard `i < n` protects trailing elements when the element count is not a multiple of block size.

Host code must allocate buffers, transfer data, launch the kernel, and synchronize/read back results. This kernel snippet is not a complete program and runs only with a compatible CUDA compiler, runtime, and GPU.

### 9.4. Synchronization and Race Conditions

GPU threads can run concurrently. If multiple threads write to the same address without coordination, results can be nondeterministic relative to program intent.

Common mechanisms:

- Barriers within a block/workgroup.
- Atomic operations.
- Event and stream synchronization.
- Fences or memory barriers per API.
- Kernel boundaries to order work phases.

A barrier inside one block does not synchronize all blocks in a grid. Grid-wide synchronization requires API-supported mechanisms or splitting work across multiple kernels/phases.

## 10. When Is a GPU Actually Faster Than a CPU?

### 10.1. Sufficient Workload Parallelism

GPUs excel when there are many independent operations and enough work to saturate compute units. With only a few elements, dispatch overhead can outweigh compute savings.

### 10.2. Arithmetic Intensity

**Arithmetic intensity** is the ratio of compute operations to bytes transferred through memory, often expressed in FLOP/byte.

- Low arithmetic intensity: workload may be memory-bandwidth-bound.
- High arithmetic intensity: workload may be compute-bound.
- Both cases can still be bounded by dispatch, synchronization, or transfer overhead.

The Roofline model uses arithmetic intensity alongside peak compute throughput and memory bandwidth to estimate theoretical performance bounds. It is an analytical tool, not an exact prediction without measuring the real workload.

### 10.3. Amdahl's Law

If only part of a program can run in parallel, the sequential portion limits overall speedup. If the sequential fraction is \(s\) and the parallel portion is ideally accelerated by \(N\):

\[
Speedup = \frac{1}{s + \frac{1-s}{N}}
\]

Even when the GPU executes the parallel portion very quickly, data preparation, transfers, orchestration, and post-processing on the CPU can still dominate total time.

### 10.4. Total Time Must Be Measured

A GPU workload's total time should be viewed as the sum of its components:

\[
T_{total} = T_{prepare} + T_{transfer} + T_{dispatch} + T_{kernel} + T_{sync} + T_{result}
\]

A benchmark measuring only kernel time can be misleading if the real application must allocate, copy, and synchronize on every invocation.

## 11. Common Performance Bottlenecks

### 11.1. Memory-Bound Kernels

If a kernel spends its time waiting for memory data, adding more arithmetic ops does not help much. Improvements can come from:

- Increasing data reuse.
- Coalesced accesses.
- Tiling and cache locality.
- Reducing intermediate data.
- Using narrower data types if output quality permits.

### 11.2. Compute-Bound Kernels

If a kernel already utilizes compute units effectively, consider optimizing instruction count, vectorization, tensor/matrix engines, or precision. However, increasing kernel complexity can raise register pressure and lower occupancy.

### 11.3. Transfer-Bound Workloads

If host/device copies dominate runtime:

- Keep data resident on the GPU across multiple kernels.
- Batch small operations together.
- Reduce round-trips.
- Use asynchronous transfers and overlap compute/copy when supported by hardware/APIs.
- Transfer only necessary data.

### 11.4. Launch-Bound Workloads

Very small kernels may spend less time computing than launching. Fuse operations, use command graphs/batching, or run tiny workloads on the CPU.

### 11.5. Occupancy and Register Pressure

Kernels using too many registers or too much shared memory can reduce resident blocks per compute unit. Yet forcing register counts down by spilling to local memory can be even slower. Profile and measure.

### 11.6. Thermal and Power Limits

GPUs/SoCs operate within power budgets and thermal limits. Under sustained load, devices may throttle clocks (thermal/power throttling). Short benchmarks may score higher than sustained runs.

Measure temperatures, clocks, power, and steady-state performance over time, especially on mobile and embedded devices.

## 12. GPUs in Graphics, AI, and Scientific Computing

### 12.1. Real-Time Graphics

GPUs process vertices, fragments/pixels, and texture operations to render frames. Frame time determines smoothness. If a frame exceeds its time budget, frame rate drops or stutter appears.

The CPU typically prepares scenes, command buffers, and game logic; the GPU executes the graphics pipeline. Either side can become the bottleneck.

### 12.2. AI Inference and Training

AI workloads heavily use matrix multiplications, convolutions, attention, and tensor operations. GPUs accelerate these through large compute-unit counts and matrix engines.

NPUs can be more energy-efficient for a fixed set of inference operators, especially on mobile devices. However, frameworks, operator coverage, precision, and memory capacity decide which accelerator fits best.

### 12.3. Scientific Computing

Physics simulations, image processing, linear algebra, molecular dynamics, and some HPC workloads leverage data parallelism. These workloads often care about numerical precision, reproducibility, memory bandwidth, and multi-GPU communication.

Not every scientific algorithm parallelizes easily. Step dependencies, reductions, communication, and precision constraints can limit speedup.

### 12.4. Video and Signal Processing

Dedicated video encoders/decoders can process video streams at lower power than running everything on CPU/GPU. DSPs and ISPs process camera/audio signals in specialized pipelines.

A real-time app might chain camera → ISP → NPU/GPU → video encoder, where each stage has its own buffers, formats, and synchronization.

## 13. Memory, Data, and Numerical Precision

### 13.1. Precision and Throughput

Accelerators may support multiple numeric formats: FP32, FP16, BF16, INT8, or specialized formats. Narrower formats generally cut memory traffic and increase throughput, while altering precision and value range.

Reducing precision requires evaluating output quality, overflow/underflow, rounding, and numerical stability.

### 13.2. Quantization

Quantization maps real values onto integer representations or narrower formats. In AI inference, INT8 or narrower formats can save memory and raise throughput if supported by the model/runtime.

You must determine scales, zero points, calibration, and outlier handling. Quantization is not simply casting float to integer.

### 13.3. Memory Capacity and Working Set

A GPU may boast very high throughput yet lack enough VRAM for a model, textures, or working set. Splitting into tiny batches, streaming data continuously, or paging memory can degrade performance.

Capacity planning must include:

- Models/textures/inputs/outputs.
- Intermediate activations and temporary buffers.
- Library workspaces.
- Runtime/driver allocations.
- Fragmentation and headroom.

## 14. SoC Power Management and Energy Efficiency

### 14.1. DVFS

Dynamic Voltage and Frequency Scaling (DVFS) adjusts voltage and clock frequency based on load, temperature, and power policies. Under heavier load, an SoC may boost clocks if headroom exists; when overheating or hitting power budgets, it throttles down.

### 14.2. Power Domains and Clock Gating

An SoC can be partitioned into power domains. Idle blocks can be downclocked, clock-gated, or power-gated to save energy.

Waking an accelerator incurs latency and energy overhead. For very small tasks, running on the CPU can be more energy-efficient than waking a dedicated accelerator.

### 14.3. Performance per Watt

On mobile devices, performance is not measured solely in FLOPS or frame rate. Consider performance per watt, energy per task, surface temperature, and sustained performance over time.

An accelerator with high peak throughput that burns high power or hits thermal limits rapidly may not be the best choice for sustained workloads.

## 15. Security and Isolation Among CPU, GPU, and Accelerators

### 15.1. DMA and IOMMU

GPUs or accelerators can access RAM via DMA. The IOMMU restricts which address ranges a device may access and helps isolate devices from unauthorized memory regions.

Drivers and hypervisors must configure mappings properly. DMA mapping bugs or overly broad device permissions can expose out-of-scope memory.

### 15.2. Context and Memory Isolation

The GPU runtime manages contexts, command queues, and per-process memory. Drivers/hardware must prevent one context from reading or writing another process's memory outside explicitly allowed sharing mechanisms.

In multi-tenant or GPU virtualization environments, verify reset mechanisms, memory clearing, partitioning, and resource limits.

### 15.3. Side Channels and Sensitive Data

GPUs sharing caches, memory controllers, and execution resources can pose side-channel risks under certain threat models. Accelerators handling sensitive data need tenant isolation policies, driver/firmware updates, and memory scrubbing upon context teardown.

## 16. Workflow for Choosing an Accelerator for a Workload

When deciding between CPU, GPU, NPU, or DSP:

1. Identify which portion of work takes the most time.
2. Analyze parallelism and dependencies across elements.
3. Determine required data types, precision, and operators.
4. Estimate working set, memory capacity, and bandwidth.
5. Account for data-transfer and dispatch costs.
6. Check runtime, driver, API, and operator support.
7. Measure a baseline on the CPU.
8. Measure end-to-end on the accelerator, including transfers and synchronization.
9. Measure power, temperature, and sustained performance.
10. Verify correctness and output error bounds.
11. Test under multi-workload sharing of the accelerator.
12. Choose based on latency, throughput, energy, cost, and maintainability.

Never select an accelerator based solely on peak FLOPS. Real workloads can be limited by memory, transfers, synchronization, precision, or thermal budgets.

## 17. Real-World Scenario: Camera Image Processing on an SoC

A smartphone taking a photo may use a pipeline:

1. Camera sensor captures raw image data.
2. ISP performs demosaicing, denoising, white balance, and image-processing steps.
3. CPU coordinates the camera session, buffers, and application logic.
4. NPU or GPU runs recognition/enhancement tasks if supported by the model.
5. GPU renders preview or composition.
6. Video/image encoder or CPU encodes/saves the file in the target format.

If the preview stutters, the bottleneck could be ISP throughput, memory bandwidth, buffer queues, CPU scheduling, GPU rendering, or thermal throttling. Measure each stage and buffer timestamps instead of simply raising GPU clocks.

## 18. Common Misconceptions

**"An SoC is just a CPU and RAM on one chip."** No. An SoC can integrate CPU, GPU, NPU, DSP, ISP, memory controllers, I/O, and interconnects.

**"A GPU is always faster than a CPU."** No. GPUs require enough parallelism and incur dispatch, transfer, and synchronization costs.

**"More GPU cores always yield linear speedup."** No. Memory bandwidth, branch divergence, occupancy, synchronization, and sequential parts limit speedup.

**"An iGPU has no dedicated memory so it cannot do compute."** No. An iGPU can use system RAM for compute; limits typically stem from shared bandwidth and power budget.

**"Unified memory means CPU/GPU always access the same data for free."** No. Page migration, cache synchronization, and differing access costs may still occur.

**"A fast kernel means a fast application."** No. Transfers, dispatch, preparation, and synchronization can dominate total time.

**"Higher occupancy is always better."** No. Occupancy is only one factor; register reuse, instruction-level parallelism, and memory behavior also matter.

**"An NPU can replace a GPU."** No. NPUs typically optimize a fixed set of AI operators; GPUs are far more flexible across compute and graphics.

**"Adding an accelerator does not increase energy usage."** No. Every block has a power/thermal budget plus wakeup and data-transfer costs.

**"An integrated SoC means no resource contention."** No. CPU, GPU, NPU, and other blocks still contend for memory bandwidth, interconnects, and power.

## 19. Design Principles for Heterogeneous Systems

When building software on an SoC or GPU-equipped system:

- Partition workloads by compute structure and latency/throughput characteristics.
- Keep data close to the accelerator that uses it whenever possible.
- Optimize data layout, coalescing, and data reuse.
- Minimize CPU–GPU round-trips.
- Synchronize properly between producers and consumers.
- Select precision to match quality requirements.
- Monitor occupancy, bandwidth, utilization, and queues.
- Measure end-to-end latency and energy rather than kernel time alone.
- Test for thermal throttling during sustained workloads.
- Design fallbacks when an accelerator or driver lacks support.
- Protect DMA, contexts, and memory across processes/tenants.
- Evaluate performance per watt and deployment cost.

## 20. Connecting to Computer System Foundations

SoCs and accelerators connect many computer architecture topics:

- **CPU and ISA:** the CPU orchestrates, runs general logic, and dispatches work to accelerators.
- **Data representation:** precision, integer formats, floating point, and quantization govern how data is processed.
- **Memory:** caches, registers, shared memory, VRAM, unified memory, and NUMA shape latency/bandwidth.
- **I/O and networking:** PCIe, DMA, interconnects, and device drivers move data among blocks.
- **Operating system:** schedulers, memory managers, drivers, and runtimes manage device contexts and resources.
- **Concurrency:** threads, warps, workgroups, atomics, and barriers coordinate parallel execution.
- **Performance:** arithmetic intensity, Roofline, Amdahl, occupancy, and tail latency pinpoint real limits.
- **Security:** IOMMU, DMA isolation, context separation, and side-channel mitigations protect data.
- **Reliability:** power management, thermal limits, resets, and fallbacks affect long-term operation.

When evaluating an SoC or GPU, trace both instruction and data paths: which block performs the operation, which memory holds the data, which interconnect moves it, how synchronization happens, and where power/thermal limits sit. A whole-system perspective helps pick the right accelerator and prevents optimizing one block while the bottleneck sits elsewhere.
