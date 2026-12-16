# Loop Fusion to Reuse Data Still in Cache

When a program processes large datasets, how loops are arranged affects the volume of reads/writes, opportunities to reuse data in CPU caches, and vectorization potential. **Loop fusion** (sometimes called *loop jamming*) combines two or more loops with compatible iteration domains into a single loop. As a result, freshly loaded or computed data can be consumed immediately by the next step instead of requiring a separate scan pass.

In **Data Oriented Programming (DOP)**, the goal is not merely fewer `for` loops, but structuring data flow around the task: data is read purposefully, transformations obey explicit contracts, and intermediate values are retained while useful. Loop fusion can cut memory traffic and leverage locality, yet is safe only when data dependencies and side-effect ordering are preserved. Nor is it always faster: an overly complex fused loop can increase register pressure, hinder vectorization, or bloat the working set.

> **Key idea:** Loop fusion optimizes **how traversal is organized**, without changing data semantics. Before fusing, verify iteration domains, read/write relationships, loop-carried dependencies, and memory costs; then test equivalence and benchmark on realistic loads.

## 1. Locality and Reusable Data

CPUs do not fetch individual values from RAM as simply as source code suggests. Processors typically load data in **cache lines** into cache levels (L1, L2, L3, or equivalent tiers depending on architecture). Accessing nearby addresses exploits **spatial locality**. Reusing recently accessed data within a short window exploits **temporal locality**.

For instance, when scanning a contiguous `float` array, the CPU can often prefetch a region spanning multiple elements. If the program reads the same element or region for the next step while it remains cached, the subsequent read can be far cheaper than fetching from farther memory. Cache line size is fixed by hardware; 64 bytes is common on modern CPUs, though not universal across platforms.

A data transformation typically incurs these costs:

- Reading source data from memory.
- Computing and potentially writing intermediate results.
- Rereading intermediate data in the next step.
- Writing final outputs.

Loop fusion can eliminate a pass and keep an intermediate value in a register or cache. The clearest gains usually appear when the program is **memory-bandwidth bound** or materializes a large intermediate array. If the dataset already fits in cache, computation is compute-bound, or the compiler already optimizes across loops, the difference may be modest.

## 2. Basic Example: Two Passes Over an Array

Suppose an application processes sensor readings. Step one scales each reading by calibration factor `scale`; step two adds offset `bias` to produce final output. Input is `input`, calibrated values are `scaled`, and final output is `output`.

### Two Separate Loops

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

void processSeparate(
    const std::vector<float>& input,
    std::vector<float>& scaled,
    std::vector<float>& output,
    float scale,
    float bias
) {
    if (input.size() != scaled.size() ||
        input.size() != output.size()) {
        throw std::invalid_argument("Array sizes do not match");
    }

    for (std::size_t i = 0; i < input.size(); ++i) {
        scaled[i] = input[i] * scale;
    }

    for (std::size_t i = 0; i < scaled.size(); ++i) {
        output[i] = scaled[i] + bias;
    }
}
```

These illustrative functions assume `input`, `scaled`, and `output` are independent buffers if all three results must coexist. If they can alias the same memory, define aliasing rules explicitly and adjust read/write order; in particular, you cannot store two distinct outputs into the same `scaled`/`output` buffer.

Data flow:

```text
Pass 1: input[i] ── multiply by scale ──> scaled[i]
Pass 2: scaled[i] ── add bias ──> output[i]
```

For `n` elements, the program traverses the arrays twice. `scaled` is written in the first pass and reread in the second. If `scaled` is purely temporary for the next step, writing and rereading it generates unnecessary memory traffic.

### Fusing Into One Loop

```cpp
void processFused(
    const std::vector<float>& input,
    std::vector<float>& scaled,
    std::vector<float>& output,
    float scale,
    float bias
) {
    if (input.size() != scaled.size() ||
        input.size() != output.size()) {
        throw std::invalid_argument("Array sizes do not match");
    }

    for (std::size_t i = 0; i < input.size(); ++i) {
        const float value = input[i] * scale;
        scaled[i] = value;
        output[i] = value + bias;
    }
}
```

New data flow:

```text
For each i:
input[i] ── multiply by scale ──> value in register
                                      ├──> scaled[i]
                                      └── add bias ──> output[i]
```

Both operations for index `i` execute close together. `value` can stay in a register for both outputs; the program never rereads `scaled[i]` from memory to compute `output[i]`. `scaled` is still written because this example assumes another component needs the intermediate values.

If `scaled` **is not used elsewhere**, we can drop the temporary array altogether:

```cpp
void processWithoutTemporary(
    const std::vector<float>& input,
    std::vector<float>& output,
    float scale,
    float bias
) {
    if (input.size() != output.size()) {
        throw std::invalid_argument("Array sizes do not match");
    }

    for (std::size_t i = 0; i < input.size(); ++i) {
        output[i] = input[i] * scale + bias;
    }
}
```

The last approach neither allocates nor writes `scaled`, cutting both peak memory and intermediate read/write traffic. Yet you may drop that array only if no consumer requires calibrated values on their own. Optimization must never erase data required by another step's contract.

## 3. Memory Traffic: Why Can Fusion Help?

Assume `n` `float` elements at 4 bytes each. Ignoring cache write-allocate, metadata, alignment, and hardware variations, logical payload traffic is:

| Approach | Reads | Writes | Total read/write payload |
|---|---:|---:|---:|
| Two loops, keeping `scaled` | `input` 4n + `scaled` 4n | `scaled` 4n + `output` 4n | **16n bytes** |
| Fused loop, keeping `scaled` | `input` 4n | `scaled` 4n + `output` 4n | **12n bytes** |
| Fused loop, dropping `scaled` | `input` 4n | `output` 4n | **8n bytes** |

For `n = 10 million` elements, modeled payloads are 160 MB, 120 MB, and 80 MB respectively. These are **logical traffic estimates**, not exact DRAM bytes transferred: caches can satisfy reads, writes can trigger write-allocate, and memory behavior varies by CPU/runtime. Even so, the table shows why eliminating an intermediate array can have a major impact.

Loop fusion also cuts loop-condition checks and index increments. However, loop-control cost is typically small relative to data traffic in large pipelines. Do not attribute gains merely to "turning two `for` loops into one"; verify whether **intermediate reads/writes and cache misses** are the actual bottleneck.

## 4. Loop Fusion Must Preserve Data Dependencies

Not every pair of consecutive loops can be fused directly. Check **what the second loop reads from what the first loop wrote**, and at which indices.

Simple fusible case:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    temp[i] = input[i] * 2.0f;
}

for (std::size_t i = 0; i < n; ++i) {
    output[i] = temp[i] + 1.0f;
}
```

Each `output[i]` needs only `temp[i]`, and `temp[i]` comes from `input[i]` at the same index. Both passes can become:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    const float value = input[i] * 2.0f;
    temp[i] = value;
    output[i] = value + 1.0f;
}
```

However, if the second loop reads a **future element** of the intermediate array, fusing by index `i` is wrong:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    temp[i] = input[i] * 2.0f;
}

for (std::size_t i = 0; i + 1 < n; ++i) {
    output[i] = temp[i + 1] + 1.0f;
}
```

Fusing into an ascending loop computing `output[i] = temp[i + 1] + 1` reads `temp[i + 1]` before iteration `i + 1` has produced it. Values may be uninitialized or left over from a previous run. Fusion must respect dependency relationships; you may need a shifted schedule, a look-ahead window, or no fusion at all.

Questions to answer before fusing:

1. Do both loops share the same index domain, or can they be normalized to the same domain without changing meaning?
2. Does the second loop read the same index, an earlier index, or a future index produced by the first loop?
3. Is any element read/written across multiple iterations?
4. Are there side effects — updating accumulators, logging, emitting events, stateful calls, or I/O — whose observable order would change?
5. Could two memory buffers alias (point to overlapping storage) so a write in one iteration affects a read in another?

Until these conditions are verified, keep loops separate and test or redesign the algorithm before optimizing.

## 5. Loop Fusion and 2D Image Operations

A practical case arises in image or matrix processing. Each pixel might undergo brightness adjustment and then clamping into `[0, 255]`. Separating both steps creates an intermediate array:

```cpp
for (std::size_t i = 0; i < pixelCount; ++i) {
    adjusted[i] = pixels[i] * gain + offset;
}

for (std::size_t i = 0; i < pixelCount; ++i) {
    output[i] = clampToByteRange(adjusted[i]);
}
```

Both operations can be combined per pixel:

```cpp
for (std::size_t i = 0; i < pixelCount; ++i) {
    const float adjustedValue = pixels[i] * gain + offset;
    output[i] = clampToByteRange(adjustedValue);
}
```

If `adjusted` is purely temporary, fusion avoids allocating and rereading an intermediate `float` array. On large images, cutting one read/write pass can be substantial.

By contrast, for neighborhood filters like blur or convolution, each output pixel depends on multiple surrounding input pixels. If one pass produces an intermediate image and the next reads neighbor pixels from it, naive per-pixel fusion is invalid: the second step needs values from rows or tiles not yet computed. You may need **tiling**, halo/border regions, or line buffers. That is a problem of execution scheduling and neighborhood reuse, not simple index-aligned loop fusion.

## 6. How Loop Fusion Differs from Tiling and Loop Fission

These three techniques are related yet solve different problems:

| Technique | Operation | Common goal |
|---|---|---|
| **Loop fusion** | Combine multiple loops into one shared loop | Reuse freshly loaded data, drop intermediate arrays, cut passes |
| **Loop fission** | Split one loop into multiple loops | Shrink per-step working set, separate branches/tasks, aid vectorization |
| **Loop tiling/blocking** | Split iteration space into small tiles and finish each tile before advancing | Keep working set in cache and reuse neighbor data |

For two independent loops over `n` elements, fusion runs both operations for element `i` before advancing to `i+1`. Tiling might instead partition 1 million elements into 1,024-element groups and execute multiple steps per group. Both can combine, yet are distinct: **fusion changes loop count**, whereas **tiling changes block traversal order**.

Loop fission sometimes beats fusion. If a fused loop mixes branches and disparate operations, splitting can yield simpler loops the compiler vectorizes more effectively or allows parallelizing individual stages. Splitting can also ease register pressure and improve instruction cache locality. Decisions should rest on workload behavior and generated machine code, not a rule that "fewer loops are always better."

## 7. When Can Loop Fusion Slow a Program Down?

Fusion helps when shared data is reused closely in time and the working set fits within cache/register capacity. Fusing too many steps creates new problems:

- **Register pressure:** one iteration holds too many live intermediates; the compiler may spill registers to stack/memory.
- **Poorer vectorization:** complex branches, mixed types, or heterogeneous operations can block compiler vectorization.
- **Larger working set:** one loop doing many tasks touches more arrays simultaneously, causing useful data to evict itself from cache.
- **Branching and conditions:** merging pipelines with different guards introduces branches inside the hot loop.
- **Harder parallelization:** newly coupled dependencies or interleaved side effects restrict splitting iterations across threads.
- **Lower maintainability:** a giant loop with mixed responsibilities is harder to read, test, and evolve independently.

For instance, a statistics step needs only `x` and `y`, while rendering also needs `color`, `textureId`, and render state. Fusing both into one loop forces the CPU to touch more memory regions even when some iterations only need stats. Keeping those pipelines separate can be better.

**Design balance:** never fuse simply to trim lines of code or `for` statements. Fuse when data is genuinely shared, dependencies are safe, and benchmarks confirm lower traffic or latency. When two steps have distinct lifecycles or cadences, keeping them separate yields cleaner architecture.

## 8. Floating Point and Evaluation Order

Loop fusion usually leaves the mathematical formula intact, yet the compiler may alter expression evaluation, particularly for floating-point values. For example, `a * scale + bias` may execute as two separate operations or via an **FMA** (*fused multiply-add*) instruction with a single rounding step. Outputs can differ by a few bits compared to storing `scaled[i]` as `float`, reloading it, and adding `bias`.

In many simulations, minor differences stay within stated tolerances. Where bit-for-bit reproducibility is required, specify rounding modes, compiler flags governing contraction/reassociation, intermediate types, and evaluation order. Never assert two variants are always bitwise-identical just because their algebraic formula looks identical.

Evaluation order also matters for floating-point reductions: because floating-point addition is not strictly associative, batching or reordering reductions can change outputs. Index-safe loop fusion does not automatically preserve exact bits of aggregations.

## 9. Notes on AoS, SoA, and AoSoA

Loop fusion and data layout can reinforce each other. Suppose a simulation stores `position`, `velocity`, and `mass`:

- With **AoS**, fusion can update position and velocity of the same entity in one pass, taking advantage of co-located record fields.
- With **SoA**, one loop can read `velocity` contiguously and write `position`; if subsequent steps also use `velocity`, fusion keeps values in registers and cuts column scans.
- With **AoSoA**, computations within a block can be fused before moving to the next block, keeping the working set small and SIMD-friendly.

Still, gains materialize only when execution order and ownership are well defined. When multiple ECS systems update components, fusing two systems can alter observable ordering or introduce write conflicts. Review inter-system dependencies, sync points, and read/write sets before combining them.

With typed arrays or AoSoA, column/lane invariants remain mandatory: elements at the same index belong to the same entity, tail lanes must be masked/bounded properly, and loop inputs must lie within valid ranges. Fusion cannot fix broken data contracts.

## 10. Measuring the Effect of Loop Fusion

A valid benchmark compares **identical outputs**, **identical data**, and **identical execution conditions**, including intermediate costs whenever production incurs them.

Recommended process:

1. **Define the workload:** element count `n`, data types, array sizes, branch rates, pipeline execution count, and whether data fits in cache.
2. **Verify equivalence:** both variants must produce matching results within business tolerances; test empty inputs, small `n`, non-tile-divisible `n`, and boundary values.
3. **Measure isolated and end-to-end:** separate kernel time from buffer allocation/prep time, while also measuring end-to-end when production pays all steps.
4. **Control the compiler:** use the same compiler version, optimization flags, types, and configuration; never compare Debug against Release.
5. **Repeat trials:** exclude or report warm-up separately, run multiple trials, and examine median/percentiles alongside dispersion.
6. **Track hardware metrics:** where tools support it, observe cache misses, memory bandwidth, IPC, instruction count, branch misses, vectorization reports, and CPU utilization.
7. **Inspect generated code:** compilers can fuse, split, or vectorize on their own; never assume source lines map one-to-one to CPU instructions.
8. **Test both fusion and fission:** for complex loops, splitting certain steps back out can yield faster code.

A results table should distinguish clearly:

| Variant | Kernel time | Temporary memory | Traffic/cache misses | Correct output |
|---|---:|---:|---:|---|
| Two loops | Measure | Measure | Measure | Verify |
| Fused, keeping intermediate | Measure | Measure | Measure | Verify |
| Fused, dropping intermediate | Measure | Measure | Measure | Verify |
| Alternative fission/tiling | Measure | Measure | Measure | Verify |

Never fill in fabricated numbers. Fusion may win on large problems while showing zero difference on small datasets. It may cut temporary memory without improving latency if compute-bound or if the compiler already optimized equivalently. Always record dataset sizes and hardware environment when reporting results.

## 11. Checklist Before Fusing Two Loops

- Do both loops share, or normalize cleanly to, the same index domain?
- Can every `i` be computed without needing values produced by a later iteration?
- Could aliasing buffers or shared mutable state alter read/write order?
- Do side effects — logging, callbacks, I/O, atomics, or counter updates — preserve observable order?
- Must the intermediate value actually be stored, or can it stay in a local variable/register?
- If dropping the intermediate array, does any other component still depend on it?
- Does the fused loop introduce too many branches/live values, raising register pressure or blocking vectorization?
- Are floating-point results within agreed tolerances?
- Does the benchmark include data creation, conversion, and buffer costs?

If dependency or side-effect answers remain unclear, do not rush into fusion. Keeping steps separate is valid until proved safe and measured beneficial.

## 12. Applied Exercise

A sensor analytics pipeline runs three steps on one million samples:

1. Normalize: `normalized[i] = raw[i] * scale + offset`.
2. Compute energy: `energy[i] = normalized[i] * normalized[i]`.
3. Label: if `energy[i] > threshold` then `alarm[i] = 1`, else `0`.

Complete the following:

1. Write the three-separate-loops version and the single-loop fused version. If `normalized` is needed for reporting, keep it; otherwise, test dropping the intermediate array.
2. Compute minimum logical read/write payload assuming `float` is 4 bytes and `alarm` is 1 byte. Compare the variants and state assumptions about write-allocate/cache.
3. If `energy[i]` also requires `normalized[i-1]`, what changes in the dependency conditions? Is simple index-aligned fusion still valid?
4. If the compiler vectorizes the separate version better than the fused one due to conditional branching, how would you evaluate the trade-off?
5. If samples are split into 256-element tiles, explain the difference between loop fusion and loop tiling.
6. Propose a benchmark measuring kernel and end-to-end execution, including floating-point error checks, cache misses, and temporary memory.

**Takeaway:** loop fusion brings transformations on the same element closer together, letting registers/caches reuse intermediates and cutting intermediate reads/writes. Yet fusion is valid only when dependencies and side effects are preserved, and overly complex loops can raise register pressure or hurt vectorization. In DOP, organize pipelines around real data flow, keep contracts explicit, and let benchmarks decide when to fuse, split, or tile.
