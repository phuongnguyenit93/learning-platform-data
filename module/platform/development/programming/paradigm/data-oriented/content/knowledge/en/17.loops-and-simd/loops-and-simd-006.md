# Loop-Carried Dependencies and Obstacles to Vectorization

In **Data Oriented Programming (DOP)**, data is represented explicitly and processing is often organized into loops over arrays or batches of records. When a loop applies the same operation across many elements, the CPU can use **SIMD** (*Single Instruction, Multiple Data*): a single instruction processing multiple same-typed values in vector register *lanes*. However, **not every loop that looks like bulk math can be vectorized while preserving correct results**.

A primary obstacle is a **loop-carried dependence**: the current iteration must observe a value read or written by another iteration. Beyond data dependencies, the compiler must also weigh aliasing, conditional branches, indirect accesses, exception order, floating-point accuracy, and whether generating vector code is actually profitable on real hardware.

This lesson belongs to the **Loops and SIMD** chapter, helping learners recognize dependencies, distinguish **validity** of a transformation from **performance benefit**, and choose safe processing strategies in a DOP context: separating data from logic, limiting hard-to-reason mutable state, leveraging locality, AoS/SoA, ECS, and batching where appropriate.

> **Principle:** To vectorize a loop, you must first prove operations can run in parallel or be reorganized under an equivalent rule. Only then measure whether vectorization is actually faster. A loop with dependencies is not automatically a bad design; some algorithms inherently require sequential state.

## 1. How Does SIMD Process Multiple Elements?

Picture multiplying four elements at once:

```text
Scalar (illustrative sequential):
  y[0] = x[0] * scale
  y[1] = x[1] * scale
  y[2] = x[2] * scale
  y[3] = x[3] * scale

SIMD (illustrative 4-lane vector):
  x:      [x0, x1, x2, x3]
  scale:  [ s,  s,  s,  s]
             │ per-lane multiply
  y:      [y0, y1, y2, y3]
```

Each `y[i]` depends only on `x[i]` and `scale`; computing `y[2]` does not wait for `y[1]`. This is the **per-element independence** property exploited by many SIMD loops.

SIMD does not automatically run across multiple CPU threads: lanes in a vector instruction differ from OS-scheduled threads. A computation can both vectorize within each thread and distribute data across multiple threads, yet the two levels of parallelism have distinct mechanisms and costs.

**Vector width** is also not a fixed constant across machines. Instruction sets, element types, and fixed-width vs. variable-width vector models differ. For instance, a 256-bit register *can* hold eight 32-bit `float`s, yet that neither guarantees the compiler emits 8-element instructions nor makes the loop run eight times faster.

## 2. Independent Loops: The Foundation for Vectorization

Consider simulating motion with coordinate and velocity arrays:

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

std::vector<float> calculateNextX(
    const std::vector<float>& x,
    const std::vector<float>& vx,
    float dt
) {
    if (x.size() != vx.size()) {
        throw std::invalid_argument("Array sizes do not match");
    }

    std::vector<float> next(x.size());
    for (std::size_t i = 0; i < x.size(); ++i) {
        next[i] = x[i] + vx[i] * dt;
    }
    return next;
}
```

Here, `x` and `vx` are read-only, `next[i]` is a write slot private to iteration `i`, and `dt` is an explicit parameter. No iteration needs to read `next[j]` produced by another iteration. An optimizing compiler **can** vectorize the computation if types, access patterns, and cost models align.

Returning a new value instead of mutating sources fits separating transformations from data containers. However, allocating `next` has a cost; on hot paths, an API writing into an explicitly owned destination buffer avoids allocation. Switching to in-place writes requires re-checking read/write relationships and aliasing before concluding it remains safe.

```mermaid
flowchart TD
    A[Input data and contract] --> B{Does an iteration use another iteration's result?}
    B -->|No| C[Vectorization candidate]
    B -->|Yes| D[Analyze RAW / WAR / WAW / reduction]
    D --> E{Equivalent transformation exists?}
    E -->|Yes| C
    E -->|No| F[Preserve order or pick another algorithm]
    C --> G[Check aliasing, control flow, arithmetic, layout]
    G --> H[Test correctness and measure performance]
```

## 3. What Are Loop-Carried Dependencies?

Call each execution of the loop body at index `i` **iteration i**. A cross-iteration data dependence arises when at least two iterations access **the same memory location**, at least one access is a write, and the ordering of those accesses affects the outcome.

We typically distinguish three relations:

| Type | Notation | Situation | Why it matters |
|---|---|---|---|
| **True / flow dependence** | **RAW** (*Read After Write*) | Later iteration reads a result just written by an earlier iteration. | Later iteration generally cannot run before data is ready. |
| **Anti-dependence** | **WAR** (*Write After Read*) | Later iteration writes to a location an earlier iteration still needs to read. | Reordering could overwrite a value before it is read. |
| **Output dependence** | **WAW** (*Write After Write*) | Multiple iterations write to the same location. | Final value can depend on write order. |

**Read After Read (RAR)** only shares reads and normally **creates no ordering dependence**. Still, if accesses involve side effects, `volatile`, or special synchronization, program semantics must still be checked rather than assuming all "reads" are harmless.

Crucially, **dependencies within a single iteration are not cross-iteration dependencies**. For instance, `const t = x[i] * 2; y[i] = t + 1;` has an evaluation order within iteration `i`, while distinct iterations remain independent.

### Dependence Distance

If iteration `i` writes `a[i]` and iteration `i+1` reads `a[i]`, the dependence distance is 1. Distances can be larger; e.g., iteration `i+4` reads iteration `i`'s result. Dependence distance informs parallelization strategies, yet **alone cannot prove vectorizability**: you must also check dependence direction, index bounds, branches, and other loop accesses.

## 4. RAW: Recurrences Needing Previous Iteration Results

Computing a state sequence via recurrence:

```cpp
// state[0] holds the initial value.
// Each new state directly depends on the previous state.
for (std::size_t i = 1; i < state.size(); ++i) {
    state[i] = state[i - 1] * decay + input[i];
}
```

Iteration `i` reads `state[i-1]`, which was written by iteration `i-1`. If two iterations ran simultaneously and iteration `i` read the stale state, the result would be wrong. This is a **cross-iteration RAW dependence** of distance 1.

```text
Iteration 1:  state[1] <- f(state[0], input[1])
                         |
                         v
Iteration 2:  state[2] <- f(state[1], input[2])
                         |
                         v
Iteration 3:  state[3] <- f(state[2], input[3])

Data flow must proceed in order 1 -> 2 -> 3.
```

A common operation with a similar dependence structure is **prefix sum**:

```cpp
for (std::size_t i = 1; i < values.size(); ++i) {
    values[i] += values[i - 1];
}
```

After the loop, `values[i]` holds the sum from the first element through `i`. You cannot simply let four lanes execute `values[i] += values[i-1]` on the **same un-updated state** and preserve sequential results.

### Is Reading a Snapshot Equivalent to the Original Algorithm?

```cpp
for (std::size_t i = 1; i < previous.size(); ++i) {
    next[i] = previous[i - 1] * decay + input[i];
}
```

Provided `previous`, `next`, and `input` are contractually disjoint memory regions, each `next[i]` can be computed independently. **However, this is no longer an in-sequence recurrence**: every iteration reads the `previous` snapshot, not the result just written by the preceding iteration. This is a **different algorithm** unless business requirements specifically define updating state from the previous timestep's snapshot.

When a true prefix sum is needed, **parallel scan algorithms** exist using multiple stages and associative operators. They do not ignore the dependency; they **restructure the dependency** to run parts in parallel. Some work-efficient variants run in O(n) work and O(log n) parallel depth, yet require extra synchronization/memory; numeric types and overflow or rounding rules must be defined.

## 5. WAR and WAW: Write Order Can Also Obstruct

**WAR** happens when an iteration must read the original value before a later iteration overwrites it. For example, shifting elements left in place:

```cpp
// Uses original values of a[i+1].
for (std::size_t i = 0; i + 1 < a.size(); ++i) {
    a[i] = a[i + 1];
}
```

Iteration `i` reads `a[i+1]`, while iteration `i+1` writes to `a[i+1]`. **Read-before-write** order must be preserved. Shifts like this can sometimes still be optimized by compilers via preloading or appropriate memory-copy semantics; **WAR does not mean a loop can never be vectorized**. It means access schedules cannot be reordered arbitrarily in ways that alter observable data.

**WAW** often appears when write targets are computed indirectly:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    output[index[i]] = measurement[i];
}
```

If `index[2] == index[7]`, iterations 2 and 7 write to the same slot. In a sequential loop, the later write determines the final value. Letting lanes write freely can produce wrong outputs or data races under parallel execution. Ordering constraints can be dropped only if contracts guarantee distinct `index[i]` values or change the algorithm under a defined combination rule.

The case `output[index[i]] += measurement[i]` is even trickier because it is a **read-modify-write**. Two iterations sharing an index do not merely overwrite—they must preserve both additions. Atomics, grouping, or thread-local buffers can preserve correctness, each carrying its own cost and arithmetic trade-offs.

## 6. Reduction: A Restructurable Dependency

A sequential sum contains a dependency through the accumulator:

```cpp
double sum = 0.0;
for (std::size_t i = 0; i < values.size(); ++i) {
    sum += values[i];
}
```

Iteration `i+1` must read `sum` just updated by iteration `i`. Nonetheless, this is a **reduction** pattern. We can maintain separate per-lane or per-block sums and combine them afterward:

```text
Lane 0: x0 + x4 + x8  + ... = s0
Lane 1: x1 + x5 + x9  + ... = s1
Lane 2: x2 + x6 + x10 + ... = s2
Lane 3: x3 + x7 + x11 + ... = s3

Then: combine(s0, s1, s2, s3)
```

**The key condition is that the combining operator semantically permits regrouping.** For integers without overflow inside specified bounds, addition can be regrouped appropriately. For IEEE 754 floats, `(a + b) + c` can differ from `a + (b + c)` due to rounding; changing addition order can alter several bits or more on cancellation-prone inputs. Compilers may decline to vectorize sums under strict arithmetic modes, or require optimization flags allowing reassociation.

Never enable relaxed floating-point flags just to get SIMD if your application demands **bitwise reproducible** results, special `NaN`/`Infinity` handling, or strict numeric rules. If tolerances are acceptable, **publish the tolerance** and test large cancellations, long sums, and extreme magnitudes. For currency or counters, choose types and overflow guards aligned with the contract.

Other reductions include `min`, `max`, conditional counts, and associative aggregations. Yet `min/max` with `NaN`, tie-breaking order, or cross-architecture consistency may require rules stricter than the operators visible in code.

## 7. Aliasing: Not Knowing Whether Two Pointers Share Memory

Sometimes per-index operations look independent, yet **inputs and outputs can overlap**. Example:

```cpp
void scaleValues(const float* input, float* output,
                 std::size_t n, float scale) {
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = input[i] * scale;
    }
}
```

If `input` and `output` are non-overlapping regions, iterations are independent. If identical (`output == input`), each iteration still reads and writes **the exact same element `i`**; in-place updates are valid here. But if a caller passes `output = input + 1` within a single valid buffer:

```text
Iteration 0 reads input[0], then writes input[1].
Iteration 1 reads input[1] (already modified by iteration 0).
Iteration 2 reads input[2] (already modified by iteration 1).
```

Now the loop has a RAW dependence via **offset overlapping memory**, even though the code always writes `input[i]` and `output[i]`. If the compiler cannot prove pointer separation, it may keep a scalar loop or emit runtime overlap checks guarding a vector path.

Approaches to handle this:

1. **Specify buffer contracts:** inputs and outputs do not overlap, or permit exact in-place updates only where the algorithm supports them.
2. **Clear memory ownership:** in DOP, the orchestration layer allocates/holds buffers and hands them to kernels under checked constraints.
3. **Use appropriate language tools:** some compilers support `restrict` or similar mechanisms to express non-aliasing, though it is not a standard C++17 keyword; misstating preconditions causes undefined behavior. Never add `restrict` out of habit.
4. **Pick an overlap-tolerant algorithm:** if overlapping copies are truly required, design directional iteration or use appropriate primitives such as `memmove` for byte/trivially-copyable memory in matching scenarios.

Aliasing shows that **data contracts are not just field types**: they also govern **ownership, writable memory regions, and overlap relations**.

## 8. Scatter, Histograms, and Indirect Accesses

Not all dependencies are visible from loop indices alone. With **gather**, a loop reads `source[index[i]]`; if the source is read-only, multiple iterations can read the same slot without write conflicts. Gather can still be slow due to scattered memory reads and cache misses.

With **scatter**, destination indices can collide:

```cpp
// category[i] is a group index in [0, binCount).
for (std::size_t i = 0; i < samples.size(); ++i) {
    histogram[category[i]] += 1;
}
```

If multiple samples share a category, multiple iterations increment the same histogram bin: creating both a read-modify-write dependence and contention risk. **Never** let multiple threads update a plain `histogram` without synchronization. With SIMD, lanes can also target the same address, requiring conflict-resolution logic.

One approach builds **local histograms per thread/block** and merges them:

```text
Batch 0 -> histogram_local_0[0..g-1]
Batch 1 -> histogram_local_1[0..g-1]
Batch 2 -> histogram_local_2[0..g-1]

Phase end: histogram_final[b] = sum of histogram_local_t[b]
```

With integer counters, check ranges to avoid overflow during merging. Auxiliary memory is roughly O(g × p) for `g` bins and `p` local accumulators, excluding management overhead. If `g` is huge or bins are sparse, local hash tables may fit better than dense arrays. Atomic increments preserve correctness in some designs, yet high contention hurts throughput. No single strategy fits every index distribution.

**Difference between right and fast:** privatization changes memory cost and adds a merge phase to cut contention; it does not change what is being counted. If counting **unique entities** rather than events, you need deduplication rules—you cannot simply add local event counts.

## 9. Conditional Branches, Early Exit, and SIMD Masks

A loop with no cross-iteration write dependencies can still be hard to vectorize if lanes do different work:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    if (active[i] != 0) {
        nextX[i] = x[i] + vx[i] * dt;
    } else {
        nextX[i] = x[i];
    }
}
```

Each result still depends only on element `i`. Compilers or SIMD libraries can use **masks** to select per-lane values instead of sequential branches, provided types, instruction sets, and costs fit. Yet masks do not solve everything: if a branch involves I/O, allocations, exceptions, or invalid-address writes, you cannot arbitrarily compute both branches and select afterward.

**Early exit** also demands analysis. Example:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    if (values[i] < 0.0f) {
        firstNegative = i;
        break;
    }
}
```

The contract requires the **first negative position**, not just "whether any negative exists." A SIMD solution can test blocks and locate the earliest active lane in the first matching block, preserving lowest-index selection. If the check has side effects or reading past the stopping point is forbidden, vectorization must respect those constraints.

Some algorithms also have data-dependent iteration counts, such as "iterate until convergence." Such loops lack uniform step counts across lanes; they require active-lane masks, compaction, or custom work splitting, whose coordination cost can exceed SIMD benefits.

## 10. Data Layout, Cache, and Vectorization Opportunities

**Dependency independence is necessary, not sufficient, for high speed.** When computing `position += velocity × dt` for millions of entities, layout determines how many useful bytes the CPU reads:

| Representation | Characteristics when scanning one field | Impact on SIMD |
|---|---|---|
| **AoS** (*Array of Structures*) | Multiple fields per record; scanning `x` alone strides by record size. | May need de-interleaving/gather; convenient if kernels use most entity fields. |
| **SoA** (*Structure of Arrays*) | Each field has a contiguous array. | Often eases per-lane ops on numeric columns; must keep row indices synced to entities. |
| **AoSoA** (*Array of Structures of Arrays*) | Small groups holding columnar arrays. | Can SIMD-process per block; must handle valid lanes in the final block. |

In **ECS**, `MovementSystem` might need only `Position` and `Velocity`, avoiding loading `Health`, `Texture`, or AI data. Storing components in appropriate columns/chunks cuts useless memory traffic in hot loops. Yet **ECS does not equal SIMD** nor guarantee vectorization: queries, aliasing, cross-system reads/writes, structural updates, and data distribution still govern performance.

**Memory locality** and **cross-iteration dependence** are separate axes. A loop over contiguous `float[]` can have great cache locality yet still carry `a[i] += a[i-1]`. Conversely, a completely independent loop can read random addresses and suffer heavy cache misses. Analyze both.

### Fuse or Split Loops?

**Loop fusion** can keep intermediate values in registers/cache for immediate reuse in the next step. However, fusion can introduce extra branches or dependencies into previously independent loops, increase live values, and raise register pressure. **Loop fission** splits loops, sometimes helping compilers emit better SIMD when each pass touches fewer columns. **Tiling/blocking** keeps working sets in cache; it does not eliminate invalid dependencies.

Fuse or split only after checking semantics and cost. Two loops with identical bounds cannot necessarily be fused if the second needs data from future iterations or if side-effect order must be preserved.

## 11. When to Change Algorithms Instead of Forcing Compiler Vectorization

Useful transformations usually **restructure dependencies** rather than hiding them:

| Problem | Strategy to consider | What must stay true |
|---|---|---|
| Recurrence / prefix sum | Parallel scan or block-split with inter-block prefix pass | Ordering and associative arithmetic rules. |
| Single-variable reduction | Per-lane/block partial accumulators, then combine | Numeric bounds, overflow, and rounding tolerances. |
| Multi-write histogram | Per-worker local histograms merged at end; or atomics | No lost increments, no counter overflow. |
| Unclear aliasing | Non-overlapping contract, disjoint buffers, or runtime alias guard | Observable read/write relationships. |
| Multiple independent branches | SIMD masks, active-list grouping, or phased passes | Never run side effects of untaken branches. |
| Random accesses | Sort/group by key, cache blocking, improve indexing | Preserve ID–data links and order when needed. |
| Long loop with many tasks | Loop fission or blocked pipeline | Preserve dependencies and effect order. |

Every strategy introduces new costs: scans take multiple passes, local histograms cost RAM, grouping may need sorting or index building, and masks can compute inactive lanes. A **valid** parallel/vector solution can still be **slower than a simple scalar loop** on small data.

## 12. Reading Vectorization Feedback from the Compiler

Do not assume a loop was vectorized merely because the source looks simple. Many compilers offer **optimization reports** showing which loops were vectorized or skipped, and often why. Common flags (toolchain-version dependent):

```text
GCC (example):
  g++ -O3 -fopt-info-vec-optimized -fopt-info-vec-missed main.cpp

Clang (example):
  clang++ -O3 -Rpass=loop-vectorize \
    -Rpass-missed=loop-vectorize main.cpp
```

Messages may mention loop-carried dependence, unsafe memory dependence, unknown pointer aliasing, function calls, control flow, or vectorization being **unprofitable** per cost models. Do not treat a report alone as complete proof: compilers vectorize via varied strategies including runtime checks, while real speed depends on memory and data.

A practical workflow inspects three layers:

1. **Source and contracts:** understand iteration independence, aliasing, and data bounds.
2. **Optimization reports / machine code:** verify vector paths, scalar fallbacks, lane counts, and gather/scatter/mask ops where tools allow.
3. **Real performance measurements:** benchmark on target CPUs with representative data including buffer prep/conversion costs.

Never add force-vectorize flags, pragmas, or intrinsics before proving safety. They hurt maintainability and tie code to platforms; automatic compiler optimization is usually the right starting point for simple loops.

## 13. Testing Correctness Before Measuring Speed

When transforming a scalar loop to SIMD, verify the **output contract**, not just absence of crashes. Minimal checklist:

| Input / scenario | What to verify |
|---|---|
| Empty and single-element arrays | No out-of-bounds read/write; empty-input rule respected. |
| Element count not divisible by SIMD lane count | Proper *tail* and final-mask handling, no extra lanes computed. |
| Overlapping input–output memory | Test whatever overlap scenarios the contract allows. |
| Duplicate scatter indices | Preserves documented order or combining rule, no lost updates. |
| `active` all 0s, all 1s, random distribution | No skipped or miswritten lanes. |
| Negative numbers, extreme magnitudes, `NaN`, `Infinity` | Handled per arithmetic contract; never silently alter value policy. |
| Integer and counter boundaries | No overflow beyond specified limits. |
| Multi-threaded datasets | No data races; observable order satisfies requirements. |

**Baseline** should be a trusted scalar implementation with fixed inputs. Compare outputs according to rules: integers may demand exact equality; floats may need absolute/relative tolerances when contracts allow reordering. If bit-exact determinism is required, tolerance testing is **insufficient**.

In ECS or batched systems, also verify that identical indices across SoA/AoSoA columns still belong to the same entity, unused lanes stay untouched, and rescheduling systems does not alter update timing. **Well-typed yet misaligned data** bugs are especially insidious because they rarely throw exceptions.

## 14. Benchmarking: Count All Costs and Do Not Confuse Valid with Fast

Once the algorithm is correct, ask concrete performance questions: is the loop limited by memory bandwidth, cache misses, arithmetic ops, or coordination overhead? A fair benchmark plan:

1. **Keep the same contract:** scalar and vector versions share types, units, inputs, transforms, and error rules; never drop checks on one side silently.
2. **Test multiple scales:** datasets fitting in L1/L2, exceeding last-level cache, and exceeding RAM caches behave differently; never conclude from one size.
3. **Measure kernel and end-to-end:** isolate loop timing from typed-array creation, AoS→SoA conversion, grouping, buffer allocation, and API output writing.
4. **Control environment:** use equivalent optimization flags, run multiple trials, minimize background load, and log CPU/toolchain/compiler flags.
5. **Inspect machine code:** confirm scalar/SIMD paths and check whether the compiler emitted alias checks or extra branches.
6. **Observe multiple metrics:** median and p95 latency, elements/second throughput, peak memory, cache misses, branch misses, CPU utilization, and read/write byte counts if tools allow.
7. **Weigh maintenance complexity:** intrinsics or multiple temporary buffers may not pay off if gains are small or restricted to rare CPUs.

| Implementation | Correctness | Kernel speed | Extra memory | Conversion cost | Notes |
|---|---|---|---|---|---|
| Scalar on AoS | Verify | Measure | Measure | Measure | Readable baseline |
| Scalar/auto-vec on SoA | Verify | Measure | Measure | Measure | Columnar data |
| Masked SIMD | Verify | Measure | Measure | Measure | Depends on branch distribution |
| Blocked / AoSoA | Verify | Measure | Measure | Measure | Depends on block size |
| Per-lane/worker reduction | Verify | Measure | Measure | Measure | Incurs merge cost |

Leave hypothetical speeds out of the table. For instance, vectorizing an addition can raise kernel throughput yet leave API latency untouched if JSON decoding, DB queries, or network transfer is the real bottleneck. SIMD optimization must serve actual workloads, not isolated synthetic loops.

## 15. Checklist for Analyzing a Loop

Before writing intrinsics or forcing auto-vectorization, answer in order:

1. **Which data is read/written in each iteration?** List index sets and memory regions explicitly.
2. **Are there RAW, WAR, or WAW across iterations?** If so, state distances and directions.
3. **Is there uncontrolled aliasing?** Do input/output contracts allow overlap?
4. **Is there a special reduction or scan?** Can the operator regroup cleanly while staying arithmetically valid?
5. **Are there duplicate scatter targets, side-effecting calls, I/O, or exception ordering to preserve?**
6. **Are there branches or uneven per-lane step counts?** Are masks, grouping, or keeping scalar better?
7. **Is data laid out as AoS, SoA, or AoSoA?** What are gather, cache, and conversion costs?
8. **What is the compiler doing?** Do reports and machine code confirm valid vectorization?
9. **Are results still equivalent?** Test edge cases, tail lanes, overflow, and floating-point tolerances.
10. **Did real speed improve?** Benchmark on the target CPU across sizes including end-to-end overhead.

## 16. Practice Exercises

An analytics and simulation system holds millions of position, velocity, and active-state records. The team wants to apply SIMD to the loops below. Determine **whether iterations are independent, any dependency types, safe fixes**, and **required measurements**:

```cpp
// A. Independent transform
for (std::size_t i = 0; i < n; ++i)
    nextX[i] = x[i] + vx[i] * dt;

// B. Recurrence
for (std::size_t i = 1; i < n; ++i)
    state[i] = state[i - 1] + delta[i];

// C. Reduction
for (std::size_t i = 0; i < n; ++i)
    sum += values[i];

// D. Histogram / scatter
for (std::size_t i = 0; i < n; ++i)
    counts[bucket[i]] += 1;
```

1. For loop A, what preconditions on array lengths, aliasing, and `dt` finiteness keep the kernel safe? If `nextX = x + 1` in the same buffer, what changes?
2. For loop B, why is copying `state` to `previous` and reading `previous[i-1]` no longer equivalent to the original recurrence? When should you use parallel scan?
3. For loop C, explain accumulating per-lane sums and merging them; how must it be handled if bit-identical floating-point results are required?
4. For loop D, if `bucket[2] == bucket[5]`, what dependence arises? Compare atomic updates vs. block-local histograms in correctness, memory, and contention.
5. Given an `active` array, sketch using a mask to update only active particles. Why must you not blindly execute a side-effecting branch before selecting results?
6. Design a benchmark comparing AoS, SoA, AoSoA, and scalar/SIMD across small, medium, and large datasets, including confirming compiler vectorization, testing tail lanes, and measuring end-to-end time.

**Key takeaway:** Vectorization is safe only when iterations are independent or dependencies are **restructured equivalently**. RAW, WAR, WAW, reductions, aliasing, scatter, and control branches impose distinct constraints; none are solved merely by replacing `for` with SIMD. DOP thinking clarifies contracts, ownership, and processing paths, while SoA/AoSoA, batching, and SIMD are tools to optimize **after** proving correctness and measuring performance.
