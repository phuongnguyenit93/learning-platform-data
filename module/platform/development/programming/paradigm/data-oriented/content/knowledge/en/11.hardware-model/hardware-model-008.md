# Introduction to SIMD and Processing Multiple Elements in One Instruction

When computing across millions of elements, data layout and how the CPU executes instructions can strongly affect performance. **SIMD** (*Single Instruction, Multiple Data*) is a technique that performs **the same operation on multiple data elements** within one vector operation. It is one tool for making batch processing more efficient, though SIMD does not automatically solve memory-access, algorithmic, or concurrency issues.

This lesson belongs to the **Hardware Model** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Within the module's scope, we care both about clear data contracts and representations and about memory, locality, ECS, batch processing, and SIMD. This lesson builds a mental model of SIMD, illustrates it with array arithmetic and C++/TypeScript code, and shows how to apply it with verification without trading away correctness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what SIMD is and distinguish it from scalar processing, multithreading, and GPUs.
2. Understand **lanes**, **vector registers**, **vector width**, **load / compute / store** operations, and memory bottlenecks.
3. Recognize loops that are easy vs. hard to vectorize: independent operations, contiguous access, conditional branches, loop-carried dependencies, and gather/scatter.
4. Write examples processing four `float32` values with vector instructions while handling leftover (*tail*) elements accurately.
5. Understand why **AoS/SoA**, TypedArrays, ECS, and batching can assist SIMD yet **do not guarantee** SIMD will be used.
6. Design tests for numeric outputs, type bounds, and benchmarks before optimizing.

## 2. From One Element to Multiple Elements

Consider two numeric arrays and the requirement to add them pairwise:

~~~text
a = [1, 2, 3, 4, 5, 6, 7, 8]
b = [9, 8, 7, 6, 5, 4, 3, 2]

out[i] = a[i] + b[i]
out    = [10, 10, 10, 10, 10, 10, 10, 10]
~~~

In *scalar* execution, we picture the CPU processing one element at a time:

~~~text
Step 1: out[0] = a[0] + b[0]
Step 2: out[1] = a[1] + b[1]
Step 3: out[2] = a[2] + b[2]
Step 4: out[3] = a[3] + b[3]
...
~~~

With SIMD offering **four 32-bit floating-point lanes**, a single vector addition instruction can add four element pairs simultaneously at the vector-operation level:

~~~text
Vector a:    [1 | 2 | 3 | 4]
Vector b:    [9 | 8 | 7 | 6]
             ---------------
Vector out: [10 |10 |10 |10]

Vector a:    [5 | 6 | 7 | 8]
Vector b:    [5 | 4 | 3 | 2]
             ---------------
Vector out: [10 |10 |10 |10]
~~~

**What "one instruction" means:** one vector instruction describes adding across multiple elements; it does not mean all data is loaded from RAM, computed, and stored back in **a single clock cycle**. Latency, throughput, and internal micro-operations still depend on CPU architecture, execution units, and memory state.

### Four Core Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Lane** | One element slot within a vector | Lanes 0, 1, 2, 3 of a four-`float32` vector. |
| **Vector register** | Register holding multiple elements at once | A 128-bit register holding 4 × 32 bits. |
| **Vector width** | Total bits operated on in vector form | 128, 256, 512 bits in certain instruction sets. |
| **Vector instruction** | One operation applied across multiple lanes | Add, multiply, compare, bit-shift, masked select. |

Lane count depends on both **vector width** and **element type**:

\[
\text{lane count} = \frac{\text{vector width (bits)}}{\text{bits per element}}.
\]

For a 128-bit vector: 4 lanes of `float32` or 2 lanes of `float64`; for 8-bit integer operations, the same 128 bits hold 16 elements. Support for specific operations depends on the instruction set; not every CPU supports every type-and-operation combination.

## 3. Where Does SIMD Sit in the CPU Model?

SIMD is **data parallelism within a single execution thread**. The CPU must still fetch data from memory, decode/issue instructions, execute operations, and store results.

~~~mermaid
flowchart LR
    A["Memory / cache: contiguous array"] --> B["Vector load"]
    B --> C["Vector register: multiple lanes"]
    C --> D["Vector ALU: one operation per lane"]
    D --> E["Vector store"]
    E --> F["Memory / cache: results"]
~~~

In practice:

- **Load / store** is often a major share of the cost, especially for large arrays.
- **Caches** keep data closer to the CPU than main memory when locality is good.
- **Vector registers** let multiple values be processed without reading/writing individual elements between steps.
- **Execution units** have throughput limits; CPUs execute diverse instructions, with no guarantee that "k scalar instructions will become one instruction running k times faster."

A cache line on many common CPUs is **64 bytes**, though this is not a constant across all hardware. Reading adjacent elements sequentially helps memory and caches operate more smoothly than jumping randomly across addresses.

### Distinguishing Data Parallelism from Task Parallelism

| Technique | Unit of Parallelism | Example |
| --- | --- | --- |
| **Scalar loop** | Typically expresses one operation per element in source | Adding array elements one by one. |
| **SIMD** | One operation applied to multiple data lanes | Adding four or eight number pairs per vector op. |
| **Multithreading** | Multiple threads executing different work regions | Each thread processes a slice of an array. |
| **GPU** | Vast thread groups / execution units in suitable parallel models | Shaders processing millions of pixels or matrix ops. |

**SIMD and multithreading can be combined.** For instance, four threads process four disjoint data ranges; inside each thread, the compiler uses SIMD across elements. Still, avoid multiple threads writing to the same unsynchronized buffer.

GPUs also execute uniformly across many elements/threads, yet their programming model and data-transfer overhead differ from CPU SIMD. Do not equate CPU SIMD with GPUs or assume every workload belongs on a GPU.

## 4. Common SIMD Instruction Sets

SIMD is a **general concept**; each architecture provides its own instruction set:

| Platform / ISA Family | Typical Width | Notes |
| --- | --- | --- |
| x86 **SSE** | 128 bits | E.g., four `float32` additions in one vector. |
| x86 **AVX / AVX2** | 256 bits for many ops | AVX supports floating-point vectors; AVX2 expands 256-bit integer ops. |
| x86 **AVX-512** | Up to 512 bits per ISA/variant | Adds masks and extensions; support varies by CPU. |
| ARM **NEON / Advanced SIMD** | Typically 128 bits | Widespread on modern ARM, especially mobile and many servers. |
| ARM **SVE / SVE2** | Implementation-defined scalable width | Vector-length agnostic programming with predication. |
| RISC-V **V extension** | Vector-length agnostic | Elements processed per op depend on hardware config and vector state. |
| **WebAssembly SIMD** | 128 bits with `simd128` | Provides vector ops in WebAssembly runtimes supporting the feature. |

**Do not infer support solely from the OS name.** Available instruction sets depend on hardware, configuration, compiler, runtime, and sometimes OS policies. Code using intrinsics must target the intended CPU; binaries distributed across diverse CPUs need capability detection and a **fallback** if older machines are supported.

Beyond nominal width, two CPUs supporting the same ISA can still differ in execution unit count, memory bandwidth, operating frequency, and instruction latencies. Always measure optimizations on target machines.

## 5. Simple Example: Adding Two Arrays

Before writing explicit vector instructions, confirm the **contract of the computation**:

- Both input arrays have the same length `n`.
- Pointers reference valid memory for `n` elements each.
- The output buffer has space for `n` elements.
- In the C++ SIMD example below, input and output regions **do not overlap in a way that overwrites unread elements**; the simplest approach uses three separate buffers.
- Addition uses 32-bit floats. We accept rounding differences appropriate to the type and hardware; if exact integers or decimals are required, change representation and arithmetic.

### 5.1. Scalar Reference Version, Easy to Verify

~~~cpp
#include <cstddef>

void addScalar(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
~~~

This serves as a reliable test oracle. **Scalar source code does not necessarily produce scalar machine code**: under optimization flags, the compiler may auto-vectorize the loop once safety conditions are proved or checked.

### 5.2. Explicit SIMD Version on x86 SSE

The following uses x86 SSE intrinsics, four **`float32`** values per vector. This illustrates an SSE-enabled target, not portable C++ for every architecture.

~~~cpp
#include <cstddef>
#include <xmmintrin.h> // x86 SSE intrinsics

void addSse(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    std::size_t i = 0;

    // Each iteration computes four elements. Pointers and buffers are valid.
    for (; i + 4 <= n; i += 4) {
        const __m128 va = _mm_loadu_ps(a + i);
        const __m128 vb = _mm_loadu_ps(b + i);
        const __m128 vs = _mm_add_ps(va, vb);
        _mm_storeu_ps(out + i, vs);
    }

    // Tail of fewer than four elements.
    for (; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
~~~

Step-by-step explanation:

1. `_mm_loadu_ps` loads four `float32` values from an address not required to be 16-byte aligned into a vector register.
2. `_mm_add_ps` adds corresponding lanes of the two vectors.
3. `_mm_storeu_ps` stores the four lane results to the output array.
4. The second loop handles the **tail**, i.e., the remaining `n % 4` elements.

For `n = 10`: two vector iterations process elements 0–7, and the scalar loop processes elements 8–9. You must never load a vector past the end of an array thinking "I will ignore the extra lanes": **reading past valid bounds is still a memory error**, even if the trailing lanes go unused.

**Note:** on other architectures and instruction set extensions, **masked load/store** or predication can handle the tail; the code above uses a scalar loop for clarity. Intrinsics are ISA/compiler-specific interfaces, not portable standard C++ APIs.

### Why Use Unaligned Loads?

`_mm_loadu_ps` stands for **unaligned load**, allowing loads from addresses not aligned to 16 bytes as long as the accessed memory is valid. Aligned load instructions impose stricter address requirements. Depending on the CPU and whether data crosses a cache-line boundary, unaligned accesses can incur different costs; do not guess speed solely from intrinsic names.

## 6. Auto-Vectorization: Letting the Compiler Generate SIMD

Writing intrinsics manually is not always necessary. For straightforward loops, an optimizing compiler can recognize independent operations and emit SIMD instructions automatically.

~~~cpp
void scaleAndBias(
    const float* input,
    float* output,
    std::size_t n,
    float factor,
    float bias
) {
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = input[i] * factor + bias;
    }
}
~~~

This loop has favorable traits:

- Each `output[i]` depends only on `input[i]`, not on `output[i - 1]`.
- Memory access is sequential and predictable.
- No per-element business branching.
- Uniform arithmetic on every iteration.

To vectorize, the compiler must also know or verify safety regarding **aliasing** between memory regions. If `output` partially overlaps `input`, a vectorized schedule differing from the scalar loop could alter outputs. The compiler may refuse to vectorize, emit a runtime overlap check, or emit clean vector code when non-aliasing is guaranteed.

### Reasons a Compiler Might Not Vectorize

| Obstacle | Example | Mitigation |
| --- | --- | --- |
| **Loop-carried dependency** | `x[i] = x[i - 1] + a[i]` | Needs a different algorithm like a well-defined prefix scan; do not reorder arbitrarily. |
| **Unclear aliasing** | Two pointers might overlap dangerously | Establish clear buffer contracts, runtime checks, or truthful compiler hints. |
| **Indirect access** | `sum += values[index[i]]` | Hardware gather if supported, layout change, or algorithm change when appropriate. |
| **Divergent lanes** | Complex per-element calls/branches | Masking, batch splitting, or accept scalar if conversion overhead is too high. |
| **Calls with side effects** | Logging, I/O, or shared state mutation per step | Separate pure computation from side effects. |
| **Strict arithmetic rules** | Exact summation order or special NaN handling required | Respect arithmetic rules or pick a provably equivalent vectorized method. |

Many compilers offer options to inspect **vectorization reports**. Check generated machine code or optimization reports before claiming a loop uses SIMD. Optimization flags merely allow the compiler to attempt vectorization; they **do not guarantee** every loop vectorizes or runs faster.

## 7. Data Layout: AoS and SoA

When processing large datasets, **where data lives in memory** can matter just as much as the arithmetic itself.

Consider entities with position and velocity:

~~~cpp
struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};
~~~

### AoS — Array of Structures

~~~text
particles:
  [x0,y0,vx0,vy0] [x1,y1,vx1,vy1] [x2,y2,vx2,vy2] ...
~~~

**AoS** is convenient when operations need every attribute of an entity. Yet if you want to update only `x` from `vx` across millions of items, `x0, x1, x2...` sit interleaved among other fields.

### SoA — Structure of Arrays

~~~text
x:  [x0,  x1,  x2,  x3, ...]
y:  [y0,  y1,  y2,  y3, ...]
vx: [vx0, vx1, vx2, vx3, ...]
vy: [vy0, vy1, vy2, vy3, ...]
~~~

**SoA** places each processed column in a contiguous region. If the update is:

\[
x_i^{\text{new}} = x_i^{\text{old}} + v_{x,i}\,\Delta t,
\]

the CPU can load consecutive `x` and `vx` values into vector registers, multiply, and add lane by lane.

~~~mermaid
flowchart TD
    A["AoS: [x,y,vx,vy] per entity"] --> B["May need strided/interleaved access or layout conversion"]
    C["SoA: contiguous x[] and vx[]"] --> D["Sequential pass over same-field values"]
    D --> E["Strong candidate for vectorization"]
    B --> F["Actual performance depends on workload"]
    E --> F
~~~

**There is no rule that SoA is always faster than AoS.** If every operation needs all four fields of one element, AoS can exhibit good cache utilization. Switching to SoA also incurs maintenance overhead across synchronized columns and can make per-entity lookups less convenient.

### Connection to ECS

In an **Entity Component System (ECS)**, identical components can be stored column-wise or in *archetype chunks* so systems scan entities possessing the exact required components rapidly. For instance, a movement system reads/writes `Position` and reads `Velocity`:

~~~text
Dense entity IDs: [E10, E20, E30, E40]
posX:             [1.0, 2.0, 3.0, 4.0]
velX:             [0.1, 0.0, 0.2, 0.1]
~~~

The processing loop can scan two numeric columns. However, **array slot index is not a durable ID**: when deleting or sorting entities, the system must update mappings, move columns consistently, and prevent two systems from writing shared data concurrently without synchronization.

SIMD is **an optimization opportunity** enabled by suitable layout, not a requirement for a design to qualify as ECS or DOP.

## 8. TypeScript Example: Columnar Data

In JavaScript/TypeScript, `Float32Array` provides contiguous 32-bit floating-point storage. This is a useful representation for numeric processing and buffer interchange with certain APIs.

~~~typescript
type MotionColumns = Readonly<{
  x: Float32Array;
  vx: Float32Array;
}>;

function advance(columns: MotionColumns, dt: number): Float32Array {
  if (columns.x.length !== columns.vx.length ||
      !Number.isFinite(dt)) {
    throw new Error("Invalid input");
  }

  // Keep inputs intact; allocate output copy.
  const nextX = new Float32Array(columns.x.length);
  for (let i = 0; i < nextX.length; i++) {
    const position = columns.x[i];
    const velocity = columns.vx[i];
    if (!Number.isFinite(position) ||
        !Number.isFinite(velocity)) {
      throw new Error("Non-finite position or velocity");
    }
    nextX[i] = position + velocity * dt;
  }
  return nextX;
}

const columns: MotionColumns = {
  x: new Float32Array([0, 10, 20, 30]),
  vx: new Float32Array([1, 2, 3, 4])
};
const after = advance(columns, 0.5);
console.log(Array.from(after)); // [0.5, 11, 21.5, 32]
~~~

This code illustrates a **clear data contract** and a **layout favorable to sequential scans**. `Float32Array` **does not mean** the JavaScript snippet above is guaranteed to be JIT-compiled to SIMD. Depending on engine and version, the compiler may apply different optimizations. When specific vector instructions are mandatory, options include WebAssembly SIMD or native bindings with capability checks.

When using typed arrays, also remember:

- Values are stored as `float32`, so decimals such as `0.1` round to the nearest representable binary float.
- Both columns must share **the same logical row count**, not just matching names or formats.
- Operations can yield `Infinity` if magnitudes overflow; input and output contracts must define how to handle that.
- In this example, inputs are read without mutation. In systems updating in place, buffer ownership must be explicit to avoid reading half-updated states.

## 9. Tails, Masks, and Per-Element Branches

### 9.1. Leftover Tail Smaller Than Vector Width

If a vector holds four elements but the input has ten elements:

~~~text
Vector #1: [0, 1, 2, 3]
Vector #2: [4, 5, 6, 7]
Tail:      [8, 9]
~~~

Three common approaches:

1. Process the tail with a scalar loop.
2. Use masked load/store or predication if the ISA supports it and proper APIs are used.
3. Pad the allocated buffer to a multiple of vector width, **only if** padding is genuinely allocated, does not alter computation semantics, and never accidentally writes outside valid data.

Never assume that because a vector is four lanes wide you can always load the last four slots. Out-of-bounds reads and writes are forbidden even if the program "just discards the extra lanes."

### 9.2. Masks to Express Conditions

Suppose we want values greater than 0 unchanged and 0 otherwise:

~~~text
input:     [-2, 5, -1, 7]
mask x>0:  [ 0, 1,  0, 1]
output:    [ 0, 5,  0, 7]
~~~

On supporting ISAs, programs can generate comparison masks and select results per lane. However, **each lane cannot execute arbitrary independent control flow**. Complex branches, calls with side effects, or irregular memory accesses can impede vectorization.

Masking/predication varies across SSE/AVX, AVX-512, NEON, SVE, and other ISAs. Follow exact ISA semantics and ensure memory accesses for disabled lanes do not fault when using masked operations.

### 9.3. Gather and Scatter

A loop accessing `values[index[i]]` uses **gather** when collecting values from disjoint addresses into one vector; writing `out[index[i]]` is **scatter**. Some ISAs provide such instructions, yet:

- They may still touch many distinct cache lines.
- Costs can be much higher than contiguous access.
- Scatter can write two lanes to the same index, creating conflict resolution or data ordering requirements.

**Contracts must specify valid index bounds and whether duplicate indices are permitted.** Vectorization never justifies skipping bounds checks or altering write order when order affects results.

## 10. Associativity, Reductions, and Floating-Point Rounding

SIMD can also accelerate accumulation, yet when reducing many values to a single sum (**reduction**), **addition order** matters.

Example:

~~~text
Scalar sum:
  (((a0 + a1) + a2) + a3) + ...

Vector partial sums:
  lane0 = a0 + a4 + a8 + ...
  lane1 = a1 + a5 + a9 + ...
  lane2 = a2 + a6 + a10 + ...
  lane3 = a3 + a7 + a11 + ...
  sum = lane0 + lane1 + lane2 + lane3
~~~

Real-number addition is associative, whereas **floating-point** addition rounds and is generally non-associative:

\[
(a+b)+c \ne a+(b+c)
\]

for certain finite floating-point numbers. Consequently, changing addition order via vectorization or parallelism can alter results by a few units in the last place. When handling currency, accounting ledgers, or exact quantities, use integer minor units or contracted decimal types instead of `float32`.

**Arithmetic differences are not automatically bugs**, yet they must be governed: specify types, precision, rounding rules, and error tolerances in tests. If **bitwise identical** output across platforms is required, the problem is stricter and prohibits order-changing optimizations.

### Integer SIMD Has Boundaries Too

Lane-wise integer addition may use **wrap-around** or **saturating** semantics depending on the exact instruction. They are not equivalent:

~~~text
Assume unsigned 8-bit integer, range 0..255
250 + 20 = 270 (mathematical value)

Wrap-around (mod 256): 14
Saturating:             255
~~~

Never assume vector integer addition saturates or detects overflow automatically. Pick instructions and integer types matching the contract, and test boundary values.

## 11. When Does SIMD Actually Deliver a Speedup?

Loops with high element counts, minimal cross-iteration dependencies, contiguous array accesses, and uniform operations are typically **good candidates**:

| Problem | Likelihood of Benefit | Notes |
| --- | --- | --- |
| Element-wise add/multiply/normalize across many numbers | Usually good | Sequential read/write, uniform arithmetic. |
| Updating position from velocity in simulation | Usually good with SoA | Keep columns synchronized and data valid. |
| Pixel / digital signal processing | Often promising | Manage numeric types, padding, and image edges. |
| Scanning and filtering numeric columns with masks | Can be good | Depends on selectivity fraction. |
| Parsing irregular JSON or strings | Algorithm-dependent | Specialized SIMD parsers exist, though not all parsers auto-vectorize. |
| Linked list traversal | Usually difficult | Pointer chasing, cache misses, and data dependencies. |
| Queries with heavy branching and hash lookups | Hard to predict | Gather, masking, and dispatch overhead can dominate. |
| Very small workloads | Often negligible | Setup, dispatch, and tail overhead. |

SIMD changes only **part** of execution cost. If a function spends most of its time waiting on data from RAM, increasing arithmetic throughput may change very little.

### Bandwidth-Limited Model

Adding two arrays reads two arrays and writes one. With `float32`, **useful element-level data** per element is approximately:

\[
4\ \text{bytes read A} + 4\ \text{bytes read B}
+ 4\ \text{bytes written out} = 12\ \text{bytes/element}.
\]

This is a simple model: real traffic also depends on caches, write-allocate, store policies, data reuse, and hardware implementation. Once the CPU is memory-bandwidth-bound, widening vectors from 128 to 256 or 512 bits may **not** raise throughput proportionally.

### Amdahl's Law: Optimizing One Part Does Not Scale the Whole Program Equally

Suppose 30% of runtime sits in a loop sped up **4×**, while the remaining 70% stays unchanged:

\[
S = \frac{1}{(1-0.30) + 0.30/4}
  = \frac{1}{0.775}
  \approx 1.29.
\]

The whole program becomes only about **1.29× faster**, not 4×. This is an idealized model; real performance also depends on layout conversion, bandwidth, and other pipeline stages.

**Takeaway:** focus on code regions consuming substantial time rather than trying to vectorize everything.

## 12. Controlled Performance Measurement

A useful benchmark answers **whether SIMD speeds up the real workload**, not just whether a low-level snippet looks clever.

### Basic Benchmark Workflow

1. **Define operation and contract:** identical inputs, expected outputs, precision, and tolerance policy.
2. **Build a clean scalar baseline:** serves as the test oracle.
3. **Verify vectorization:** inspect compiler reports, disassembly, or appropriate profiling tools.
4. **Sweep sizes:** small cache-resident, medium, and larger than cache; observe where gains emerge.
5. **Repeat sufficiently and track variance:** avoid single-run claims; report medians or distributions.
6. **Monitor memory and CPU:** elapsed time, throughput, allocations, cache misses, CPU utilization, and environment state.
7. **Measure end-to-end:** include batch construction, AoS/SoA conversion, encoding/decoding, and data copies.

Compare variants under the same compiler/runtime, build settings, input data, and target CPU. In native code, optimization flags and target ISA flags dramatically shift outcomes; clarify which binary runs on which CPU.

### Common Traps

- **Dead-code elimination:** benchmark computes a result without consuming it, letting the compiler discard the work.
- **Testing only tiny arrays:** everything sits in cache, misrepresenting production pipelines.
- **Testing only huge arrays:** memory bandwidth saturates, masking SIMD compute gains.
- **Equating vector width with speed:** 256-bit vectors are not automatically twice as fast as 128-bit vectors.
- **Ignoring layout conversion:** converting objects to columns before every pass can cost more than compute savings.
- **Skipping correctness checks:** a vector version dropping tail elements or altering rounding breaks the original contract.
- **Ignoring CPU throttling:** thermals, power caps, and clock scaling skew results.

### Sample Reporting Template

| Metric | Scalar Version | Vector Version | Conclusion Criteria |
| --- | --- | --- | --- |
| Element count | Same `n` | Same `n` | Verify equivalent workload. |
| Numeric type | `float32` | `float32` | Verify precision bounds. |
| Median time | Measured | Measured | Never fill in guessed numbers. |
| Throughput (elements/s) | Measured | Measured | Compare under identical conditions. |
| Memory / conversion cost | Measured | Measured | Account for end-to-end cost. |
| Output difference | Reference | Compared to reference | Within error contract. |

If SIMD wins in a microbenchmark yet fails to improve real latency, the bottleneck likely sits elsewhere (I/O, database, allocations, or thread synchronization).

## 13. Combining SIMD with a DOP Pipeline

A data-oriented system need not feed raw external items directly into SIMD kernels. Separate stages so the compute step receives **validated, suitably structured inputs**.

~~~mermaid
flowchart TD
    A["External data: JSON, files, messages"] --> B["Validate structure and contracts"]
    B -->|Invalid| X["Issues / quarantine"]
    B -->|Valid| C["Normalize types, units, keys"]
    C --> D["Build contiguous batches/columns"]
    D --> E["Scalar or SIMD compute kernel"]
    E --> F["Validate outputs and map results"]
    F --> G["API / storage / downstream pipeline"]
~~~

In this pipeline:

- **Decoder:** validates external data types, field counts, and ranges.
- **Converter:** turns numeric strings, timestamps, or units into meaningful internal representations.
- **Batch builder:** determines layout, validity masks, column lengths, and ID-to-index mappings.
- **Kernel:** performs pure arithmetic on contract-compliant buffers; never mixes JSON parsing or database updates into hot loops.
- **Output adapter:** maps results back to API or storage contracts; never leaks details like registers, slots, or padding outward.

### Missing Data and Masks

A column may contain missing values. Using `0` for both **a genuine zero value** and **a missing value** breaks aggregations. Use a separate validity bitmap/mask:

~~~text
values: [4, 0, 8, 0]
valid:  [1, 0, 1, 1]

Valid values: 4, 8, 0
Valid sum:    12
Valid count:  3
~~~

Mask semantics must be explicitly defined. A column holding `NaN` does not automatically mean "missing" unless specified by contract. In masked vector ops, you can skip disabled lanes or substitute neutral identities, while still **ensuring valid memory bounds** and handling all-missing cases properly.

### Splitting Across Multiple Threads

When data is partitioned into independent batches, each thread can receive a non-overlapping index range:

~~~text
Thread 0: rows [0, 9999]
Thread 1: rows [10000, 19999]
Thread 2: rows [20000, 29999]
...

Inside each thread: vectorize columnar computations.
~~~

Control commit ordering and write ownership. For global reductions, have each thread compute a local partial result and combine them using an appropriate reduction step. SIMD does not replace transactions, synchronization, or associativity checks.

## 14. Key Misconceptions

| Misconception | What to Understand |
| --- | --- |
| "SIMD means four threads running concurrently." | SIMD is one instruction over multiple lanes; multithreading is distinct and can be combined. |
| "256-bit vectors are always twice as fast as 128-bit." | Speed depends on data, ISA, CPU, bandwidth, latency, codegen, and clock frequencies. |
| "TypedArray automatically uses SIMD." | TypedArray provides contiguous numeric layout; whether the JIT vectorizes must be verified. |
| "SoA is always better than AoS." | Depends on fields read together, conversion cost, and real locality. |
| "I can load four elements at the end even if only two remain." | No: handle the tail/mask or allocate genuine safe padding. |
| "SIMD cuts RAM accesses by exactly 4×." | Useful data volume usually stays the same; load/store patterns and caching may change. |
| "Just turning on compiler optimization flags makes every loop SIMD." | Check dependencies, aliasing, target ISA, and compiler reports. |
| "Changing summation order cannot change outputs." | For floating-point, results can differ due to rounding. |
| "Vector integer addition always detects overflow." | Instructions may wrap or saturate; select per contract. |
| "SIMD optimization matters more than data validation." | Fast arithmetic on bad data simply produces wrong results faster. |

## 15. Exercises and Guided Solutions

### Exercise 1 — Counting Lanes

A 256-bit register computes over 32-bit elements. What is the maximum number of 32-bit lanes? What if 64-bit elements are used instead?

**Answer:** `256 / 32 = 8` 32-bit lanes; `256 / 64 = 4` 64-bit lanes. That is the element capacity of the register; whether a specific instruction supports the desired operation still depends on the ISA.

### Exercise 2 — Tail Elements

A kernel processes 8 `float32` elements per iteration on an input of 19 elements. How many vector iterations and how many tail elements remain?

**Answer:** 2 vector iterations (16 elements), leaving 3 tail elements. Do not load a third vector without valid memory backing all lanes.

### Exercise 3 — Choosing Layout

A simulation has one million entities, each with `x, y, vx, vy, health, name`. The position update loop needs only `x, y, vx, vy`. Propose a layout favorable to sequential access and state its trade-offs.

**Hint:** Separate motion columns into SoA or archetype chunks; `health` and `name` stay out of the hot loop. Trade-offs include keeping columns synchronized, migrating layouts when adding/removing entities, and full-entity lookup cost. Measure throughput before concluding.

### Exercise 4 — Should Scalar and Vector Always Match Exactly?

A `float32` sum differs in the last digits after switching from a scalar loop to vector reduction. Should the SIMD version automatically be considered buggy?

**Hint:** No. Check whether altering addition order is allowed by contract, then compare using specified precision/tolerance bounds. If bitwise identity is required, avoid order-changing transformations or use a reproducible summation algorithm.

### Exercise 5 — Measuring Whole-System Speedup

A program spends 40% of its runtime in a kernel sped up 8×, while the other 60% is unchanged. Under Amdahl's ideal model, what is the overall speedup?

**Answer:**

\[
S = 1/(0.6 + 0.4/8) = 1/0.65 \approx 1.54.
\]

You cannot expect the whole program to run 8× faster just because the kernel ran 8× faster. In practice, data overhead and hardware limits also apply.

### Exercise 6 — Optimizing Against Contract

A developer converts all exact-integer revenue amounts into a `Float32Array` and sums millions of entries with SIMD. Why might the output be unsuitable for financial reporting?

**Hint:** `float32` has limited precision; large integers or repeated additions round and fail to preserve exact values. Define units, types, and bounds; use exact integers or decimals (or an appropriate representation) and benchmark under correctness constraints.

### Exercise 7 — SIMD and Branching

A loop walks a list of objects where each object may require validation, a database lookup, logging, or adding two numbers. Which part is a good candidate to extract into a SIMD batch?

**Hint:** Only the independent arithmetic on already-decoded, normalized data—ideally contiguous. I/O, authorization, and validation failures belong in separate stages; never strip checks or mix side effects into the compute kernel for SIMD's sake.

## 16. Summary

- **SIMD = Single Instruction, Multiple Data:** applies one vector operation across multiple lanes, distinct from multithreading or GPUs.
- **Vector width and lane count** depend on ISA and data type; wider vectors **do not guarantee** linear speedups.
- **Load / compute / store** require valid data and suitable layout. Contiguous accesses generally favor caches over random jumps, yet memory bandwidth can still cap speed.
- **Tails, aliasing, masks, gather/scatter, and loop-carried dependencies** are key conditions to examine when vectorizing.
- **AoS, SoA, ECS, and TypedArrays** are representation choices supporting batch processing; none automatically guarantees compiler SIMD emission.
- **Correctness first, speed second:** verify numeric types, overflow behavior, floating-point rounding, missing data, column consistency, and buffer ownership before optimizing.
- **Profile and measure end-to-end:** inspect compiler reports, benchmark realistic sizes, and include layout conversion costs; SIMD improves only the vectorizable portion of work.

**Closing Question:** For a given loop processing many elements, can you pinpoint **which data undergoes uniform work, where it sits in memory, whether iterations depend on each other, how the tail is handled, how accurate numeric results must be, and which measurement proves SIMD actually helps**?
