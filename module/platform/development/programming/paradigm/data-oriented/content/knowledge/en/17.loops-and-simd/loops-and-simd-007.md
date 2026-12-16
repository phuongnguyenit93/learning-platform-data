# Handling Remainders When Element Count Is Not Divisible by Vector Width

## Learning Objectives

After this lesson, you will be able to:

1. Explain **SIMD** (*Single Instruction, Multiple Data*), **vector width**, **lane count**, and why datasets of \(N\) elements are usually not divisible by a group size of \(W\) elements.
2. Compute **full vector group count** and **remainder (tail)** accurately via integer division and modulo; handle \(N=0\), \(N<W\), \(N=W\), \(N=kW\), and \(N=kW+r\) properly.
3. Implement a **vector loop + scalar tail** without reading or writing out of memory bounds.
4. Compare **scalar epilogues**, **masked/predicated vector operations**, **padding**, **alignment-handling prologues**, and **variable vector lengths** across architectures.
5. Write illustrative TypeScript batching examples while distinguishing **grouped loops in JavaScript** from **hardware SIMD execution**.
6. Read and explain a C++ **AVX2 intrinsics** example plus an **AVX-512 masked tail** variant, knowing compilation conditions, CPU support, and out-of-bounds risks.
7. Identify cases where **remainders affect correctness**: reductions, convolutions, matrices, multi-column SoA, composite data, floating-point arithmetic, and side effects.
8. Design tests, instrumentation, and benchmarks evaluating **correctness, memory safety, throughput, latency, tail overhead, locality**, and data-conversion costs.

---

## 1. Core Problem: Not Every Array Fits an Exact Number of SIMD Groups

A scalar pass can update each element with one operation:

```typescript
for (let i = 0; i < values.length; i++) {
  values[i] = values[i] * 2;
}
```

SIMD can perform a similar operation across **multiple lanes** of a vector register in one group. Illustratively, a CPU supports a vector holding **8 float32 values** simultaneously:

```text
N = 19 elements, W = 8 float32 lanes/vector.

Indices:      0  1  2  3  4  5  6  7 | 8  9 10 11 12 13 14 15 |16 17 18
             └─────── vector 0 ──────┘ └─────── vector 1 ──────┘ └ tail ┘

Full groups: 2 groups, processing 16 elements.
Remainder:   3 elements, not yet processed.
```

If the loop runs only the two full groups, **the last three elements are skipped**. If it tries to load a third 8-lane vector starting at index 16, lanes 19–23 fall **outside the logical bounds** of the array.

The core question of **"Handling Remainders When Element Count Is Not Divisible by Vector Width"** is:

> How do we leverage SIMD for full-group data while processing every remaining element **exactly once**, without going out of bounds, triggering invalid side effects, or altering computation contracts?

This topic sits in the **Loops and SIMD** chapter of the **DATA_ORIENTED_PROGRAMMING** module. It connects two perspectives:

- **Data-Oriented Programming (DOP):** separating data and transformations, protecting boundary contracts, controlling mutation.
- **Data-Oriented Design (DOD):** data layout, uniform loops, cache locality, CPU registers, SIMD, and execution costs.

SIMD is **a tool**, not an end in itself: if a path waits on a database/network or has only a few elements, optimizing the tail with intrinsics may not be worth the effort.

## 2. From Register Width to Useful Lane Count

**Vector width** can be stated in two different units:

- **Register width in bits**: e.g., 128, 256, or 512 bits on specific instruction sets.
- **Lane count \(W\)**: number of data-type elements that fit in one register or are processed in one corresponding vector operation.

For elements of \(b\) bits and a vector of \(V\) bits, the intuitive formula is:

\[
W=\frac{V}{b}
\]

when the instruction set supports that operation on that element type across the full width.

| Example vector width | float32 (32-bit) | float64 (64-bit) | byte (8-bit) |
|---|---:|---:|---:|
| 128 bit | 4 lanes | 2 lanes | 16 lanes |
| 256 bit | 8 lanes | 4 lanes | 32 lanes |
| 512 bit | 16 lanes | 8 lanes | 64 lanes |

This table shows **theoretical bit capacity**, **not a guarantee** that every instruction/data type is supported on every CPU. For instance, AVX2 supports many 256-bit vector operations; a byte or integer instruction may have different conditions than float32. AVX-512 comprises multiple extensions; never assume every 512-bit-capable CPU supports every operation.

### 2.1. What Is a Lane?

Given an 8-lane float32 vector:

```text
vectorA = [a0, a1, a2, a3, a4, a5, a6, a7]
vectorB = [b0, b1, b2, b3, b4, b5, b6, b7]

vectorSum = vectorA + vectorB
          = [a0+b0, a1+b1, ..., a7+b7]
```

Each lane represents one element of the corresponding data type. Here, **the same addition** applies independently to each pair.

**Not every algorithm vectorizes easily:** a calculation with a dependence from `i-1` to `i`, per-element I/O, or stopping immediately on the first error usually needs a different organization.

### 2.2. \(W\) Is Not Necessarily Fixed Across All Architectures

In instruction sets like x86 SSE/AVX, source code typically selects a specific register width at compile time. In variable-vector-length models like **Arm SVE** or **RISC-V Vector**, the actual lane count can depend on hardware implementation and runtime configuration.

Hence, think in terms of **"how many lanes are active in this step,"** rather than hard-coding "SIMD always equals 8 elements."

## 3. Core Formula: Dividing Into Full Groups and Remainder

Given:

- \(N\): logical element count to process, a non-negative integer.
- \(W\): elements per vector group, a positive integer.
- \(q=\lfloor N/W\rfloor\): number of full vector groups.
- \(r=N\bmod W\): remainder elements.

Then:

\[
N=qW+r,\qquad 0\le r<W.
\]

End position of the full-vector region:

\[
L=qW=N-r.
\]

The slice `[0, L)` contains elements processed by full vectors; `[L, N)` contains **exactly \(r\)** remaining elements. The half-open interval `[a,b)` includes indices from `a` through `b-1`.

### 3.1. Boundary Case Table

With \(W=8\):

| \(N\) | \(q=\lfloor N/8\rfloor\) | \(r=N\bmod8\) | Vector processed | Scalar tail |
|---:|---:|---:|---|---|
| 0 | 0 | 0 | None | None |
| 1 | 0 | 1 | None | Index 0 |
| 7 | 0 | 7 | None | Indices 0–6 |
| 8 | 1 | 0 | Indices 0–7 | None |
| 9 | 1 | 1 | Indices 0–7 | Index 8 |
| 15 | 1 | 7 | Indices 0–7 | Indices 8–14 |
| 16 | 2 | 0 | Indices 0–15 | None |
| 19 | 2 | 3 | Indices 0–15 | Indices 16–18 |
| 24 | 3 | 0 | Indices 0–23 | None |

**Why test \(N<W\)?** Because there are zero full vectors, yet real data must still be processed. An algorithm containing only a SIMD loop would skip short inputs completely.

**Why test \(N=0\)?** To ensure we never read `a[0]` or build meaningless masks when there is no data. Many APIs treat empty arrays as valid inputs.

### 3.2. Computing in TypeScript

```typescript
type TailPlan = Readonly<{
  count: number;
  width: number;
  fullGroups: number;
  vectorEnd: number;
  remainder: number;
}>;

function planTail(count: number, width: number): TailPlan {
  if (
    !Number.isSafeInteger(count) ||
    !Number.isSafeInteger(width) ||
    count < 0 ||
    width <= 0
  ) {
    throw new RangeError(
      "count must be a non-negative integer; width must be a positive integer"
    );
  }

  const fullGroups = Math.floor(count / width);
  const remainder = count % width;
  const vectorEnd = count - remainder;

  return {
    count,
    width,
    fullGroups,
    vectorEnd,
    remainder
  };
}

console.log(planTail(19, 8));
// {
//   count: 19, width: 8, fullGroups: 2,
//   vectorEnd: 16, remainder: 3
// }
```

In JavaScript, `%` is the remainder operator per language semantics. For safe integers `count >= 0` and `width > 0`, `remainder` lies in `0..width-1` matching the lesson's model.

**Do not use bitwise shifts** like `count >> 3` as a blanket replacement for dividing by 8: JavaScript bitwise operators coerce values to 32-bit integers, corrupting large values.

## 4. Most Basic Pattern: Vector Loop + Scalar Tail

Common structure:

```text
vectorEnd = N - N % W

for (i = 0; i < vectorEnd; i += W):
    process W elements via SIMD

for (i = vectorEnd; i < N; i++):
    process each remainder element scalar
```

The names **scalar epilogue** or **scalar tail** emphasize scalar processing **after** the vector section.

### 4.1. Proving Complete and Disjoint Coverage

With \(L=N-(N\bmod W)\):

- The vector loop processes blocks starting at `0, W, 2W, ..., L-W` when \(L>0\).
- Each block covers \(W\) lanes, i.e., indices `[kW,(k+1)W)`.
- Block intervals are **disjoint** and union to `[0,L)`.
- The scalar loop processes each index in `[L,N)`.
- `[0,L)` and `[L,N)` are disjoint and union to `[0,N)`.

Thus **every valid element is processed exactly once**. This proof is independent of width, provided \(W>0\) and arithmetic does not overflow the language's integer range.

### 4.2. Why Does `i + W <= N` Require Care?

Many examples write:

```cpp
for (std::size_t i = 0; i + width <= count; i += width) {
    // Process one full vector.
}
```

For unsigned integers when `i` is near the maximum value, `i + width` can **wrap around**. Real arrays rarely approach that limit, yet the expression lacks a general mathematical guarantee.

A clearer way:

```cpp
const std::size_t vector_end =
    count - count % width;

for (std::size_t i = 0; i < vector_end; i += width) {
    // i <= vector_end - width, so the next step
    // cannot exceed count for any valid count.
}
```

Never compute `ceil(count / width) * width` just to find loop limits: rounding up can exceed `count` and risk out-of-bounds reads if misused.

### 4.3. Distinguishing Logical Length from Allocated Capacity

A buffer may allocate **24 float32 slots** while holding only **19 logical elements**. Here:

- `logicalCount = 19`.
- `physicalCapacity = 24`.

Tail processing must obey the **contract**: whether reading/writing padding is permitted, whether padding is initialized, and whether padding can leak into outputs.

A larger backing buffer does not by itself prove reading past logical length is always valid. If bytes past `logicalCount` belong to another record, hold uninitialized memory, or carry sensitive data, reading/writing past logical bounds can cause serious bugs.

## 5. TypeScript: Illustrating Lane Grouping Without Pretending Real SIMD

TypeScript/JavaScript has no standard AVX2 intrinsics syntax like C++. Splitting a loop into 8-element groups in TypeScript illustrates **algorithmic structure** only. Runtimes may JIT/vectorize under certain conditions, yet you **must not claim CPU SIMD is used** without checking generated code or a profiler.

### 5.1. Independent Scalar Reference

```typescript
function addScalar(
  a: Float32Array,
  b: Float32Array
): Float32Array {
  if (a.length !== b.length) {
    throw new RangeError("a and b must have equal length");
  }

  const result = new Float32Array(a.length);

  for (let i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
  }

  return result;
}
```

`Float32Array` stores 32-bit floats on reads/writes; `+` in JavaScript uses `number` semantics before storing back as float32. For pairwise addition, output values have float32 precision.

### 5.2. Chunked Loop with Scalar Tail

```typescript
function addInGroups(
  a: Float32Array,
  b: Float32Array,
  width: number
): Float32Array {
  if (a.length !== b.length) {
    throw new RangeError("a and b must have equal length");
  }

  const plan = planTail(a.length, width);
  const result = new Float32Array(a.length);

  // This is a JS loop grouping, not guaranteed vector instructions.
  for (let base = 0; base < plan.vectorEnd; base += width) {
    for (let lane = 0; lane < width; lane++) {
      const index = base + lane;
      result[index] = a[index] + b[index];
    }
  }

  // Epilogue: remainder handled separately.
  for (let i = plan.vectorEnd; i < plan.count; i++) {
    result[i] = a[i] + b[i];
  }

  return result;
}
```

This function has important properties:

- Never touches `i >= N`.
- Never leaves trailing elements at default 0 when they needed addition.
- Supports \(W=1\), \(W>N\), \(N=0\) because `planTail` validates ranges.
- Allocates a new output without mutating inputs.
- If `width` is huge, the inner loop still processes element by element—there is no magic SIMD here.

### 5.3. Testing with a Non-Divisible Count

```typescript
const a = new Float32Array([
  1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
]);

const b = new Float32Array([
  10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110
]);

const grouped = addInGroups(a, b, 8);
const reference = addScalar(a, b);

console.log(Array.from(grouped));
// [11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121]

console.log(Array.from(reference));
// [11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121]
```

Here \(N=11\), \(W=8\), so final indices `8, 9, 10` belong to the tail. Omitting the scalar epilogue leaves those three slots at 0 from the new buffer—**a logic bug easily missed if tests only use N divisible by 8**.

### 5.4. Zero-Initialized Output Is Not a Correctness Check

`new Float32Array(N)` creates a zero-initialized buffer. If the true formula happens to output 0 at skipped indices, naive tests can miss the bug.

In tests, choose inputs whose outputs are distinguishable at every index, or track **sentinel/coverage counters** in reference checks. Never treat "no crash" as proof every lane was processed.

## 6. C++ AVX2 Example: Array Addition with a Safe Scalar Tail

To see real SIMD, look at a **C++ example using AVX2 intrinsics**. For float32, a 256-bit vector holds **8 lanes**.

**Scope:** assumes buffers `a`, `b`, and `out` hold at least `n` valid elements; output regions do not partially overlap in a way creating cross-load/store dependencies. Exact overlap `out == a` or `out == b` is safe for independent element-wise addition, yet do not arbitrarily pass pointers at differing overlapping offsets. Tests use `std::vector` to guarantee allocation.

### 6.1. Function with AVX2 Branch and Fallback

```cpp
#include <cstddef>
#include <cstdint>
#include <vector>
#include <cassert>
#include <cmath>

#if defined(__AVX2__)
  #include <immintrin.h>
#endif

void add_arrays(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
#if defined(__AVX2__)
    constexpr std::size_t W = 8;
    const std::size_t vector_end = n - n % W;

    std::size_t i = 0;
    for (; i < vector_end; i += W) {
        // loadu: does not require 32-byte aligned addresses.
        const __m256 va = _mm256_loadu_ps(a + i);
        const __m256 vb = _mm256_loadu_ps(b + i);
        const __m256 vc = _mm256_add_ps(va, vb);

        _mm256_storeu_ps(out + i, vc);
    }

    // Handle elements from vector_end to n - 1.
    for (; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
#else
    // Fallback path not requiring AVX2.
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
#endif
}

int main() {
    for (std::size_t n = 0; n <= 33; ++n) {
        std::vector<float> a(n);
        std::vector<float> b(n);
        std::vector<float> out(n);

        for (std::size_t i = 0; i < n; ++i) {
            a[i] = static_cast<float>(i);
            b[i] = static_cast<float>(i * 2);
        }

        add_arrays(a.data(), b.data(), out.data(), n);

        for (std::size_t i = 0; i < n; ++i) {
            assert(out[i] == a[i] + b[i]);
        }
    }
}
```

**Why does the first loop stay in bounds?**

- `vector_end` is a multiple of 8 no greater than `n`.
- Every iteration executes with `i < vector_end`.
- In each pass, the last accessed element is `i + 7 < vector_end <= n`.
- `_mm256_loadu_ps` and `_mm256_storeu_ps` are called only for **8 elements guaranteed to reside in the arrays**.
- The scalar tail never reads address `n`.

### 6.2. CPU Executability

`#if defined(__AVX2__)` only tells which **branch gets compiled** when target flags enable AVX2. Compiling an entire binary with AVX2 and running it on a non-supporting CPU/OS can crash with **illegal instruction**. This is **not runtime detection**.

In applications targeting diverse CPUs, you can:

1. Compile scalar and AVX2 variants with appropriate flags/targets.
2. Enter the AVX2 branch only after checking CPU/OS capabilities (or using reliable multiversioning/dispatch).
3. Always keep a scalar fallback.
4. Test all supported binaries and CPU configurations.

Never assume "x86-64 implies AVX2"; support and OS configuration vary.

### 6.3. Aligned vs. Unaligned Loads

`_mm256_loadu_ps` is an unaligned load; it does not require `a + i` to be 32-byte aligned. Conversely, `_mm256_load_ps` requires proper alignment; misuse can fault or cause invalid behavior depending on platform.

Alignment and performance are **distinct** from tail handling:

- **Tail:** remaining element count smaller than `W`.
- **Alignment:** whether the starting address aligns to the desired boundary.

A perfectly aligned buffer still has a tail when \(N\bmod W\ne0\). Conversely, data with \(N\) divisible by `W` can still be unaligned.

## 7. Masked/Predicated Vector Tail: Handling Remaining Lanes in One Vector

Some instruction sets support **mask registers / predication**, activating only valid lanes in load, compute, and store operations.

With \(N=19\), \(W=8\):

```text
vector 0: [● ● ● ● ● ● ● ●]
vector 1: [● ● ● ● ● ● ● ●]
tail:     [● ● ● ○ ○ ○ ○ ○]

●: valid lane, must be processed.
○: lane outside logical bounds, must not read/write past buffer.
```

This is commonly called a **masked tail**. It can reduce scalar epilogue overhead in some workloads, though payoff depends on CPU, ISA, tail length, and operation type.

### 7.1. Distinguish Data Masking from Masked Memory Access

An **incorrect** pattern:

```text
Wrong:
    vector = unmasked_load(a + vectorEnd)   // reads all W lanes
    vector = blend(vector, 0, mask)         // filters lanes afterward

If only r < W elements are validly allocated,
unmasked_load already read out of bounds before blending.
```

A mask discarding results **after loading** does not make an out-of-bounds load safe.

You must use **load/store instructions with memory-access-guarding mask semantics**, guarantee allocated/initialized padding, or handle the tail scalar. Every ISA has specific rules: **never infer from the word "mask" alone that every access is fault-suppressing**.

### 7.2. AVX-512F Example for float32 with a Masked Tail

A second example for CPUs with AVX-512F and **16-lane** float32 vectors:

```cpp
#include <cstddef>

#if defined(__AVX512F__)
  #include <immintrin.h>

void add_avx512_masked(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    constexpr std::size_t W = 16;
    const std::size_t vector_end = n - n % W;

    std::size_t i = 0;
    for (; i < vector_end; i += W) {
        const __m512 va = _mm512_loadu_ps(a + i);
        const __m512 vb = _mm512_loadu_ps(b + i);
        const __m512 sum = _mm512_add_ps(va, vb);
        _mm512_storeu_ps(out + i, sum);
    }

    const std::size_t tail = n - i;
    if (tail != 0) {
        // 1 <= tail <= 15, so 1u << tail is valid.
        const __mmask16 mask =
            static_cast<__mmask16>((1u << tail) - 1u);

        const __m512 va =
            _mm512_maskz_loadu_ps(mask, a + i);
        const __m512 vb =
            _mm512_maskz_loadu_ps(mask, b + i);

        const __m512 sum = _mm512_add_ps(va, vb);
        _mm512_mask_storeu_ps(out + i, mask, sum);
    }
}
#endif
```

**Points to remember:**

- `_mm512_maskz_loadu_ps` loads only mask-enabled lanes and zeroes inactive lanes per the intrinsic/ISA contract.
- `_mm512_mask_storeu_ps` stores only enabled lanes.
- Elements from `n` onward are excluded from enabled lanes.
- `if (tail != 0)` skips tail ops when \(N\) is divisible by 16.
- `tail` is always in `0..15`. Shifting `1u << tail` never reaches `tail=32`, avoiding undefined shift-width behavior on `unsigned int` here.
- This code requires AVX-512F compilation and a supporting CPU/OS; multi-target products need runtime dispatch/fallbacks.

**Do not assert masked tails are always faster than scalar tails.** Mask ops, decode/dispatch, and CPU frequency differences on certain architectures create trade-offs. When average tails are 1–2 elements, a scalar fallback can be quite sensible.

## 8. Padding: Rounding Up Allocations Instead of Separate Tail Logic

One approach is **allocating extra padding** so physical length becomes a multiple of `W`:

\[
N_{\text{padded}}=\left\lceil\frac NW\right\rceil W.
\]

For example, \(N=19,W=8\) ⇒ \(N_{\text{padded}}=24\).

```text
Logical:  [x0 x1 ... x18]
Physical: [x0 x1 ... x18 pad pad pad pad pad]
                         └──── 5 extra lanes ────┘
```

If **processing the entire physical region is allowed** and padding is initialized, the code can run three full vectors. Yet padding is not the default choice: it **changes the size contract**, requires ownership, and can produce unwanted side effects.

### 8.1. Computing Padded Size Without Overflow

Rounding formulas like `((N+W-1)/W)*W` can overflow at `N+W-1` before division. With bounded integers, compute remainder first:

```typescript
function paddedCount(count: number, width: number): number {
  const plan = planTail(count, width);
  const needed =
    plan.remainder === 0 ? 0 : width - plan.remainder;

  if (count > Number.MAX_SAFE_INTEGER - needed) {
    throw new RangeError("Padded size exceeds safe integer");
  }

  return count + needed;
}

console.log(paddedCount(19, 8)); // 24
console.log(paddedCount(16, 8)); // 16
console.log(paddedCount(0, 8));  // 0
```

Checking `Number.MAX_SAFE_INTEGER` protects only JavaScript numeric math; **it does not guarantee** the runtime lets you allocate a typed array that large. Allocators and memory limits must still be respected.

### 8.2. Padding Values Must Match the Operation

For sum reductions, padding elements can use **0** since \(x+0=x\). For products, **1**. For max/min, the mathematical identity values are \(-\infty\)/\(+\infty\) per operation semantics; however, **NaN, sentinels, uninitialized values, and non-numeric policies** must be explicitly addressed.

You cannot blindly put 0 into every padded buffer:

| Operation | Typical padding value if reduced | Risk |
|---|---|---|
| Sum of numbers | 0 | Float error if addition order shifts |
| Product of numbers | 1 | Overflow/underflow, NaN |
| Max | \(-\infty\) | If NaN allowed, max definitions vary |
| Min | \(+\infty\) | Similar NaN and comparator issues |
| Mean | Sum uses 0, **count uses logical N only** | Dividing by padded N produces wrong mean |
| Count matching elements | Padded lanes must not be counted | Predicate might match padding value |
| Emit output by ID | Must never output padded lanes | Risk of emitting phantom records |
| Per-element side effect | Padding must never trigger effects | Spurious I/O or event writes |

### 8.3. Physical Padding Differs from Adding Domain Elements

When an API says there are **19 sensors**, you cannot bump sensor count to **24** merely to suit SIMD. Padding must stay an internal detail, with outputs publishing only the 19 logical elements.

In AoS/SoA, columns can share padding while still preserving **the entity → index mapping** within the valid slice. Never let "dummy entities" in the tail enter alerting, billing, or query logic.

### 8.4. Comparing Padding with Scalar Tails

- **Padding:** can simplify the inner loop; trades off extra allocation, initialization, and processing dummy lanes.
- **Scalar tail:** no extra allocation; processes a short slice simply and safely.
- **Masked tail:** keeps vector width while enabling only valid lanes; needs ISA support and correct masking.
- **Variable vector length:** on supporting ISAs, sets active lane count per remaining elements.

Choose by workload, not by a feeling that "always-vector code is optimal."

## 9. Alignment Prologues and Tails Are Two Separate Problems

When an input address is misaligned relative to a desired vector boundary, the compiler or programmer may run a **scalar prologue** up to the aligned address, then the main vector loop, and finally the tail.

```text
[scalar head] [vector full blocks] [scalar or masked tail]
   prologue          main                  epilogue
```

For example, needing 32-byte alignment while the pointer starts off by 8 bytes. With 4-byte float32s, peeling a few leading elements reaches an aligned address. **The number of elements peeled depends on address, element size, and alignment rules**, not on \(N\bmod W\).

### 9.1. Two Cases to Distinguish

- **Unaligned load/store:** intrinsics like `_mm256_loadu_ps` avoid strict alignment requirements and often beat manual peeling.
- **Aligned load/store:** to use alignment-requiring instructions, verify the address truly meets the requirement, not merely that `i` is a multiple of `W`.

If `a`, `b`, and `out` have **different alignment offsets**, peeling for `a` does not align the others. Pick instructions or layouts matching actual addresses.

### 9.2. Benefits Are Not Always Large

On modern CPUs, unaligned loads/stores are often fairly fast when not crossing unfavorable boundaries. Adding manual prologues and branches can complicate code with negligible benefit.

Perform peeling only under **clear safety preconditions** and with measured gains.

## 10. Loop Unrolling and Tails of Larger Groups

Another optimization is **unrolling**: processing multiple vectors per loop iteration.

Suppose each vector has \(W=8\) lanes and unroll factor \(U=4\). One main loop iteration processes:

\[
B=U\times W=32\text{ elements}.
\]

When \(N=77\):

```text
Two unrolled passes: 2 × 32 = 64
Remaining full vec:  1 × 8  =  8
Scalar tail:         5
Total:              64 + 8 + 5 = 77
```

Three-tier pattern:

```text
i = 0

while i + B <= N:
    process U full vectors
    i += B

while i + W <= N:
    process 1 full vector
    i += W

while i < N:
    process 1 element
    i += 1
```

**In production integer code**, compute bounds via `N - N%B` and `N - N%W` to avoid overflow in `i+B`. Across multi-tier loops, prove intervals remain disjoint.

### 10.1. Why Not Handle the Entire Post-Unroll Tail Scalar?

Stopping unrolled work at 64 and running scalar for all 13 remaining elements misses a full 8-lane vector. A two-tier vector structure captures full vector blocks before falling back to the true tail.

Yet unrolling has trade-offs:

- Code size and instruction cache pressure.
- Register pressure and spilling.
- Branch count and hardware scheduler behavior.
- Memory access patterns and dependencies.
- Overhead when arrays are usually very short.

Do not manually write large unrolls when the compiler already optimizes well or instruction cache becomes a bottleneck.

## 11. Auto-Vectorization and Compiler-Generated Tail Handling

In many cases, a **simple scalar loop** lets the compiler auto-vectorize:

```cpp
#include <cstddef>

void add_plain(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
```

An optimizing compiler may generate:

1. Trip-count check to decide if vectorization is worthwhile.
2. Runtime alias/alignment checks if needed.
3. A vector loop for full blocks.
4. A scalar tail or masked tail.
5. A scalar fallback for short inputs or unmet checks.

All of this **depends on compiler, build flags, target ISA, aliasing preconditions, and operation type**. Writing `for` never guarantees vectorization.

### 11.1. Diagnosing Why a Compiler Did Not Vectorize

Common causes:

- Loop-carried dependencies.
- Output and input pointers can **overlap** such that write order affects reads.
- Un-inlined function calls or side effects.
- Complex conditional branching.
- Loop trip count typically too short.
- Data layout lacks suitable load/store patterns.
- Exact arithmetic/exception or fixed ordering rules blocking transformation.
- Build flags missing optimization or target ISA selection.

Before writing intrinsics, **inspect compiler vectorization reports or disassembly** on your toolchain. Adjusting layout and alias contracts can let the compiler generate good code while keeping a simple implementation.

### 11.2. Never Trade Correctness for Vectorizability

Some "fast math" flags allow compilers to change floating-point rules, assume no NaN/Infinity, or reassociate additions. That can violate computation contracts.

For money, scores, reproducible statistics, and auditing systems, choose **data types, precision, overflow handling, ordering, and equivalence rules** before enabling relaxed flags.

## 12. Reductions: Remainders Are Not Just Missing Stores

For element-wise transforms like `out[i]=a[i]+b[i]`, each index is independent. For **reductions** such as sum, max, min, or dot product, remainder elements must **merge accurately into the accumulated result**.

### 12.1. Summing with Lane Accumulators

Assume a vector has \(W=4\) lanes, \(N=10\):

```text
Data:          x0 x1 x2 x3 | x4 x5 x6 x7 | x8 x9
accumulator:   a0 a1 a2 a3

After 2 vectors:
 a0 = x0 + x4
 a1 = x1 + x5
 a2 = x2 + x6
 a3 = x3 + x7

Reduce lane accumulators:
 total = a0 + a1 + a2 + a3

Scalar tail:
 total += x8
 total += x9
```

All 10 elements are counted accurately **as a multiset**.

However, addition order **differs** from scalar left-to-right `x0..x9`. With float32/float64, addition is not strictly associative: results can differ in low-order bits.

### 12.2. Reference and Grouped Reduction in TypeScript

```typescript
function sumReference(values: Float32Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i];
  }
  return total;
}

function sumByLanes(
  values: Float32Array,
  width: number
): number {
  const plan = planTail(values.length, width);
  const laneSums = new Float64Array(width);

  for (let base = 0; base < plan.vectorEnd; base += width) {
    for (let lane = 0; lane < width; lane++) {
      laneSums[lane] += values[base + lane];
    }
  }

  let total = 0;
  for (let lane = 0; lane < width; lane++) {
    total += laneSums[lane];
  }

  for (let i = plan.vectorEnd; i < values.length; i++) {
    total += values[i];
  }

  return total;
}
```

`sumByLanes` illustrates separating lane accumulators and tail, **not guaranteed SIMD execution**. `Float64Array` keeps accumulators in double precision in JavaScript; to compare against native SIMD float32 accumulators, match **accumulator type and rounding rules**.

**Contracts to distinguish:**

- **Exact element set:** every element was included once.
- **Ideal mathematical exactness:** true real-number sum.
- **Bitwise exactness:** execution order and precision must be controlled.

Tests can use **tolerances** where permitted by the problem; if bitwise reproducibility is required, design a fixed reduction order or deterministic summation algorithm.

### 12.3. Mean: Never Divide by Padded Length

Suppose \(N=10,W=8\), padded to 16 elements with zeroes. Sum of real values stays unchanged, yet:

\[
\mathrm{mean}=\frac{\sum_{i=0}^{9}x_i}{10}
\]

**not** divided by 16.

If a pipeline counts lanes or records for statistics, distinguish **logical count** from **physical capacity**.

### 12.4. Max/Min Need Proper Initial Values

Using `0` to initialize max on an all-negative array fails:

```typescript
const values = [-7, -3, -10];

// Wrong if initialized to max = 0: result becomes 0 despite no 0 element.
```

For max, initial values are typically \(-\infty\) or the first element when non-empty. If `NaN` is permitted, explicitly define whether `NaN` is ignored, propagated, or rejected. Tails/padding must preserve the same policy.

## 13. Why Masked Tails Do Not Solve Cross-Lane Dependencies

SIMD fits when lane operations are **independent**. Tail masking says only **which lanes are valid**; it never removes cross-element dependencies.

Prefix sum example:

\[
y_i=\sum_{j=0}^{i}x_j.
\]

`y[i]` depends on prior elements' results. You cannot replace it with independent vector steps plus a tail and stay correct. You need a **parallel prefix/scan** algorithm carrying state across blocks and handling the tail properly.

Similarly:

- **Moving averages** need neighboring elements.
- **Convolutions** have leading/trailing halos.
- **Time-stepped simulations** may depend on freshly updated state.
- **State machines** must process events in order.
- **Early exits** must return the earliest matching element in source order.

A tail mask never turns these into independent-lane maps.

### 13.1. Preserving Order in First-Match Search

If an API requires the **smallest** index exceeding a threshold, vector comparisons produce a bitmask of matching lanes. Correct execution must:

1. Inspect vector blocks **in ascending index order**.
2. Within the bitmask, pick the **lowest-index enabled lane**.
3. Check the tail in matching order.

If chunks run concurrently across workers, pick the globally smallest index, not "whichever worker finishes first."

### 13.2. Fail-Fast and First Error

If each element can fail, a vector processing multiple lanes at once may spot multiple errors. Policy must decide:

- Stop at the first error by index, or collect all errors?
- Is evaluating elements after an error allowed?
- Did any side effects occur before detecting the error?
- Which records count as committed?

For all-or-nothing batches, split **full validation** from **transform/commit**, avoiding mixing SIMD optimizations with half-applied effects.

## 14. Matrices, Rows, and Per-Dimension Remainders

A row-major matrix with \(R\) rows and \(C\) columns:

\[
\operatorname{offset}(r,c)=rC+c.
\]

When processing **row-by-row** with \(C=13\) elements per row and \(W=8\), each row has:

- 1 full vector covering columns 0–7.
- 5 tail elements covering columns 8–12.

```text
Row 0: [ 8 SIMD elements ][ 5 tail elements ]
Row 1: [ 8 SIMD elements ][ 5 tail elements ]
Row 2: [ 8 SIMD elements ][ 5 tail elements ]
```

### 14.1. Never "Accidentally" Read Into the Next Row

If computations require **independent rows**, a vector load crossing from the end of one row into the start of the next can be wrong even though addresses stay inside the same physical buffer.

For example:

- Row-wise convolutions need row boundaries.
- Row-wise means must count exact \(C\).
- Each row may carry its own state or threshold.
- Per-row padding may hold logically invalid bytes.

Therefore index using **row length and row stride**, not just total size \(R\times C\).

### 14.2. TypeScript: Row-Wise Transform with Tail

```typescript
function scaleRowsInGroups(
  input: Float32Array,
  rows: number,
  cols: number,
  factor: number,
  width: number
): Float32Array {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols) ||
    rows * cols !== input.length ||
    !Number.isFinite(factor)
  ) {
    throw new RangeError("Invalid matrix or factor");
  }

  const rowPlan = planTail(cols, width);
  const output = new Float32Array(input.length);

  for (let row = 0; row < rows; row++) {
    const base = row * cols;

    for (let col = 0; col < rowPlan.vectorEnd; col += width) {
      for (let lane = 0; lane < width; lane++) {
        const i = base + col + lane;
        output[i] = input[i] * factor;
      }
    }

    for (let col = rowPlan.vectorEnd; col < cols; col++) {
      const i = base + col;
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

This handles **one tail per row**. It fits per-row-independent operations; if the task merely scales every element without distinguishing rows, you can scan the entire flat array with **one total tail**. Both choices differ in performance, yet pick only after verifying the contract.

### 14.3. Pitch and Padded Row Stride

Some images/matrices have `rowStride > cols` because rows align to blocks. Then:

\[
\operatorname{offset}(r,c)=r\cdot rowStride+c.
\]

Never assume `r * cols + c` when physical storage uses a different stride. A missed tail bug might appear only at the right edge of images, hiding when tests use tidy sizes like 64×64.

## 15. SoA, Multiple Columns, and Consistent Tails

In **Structure of Arrays (SoA)**, transformations touch multiple columns sharing **the same entity index**:

```text
entityIds:      [id0 id1 id2 ... idN-1]
positionX:      [ x0  x1  x2 ...  xN-1]
velocityX:      [vX0 vX1 vX2 ... vXN-1]
enabled:        [  1   0   1 ...    1 ]
```

If \(N=19\), \(W=8\), all involved columns must hold **19 logical elements** and share the entity → index mapping. Never process `positionX` through index 18 while `velocityX` stops at 15.

### 15.1. Batch Update Example with Scalar Tail

```typescript
type MotionColumns = Readonly<{
  positionX: Float32Array;
  velocityX: Float32Array;
  enabled: Uint8Array;
}>;

function advanceMotionOwned(
  data: MotionColumns,
  dt: number,
  width: number
): void {
  const n = data.positionX.length;

  if (
    data.velocityX.length !== n ||
    data.enabled.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new RangeError("Column mismatch or non-finite dt");
  }

  const plan = planTail(n, width);

  for (let base = 0; base < plan.vectorEnd; base += width) {
    for (let lane = 0; lane < width; lane++) {
      const i = base + lane;
      if (data.enabled[i] !== 0) {
        data.positionX[i] += data.velocityX[i] * dt;
      }
    }
  }

  for (let i = plan.vectorEnd; i < n; i++) {
    if (data.enabled[i] !== 0) {
      data.positionX[i] += data.velocityX[i] * dt;
    }
  }
}
```

**This remains a JavaScript loop grouping**, not guaranteed CPU SIMD. The function **mutates `positionX` in place**: use only when the caller holds exclusive buffer ownership and no reader expects an unchanged snapshot.

### 15.2. Two-Step Arithmetic and FMA

Compilers/hardware can use **fused multiply-add (FMA)** to compute `position + velocity * dt`, performing multiply and add in one operation with different rounding than two separate ops. If results must match a scalar reference bit-for-bit, define FMA policy and data types explicitly.

Float32 operations in native SIMD can round differently from JavaScript `number` arithmetic written into a `Float32Array`. In systems demanding identical bits across CPUs, never promise bitwise equality from algebraic formula similarity alone.

### 15.3. Tail Performance When Active Entity Ratio Is Very Low

If most `enabled[i]=0`, scanning every column can be wasteful. Consider compacting active entities into an active list, bitset, or index array rather than optimizing only the scalar tail.

**Choose the algorithm and working dataset first**, then tune vector width.

## 16. Filter/Compaction: Output Length Also Has a Tail

A common data-oriented problem filters \(N\) elements down to \(K\) retained elements:

```text
Input: [4, 9, 2, 7, 8, 1, 6]
Keep evens: [4, 2, 8, 6]
N = 7, K = 4
```

SIMD comparisons yield a mask of predicate-matching lanes, yet **output count per vector varies**. You cannot always store all `W` lanes into a dense output without leaving holes or overwriting adjacent data.

Separate into:

1. **Load/compare masks** handling the input remainder.
2. **Compact/compress/scan** matching lanes.
3. Advance output cursor by **kept lane count**, not blindly by \(W\).
4. Ensure output capacity and order if stability is required.

### 16.1. Reference Stable Filter

```typescript
function filterEvenStable(source: Int32Array): Int32Array {
  const retained: number[] = [];

  for (let i = 0; i < source.length; i++) {
    if (source[i] % 2 === 0) {
      retained.push(source[i]);
    }
  }

  return Int32Array.from(retained);
}
```

This preserves matching element order. A SIMD implementation can optimize masking/compaction, yet **must emit exact order and exact logical length \(K\)**.

### 16.2. Never Store a Full Vector When Keeping Only a Few Lanes

A dangerous bug is storing all 8 values to `output + cursor` when only 3 lanes match, then advancing `cursor += 3`. That store can:

- Write past output end if capacity fits only \(K\).
- Overwrite values from earlier/later vectors.
- Expose invalid lanes.
- Appear to work on simple cases yet fail when predicate density shifts.

Use supported **compress-store** instructions, scalar stores for enabled lanes, or a bounded temporary buffer copying only kept count.

### 16.3. When Output Differs in Size from Input

Some APIs use **two passes**: pass 1 counts retained elements; pass 2 allocates exact size and writes outputs. Others allocate up to \(N\), write `K` items, and return a `K`-length view/slice. Both trade allocation/bandwidth and require guarding capacity math.

## 17. Gather/Scatter with Tails: Valid Indices Cannot Be Inferred Automatically

A vectorized gather reads:

\[
y_j=x_{index_j}.
\]

There are two bounds:

1. **Request list tail**: remaining `j` count less than \(W\).
2. **Source bounds**: every `index_j` must lie in `0..source.length-1`.

A masked tail **handles only type 1**, never proving gather indices inside active lanes are valid.

### 17.1. Validated Scalar Reference Example

```typescript
function gatherValidated(
  source: Float32Array,
  indices: Uint32Array
): Float32Array {
  const result = new Float32Array(indices.length);

  for (let i = 0; i < indices.length; i++) {
    const sourceIndex = indices[i];

    if (sourceIndex >= source.length) {
      throw new RangeError("Gather index out of source bounds");
    }

    result[i] = source[sourceIndex];
  }

  return result;
}
```

Moving to SIMD gather, **every enabled lane** must hold a validated index before loading. Disabled tail lanes must never issue memory reads.

### 17.2. Scatter Also Has Write Conflicts

If two lanes scatter to **the same output index**, write order and conflict behavior matter. Never assume "last lane wins" unless the ISA/algorithm and contract explicitly specify it.

With concurrent workers or atomics, data races and memory ordering also apply. Correct tail handling **does not replace synchronization**.

## 18. Multi-Configuration Vector Widths and Runtime Dispatch

A system might run on:

- CPUs supporting only scalar or 128-bit vectors.
- CPUs with 256-bit AVX2.
- CPUs with AVX-512 for specific operation types.
- Arm CPUs supporting NEON or SVE.
- RISC-V CPUs supporting vector extensions, if available.

Thus lane count \(W\) and tail strategies can vary by code path.

### 18.1. Stable Interface, Varying Implementation

```text
                   ┌─ scalar fallback
process(data, N) ──┼─ SIMD 128-bit + scalar tail
                   ├─ SIMD 256-bit + scalar/masked tail
                   ├─ SIMD 512-bit + masked tail
                   └─ vector-length-agnostic loop
```

An API can **preserve identical semantics** across execution paths:

- Every logical element processed once.
- Exact data types and contracted rounding.
- No OOB accesses.
- Identical output order and error semantics.
- Every path satisfies safety on empty/short inputs.

If **bit-identical results** are required across paths, also regulate FMA, reduction order, NaN/signed zero, and non-associative operations.

### 18.2. Vector-Length-Agnostic / Predicated Loops

Conceptual model for **variable-vector-length** ISAs:

```text
index = 0

while index < N:
    activeLaneCount = chooseVL(N - index)

    load only activeLaneCount lanes
    transform active lanes
    store only activeLaneCount lanes

    index += activeLaneCount
```

On Arm SVE, predicates like `whilelt` mark in-bounds lanes; on RISC-V Vector, instructions set VL from remaining elements. Exact syntax and guarantees depend on ISA and compiler; this pseudocode is **not directly runnable intrinsic code**.

Its elegance is that each step handles **just the remaining active lanes**, avoiding a separate scalar tail loop.

### 18.3. WebAssembly SIMD

Traditional WebAssembly SIMD uses `v128` vectors across many operations. Float32 on v128 has 4 lanes. Processing a `TypedArray` not divisible by 4 still requires tail handling.

In WebAssembly, **a full v128 load does not become safe automatically** if only 1–3 input elements remain at the end of linear memory. Common approaches:

- Vector loop on full blocks only, then scalar tail.
- Copy remaining elements into an initialized 16-byte scratch buffer, run vector op, write back only logical elements.
- Use supported lane/scalar instructions with proper bounds proofs.

**Do not assume calling a WebAssembly function from JavaScript makes the runtime handle tails safely.** That responsibility belongs to the SIMD implementation or source-language compiler.

## 19. Varying Element Counts per Batch

In batch-processing systems, \(N\) can fluctuate continuously:

```text
Batch 1:  8 elements  -> 1 vector, tail 0
Batch 2:  9 elements  -> 1 vector, tail 1
Batch 3:  2 elements  -> 0 vectors, tail 2
Batch 4: 65 elements  -> 8 vectors, tail 1
Batch 5:  0 elements  -> 0 vectors, tail 0
```

If most batches contain only 1–3 elements, calling a vector kernel with non-trivial setup/dispatch overhead may backfire. One strategy is a **scalar fast path for small batches**.

### 19.1. Size-Based Branch Selection Pattern

```text
if N < threshold:
    scalar processing
else:
    vector processing + tail
```

`threshold` need not equal \(W\). It depends on:

- Preparation and dispatch cost.
- ISA and vector width.
- Memory read/write patterns.
- JIT/compiler behavior.
- Whether input memory is already warm in cache.
- Operations per element.
- Frequency scaling or runtime overhead.

Do not pick a universal threshold like "always scalar if N<64" without measuring.

### 19.2. Coalescing Batches to Shrink Remainders

Suppose a service receives 10,000 batches of 3 elements each with \(W=8\). Processing each batch separately leaves **zero full vector blocks**.

If the problem permits merging batches into one contiguous buffer, you can form full groups and reduce total tail work. Yet you must verify:

- Is cross-batch reordering/coalescing permitted?
- Do batches differ by tenant, timestamp, version, or policy?
- How must outputs be demultiplexed back per request?
- Does batching raise **queue wait and p99 latency**?
- Must failed batches roll back independently?

**Never merge data with different permissions or semantics solely to use SIMD.** Correctness and I/O isolation outweigh a few tail lanes.

## 20. Memory Safety: Beyond Avoiding Crashes

### 20.1. Tail Bugs Hide Easily

Loading past 8 elements might not crash if the address beyond logical bounds happens to land inside:

- A larger over-allocated region.
- The same valid memory page.
- Another record's buffer.
- Mapped memory holding adjacent data.

That **does not make the load valid**. It can still read non-input data, uninitialized garbage, or cause logic/security bugs.

In C/C++, accessing outside an object/array per language rules is undefined behavior even without crashing. Compilers optimize assuming programs have no undefined behavior.

### 20.2. Out-of-Bounds Writes Are Far Worse

Storing `W` lanes when only `r` belong to the array can overwrite:

- Adjacent arrays after the output.
- Allocator metadata.
- Guard bytes.
- Sensitive data of another request in a shared buffer.

Never "over-store and patch up" unless every written byte belongs to padding the kernel **exclusively owns** and is permitted to mutate.

### 20.3. Avoid Reading Even One Element Past End in C++

A full-block vector loop must guarantee:

\[
base + W - 1 < N.
\]

This condition must hold for **every buffer** loaded or stored. If `a` has length \(N\) while `b` has length \(N-1\), computing `vector_end` from `a` fails to protect `b`.

### 20.4. Check Lengths and Aliasing at API Boundaries

A safer API can accept `std::span<const float>` and `std::span<float>`, checking equal lengths before entering intrinsics. With raw pointer APIs, callers must uphold preconditions.

If buffers overlap at shifted offsets, vectorization can alter read/write ordering relative to scalar. You must:

- Forbid partial overlap via contract; or
- Copy inputs when needed; or
- Design access direction accordingly; or
- Apply proper language alias/lifetime guarantees.

Proper tail handling never fixes invalid aliasing.

## 21. Comprehensive Tests for Vector Tails

Testing only \(N=16\) with \(W=8\) misses tail bugs because \(r=0\). Test many sizes around **vector boundaries**.

### 21.1. Minimal Size Set

For any `W`, test:

```text
N = 0
N = 1
N = W - 1   (if W > 1)
N = W
N = W + 1
N = 2W - 1
N = 2W
N = 2W + 1
N = 3W - 1
N = 3W
N = 3W + 1
N = kW + r  for various k and 0 < r < W
```

When \(W=1\), every \(N\) divides evenly by `W`; tails are always 0. Do not force a `W-1` test as a "positive tail" case when \(W=1\).

### 21.2. Test Input/Output Bounds and Canaries

In native C++, allocate outputs with **guard sentinels** before/after the target region. Verify guards stay intact after running the kernel, catching certain **write overflows**:

```cpp
#include <vector>
#include <cassert>
#include <cstddef>

void test_write_guards(std::size_t n) {
    std::vector<float> a(n, 1.0f);
    std::vector<float> b(n, 2.0f);

    constexpr float GUARD = -12345.0f;
    std::vector<float> out(n + 2, GUARD);

    add_arrays(a.data(), b.data(), out.data() + 1, n);

    assert(out.front() == GUARD);
    assert(out.back() == GUARD);

    for (std::size_t i = 0; i < n; ++i) {
        assert(out[i + 1] == 3.0f);
    }
}
```

**Note:** output guards **do not catch all out-of-bounds reads**. Run native builds with **AddressSanitizer**, **UndefinedBehaviorSanitizer** (as supported by your compiler), and appropriate memory checkers. Test aliased pointers or shorter-than-declared inputs separately.

### 21.3. Verify Every Element Is Written Exactly Once

For algorithms with side effects or non-default outputs:

- Keep a scalar reference as the comparison oracle.
- In debug builds where useful, track `writeCount[i]` to verify **each element is written once**.
- Test with sentinel values distinct from valid outputs.
- Verify no stores occur in unowned padding.
- Verify zero-length inputs never touch element zero.

For reductions, check **total processed element count** alongside tolerance/precision policies.

### 21.4. Property-Based Testing

A strong property for independent maps:

\[
\forall N\ge0,\ W>0,\ \forall i\in[0,N):
\quad result_{\text{vector+tail}}[i]
= result_{\text{reference}}[i]
\]

under defined equivalence (bitwise/tolerance/type semantics). Generators should target `N` around multiples of `W`, including \(N<W\), and multiple `W` values where supported.

### 21.5. Test NaN, Infinity, Signed Zero, and Overflow Where Relevant

For floating-point numbers:

- `+0` and `-0` preserve distinct signs in some operations.
- NaN representations and propagation depend on operations/ISAs.
- Adding large values can overflow to Infinity.
- Subnormals may undergo flush-to-zero depending on CPU/compiler modes.
- FMA can alter rounding compared to separate multiply then add.

Do not rely solely on `a === b` to prove all semantics: `NaN===NaN` is false, while `Object.is(-0,+0)` is false even though `-0===+0` is true. Contracts must define which equivalence applies.

## 22. Benchmarking: How Much Does the Remainder Affect Performance?

Performance involves at least three parts:

\[
T_{\text{total}}
=T_{\text{setup}}
+qT_{\text{vector-block}}
+T_{\text{tail}}(r)
+T_{\text{memory/other}}.
\]

This is purely a qualitative model. Caching, memory bandwidth, branch prediction, vector frequency scaling, and compiler choices prevent simple linear addition.

### 22.1. A TypeScript Measurement Harness

**Measures only JS loop grouping**, not real AVX/NEON instruction speed.

```typescript
type Timing = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeTransform(
  runs: number,
  transform: () => Float32Array
): Timing {
  if (!Number.isSafeInteger(runs) || runs <= 0) {
    throw new RangeError("runs must be a positive integer");
  }

  let checksum = 0;
  const started = performance.now();

  for (let run = 0; run < runs; run++) {
    const out = transform();
    if (out.length > 0) {
      checksum += out[0] + out[out.length - 1];
    }
  }

  return {
    elapsedMs: performance.now() - started,
    checksum
  };
}

const count = 1_000_003;
const sourceA = Float32Array.from(
  { length: count },
  (_, i) => i % 97
);
const sourceB = Float32Array.from(
  { length: count },
  (_, i) => i % 11
);

const scalarRun = timeTransform(
  5,
  () => addScalar(sourceA, sourceB)
);

const groupedRun = timeTransform(
  5,
  () => addInGroups(sourceA, sourceB, 8)
);

console.log({ scalarRun, groupedRun });
```

**Measurement limits:** every run allocates a fresh output, so timings include allocation and GC overhead. `checksum` samples only parts of output to stop dead-code elimination, **not proving full correctness**. Test full outputs separately. Never infer real CPU lane counts from JS timings.

### 22.2. Useful Benchmark Sizes

Assume \(W=8\) for an AVX2 float32 kernel:

| Size | Remainder | What it tests |
|---:|---:|---|
| 0 | 0 | Overhead and empty-input safety |
| 1 | 1 | Scalar-only |
| 7 | 7 | N smaller than W |
| 8 | 0 | One full vector |
| 9 | 1 | One vector + tiny tail |
| 15 | 7 | One vector + nearly full tail |
| 16 | 0 | Two vectors |
| 17 | 1 | Two vectors + tail |
| 1,000,000 | 0 | Large divisible dataset |
| 1,000,001 | 1 | Large dataset, tiny tail |
| 1,000,007 | 7 | Large dataset, nearly full tail |

When \(N\) is huge, the tail of at most \(W-1\) elements is a **tiny fraction of elements**. When \(N\) is very small, vector setup/tail overhead can dominate.

### 22.3. Comparing Tail Approaches Fairly

When comparing:

- Scalar epilogue.
- AVX-512 masked tail.
- Padding.
- Vector-length-agnostic loop.

ensure all variants share:

1. Element types and value ranges.
2. Operations, output semantics, aliasing/ownership.
3. Logical element count.
4. NaN, rounding, overflow, side-effect policies.
5. Recorded CPU/OS/compiler and build flags.
6. Allocation and padding conditions.
7. Warm-up/cache state matching real workloads.
8. Repetition counts and variance reporting.
9. Peak memory, allocations, and end-to-end latency.

Never compare a pre-padded kernel against a scalar loop forced to **allocate and copy data** on every call, unless production actually incurs that cost.

### 22.4. Additional Profiler Observations

Where tools support it, collect:

- Actual CPU time and cycles.
- Executed vector instruction counts.
- IPC/µops, register pressure/spills.
- Cache misses, memory bandwidth, memory stalls.
- Branch prediction and tail-branching cost.
- Request or frame p50/p95/p99 latency.
- Peak heap/RSS/allocated bytes.
- Power/thermal/frequency behavior on target hardware.
- Correctness across all variants.

A faster microbenchmark rarely speeds up the application if the measured loop is a tiny slice of the end-to-end path.

## 23. When the Tail Is Not the Real Bottleneck

Suppose a job analyzes one million vector elements in 120 ms:

```text
Database/network read:   105 ms
Decode and validation:     8 ms
CPU computation:           5 ms
Output serialization:      2 ms
Total:                   120 ms
```

Replacing a scalar tail with a masked tail to speed up **a tiny fraction of 5 ms** leaves total time virtually unchanged. Optimizing I/O, batch fetching, or reading fewer fields delivers far greater returns.

### 23.1. Amdahl's Law

If the hot loop takes fraction \(f\) of total time and speeds up by \(s\), ideal end-to-end speedup is:

\[
S=\frac{1}{(1-f)+f/s}.
\]

If a loop is only 5% of total time, even **doubling** loop speed gives pipeline speedup:

\[
S=\frac{1}{0.95+0.05/2}\approx1.026.
\]

That is roughly a **2.6%** reduction in an ideal model; optimizing just **the tail** yields even less when it is only part of that loop.

### 23.2. Never Mistake Broken Tail Skipping for Good Speed

A kernel skipping 3 tail elements looks "faster" because it does **less work**. Never benchmark invalid variants. **Correctness is a prerequisite** for every performance comparison.

## 24. Choosing a Tail Strategy by Workload

### 24.1. Decision Flow

```mermaid
flowchart TD
    S["N logical elements, W lanes"] --> V{"Checked N, W,<br/>and all buffer lengths?"}
    V -->|No| E["Validate contract and ownership"]
    V -->|Yes| Q{"Enough elements for a full vector block?"}
    Q -->|No| SC["Scalar for N elements<br/>or suitable predication"]
    Q -->|Yes| F["Vector loop over q*W elements"]
    F --> R{"r = N % W"}
    R -->|0| DONE["Done"]
    R -->|r > 0| P{"Safe, beneficial ISA<br/>masked tail available?"}
    P -->|Yes| MASK["Load/store r lanes only"]
    P -->|No| T{"Padding owned,<br/>initialized, and math-valid?"}
    T -->|Yes, measured beneficial| PAD["Use padded region,<br/>never expose dummy lanes"]
    T -->|No| TAIL["Scalar epilogue for r elements"]
    SC --> DONE
    MASK --> DONE
    PAD --> DONE
    TAIL --> DONE
```

This diagram is directional **and does not imply padding always ranks right after masked tails**. On variable-vector-length ISAs, a single predicated loop with dynamic VL avoids splitting main/tail loops altogether.

### 24.2. Boundaries to Confirm

- **Logical count** \(N\) and **physical capacity**.
- **Lane width** \(W\), element type, ISA, and runtime capabilities.
- **Buffer lengths** for all inputs and outputs.
- **Aliasing:** could overlaps alter read/write order?
- **Alignment:** use loads/stores compatible with actual addresses.
- **Math contract:** precision, NaN, signed zero, reduction order.
- **Business contract:** side effects, early exits, ordering, or cross-element state?
- **Ownership:** who may write outputs and padding?
- **Concurrency:** can another worker mutate data between validation and commit?
- **Benchmarks:** do measurements justify added complexity?

## 25. Common Bugs and How to Avoid Them

| Bug | Symptom | Protection |
|---|---|---|
| SIMD loop covers only `floor(N/W)*W` | Missing final elements | Scalar/masked tail |
| `ceil(N/W)` unpadded full vector loads | Out-of-bounds read/write | Load only valid full blocks |
| Skipping entire array when \(N<W\) | Empty/zeroed wrong result | Scalar path or proper mask |
| Loading `a[0]` when \(N=0\) | Crash / undefined behavior | Empty check |
| Running tail unconditionally when \(N%W=0\) | Extra work or invalid access | Guard `r>0` where needed |
| Blending after an out-of-bounds unmasked load | OOB already occurred on load | True masked memory load or padding |
| Padding with 0 for max on negative numbers | Wrong result | Operation-specific identity value |
| Dividing mean by padded length | Skewed average | Divide by logical `N` |
| Using `i+W<=N` near integer max | Wraparound | `vectorEnd=N-N%W` |
| Computing `vectorEnd` from longer input than output | Stores past output end | Validate all buffers |
| Assuming 256 bits always means 8 lanes | Wrong for float64/byte | Compute `W` per element type |
| Using aligned loads with unaligned pointers | Memory access fault | Use `loadu` or guarantee alignment |
| Confusing masked arithmetic with masked memory access | OOB still occurs | Check exact ISA semantics |
| Leaving padded buffers uninitialized | Garbage/NaN/UB | Zero/neutral init and logical length |
| Reordering reductions without precision checks | Bitwise output mismatch | Specify tolerance/determinism |
| Scattering multiple lanes to same index | Write conflict | Ordering rules / atomics |
| SIMD filter storing all `W` instead of `K` matching lanes | Overwrites and corrupts output | Proper compress/compact-store |
| Testing only `N` divisible by `W` | Misses tail bugs | Test `W−1`, `W+1`, `2W−1`... |
| Testing only output guards | Misses OOB reads | Sanitizers + input boundary tests |
| Thinking TypeScript grouped loops are AVX2 | False hardware conclusions | Disassembly/profiler |
| Enabling fast-math just for benchmarks | Alters arithmetic meaning | Use only when contract permits |
| Omitting scalar fallback in multi-CPU binaries | Illegal instruction | Runtime dispatch / capability checks |
| Optimizing tail while job mostly waits on I/O | Minimal end-to-end gain | Profile full pipeline |

## 26. Practice Exercises

### Exercise 1 — Compute Vector Groups and Remainders

For \(W=8\), compute \(q\), \(r\), `vectorEnd`, and tail indices for:

```text
N = 0, 1, 7, 8, 9, 16, 17, 23, 24, 25.
```

**Hint:** \(q=\lfloor N/8\rfloor\), \(r=N\bmod8\), `vectorEnd=N-r`. For `N=23`, 2 full vectors and 7 tail elements 16–22.

### Exercise 2 — Spot the Missing Tail Bug

Given:

```typescript
const vectorEnd = Math.floor(values.length / 8) * 8;

for (let i = 0; i < vectorEnd; i += 8) {
  // Assume 8 lanes processed here.
}
```

**Task:** identify unprocessed indices when `values.length=19` and write the correct scalar epilogue.

**Hint:** indices 16, 17, 18 remain; add `for (let i=vectorEnd; i<values.length; i++)`.

### Exercise 3 — Test N Smaller Than W

A kernel has `W=16` and input has 3 elements.

**Task:** how many full vectors? How many lanes should a masked tail enable? If masks aren't supported, what is the safe solution?

**Hint:** 0 full vectors, 3 valid lanes; run scalar for 3 elements or a safe masked load/store.

### Exercise 4 — Distinguish Register Width and Lane Count

A CPU supports 256-bit vector instructions.

**Task:** how many lanes fit in 256 bits for float32, float64, and uint8? Why can't you hard-code `W=8` for all operations?

**Hint:** 8, 4, and 32 lanes by bit width, while exact instruction support must be verified against the ISA.

### Exercise 5 — Prove Disjoint Coverage

A vector pass handles `[0, vectorEnd)` and scalar handles `[vectorEnd, N)`.

**Task:** prove the two intervals are disjoint, union to `[0,N)`, and the tail contains exactly \(r\) indices.

**Hint:** use `N=qW+r` and `vectorEnd=qW`.

### Exercise 6 — Load-Then-Mask Bug

A programmer executes `_mm256_loadu_ps(a+16)` when `N=19`, then masks down to the first three lanes.

**Task:** analyze why this can still read OOB despite masking the result, and propose two fixes.

**Hint:** loading 8 floats reads indices 16–23 past index 18; use a scalar tail or a guaranteed masked memory instruction / valid padding.

### Exercise 7 — AVX-512 Mask

Given \(N=34\) float32 values and vector width \(W=16\).

**Task:** compute `vectorEnd`, tail, and the mask of valid lanes in the final vector (LSB to MSB).

**Hint:** two full vectors, `vectorEnd=32`, tail 2; mask enables the lowest two bits, hex `0x0003`.

### Exercise 8 — Padding and Mean

There are 19 real elements and 5 zero-padded elements for `W=8` grouping.

**Task:** if the sum is 190, what is the true mean? What happens if you divide by 24?

**Hint:** mean \(=190/19=10\); dividing by 24 gives ~7.9167—logically wrong.

### Exercise 9 — Sentinels and Sanitizers

A C++ kernel fills an output of length `N=9` with `W=8`.

**Task:** design guard tests before/after output for `N=0,7,8,9,15,16,17`. Why are output guards alone insufficient?

**Hint:** guards catch certain store overflows, not OOB reads; combine with ASan and preconditions.

### Exercise 10 — Per-Row Matrix Tails

A row-major matrix has 4 rows, 13 columns each, vector `W=8`.

**Task:** compute full vectors and tail **per row**. Explain why loading a full `W` at columns 8..15 fails when rows are independent.

**Hint:** 1 vector and 5 tail elements per row. The trailing three lanes could read from the next row instead of the same row.

### Exercise 11 — FMA and Reproducibility

Two kernels compute `position += velocity * dt`: one uses FMA, the other uses separate multiply and add.

**Task:** can you claim every float32 bit matches? When is bitwise reproducibility required?

**Hint:** no; FMA rounds once while separate ops round twice. Specify policies for replay/audit systems.

### Exercise 12 — Filter Output Smaller Than Input

An 8-lane group has three predicate-matching values.

**Task:** why is storing all 8 values wrong if output reserves space for only 3? Describe compress-store or per-lane scalar store.

**Hint:** output pointer advances by **retained lane count**, not blindly by `W`.

### Exercise 13 — Unrolling Creates Two Remainder Tiers

Given \(W=8\), unroll factor \(U=4\), \(N=77\).

**Task:** compute 32-element unrolled iterations, remaining 8-element vectors, and scalar tail count. Explain why handling all 13 post-unroll elements scalar misses a full vector.

**Hint:** 2 × 32 iterations, 1 × 8 vector, tail of 5.

### Exercise 14 — Differing ISAs

A product targets scalar, AVX2, and AVX-512 CPUs.

**Task:** propose a unified interface and runtime dispatch, noting shared safety/correctness requirements across all paths.

**Hint:** dispatch implementation by CPU capability, keep scalar fallback, test boundary sizes and precision against one contract.

### Exercise 15 — Small Batches and Tail Overhead

100,000 requests each add just three float32 numbers to an output.

**Task:** is SIMD necessary? If batching requests together, what contracts must remain intact?

**Hint:** scalar may suffice; batching must respect tenant isolation, timestamps, output order, failure boundaries, and latency budgets.

### Exercise 16 — Gather Has Two Bounds

`source` has 10 elements; `indices` has 19 requests, `W=8`; one requested index equals 10.

**Task:** does request-list tail handling prevent errors? What additional check is needed?

**Hint:** no. Request tail bounds request lanes; `sourceIndex=10` still exceeds `0..9`.

### Exercise 17 — Changing Width Preserves Semantics

Write property-based tests for `addInGroups` with `width` in 1, 2, 4, 8, 16, 31; generate `N` around multiples of each width.

**Task:** compare all elements against `addScalar` and verify inputs stay unmutated.

**Hint:** identical per-element addition formula, output length must equal `N`, every index written once.

### Exercise 18 — Choosing Where to Optimize First

A pipeline takes 100 ms: 85 ms database, 10 ms decode, 4 ms CPU transform, 1 ms serialize. Tail work is a tiny part of 4 ms.

**Task:** propose an investigation order and explain why intrinsics barely help p95 targets.

**Hint:** prioritize DB tracing/queries/batch fetches and decoding first; CPU optimization must follow actual time shares.

## 27. Checklist for Implementing a Correct SIMD Tail

- [ ] Known **logical element count \(N\)** and actual lane count `W` for the type/ISA.
- [ ] Validated \(N\ge0\), \(W>0\), and **all input/output buffer lengths**.
- [ ] Computed `vectorEnd=N-(N%W)` without overflow.
- [ ] Full vector loop loads/stores only when **all `W` lanes are valid**.
- [ ] Tail processes **every index in `[vectorEnd,N)` exactly once**.
- [ ] Tested `N=0`, `N<W`, `N=W`, `N=W+1`, and multiple `kW ± 1` sizes.
- [ ] If masked, uses **safe masked memory accesses**, never post-load masking over OOB loads.
- [ ] If padded, physical buffer is truly allocated and initialized with neutral values.
- [ ] Output never exposes padding lanes as business records.
- [ ] Alignment verified if using aligned intrinsics.
- [ ] Buffer aliasing/overlap specified so vectorization preserves dependencies.
- [ ] Reductions specify **precision, ordering, NaN, overflow, and logical count**.
- [ ] Side-effecting or first-match operations preserve domain ordering.
- [ ] Row/column strides and per-row tails handled correctly when applicable.
- [ ] SIMD filter/gather/scatter distinguish **masks, source indices, and output counts**.
- [ ] Scalar fallback and CPU/OS capability checks present in multi-target native binaries.
- [ ] Scalar reference tests, sanitizers/guards for native code, and full output verification exist.
- [ ] Benchmarks cover setup, allocation, GC, padding, tail, and end-to-end latency.
- [ ] Measured optimization payoff justifies **complexity and maintenance risk**.

## 28. Key Takeaways

- **Remainder is \(r=N\bmod W\)**; \(q=\lfloor N/W\rfloor\) full groups process \(qW\) elements, while `[qW,N)` must be handled separately whenever \(r>0\).
- **Vector loop + scalar tail** is a baseline that is usually **simple, easy to verify, and safe**, given sufficient buffers and accurate index math.
- **Masked/predicated tails** can handle remaining lanes in vectors, provided **loads/stores touch only valid lanes**.
- **Padding** demands owned/initialized memory, mathematically neutral values, and never leaking dummy elements.
- **Alignment heads, unrolling, and tails** are distinct concerns that can coexist in one kernel.
- **Reductions** must fold remainders carefully and account for **operation order and rounding error**, not just element counts.
- **Matrices, SoA, filters, and gather/scatter** have distinct logical boundaries: byte-level tail safety is insufficient if row bounds, ID mappings, or output lengths break.
- **TypeScript grouped loops do not prove CPU SIMD**; verify machine execution via compiler reports, disassembly, or profilers.
- **SIMD does not guarantee speedups**, especially on small inputs, memory-bound jobs, or I/O-bound pipelines.
- **Correctness and memory safety come first:** benchmarking a kernel that drops tails or reads out of bounds is worthless.

When designing a SIMD loop for Data-Oriented Programming, start from the **logical element contract**, then partition full blocks and remainder blocks accurately. Separating the main vector loop from the scalar/masked tail makes it easy to prove **no skipped elements, no duplicate work, and no out-of-bounds accesses**. When optimizing further, test masked ops, padding, unrolling, or vector-length-agnostic execution on suitable platforms, always keeping a **scalar reference path and real measurements** so speed never compromises correctness.
