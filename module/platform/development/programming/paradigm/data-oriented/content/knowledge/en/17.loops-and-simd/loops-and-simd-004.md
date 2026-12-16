# Auto-Vectorization and JIT-Dependent Limits

A Java loop may look as if it processes one element at a time, yet modern CPUs sometimes execute it using **SIMD** (*Single Instruction, Multiple Data*) instructions: one instruction applies the same operation to multiple values. Instead of adding pairs of floats one by one, the CPU can add multiple pairs inside a vector register. A JIT compiler can recognize suitable patterns and emit vector code without the programmer writing SIMD instructions directly.

However, **not every loop gets vectorized**. The outcome depends on operation shape, data dependencies across iterations, compiler analysis capability, method hotness, JDK/JVM, CPU architecture, and workload. A concise loop or primitive arrays do not guarantee SIMD or higher speed.

This lesson belongs to the **Loops and SIMD** chapter of module `DATA_ORIENTED_PROGRAMMING`. Data-oriented thinking helps clarify contracts, reduce shared mutable state, and separate processing from data models. Once independent transformations over clear data are in place, you can evaluate memory layout, locality, batching, and SIMD to balance maintainability with performance.

After this lesson, you will be able to:

1. Distinguish auto-vectorization, explicit SIMD, and multithreading.
2. Identify loops with independent iterations, loop-carried dependencies, and reductions.
3. Understand the roles of the JIT, HotSpot C2, and the SuperWord mechanism conceptually.
4. Recognize limits from branches, indirect accesses, aliasing, tails, and floating-point semantics.
5. Write Java 17 examples with scalar loops and the incubator Vector API, handling remainder elements properly.
6. Design JMH benchmarks and inspect machine code when needed, rather than inferring SIMD from syntax alone.

## 1. What Is SIMD?

In scalar processing, an addition takes two values and produces one value:

```text
a0 + b0 -> c0
```

In vector processing, a single instruction can apply the same addition across multiple lanes:

```text
[a0, a1, a2, a3] + [b0, b1, b2, b3]
                  |
                  v
          [c0, c1, c2, c3]
```

Each lane is one data slot in the vector. A vector can hold multiple integers or floats depending on register width and element type. Lane count depends on hardware and data type; there is no fixed number true for every machine.

```mermaid
flowchart LR
    subgraph Scalar["Scalar"]
      S1["a0 + b0"] --> S2["c0"]
      S3["a1 + b1"] --> S4["c1"]
      S5["a2 + b2"] --> S6["c2"]
      S7["a3 + b3"] --> S8["c3"]
    end
    subgraph Vector["SIMD vector"]
      V1["[a0,a1,a2,a3] + [b0,b1,b2,b3]"] --> V2["[c0,c1,c2,c3]"]
    end
```

### 1.1. SIMD Is Not Multithreading

| Execution mode | How work is divided | Example |
| --- | --- | --- |
| Scalar | One operation on one value at a time | `out[i] = a[i] + b[i]` |
| SIMD | One instruction processes multiple data lanes | Add multiple elements depending on vector width. |
| Multithreading | Multiple threads execute distinct work slices | Split array into segments across threads. |
| SIMD + multithreading | Each thread processes a slice using vector instructions | Multiple cores, each computing multiple elements per step. |

SIMD does not spawn new threads, solve race conditions, or replace a scheduler. It exploits **data-level parallelism within a single execution thread**. When adding multiple threads, you must manage partitioning, array ownership, synchronization, and memory bandwidth.

### 1.2. When Does SIMD Have a Chance to Help?

SIMD fits computations applying the same formula to many elements where iterations do not depend on previous results, data can be read/written in contiguous patterns, and the operation is hardware-supported. Examples: adding two arrays, scaling elements, normalizing numbers, or updating positions of many entities.

SIMD is usually less helpful when each element calls external services, looks up random structures, or depends on the previous element's output. Data preparation/conversion costs can also exceed saved compute time.

## 2. How Does Auto-Vectorization Work on the JVM?

In Java, source code compiles to bytecode. The JVM can interpret bytecode or compile hot methods into machine code. HotSpot includes C1/C2 compilers and tiered compilation; methods typically go through profiling and optimization phases once hot enough.

```mermaid
flowchart TD
    A["Java source"] --> B["Bytecode"]
    B --> C["Interpreter / lower-tier compiler"]
    C --> D["Collect runtime profile"]
    D --> E["JIT compiler optimizes hot methods"]
    E --> F["Analyze loops and dependencies"]
    F --> G{"Suitable pattern?"}
    G -->|"Yes"| H["May emit vector / SIMD instructions"]
    G -->|"No"| I["Scalar code or other strategy"]
    H --> J["CPU executes machine code"]
    I --> J
```

**HotSpot C2** includes loop optimizations, including a mechanism commonly called **SuperWord** to find independent operations that can be packed into vector operations. The compiler can group similar operations across adjacent elements and pick instructions suited to the running CPU.

This is a **JVM implementation detail**, not a guarantee in the Java language specification. Different JVMs, JDK versions, or workloads can produce different code. A method may also not yet be hot enough for C2 compilation when measurement begins.

### 2.1. Why Must the JIT Run Before Optimizing?

The JIT gathers profiles on frequently called methods, frequent branches, actual types at polymorphic call sites, and whether loops are hot enough to justify optimization investment. Therefore, measuring the very first call typically reflects startup/interpreter or unoptimized code. JVM benchmarks require controlled warmup.

### 2.2. The JIT Does Not Know Business Contracts

The compiler does not know that `quantity` is a non-negative item count, `priceVnd` is money requiring exactness, two SoA columns share row keys, or entities must update once per frame. Those are application-defined contracts. Never drop validation or change numeric types merely to help the compiler vectorize.

## 3. Easy-to-Vectorize vs. Hard-to-Vectorize Loops

### 3.1. Independent Iterations

```java
static void add(float[] a, float[] b, float[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Arrays must have equal length");
    }
    for (int i = 0; i < a.length; i++) {
        out[i] = a[i] + b[i];
    }
}
```

Each iteration reads only `a[i]`, `b[i]` and writes `out[i]`; no iteration needs a prior iteration's result. This loop has a **good chance** of vectorization: primitive elements, index-based addressing, simple math, and sequential data flow.

Another example:

```java
for (int i = 0; i < values.length; i++) {
    values[i] = values[i] * scale + bias;
}
```

Each value is processed independently. Still, whether the JIT emits SIMD depends on multiply/add rules, floating-point semantics, aliasing, bounds checks, and CPU architecture.

### 3.2. Loop-Carried Dependency

```java
int state = 1;
for (int i = 0; i < input.length; i++) {
    state = state * 31 + input[i];
}
```

Iteration `i+1`'s `state` depends on iteration `i`'s result. You cannot simply compute iterations independently by packing multiplies/adds and combining them arbitrarily, because transformation order defines the result. Some algorithms can be mathematically reformulated into independent parts, but equivalence must be proven.

### 3.3. Reduction: Sum, Min, Max

```java
long total = 0L;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
```

This is a **reduction**: many elements contribute to one result. One way to vectorize is accumulating per-lane sums and then combining lanes. Automatic support depends on the compiler and data type; reductions differ from independent element-wise loops.

For integers, Java defines `int`/`long` overflow with wraparound semantics. If business logic requires no overflow, use checked operations like `Math.addExact` and preserve that policy when changing computation methods.

For `float` and `double`, **addition order affects rounding**. Java 17 applies strict floating-point semantics to all expressions. If a vector reduction sums in different groupings than sequential scalar order, results can differ in the last bits. Accept this only if the contract allows tolerance; if bit-identical sequential results are required, do not alter reduction order arbitrarily.

### 3.4. Per-Element Branches and Conditions

```java
for (int i = 0; i < values.length; i++) {
    if (values[i] > threshold) {
        output[i] = values[i] * 2;
    } else {
        output[i] = 0;
    }
}
```

Data-dependent branches can make vectorization harder, though not always impossible. The Vector API has **masks** to select lanes meeting conditions; compilers can also turn some branches into selects. Actual efficiency depends on data distribution, CPU, and machine code.

### 3.5. Indirect Access and Gather

```java
for (int i = 0; i < indices.length; i++) {
    output[i] = values[indices[i]] * scale;
}
```

Read addresses depend on `indices[i]`. If indices are near-random, data may span many cache lines; the compiler struggles to form simple contiguous loads. Some architectures provide gather instructions, yet cost and support vary by CPU/JVM. Never assume using the Vector API makes indirect accesses cheap.

## 4. Conditions Making JIT Vectorization Difficult

| Factor | Why it causes difficulty | What to consider |
| --- | --- | --- |
| Cross-iteration dependencies | Next iteration needs previous result | Find provably equivalent independent transform or keep scalar. |
| Pointer/gather access | Hard-to-predict addresses, cache misses | Organize contiguous data, SoA, or friendly indices if workload allows. |
| Complex branches | Lanes may need different execution paths | Measure branch distribution; consider masks or grouping data. |
| Un-inlined method calls | Compiler cannot see through call bodies | Simplify hot paths when profiling warrants; don't force inline blindly. |
| Unsuitable data types | Operation or conversion lacks efficient vector form | Choose business-correct types first; measure each type. |
| Bounds checks / complex loop shape | Compiler cannot prove index range safety | Use canonical counted loops, check lengths outside loop. |
| Tail smaller than one vector | Remaining count smaller than vector width | Handle remainder with scalar or mask. |
| Unclear aliasing/dependence | Reads/writes might interfere across iterations | Clarify ownership and avoid non-contracted overlap. |
| Loop too small | Coordination overhead exceeds benefit | Keep scalar or batch more elements together. |
| Saturated memory bandwidth | SIMD speeds compute, not DRAM reads | Reduce bytes/element, increase reuse, or improve locality. |

### 4.1. Bounds Checks and Canonical Counted Loops

Java checks array indices for safety. In the loop:

```java
for (int i = 0; i < values.length; i++) {
    output[i] = values[i] + 1;
}
```

The JIT can prove `i` stays in bounds and eliminate or hoist range checks (*range check elimination*). If indices vary in complex ways, proving safety is harder. Never skip safety checks or risk out-of-bounds access hoping for speed.

### 4.2. Aliasing and Ownership

If two reference variables might point to the same array or region, the compiler must ensure read/write order does not change results. For same-index operations, exact aliasing can remain safe; for offset accesses or cross-iteration dependencies, memory dependencies can appear.

An explicit contract helps both readers and compilers reason:

- Input arrays are not modified by other threads during processing.
- Output has clear ownership; if in-place writes are allowed, define permitted alias cases.
- No unintended cross-element reads/writes.
- Array lengths and index rules are validated before the hot loop.

Java lacks a universal annotation to mark arrays as `restrict` like some native languages. **Do not assume the JIT always knows or never knows aliasing**; measure on the target JVM.

## 5. Tail Handling: Processing Elements Fewer Than One Vector

If a vector holds `W` elements, an array of `N` elements may not be divisible by `W`. For example, 10 elements with 4 lanes per vector: two vector passes process 8 elements, leaving 2 final elements.

Three common strategies:

1. **Scalar tail:** process the remainder with a scalar loop.
2. **Masked vector:** build a mask for valid lanes, reading/writing only in-bounds elements.
3. **Padding:** add padded elements under a specific contract if proven not to alter results.

A scalar tail is simple and usually good enough. Never read past the end of an array hoping memory happens to exist; that violates safety contracts.

## 6. Java 17 Example: A Loop With Auto-Vectorization Potential

Consider adding two float arrays:

```java
public final class ScalarAdd {
    public static void add(float[] a, float[] b, float[] out) {
        if (a == null || b == null || out == null) {
            throw new NullPointerException("Arrays must not be null");
        }
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
    }
}
```

**Domain conditions:** all three arrays have equal length; each position represents the same element; the result is IEEE 754 `float` addition; no other thread mutates inputs during the call. The code allocates no per-element objects and contains no external calls inside the hot loop.

This is the shape HotSpot C2 **has an opportunity** to vectorize if the method gets hot enough, the compiler proves dependency conditions, and the CPU has suitable instructions. However, this source code **does not prove** SIMD was generated. To confirm, inspect machine code or use an appropriate profiler.

### 6.1. Testing Correctness Before Measuring

```java
import java.util.Arrays;

float[] a = {1.0f, 2.5f, -3.0f, 0.0f, 8.0f};
float[] b = {2.0f, 0.5f,  1.0f, 4.0f, 2.0f};
float[] out = new float[a.length];

ScalarAdd.add(a, b, out);
float[] expected = {3.0f, 3.0f, -2.0f, 4.0f, 10.0f};
if (!Arrays.equals(expected, out)) {
    throw new AssertionError("Incorrect scalar result");
}
```

For element-wise addition, vectorization does not alter addition order within each lane, so exact equality checks work for simple finite examples. For reductions or formulas changing operation order, define tolerances and semantics upfront.

## 7. Vector API in Java 17: Writing Vector Operations Explicitly

Starting in Java 17, the **Vector API** is provided as an incubator module under JEP 414. The API lets you express vector operations in Java; the JVM/JIT maps them to suitable vector instructions where supported by the platform.

This is **not a stable Java SE API as of Java 17**. You must enable module `jdk.incubator.vector` at compile and run time; API signatures may change in subsequent JDK incubator releases.

### 7.1. Adding Arrays with `FloatVector` and Handling the Tail

```java
import java.util.Objects;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void add(float[] a, float[] b, float[] out) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(out, "out");
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(out, i);
        }
        // Remaining elements shorter than one vector are processed scalar.
        for (; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
    }
}
```

Compile and run on JDK 17:

```bash
javac --add-modules jdk.incubator.vector ScalarAdd.java VectorAdd.java
java --add-modules jdk.incubator.vector YourTestMain
```

Explanation:

- `SPECIES_PREFERRED` selects the runtime's preferred vector species on the current platform; lane count is not hard-coded.
- `loopBound` returns the limit of the array prefix processable as full vectors.
- `fromArray` loads a vector starting at `i`; `add` adds corresponding lanes; `intoArray` stores results.
- The scalar tail loop processes the rest without reading past the array end.
- The Vector API still depends on the JIT and CPU; do not assume every operation emits a single hardware instruction or beats scalar.

For tests, run `ScalarAdd.add` and `VectorAdd.add` on identical inputs and compare outputs. For per-lane addition, results should match `float` addition semantics; for reductions or reassociated math, evaluate error against the contract.

### 7.2. Masks for Per-Lane Conditions

The Vector API can build masks:

```java
FloatVector values = FloatVector.fromArray(SPECIES, input, i);
var mask = values.compare(
    jdk.incubator.vector.VectorOperators.GT, threshold);
FloatVector doubled = values.mul(2.0f);
doubled.blend(FloatVector.zero(SPECIES), mask.not())
       .intoArray(output, i);
```

This illustrates selecting results via a mask: lanes above threshold keep doubled values; others receive 0. In real code, check exact API names and semantics for your incubator version and handle the tail. Masks do not guarantee free branching; they merely express per-lane conditions so the implementation chooses how to execute.

### 7.3. The Vector API Does Not Replace the Data Model

The Vector API takes values and vectors; it does not solve:

- Whether two arrays share the same row order.
- Whether monetary prices use the right numeric type.
- Whether an entity was deleted or a handle is stale.
- Whether multiple threads are writing the same buffer.
- Whether missing data is conflated with zero.

Those invariants must be guaranteed before entering the vector kernel.

## 8. Practical Limits of Auto-Vectorization

### 8.1. Loops Mixing Many Kinds of Work

A loop combining map lookups, string checks, exception handling, polymorphic calls, and numeric math may not form a clean vector pattern. You can split stages: validate and resolve relationships at the boundary; pack valid numeric values into primitive arrays; run independent batch math; then map results back to business keys or records.

Splitting stages can make the compute kernel easier to vectorize, at the cost of copying and intermediate buffers. Measure the whole pipeline.

### 8.2. Non-Contiguous Data and Cache Misses

SIMD increases operations per instruction, yet if each lane needs a random address, load latency can dominate. For memory-bandwidth-bound loops, vectorization may yield little throughput gain. Examine spatial locality, working set, AoS/SoA, stride, gather/scatter, prefetching, and data-conversion costs.

### 8.3. Vector Width and Remainders

Vector width varies by CPU. Using `SPECIES_PREFERRED` avoids hard-coding one width, yet performance still shifts across hardware. Arrays not divisible by lane count require tail handling; for very small batches, the tail can dominate the work.

### 8.4. Floating-Point Numbers and Reproducibility

Java 17 always uses strict floating-point semantics. If a vector reduction sums in different groupings than a sequential loop, addition grouping changes and rounding differences can appear. For statistics tolerant of small error, document tolerances and test; for exact financial reconciliation, pick the right numeric model and preserve rounding rules.

### 8.5. Different JVMs, JDKs, and CPUs

HotSpot C1/C2, GraalVM, or other JVMs have distinct optimization pipelines. JDK versions update compilers and libraries; CPUs differ in ISA and vector width; JVM flags, GC, profiling, tiered compilation, and workload affect generated code. Some operations have vector support while others lower to scalar sequences or multiple instructions.

**There is no portable rule that "this Java loop always uses AVX/NEON."** To confirm, measure/inspect on the actual deployment environment.

## 9. Checking Whether the JIT Emits Vector Code

### 9.1. Compilation Logs Are Not Complete Proof of SIMD

You can enable HotSpot diagnostic logs:

```bash
java -XX:+UnlockDiagnosticVMOptions \
  -XX:+PrintCompilation -XX:+PrintInlining YourMain
```

Logs show which methods were compiled and some inlining decisions. They **do not by themselves prove** a loop contains SIMD instructions.

To inspect machine code, some environments use JITWatch to analyze JIT logs; JMH profilers like `perfasm` on Linux when `perf` and a disassembler are available; `-XX:+PrintAssembly` on HotSpot with `hsdis`; or vendor profilers to inspect instruction mix/vector instructions where CPU and tools support it.

These flags and tools are **not portable Java APIs**; output varies by build, OS permissions, and version. A long assembly dump also requires architecture-aware reading, not just searching for the word "vector."

### 9.2. Reading Machine Code and Benchmark Data Together

Even when vector instructions appear, verify whether the hot loop actually executes that code path, how many elements per vector are used, how the tail is handled, whether many memory loads/stores occur, whether fallbacks/deoptimizations happen, and whether output correctness and full-pipeline timing improve.

Machine code confirms **how it executes**, while benchmarks tell you **effectiveness in the workload**. Both belong under the same JDK/CPU environment and data.

## 10. JMH: Comparing Scalar and Vector API Fairly

A benchmark must avoid timing input creation in one variant only, uneven warmup, differing element counts, non-equivalent outputs, measuring startup when targeting steady-state, or letting the compiler eliminate unused results.

### 10.1. Benchmark Example

This benchmark shares input arrays, output array, and size. It assumes `ScalarAdd` and `VectorAdd` are compiled with JDK 17 and run with the incubator module enabled.

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 6)
@Fork(2)
public class VectorizationBench {
    @Param({"128", "16384", "1048576"})
    public int size;

    private float[] a;
    private float[] b;
    private float[] out;

    @Setup(Level.Trial)
    public void setup() {
        a = new float[size];
        b = new float[size];
        out = new float[size];
        for (int i = 0; i < size; i++) {
            a[i] = (i % 101) * 0.25f;
            b[i] = (i % 37) * 0.5f;
        }
    }

    @Benchmark
    public float[] scalar() {
        ScalarAdd.add(a, b, out);
        return out;
    }

    @Benchmark
    public float[] vectorApi() {
        VectorAdd.add(a, b, out);
        return out;
    }
}
```

Run JMH with the vector module:

```bash
java --add-modules jdk.incubator.vector \
  -jar target/benchmarks.jar VectorizationBench
```

If building JMH via Maven/Gradle, configure the module flag for **both compilation and the benchmark's forked JVM**. The command above illustrates running an already properly built executable JMH jar; it does not replace project configuration.

### 10.2. Interpreting Results

| Outcome | Interpretation |
| --- | --- |
| Vector API faster on large arrays, similar on small | Gains may appear once work is large enough; fixed overhead affects small arrays. |
| Both versions nearly equal | JIT may already auto-vectorize scalar, or workload is memory-bandwidth-bound. |
| Vector API slower | Could stem from Vector API/loop overhead, tail, conversions, insufficient warmup, or poor implementation. |
| Results swing widely across machines | ISA, JVM, cache, CPU frequency, and memory systems differ. |
| Throughput increases but error exceeds threshold | Reject until arithmetic semantics are reconciled. |

This benchmark measures the **array-addition kernel** on pre-built inputs. It excludes DB loads, object-to-primitive-array conversion, serialization, or multi-thread sync. Measure end-to-end before deciding on system-wide deployment.

## 11. DOP Helps Prepare Data for Vectorization

Vectorization is usually easier when compute kernels receive explicit primitive columns and independent iterations:

```mermaid
flowchart LR
    A["Input: records / events"] --> B["Validate IDs, units, missing values"]
    B --> C["Snapshot / SoA columns"]
    C --> D["Independent vector-friendly loop"]
    D --> E["Validate output / map to business result"]
    E --> F["Commit or publish"]
```

### 11.1. AoS and SoA

**AoS (Array of Structures)** at the Java model level:

```java
record Measurement(int sensorId, float reading, long timeMillis) {}
Measurement[] measurements = new Measurement[100_000];
```

In standard Java 17, `Measurement[]` is an array of object references; field values do not automatically form an inline contiguous data vector.

**SoA (Structure of Arrays)**:

```java
int[] sensorIds = new int[100_000];
float[] readings = new float[100_000];
long[] timeMillis = new long[100_000];

for (int i = 0; i < readings.length; i++) {
    readings[i] = readings[i] * 1.5f + 2.0f;
}
```

The compute loop reads only `readings`, skipping `sensorIds` and `timeMillis`. This can boost locality and expose a contiguous pattern to the compiler. However, **matching row indices** across columns must be maintained; sorting or filtering one column alone corrupts data relationships.

### 11.2. ECS and Batching

In ECS, a system updating many entities sharing components can iterate contiguous data chunks. If the system applies one formula over `Position` or `Velocity`, columnar layout and batching enable vectorization. Yet random-ID component lookups still risk gathers/cache misses; structural changes need command buffers/barriers; parallel systems require access declarations or partitioning; overly large batches raise peak heap and latency. SIMD never replaces validation, generational handles, or component consistency.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming short loops always vectorize | JIT depends on workload and compiler | Inspect machine code and benchmark. |
| Thinking Java runs SIMD on the very first call | Code may not be JIT-optimized yet | Warmup with realistic workload. |
| Equating SIMD with multithreading | Ignores lane vs. thread differences | Measure vectorization and concurrency separately. |
| Expecting SIMD to resolve dependent loops | Evaluation order cannot change arbitrarily | Identify dependencies and prove transformations. |
| Vectorizing float reductions and expecting bitwise scalar match | Addition order can differ | Specify tolerance or keep exact order. |
| Using `float` for money to gain more lanes | Rounding errors break business rules | Keep contract-compliant numeric types. |
| Ignoring tail or reading past array end | Wrong results or safety violations | Scalar tail or valid mask. |
| Using Java 17 Vector API without module flag | Compile/run fails to find module | Enable `--add-modules jdk.incubator.vector`. |
| Treating incubator Vector API as stable API | Version-fragile code | Verify JDK and API version. |
| Thinking `SPECIES_PREFERRED` has fixed width | Different machines have different lane counts | Use species dynamically and test on target. |
| Comparing benchmarks with differing inputs or no warmup | Unfair conclusions | Identical data, setup, JMH forks/warmup. |
| Seeing vector instructions in assembly and declaring system speedup | Ignores memory/I/O/GC and full pipeline | Measure end-to-end throughput/latency. |
| Converting entire system to SoA for one loop | Higher conversion cost and complexity | Optimize proven hot paths only. |

## 13. Pre-Vectorization Optimization Checklist

```text
Operations and data units to preserve:
Are iterations independent or loop-carried dependent:
Is there a reduction? Does operation order affect results:
Data types: int/long/float/double and overflow/rounding policy:
Are arrays contiguous, equal length, and sharing row-index mapping:
Aliasing/ownership: can inputs and outputs overlap or mutate concurrently:
Branches, method calls, exceptions, or gathers in the hot loop:
Batch size and tail proportion:
JDK/JVM/CPU/ISA and JIT state:
Is scalar baseline warmed up and correctness-tested:
Does Vector API require incubator module flags:
Has machine code been inspected with appropriate tools:
JMH with identical data, setup, forks, warmup, throughput:
Measured allocation/GC, cache/bandwidth, and end-to-end:
Cost of AoS -> SoA, ECS, batching, and data export:
Acceptance criteria: speed, correctness, precision, maintainability:
```

**Practice exercise.** A service processes one million `float` measurements per batch. Each element computes `output[i] = input[i] * 1.25f + 3.0f`. Inputs may include NaN and infinity; element order must be preserved.

1. Write a Java 17 scalar loop and test with an empty array, sizes smaller than vector width, sizes divisible by vector width, and sizes not divisible by vector width.
2. Write an incubator Vector API version with a scalar tail; compare outputs against scalar under defined NaN, infinity, and tolerance policies.
3. Explain why an element-wise transform is easier to vectorize than a sequential sum reduction.
4. Set up a JMH benchmark across multiple sizes with identical inputs, warmup, and forks. Measure throughput and data-conversion costs if any.
5. On the target machine, use suitable JIT logs/assembly profilers to verify whether the scalar loop emits vector instructions. Record JDK, JVM, CPU, and tools used.
6. Add an SoA version with `sensorId[]` and `input[]`; measure the compute loop alone and the full conversion pipeline.
7. If processing with multiple threads, split non-overlapping batches and explain why SIMD does not replace synchronization or data ownership.

**Conclusion:** Auto-vectorization is a compiler/JIT capability when recognizing independent operations executable across multiple lanes; **it is not a promise of Java syntax**. Loop dependencies, indirect accesses, branches, aliasing, tails, floating-point semantics, batch sizes, and memory bandwidth can all limit gains. Protect data contracts and correctness first, write clear loops, warm up and measure with JMH, inspect machine code when needed, and only then decide on Vector API, SoA, ECS, or batching for real workloads.
