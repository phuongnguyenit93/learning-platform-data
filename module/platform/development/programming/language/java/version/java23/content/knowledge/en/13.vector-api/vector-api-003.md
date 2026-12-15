# The SIMD Problem and Its Relationship to Scalar Computation

When a program performs the same operation over many independent elements, the CPU can process multiple values in a single vector instruction instead of executing individual *scalar* operations one by one. This processing model is called **SIMD** (*Single Instruction, Multiple Data*). The Java Vector API lets you explicitly express computations lane by lane so the JIT compiler can lower them into SIMD instructions suited to the CPU.

A classic example is adding two integer arrays: for each index `i`, the result is `c[i] = a[i] + b[i]`. The scalar approach processes one element at a time; the vector approach processes a group of elements per loop iteration. Both express the same computation, but they differ in the degree of data-level parallelism exposed to the runtime.

## 1. Current Vector API status

The Vector API has been developed under the incubator process since JDK 16. It is an experimental API in its own module, not yet a stable Java SE API:

| JDK | JEP | Status |
| --- | --- | --- |
| JDK 16 | JEP 338 | First Incubator |
| JDK 17 | JEP 414 | Second Incubator |
| JDK 18 | JEP 417 | Third Incubator |
| JDK 19 | JEP 426 | Fourth Incubator |
| JDK 20 | JEP 438 | Fifth Incubator |
| JDK 21 | JEP 448 | Sixth Incubator |
| JDK 22 | JEP 460 | Seventh Incubator |
| JDK 23 | JEP 469 | Eighth Incubator |
| JDK 24 | JEP 489 | Ninth Incubator |
| JDK 25 | JEP 508 | Tenth Incubator |
| JDK 26 | JEP 529 | Eleventh Incubator |
| **JDK 27** | **JEP 537** | **Twelfth Incubator; latest GA release** |
| JDK 28 | JEP 548 | Proposed Thirteenth Incubator; not yet a stable API |

In JDK 27, the API lives in the `jdk.incubator.vector` module. This is an **incubating API**, not a preview feature. When using the classpath, you must add the module with `--add-modules jdk.incubator.vector` at both compile time and runtime. Do not use `--enable-preview` for the Vector API.

JEP 548 is proposed for JDK 28 and adds `Float16` vector support with IEEE 754 `binary16` lanes. This remains an incubator direction; JDK 28 is not yet a GA release at the time of writing. Do not assume the proposed API is already present in JDK 27 or has become a stable API.

The Vector API remains in the incubator stage while awaiting required capabilities from Project Valhalla. Once those capabilities become available in preview, the development team plans to adapt the API and implementation to transition the Vector API from incubator to preview. Therefore, isolate usage of this module within internal implementation code if your application has long-term API contracts.

## 2. How do Scalar and SIMD solve the same problem?

Suppose two arrays `a` and `b` have the same number of elements. We want to add each pair of elements and write into array `result`.

### Scalar approach

```java
static void addScalar(int[] a, int[] b, int[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i++) {
        result[i] = a[i] + b[i];
    }
}
```

Each iteration processes one pair of integers. Logically, the program performs `N` additions for `N` elements.

### Vectorized approach with SIMD

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

static void addVector(int[] a, int[] b, int[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int upperBound = SPECIES.loopBound(a.length);
    int i = 0;

    // Process multiple elements in each vector iteration.
    for (; i < upperBound; i += SPECIES.length()) {
        IntVector va = IntVector.fromArray(SPECIES, a, i);
        IntVector vb = IntVector.fromArray(SPECIES, b, i);
        IntVector sum = va.add(vb);
        sum.intoArray(result, i);
    }

    // Process remaining elements that do not fill a whole vector.
    for (; i < a.length; i++) {
        result[i] = a[i] + b[i];
    }
}
```

With a species of `L` lanes, each vector iteration processes `L` pairs of elements. If the hardware and JIT support the chosen shape, lane additions can be executed by one or a few SIMD instructions. The final loop handles remaining elements when the array length is not divisible by `L`.

Both methods produce identical results for `int` addition: integer addition in Java preserves the same overflow semantics in every lane. This example separates algorithmic meaning from execution strategy: the algorithm is still pairwise element addition, while the Vector API expresses multiple independent additions within one vector.

## 3. SIMD does not mean multithreading

Both SIMD and multithreading exploit parallelism, but they operate at two different levels:

| Criterion | SIMD | Multithreading |
| --- | --- | --- |
| Unit of parallelism | Multiple data lanes in a single vector | Multiple threads of execution |
| Execution model | One instruction applies the same operation to multiple values | Threads run separate control flows |
| Goal | Increase data processed per instruction | Run multiple tasks concurrently, potentially across multiple cores |
| Primary overhead | Vector load/store, masks, shuffles, lane conversions | Thread creation/scheduling, synchronization, data exchange |
| Example | Adding 8 or 16 integers in a vector group depending on species | Splitting an array into chunks for multiple workers to process |

A Vector API loop does not automatically spawn additional threads. It still runs on the current thread, though each vector instruction can act on multiple lanes. You can combine SIMD with multithreading by splitting data into large blocks across worker threads, then using vector operations inside each worker. Combine them only when benchmarks show a benefit, as both approaches can become memory-bandwidth-bound.

## 4. Lane, Vector, and VectorSpecies

A `Vector<E>` is a fixed-size sequence of **lanes**. Each lane holds a primitive value of the same type, such as `int`, `long`, `float`, or `double`. Common operations such as `add`, `mul`, and `compare` normally operate lane by lane:

```text
Vector A:  [a0] [a1] [a2] [a3] ...
Vector B:  [b0] [b1] [b2] [b3] ...
              +    +    +    +
Vector C:  [a0+b0] [a1+b1] [a2+b2] [a3+b3] ...
```

`VectorSpecies<E>` describes the combination of element type and vector shape. It tells you:

- The lane element type.
- The number of lanes in the vector via `length()`.
- The vector size via `vectorBitSize()` or `vectorByteSize()`.
- The shape used by vectors of the same species.
- Utilities for building masks and computing loop bounds such as `indexInRange()` and `loopBound()`.

For example, an `int` vector with a 256-bit shape contains 8 lanes because each `int` is 32 bits. A 512-bit vector contains 16 lanes. These are illustrative examples; the actual lane count depends on the selected species and the hardware/runtime.

You should use the platform-preferred species:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> INT_SPECIES = IntVector.SPECIES_PREFERRED;
static final VectorSpecies<Float> FLOAT_SPECIES = FloatVector.SPECIES_PREFERRED;
```

Do not assume every CPU supports 256-bit or 512-bit shapes. If you choose a shape unsupported by the hardware, the JIT may fall back to a default scalar implementation instead of SIMD instructions. `SPECIES_PREFERRED` helps your code adapt to the appropriate shape advertised by the runtime.

## 5. Relationship between scalar loops and JIT auto-vectorization

A scalar loop is not necessarily always executed as one operation per element. The HotSpot JIT can recognize certain simple loops and auto-vectorize them (*auto-vectorization* or SuperWord optimization) when it proves iterations are independent and the code structure fits.

Therefore, when comparing performance, distinguish three cases:

1. **Scalar source:** Java code written element by element. The JIT may keep it scalar or auto-vectorize it.
2. **JIT-vectorized scalar source:** still uses scalar source code, but the optimized machine code may contain SIMD instructions.
3. **Vector API:** source code explicitly expresses lane-wise operations; the JIT maps operations to vector instructions if supported by the runtime and hardware.

The Vector API is not always faster than a JIT-optimized scalar loop. The API's benefit is letting developers explicitly express data independence, use vector operations the compiler might struggle to infer from scalar code, and control shapes, masks, shuffles, or reductions.

## 6. When is SIMD beneficial?

SIMD best fits workloads with these characteristics:

- The same operation is applied across many primitive elements.
- Elements are relatively independent, without needing the previous element's result to compute the next.
- Data resides in contiguous arrays or memory regions, convenient for vector loads/stores.
- There is enough data to amortize vector setup, loop overhead, and tail handling.
- The CPU has vector instruction sets suited to the shape and operations used.

Well-suited problems commonly include image processing, audio, signal processing, matrix math, numerical simulations, columnar data processing, and certain preprocessing steps in machine learning.

### Cases where SIMD may bring no benefit

- Arrays are too small: method call, load/store, and tail-handling costs may outweigh time saved.
- Sequential dependencies in computations: for example, `x[i]` depends directly on `x[i-1]`, making lanes interdependent.
- Complex branching that diverges heavily across elements: masking may reduce the number of lanes doing useful work.
- Memory-bandwidth-bound workloads: packing more operations per instruction does not make data arrive faster.
- Heavy shuffle, gather, scatter, or shape conversions: moving data can be costlier than arithmetic.
- The CPU lacks dedicated SIMD or the JIT cannot map the operation: the API still runs correctly using a scalar implementation, without special performance advantages.
- Using transcendental operations such as `SIN` or `LOG`: JDK 27 does not yet have optimized vector instruction implementations for some of these operations.

## 7. Handling trailing elements: `loopBound()` and `VectorMask`

A vector has a fixed lane count. If an array has 19 elements and the species has 8 lanes, two vector iterations process 16 elements; the remaining 3 elements must be handled separately or with a mask.

`VectorSpecies.loopBound(length)` returns the largest bound not exceeding `length` that is divisible by the lane count. This avoids assuming the lane count is always a power of two:

```java
int upperBound = SPECIES.loopBound(length);
for (int i = 0; i < upperBound; i += SPECIES.length()) {
    // Load and process a full vector.
}
```

When you want to handle the tail with a mask, use `indexInRange()`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

// In a class where SPECIES = IntVector.SPECIES_PREFERRED,
// values, result, and threshold are already declared.
for (int i = 0; i < length; i += SPECIES.length()) {
    VectorMask<Integer> mask = SPECIES.indexInRange(i, length);
    IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
    IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);
    va.add(vb, mask).intoArray(result, i, mask);
}
```

The mask allows only valid lanes to participate in operations and loads/stores. Masked-out lanes do not access out-of-bounds positions. Masking is concise for tails or conditional data, but using masks on every iteration can perform worse than a full-vector loop combined with a scalar tail. The Javadoc recommends benchmarking rather than assuming one style is always optimal.

## 8. Conditionals and masks instead of scalar branches

In scalar code, conditionals are typically written with `if` per element:

```java
for (int i = 0; i < values.length; i++) {
    if (values[i] > threshold) {
        result[i] = values[i];
    } else {
        result[i] = 0;
    }
}
```

With the Vector API, you can compare an entire vector to create a `VectorMask`, then use `blend` to pick values lane by lane:

```java
IntVector value = IntVector.fromArray(SPECIES, values, i);
VectorMask<Integer> above = value.compare(VectorOperators.GT, threshold);
IntVector selected = value.blend(0, above.not());
selected.intoArray(result, i);
```

Masks let you express conditional effects while preserving lane-wise operations. However, when lanes take widely differing branches, many lanes may be masked out and SIMD gains shrink.

## 9. Reductions and floating-point arithmetic differences

A lane-wise operation produces a new vector; some problems need to collapse lanes into a single scalar, such as computing a sum or maximum. The Vector API provides methods like `reduceLanes(VectorOperators.ADD)`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

// vector is an IntVector already loaded with data.
int total = vector.reduceLanes(VectorOperators.ADD);
```

For integer addition, lane-wise addition follows standard Java overflow rules. For `float` and `double`, summation order can affect the result because floating-point addition is not strictly associative due to rounding. A reduction is allowed to add in a different order than a sequential scalar loop; results may differ by a few bits or ULPs.

If your application requires bit-for-bit reproducible floating-point results, specify the summation order and reduction algorithm explicitly. Do not replace a sequential scalar summation with a vector reduction and assume the result will always be identical.

## 10. Hardware capabilities and scalar fallback

The Vector API is designed to support multiple SIMD architectures. In JDK 27, implementation docs list well-optimized platforms including Intel x64 with AVX2 through AVX-512 and ARM AArch64 with NEON. The API still works properly on platforms without dedicated SIMD hardware, though it will not necessarily bring performance gains.

If a vector's shape is not supported by the platform, the JIT may use a default scalar implementation. This keeps code correct and portable, but does not guarantee SIMD instructions in the machine code. For operations where the JDK does not yet have an optimized vector implementation, such as some transcendental operations, do not expect speedups merely from using `Vector`.

Treat vector width and CPU instruction sets as runtime details. Use `SPECIES_PREFERRED`, verify results on target machines, and do not hard-code assumptions that a vector always has the same lane count on every machine.

## 11. Configuring Vector API usage on JDK 27

The Vector API is an incubator module. For a classpath example, compile and run as follows:

```bash
javac --add-modules jdk.incubator.vector VectorAddDemo.java
java --add-modules jdk.incubator.vector VectorAddDemo
```

The compiler/runtime will emit a warning about using an incubator module. This is the expected status of the API, not an error to be fixed with `--enable-preview`.

For projects using the Java Module System, declare the module in `module-info.java`:

```java
module com.example.vector {
    requires jdk.incubator.vector;
}
```

Build and run with the JDK providing the Vector API version the project targets. When upgrading the JDK, re-read the Javadoc and release notes because an incubator API may change names, signatures, or behavior between versions. Do not place `Vector`, `VectorSpecies`, or other incubator types in long-term public APIs unless you accept the compatibility cost.

## 12. Benchmarking scalar and vector fairly

Do not conclude SIMD is faster purely from lane count. Benchmark all three cases: scalar source, scalar source after JIT optimization, and Vector API. The JIT can auto-vectorize scalar loops, while the Vector API has initialization, load/store, mask, and tail costs.

When measuring, you should:

1. Use JMH or a benchmark harness with warm-up, multiple iterations, and separate forks to avoid measuring mostly startup/JIT time.
2. Use the same data, same semantics, and same result consumption for both versions.
3. Test multiple array sizes: small, medium, and large; test data representative of real workloads.
4. Measure on target CPUs and target JDKs, since species and SIMD instructions vary by platform.
5. Avoid dead-code elimination by properly consuming benchmark results.
6. Check precision, overflow, NaN, and floating-point error if the operations involve floating-point numbers.
7. Measure both throughput and latency; a large batch workload may benefit while a small call does not.

Benchmarks must run after the JIT has stabilized. Do not use a single `System.nanoTime()` measurement on a small array as proof of SIMD speed.

## 13. Common pitfalls

- **Assuming SIMD automatically creates multiple threads:** the Vector API processes multiple lanes on one thread; it does not replace executors or parallel streams.
- **Hard-coding vector shapes:** different CPUs support different widths; use `SPECIES_PREFERRED` to improve portability.
- **Forgetting tail elements:** if the element count is not divisible by the lane count, a scalar tail or mask is needed.
- **Assuming every operation lowers to SIMD instructions:** the JIT has a scalar fallback when hardware or the operation is not optimally supported.
- **Confusing lane count with actual speedup:** `VLENGTH` only indicates how many operations are expressed in a vector; memory bandwidth, latency, and instruction throughput still limit performance.
- **Ignoring auto-vectorization:** a scalar loop may already be turned into SIMD by the JIT; benchmark both approaches.
- **Assuming `float`/`double` reductions match scalar order:** summation order can change and lead to rounding differences.
- **Treating the Vector API as a stable API:** the module is still incubating in JDK 27; isolate the dependency and be ready to adjust when upgrading JDKs.
- **Using `--enable-preview` for an incubator module:** the Vector API requires `--add-modules jdk.incubator.vector`, not the preview flag.

## 14. Decision workflow for whether to vectorize

1. Determine whether the loop applies the same operation over many independent elements.
2. Write a clear scalar implementation as a baseline and define exact semantics.
3. Check whether HotSpot can optimize the scalar loop using benchmarks and profiling.
4. If explicit SIMD control is needed, try the Vector API with `SPECIES_PREFERRED`.
5. Handle the tail with `loopBound()` and a scalar loop, or use a mask where appropriate.
6. Verify reductions and numerical errors, especially for `float`/`double`.
7. Benchmark on real data and CPUs; keep the vector version only if the gain outweighs the complexity and incubator risk.
8. Isolate the `jdk.incubator.vector` module so you can modify it or fall back to the scalar implementation as the API evolves.

SIMD is a way to execute multiple independent scalar calculations across data lanes using vector instructions. The Java Vector API helps express that intent clearly, but it does not make every loop faster and does not guarantee every platform has corresponding SIMD instructions. Scalar code remains an important foundation: readable, eligible for JIT auto-vectorization, and a fallback when hardware or an incubator API is unsuitable. Treat the Vector API as a targeted, measurable optimization tool whose incubator lifecycle must be managed.

## References

- [Vector API — Java SE 27 Package Summary](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — SIMD concepts, lane-wise operations, masks, tail examples, and performance notes.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — vector lanes, shapes, operation semantics, reductions, and hardware limits.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `SPECIES_PREFERRED`, `length()`, `loopBound()`, and `indexInRange()`.
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — primitive `int` vectors and species.
- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — the Vector API in JDK 27.
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548) — proposed next incubator round, including `Float16`.
- [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — status and purpose of incubator modules.
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/) — JVM benchmarking tool with warm-up and forking.
