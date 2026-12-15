# Comparing Scalar and Vector Code and Verifying Practical Gains

> **Chapter: Vector API — Java 24.** `jdk.incubator.vector` allows writing SIMD (*Single Instruction, Multiple Data*) computations directly in Java. In **JDK 24, JEP 489 is the ninth incubator**, **not a finalized standard API**. As of **29/11/2026**, the Vector API remains in its **twelfth incubator in JDK 27 (JEP 537)**. When learning or experimenting, you must enable the module with `--add-modules jdk.incubator.vector`; **do not use `--enable-preview` solely for the Vector API**. This lesson focuses on comparing the same computation between a scalar loop and the Vector API, testing correctness across data lengths, measuring performance in a controlled way, and deciding when to use it. For new systems, choose a **currently maintained** JDK distribution and keep a fallback that does not depend on the incubator.

## 1. How do scalar and vector code differ?

**Scalar** code processes elements using single operations. Given three arrays `int[] a`, `b`, and `out`, we want to compute:

```java
out[i] = a[i] * 3 + b[i];
```

Scalar loop:

```java
for (int i = 0; i < a.length; i++) {
    out[i] = a[i] * 3 + b[i];
}
```

**SIMD** allows a single hardware instruction to apply the same operation across multiple elements (**lanes**) of a vector. If the CPU and JIT provide a vector with **8 `int` lanes**, one vector `mul` describes 8 multiplications of 8 corresponding elements; one `add` describes 8 additions.

```mermaid
flowchart LR
    subgraph S["Scalar — element by element"]
      A0["a[0]*3+b[0]"] --> A1["a[1]*3+b[1]"] --> A2["a[2]*3+b[2]"]
    end
    subgraph V["Vector — processes multiple lanes in one step"]
      B["a[i..i+VL-1]"] --> M["mul(3)"] --> C["add(b vector)"] --> D["out[i..i+VL-1]"]
    end
```

The diagram illustrates only the **concept**. The JIT may **auto-vectorize** the scalar loop on some CPUs, and writing `IntVector` **does not guarantee** optimal SIMD instructions or speedup.

### Key vocabulary

| Term | Meaning | Example |
| --- | --- | --- |
| `IntVector` | Vector of primitive `int` elements | `IntVector.fromArray(...)` |
| **Lane** | A single position holding an `int` value in a vector | 256 bits / 32 bits = 8 lanes |
| `VectorSpecies<Integer>` | Describes element type and shape/lane count | `IntVector.SPECIES_PREFERRED` |
| `SPECIES.length()` | Number of elements processed per vector | Depends on CPU/JVM; do not hardcode 8 |
| `SPECIES.loopBound(n)` | End boundary of full-lane blocks | With 8 lanes, `n=19` ⇒ `16` |
| **Tail** | Remaining elements at the end of the array, fewer than one vector | With `n=19`, handles `16..18` |
| `VectorMask<Integer>` | Allows acting only on valid lanes | `SPECIES.indexInRange(i,n)` |
| **JIT auto-vectorization** | JVM automatically transforms certain scalar loops into SIMD | Must measure and/or inspect machine code |
| **SIMD vs parallel streams** | SIMD processes multiple lanes within one task; parallel threads split work across threads | Two different optimization layers |

## 2. API status and enabling it properly

The Vector API is an **incubating module**, distinct from a **preview language feature** and from a **final** API:

| Java Version | JEP | Vector API Status |
| --- | --- | --- |
| Java 24 | **JEP 489** | **Ninth Incubator** |
| Java 25 LTS | **JEP 508** | **Tenth Incubator** |
| Java 26 | **JEP 529** | **Eleventh Incubator** |
| Java 27 | **JEP 537** | **Twelfth Incubator**, **not yet final** |

Subsequent incubator rounds continue enabling experimentation before the design is standardized; **the API or supporting mechanisms may change or be removed in future releases**. Do not label it a stable Java SE feature simply because it has existed across multiple versions.

### For programs on the classpath (no `module-info.java`)

```sh
# Use javac and java from the same JDK that includes the incubator module.
java --version
javac --version

# Compile:
javac --add-modules jdk.incubator.vector VectorScalarComparison.java

# Run:
java --add-modules jdk.incubator.vector VectorScalarComparison
```

If using source-file mode, you can run:

```sh
java --add-modules jdk.incubator.vector VectorScalarComparison.java
```

A warning **`WARNING: Using incubator modules: jdk.incubator.vector`** may appear; this is an intentional JDK notice. **Do not add `--enable-preview` to try to silence or fix that warning** — the preview flag serves a different purpose.

If writing a **named module**:

```java
module my.vector.experiment {
    requires jdk.incubator.vector;
}
```

Depending on packaging, module path configuration, and runtime, this module descriptor resolves the incubator dependency. With the **classpath** as in the example, you must add the incubator to the module graph via `--add-modules` at **both compile and run time**.

## 3. A complete example: scalar and `IntVector` with the same specification

We use **`int`**, not `float`, so results of both variants can be compared **exact element-for-element**, even when `int` arithmetic overflows (both use Java's `int` arithmetic). This cleanly separates **correctness** testing from floating-point issues, FMA, or reduction ordering.

Save as **`VectorScalarComparison.java`**:

```java
import java.util.Arrays;
import java.util.Random;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorScalarComparison {
    // JVM/CPU selects the preferred species; do not assume a fixed lane count.
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    private static void checkSizes(int[] a, int[] b, int[] out) {
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("All three arrays must have the same length");
        }
    }

    // Baseline: one element per loop iteration.
    public static void scalarKernel(int[] a, int[] b, int[] out) {
        checkSizes(a, b, out);
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] * 3 + b[i];
        }
    }

    // Vector: each iteration processes SPECIES.length() elements.
    public static void vectorKernel(int[] a, int[] b, int[] out) {
        checkSizes(a, b, out);
        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);

            // Same formula as scalar: a[i] * 3 + b[i].
            IntVector result = va.mul(3).add(vb);
            result.intoArray(out, i);
        }

        // Handle tail shorter than a full vector.
        for (; i < a.length; i++) {
            out[i] = a[i] * 3 + b[i];
        }
    }

    private static void checkCase(int n, Random random) {
        int[] a = new int[n];
        int[] b = new int[n];

        for (int i = 0; i < n; i++) {
            a[i] = random.nextInt();
            b[i] = random.nextInt();
        }

        int[] scalar = new int[n];
        int[] vector = new int[n];
        scalarKernel(a, b, scalar);
        vectorKernel(a, b, vector);

        if (!Arrays.equals(scalar, vector)) {
            throw new AssertionError("Result mismatch at length " + n);
        }
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        int[] b = {10, 20, 30, 40, 50, 60, 70, 80, 90};
        int[] scalar = new int[a.length];
        int[] vector = new int[a.length];

        scalarKernel(a, b, scalar);
        vectorKernel(a, b, vector);

        System.out.println("lanes = " + SPECIES.length());
        System.out.println("scalar = " + Arrays.toString(scalar));
        System.out.println("vector = " + Arrays.toString(vector));
        System.out.println("equal = " + Arrays.equals(scalar, vector));

        Random random = new Random(20261129);
        int lanes = SPECIES.length();
        for (int n : new int[] {
                0, 1, lanes - 1, lanes, lanes + 1, 17, 31, 1025
        }) {
            checkCase(n, random);
        }
        System.out.println("All test cases match.");
    }
}
```

**JDK 24+ commands (correct JDK version with the module):**

```sh
javac --add-modules jdk.incubator.vector VectorScalarComparison.java
java --add-modules jdk.incubator.vector VectorScalarComparison
```

The lane-count-independent portion of the output:

```text
scalar = [13, 26, 39, 52, 65, 78, 91, 104, 117]
vector = [13, 26, 39, 52, 65, 78, 91, 104, 117]
equal = true
All test cases match.
```

The `lanes = ...` line **varies by CPU, JVM, and species selection**; do not set a fixed lane count as a cross-platform test expectation.

### Side-by-side comparison

| Task | Scalar | Vector |
| --- | --- | --- |
| Read inputs | `a[i]`, `b[i]` | `IntVector.fromArray(SPECIES, ..., i)` |
| Multiply by 3 | `a[i] * 3` | `va.mul(3)` |
| Add second term | `+ b[i]` | `.add(vb)` |
| Write output | `out[i] = ...` | `result.intoArray(out, i)` |
| Loop step | `i++` | `i += SPECIES.length()` |
| Remainder | Handled naturally in loop | **Must** handle tail |
| SIMD likelihood | JIT **may auto-vectorize** | Code explicitly expresses vector ops |
| Needs incubator module | **No** | **Yes** |

`IntVector` is **immutable/value-based** in the API model: `va.mul(3)` creates a result vector representation rather than mutating `va` in place. On hot execution paths, the JIT can eliminate intermediate objects; **do not assume zero allocation**, especially in the interpreter or on unoptimized CPUs/JVMs.

## 4. Why are `SPECIES_PREFERRED` and `loopBound` needed?

```java
private static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
```

A **species** determines the **element type** and **shape** of a vector. For instance, `IntVector.SPECIES_128`, `SPECIES_256`, and `SPECIES_512` exist, yet the **optimal width** can differ between x86 and AArch64, and even within the same CPU family.

Therefore, when writing **portable** code:

- Use `SPECIES_PREFERRED` so the JVM picks the preferred species on the running platform.
- Use `SPECIES.length()` instead of hardcoding 4/8/16 lanes.
- Use `SPECIES.loopBound(array.length)` to process only **full-lane blocks**.

Suppose a machine has 8 lanes and `n=19`:

```text
Indices:  0 1 2 3 4 5 6 7 | 8 9 10 11 12 13 14 15 | 16 17 18
Block:    [------ vector 1 ----] [------- vector 2 -----] [tail]
loopBound(19) = 16
```

Calling **unmasked** `IntVector.fromArray(SPECIES, a, 16)` in this case can throw `IndexOutOfBoundsException` because it needs to read all 8 lanes. You must use a **scalar tail** as in the example or **masked load/store**.

### Why not compute `loopBound` yourself with bitwise ops?

A formula like `n & ~(lanes - 1)` is only valid when the lane count satisfies specific conditions, typically being a power of 2. The API **does not require user code** to rely on that assumption. `SPECIES.loopBound(n)` expresses the intent directly and is easier to read.

## 5. Alternative tail handling: `VectorMask`

You can process the entire array with **masked** vector loops, including an incomplete final block. Here is an alternative to `vectorKernel`, renamed `vectorKernelMasked`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

// Place in the same class that defines SPECIES and checkSizes in the main example.
public static void vectorKernelMasked(int[] a, int[] b, int[] out) {
    checkSizes(a, b, out);

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Integer> mask = SPECIES.indexInRange(i, a.length);

        IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
        IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);
        IntVector result = va.mul(3).add(vb);
        result.intoArray(out, i, mask);
    }
}
```

Meaning:

- `SPECIES.indexInRange(i, a.length)` marks lanes whose actual index `i + lane` belongs to `[0, a.length)`.
- Masked load **does not read out-of-bounds elements**; disabled lanes receive default values.
- Masked store **does not write disabled lanes**.
- `IntVector` still has a fixed lane count; it **does not shorten the vector** for the final block.

**Both approaches are semantically valid, and neither is guaranteed faster.** The CPU and JVM may have to implement masked operations using multiple instructions rather than a single native masked instruction; the impact depends on the CPU and data.

| Tail strategy | Pros | Cons to measure |
| --- | --- | --- |
| Full vectors + scalar tail | No mask needed in main loop; easy to optimize | Separate scalar branch |
| Masked vector per block | Single loop structure; no scalar tail | Creating/evaluating mask per block can add overhead |
| Unmasked full vectors with **no tail** | **Incorrect** for arrays with remainder | Drops data or accesses out of bounds |

**Critical test cases:** `length=0`, `1`, `lanes-1`, `lanes`, `lanes+1`, large sizes, and boundary data. Do not test only lengths divisible by the species length.

## 6. Correctness before performance: `int`, `float`, and overflow

### For `int`

The operation:

```java
out[i] = a[i] * 3 + b[i];
```

performs identical integer multiplication/addition on each lane of the vector. When `int` exceeds its representable range, Java uses 32-bit `int` arithmetic semantics; results wrap around per arithmetic rules, **without throwing an exception**. Both scalar and `IntVector.mul(...).add(...)` follow the same rules and can be compared with `Arrays.equals`.

If financial or identifier data cannot tolerate overflow, both approaches **must validate value ranges beforehand**; the Vector API does not replace `Math.multiplyExact`/`Math.addExact` or wider numeric types.

### For `float` and `double`

Do not assume the two versions must return **identical bit patterns** if the algorithm alters operation order or operator type:

- **Addition order in reductions** can differ, changing floating-point rounding.
- **FMA** (`FloatVector.fma` or `DoubleVector.fma`) performs fused multiply-add, which has different rounding rules than separate multiply and add.
- **NaN**, infinities, `+0.0`/`-0.0`, and subnormals must be tested when relevant.
- **`FloatVector.SPECIES_PREFERRED`** and masked operations may take different machine paths by architecture.

If you must verify floating-point results, define the **comparison standard upfront**: bitwise equivalence, absolute/relative error thresholds, or domain conditions. **Do not rely solely on `Math.abs(a-b) < epsilon`** because it does not adequately handle `NaN`, infinities, or signed zero.

### Aliasing and shared data

The main example uses **three independent arrays**. For lane-wise operations that read at the same index and write back to that exact index, some aliasing cases may still work, but once you move to `rearrange`, `slice`, stencils, convolutions, or neighbor-dependent calculations, `out` overlapping a source array can break correctness. Test separately or require **non-overlapping inputs and output**.

Do not allow multiple threads to write to overlapping regions of `out` without synchronization. **SIMD does not imply thread safety.**

## 7. Measuring practical benefit: a quantitative question

**You cannot conclude vector code is faster than scalar solely from the lane count.** JVM C2 may auto-vectorize the scalar loop; a simple operation may already be close to the **memory bandwidth** ceiling. Conversely, for large datasets or complex math that the JIT does not optimize on its own, the Vector API can yield real improvements.

Primary factors influencing performance:

| Factor | Impact on results |
| --- | --- |
| **Auto-vectorization** | Scalar baseline may already use SIMD, making explicit vector advantage small |
| **JIT warm-up / tiered compilation** | Early runs usually do not reflect steady-state performance |
| **Array size** | Very small arrays are dominated by call overhead, bounds checks, and vector setup |
| **Memory bandwidth/cache** | With few arithmetic ops over large data, memory can be the bottleneck |
| **CPU instruction set** | AVX2, AVX-512, NEON, or other platforms have differing efficiency |
| **Species width** | Wider vectors are not guaranteed faster when clock speed or mask paths are affected |
| **Tail/mask overhead** | Sizes not divisible by lanes incur differing costs |
| **GC/heap** | Allocation, locality, pauses, and working set size can all affect timing |
| **JVM vendor/patch/flags** | Compiler backends and instruction selection can differ |
| **Operation complexity** | Heavy cross-lane ops, gather/scatter, or branching can be expensive |

**Conclusions require measuring on your workload**, with no default speedup factor such as "vector = lane-count times faster."

## 8. Benchmarking with JMH: avoiding naive `System.nanoTime()` mistakes

**JMH (Java Microbenchmark Harness)** is the dedicated tool for measuring code on the JVM. JMH **is not bundled in the JDK**; you must add the appropriate benchmark dependency/plugin to your build.

Example of a **supplementary** benchmark class (not the lesson's correctness-demo file), **`VectorKernelBenchmark.java`**:

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(value = 2,
      jvmArgsAppend = {"--add-modules", "jdk.incubator.vector"})
public class VectorKernelBenchmark {
    @Param({"64", "1024", "65536", "1048576"})
    public int length;

    private int[] a;
    private int[] b;
    private int[] out;

    @Setup(Level.Trial)
    public void setup() {
        a = new int[length];
        b = new int[length];
        out = new int[length];

        Random random = new Random(20261129);
        for (int i = 0; i < length; i++) {
            a[i] = random.nextInt();
            b[i] = random.nextInt();
        }
    }

    @Benchmark
    public int[] scalar() {
        VectorScalarComparison.scalarKernel(a, b, out);
        return out; // JMH consumes the return value.
    }

    @Benchmark
    public int[] vector() {
        VectorScalarComparison.vectorKernel(a, b, out);
        return out;
    }
}
```

**Requirements:** the benchmark project needs **JMH Core + annotation processor or JMH build plugin**, must compile both `VectorScalarComparison` and the benchmark with `--add-modules jdk.incubator.vector`, and **every JMH JVM fork** must receive the module option (specified here via `@Fork.jvmArgsAppend`).

This is a **comparison template**, not measured numbers. In a rigorous performance study, add output verification for both kernels **before** benchmarking, multiple input distributions, independent startup runs, and profiling as needed.

### Why is this template more meaningful than a `nanoTime` loop?

- `@Warmup`: gives the JIT time to compile and stabilize behavior.
- `@Measurement`: measures across isolated iterations.
- `@Fork`: isolates JVM state, avoiding interference from prior benchmark runs.
- `@Param`: tests multiple sizes from small to large.
- `@State(Scope.Thread)`: gives each benchmark thread its own data region.
- Returning the output array: the result passes through JMH's consumption mechanism, reducing the risk of the JIT eliminating the computation as dead code.

JMH measures **per invocation**, but **does not prove SIMD instructions were emitted**. To explain speed differences, use environment-appropriate profiling/JIT assembly inspection; seeing the incubator warning or an 8-lane species **is not proof that native SIMD was generated**.

### Reading benchmark results

When JMH uses `Mode.AverageTime` in `us/op`, **lower is better**. Compute speedup only across **the same input length**:

```text
speedup = scalar_time / vector_time
```

**Purely illustrative** calculation, **not Java 24/27 measurements**: if scalar is 100 μs/op and vector is 80 μs/op, speedup = 1.25x. If vector is 130 μs/op, it is **slower**, not a "successful optimization."

Beyond point estimates, examine **variance/CI**, stability across forks, CPU/GHz levels, memory pressure, competing workloads, and reproducibility on production hardware.

## 9. Recommended project benchmarking workflow

1. **Define the computation and contract:** identical data types, identical results, identical overflow/rounding rules, without mixing in algorithmic changes.
2. **Use a clean scalar baseline:** write it so the JIT has a fair chance to auto-vectorize; avoid making the baseline artificially slow (unnecessary boxing or stream overhead).
3. **Verify correctness first:** empty arrays, small/large lengths, tails, negative values, extremes, and fixed-seed random inputs.
4. **Select representative workloads:** array sizes matching application profiles, realistic read/write ratios, common data patterns, and edge cases.
5. **Use JMH or an equivalent benchmark harness:** warmup, measurement, multiple forks, and dead-code elimination prevention.
6. **Measure both CPU and memory:** throughput/latency, allocations, heap, and cache misses when a profiler is available.
7. **Measure across multiple environments if needed:** CPUs with different ISAs, OSes, JDK vendors/patches, and container limits.
8. **Compare both tail approaches:** scalar tail vs. masked tail; do not assume masks are fast.
9. **Inspect JIT behavior:** if results look surprising, check compiler logs, profiling, or assembly to see whether scalar code auto-vectorized.
10. **Decide based on net benefit:** how much throughput is gained, what is the incubator maintenance cost, and what is the fallback plan?

### Minimum measurement checklist

| Measurement | Purpose |
| --- | --- |
| Time per run on identical input | Compare scalar and vector under equal conditions |
| Elements per second | Evaluate real throughput rather than only kernel time |
| Stability across JVM forks | Avoid conclusions from a single random run |
| Vector speedup or slowdown vs. `n` | Identify the size threshold where benefits begin |
| GC allocation/pressure | Detect overhead rather than looking solely at CPU time |
| CPU and memory bandwidth | Understand true optimization ceilings |
| CPU architecture / VM options | Determine whether results transfer to production |

**Do not ignore unexpected measurements.** If scalar is as fast as vector, C2 may already be vectorizing scalar well; if vector is slower on small arrays, setup/mask overhead may exceed savings; if both are equal on very large arrays, you may be memory-bandwidth bound. All of these are valuable findings.

## 10. Notes on using the Vector API with Maven/Gradle and CI

**The JDK provides the incubator module**; there is no separate `jdk.incubator.vector` JAR to download from Maven Central.

Gradle Kotlin DSL example (configuration snippet, not a script required to run in the lesson):

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}
```

Maven Compiler Plugin configuration needs the two option parts:

```xml
<configuration>
    <compilerArgs>
        <arg>--add-modules</arg>
        <arg>jdk.incubator.vector</arg>
    </compilerArgs>
</configuration>
```

**Maven Surefire/Failsafe**, JMH forks, and application JVMs all need the module flag **at runtime** if code actually uses the Vector API. Do not configure it only in the IDE while forgetting CI, containers, benchmark forks, or `jlink` runtimes.

When building a named module, add `requires jdk.incubator.vector;` in `module-info.java` and ensure the module is actually present in the runtime image/module graph.

### Checking the deployment environment

```sh
java --version
javac --version
java --list-modules
```

In the module list, `jdk.incubator.vector` must appear if the JDK/image supports it. A **custom runtime image** may omit this module; do not assume it will run just because a developer workstation has a full JDK.

**Do not use `--enable-preview` as a substitute for `--add-modules`**. Preview enables experimental language/VM capabilities; incubator brings a separate API module into the module graph. If a project uses both kinds of features, pass both **appropriate options** because they serve independent needs.

## 11. Mandatory correctness test matrix

| Case | Input / Condition | Expected |
| --- | --- | --- |
| Empty array | `n=0` | No error thrown, empty output |
| Shorter than one vector | `n=1`, `lanes-1` | Scalar tail or mask produces complete results |
| Exactly one block | `n=lanes` | No elements skipped or over-read |
| One block + remainder | `n=lanes+1` | Final element is processed |
| Multiple blocks + tail | `n=1025` | All elements match scalar |
| Large / negative values | `Integer.MAX_VALUE`, `Integer.MIN_VALUE`, `-1` | Computed accurately per `int` arithmetic |
| Mismatched input lengths | `a.length != b.length` | Validation throws `IllegalArgumentException` |
| Output too short | `out.length < a.length` | Validation throws error, no out-of-bounds write |
| Different CPU species | x86/AArch64 or different JDK vendor | Does not rely on hardcoded lane counts |
| Masked tail | Trailing lanes enabled/disabled | Matches scalar, no out-of-bounds access |
| JDK missing module | Run without `--add-modules` | Fails clearly, not treated as a vector measurement |
| Performance | Small/medium/large arrays | Repeated measurements and variance reported, no assumed speedup |

You can add *property-based* tests with hundreds of random arrays of varying lengths and a fixed seed to reproduce failures. If the kernel is later ported to `FloatVector`, you must design a dedicated floating-point test suite and comparison rules.

## 12. When to choose vector and when to keep scalar?

### Consider trying the Vector API when

- There is a **hot loop** applying the same operation over many `byte/short/int/long/float/double` elements.
- The problem involves image/signal processing, numerical statistics, matrix operations, vector distance calculations, or batch transformations where compute genuinely dominates CPU time.
- The scalar baseline is already reasonably optimized, yet profiling indicates room for SIMD gains.
- You have a **clear target CPU/JVM**, reliable measurement tooling, and accept incubator maintenance costs.

### Prefer scalar or final APIs when

- Most time is spent waiting on I/O, DB calls, networking, or small serialization tasks.
- Data sizes are small, branching is complex, computations are irregular, or there is heavy gather/scatter.
- Scalar code is already well auto-vectorized by the JIT; explicit vectors offer no meaningful improvement.
- The application requires a **stable Java SE API** across multiple JDKs/vendors or runtime images that do not package the incubator.
- The team lacks cross-platform CI/benchmark/validation capacity to maintain a separate vector kernel.

**Practical deployment pattern:** isolate the Vector API behind an interface or small kernel function, keeping a **pure-Java scalar** implementation as a fallback. You can select the implementation via configuration/capability checks at startup; do not let the default code path load classes referencing `jdk.incubator.vector` on runtimes lacking the module. Packaging, class loading, and test suites must be designed properly rather than wrapping `ClassNotFoundException` and hoping all incubator references stay safe.

## 13. Distinguishing the Vector API from other Java 24 capabilities

| Technology | Capability | Status in Java 24 |
| --- | --- | --- |
| **Vector API** | SIMD, multiple values per operation | **Incubator, JEP 489**, requires `--add-modules` |
| **Stream Gatherers** | Flexible intermediate Stream API operations | **Final, JEP 485**, no preview required |
| **Class-File API** | Reading/generating/transforming bytecode | **Final, JEP 484** |
| **Virtual thread improvements** | Reduced pinning with `synchronized` | **JEP 491**, official JVM change |
| **AOT Class Loading & Linking** | Startup improvement with environment-specific caches | **JEP 483**, runtime mechanism/config |
| **Post-quantum cryptography** | ML-KEM/ML-DSA in Java providers | **JEP 496/497**, standard algorithm APIs |
| **Structured Concurrency** | Lifecycle management of subtasks | **Preview JEP 499** in JDK 24 |

These features are independent: using `Stream.gather` does not automatically vectorize data; virtual threads do not speed up CPU-bound math; and AOT startup optimization **is not** evidence that a Vector API kernel runs faster. Each goal requires separate benchmarking and verification.

## 14. Checklist before accepting a SIMD optimization

- [ ] Have a **scalar kernel as the correctness reference** and a program comparing results across many inputs.
- [ ] Do not hardcode vector width; use `SPECIES_PREFERRED`, `SPECIES.length()`, and `loopBound`.
- [ ] Handle the **tail** via scalar or mask; tested `0`, `lanes±1`, `1025`.
- [ ] Defined integer overflow semantics or floating-point error tolerances.
- [ ] Have **JMH** benchmarks with warmup, measurement, multiple forks, parameterized sizes, and dead-code elimination safeguards.
- [ ] Compared against a scalar baseline **that is not artificially slowed down**, accounting for JIT auto-vectorization.
- [ ] Measured on production-like CPU/JDK, recording ISA, vendor, patch, OS/container, and data sizes.
- [ ] Included `--add-modules jdk.incubator.vector` for compilation, tests, benchmarks, and runtimes actually using the module.
- [ ] Did not use `--enable-preview` instead of the module flag; **Vector API remains an incubator in Java 27**.
- [ ] Have a scalar fallback or upgrade plan if the incubator API changes or is not packaged.
- [ ] Choose vector only when **measured gains are substantial and consistent** enough to justify maintenance cost.
- [ ] Use a currently maintained JDK release; do not keep non-LTS JDK 24 solely for the Vector API.

**Conclusion:** The Vector API lets you express SIMD using `*Vector` types with species and lanes, but **practical value is confirmed only through correctness testing and trustworthy benchmarks**. A JIT-optimized scalar kernel may already be fast enough. From Java 24 through Java 27, the Vector API remains an **incubator**, so weigh measured performance gains against version-compatibility risks before shipping to production.

## Official references

- [JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) — status and goals in Java 24.
- [Java SE 24 API — `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — examples of vectors, scalar tails, masks, and species.
- [Java SE 24 API — `IntVector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — `fromArray`, `mul`, `add`, `intoArray`.
- [Java SE 24 API — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `loopBound`, `length`, `indexInRange`.
- [Java SE 24 API — `VectorMask`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — conditional lane processing.
- [Java SE 24 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) — incubator module, not a final Java SE API.
- [Java SE 24 — `javac` tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — selecting and resolving modules.
- [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508) — status in Java 25.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529) — status in Java 26.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — status in Java 27.
- [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — confirms JEP 537 remains incubating.
- [Java SE 27 API — `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — API in newer JDKs for migration checks.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — JVM microbenchmarking framework, requires a separate dependency.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing supported JDK releases.
