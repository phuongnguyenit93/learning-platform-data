# Simple Loops and Conditions for Efficient Data Processing

## 1. Why Can a Simple Loop Be Very Fast?

In **Data Oriented Programming (DOP)**, we prioritize making **data**, **contracts**, and **transformations** explicit instead of forcing every operation through a network of objects with hidden state. When a program processes millions of records, that representation also directly affects the CPU cache, access bandwidth, and the ability to use SIMD.

Compare two ways of describing an operation: "update the position of every active object."

~~~text
Per object:
    fetch object -> call method -> find component
    -> check state -> read velocity -> update position
    -> move to next object

Data-oriented:
    for i = 0..N-1:
        if active[i]:
            x[i] += vx[i] * dt
            y[i] += vy[i] * dt
~~~

The second approach is not automatically faster; it has a foundational advantage: **control flow and the memory regions to be accessed are explicit**. The compiler gets the opportunity to analyze dependencies between iterations, load data contiguously, reduce overhead, and convert some operations into SIMD. Programmers can also easily measure exactly what a kernel is doing.

This lesson answers three questions:

1. **What counts as a simple loop?** Easy-to-understand repetitive work with clear boundaries and minimal side effects or hidden state.
2. **What conditions enable efficient processing?** Contiguous data, locality, minimal dependencies between elements, no dangerous aliasing, suitable branch conditions, and constraints known to the compiler.
3. **When should you not force SIMD?** When results have sequential dependencies, data is scattered, datasets are too small, logic is non-uniform, or the bottleneck lies outside the CPU.

After this lesson, you will be able to write data-processing kernels with explicit contracts, distinguish loop overhead from memory bandwidth, identify vectorization opportunities, read compiler reports, test SIMD variants, and measure before optimizing.

## 2. Three Concepts to Distinguish: Loops, Vectorization, and Parallelism

A loop is merely a way to express **repeating work**. It does not specify how the CPU will execute the elements.

| Concept | Meaning | Example |
|---|---|---|
| **Scalar loop** | Each compute instruction operates on one or a single scalar element | Add `x[i] + vx[i]` |
| **SIMD / vectorization** | A vector instruction processes multiple data lanes with the same operation | Add multiple pairs of floats in one vector |
| **Multi-threading / parallelism** | Multiple threads/cores concurrently process independent slices of work | Each worker processes a range of rows |
| **Batching** | Group multiple records to reduce overhead and improve locality | Process 4,096 elements per batch |
| **Unrolling** | Expand multiple iterations inside the same loop body | Process 4 indices per pass |

SIMD and multi-threading can be used together, but they are not the same thing. One thread on one core can use SIMD; multiple threads can also run only scalar loops. Batch processing is a way to organize work, not a guarantee that SIMD instructions will be generated.

### 2.1. What Is SIMD?

**SIMD (Single Instruction, Multiple Data)** means one operation is executed across multiple elements in **lanes**:

~~~text
Scalar:
  out[0] = a[0] + b[0]
  out[1] = a[1] + b[1]
  out[2] = a[2] + b[2]
  out[3] = a[3] + b[3]

Illustrative 4-lane SIMD:
  vector A: [a0, a1, a2, a3]
  vector B: [b0, b1, b2, b3]
            +   +   +   +
  vector C: [c0, c1, c2, c3]
~~~

The lane count depends on the vector width, data type, and architecture: the same vector can hold more 8-bit integers than 64-bit floats. ISA families such as x86 SSE/AVX/AVX-512, ARM NEON, or ARM SVE have different characteristics and limits. You do not need to know intrinsic names directly to learn how to write compiler-friendly loops.

### 2.2. Auto-vectorization

An optimizing compiler can recognize independent operations across iterations and emit SIMD instructions from scalar source code. For example:

~~~cpp
void addArrays(const float* a, const float* b,
               float* out, std::size_t n) {
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
~~~

This loop has an **opportunity** to be vectorized. However, the compiler must consider aliasing, loop size, target ISA, flags, and other conditions. **Writing a simple `for` loop does not guarantee SIMD machine code.**

## 3. Contract of a Data Kernel

Before choosing how to write a loop, describe the input data and invariants. A position-computing kernel might have the contract:

- Arrays `x`, `y`, `vx`, `vy`, and `active` have the same element count `N`.
- For each `i` in `[0,N)`, element `i` across the arrays refers to **the same entity**.
- `active[i]` is 0 or 1; when 0, the position must not be modified.
- `dt` is a finite value in seconds.
- Source and destination ranges do not overlap in a way where a write modifies an element that another iteration has not yet read.
- Each entity can be updated independently, with no requirement to preserve a specific order among entities.

These conditions serve both **correctness** and help the compiler/programmer understand what can be reordered, vectorized, or split across multiple workers.

For example, a function that directly accepts spans/buffers is usually easier to analyze than one that looks up global objects, queries a database, reads the clock, or writes logs inside every iteration.

### 3.1. Separating Control Data from Compute Data

A kernel can accept `dt` and already-validated data rather than calling `now()` on every iteration. If time changes between elements, the computation is no longer the same transformation:

~~~text
Unclear:
  each element -> now() -> compute different dt

Explicit:
  at batch boundary -> choose dt
  each element -> use the same passed-in dt
~~~

In DOP, this is a way to **reduce hidden state**, not just a speedup trick. Determinism makes it possible to run tests comparing scalar/SIMD variants and reproduce results.

## 4. Simple Loops Favor Contiguous Data

With a contiguous integer array:

~~~cpp
#include <cstddef>
#include <cstdint>

std::int64_t sumValues(const std::int32_t* values,
                       std::size_t n) {
    std::int64_t sum = 0;
    for (std::size_t i = 0; i < n; ++i) {
        sum += values[i];
    }
    return sum;
}
~~~

Access `i+1` is at the address immediately following `i`. The CPU can use cache lines and the hardware prefetcher to bring upcoming elements close to the core. A common cache line on many x86-64 CPUs holds 64 bytes; for 4-byte elements, one line can hold 16 elements given suitable alignment boundaries. The 64-byte figure is only an example, **not a constant across all architectures**.

Conversely:

~~~cpp
struct Node {
    std::int32_t value;
    Node* next;
};

std::int64_t sumLinked(const Node* node) {
    std::int64_t sum = 0;
    while (node != nullptr) {
        sum += node->value;
        node = node->next;
    }
    return sum;
}
~~~

Nodes can be scattered across the heap. To know the address of the next node, the CPU must read `next` from the current node: this is **pointer chasing**. On a cache miss, the dependency chain can force the CPU to wait step by step, whereas a contiguous array loop easily issues multiple independent loads and prefetches more effectively.

You should not conclude that all linked lists are slow or all arrays are always fast. You must consider whether data fits in cache, whether operations are mainly scans or insertions/deletions, and the cost of maintaining the structure. The **actual access pattern** is what decides.

## 5. Stride: Reading a Full Cache Line or Using Only a Small Fraction?

**Stride** is the address distance between consecutively accessed elements. A loop iterating `values[i]` has a stride equal to the element size. A loop iterating `values[i * 16]` has a larger stride:

~~~cpp
std::int64_t sumWithStride(const std::int32_t* values,
                           std::size_t count,
                           std::size_t stride) {
    std::int64_t sum = 0;
    for (std::size_t i = 0; i < count; ++i) {
        sum += values[i * stride]; // Precondition: valid index
    }
    return sum;
}
~~~

If stride equals 16 with 4-byte elements, two consecutive reads are 64 bytes apart. In the worst case, each read uses one 4-byte value but forces the cache to load a line containing many unused bytes. Some prefetchers can still predict fixed strides, so performance cannot be deduced precisely from a formula alone.

### 5.1. Traversing a Matrix by Row and by Column

For a matrix stored in **row-major** order, the element at row `r`, column `c` has index `r * cols + c`:

~~~cpp
std::int64_t sumMatrixRowMajor(
    const std::int32_t* matrix,
    std::size_t rows,
    std::size_t cols
) {
    std::int64_t sum = 0;
    for (std::size_t r = 0; r < rows; ++r) {
        for (std::size_t c = 0; c < cols; ++c) {
            sum += matrix[r * cols + c];
        }
    }
    return sum;
}
~~~

The inner loop varies `c`, so accesses are contiguous. If we swap the two loops:

~~~cpp
for (std::size_t c = 0; c < cols; ++c) {
    for (std::size_t r = 0; r < rows; ++r) {
        sum += matrix[r * cols + c];
    }
}
~~~

The inner loop jumps by `cols` elements. For a large matrix, this can have poor locality. However, changing traversal order must **preserve the contract**: if each element has side effects, or the computation requires a specific order, you must not swap loops merely for speed.

For 64-bit integer addition in the example, you must ensure the sum does not overflow `int64`; for floating-point numbers, changing addition order can alter rounding error.

## 6. How AoS and SoA Layouts Affect Loops

An entity has position, velocity, and state:

~~~cpp
struct Particle {
    float x, y;
    float vx, vy;
    std::uint32_t active;
};
~~~

**Array of Structures (AoS)** stores `Particle[0]`, `Particle[1]`, ... contiguously. **Structure of Arrays (SoA)** stores `x[]`, `y[]`, `vx[]`, `vy[]`, `active[]` as separate arrays.

| Query | Where AoS can be advantageous | Where SoA can be advantageous |
|---|---|---|
| Read all fields of one entity | Fields are located near each other | Must read multiple array regions |
| Scan all `x` values | Cache lines may contain unused fields | `x[i]` values are contiguous |
| Update `x,y` from `vx,vy` for all entities | Iterate by record | Numeric arrays suit vector processing |
| Access an arbitrary entity by ID | Needs ID → row mapping when IDs are sparse | Also needs mapping; may need to gather multiple columns |
| Add/remove an entity | Move or resize a record array | Must synchronize positions across multiple columns |

### 6.1. Why Can SoA Make Loops Easier to Vectorize?

~~~cpp
void updateX(float* x, const float* vx,
             std::size_t n, float dt) {
    for (std::size_t i = 0; i < n; ++i) {
        x[i] += vx[i] * dt;
    }
}
~~~

The `x` and `vx` values sit contiguously; the compiler can load them into vectors. In AoS, the `x` values of two consecutive particles can be `sizeof(Particle)` bytes apart; when only `x` is needed, the loop has a larger stride.

However, **SoA is not faster by default**. If per-entity processing requires all fields, the cost of reading multiple arrays or managing indices can be higher. You must measure on the same workload and include AoS ↔ SoA conversion costs.

### 6.2. Separating Only Hot Fields

A **hot–cold split** layout stores `x, y, vx, vy` in contiguous arrays, while keeping `displayName`, `notes`, and `metadata` elsewhere. Consequently, the update kernel does not drag along rarely used strings/metadata.

Good design does not necessarily turn the entire domain model into typed arrays. An API can accept/return objects per its contract and convert only hot fields into an optimized layout when the data is reused often enough.

## 7. The Most Important Condition: Are Loop Iterations Independent?

The compiler must not change program results. To process multiple elements in the same vector, operations across iterations must be **independent**, or there must be a valid vector algorithm preserving semantics.

### 7.1. No Dependencies Between Elements

~~~cpp
void scale(const float* input, float* output,
           std::size_t n, float factor) {
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = input[i] * factor;
    }
}
~~~

Provided input/output are regions without dangerous overlap, computing `output[i]` does not need the value of `output[i-1]`. This is a per-row map pattern favorable for SIMD and batch splitting.

### 7.2. Loop-Carried Dependency

~~~cpp
void prefixSum(const float* input, float* output,
               std::size_t n) {
    float running = 0.0f;
    for (std::size_t i = 0; i < n; ++i) {
        running += input[i];
        output[i] = running;
    }
}
~~~

The value `output[i]` depends on all preceding elements. You cannot arbitrarily convert this into independent per-lane additions; this is a **prefix sum (scan)**, requiring a specialized parallel scan algorithm if you want to vectorize/parallelize it.

### 7.3. Non-Obvious Dependencies

~~~cpp
for (std::size_t i = 1; i < n; ++i) {
    a[i] = a[i - 1] + 1;
}
~~~

Each write uses the result of the previous iteration. The compiler must preserve this semantics. An alternative algorithm may exist if we know the global formula, but that is **changing the algorithm based on the contract**, not just "turning on SIMD."

### 7.4. Independence Must Consider Memory Regions Too

~~~cpp
for (std::size_t i = 0; i < n; ++i) {
    out[i] = in[i] + 1;
}
~~~

Looking at the indices, each iteration appears independent. But if `out = in + 1` in the same buffer, writing `out[0]` modifies `in[1]` before the next iteration reads it. The loop then has a dependency through **aliasing**, and cannot be processed as two independent regions.

Conclusion: before optimizing, you must determine **who owns the buffers, whether regions overlap, and whether writes can affect future reads**.

## 8. Aliasing and Data Ownership

**Aliasing** occurs when two variables/pointers can refer to the same memory region. It matters in optimization because the compiler must preserve behavior for regions that might overlap.

~~~text
No alias:
  input:  [a0 a1 a2 a3]
  output: [b0 b1 b2 b3]
  each output[i] is independent

Same-address alias:
  output == input
  can be valid if the operation is defined in-place

Offset alias:
  output = input + 1
  one write can alter a subsequent read
~~~

### 8.1. Designing Memory Region Contracts

Instead of assuming, choose and document one of the possibilities:

1. **Non-overlapping:** input/output ranges share no bytes; the caller is responsible for ensuring this.
2. **Exact in-place:** `output == input` is supported and has dedicated tests.
3. **Arbitrary overlap:** the implementation must process in order or copy to a temporary buffer, like designing `memmove` rather than `memcpy`.

In C/C++, some compilers support keywords/annotations like `restrict` or `__restrict__` to declare a no-alias assumption; exact syntax and rules vary by standard/compiler. **Do not add annotations to force speed if callers can still pass overlapping buffers**: optimizing on a false promise can lead to undefined behavior or broken semantics.

With JavaScript typed arrays, two different views can point into the same `ArrayBuffer`. Determining whether two views overlap requires checking the backing buffer, `byteOffset`, and `byteLength`, not just comparing variable names.

### 8.2. Aliasing and Immutability Models

DOP often encourages pure functions and contractually immutable data. A computation taking read-only input and returning a separate output makes reasoning about dependencies easier. However, copying everything increases memory usage and bandwidth.

In high-performance kernels, you can use **mutable buffers with exclusive ownership** inside a narrow scope while keeping external interfaces safe from arbitrary mutation. This is an understandable and effective compromise: **control mutation**, rather than necessarily banning all mutation.

## 9. Conditional Branches: When Is Conversion to a SIMD Mask Easy?

Many workloads have conditions:

~~~cpp
void updateActive(float* x, const float* vx,
                  const std::uint8_t* active,
                  std::size_t n, float dt) {
    for (std::size_t i = 0; i < n; ++i) {
        if (active[i] != 0) {
            x[i] += vx[i] * dt;
        }
    }
}
~~~

The compiler may use **masked vector operations**, per-lane select, or a branched loop depending on CPU/ISA. That capability is influenced by the active ratio, number of branches, loop body complexity, and whether the compiler can prove safety.

### 9.1. Two Distributions with the Same Ratio but Different Speeds

~~~text
50% active with a pattern:
  11111111000000001111111100000000

50% active randomly:
  10100110101101001010100111100010
~~~

The active ratio is identical, yet branch predictability and locality can differ. With clearly patterned data, the branch predictor can perform well. With unpredictable conditions, branch misprediction can cost significant cycles.

### 9.2. Branchless Is Not Faster by Default

A conditional expression can be converted by the compiler into a select instead of a branch. However, "compute both sides then select" can cause harm if the skipped side performs an invalid read, out-of-bounds access, or side effect.

For example, you **must not** replace:

~~~cpp
if (index[i] < n) {
    output[i] = data[index[i]];
}
~~~

with an unconditional read `data[index[i]]` followed by masking the result. When the index is out of bounds, that read is still invalid. Vectorization **must preserve memory safety conditions**.

Similarly, you should not sacrifice NaN rules, signed zero, or overflow just to make code branchless if the contract forbids it.

## 10. Reduction: A Single Summary Value Can Couple Iterations

A **reduction** combines multiple elements into one result, such as sum, min, max, count, or histogram.

~~~cpp
double sumFloats(const float* x, std::size_t n) {
    double total = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        total += x[i];
    }
    return total;
}
~~~

In source code, `total` is updated on every iteration; the next iteration must use the previous iteration's result. The compiler can maintain multiple **partial accumulators** and combine them at the end, if proven valid and allowed by arithmetic policy. For floating-point numbers, changing addition order can alter the result due to rounding.

### 10.1. Floating-Point Error

In real arithmetic, addition is associative:

\[
(a+b)+c = a+(b+c).
\]

In finite floating-point arithmetic, in general:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\neq
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

Therefore, a parallel reduction can yield a result **close to, but not bit-identical with**, a left-to-right scalar reduction.

You must choose a contract:

- If bit-for-bit reproducibility is mandatory, keep a fixed algorithm/order and arithmetic configuration, or apply a specifically designed deterministic computation method.
- If error is acceptable, choose a domain-grounded tolerance rather than a wide threshold that masks bugs.
- If using integers, guard against overflow. In C++, signed integer overflow is undefined behavior; in other languages, overflow rules may differ.
- If data may contain NaN or infinity, define comparison and combination rules clearly.

### 10.2. Not All Reductions Are Equally Simple

| Operation | Batch-processing capability | Points to watch |
|---|---|---|
| Count rows matching condition | Easy to split and sum counts | Avoid double-counting batches on retry |
| Integer sum | Easy to split if range doesn't overflow | Check overflow, signedness |
| Floating-point sum | Can split and merge | Error depends on addition order |
| Min/max | Usually merges well | NaN, tie-breaking, and nulls |
| Average | Merge `(sum,count)` pairs | Do not take an unweighted average of averages |
| Top-K | Needs candidate-holding structure | Tie-breaking, memory, and merging |
| Prefix sum | Order-dependent | Needs scan algorithm |
| Histogram | Can compute locally then merge | Write contention, bin count, and skew |

A batch system needs to distinguish **map**, **filter**, **reduce**, **scan**, and **gather/scatter** before choosing a SIMD/parallel strategy.

## 11. Gather and Scatter: Indirect Indices Can Break Contiguity

A loop does not necessarily access `data[i]`:

~~~cpp
void gather(const float* data, const std::uint32_t* positions,
            float* out, std::size_t count) {
    for (std::size_t i = 0; i < count; ++i) {
        out[i] = data[positions[i]]; // positions already validated
    }
}
~~~

If `positions = [1, 2000, 4, 900000, ...]`, the loop must read widely separated memory regions. The compiler may use vector gather on supporting ISAs, but random-access cost and cache misses still exist.

**Gather** reads from an index list; **scatter** writes into selected positions.

### 11.1. Safety Assumptions for Gather

- Every `positions[i]` must be less than the element count of `data`.
- The positions array must contain at least `count` elements.
- If `data` and `out` overlap, read/write ordering must be specified.
- If indices come from external sources, validate before dereferencing.

### 11.2. Scatter and Duplicate Positions

~~~cpp
for (std::size_t i = 0; i < count; ++i) {
    data[positions[i]] += delta[i];
}
~~~

If two `positions` match, two iterations write to the same location. Neither the compiler nor a multithreaded system may treat those writes as independent. When parallelizing/scattering, choose an explicit policy:

- Disallow duplicate positions and validate upfront.
- Aggregate `delta` by key first, then update once.
- Use atomic operations if semantics and data types support them.
- Write sequentially to preserve order, if order is a business requirement.

Avoid declaring "all elements are independent" merely because loop indices differ. **Destination addresses** determine whether races or dependencies exist.

## 12. Removing Redundant Work and Hidden State from the Loop Body

Efficient loops usually have **little unrelated work inside the body**. For example, a row-processing function should not parse config, run full schema validation, allocate temporary objects, and call a logger if those operations can happen at the batch boundary:

~~~text
Before:
  for each row:
      parse config
      validate full schema
      allocate temporary object
      call service
      compute
      serialize

After (when the contract allows):
  parse config once
  validate input batch
  extract needed data into buffers
  for each row:
      compute
  serialize / write in batch
~~~

Not every step is permitted to move outside the loop. Validation may need to check **each row**; the key is placing validation at the right layer: check schema/source first, then let the kernel rely on already-guaranteed invariants.

### 12.1. Function Calls and Inlining

A small function called on every iteration is not necessarily slow. The compiler can inline it, apply constant propagation, and vectorize across the call. However, **virtual/dynamic dispatch**, custom plugins, opaque callbacks, or calls with side effects can prevent the optimizer from analyzing the loop.

Do not turn all your code into one giant function to "avoid function calls" before measuring. Keep APIs clean, profile, and inspect machine code/vectorization reports when call overhead is suspected.

### 12.2. Separating Hot and Cold Paths

On workloads with many valid rows and very few invalid rows, you can use:

~~~text
Validate / normalize at data boundary
       |
       +-- error -> error structure with code, path, reason
       |
       '-- valid -> hot kernel performs only needed math
~~~

This makes the contract clear: errors are handled in the right place, and error-reporting logic is kept out of every addition in the hot loop.

## 13. Loop Fusion and Loop Fission: Merge or Split Loops?

Two computations can run in one pass or in two passes:

~~~cpp
// Two passes:
for (std::size_t i = 0; i < n; ++i) {
    x[i] += vx[i] * dt;
}
for (std::size_t i = 0; i < n; ++i) {
    y[i] += vy[i] * dt;
}

// One pass:
for (std::size_t i = 0; i < n; ++i) {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
}
~~~

**Loop fusion** merges multiple passes, potentially reducing loop overhead and reusing hot data. However, it can increase the number of simultaneously accessed memory streams, raise register pressure, or make a complex body harder for the compiler to vectorize.

**Loop fission** splits one loop into multiple passes, which can keep each kernel uniform and easier to vectorize, or load only relevant columns. In return, data may be scanned multiple times, increasing traffic.

### 13.1. Boundaries That Cannot Be Arbitrarily Merged or Split

Suppose we process:

~~~text
Pass A: update x for all entities
Pass B: compute forces based on neighboring entities' x
~~~

Fusing A and B per entity can cause B to read some updated rows and some un-updated rows, **changing simulation semantics**. Fusion is only allowed when data dependencies and snapshot requirements permit it.

This is why understanding **data dependencies** matters more than "speed tricks." Correct optimization must preserve results and invariants.

## 14. Loop Unrolling, Blocking, and Chunking

### 14.1. Unrolling

Loop unrolling reduces loop-branch checking overhead and can expose more independent operations to the compiler. However, modern compilers often unroll automatically when appropriate.

~~~cpp
// Illustrative unroll by 4 (concept only; compiler may do this itself):
std::size_t i = 0;
for (; i + 3 < n; i += 4) {
    out[i]     = a[i]     + b[i];
    out[i + 1] = a[i + 1] + b[i + 1];
    out[i + 2] = a[i + 2] + b[i + 2];
    out[i + 3] = a[i + 3] + b[i + 3];
}
for (; i < n; ++i) {
    out[i] = a[i] + b[i];
}
~~~

Excessive unrolling bloats machine code, increases register pressure, and can hurt instruction cache efficiency. The **tail loop** must correctly handle any `n`, including 0, 1, 2, and 3.

### 14.2. Blocking / Tiling

When processing matrices or multidimensional data, dividing into blocks can increase cache reuse. For very large datasets, processing in chunks also bounds memory usage and enables work distribution across workers.

~~~text
Without blocking:
  scanning large data in one order can lose cache locality

With blocking:
  take block B fitting the working set
  perform related operations on B
  move to next block
~~~

However, a good block size depends on L1/L2/LLC, data types, registers, thread count, and access patterns. There is no single default `B` right for every system. **Measure multiple `B` values on the target machine** and include block preparation/reordering time.

### 14.3. Chunking Does Not Automatically Produce SIMD

A pipeline might split data into 4,096-row chunks yet still run complex callbacks and random per-row accesses. Chunking organizes data/resources; the compiler can vectorize only if the kernel body and its constraints allow it.

## 15. Alignment, Vector Width, and Tail Elements

A vector holds multiple lanes, yet `N` is rarely divisible by the lane count. For example, an illustrative vector processes 8 values per pass and `N = 19`:

~~~text
Pass 1: [0 1 2 3 4 5 6 7]
Pass 2: [8 9 10 11 12 13 14 15]
Tail:   [16 17 18]   -> handle separately or use a mask
~~~

The compiler may emit:

- A vector loop for full-lane groups.
- A scalar remainder loop for the remaining elements.
- A masked vector loop for the tail, if supported by the ISA and compiler strategy.

You **must not** read past the end of an array to fill lanes unless the buffer is actually allocated to cover it, the operation is defined safely, and the contract allows it. Allocating padding is a design option, but valid elements and padding elements must be clearly separated.

### Does Alignment Need Manual Optimization?

Many modern ISAs support unaligned loads, though cost can vary when vectors cross cache lines or memory pages. Some intrinsics require aligned addresses; misusing them can cause faults.

Before optimizing alignment:

1. Determine the actual alignment of allocators and buffers.
2. Check whether the compiler already emits appropriate vector loads.
3. Verify whether the workload incurs many misaligned or cache-line-crossing loads.
4. Benchmark on target hardware.

Do not add false alignment assumptions to code just to make the compiler vectorize; undefined behavior or memory faults are worse than running scalar.

## 16. Variable-Length Data: SIMD Does Not Automatically Solve Everything

Columns like `float[]` or `int32[]` are relatively easy to feed into fixed-step loops. However, UTF-8 strings, nested lists, and binary payloads vary in length:

~~~text
strings:
  ["An", "", "Hoc", "Vectorize"]

offsets:
  [0, 2, 2, 7, ...]

data:
  contiguous UTF-8 bytes
~~~

To decode each string, the program must inspect boundaries and may branch based on length/encoding. A specialized byte processor can still use byte-level SIMD, but **columnar + offsets format does not mean all string operations are easy to vectorize**.

One way to leverage simple loops is **filtering by metadata first**:

~~~cpp
std::size_t countNonEmptyUtf8(
    const std::uint32_t* offsets,
    const std::uint8_t* validity,
    std::size_t rows
) {
    std::size_t count = 0;
    for (std::size_t i = 0; i < rows; ++i) {
        const bool present =
            (validity[i >> 3] & (std::uint8_t{1} << (i & 7))) != 0;
        if (present && offsets[i + 1] > offsets[i]) ++count;
    }
    return count;
}
~~~

This snippet checks for **non-zero UTF-8 byte count**, not visible character count. It requires `offsets` to be validated with at least `rows+1` elements, `validity` to have enough bits, and no concurrent modification. When grapheme counting is needed, proper Unicode processing must be used rather than inferring from byte length.

The mindset here is avoiding string decoding or allocation when a query only needs properties computable from offsets/bitmaps.

## 17. A Self-Contained C++17 Example: Preserving Identical Results Across Layout Changes

Let's use a position/velocity simulation example. Both implementations must satisfy the exact same contract: update `x`, `y` of active entities using the same `dt`. The goal is not to declare a winner, but to illustrate how to **write simple kernels and verify equivalence**.

~~~cpp
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

struct Particle {
    float x, y, vx, vy;
    std::uint32_t active;
};

struct SoAParticles {
    std::vector<float> x, y, vx, vy;
    std::vector<std::uint32_t> active;

    std::size_t size() const { return x.size(); }
};

SoAParticles toSoA(const std::vector<Particle>& rows) {
    SoAParticles result;
    const auto n = rows.size();
    result.x.reserve(n);
    result.y.reserve(n);
    result.vx.reserve(n);
    result.vy.reserve(n);
    result.active.reserve(n);
    for (const Particle& p : rows) {
        result.x.push_back(p.x);
        result.y.push_back(p.y);
        result.vx.push_back(p.vx);
        result.vy.push_back(p.vy);
        result.active.push_back(p.active);
    }
    return result;
}

void updateAoS(std::vector<Particle>& rows, float dt) {
    for (Particle& p : rows) {
        if (p.active == 0) continue;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}

void updateSoA(SoAParticles& p, float dt) {
    for (std::size_t i = 0; i < p.size(); ++i) {
        if (p.active[i] == 0) continue;
        p.x[i] += p.vx[i] * dt;
        p.y[i] += p.vy[i] * dt;
    }
}

void checkEquivalent(const std::vector<Particle>& rows,
                     const SoAParticles& cols) {
    const auto n = rows.size();
    if (cols.x.size() != n || cols.y.size() != n ||
        cols.vx.size() != n || cols.vy.size() != n ||
        cols.active.size() != n) {
        throw std::runtime_error("Column sizes mismatch");
    }

    for (std::size_t i = 0; i < n; ++i) {
        const Particle& r = rows[i];
        if (r.active != cols.active[i] ||
            std::fabs(r.x - cols.x[i]) > 0.00001f ||
            std::fabs(r.y - cols.y[i]) > 0.00001f ||
            std::fabs(r.vx - cols.vx[i]) > 0.00001f ||
            std::fabs(r.vy - cols.vy[i]) > 0.00001f) {
            throw std::runtime_error("Data mismatch at a row");
        }
    }
}

int main() {
    std::vector<Particle> rows = {
        {1.0f, 2.0f, 0.5f, 1.0f, 1},
        {3.0f, 4.0f, 2.0f, 0.5f, 0},
        {5.0f, 6.0f, 1.5f, 2.0f, 1}
    };
    SoAParticles cols = toSoA(rows);

    checkEquivalent(rows, cols);
    const float dt = 0.25f;
    updateAoS(rows, dt);
    updateSoA(cols, dt);
    checkEquivalent(rows, cols);

    std::cout << "PASS: AoS and SoA agree; x0="
              << rows[0].x << "\n";
}
~~~

This can be compiled with a C++17 compiler, for example:

~~~bash
g++ -std=c++17 -O3 loops.cpp -o loops
./loops
~~~

This is a **correctness example**, not a reliable benchmark: with only three elements, call, initialization, and check overhead will overwhelm any SIMD difference. When measuring, you need hundreds of thousands or millions of elements, representative data, and a harness separating initialization from computation.

### 17.1. Why Are Results Equivalent Yet Performance May Differ?

In AoS, each `Particle` contains `x, y, vx, vy, active` together. In SoA, all `x` values are contiguous, as are all `vx` values. The compiler can generate different load/store sequences; the update kernel counts as beneficial only when the **entire real workload** improves, including layout conversion if applicable.

### 17.2. Protecting Input Preconditions

The example already checks column lengths in `checkEquivalent`. A production API should validate before calling `updateSoA`: matching column lengths, valid active flags, finite `dt`, and no concurrent buffer mutation. The hot kernel can **trust normalized data** without repeating full validation per element.

## 18. Reading Auto-Vectorization Reports Instead of Guessing

The compiler can automatically convert a simple loop into SIMD, though the outcome depends on the compiler, ISA, flags, data types, and arithmetic semantics. A practical check is asking the compiler to report which loops were vectorized and which were not.

**Reference** commands:

~~~bash
# GCC: report successful/missed vectorization cases.
g++ -std=c++17 -O3 -march=native \
  -fopt-info-vec-optimized \
  -fopt-info-vec-missed \
  loops.cpp -o loops

# Clang: vectorization remarks.
clang++ -std=c++17 -O3 -march=native \
  -Rpass=loop-vectorize \
  -Rpass-missed=loop-vectorize \
  loops.cpp -o loops
~~~

Depending on compiler version and platform, flags may differ or be unsupported. `-march=native` optimizes for the compiling CPU and is **unsuitable when binaries must run on older ISAs**. In multi-machine distributed applications, choose an appropriate target or runtime dispatch.

### What Should You Read in the Report?

- Which loops were vectorized?
- What vector width and interleave factor did the compiler choose?
- Which loops were rejected due to dependence/aliasing/control flow/calls?
- Did it generate a runtime check to verify input/output regions do not overlap?
- Did it emit scalar remainder/tail handling?
- If reported "vectorized," is actual performance better?

**A "vectorized" remark does not guarantee a speedup.** If the kernel is memory-bound, vectorization may yield only a small gain or none at all. If data preparation/writing dominates, speeding up the kernel will not greatly improve the overall task.

## 19. Memory-Bound vs. Compute-Bound: Optimizing the Real Limit

A loop can be limited by **compute capability** or **ability to feed data to the CPU**:

~~~text
Compute-bound:
  many operations per byte loaded
  -> SIMD / higher ILP can help significantly

Bandwidth-bound:
  scans many bytes, few operations
  -> optimize byte traffic, locality, and memory channels

Latency-bound:
  pointer chasing, dependent random lookups
  -> reduce indirection, increase MLP, independent batches
~~~

A conceptual metric is **arithmetic intensity**:

\[
\text{Arithmetic intensity}
=
\frac{\text{Useful operations}}
{\text{Bytes transferred across the memory boundary under consideration}}
\]

For example, a kernel adding two `float32` arrays and writing one output array:

~~~cpp
for (std::size_t i = 0; i < n; ++i) {
    out[i] = a[i] + b[i];
}
~~~

Each element has at least two reads and one write, i.e., 12 **logical** bytes per addition. For very large datasets without cache reuse, the kernel is easily memory-bandwidth-bound. Actual DRAM traffic can differ due to cache, write-allocate, streaming stores, or cache-resident data.

### 19.1. Roofline Is a Guiding Model, Not a Speed Promise

The generalized Roofline model:

\[
\text{Performance}
\leq
\min(\text{Peak compute},
\text{Bandwidth}\times\text{Arithmetic intensity})
\]

It helps ask: do we need to reduce bytes transferred or increase operations per cycle? However, **branching, random latency, locks, I/O, TLB, and function-call overhead** may not be fully explained by a single point on a Roofline chart.

### 19.2. Amdahl's Law: Speeding Up a Loop Does Not Mean Speeding Up the Whole App

If a kernel takes 20% of a request's time and 80% is loading/writing data, even if the kernel becomes infinitely fast, end-to-end speedup cannot exceed `1/0.8 = 1.25`x.

Amdahl's formula:

\[
S_{\mathrm{total}}
=
\frac{1}{(1-p)+p/S_{\mathrm{kernel}}}
\]

Where `p` is the initial time share of the optimized part and `S_kernel` is its individual speedup. **Measure the duration of each stage before investing in SIMD optimization.**

## 20. Benchmarking Loops Properly

A rigorous benchmark must separate **kernel performance** from **correctness**, **data initialization**, and **layout conversion cost**.

### 20.1. What Should a Test Suite Vary?

| Variable | Suggested levels to test | Effect to observe |
|---|---|---|
| `N` / working set | Smaller than L1/L2, near LLC, larger than LLC | Cache hits and DRAM bandwidth |
| Data type | `int32`, `float32`, `float64` | Lane count, SIMD type, and byte traffic |
| Layout | AoS, SoA, AoSoA if applicable | Locality and vectorization |
| Active ratio | 0%, 1%, 50%, 99%, 100% | Branching, write volume |
| Active distribution | Blocked, random, hotspot | Branch prediction, locality |
| Access pattern | Sequential, strided, random gather | Prefetch, cache/TLB misses |
| Kernel type | Map, filter, reduction, scan | Data dependencies |
| Compiler | Documented flags/target ISA | Autovec, inlining, FMA |
| Thread count | 1, 2, 4, 8... per machine | Scaling, contention, bandwidth saturation |

These levels are for experiment design, not measured results or fixed recommendations.

### 20.2. Separating Two Measurements: Kernel vs. Full Cycle

~~~text
Input -> Validate -> Build layout -> Compute -> Export/Write
         |                |           |          |
         +----- measure each stage ---+          |
         +----------- measure end-to-end --------+
~~~

If SoA makes the kernel faster but every request must convert objects to SoA and back, total time may be slower than AoS. If a SoA snapshot is reused across thousands of computations, build cost can be amortized and that layout may pay off.

### 20.3. Mandatory Conditions to Avoid Measurement Bias

- **Use identical data and results:** checksum, snapshot, or element-wise comparison before examining timing.
- **Warm-up and multiple iterations:** avoid concluding from a single run while caches/JIT/turbo are unstable.
- **Use a monotonic clock:** do not use a system wall clock that can be adjusted to measure intervals.
- **Prevent dead-code elimination:** ensure outputs are consumed so the compiler does not optimize away the entire loop.
- **Keep source/destination valid:** do not measure undefined behavior, signed overflow, or out-of-bounds access.
- **Separate setup from the timer** when measuring the kernel; **include setup** in end-to-end measurements.
- **Restore inputs when the loop mutates** so every benchmark iteration performs the same work.
- **Alternate or randomize test order** to reduce bias from thermals, frequency, and caches.
- **Record the environment:** CPU, RAM, compiler/runtime, flags, data size, thread count, seed, median/p95, and variance.

### 20.4. Small Benchmark Code Example

~~~cpp
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <vector>

using Clock = std::chrono::steady_clock;

float axpyChecksum(std::vector<float>& x,
                   const std::vector<float>& v,
                   float dt) {
    for (std::size_t i = 0; i < x.size(); ++i) {
        x[i] += v[i] * dt;
    }
    float sum = 0.0f;
    for (float value : x) sum += value;
    return sum;
}

int main() {
    const std::size_t n = 1'000'000;
    std::vector<float> original(n, 1.0f);
    std::vector<float> velocity(n, 0.25f);
    std::vector<double> milliseconds;
    volatile float observed = 0.0f;

    for (int rep = 0; rep < 15; ++rep) {
        // Copy sits outside timed region so every pass gets identical input.
        std::vector<float> working = original;
        const auto start = Clock::now();
        for (std::size_t i = 0; i < n; ++i) {
            working[i] += velocity[i] * 0.1f;
        }
        const auto stop = Clock::now();
        // Read result outside timer; illustrative sink only.
        observed = working[n / 2];
        const double ms =
            std::chrono::duration<double, std::milli>(
                stop - start
            ).count();
        milliseconds.push_back(ms);
    }
    std::sort(milliseconds.begin(), milliseconds.end());
    std::cout << "Median kernel ms="
              << milliseconds[milliseconds.size() / 2]
              << " observed=" << observed << "\n";
}
~~~

This snippet is only for learning how to isolate the timer, keep results observed, and take a median. Because `original` is freshly copied right before each pass, data may remain **warm in cache**, defeating your goal if you want to measure streaming from DRAM. Additionally, `observed` only checks one element; production benchmarks must verify the full output via a suitable checksum or separate correctness test, and require more configurations/datasets.

When you want to know whether the compiler vectorized, read remarks or machine code; when you want to know end-to-end benefit, measure the entire pipeline under realistic constraints.

## 21. Common Misconceptions

| Misconception | Why it is wrong | Better approach |
|---|---|---|
| "Writing `for` means the CPU uses SIMD" | The compiler must also prove safety and profitability | Read vectorization reports |
| "Fewer loop lines means faster" | Byte traffic, cache misses, and branches matter more than line count | Profile and measure on workload |
| "SoA is always faster than AoS" | Depends on used fields and access patterns | Test same transformation and data |
| "Adding `restrict` is always safe" | Violating alias contracts can cause undefined behavior | Declare only when non-overlap is guaranteed |
| "Using SIMD means running parallel across cores" | SIMD and multi-threading are two different layers | Distinguish lanes from workers/cores |
| "Branchless is always fast" | Can perform invalid reads or redundant work | Preserve semantics, benchmark |
| "Every reduction can combine arbitrarily" | Floating-point isn't strictly associative; scans have dependencies | Define tolerances and reducer types |
| "More unrolling is always better" | Bloats machine code, register pressure, and I-cache footprint | Let compiler optimize, then measure |
| "Fastest benchmark run is best" | Easily skewed by turbo/caches | Multiple runs, median/percentiles |
| "Large arrays are always CPU-bound" | Kernels can be DRAM bandwidth-bound | Measure byte traffic and cache |
| "Vector gather is as fast as contiguous load" | Random addresses still cost cache/TLB | Leverage locality/batching when sensible |
| "All aliasing is dangerous" | Contracted in-place can be completely valid | Specify the exact overlap type |
| "Splitting loops doesn't change meaning" | Passes may require a full snapshot | Analyze dependencies first |
| "No need to measure layout conversion cost" | Build/export can dominate the request | Measure kernel separately and end-to-end |
| "Modern compilers always optimize everything well" | Intrinsics, aliases, target ISA, and runtime have limits | Inspect reports/machine code and profile |

## 22. Data-Oriented Loop Design Workflow

**Step 1 — Define the operation.** Is this map, filter, reduce, scan, gather, scatter, or a combination? What are the inputs and desired outputs?

**Step 2 — Establish invariants.** What buffer sizes, ownership, aliasing, data widths, null/missing rules, index bounds, and arithmetic conditions are guaranteed?

**Step 3 — Write a simple scalar version.** Favor a clear `for` loop reading only needed fields, easy to compare results and run tests.

**Step 4 — Identify dependencies.** Do iterations read each other's results? Is there duplicate-target scatter? Are there hidden side effects in callbacks?

**Step 5 — Analyze layout.** AoS or SoA, is data contiguous, what is the stride, is there pointer chasing, TLB pressure, or a working set exceeding cache?

**Step 6 — Measure baseline.** Record latency/throughput, memory footprint, correctness, compiler flags, hardware, and `N` sizes.

**Step 7 — Check autovec.** Use compiler remarks, profilers, and if needed disassembly to understand why the compiler did or did not vectorize.

**Step 8 — Try one change at a time.** E.g., split hot fields, eliminate aliasing, fusion/fission, blocking, reduce branching, convert to SoA, or change the reduction algorithm.

**Step 9 — Re-test correctness.** Include `N=0`, small `N`, tails not divisible by lane count, contracted overlap regions, NaN/overflow, sparse data, and calculation order changes.

**Step 10 — Choose based on the full workload.** A faster kernel does not guarantee a faster API; account for conversion, allocation, GC, I/O, ID lookup, and maintainability.

## 23. Practice Exercises

### Exercise A — Loop Classification

For the following operations, state whether each is map, reduction, scan, gather, or scatter; explain whether iterations are independent:

1. `out[i] = a[i] * 2`.
2. `total += a[i]`.
3. `out[i] = out[i-1] + a[i]`.
4. `out[i] = data[indices[i]]`.
5. `data[indices[i]] += delta[i]`.

**Passing criteria:** recognize scan's dependency and duplicate-address write risk in scatter; do not judge solely by index `i`.

### Exercise B — Alias Check

Consider `out[i] = in[i] + 1`. Try three calls: two separate buffers, `out == in`, and `out = in + 1` in the same buffer. Write expected scalar loop outputs and decide which variants are allowed by a non-overlapping SIMD contract.

**Passing criteria:** clearly state that exact in-place can be element-wise valid while shifted overlap creates loop-carried dependency; do not rely on false alias assumptions.

### Exercise C — AoS vs. SoA

Create 100,000 particles with fields `x, y, vx, vy, active`; write two kernels performing one update step. Test active ratios of 1%, 50%, and 99%. Compare post-update states before recording timings.

**Passing criteria:** correctness tests pass, identical data/`dt`, report SoA construction cost as well if used in a real pipeline.

### Exercise D — Row-Major and Stride

Create a `4096 × 4096` matrix stored row-major; measure row-wise and column-wise sum loops. Explain cache lines, stride, working set, and how changing addition order affects results if switched to floating-point.

**Passing criteria:** do not claim the two loops have bit-identical float arithmetic semantics; interpret results with CPU and compiler info.

### Exercise E — Tail and Vector Width

Write an array addition processing groups of four elements with a scalar tail. Test `N = 0, 1, 2, 3, 4, 5, 7, 8, 9`, both separate input/output and in-place if supported by contract.

**Passing criteria:** no read/write past `N`, no skipped elements, and results match the scalar reference.

### Exercise F — Reduction and Error

Given `[1e20, 1, -1e20, 3]` in a suitable floating-point type, sum in different orders and observe errors. Design a comparison test using absolute/relative tolerance, explaining limits of both tolerances near 0 or when NaN is present.

**Passing criteria:** do not assume all reductions are bit-identical; state when a deterministic reproducible algorithm is needed.

### Exercise G — Compiler Reports and Bottlenecks

Compile `addArrays` and `updateActive` with appropriate optimizations; inspect auto-vectorization remarks. Measure arrays smaller and larger than LLC, tracking time/throughput. If a profiler is available, record cache misses or memory bandwidth.

**Passing criteria:** explain with evidence rather than guessing from source code; do not assert SIMD yields a speedup equal to lane count.

### Exercise H — Choosing Optimizations by Full Pipeline

A batch takes: load 40 ms, transform 30 ms, compute 10 ms, write 120 ms. Assume SIMD cuts compute from 10 ms to 2 ms. Calculate total time before/after in a sequential model and the improvement. Propose two other areas to measure before further optimization.

**Check hint:** before `200 ms`, after `192 ms`, speedup `200/192 ≈ 1.042`x; 4% time reduction. Do not confuse with the 5x kernel speedup.

## 24. Self-Assessment Checklist

- [ ] Understand why a simple loop makes processing explicit.
- [ ] Distinguish scalar, SIMD, unrolling, batching, and multi-threading.
- [ ] Understand SIMD lanes and ISA/data-type constraints.
- [ ] Specify size, ownership, and aliasing contracts before optimizing.
- [ ] Identify spatial/temporal locality, stride, and pointer chasing.
- [ ] Know when to choose AoS, SoA, or hot–cold split based on used fields.
- [ ] Distinguish independent loops from loop-carried dependencies.
- [ ] Understand why shifted overlap can block auto-vectorization.
- [ ] Never replace a bounds-check branch with an unsafe unconditional access.
- [ ] Distinguish map, filter, reduce, scan, gather, and scatter.
- [ ] Recognize duplicate scatter destinations and requirements for reduction/atomics or ordering.
- [ ] Know that floating-point addition can change results when reordered.
- [ ] Evaluate loop fusion, fission, unrolling, and blocking by dependencies and measurements.
- [ ] Properly handle tails, alignment, and non-lane-divisible sizes.
- [ ] Know how to read compiler remarks instead of assuming `for` always becomes SIMD.
- [ ] Distinguish compute-bound, bandwidth-bound, and latency-bound loops.
- [ ] Benchmark with identical input/output, warm-up, multiple runs, and checksums.
- [ ] Include layout build/conversion costs and end-to-end performance.
- [ ] Never sacrifice data contracts, precision, or memory safety solely for speed.

## Conclusion

A **simple loop** is a solid starting point for efficient data processing because it makes clear what data is read, which computation is applied, and which elements are written. CPUs and compilers can leverage such loops to improve locality, prefetching, unrolling, and **SIMD**, but only when constraints around data dependencies, aliasing, memory ownership, branches, ordering, and access safety permit.

In data-oriented programming, the goal is not turning every loop into vector intrinsics, but **expressing clear contracts, keeping transformations easy to test, and laying out data to suit the workload**. Write a correct scalar version first, use tools to inspect auto-vectorization, measure cache/bandwidth on real hardware, and then select changes that improve **the entire job** without corrupting data.
