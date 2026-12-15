# Evaluating Practical SIMD, Conversion Overhead, and Multi-Architecture Performance

> **Chapter:** Vector API  
> **Module:** `JAVA_VERSION_JAVA25` — exploring modern applicable Java capabilities, including runtime optimization, data processing, and performance evaluation across multiple CPU architectures.  
> **Goal:** Know when SIMD delivers practical gains; write and read a Vector API loop with tail handling; identify load/store, type conversion, mask, shuffle, and reduction costs; design fair benchmarks between scalar and vector on x86-64, ARM64, and JDK-supported platforms.

> **Version status:** The Vector API in Java 25 is in its tenth incubator (JEP 508), not a final API. JDK 27 GA continues in its twelfth incubator (JEP 537). `--enable-preview` is not needed; the `jdk.incubator.vector` module must be added. Use this API for experimentation and replaceable code sections, and verify JEP status before every JDK upgrade.

## 1. What problem does SIMD solve?

SIMD (*Single Instruction, Multiple Data*) is a way to perform the same operation across multiple data elements in a single vector instruction. Instead of adding pairs of numbers one by one in scalar iterations, the CPU can add multiple lanes simultaneously using vector registers.

For example, multiplying two arrays:

\[
c[i] = a[i] \times b[i]
\]

Scalar handles one element at a time. Vector can handle a group of elements per iteration, depending on vector width and data type.

```text
Scalar loop:
a[0] * b[0] -> c[0]
a[1] * b[1] -> c[1]
a[2] * b[2] -> c[2]
a[3] * b[3] -> c[3]

Vector loop (example 128-bit with float):
[a0 a1 a2 a3] * [b0 b1 b2 b3]
              |
              v
          [c0 c1 c2 c3]
```

SIMD can be beneficial when the same operation repeats over large amounts of data:

- Image processing: brightness, blur, convolution, pixel conversion.
- Audio/video: sample conversion, mixing, filtering, codec kernels.
- Numerical analytics: sum, dot product, normalization, distance.
- Machine learning: small tensor operations or inference kernels.
- Encryption/decryption and checksums: suitable lane-wise operations.
- Scientific simulations: updating the state of many independent elements.
- Similarity search: vector comparison, distance, and scoring.

Vectorization does not automatically make the entire application faster. It only affects computational sections expressible as multi-lane operations. If time is primarily spent in database, network, locks, allocations, or I/O waits, SIMD in a small loop may barely change end-to-end latency.

## 2. Current Vector API: still an incubator, not a stable production API

The Vector API enables writing vector operations in Java and letting the JIT compiler map them down to CPU-appropriate SIMD instructions at runtime. The API lives in the `jdk.incubator.vector` module.

| JDK | JEP | Status | Notes |
|---|---|---|---|
| JDK 25 | JEP 508 | Tenth Incubator | API provided for experimentation and gathering feedback |
| JDK 26 | JEP 529 | Eleventh Incubator | Continues incubating |
| JDK 27 GA | JEP 537 | Twelfth Incubator | No major implementation/API changes compared to JDK 25; bundled SLEEF for vector math on ARM/RISC-V upgraded to 3.9.0 |
| JDK 28 EA | JEP 548 | Proposed for Thirteenth Incubator | Proposes adding `Vector<Float16>` with IEEE 754 `binary16` lanes; this status does not mean the API is integrated into JDK 28 yet |

At the time of writing, JDK 27 is the latest GA release. JDK 28 is under development; JEP 548 is only in Proposed to Target status. Do not write code relying on `Float16` features from JEP 548 assuming JDK 27 or current JDK 28 EA already contains that API.

### 2.1. Incubator differs from preview

The Vector API is an incubator module, not a preview feature:

- Use `--add-modules jdk.incubator.vector` at compile and run time.
- `--enable-preview` is not needed just to use the Vector API.
- The API may change significantly or be removed in a future JDK.
- Do not expose incubator APIs in the public contract of widely shared libraries unless accepting migration costs.
- You can isolate the vector portion inside an implementation module and keep business APIs using standard Java types.

For production code that should not depend on an incubator, keep the scalar implementation as a fallback or primary implementation. Enable the vector path only where benchmarked and tested for equivalence.

### 2.2. Why does the API continue incubating?

A key reason is that the Vector API needs to coordinate with Project Valhalla and value classes to represent vector values more naturally, reducing special cases in the compiler/runtime. Progress on Valhalla in JDK 28 does not automatically mean the Vector API is finalized or promoted to preview.

Do not use the incubator count to infer API stability. Status must be checked against the JEP and release notes of the exact JDK being deployed.

## 3. How do scalar loops, auto-vectorization, and the Vector API differ?

There are three common ways to handle the same operation:

| Approach | Who decides SIMD? | Advantages | Limitations |
|---|---|---|---|
| Scalar loop | JIT may auto-vectorize if it recognizes the pattern | Simple, portable, maintainable code | Not every loop can be auto-vectorized |
| Vector API | Developer describes lane-wise operations; JIT maps to SIMD | Explicit control over vector ops, masks, reductions, shuffles | Incubator API; requires managing tails and benchmarking |
| Native SIMD via JNI/FFM | Developer or native library selects intrinsics/instructions | Deep platform-specific control | Integration, build, and multi-architecture maintenance cost |

A plain Java loop does not mean “running scalar.” HotSpot C2 can auto-vectorize eligible loops. Therefore, benchmarking the Vector API against a naive scalar loop can yield misleading conclusions if the JIT already optimized the scalar loop well.

Compare at minimum:

1. A natural scalar loop, without manual unrolling.
2. The scalar loop warmed up sufficiently for JIT optimization.
3. The Vector API with preferred species.
4. If justified, another optimized variant such as unrolling or FMA.

If the scalar loop is already auto-vectorized with performance close to the Vector API, keeping scalar is usually simpler. The Vector API offers more value when expressing reductions, cross-lane operations, or patterns the compiler cannot reliably auto-detect.

## 4. Species, shape, and lane determine vector size

The Vector API does not require developers to hard-code a single SIMD width for every CPU. Key concepts:

- **Vector:** a sequence of lanes sharing the same element type.
- **Lane:** a single data position within a vector.
- **VectorShape:** vector width, such as 128, 256, or 512 bits.
- **VectorSpecies:** combines element type and shape, determining the vector's lane count.
- **VectorMask:** a mask enabling/disabling individual lanes in vector operations.
- **VectorShuffle:** a pattern for rearranging/selecting lanes from one or more vectors.

Example with `float`:

| Vector shape | Total bits | `float` lanes |
|---:|---:|---:|
| 128-bit | 128 | 4 |
| 256-bit | 256 | 8 |
| 512-bit | 512 | 16 |

This table simply illustrates dividing the width by 32 bits per `float`. Not every CPU or JDK build supports every shape.

### 4.1. Prefer `SPECIES_PREFERRED`

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` selects the species considered suitable by the runtime for the platform. This is a good choice for code portable across CPUs because the lane count comes from `SPECIES.length()` rather than being hard-coded.

Inspect at runtime:

```java
System.out.println("shape = " + SPECIES.vectorShape());
System.out.println("bits  = " + SPECIES.vectorBitSize());
System.out.println("lanes = " + SPECIES.length());
```

Do not write `i += 8` assuming a vector always has eight lanes. On another CPU, the preferred species might have a different width. Use `SPECIES.length()` and `SPECIES.loopBound(length)`.

### 4.2. When to use a fixed species?

Species such as `FloatVector.SPECIES_128`, `SPECIES_256`, or `SPECIES_512` are useful when:

- Investigating a specific architecture.
- Comparing the impact of vector width.
- An algorithm requires a specific shape to align with data layout.
- Benchmarks prove a fixed species is beneficial on the deployment fleet.

Do not assume `SPECIES_512` is always fastest. Wider vectors may reduce loop iterations, but do not guarantee higher throughput. CPUs can downclock under heavy wide-vector execution, have execution port limits, or hit memory bandwidth bottlenecks.

## 5. Example: multiplying two arrays with scalar and Vector API

Before measuring SIMD, establish a correct, easy-to-read scalar baseline.

```java
static void scalarMultiply(
        float[] a, float[] b, float[] out) {

    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i++) {
        out[i] = a[i] * b[i];
    }
}
```

Vector implementation using preferred species and handling leftover elements with a scalar loop:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

static void vectorMultiply(
        float[] a, float[] b, float[] out) {

    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int i = 0;
    int upperBound = SPECIES.loopBound(a.length);

    for (; i < upperBound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);

        va.mul(vb).intoArray(out, i);
    }

    // Handle remaining lanes after the vector loop.
    for (; i < a.length; i++) {
        out[i] = a[i] * b[i];
    }
}
```

`loopBound(length)` returns the largest position not exceeding length at which a full vector can be loaded. If the vector has 8 lanes and the array length is 19, the vector loop processes the first 16 elements and the scalar tail handles the final 3 elements.

This avoids mask checks in every iteration of the main loop. For large arrays, the loop body does not handle remainder elements; the tail executes at most `SPECIES.length() - 1` times.

### 5.1. Why not compute the loop bound manually with a bit mask?

Do not write:

```java
int upperBound = length & ~(SPECIES.length() - 1);
```

The bit mask formula is only valid when the lane count is a power of 2. The API permits species of other lengths; documentation even notes cases where shapes could have lane counts like 384. Use `SPECIES.loopBound(length)` so code adheres to the API contract.

## 6. Masked operations and tail handling cost

Remainder elements can be handled with `VectorMask` instead of a scalar tail:

```java
static void vectorMultiplyMasked(
        float[] a, float[] b, float[] out) {

    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        var mask = SPECIES.indexInRange(i, a.length);

        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);

        va.mul(vb).intoArray(out, i, mask);
    }
}
```

`indexInRange(i, length)` enables lanes whose indices fall inside the array. Masked loads do not read out-of-range elements; masked stores write only enabled lanes.

### 6.1. Masks are not free

Masked load/store may incur extra processing depending on the CPU and how the JIT lowers instructions. Applying a mask to every iteration, including full iterations, can forfeit part of the performance gain. That is why the Vector API documentation shows both methods:

- Full-block loop with `loopBound()` followed by a scalar tail.
- Masked loop for all elements.

Measure both if the workload involves many small arrays or lengths not divisible by lane count. Do not assume a masked loop is always faster just because the code is shorter.

### 6.2. Masks remain useful for data conditions

Masks are more valuable when the algorithm inherently has per-lane conditions, for example:

- Updating only elements matching a condition.
- Selecting lanes with positive values.
- Skipping invalid data.
- Computing over a variable-sized trailing array slice.

When running a reduction on a masked vector, pass the mask to `reduceLanes(...)` if inactive lanes must not participate in the result. Do not rely on the default values of disabled lanes to substitute for algorithm semantics.

## 7. Dot product: reduction and floating-point numerical differences

Dot product is a good example showing SIMD is not only loading multiple elements, but also combining lanes into a single scalar result.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

static float scalarDot(float[] a, float[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    float sum = 0.0f;
    for (int i = 0; i < a.length; i++) {
        sum += a[i] * b[i];
    }
    return sum;
}

static float vectorDot(float[] a, float[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int i = 0;
    int upperBound = SPECIES.loopBound(a.length);
    FloatVector accumulator = FloatVector.zero(SPECIES);

    for (; i < upperBound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);

        accumulator = va.fma(vb, accumulator);
    }

    float sum = accumulator.reduceLanes(VectorOperators.ADD);

    for (; i < a.length; i++) {
        sum += a[i] * b[i];
    }

    return sum;
}
```

`fma` performs multiply-add per lane. `reduceLanes(ADD)` sums lanes into one scalar. This computation model fits many numerical kernels, though it introduces an important difference from the scalar loop.

### 7.1. Float results may not match bit-for-bit

Floating-point addition is not strictly associative:

\[
(a+b)+c \ne a+(b+c)
\]

Vector reduction may add lanes in a different order than the scalar loop. `fma` can also round once for multiply-add rather than rounding multiplication and addition separately. Consequently, the result may differ in some low-order bits.

This is not necessarily a bug. However, the application must define tolerances and correctness requirements:

- If error only needs to stay within bounds, check with absolute/relative tolerance.
- If results must match scalar bit-for-bit, reductions and FMA may be unsuitable if they alter evaluation order.
- If NaN, infinity, signed zero, or overflow can occur, test them specifically.
- Do not use `assertEquals(expected, actual)` with exact equality for every floating-point vector problem.

### 7.2. Do not enable FMA solely because it sounds fast

FMA can improve throughput and multiply-add precision via single rounding, but results differ from the scalar sequence. Choose FMA based on numerical accuracy requirements, not just timing benchmarks.

If you want semantics closer to scalar, use `mul(...).add(...)` and verify outputs; however, reduction order may still differ. When strict numerical accuracy is required, design an appropriate algorithm and tolerance instead of merely swapping a scalar loop for a vector loop.

## 8. Conversion and data movement overhead

A vector kernel does not spend time only on addition or multiplication. Total cost also includes:

\[
T_{\text{total}} =
T_{\text{load}} +
T_{\text{convert}} +
T_{\text{compute}} +
T_{\text{shuffle}} +
T_{\text{store}} +
T_{\text{tail}}
\]

This is a mental model, not an exact formula measured in CPU cycles. The JIT may merge or eliminate certain steps; some operations may run in parallel or be constrained by the memory subsystem.

### 8.1. Load/store often dictates performance

The best case is typically contiguous data:

```java
FloatVector va = FloatVector.fromArray(SPECIES, a, i);
FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
FloatVector result = va.mul(vb).add(va);
result.intoArray(out, i);
```

The CPU can load a contiguous region, perform lane-wise math, and write contiguous output. If the kernel performs only a few operations per byte read/written, it may be limited by memory bandwidth rather than compute capacity.

Conversely, `gather`/`scatter` reads or writes lanes from scattered locations. These operations can require multiple cache accesses or heavier instructions, especially when indices are dispersed and cache misses are high.

| Data pattern | Typical cost |
|---|---|
| Contiguous load/store | Usually favorable for SIMD and cache lines |
| Small, uniform strided access | May still optimize well; needs measurement |
| Random-index gather/scatter | Can be expensive due to cache misses and address calculation |
| Heavy shuffle/slice/rearrange | Costs cross-lane instructions, depending on architecture |
| Frequent type conversions | Costs extra instructions and may shrink lane count |
| Repeated `toArray()` / temporary array allocation | Introduces extra allocation and data copying |

Do not call `toArray()` inside a hot loop just to bounce between scalar and vector. Keep data in appropriate primitive arrays or `MemorySegment`s and use `fromArray`/`intoArray` directly whenever possible.

### 8.2. Type conversion and shape-changing costs

The Vector API supports lane conversions, such as `int` to `float`, `float` to `double`, or converting between vector species of different element types/shapes.

A conversion can change the lane count:

- Widening: each lane uses more bits, reducing the lane count within the same vector width.
- Narrowing: each lane uses fewer bits, potentially increasing lane count, with risk of precision loss or overflow.
- `convertShape(...)`: converts values to another species; when results do not fit the shape, a `part` selection may be needed.
- `reinterpretShape(...)`: reinterprets bit patterns under another shape/type; this is not a numeric conversion.

For instance, converting `int` to `double` does not merely change a Java type. Each output lane occupies more bits; the target vector may hold fewer lanes. If an algorithm constantly converts back and forth `int → double → int`, conversion and shape-change overhead can consume all SIMD gains.

Design data and operations to stay in the same element type for most of the kernel. Convert only at necessary boundaries, and verify post-conversion accuracy.

### 8.3. Array of Structures and Structure of Arrays

Data layout affects vector loading capability.

Suppose you have a list of 3D points:

```java
record Point(float x, float y, float z) {}
Point[] points;
```

This is Array of Structures (AoS): fields of one point sit together. If a kernel needs to compute solely over all `x` values, the data is not in a contiguous `float[]`; fields must be accessed through objects or gathered.

Structure of Arrays (SoA) separates into individual arrays:

```java
float[] xs;
float[] ys;
float[] zs;
```

If the kernel processes all `x` values, `xs` is a contiguous region, easier to load into vectors. SoA can improve locality and reduce gathers, though it may be unsuitable if most code routinely reads all three coordinates of a single point.

Do not rewrite your entire domain model to SoA just for SIMD. Choose layout based on the dominant workload and weigh conversion costs at input/output boundaries.

### 8.4. Conversion, mask, and shuffle must be included in benchmarks

A benchmark measuring only `va.mul(vb)` while omitting loads, conversions, masks, shuffles, and stores can exaggerate gains. Benchmark the complete kernel with the exact inputs/outputs and full required work.

## 9. Multiple CPU architectures: same source, different instructions

One advantage of the Vector API is that Java source can run across multiple platforms without manually writing per-ISA intrinsics. However, performance depends on CPU, JDK build, OS, vector width, and instruction support.

| Architecture | Common vector instruction families | Things to note |
|---|---|---|
| x86-64 | SSE, AVX2, AVX-512 | Lane count varies with vector width; AVX-512 is not always faster than AVX2 |
| ARM64 | NEON/Advanced SIMD, SVE, SVE2 on supporting CPUs | NEON is typically 128-bit; SVE has CPU-dependent vector length |
| RISC-V | RISC-V Vector extension on supporting CPUs/JDKs | Not all RISC-V chips have identical vector capabilities |
| CPUs without suitable vector instructions | Depends on runtime/JIT capabilities | Do not assume every operation has native vector mapping or equal performance |

### 9.1. x86-64: AVX2 and AVX-512

Some x86-64 CPUs support 256-bit AVX2; some desktop/server CPUs support 512-bit AVX-512. For `float`, these two widths correspond to 8 and 16 lanes.

However, doubling vector width does not mean doubling throughput:

- Execution ports and vector instructions issuable per cycle differ.
- Some CPUs reduce clock frequency during heavy AVX-512 execution.
- Kernels may be bottlenecked by memory bandwidth.
- Gather, shuffle, or conversions may not match the throughput of simple arithmetic.
- JDK and flags may restrict which instruction sets the JVM uses.

Do not force `SPECIES_512` for all x86-64 machines. Default to preferred species and benchmark fixed species only when justified.

### 9.2. ARM64: NEON and SVE

NEON/Advanced SIMD is ubiquitous on ARM64 with a fixed 128-bit vector width. SVE supports vector lengths that vary across CPU implementations; the same binary can run on SVE machines with different vector lengths.

The Vector API lets code adapt via `SPECIES_PREFERRED` and `SPECIES.length()`. Do not hard-code lane counts or assume all ARM64 machines provide SVE/SVE2.

### 9.3. RISC-V and vector math

RISC-V vector support depends on hardware, JDK build, and runtime configuration. JDK 27 continues incubating the Vector API and updates bundled SLEEF to 3.9.0 for vector math intrinsics on ARM/RISC-V.

SLEEF relates to vector math functions like sin/cos/log/exp. Do not infer that every operation in the Vector API goes through SLEEF; addition, multiplication, comparison, load/store, and basic operations have separate implementation paths.

If deploying on RISC-V, benchmark on the exact CPU and JDK distribution running in production. Results on ARM cannot directly predict RISC-V performance.

### 9.4. Inspecting species on each machine

Record at minimum:

```java
System.out.println("JDK: " + Runtime.version());
System.out.println("OS: " + System.getProperty("os.name"));
System.out.println("Arch: " + System.getProperty("os.arch"));
System.out.println("Preferred shape: " + SPECIES.vectorShape());
System.out.println("Vector bits: " + SPECIES.vectorBitSize());
System.out.println("Float lanes: " + SPECIES.length());
```

This information helps explain why the same source may run with different lane counts. It does not replace inspecting assembly or benchmarking.

## 10. Compute-bound or memory-bound?

SIMD shows the clearest benefit when the CPU performs enough operations per data read. Arithmetic intensity serves as a guiding concept:

\[
\text{Arithmetic intensity} =
\frac{\text{Number of operations}}{\text{Bytes of data read/written}}
\]

- **Compute-bound:** time is primarily limited by arithmetic execution capacity. SIMD can raise throughput if JIT maps well and no other bottlenecks exist.
- **Memory-bound:** time is mainly spent waiting on data from cache/RAM. Wider vector instructions may help little if memory bandwidth is already saturated.
- **Latency-bound:** small kernels, sequential result dependencies, or frequent resource waits. SIMD may not accelerate the critical path.

Examples:

| Kernel | Common characteristic | Evaluation focus |
|---|---|---|
| Multiply two large arrays and store output | Often memory-bound | Measure bandwidth, cache behavior, and bytes moved |
| Dot product with many ops per element | Often compute-bound | Measure FMA/reduction and throughput |
| Image filter with neighboring ops | Compute + memory | Measure load reuse, shuffle, and cache |
| Search in pointer-heavy structures | Typically latency/cache-miss bound | SIMD unlikely to help if accesses are dependent |
| Very small arrays per request | Overhead-bound | Measure method call, dispatch, and tail costs |

A kernel that is 4x faster with SIMD may still improve overall application speed by only 5% if it accounts for 10% of total time. Profile first to identify code worth optimizing.

## 11. Fair benchmarking with JMH

Do not use a simple `System.nanoTime()` loop to conclude the Vector API is faster. JIT requires warmup; dead-code elimination, constant folding, CPU frequency, GC, and cache state can distort results.

JMH is the benchmark harness for the JVM. Benchmarks should:

- Have long enough warmup for JIT to compile both scalar and vector paths.
- Have multiple measurement iterations and multiple JVM forks.
- Initialize data outside the measured region.
- Return results or use `Blackhole` to avoid dead-code elimination.
- Use non-constant data to prevent constant folding.
- Benchmark multiple sizes, including smaller than one vector, exactly one vector, one lane off, and large arrays.
- Separate cases where data fits in L1/L2/LLC from data exceeding cache.
- Measure throughput or average time aligned with the goal; do not mix metrics into a single conclusion.
- Run on real hardware for every supported architecture.

### 11.1. JMH benchmark example

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class DotProductBenchmark {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    @Param({"4", "15", "1024", "65536", "1048576"})
    int size;

    float[] a;
    float[] b;

    @Setup(Level.Trial)
    public void setup() {
        a = new float[size];
        b = new float[size];

        Random random = new Random(42);
        for (int i = 0; i < size; i++) {
            a[i] = random.nextFloat() - 0.5f;
            b[i] = random.nextFloat() - 0.5f;
        }
    }

    @Benchmark
    public float scalar() {
        float sum = 0.0f;
        for (int i = 0; i < size; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }

    @Benchmark
    public float vector() {
        int i = 0;
        int upperBound = SPECIES.loopBound(size);
        FloatVector acc = FloatVector.zero(SPECIES);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            acc = va.fma(vb, acc);
        }

        float sum = acc.reduceLanes(VectorOperators.ADD);
        for (; i < size; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }
}
```

Sizes `4` and `15` test small cases and tails; `1024`, `65536`, `1048576` represent larger data ranges. These numbers are merely illustrative parameters; add sizes matching your real workload.

### 11.2. Reading results and profilers

Example JMH run:

```bash
java -jar target/benchmarks.jar ".*DotProductBenchmark.*" \
     -f 3 -wi 5 -i 8
```

If observing allocation is needed:

```bash
java -jar target/benchmarks.jar ".*DotProductBenchmark.*" -prof gc
```

On Linux, if `perf` is installed and permitted, you can try profilers like `perfasm` to inspect generated assembly and instructions. Profiler tools depend on OS and system permissions; do not assume every machine can run the same profiler.

Analyze results per size. If vector only wins on large arrays, a size threshold may be needed before choosing the vector path. If scalar wins on small arrays, dispatch and tail overhead may outweigh SIMD benefits.

## 12. Benchmarking across architectures: keeping comparisons fair

To evaluate portability, run the exact same source, dataset, and benchmark configuration on each machine. Do not compare numbers from an x86 laptop against an ARM server with different core counts, memory bandwidth, and power limits and attribute the entire difference to the Vector API.

Record:

| Metadata | Why needed |
|---|---|
| JDK vendor, version, build | JIT and Vector API implementation may differ |
| CPU model, ISA extensions | Identifies AVX/NEON/SVE/RISC-V vector capabilities |
| OS, kernel, architecture | Affects scheduling and runtime |
| Preferred species, vector bits, lane count | Confirms runtime shape |
| JVM options and GC | Avoids configuration discrepancies |
| CPU frequency/power mode | Avoids results skewed by throttling |
| Memory channels/speed and NUMA | Important for memory-bound kernels |
| JMH forks/warmup/measurement | Ensures reproducible methodology |
| Input size, data distribution | Same kernel with different workloads can flip results |

If the product runs on both x86-64 and ARM64, benchmark each target separately and decide based on each machine group's results. `SPECIES_PREFERRED` helps one source adapt, but does not give two architectures equal throughput.

## 13. Integrating the Vector API into a Java project

Because the Vector API is an incubator module, the project must declare the module at both compile time and runtime.

### 13.1. Compile and run on JDK 25

For projects using the classpath:

```bash
javac --release 25 \
      --add-modules jdk.incubator.vector \
      -d out src/VectorMultiply.java

java --add-modules jdk.incubator.vector \
     -cp out example.VectorMultiply
```

The Vector API is not a preview feature, so do not add `--enable-preview`. The JDK will warn that this is an incubating module; that indicates API status, not a compile error.

### 13.2. Using named modules

If the application has `module-info.java`, declare the dependency:

```java
module com.example.simd {
    requires jdk.incubator.vector;
}
```

Then compile/run via the module path using a JDK containing the incubator module. Do not expose `jdk.incubator.vector` in the public API of other modules if you only want an internal implementation.

### 13.3. Separating vector implementation from business API

Do not expose types like `FloatVector`, `VectorSpecies`, or `VectorMask` in public method signatures of shared libraries. Keep interfaces using primitive arrays, `MemorySegment`, or stable domain types; internal implementations can choose scalar or vector.

Example:

```java
public interface SimilarityKernel {
    float dot(float[] left, float[] right);
}
```

You can have `ScalarSimilarityKernel` and `VectorSimilarityKernel` both implementing the interface. This lets you swap implementations if the Vector API changes across incubator rounds without forcing callers to modify source code.

### 13.4. Running on JDK 27 and JDK 28

JDK 27 still provides the `jdk.incubator.vector` module; JEP 537 continues incubating the API. Use module flags similar to JDK 25, but compile with JDK 27 to get that release's API and implementation.

JEP 548 for JDK 28 is only proposed to target at the time of writing. Do not add `Vector<Float16>` APIs from that proposal into code targeting JDK 25 or JDK 27. As JDK 28 EA/GA evolves, verify actual APIs and JEP status before use.

## 14. Decision workflow: should you use SIMD for this kernel?

```mermaid
flowchart TD
    A["Profile application"] --> B["Find hot CPU-bound kernel"]
    B --> C["Write clear scalar baseline"]
    C --> D["Benchmark scalar after JIT warmup"]
    D --> E{"Did JIT auto-vectorize well?"}
    E -->|Yes| F["Keep scalar if difference is negligible"]
    E -->|No / still bottleneck| G["Write Vector API with preferred species"]
    G --> H["Test tail, mask, and numerical accuracy"]
    H --> I["JMH benchmark on each architecture"]
    I --> J{"Gain consistent and worth the cost?"}
    J -->|No| F
    J -->|Yes| K["Isolate vector path and keep scalar fallback"]
    K --> L["Monitor across JDK upgrades and new hardware"]
```

### 14.1. Checklist before writing vector code

- Have you profiled and confirmed the kernel sits on the critical path?
- Does the kernel perform the same operation over many independent elements?
- Can data be loaded/stored contiguously?
- Is the computation large enough to offset call, mask, tail, and conversion costs?
- Has the scalar loop been warmed up for JIT optimization?
- Is bit-for-bit numerical equivalence required?
- Have small, odd, and non-divisible input sizes been tested?
- Does the project accept depending on an incubator module?

### 14.2. Benchmark checklist

- Use the same JDK vendor/build for scalar and vector.
- Same CPU, power mode, OS, heap, and workload.
- Include JMH warmup, measurement, and multiple forks.
- Generate data in setup, not allocating inside measured code unless the real kernel does.
- Measure multiple sizes, including smaller than lane count and large sizes.
- Measure throughput/latency alongside allocation and memory bandwidth when relevant.
- Run on each deployment architecture; do not extrapolate ARM performance from x86 results.
- Verify numerical accuracy within business-accepted tolerances.
- Inspect JIT assembly when results are hard to explain and profilers are supported.

### 14.3. When to choose scalar?

Keep scalar when:

- JIT already auto-vectorizes and results are nearly equivalent.
- The kernel is small, runs infrequently, or is I/O/latency-bound.
- Data involves pointer-heavy access, gathers, or branches hard to vectorize.
- Conversion and shuffle account for most of the work.
- Required accuracy forbids altering operation order.
- Incubator API upgrade costs outweigh benefits.

Scalar code is not an outdated choice. A clear loop that HotSpot optimizes well, is easy to read, and has no incubator module dependency can be the best choice.

## 15. Common mistakes when optimizing SIMD

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Assuming fixed vector width | CPUs and species differ | Use `SPECIES_PREFERRED`, `length()`, and `loopBound()` |
| Incrementing with `i += 8` | Not portable across all species | Use `SPECIES.length()` |
| Omitting scalar tail | Skips trailing elements or accesses out of bounds | Use loopBound + tail or a masked loop |
| Using mask on every iteration unmeasured | Can add cost compared to scalar tail | Benchmark both approaches |
| Measuring only compute, omitting load/store | Does not reflect real kernel | Measure the complete data pipeline |
| Comparing vector against unwarmed scalar | Scalar not yet optimized by JIT | Use JMH warmup |
| Assuming AVX-512 is always faster than AVX2 | Larger vector width does not guarantee higher throughput | Measure on target CPU |
| Calling `toArray()` inside hot loop | Can cause allocations/copies | Stay in vectors and use direct load/store |
| Using gather on scattered data expecting contiguous speed | Cache misses and address calculation can be costly | Revisit data layout, try SoA |
| Comparing floats with exact equality | Reduction/FMA can change rounding order | Use suitable tolerance |
| Using `--enable-preview` for Vector API | Vector API is an incubator module | Use `--add-modules jdk.incubator.vector` |
| Exposing Vector API in public contract | API is still incubating and may change | Isolate implementation, keep interface stable |

## 16. Practice exercises and completion criteria

### Exercise 1 — Array multiplication with tail

Write scalar and vector implementations to multiply two `float[]` arrays. Test lengths 1, 3, 4, 7, 8, 9, 15, 16, and 17; do not assume preferred species has 4 or 8 lanes.

### Exercise 2 — Mask or scalar tail?

Benchmark two versions: one using `loopBound()` + scalar tail, one using `indexInRange()` across all iterations. Run with small and large arrays; explain why results can differ.

### Exercise 3 — Dot product and numerical accuracy

Compare scalar dot product, vector multiply + reduction, and vector FMA + reduction. Record numerical differences on datasets with large/small values, negatives, NaN, and infinity. Propose a tolerance based on business requirements.

### Exercise 4 — Conversion cost

A pipeline reads `int[]`, converts to `float`, performs computations, and converts back to `int[]`. Separate a conversion-only benchmark from the full kernel benchmark. Determine what share of time conversion takes.

### Exercise 5 — AoS and SoA

Using `Point(x,y,z)` data, sum all `x` coordinates. Compare AoS (`Point[]`) with SoA (`float[] xs`). Explain differences caused by contiguous loads, gathers, and cache locality.

### Exercise 6 — Multi-architecture comparison

Run the same JMH benchmark on an x86-64 machine and an ARM64 machine. Record JDK, CPU, preferred vector shape, lane count, throughput, and numerical error. Do not compare results if configurations and workloads are not equivalent.

### Exercise 7 — Deciding to use the Vector API

A service has three kernels:

- Kernel A: multiplies 32-element arrays per request.
- Kernel B: dot product over 1 million elements, running hundreds of times per second.
- Kernel C: node traversal through a pointer-heavy graph with many conditional branches.

Choose which kernel is worth trying SIMD on first, state your reasoning, and design a benchmark to verify. Do not assume every kernel needs the Vector API.

### Completion criteria

You have completed this lesson when you can:

1. Explain SIMD and distinguish scalar, JIT auto-vectorization, and explicit Vector API.
2. Correctly state that Vector API is an incubator, not preview/final.
3. Use `SPECIES_PREFERRED`, `VectorSpecies.length()`, and `loopBound()` to write portable code.
4. Handle tails with scalar loops or masks and test boundary lengths.
5. Understand costs of load/store, conversion, gather/scatter, shuffle, reduction, and memory movement.
6. Explain how FMA/reduction can alter floating-point results.
7. Recognize performance differences across x86-64, ARM64, and RISC-V.
8. Use JMH with warmup, forks, and multiple input sizes for fair benchmarking.
9. Classify kernels as compute-bound, memory-bound, or latency-bound.
10. Isolate the incubator API, keep a scalar fallback, and re-verify on JDK upgrades.

### References

1. [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): Vector API release in JDK 25.
2. [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator release in JDK 26.
3. [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): JDK 27 status and changes of the twelfth incubator round.
4. [JEP 548 — Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548): proposal for JDK 28; verify status before using new APIs.
5. [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms Vector API remains an incubating feature in JDK 27.
6. [Java SE 25 — `jdk.incubator.vector` package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): examples of vector multiply, masked loop, scalar tail, and preferred species.
7. [Java SE 25 — `FloatVector`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): `fromArray`, `fma`, `reduceLanes`, `intoArray`, and lane operations.
8. [Java SE 25 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `length`, `vectorBitSize`, `indexInRange`, and `loopBound`.
9. [Java SE 25 — `Vector`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): semantics of reductions, conversions, shapes, and vector operations.
10. [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmark harness, annotations, warmup, forks, and profilers.
11. [OpenJDK Valhalla](https://openjdk.org/projects/valhalla/): context on value classes related to the Vector API roadmap.

> **Current note:** JDK 25 features the tenth incubator of the Vector API; JDK 27 GA continues at the twelfth. JDK 28 JEP 548 is only proposed as the thirteenth incubator at the time of writing, not a released API. The Vector API remains useful for experimenting with SIMD kernels and measuring performance, but is not yet a final API to expose by default in public contracts. Always compare against a warmed-up scalar loop, check numerical error, and benchmark on every deployment architecture.
