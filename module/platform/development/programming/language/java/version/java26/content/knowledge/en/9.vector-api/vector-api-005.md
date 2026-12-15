# Choosing an Appropriate Species on Target Hardware

The Vector API represents numeric data as vectors consisting of multiple lanes and allows performing a single operation over multiple elements simultaneously under the SIMD (Single Instruction, Multiple Data) model. In this API, `VectorSpecies` defines the element type and vector shape. Choosing an appropriate species determines how many lanes each vector holds, how vectors combine with each other, and how well operations map down to hardware.

For code that needs to run across multiple machines, the starting choice should be the platform's preferred species, such as `FloatVector.SPECIES_PREFERRED` or `IntVector.SPECIES_PREFERRED`. Select a fixed shape such as 256-bit or 512-bit only when deployment hardware is controlled and benchmark results demonstrate that choice is beneficial. A wider shape is not automatically faster: if the CPU does not support that shape, the JVM may use a scalar implementation instead of corresponding SIMD instructions.

The Vector API in JDK 26 remains an incubator module under JEP 529 (Eleventh Incubator). The API may change or be removed in a future JDK; it is not yet a stable Java SE API. This hands-on lesson uses the current JDK 26 API, distinguishes species selection from benchmarking on the target machine, and states the conditions for adopting an incubator module in an application.

## 1. Vector, lane, shape, and species

A vector is a fixed sequence of lanes. Each lane holds a value of the same primitive type, such as `byte`, `short`, `int`, `long`, `float`, or `double`. A lane-wise operation applies the corresponding scalar operation to each pair of lanes.

Four concepts to distinguish:

- **Element type**: the data type of each lane, e.g., `float` or `int`.
- **Shape**: the total bit count of the vector, e.g., 128, 256, or 512 bits.
- **Lane count**: the number of elements in the vector, equal to `vectorBitSize` divided by `elementSize`.
- **Species**: the combination of element type and shape, determining the concrete vector type an operation uses.

For example, a `float` vector with a 256-bit shape contains 8 lanes because each `float` is 32 bits. A `double` vector of the same shape contains 4 lanes because each `double` is 64 bits.

| Species | Element size | Vector size | Lane count |
|---|---:|---:|---:|
| Float, 128 bit | 32 bit | 128 bit | 4 |
| Float, 256 bit | 32 bit | 256 bit | 8 |
| Float, 512 bit | 32 bit | 512 bit | 16 |
| Double, 256 bit | 64 bit | 256 bit | 4 |
| Int, 512 bit | 32 bit | 512 bit | 16 |
| Byte, 128 bit | 8 bit | 128 bit | 16 |

The numbers above describe only the logical capacity of a vector. They do not assert that the running CPU has matching SIMD registers or instructions.

A species is represented by `VectorSpecies<E>`. Each related vector, mask, and shuffle is bound to a specific species. Ordinary lane-wise operations require input vectors to share the same shape and lane count. When combining data from multiple vectors, ensure they use the same species.

## 2. Why does species choice affect performance?

The Vector API provides a relatively hardware-independent model. Code expresses operations on vectors, while the runtime and JIT compiler decide how to lower those operations into suitable SIMD instructions.

Suppose a loop processes 1,000,000 `float` elements. If the species has 8 lanes, one vector iteration processes 8 elements. If the species has 16 lanes, each iteration processes 16 elements. However, a larger lane count only increases throughput when the CPU supports the shape, the operation can be vectorized effectively, and data is not bottlenecked by other factors.

An unsupported shape can still run correctly via the Vector API's default implementation, though it will not necessarily be compiled to SIMD instructions. JDK 26 documentation explicitly notes that a 512-bit `IntVector` on a platform supporting only 256-bit vectors may use a scalar implementation. Therefore, picking the largest shape by name is not a universal optimization strategy.

Actual performance also depends on:

- CPU architecture and the SIMD instruction sets supported by the CPU.
- JDK version and the JIT compiler's optimization quality.
- Element type and operation kind.
- Whether data resides in cache or must be read from main memory.
- Array size, trailing elements at the end of the loop, and memory access complexity.
- Cost of data conversions, masks, shuffles, and non-lane-wise operations.
- Hotness of the code after JIT compilation.

Species helps select the data shape for computation. It does not replace running benchmarks on target hardware.

## 3. Species options in JDK 26

Specialized vector classes provide species corresponding to their element types:

~~~java
FloatVector.SPECIES_PREFERRED
FloatVector.SPECIES_MAX
FloatVector.SPECIES_128
FloatVector.SPECIES_256
FloatVector.SPECIES_512

IntVector.SPECIES_PREFERRED
IntVector.SPECIES_MAX
IntVector.SPECIES_128
IntVector.SPECIES_256
IntVector.SPECIES_512
~~~

Not every shape is efficiently supported on every platform. Meaning of the main choices:

| Choice | Meaning | When to use |
|---|---|---|
| `SPECIES_PREFERRED` | Platform-preferred shape for the lane type; preferred species share a common shape | Default for algorithms running across diverse hardware |
| `SPECIES_MAX` | Largest platform-supported shape for a specific lane type | When an algorithm uses only one lane type and has been measured on the target machine |
| `SPECIES_128` / `256` / `512` | Fixed-width shapes | When deployment hardware is controlled and you need comparison or tuning for one environment |

Species can also be obtained via static methods on `VectorSpecies`:

~~~java
VectorSpecies<Float> preferred =
    VectorSpecies.ofPreferred(float.class);

VectorSpecies<Float> largestForFloat =
    VectorSpecies.ofLargestShape(float.class);

VectorSpecies<Float> fixed256 =
    VectorSpecies.of(float.class, VectorShape.S_256_BIT);
~~~

`SPECIES_PREFERRED` is usually the best starting point because it picks a common shape capable of supporting all lane types. This is especially helpful if an algorithm needs to reinterpret or convert across different element types. `SPECIES_MAX` picks the largest shape for a specific lane type; that shape may be wider than preferred but not necessarily suited to all other lane types.

## 4. Inspecting the species chosen by the JVM on the target machine

Do not infer shape from CPU names or assume every x86 machine has AVX-512. Query the species directly at runtime:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesInfo {
    private static final VectorSpecies<Float> FLOAT_SPECIES =
        FloatVector.SPECIES_PREFERRED;

    private static final VectorSpecies<Integer> INT_SPECIES =
        IntVector.SPECIES_PREFERRED;

    private static void print(String name, VectorSpecies<?> species) {
        System.out.printf(
            "%s: shape=%s, bits=%d, laneBits=%d, lanes=%d%n",
            name,
            species.vectorShape(),
            species.vectorBitSize(),
            species.elementSize(),
            species.length()
        );
    }

    public static void main(String[] args) {
        print("float preferred", FLOAT_SPECIES);
        print("int preferred", INT_SPECIES);
        print("float max", FloatVector.SPECIES_MAX);
        print("float 256", FloatVector.SPECIES_256);
    }
}
~~~

Compile and run with a JDK containing the Vector API module:

~~~sh
javac --add-modules jdk.incubator.vector SpeciesInfo.java
java --add-modules jdk.incubator.vector SpeciesInfo
~~~

The output prints the shape, total bit count, bits per lane, and lane count represented by each species. Exact values depend on the JDK, architecture, and runtime platform.

You can check the module's presence in the runtime:

~~~sh
java --list-modules
java --describe-module jdk.incubator.vector
~~~

On Windows PowerShell, filter the module list:

~~~powershell
java --list-modules | Select-String 'jdk.incubator.vector'
~~~

Species information tells you the API's selection at runtime. It does not prove every operation in the program was compiled into SIMD instructions by the JIT. Confirming that requires benchmarking and inspecting machine code with tools suited to the OS, JDK, and CPU.

## 5. Using SPECIES_PREFERRED for cross-platform code

The example below computes `y[i] = x[i] * factor + bias[i]`. The code uses the preferred species, processes full vector blocks, and handles remaining elements with a scalar loop.

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

import java.util.Objects;

public class ScaleAndBias {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void apply(
            float[] x,
            float[] bias,
            float factor,
            float[] output) {

        Objects.requireNonNull(x);
        Objects.requireNonNull(bias);
        Objects.requireNonNull(output);

        if (x.length != bias.length || x.length != output.length) {
            throw new IllegalArgumentException(
                "Arrays must have the same length"
            );
        }

        FloatVector factorVector =
            FloatVector.broadcast(SPECIES, factor);

        int i = 0;
        int upperBound = SPECIES.loopBound(x.length);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector vx = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vbias = FloatVector.fromArray(SPECIES, bias, i);

            FloatVector result = vx.mul(factorVector).add(vbias);
            result.intoArray(output, i);
        }

        // Handle elements that do not fill a full vector.
        for (; i < x.length; i++) {
            output[i] = x[i] * factor + bias[i];
        }
    }

    public static void main(String[] args) {
        float[] x = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        float[] bias = {10, 10, 10, 10, 10, 10, 10, 10, 10};
        float[] output = new float[x.length];

        apply(x, bias, 2.0f, output);

        System.out.println(
            "Preferred lanes: " + SPECIES.length()
        );
        System.out.println(java.util.Arrays.toString(output));
    }
}
~~~

Compile and run:

~~~sh
javac --add-modules jdk.incubator.vector -d out ScaleAndBias.java
java --add-modules jdk.incubator.vector -cp out ScaleAndBias
~~~

Inside the vector loop:

- `SPECIES.length()` gives the number of elements processed per iteration.
- `SPECIES.loopBound(x.length)` returns the largest bound not exceeding the array length that is a multiple of the lane count.
- `fromArray` reads a full vector from the array.
- `mul` and `add` perform lane-wise operations.
- `intoArray` writes results back to the corresponding positions.

Remaining elements are handled by the scalar loop. Do not compute the bound manually via bit expressions like `length & ~(species.length() - 1)`, because you should not assume every lane count is a power of two. `loopBound` conveys the exact intent and does not rely on that assumption.

## 6. Using masks for the remainder

Another approach is handling the final chunk as well using a mask. `indexInRange` creates a mask enabling only lanes whose indices fall within array bounds.

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class MaskedScale {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void multiply(
            float[] left,
            float[] right,
            float[] output) {

        if (left.length != right.length ||
                left.length != output.length) {
            throw new IllegalArgumentException("Length mismatch");
        }

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Float> mask =
                SPECIES.indexInRange(i, left.length);

            FloatVector a =
                FloatVector.fromArray(SPECIES, left, i, mask);
            FloatVector b =
                FloatVector.fromArray(SPECIES, right, i, mask);

            a.mul(b).intoArray(output, i, mask);
        }
    }
}
~~~

Masks protect load and store operations at the end, avoiding out-of-bounds array accesses. This is a concise style when you want to use a single loop. However, JDK 26 documentation notes that using masks on every iteration can be less optimal than using vectors only for full blocks and handling the tail with scalar code, especially for large arrays.

Measure both approaches on real workloads. A masked loop may be convenient or faster for certain processing patterns; there is no single performance rule valid for every CPU and every data size.

## 7. When to choose a fixed shape?

Suppose an application deploys only onto a fleet of machines with the same CPU and JDK. You can benchmark several fixed species:

~~~java
VectorSpecies<Float> s128 = FloatVector.SPECIES_128;
VectorSpecies<Float> s256 = FloatVector.SPECIES_256;
VectorSpecies<Float> s512 = FloatVector.SPECIES_512;
VectorSpecies<Float> preferred = FloatVector.SPECIES_PREFERRED;
VectorSpecies<Float> maximum = FloatVector.SPECIES_MAX;
~~~

Do not pick 512 bits just because it has more lanes. If the CPU supports only 256-bit vectors, operations using a 512-bit species may use a scalar implementation. If the CPU supports 512 bits but the workload is bound by memory bandwidth, a wider species may still fail to improve throughput.

A process for selecting a fixed shape should include:

1. Identify the exact CPU and JDK in the deployment environment.
2. Record the preferred species and maximum species at runtime.
3. Choose meaningful fixed species to benchmark.
4. Compare against the preferred species and a scalar implementation.
5. Verify results across all hardware configurations the application supports.
6. Retain a fixed shape only if the gain is substantial and the deployment environment is genuinely controlled.

If the application runs across multiple architectures, let the species be chosen at runtime rather than hard-coding the development machine's shape. You can encapsulate the computation in an internal class so you can later change the API or species selection without impacting the entire application.

## 8. When an algorithm uses multiple lane types

`SPECIES_PREFERRED` has the advantage that preferred species for different lane types share the same underlying shape. For example, preferred species for `float`, `int`, and `long` have the same `vectorBitSize` on the same runtime; the lane count adjusts according to each lane's size.

Conversely, `SPECIES_MAX` picks the largest shape for one specific lane type. If an algorithm needs to reinterpret between `float` and `int`, using preferred species is usually more convenient because the common shape is preserved. If you use max species independently per type, shapes may differ and reinterpreting or combining vectors must be handled explicitly.

Example querying and comparing:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class CompareSpecies {
    public static void main(String[] args) {
        VectorSpecies<Float> floats =
            FloatVector.SPECIES_PREFERRED;
        VectorSpecies<Integer> ints =
            IntVector.SPECIES_PREFERRED;

        System.out.println(floats.vectorShape());
        System.out.println(ints.vectorShape());

        System.out.println(
            "Same bit size: " +
            (floats.vectorBitSize() == ints.vectorBitSize())
        );
    }
}
~~~

Do not assume two vectors share the same lane count just because they share the same preferred shape. `float` is 32 bits per lane and `int` is also 32 bits; however, `long` and `double` are 64 bits per lane, so their lane counts will be smaller when `vectorBitSize` stays the same.

## 9. Checking hardware limits and fallbacks

The Vector API is designed to run correctly even when the platform lacks dedicated SIMD hardware. When the runtime cannot compile an operation into vector instructions, a default scalar implementation can be used. This preserves correctness and portability, though it does not guarantee a performance boost.

JDK 26 performance notes state clearly:

- The chosen shape should be supported by the platform.
- For example, a 512-bit vector on a machine supporting only 256-bit vectors may use a scalar implementation.
- Using the preferred species helps write algorithms whose shape adapts to the platform.
- Species should be kept in local variables, parameters, or `static final` fields; API documentation notes that storing species in ordinary fields or array elements can incur performance penalties.
- `Vector`, `VectorMask`, `VectorShuffle`, and `VectorSpecies` have value-based semantics; avoid relying on object identity or comparing with `==`.

Do not infer SIMD support merely from the fact that the program compiles and runs successfully. Verify the JDK, CPU, actual species, and performance on the exact target machine.

## 10. Measuring performance to decide on a species

A reliable benchmark should compare at least three cases:

- A scalar loop with the same algorithm.
- The Vector API using `SPECIES_PREFERRED`.
- Any fixed species being evaluated on the target hardware.

Use JMH for Java microbenchmarks instead of manually timing with `System.currentTimeMillis` or `nanoTime` in a simple loop. JMH manages warmup, forks, iterations, and helps avoid common JVM benchmarking pitfalls.

When measuring:

1. Use the same input data, the same algorithm, and the same result verification criteria.
2. Run enough warmup so the JIT compiles the code before collecting measurements.
3. Test multiple data sizes: smaller than one vector, exact multiples of vectors, and with trailing remainders.
4. Measure both data fitting in cache and data larger than cache.
5. Keep observable output to prevent dead-code elimination.
6. Run the benchmark on the exact CPU, operating system, and JDK planned for deployment.
7. Repeat across machines in the supported hardware tier.
8. Check floating-point result deviation if the algorithm alters evaluation order or uses FMA.
9. If machine instructions must be verified, use a profiler suited to the JDK and OS; do not infer SIMD solely from elapsed time.

Workloads processing large arrays can often be bounded by memory bandwidth. In that case, increasing the lane count will not necessarily scale throughput proportionally. For small workloads, method call overhead, mask creation, memory access, or startup costs can exceed SIMD gains.

## 11. Module configuration and incubator status

The Vector API resides in the `jdk.incubator.vector` module. When using the classpath, pass the module at compile time and runtime:

~~~sh
javac --add-modules jdk.incubator.vector -d out SpeciesInfo.java
java --add-modules jdk.incubator.vector -cp out SpeciesInfo
~~~

If using `module-info.java`, declare the dependency:

~~~java
module com.example.vector {
    requires jdk.incubator.vector;
}
~~~

The Vector API is not a preview language feature, so `--enable-preview` is not needed solely to use this module. Distinguish:

| Status | How to enable |
|---|---|
| Incubator module such as `jdk.incubator.vector` | `--add-modules jdk.incubator.vector` or `requires` in `module-info.java` |
| Preview language/API feature | `--enable-preview` and the matching release version |
| Official Java SE API | Use directly; no incubator or preview flags needed |

JEP 529 delivers the Vector API in JDK 26 as the eleventh incubator round. JDK 26 module documentation still marks it as an Incubating Feature and warns that the module may be removed in a future release. Therefore:

- Do not expose Vector API types in the public API of widely used libraries unless you accept compatibility risks.
- Do not assume API signatures will stay stable across JDKs.
- Isolate module-dependent code inside an internal package or adapter.
- Re-check Javadocs and release notes for the exact JDK when upgrading.
- If a stable Java SE contract is required, consider a scalar implementation or a library with an appropriate compatibility policy.

Do not reuse examples from earlier incubator rounds without checking the target JDK. The API may have renamed methods, changed overloads, or added data types since previous incubator iterations.

## 12. Common pitfalls when choosing a species

| Symptom | Cause | Resolution |
|---|---|---|
| Chose `SPECIES_512` yet no faster | CPU does not support the shape or workload is memory-bound | Compare preferred, maximum, and scalar on the target machine |
| Code runs correctly without SIMD | Runtime uses scalar implementation for unsupported shape/operation | Check performance notes and machine assembly if needed |
| Two vectors cannot be combined | Different species, shapes, or lane counts | Use the same species for lane-wise inputs |
| Out-of-bounds array access | Vector loop lacks tail handling | Use `loopBound` + scalar tail or `indexInRange` mask |
| Wrong tail calculation | Assumed lane count is a power of two | Use `SPECIES.loopBound` instead of bit tricks |
| Floating-point result differs slightly from scalar | Different operation order or FMA | Define tolerance and precision requirements |
| Inconsistent benchmark speed | Measured before warmup, differing data, or system noise | Use JMH, warmup, and multiple forks |
| Code tied to a specific CPU | Hard-coded shape or assumed instruction set | Use preferred species or tested runtime dispatch |
| `jdk.incubator.vector` package not found | Module not added at compile/run or JDK lacks the module | Check the JDK and pass `--add-modules` |
| Mistaking Vector API for preview | Confusing incubator module with preview feature | Distinguish incubator modules from the preview flag |

## 13. Checklist for selecting a species on target environments

- [ ] Identified the right lane type for the data and operations.
- [ ] Used `SPECIES_PREFERRED` as the baseline for cross-platform code.
- [ ] Inspected `vectorBitSize`, `elementSize`, and `length` at runtime.
- [ ] Distinguished `SPECIES_PREFERRED` from `SPECIES_MAX`.
- [ ] Used fixed shapes only when deployment hardware is controlled.
- [ ] Vectors participating in lane-wise operations use the same species.
- [ ] Handled the tail using `loopBound` or an `indexInRange` mask.
- [ ] Did not assume lane counts are powers of two.
- [ ] Benchmarked scalar, preferred, and fixed species using JMH.
- [ ] Tested on the target CPU, JDK, and operating system.
- [ ] Verified performance rather than inferring it merely from code running successfully.
- [ ] Isolated the incubator dependency and planned for API upgrades.
- [ ] Checked JDK 26 documentation instead of relying on examples from old incubator rounds.

## References

- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator status of the Vector API in JDK 26.
- [Java SE 26 — jdk.incubator.vector package](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): examples using preferred species, tail handling, and performance notes.
- [Java SE 26 — VectorSpecies API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): element type, shape, lane count, `loopBound`, `indexInRange`, `ofPreferred`, and `ofLargestShape`.
- [Java SE 26 — VectorShape API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html): shape, `preferredShape`, and `largestShapeFor`.
- [Java SE 26 — Vector API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): lane-wise model, same-species requirement, and SIMD representation.
- [Java SE 26 — FloatVector API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): species and vector operations on `float`.
